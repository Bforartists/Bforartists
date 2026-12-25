/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup overlay
 *
 * BFA - Motion View overlay: draws the live motion paths. BFA-only.
 *
 * It maps to Blender's motion path overlay (`overlay_motion_path.hh`): same switches (Overlays and
 * its Motion Paths option), same colour-only pass, so the paths lie on top of the scene. The data
 * does not come from a baked `bMotionPath` but from the snapshot that the editor side publishes
 * (`ED_anim_motion_view.hh`). A path is added when its object is synced, so it follows the
 * object's visibility (local view, hidden objects, other view layers) like Blender's paths do.
 *
 * Invariants:
 * - Main thread only, never for selection or depth-only drawing, only in views of the scene the
 *   snapshot belongs to.
 * - It only reads the immutable snapshot: no motion cache calls, no evaluation.
 * - The snapshot and the batches are released once the frame is drawn.
 */

#pragma once

#include <memory>

#include "BLI_math_color_c.hh"
#include "BLI_vector.hh"

#include "GPU_batch.hh"
#include "GPU_vertex_buffer.hh"

#include "DEG_depsgraph_query.hh"

#include "ED_anim_motion_view.hh"

#include "overlay_base.hh"

namespace blender::draw::overlay {

class MotionView : Overlay {
 private:
  std::shared_ptr<const ed::motion_view::Snapshot> snapshot_;

  PassSimple paths_ps_ = {"MotionView.Paths"};
  /* In draw order: the ticks lie under the line, the points on top. */
  PassSimple::Sub *tick_ps_ = nullptr;
  PassSimple::Sub *line_ps_ = nullptr;
  PassSimple::Sub *point_ps_ = nullptr;

  /** Batches of the paths, owned until the frame is drawn. */
  Vector<BatchPtr> batches_;
  /** Which paths of the snapshot were added already (an object can be synced more than once). */
  Vector<bool> added_;

 public:
  void begin_sync(Resources &res, const State &state) final
  {
    snapshot_ = ed::motion_view::snapshot_get();
    batches_.clear();
    paths_ps_.init();
    enabled_ = snapshot_ && !snapshot_->paths.is_empty() && state.is_space_v3d() &&
               !state.hide_overlays && state.show_motion_paths() && !res.is_selection() &&
               !state.is_depth_only_drawing && BLI_thread_is_main();
    if (enabled_) {
      /* `state.scene` is the evaluated copy, the snapshot names the original. */
      const Scene *scene = state.scene ? DEG_get_original(state.scene) : nullptr;
      enabled_ = scene && scene->id.session_uid == snapshot_->scene_uid;
    }
    if (!enabled_) {
      snapshot_.reset();
      return;
    }
    added_ = Vector<bool>(snapshot_->paths.size(), false);

    PassSimple &pass = paths_ps_;
    pass.bind_ubo(OVERLAY_GLOBALS_SLOT, &res.globals_buf);
    pass.bind_ubo(DRW_CLIPPING_UBO_SLOT, &res.clip_planes_buf);
    pass.state_set(DRW_STATE_WRITE_COLOR | DRW_STATE_BLEND_ALPHA_PREMUL,
                   state.clipping_plane_count);
    tick_ps_ = &pass.sub("Ticks");
    tick_ps_->shader_set(res.shaders->motion_view_tick.get());
    line_ps_ = &pass.sub("Lines");
    line_ps_->shader_set(res.shaders->motion_view_line.get());
    point_ps_ = &pass.sub("Points");
    point_ps_->shader_set(res.shaders->motion_view_point.get());
  }

  void object_sync(Manager & /*manager*/,
                   const ObjectRef &ob_ref,
                   Resources & /*res*/,
                   const State &state) final
  {
    if (!enabled_ || ob_ref.is_dupli()) {
      return;
    }
    const Object *ob = DEG_get_original(ob_ref.object);
    for (const int i : snapshot_->paths.index_range()) {
      if (!added_[i] && snapshot_->paths[i]->object_uid == ob->id.session_uid) {
        added_[i] = true;
        path_sync(state, *snapshot_->paths[i]);
      }
    }
  }

  void draw_color_only(Framebuffer &framebuffer, Manager &manager, View &view) final
  {
    if (!enabled_) {
      return;
    }
    GPU_framebuffer_bind(framebuffer);
    manager.submit(paths_ps_, view);
    batches_.clear();
    snapshot_.reset();
  }

 private:
  static float4 theme_linear(const int color_id)
  {
    float4 color;
    ui::theme::get_color_4fv(color_id, color);
    srgb_to_linearrgb_v4(color, color);
    return color;
  }

  void path_sync(const State &state, const ed::motion_view::PathData &path)
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    const int n = int(path.positions.size());
    if (n < 1) {
      return;
    }
    /* Flag bits of the shader, see `overlay_motion_view.bsl.hh`. */
    const int current = state.cfra - path.frame_start;
    Array<float4> colors(n);
    Array<int> flags(n);
    for (const int i : IndexRange(n)) {
      const bool cached = path.flags[i] &
                          (ed::motion_view::PATH_FRAME_CACHED | ed::motion_view::PATH_FRAME_HELD);
      float4 color(path.colors[i].x, path.colors[i].y, path.colors[i].z, 1.0f);
      srgb_to_linearrgb_v4(color, color);
      /* Alpha 0 marks a frame that is not cached yet. */
      color.w = cached ? 1.0f : 0.0f;
      colors[i] = color;
      int flag = cached ? 1 : 0;
      if (settings.keys && (path.flags[i] & ed::motion_view::PATH_FRAME_KEY)) {
        flag |= 2;
      }
      if (i == current) {
        flag |= 4;
      }
      flags[i] = flag;
    }

    GPUVertFormat format = {0};
    GPU_vertformat_attr_add(&format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
    GPU_vertformat_attr_add(&format, "col", gpu::VertAttrType::SFLOAT_32_32_32_32);
    GPU_vertformat_attr_add(&format, "flag", gpu::VertAttrType::SINT_32);
    gpu::VertBuf *vbo = GPU_vertbuf_create_with_format(format);
    GPU_vertbuf_data_alloc(*vbo, n);
    GPU_vertbuf_attr_fill(vbo, 0, path.positions.data());
    GPU_vertbuf_attr_fill(vbo, 1, colors.data());
    GPU_vertbuf_attr_fill(vbo, 2, flags.data());
    batches_.append(
        make_batch(GPU_batch_create_ex(GPU_PRIM_POINTS, vbo, nullptr, GPU_BATCH_OWNS_VBO)));
    Batch *batch = batches_.last().get();

    if (settings.ticks) {
      /* 5 px to each side and 1.2 px wide at UI scale 1. #UI_SCALE_FAC and not the pixel size,
       * which only grows in whole steps. */
      tick_ps_->push_constant("count", n);
      tick_ps_->push_constant("half_length", 5.0f * UI_SCALE_FAC);
      tick_ps_->push_constant("thickness", 1.2f * UI_SCALE_FAC);
      tick_ps_->push_constant("path_alpha", settings.path_alpha);
      tick_ps_->draw_expand(batch, GPU_PRIM_TRIS, 2, 1, uint(n), 0);
    }

    if (n > 1) {
      line_ps_->push_constant("line_thickness", settings.path_thickness);
      line_ps_->push_constant("path_alpha", settings.path_alpha);
      line_ps_->draw_expand(batch, GPU_PRIM_TRIS, 2, 1, uint(n - 1), 0);
    }

    /* Point sizes follow the pixel size like those of Blender's motion paths (the shader applies
     * it): frame dot, key point, current frame. */
    const float dot = std::max(3.0f, settings.path_thickness * 1.8f);
    point_ps_->push_constant("sizes", float3(dot, dot * 2.1f, dot * 2.7f));
    point_ps_->push_constant("key_color", theme_linear(TH_VERTEX_SELECT));
    point_ps_->push_constant("current_color", theme_linear(TH_CFRAME));
    point_ps_->push_constant("path_alpha", settings.path_alpha);
    point_ps_->push_constant("show_dots", settings.dots);
    point_ps_->draw(batch, 1, uint(n), 0);
  }
};

}  // namespace blender::draw::overlay
