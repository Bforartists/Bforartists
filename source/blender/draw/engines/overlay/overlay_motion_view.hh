/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup overlay
 *
 * BFA - Motion View overlay: draws the live motion paths and onion skin ghosts. BFA-only.
 *
 * It maps to Blender's motion path overlay (`overlay_motion_path.hh`): same switches (Overlays and
 * its Motion Paths option), same colour-only pass, so the paths lie on top of the scene. The data
 * does not come from a baked `bMotionPath` but from the snapshot that the editor side publishes
 * (`ED_anim_motion_view.hh`). A path is added when its object is synced, so it follows the
 * object's visibility (local view, hidden objects, other view layers) like Blender's paths do.
 *
 * Ghosts are drawn between the scene and the overlays (#draw_ghosts) and lie behind the real
 * geometry:
 * - A mask holds the depth of everything that belongs to the subjects: meshes, hair, curves,
 *   Grease Pencil, points and what they instance. No ghost is drawn there, so a ghost never covers
 *   the character at its current frame, also in X-ray and wireframe.
 * - Every ghost gets a private depth buffer (cleared, depth pass, colour pass), so only its front
 *   layer is blended and there is no depth test between ghosts that could flicker.
 * - A fragment behind the scene depth is dropped (not in X-ray and wireframe, which have no
 *   reliable scene depth).
 * - With viewport anti-aliasing on in the Preferences the ghosts are drawn with several samples
 *   per pixel into a layer of their own that is averaged down into the overlay (supersampling, so
 *   their edges are as crisp as those of anti-aliased geometry), else straight into the overlay.
 *
 * Preferences > Viewport > Quality: Overlay Smooth Wires smooths the paths, ticks, points, axes
 * and tracers (as it does the other overlay wires), Viewport Anti-Aliasing (anything but none)
 * the edges of the ghosts.
 *
 * Line widths follow Preferences > Interface > Line Width and the UI scale
 * (#ed::motion_view::line_scale). The line shader multiplies by the pixel size itself, so it gets
 * the widths times #width_factor_.
 *
 * The cache state text is not drawn here: it is a line of the view's text at the top left
 * (#ed::motion_view::draw_view_status).
 *
 * Invariants:
 * - Main thread only, never for selection or depth-only drawing, only in views of the scene the
 *   snapshot belongs to.
 * - It only reads the immutable snapshot: no motion cache calls, no evaluation.
 * - The snapshot, the path batches and the textures are released once the frame is drawn.
 * - One GPU batch per (subject, mesh, frame) is kept between redraws and rebuilt when the version
 *   of the frame block changes. A batch a pass of this redraw borrowed is never freed before the
 *   draw. All of them are freed when Motion View is off.
 */

#pragma once

#include <map>
#include <memory>
#include <tuple>

#include "BLI_math_base.hh"
#include "BLI_math_color_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"
#include "BLI_task.hh"
#include "BLI_vector.hh"

#include "GPU_batch.hh"
#include "GPU_capabilities.hh"
#include "GPU_index_buffer.hh"
#include "GPU_vertex_buffer.hh"

#include "BKE_main.hh"

#include "DNA_particle_types.h"

#include "DEG_depsgraph_query.hh"

#include "draw_cache.hh"
#include "draw_common.hh"
#include "draw_common_c.hh"
#include "draw_manager_text.hh"
#include "draw_meshlet.hh"

#include "ED_anim_motion_path.hh"
#include "ED_anim_motion_view.hh"

#include "overlay_base.hh"
#include "overlay_grease_pencil.hh"

namespace blender::draw::overlay {

class MotionView : Overlay {
 private:
  std::shared_ptr<const ed::motion_view::Snapshot> snapshot_;

  PassSimple paths_ps_ = {"MotionView.Paths"};
  /* In draw order: the faint paths lie under all others, the ticks under the line, the points on
   * top. */
  PassSimple::Sub *faint_ps_ = nullptr;
  PassSimple::Sub *tick_ps_ = nullptr;
  PassSimple::Sub *line_ps_ = nullptr;
  PassSimple::Sub *point_ps_ = nullptr;

  /** Batches of the paths, owned until the frame is drawn. */
  Vector<BatchPtr> batches_;
  /** Which paths of the snapshot were added already (an object can be synced more than once). */
  Vector<bool> added_;
  /** The Overlay Smooth Wires preference. */
  bool smooth_wire_ = false;
  /** #ed::motion_view::line_scale without the pixel size the shaders apply. */
  float width_factor_ = 1.0f;

  /* Ghosts. */

  /* Not a simple pass: the Grease Pencil draw function only takes this sub-pass type. */
  PassMain mask_ps_ = {"MotionView.Mask"};
  PassMain::Sub *mask_mesh_ps_ = nullptr;
  PassMain::Sub *mask_curves_ps_ = nullptr;
  PassMain::Sub *mask_points_ps_ = nullptr;
  PassMain::Sub *mask_gpencil_ps_ = nullptr;
  PassSimple ghost_ps_ = {"MotionView.Ghosts"};
  PassSimple resolve_ps_ = {"MotionView.GhostResolve"};
  TextureFromPool ghost_color_tx_ = {"motion_view_ghost_color_tx"};
  Framebuffer resolve_fb_ = {"motion_view.resolve_fb"};
  bool resolve_ = false;
  /** The depth fade of the rotation display of one path (#depth_fade_factor in the shader). */
  struct DepthFade {
    /** The path points that show some of the display. */
    Vector<float3> points;
    /** Diagonal of their bounds. */
    float size = 0.0f;
    /** The push constant of the draws, set for the view before the pass is submitted. */
    float4 value = float4(0.0f);
  };
  /** One per path with rotation display. Pointers, the pass keeps the address of each value. */
  Vector<std::unique_ptr<DepthFade>> depth_fades_;

  /** Focus on Active: opacity of a faint path as a share of the path opacity, and its width as a
   * share of the path width (never below one line). */
  static constexpr float FAINT_ALPHA = 0.35f;
  static constexpr float FAINT_WIDTH = 0.6f;
  /** Line width of the rotation axes and their tracers, before #width_factor_. */
  static constexpr float ROTATION_LINE_WIDTH = 2.0f;
  /** Ghost samples per viewport pixel along each axis, more than one only with anti-aliasing. */
  int supersample_ = 1;
  /** Four samples a pixel: the ghost layer and its depth take four times the memory of a viewport
   * sized one while they are drawn. */
  static constexpr int SUPERSAMPLE = 2;
  /** Larger regions are drawn with one sample: at 4K the two supersampled textures would take
   * about 400 MB of GPU memory, and their pixels are small enough to need it less. */
  static constexpr int64_t SUPERSAMPLE_MAX_PIXELS = 4 * 1024 * 1024;
  TextureFromPool ghost_depth_tx_ = {"motion_view_ghost_depth_tx"};
  TextureFromPool mask_tx_ = {"motion_view_mask_depth_tx"};
  Framebuffer ghost_fb_ = {"motion_view.ghost_fb"};
  Framebuffer mask_fb_ = {"motion_view.mask_fb"};
  bool ghosts_enabled_ = false;
  /** The evaluated objects of #Snapshot::mask_uids in this view's depsgraph, for this redraw. */
  Vector<const Object *> mask_objects_;
  /** `ID::session_uid` of the objects of this view: only their ghosts are drawn. */
  Set<uint32_t> synced_;
  /** Non-owning wrappers of the cached ghost batches, valid until the frame is drawn. */
  Vector<BatchPtr> ghost_wrappers_;

  /* GPU cache of the ghost meshes, kept between redraws. */

  struct MeshKey {
    uint64_t subject = 0;
    int mesh = 0;
    int frame = 0;
    bool operator<(const MeshKey &o) const
    {
      return std::tie(subject, mesh, frame) < std::tie(o.subject, o.mesh, o.frame);
    }
  };
  struct MeshGpu {
    /** #motion_cache::MeshFrames::version the batch was made from. */
    uint64_t version = 0;
    uint32_t topology = 0;
    /** Owns its vertex buffer, the index buffer is the one of #topologies_. Null: not drawable. */
    gpu::Batch *batch = nullptr;
    int64_t bytes = 0;
    uint64_t last_used = 0;
  };
  /** Subject, mesh, topology id. */
  using TopologyKey = std::tuple<uint64_t, int, uint32_t>;
  struct TopologyGpu {
    /** Null: the triangles do not fit the vertex count. */
    gpu::IndexBuf *ibo = nullptr;
    int max_index = -1;
    int64_t bytes = 0;
    uint64_t last_used = 0;
  };
  std::map<MeshKey, MeshGpu> meshes_;
  std::map<TopologyKey, TopologyGpu> topologies_;
  int64_t gpu_bytes_ = 0;
  uint64_t sync_counter_ = 0;
  int64_t built_bytes_ = 0;
  bool pending_builds_ = false;

  /** Bytes of the GPU cache of one view above which the least recently used batches go. */
  static constexpr int64_t GPU_BUDGET = int64_t(192) * 1024 * 1024;
  /** Bytes of batches built per redraw, more follow with the next one so no redraw takes long.
   * Bytes and not a number of batches: a character of many small meshes would appear in pieces. */
  static constexpr int64_t BUILD_BYTES_PER_DRAW = int64_t(16) * 1024 * 1024;
  /** Position and packed normal of one ghost vertex. */
  static constexpr int64_t VERT_BYTES = sizeof(float3) + sizeof(uint32_t);

 public:
  ~MotionView()
  {
    clear_cache();
  }

  void begin_sync(Resources &res, const State &state) final
  {
    snapshot_ = ed::motion_view::snapshot_get();
    batches_.clear();
    depth_fades_.clear();
    ghost_wrappers_.clear();
    mask_objects_.clear();
    synced_.clear();
    paths_ps_.init();
    mask_ps_.init();
    ghost_ps_.init();
    ghosts_enabled_ = false;
    if (BLI_thread_is_main() && !res.is_selection() && !state.is_depth_only_drawing) {
      /* Motion View off: give the GPU memory back. */
      if (!snapshot_ || !snapshot_->settings.ghosts) {
        clear_cache();
      }
      else {
        sync_counter_++;
        evict_cache();
      }
    }
    enabled_ = snapshot_ && state.is_space_v3d() && !state.hide_overlays &&
               state.show_motion_paths() && !res.is_selection() && !state.is_depth_only_drawing &&
               BLI_thread_is_main();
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
    smooth_wire_ = (U.gpu_flag & USER_GPU_FLAG_OVERLAY_SMOOTH_WIRE) != 0;
    width_factor_ = ed::motion_view::line_scale() / std::max(U.pixelsize, 1e-3f);
    edit_label_sync(state);
    ghosts_enabled_ = !snapshot_->ghosts.is_empty();
    if (ghosts_enabled_) {
      mask_sync(res, state);
    }

    PassSimple &pass = paths_ps_;
    pass.bind_ubo(OVERLAY_GLOBALS_SLOT, &res.globals_buf);
    pass.bind_ubo(DRW_CLIPPING_UBO_SLOT, &res.clip_planes_buf);
    pass.state_set(DRW_STATE_WRITE_COLOR | DRW_STATE_BLEND_ALPHA_PREMUL,
                   state.clipping_plane_count);
    faint_ps_ = &pass.sub("Faint");
    faint_ps_->shader_set(res.shaders->motion_view_line.get());
    tick_ps_ = &pass.sub("Ticks");
    tick_ps_->shader_set(res.shaders->motion_view_tick.get());
    line_ps_ = &pass.sub("Lines");
    line_ps_->shader_set(res.shaders->motion_view_line.get());
    point_ps_ = &pass.sub("Points");
    point_ps_->shader_set(res.shaders->motion_view_point.get());
  }

  void object_sync(Manager &manager,
                   const ObjectRef &ob_ref,
                   Resources &res,
                   const State &state) final
  {
    if (!enabled_) {
      return;
    }
    /* An instance belongs to what makes it (#ObjectRef::is_active looks at the instancer), so a
     * prop instanced on a bone is masked and an instance of the character elsewhere is not. */
    if (ghosts_enabled_ && std::any_of(mask_objects_.begin(),
                                       mask_objects_.end(),
                                       [&](const Object *ob) { return ob_ref.is_active(ob); }))
    {
      mask_object_sync(manager, ob_ref, res, state);
    }
    if (ob_ref.is_dupli()) {
      return;
    }
    const Object *ob = DEG_get_original(ob_ref.object);
    synced_.add(ob->id.session_uid);
    for (const int i : snapshot_->paths.index_range()) {
      if (!added_[i] && snapshot_->paths[i]->object_uid == ob->id.session_uid) {
        added_[i] = true;
        path_sync(
            state, *snapshot_->paths[i], snapshot_->focus.is_empty() ? 1.0f : snapshot_->focus[i]);
      }
    }
  }

  /** Ghosts: called when the scene depth is final and before the overlays are drawn. */
  void draw_ghosts(Resources &res, const State &state, Manager &manager, View &view)
  {
    if (!enabled_ || !ghosts_enabled_) {
      return;
    }
    GPU_debug_group_begin("MotionViewGhosts");
    const int2 size = int2(res.depth_tx.size());
    const bool fits = math::reduce_max(size) * SUPERSAMPLE <= GPU_max_texture_size() &&
                      int64_t(size.x) * size.y <= SUPERSAMPLE_MAX_PIXELS;
    supersample_ = (U.viewport_aa != SCE_DISPLAY_AA_OFF && fits) ? SUPERSAMPLE : 1;
    ghost_sync(res, state, view);

    const eGPUTextureUsage usage = GPU_TEXTURE_USAGE_SHADER_READ | GPU_TEXTURE_USAGE_ATTACHMENT;
    ghost_depth_tx_.acquire_2d(
        size * supersample_, gpu::TextureFormat::SFLOAT_32_DEPTH_UINT_8, usage);
    mask_tx_.acquire_2d(size, gpu::TextureFormat::SFLOAT_32_DEPTH_UINT_8, usage);
    if (resolve_) {
      ghost_color_tx_.acquire_2d(size * supersample_, gpu::TextureFormat::SRGBA_8_8_8_8, usage);
      ghost_fb_.ensure(GPU_ATTACHMENT_TEXTURE(ghost_depth_tx_),
                       GPU_ATTACHMENT_TEXTURE(ghost_color_tx_));
      resolve_fb_.ensure(GPU_ATTACHMENT_NONE, GPU_ATTACHMENT_TEXTURE(res.overlay_tx));
    }
    else {
      ghost_fb_.ensure(GPU_ATTACHMENT_TEXTURE(ghost_depth_tx_),
                       GPU_ATTACHMENT_TEXTURE(res.overlay_tx));
    }
    mask_fb_.ensure(GPU_ATTACHMENT_TEXTURE(mask_tx_));

    manager.submit(mask_ps_, view);
    manager.submit(ghost_ps_, view);
    if (resolve_) {
      manager.submit(resolve_ps_, view);
      ghost_color_tx_.release();
    }

    ghost_depth_tx_.release();
    mask_tx_.release();
    ghost_wrappers_.clear();
    GPU_debug_group_end();

    if (pending_builds_) {
      DRW_viewport_request_redraw();
    }
  }

  void draw_color_only(Framebuffer &framebuffer, Manager &manager, View &view) final
  {
    if (!enabled_) {
      return;
    }
    if (!snapshot_->paths.is_empty()) {
      GPU_framebuffer_bind(framebuffer);
      depth_fade_update(view);
      manager.submit(paths_ps_, view);
    }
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

  /**
   * A batch of points, all three path shaders read this layout. The line and point shaders move a
   * point along its \a dirs by the screen size of the rotation axes (#axis_pixels in the draws),
   * so the tips of the axes and the tracers are computed by the same code and fit in every view.
   * Empty \a dirs: the points stay where they are.
   */
  Batch *points_batch(const Span<float3> positions,
                      const Span<float4> colors,
                      const Span<int> flags,
                      const Span<float3> dirs = {})
  {
    GPUVertFormat format = {0};
    GPU_vertformat_attr_add(&format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
    GPU_vertformat_attr_add(&format, "col", gpu::VertAttrType::SFLOAT_32_32_32_32);
    GPU_vertformat_attr_add(&format, "flag", gpu::VertAttrType::SINT_32);
    GPU_vertformat_attr_add(&format, "dir", gpu::VertAttrType::SFLOAT_32_32_32);
    gpu::VertBuf *vbo = GPU_vertbuf_create_with_format(format);
    GPU_vertbuf_data_alloc(*vbo, uint(positions.size()));
    GPU_vertbuf_attr_fill(vbo, 0, positions.data());
    GPU_vertbuf_attr_fill(vbo, 1, colors.data());
    GPU_vertbuf_attr_fill(vbo, 2, flags.data());
    const Array<float3> no_dirs(dirs.is_empty() ? positions.size() : 0, float3(0.0f));
    GPU_vertbuf_attr_fill(vbo, 3, dirs.is_empty() ? no_dirs.data() : dirs.data());
    batches_.append(
        make_batch(GPU_batch_create_ex(GPU_PRIM_POINTS, vbo, nullptr, GPU_BATCH_OWNS_VBO)));
    return batches_.last().get();
  }

  /** \a depth_fade is null for everything but the rotation display. */
  void line_draw(PassSimple::Sub &pass,
                 Batch *batch,
                 const int points,
                 const float thickness,
                 const float alpha,
                 const DepthFade *depth_fade = nullptr)
  {
    if (points < 2) {
      return;
    }
    pass.push_constant("line_thickness", thickness * width_factor_);
    pass.push_constant("path_alpha", alpha);
    pass.push_constant("smooth_wire", smooth_wire_);
    pass.push_constant("axis_pixels", axis_pixels());
    depth_fade_bind(pass, depth_fade);
    pass.draw_expand(batch, GPU_PRIM_TRIS, 2, 1, uint(points - 1), 0);
  }

  /** The key marks of the selected keys alone, in the selection colour. A path that is not drawn
   * in full keeps them: a key drag moves selected keys, the artist has to see which. \a flags
   * carry the selection only where it is shown at all (not with Keyframes off or in a read-only
   * view). */
  void selected_marks_sync(const ed::motion_view::PathData &path,
                           const Span<float4> colors,
                           const Span<int> flags,
                           const float4 &sizes)
  {
    Vector<float3> positions;
    Vector<float4> mark_colors;
    Vector<int> mark_flags;
    for (const int i : flags.index_range()) {
      if ((flags[i] & 16) && (flags[i] & 2)) {
        positions.append(path.positions[i]);
        mark_colors.append(colors[i]);
        /* Cached, key, selected, editable: not the current or the hovered frame. */
        mark_flags.append(flags[i] & (1 | 2 | 16 | 32));
      }
    }
    if (positions.is_empty()) {
      return;
    }
    points_draw(points_batch(positions, mark_colors, mark_flags),
                int(positions.size()),
                sizes,
                snapshot_->settings.path_alpha,
                false);
  }

  /** The sizes of the frame dot, the key point and their two hover states. */
  float4 point_sizes() const
  {
    /* Key points are the size of the vertices of curve Edit Mode (the theme's Vertex Size), the
     * frame dots stay smaller than them. The shader applies the pixel size, like for Blender's
     * motion paths. */
    const float key = 2.0f *
                      std::max(1.0f,
                               ui::theme::get_value_f(TH_VERTEX_SIZE) * float(M_SQRT2) * 0.5f);
    const float dot = std::min(std::max(3.0f, snapshot_->settings.path_thickness * 1.8f),
                               key * 0.72f);
    return float4(dot, key, std::max(key * 1.5f, dot * 2.7f), std::max(key * 1.8f, dot * 3.4f));
  }

  /** \a focus: how much of the path is drawn (#ed::motion_view::Snapshot::focus). A faint path is
   * its line and the marks of its selected keys, no batch and no draw is made for the rest. */
  void path_sync(const State &state, const ed::motion_view::PathData &path, const float focus)
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    const int n = int(path.positions.size());
    if (n < 1) {
      return;
    }
    /* Flag bits of the shader, see `overlay_motion_view.bsl.hh`. */
    const int current = state.cfra - path.frame_start;
    /* Read-only paths (#ed::motion_view::view_edits_motion): the key marks stay, for the timing,
     * but unlit, without selection or hover. */
    const bool edits = ed::motion_view::view_edits_motion(*state.v3d);
    const bool hovered_path = edits && path.subject_id == snapshot_->hover_subject &&
                              path.label == snapshot_->hover_label;
    const int hovered = hovered_path ? snapshot_->hover_frame - path.frame_start : -1;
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
      if (edits && settings.keys && (path.flags[i] & ed::motion_view::PATH_FRAME_SELECTED)) {
        flag |= 16;
      }
      /* The plain colour of a key that can be edited, also where the view is read-only. */
      if (!edits || (settings.path_edit && path.editable)) {
        flag |= 32;
      }
      if (i == hovered) {
        flag |= 8;
      }
      flags[i] = flag;
    }
    if (path.still) {
      still_sync(state, path, colors, flags, focus, hovered);
      return;
    }
    Batch *batch = points_batch(path.positions, colors, flags);

    if (focus <= 0.0f) {
      line_draw(*faint_ps_,
                batch,
                n,
                std::max(1.0f, settings.path_thickness * FAINT_WIDTH),
                settings.path_alpha * FAINT_ALPHA);
      if (path.has_selected_keys) {
        selected_marks_sync(path, colors, flags, point_sizes());
      }
      return;
    }
    /* On the way up or down the line goes from faint to full, what only a full path has fades in.
     */
    const float alpha = settings.path_alpha * focus;

    if (settings.ticks) {
      /* 5 px to each side and 1.2 px wide at UI scale 1. The length is a size and follows the UI
       * scale, the width is a line width. */
      tick_ps_->push_constant("count", n);
      tick_ps_->push_constant("half_length", 5.0f * UI_SCALE_FAC);
      tick_ps_->push_constant("thickness", 1.2f * ed::motion_view::line_scale());
      tick_ps_->push_constant("path_alpha", alpha);
      tick_ps_->push_constant("smooth_wire", smooth_wire_);
      tick_ps_->draw_expand(batch, GPU_PRIM_TRIS, 2, 1, uint(n), 0);
    }

    line_draw(*line_ps_,
              batch,
              n,
              math::interpolate(std::max(1.0f, settings.path_thickness * FAINT_WIDTH),
                                settings.path_thickness,
                                focus),
              settings.path_alpha * math::interpolate(FAINT_ALPHA, 1.0f, focus));

    const float4 sizes = point_sizes();
    points_draw(batch, n, sizes, alpha, settings.dots);
    /* On the way up or down the marks of the selected keys keep their strength. */
    if (focus < 1.0f && path.has_selected_keys) {
      selected_marks_sync(path, colors, flags, sizes);
    }

    const DepthFade *depth_fade = depth_fade_add(state, path, flags, hovered);
    axis_tracers_sync(state, path, flags, hovered, sizes, alpha, depth_fade);
    axes_sync(state, path, flags, hovered, alpha, depth_fade);
  }

  /**
   * A path that rests in one place (#PathData::still): a line and ticks of no length would show
   * nothing (or noise), so it is one point. It stands for all its frames: with the mark of a key
   * when the range holds one (the hovered, else a selected, else the one of the current frame,
   * else the first), else as a frame dot, also with Frame Dots off, or nothing would be left of
   * the path. A faint one is see-through, with the mark of a selected key only. The rotation
   * display comes on top as for any path.
   */
  void still_sync(const State &state,
                  const ed::motion_view::PathData &path,
                  const Span<float4> colors,
                  const Span<int> flags,
                  const float focus,
                  const int hovered)
  {
    const int n = int(flags.size());
    const int current = state.cfra - path.frame_start;
    int shown = -1;
    int best = INT_MAX;
    for (const int i : IndexRange(n)) {
      if (!(flags[i] & 1)) {
        continue;
      }
      /* Lower is better. */
      const int rank = !(flags[i] & 2) ? (i == current ? 5 : 6) :
                       i == hovered    ? 1 :
                       (flags[i] & 16) ? 2 :
                       i == current    ? 3 :
                                         4;
      if (rank < best) {
        best = rank;
        shown = i;
      }
    }
    if (shown < 0) {
      return;
    }
    /* The current frame colour only for a dot: a key keeps the key or selection colour. */
    int flag = flags[shown] & ((flags[shown] & 2) ? ~4 : ~0);
    if (hovered >= 0) {
      flag |= 8;
    }
    float alpha = snapshot_->settings.path_alpha;
    if (!(flag & 16)) {
      alpha *= math::interpolate(FAINT_ALPHA, 1.0f, focus);
      flag &= (focus > 0.0f) ? ~0 : ~2;
    }
    const float3 position[1] = {path.positions[shown]};
    const float4 color[1] = {colors[shown]};
    const int point_flag[1] = {flag};
    const float4 sizes = point_sizes();
    points_draw(points_batch(position, color, point_flag), 1, sizes, alpha, true);
    if (focus <= 0.0f) {
      return;
    }
    const float full_alpha = snapshot_->settings.path_alpha * focus;
    const DepthFade *depth_fade = depth_fade_add(state, path, flags, hovered);
    axis_tracers_sync(state, path, flags, hovered, sizes, full_alpha, depth_fade);
    axes_sync(state, path, flags, hovered, full_alpha, depth_fade);
  }

  /** Every draw sets the constant: it stays on the sub pass from the draw before. */
  static void depth_fade_bind(PassSimple::Sub &pass, const DepthFade *depth_fade)
  {
    if (depth_fade) {
      pass.push_constant("depth_fade", &depth_fade->value);
    }
    else {
      pass.push_constant("depth_fade", float4(0.0f));
    }
  }

  /**
   * The points over whose depth range the rotation display of a path fades: every frame that the
   * rotation display can be seen at, so the fade does not change with what is drawn there (tracers
   * on or off, the hovered key). Null without rotation display.
   */
  const DepthFade *depth_fade_add(const State &state,
                                  const ed::motion_view::PathData &path,
                                  const Span<int> flags,
                                  const int hovered)
  {
    if (!snapshot_->settings.rotation_axes || path.axes.size() != path.positions.size()) {
      return nullptr;
    }
    std::unique_ptr<DepthFade> depth_fade = std::make_unique<DepthFade>();
    float3 min(FLT_MAX);
    float3 max(-FLT_MAX);
    for (const int i : path.positions.index_range()) {
      if ((flags[i] & 1) && rotation_fade(state, path, hovered, i) > 0.0f) {
        const float3 &co = path.positions[i];
        depth_fade->points.append(co);
        min = math::min(min, co);
        max = math::max(max, co);
      }
    }
    if (depth_fade->points.is_empty()) {
      return nullptr;
    }
    depth_fade->size = math::distance(min, max);
    depth_fades_.append(std::move(depth_fade));
    return depth_fades_.last().get();
  }

  /**
   * The nearest and farthest depth in \a view, cheap enough for every redraw, so nothing is
   * rebuilt when the view moves. A path seen flat-on has no depth to show: the fade sets in
   * gradually while the depth range grows from 2 to 15 percent of the path's size, so nothing pops
   * while orbiting.
   */
  void depth_fade_update(const View &view)
  {
    const float4x4 &viewmat = view.viewmat();
    const float3 to_viewer(viewmat[0][2], viewmat[1][2], viewmat[2][2]);
    for (std::unique_ptr<DepthFade> &depth_fade : depth_fades_) {
      float near = FLT_MAX;
      float far = -FLT_MAX;
      for (const float3 &co : depth_fade->points) {
        const float depth = -(math::dot(to_viewer, co) + viewmat[3][2]);
        near = std::min(near, depth);
        far = std::max(far, depth);
      }
      const float range = far - near;
      const float share = depth_fade->size > 0.0f ? range / depth_fade->size : 0.0f;
      const float t = math::clamp((share - 0.02f) / 0.13f, 0.0f, 1.0f);
      const float strength = t * t * (3.0f - 2.0f * t);
      depth_fade->value = strength > 0.0f ? float4(near, 1.0f / range, strength, 0.0f) :
                                            float4(0.0f);
    }
  }

  /** Which of the local axes are shown (#Settings::rotation_axis_x and so on). */
  bool axis_shown(const int axis) const
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    return axis == 0 ? settings.rotation_axis_x :
           axis == 1 ? settings.rotation_axis_y :
                       settings.rotation_axis_z;
  }

  /** The length of the rotation axes in pixels, the tracers run through their tips. */
  float axis_pixels() const
  {
    return snapshot_->settings.rotation_axes_size * UI_SCALE_FAC;
  }

  /**
   * The opacity of the rotation display at frame \a i of a path, for the axes and the tracers
   * alike. With "Around Frame" it falls off in a straight line with the distance from the current
   * frame or the hovered one (-1: none), like the far onion skins fade, and is zero just past
   * #Settings::rotation_frames.
   */
  float rotation_fade(const State &state,
                      const ed::motion_view::PathData &path,
                      const int hovered,
                      const int i) const
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    if (settings.rotation_range != ed::motion_view::ROTATION_RANGE_AROUND) {
      return 1.0f;
    }
    int distance = std::abs(i - (state.cfra - path.frame_start));
    if (hovered >= 0) {
      distance = std::min(distance, std::abs(i - hovered));
    }
    return std::max(0.0f, 1.0f - float(distance) / float(settings.rotation_frames + 1));
  }

  /**
   * The frames of a path of \a n frames that the tracers can show, in order: all of them along the
   * whole path, else the windows around the current and the hovered frame (-1: none), so that long
   * paths cost no more than the part that is seen. Each window keeps the frame without opacity
   * (#rotation_fade) on both sides, which also keeps the line of one window from joining the next.
   */
  Vector<int> tracer_frames(const State &state,
                            const ed::motion_view::PathData &path,
                            const int hovered) const
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    const int n = int(path.positions.size());
    const bool around = settings.rotation_range == ed::motion_view::ROTATION_RANGE_AROUND;
    const int current = state.cfra - path.frame_start;
    const int other = hovered >= 0 ? hovered : current;
    const int reach = around ? settings.rotation_frames + 1 : n;
    const int centers[2] = {around ? std::min(current, other) : 0,
                            around ? std::max(current, other) : 0};
    Vector<int> frames;
    int next = 0;
    for (const int center : centers) {
      for (int i = std::max(next, center - reach); i <= std::min(n - 1, center + reach); i++) {
        frames.append(i);
        next = i + 1;
      }
    }
    return frames;
  }

  /**
   * The traced axis tips: one line per shown axis, as wide as the axes, with a dot where the tip
   * is now. All axes of a path share one batch, so a path costs one line and one point draw for
   * them. A frame with no opacity (#rotation_fade) ends the line: the line shader draws no
   * segment that ends there. Only the snapshot is read, so this costs nothing while nothing
   * changes.
   */
  void axis_tracers_sync(const State &state,
                         const ed::motion_view::PathData &path,
                         const Span<int> flags,
                         const int hovered,
                         const float4 &sizes,
                         const float alpha,
                         const DepthFade *depth_fade)
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    const int n = int(path.positions.size());
    if (!settings.rotation_axes || !settings.axis_tracers || path.axes.size() != n) {
      return;
    }
    const Vector<int> frames = tracer_frames(state, path, hovered);
    if (frames.is_empty()) {
      return;
    }
    const float4 axis_colors[3] = {
        theme_linear(TH_AXIS_X), theme_linear(TH_AXIS_Y), theme_linear(TH_AXIS_Z)};
    Vector<float3> positions;
    Vector<float3> dirs;
    Vector<float4> colors;
    Vector<int> tracer_flags;
    for (const int axis : IndexRange(3)) {
      if (!axis_shown(axis)) {
        continue;
      }
      const bool by_path = path.tracer_colors[axis].size() == n;
      for (const int j : frames.index_range()) {
        const int i = frames[j];
        float4 color = axis_colors[axis];
        if (by_path) {
          const float3 &display = path.tracer_colors[axis][i];
          color = float4(display.x, display.y, display.z, 1.0f);
          srgb_to_linearrgb_v4(color, color);
        }
        color.w = (flags[i] & 1) ? rotation_fade(state, path, hovered, i) : 0.0f;
        positions.append(path.positions[i]);
        dirs.append(path.axes[i][axis]);
        colors.append(color);
        tracer_flags.append(flags[i] & (1 | 4));
      }
      /* A point without opacity and without a frame ends the line of one axis, as between the
       * axes of #axes_sync: the next one must not be joined to it. */
      positions.append(path.positions[frames.last()]);
      dirs.append(float3(0.0f));
      colors.append(float4(0.0f));
      tracer_flags.append(0);
    }
    if (positions.is_empty()) {
      return;
    }
    const int points = int(positions.size());
    Batch *batch = points_batch(positions, colors, tracer_flags, dirs);
    line_draw(*line_ps_, batch, points, ROTATION_LINE_WIDTH, alpha, depth_fade);
    points_draw(
        batch, points, float4(sizes.x, sizes.y, sizes.y, sizes.y), alpha, false, depth_fade);
  }

  void points_draw(Batch *batch,
                   const int points,
                   const float4 &sizes,
                   const float alpha,
                   const bool dots,
                   const DepthFade *depth_fade = nullptr)
  {
    float4 hover_color = theme_linear(TH_GIZMO_HI);
    hover_color.w = 1.0f;
    point_ps_->push_constant("sizes", sizes);
    point_ps_->push_constant("hover_color", hover_color);
    point_ps_->push_constant("key_color", theme_linear(TH_VERTEX));
    point_ps_->push_constant("selected_color", theme_linear(TH_VERTEX_SELECT));
    point_ps_->push_constant("current_color", theme_linear(TH_CFRAME));
    point_ps_->push_constant("path_alpha", alpha);
    point_ps_->push_constant("axis_pixels", axis_pixels());
    point_ps_->push_constant("show_dots", dots);
    point_ps_->push_constant("smooth_wire", smooth_wire_);
    depth_fade_bind(*point_ps_, depth_fade);
    point_ps_->draw(batch, 1, uint(points), 0);
  }

  /**
   * The rotation axes at the key points, the current and the hovered frame: three lines in the
   * theme's axis colours, #axis_pixels long at their point. The current frame always has them:
   * with "Around Frame" there may be no key near it, and nothing would show. They share the line
   * shader and its offset with the tracers: a third point without opacity after each axis ends its
   * segment.
   */
  void axes_sync(const State &state,
                 const ed::motion_view::PathData &path,
                 const Span<int> flags,
                 const int hovered,
                 const float path_alpha,
                 const DepthFade *depth_fade)
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    if (!settings.rotation_axes || path.axes.size() != path.positions.size()) {
      return;
    }
    const float4 axis_colors[3] = {
        theme_linear(TH_AXIS_X), theme_linear(TH_AXIS_Y), theme_linear(TH_AXIS_Z)};
    const int current = state.cfra - path.frame_start;
    Vector<float3> positions;
    Vector<float3> dirs;
    Vector<float4> colors;
    for (const int i : path.positions.index_range()) {
      if (!(flags[i] & 1) ||
          (!ELEM(i, current, hovered) && !(path.flags[i] & ed::motion_view::PATH_FRAME_KEY)))
      {
        continue;
      }
      const float alpha = rotation_fade(state, path, hovered, i);
      if (alpha <= 0.0f) {
        continue;
      }
      const float3 &co = path.positions[i];
      for (const int axis : IndexRange(3)) {
        if (!axis_shown(axis)) {
          continue;
        }
        float4 color = axis_colors[axis];
        color.w = alpha;
        positions.extend({co, co, co});
        dirs.extend({float3(0.0f), path.axes[i][axis], float3(0.0f)});
        colors.extend({color, color, float4(0.0f)});
      }
    }
    if (positions.is_empty()) {
      return;
    }
    const Array<int> point_flags(positions.size(), 1);
    Batch *batch = points_batch(positions, colors, point_flags, dirs);
    line_draw(
        *line_ps_, batch, int(positions.size()), ROTATION_LINE_WIDTH, path_alpha, depth_fade);
  }

  /* -------------------------------------------------------------------- */

  /** The frame of a running path edit, above its point. */
  void edit_label_sync(const State &state)
  {
    const std::string &label = snapshot_->edit_label;
    if (!label.empty() && state.show_text) {
      uchar4 text_color;
      ui::theme::get_color_3ubv(TH_TEXT_HI, text_color);
      text_color.w = 255;
      DRW_text_cache_add(state.dt,
                         snapshot_->edit_label_position,
                         label.c_str(),
                         label.size(),
                         0,
                         short(14.0f * UI_SCALE_FAC),
                         DRW_TEXT_CACHE_GLOBALSPACE,
                         text_color,
                         true,
                         true);
    }
  }

  /** The mask pass is filled by #object_sync. */
  void mask_sync(Resources &res, const State &state)
  {
    Set<uint32_t> uids;
    uids.add_multiple(snapshot_->mask_uids);
    for (Object &ob : DEG_get_bmain(state.depsgraph)->objects) {
      if (uids.contains(ob.id.session_uid)) {
        mask_objects_.append(DEG_get_evaluated(state.depsgraph, &ob));
      }
    }
    PassMain &pass = mask_ps_;
    pass.framebuffer_set(&mask_fb_);
    pass.clear_depth(1.0f);
    pass.bind_ubo(OVERLAY_GLOBALS_SLOT, &res.globals_buf);
    pass.bind_ubo(DRW_CLIPPING_UBO_SLOT, &res.clip_planes_buf);
    pass.state_set(DRW_STATE_WRITE_DEPTH | DRW_STATE_DEPTH_LESS_EQUAL, state.clipping_plane_count);
    res.select_bind(pass);
    mask_mesh_ps_ = &pass.sub("Mesh");
    mask_mesh_ps_->shader_set(res.shaders->depth_mesh.get());
    mask_curves_ps_ = &pass.sub("Curves");
    mask_curves_ps_->shader_set(res.shaders->depth_curves.get());
    mask_points_ps_ = &pass.sub("Points");
    mask_points_ps_->shader_set(res.shaders->depth_pointcloud.get());
    mask_gpencil_ps_ = &pass.sub("GreasePencil");
    mask_gpencil_ps_->shader_set(res.shaders->depth_grease_pencil.get());
  }

  /** The same draws as the depth prepass (`overlay_prepass.hh`), which does not run in X-ray and
   * can't be limited to some objects. */
  void mask_object_sync(Manager &manager,
                        const ObjectRef &ob_ref,
                        Resources &res,
                        const State &state)
  {
    Object *ob = ob_ref.object;
    if (!state.skip_particles && !ob_ref.is_range()) {
      for (ParticleSystem &psys : ob->particlesystem) {
        const ParticleSettings *part = psys.part;
        const int draw_as = (part->draw_as == PART_DRAW_REND) ? part->ren_as : part->draw_as;
        if (draw_as == PART_DRAW_PATH && DRW_object_is_visible_psys_in_active_context(ob, &psys)) {
          const ResourceHandleRange handle = manager.resource_handle_for_psys(
              ob_ref, ob_ref.particles_matrix());
          mask_mesh_ps_->draw(DRW_cache_particles_get_hair(ob, &psys, nullptr), handle);
        }
      }
    }
    switch (ob->type) {
      case OB_MESH:
        if (Batch *geometry = DRW_cache_object_surface_get(ob)) {
          mask_mesh_ps_->draw(geometry, manager.unique_handle(ob_ref));
        }
        break;
      case OB_CURVES: {
        const char *error = nullptr;
        if (Batch *geometry = curves_sub_pass_setup(*mask_curves_ps_, state.scene, ob, error)) {
          mask_curves_ps_->draw(geometry, manager.unique_handle(ob_ref));
        }
        break;
      }
      case OB_POINTCLOUD: {
        const ResourceHandleRange handle = manager.unique_handle(ob_ref);
        if (Batch *geometry = pointcloud_sub_pass_setup(*mask_points_ps_, ob_ref, handle)) {
          mask_points_ps_->draw(geometry, handle);
        }
        break;
      }
      case OB_GREASE_PENCIL:
        GreasePencil::draw_grease_pencil(
            res, *mask_gpencil_ps_, state.scene, ob, manager.unique_handle(ob_ref));
        break;
      default:
        break;
    }
  }

  /** The theme's before and after frame colour, unless it is too dark to read as a ghost (the
   * default theme has them near black). */
  float4 side_color(const int color_id, const float3 &fallback) const
  {
    const ed::motion_view::Settings &settings = snapshot_->settings;
    float4 color;
    ui::theme::get_color_4fv(color_id, color);
    if (settings.ghost_custom_colors || std::max({color.x, color.y, color.z}) < 0.2f) {
      color = float4(fallback.x, fallback.y, fallback.z, 1.0f);
    }
    srgb_to_linearrgb_v4(color, color);
    return color;
  }

  void ghost_sync(Resources &res, const State &state, const View &view)
  {
    built_bytes_ = 0;
    pending_builds_ = false;

    /* The pass may hold the ghosts of an earlier view of this redraw. */
    PassSimple &pass = ghost_ps_;
    pass.init();
    pass.framebuffer_set(&ghost_fb_);
    resolve_ = supersample_ > 1;
    if (resolve_) {
      pass.clear_color(float4(0.0f));
    }
    pass.bind_ubo(OVERLAY_GLOBALS_SLOT, &res.globals_buf);
    pass.bind_ubo(DRW_CLIPPING_UBO_SLOT, &res.clip_planes_buf);
    pass.shader_set(res.shaders->motion_view_ghost.get());
    pass.bind_texture("scene_depth_tx", &res.depth_tx);
    pass.bind_texture("mask_tx", &mask_tx_);
    const bool persp = view.is_persp();
    pass.push_constant("is_persp", persp);
    pass.push_constant("camera", persp ? state.camera_position : state.camera_forward);
    /* A fraction of the view distance: 1 cm at 5 m, above the depth precision of the default clip
     * start up to about 100 m. A fixed screen depth tolerance would grow with the square of the
     * distance and show ghosts through objects in front of them. */
    pass.push_constant("scene_tolerance", 0.002f);
    pass.push_constant("use_scene_test", !(state.xray_enabled || state.is_wireframe_mode));
    pass.push_constant("use_mask", !mask_objects_.is_empty());
    /* Edges of the wireframe shading are lines of about two UI pixels centred on the edge. */
    const int mask_radius = state.is_wireframe_mode ? 1 + int(std::ceil(U.pixelsize)) : 1;
    pass.push_constant("mask_radius", mask_radius);
    pass.push_constant("supersample", supersample_);
    if (resolve_) {
      resolve_ps_.init();
      resolve_ps_.framebuffer_set(&resolve_fb_);
      resolve_ps_.state_set(DRW_STATE_WRITE_COLOR | DRW_STATE_BLEND_ALPHA_PREMUL);
      resolve_ps_.shader_set(res.shaders->motion_view_ghost_resolve.get());
      resolve_ps_.bind_texture("ghost_tx", &ghost_color_tx_);
      resolve_ps_.bind_texture("mask_tx", &mask_tx_);
      resolve_ps_.push_constant("use_mask", !mask_objects_.is_empty());
      resolve_ps_.push_constant("mask_radius", mask_radius);
      resolve_ps_.push_constant("supersample", supersample_);
      resolve_ps_.draw_procedural(GPU_PRIM_TRIS, 1, 3);
    }

    const ed::motion_view::Settings &settings = snapshot_->settings;
    const float4 before = side_color(TH_FRAME_BEFORE, settings.ghost_before);
    const float4 after = side_color(TH_FRAME_AFTER, settings.ghost_after);
    const float4 highlight = theme_linear(TH_GIZMO_HI);
    /* The rim of the hover ghost is brighter than the highlight colour, to stand out around its
     * see-through fill. */
    const float4 highlight_rim = math::interpolate(highlight, float4(1.0f), 0.5f);

    for (const ed::motion_view::GhostEntry &g : snapshot_->ghosts) {
      if (!synced_.contains(g.object_uid)) {
        continue;
      }
      Vector<std::pair<gpu::Batch *, float4x4>> draws;
      for (const int i : g.meshes->meshes.index_range()) {
        if (gpu::Batch *batch = mesh_batch_get(g, i)) {
          draws.append({batch, g.meshes->meshes[i].object_to_world});
        }
      }
      if (draws.is_empty()) {
        continue;
      }
      float4 rim = g.side == 0 ? highlight_rim : (g.side < 0 ? before : after);
      /* The hover ghost has a darker fill than its rim: it stands out by its outline, not by
       * outshining the character. */
      float4 fill = g.side == 0 ? highlight * 0.5f : rim;
      if (g.use_heat) {
        /* The heat map replaces the before and after colours, both tell something else and mixed
         * they tell nothing. The hover ghost keeps its highlight outline. */
        fill = float4(g.heat.x, g.heat.y, g.heat.z, 1.0f);
        srgb_to_linearrgb_v4(fill, fill);
        if (g.side != 0) {
          rim = fill;
        }
      }
      fill.w = g.alpha;
      /* Where the rim of the shader starts and is complete (cosine between surface and view), how
       * much more opaque than the fill it is, and how much of the rim colour it takes. */
      const float4 rim_params = g.side == 0 ? float4(0.6f, 0.2f, 1.75f, 1.0f) :
                                              float4(0.5f, 0.15f, 1.8f, 0.9f);

      auto draw_all = [&](const bool depth_pass) {
        for (const auto &[batch, matrix] : draws) {
          pass.push_constant("depth_pass", depth_pass);
          pass.push_constant("obmat", matrix);
          pass.push_constant("fill_color", fill);
          pass.push_constant("rim_color", rim);
          pass.push_constant("rim_params", rim_params);
          ghost_wrappers_.append(make_batch_borrowed(batch));
          pass.draw(ghost_wrappers_.last().get());
        }
      };
      /* Private depth: clear, then the front layer of this ghost only. */
      pass.clear_depth(1.0f);
      pass.state_set(DRW_STATE_WRITE_DEPTH | DRW_STATE_DEPTH_LESS_EQUAL,
                     state.clipping_plane_count);
      draw_all(true);
      pass.state_set(DRW_STATE_WRITE_COLOR | DRW_STATE_DEPTH_LESS_EQUAL |
                         DRW_STATE_BLEND_ALPHA_PREMUL,
                     state.clipping_plane_count);
      draw_all(false);
    }
  }

  /* -------------------------------------------------------------------- */

  void clear_cache()
  {
    for (auto &item : meshes_) {
      GPU_BATCH_DISCARD_SAFE(item.second.batch);
    }
    meshes_.clear();
    for (auto &item : topologies_) {
      GPU_INDEXBUF_DISCARD_SAFE(item.second.ibo);
    }
    topologies_.clear();
    gpu_bytes_ = 0;
  }

  /** Drop what was not used for a while and, above the byte budget, the least recently used. Only
   * called before the passes of a redraw are filled. */
  void evict_cache()
  {
    auto drop_mesh = [&](std::map<MeshKey, MeshGpu>::iterator it) {
      GPU_BATCH_DISCARD_SAFE(it->second.batch);
      gpu_bytes_ -= it->second.bytes;
      return meshes_.erase(it);
    };
    for (auto it = meshes_.begin(); it != meshes_.end();) {
      it = (sync_counter_ - it->second.last_used > 200) ? drop_mesh(it) : std::next(it);
    }
    while (gpu_bytes_ > GPU_BUDGET && !meshes_.empty()) {
      auto oldest = meshes_.begin();
      for (auto it = meshes_.begin(); it != meshes_.end(); ++it) {
        if (it->second.last_used < oldest->second.last_used) {
          oldest = it;
        }
      }
      if (sync_counter_ - oldest->second.last_used < 2) {
        break; /* Everything is in use right now. */
      }
      drop_mesh(oldest);
    }
    /* Index buffers no batch uses any more. */
    for (auto it = topologies_.begin(); it != topologies_.end();) {
      const auto &[subject, mesh, topology] = it->first;
      bool used = false;
      for (const auto &m : meshes_) {
        used |= m.first.subject == subject && m.first.mesh == mesh &&
                m.second.topology == topology;
      }
      if (!used && sync_counter_ - it->second.last_used > 2) {
        GPU_INDEXBUF_DISCARD_SAFE(it->second.ibo);
        gpu_bytes_ -= it->second.bytes;
        it = topologies_.erase(it);
      }
      else {
        ++it;
      }
    }
  }

  const TopologyGpu &topology_get(const uint64_t subject,
                                  const int mesh_index,
                                  const ed::motion_cache::MeshTopology &topology)
  {
    const TopologyKey key{subject, mesh_index, topology.id};
    auto [it, added] = topologies_.try_emplace(key);
    TopologyGpu &gpu_topology = it->second;
    gpu_topology.last_used = sync_counter_;
    if (!added) {
      return gpu_topology;
    }
    /* A mesh with sharp parts draws some vertices more than once. */
    const bool split = !topology.split_verts.is_empty();
    const Span<int3> tris = split ? topology.split_triangles.as_span() :
                                    topology.triangles.as_span();
    const int triangles = int(tris.size());
    const int verts = split ? int(topology.split_verts.size()) : topology.counts.x;
    int max_index = -1;
    for (const int3 &tri : tris) {
      max_index = std::max({max_index, tri.x, tri.y, tri.z});
    }
    /* Never index past the vertices. */
    if (triangles > 0 && verts > 0 && max_index < verts) {
      GPUIndexBufBuilder builder;
      GPU_indexbuf_init(&builder, GPU_PRIM_TRIS, uint(triangles), uint(verts));
      for (const int3 &tri : tris) {
        GPU_indexbuf_add_tri_verts(&builder, uint(tri.x), uint(tri.y), uint(tri.z));
      }
      gpu_topology.ibo = GPU_indexbuf_build(&builder);
      gpu_topology.max_index = max_index;
      gpu_topology.bytes = int64_t(triangles) * sizeof(int3);
      gpu_bytes_ += gpu_topology.bytes;
    }
    return gpu_topology;
  }

  /** The batch of one mesh of a ghost, built when missing or when the frame block changed. */
  gpu::Batch *mesh_batch_get(const ed::motion_view::GhostEntry &g, const int mesh_index)
  {
    const ed::motion_cache::MeshFrame &mesh = g.meshes->meshes[mesh_index];
    if (!mesh.topology || mesh.positions.is_empty()) {
      return nullptr;
    }
    const MeshKey key{g.subject_id, mesh_index, g.frame};
    auto it = meshes_.find(key);
    if (it != meshes_.end()) {
      MeshGpu &m = it->second;
      /* Two ghosts of one redraw can show the same frame with different block versions (an onion
       * skin fading out keeps its old block while the hover ghost has the new one). The batch the
       * first one borrowed must stay until the draw, the rebuild waits for a later redraw. */
      const bool borrowed = m.last_used == sync_counter_;
      m.last_used = sync_counter_;
      if (borrowed || (m.version == g.meshes->version && m.topology == mesh.topology->id)) {
        return m.batch;
      }
    }
    if (built_bytes_ >= BUILD_BYTES_PER_DRAW) {
      pending_builds_ = true;
      /* Keep showing the older batch while the new one waits. */
      return (it != meshes_.end() && it->second.topology == mesh.topology->id) ? it->second.batch :
                                                                                 nullptr;
    }
    built_bytes_ += int64_t(mesh.positions.size()) * VERT_BYTES;
    if (it != meshes_.end()) {
      GPU_BATCH_DISCARD_SAFE(it->second.batch);
      gpu_bytes_ -= it->second.bytes;
      meshes_.erase(it);
    }
    MeshGpu m;
    m.version = g.meshes->version;
    m.topology = mesh.topology->id;
    m.last_used = sync_counter_;
    const TopologyGpu &topology = topology_get(g.subject_id, mesh_index, *mesh.topology);
    const Span<int> split = mesh.topology->split_verts;
    const int drawn = split.is_empty() ? int(mesh.positions.size()) : int(split.size());
    if (topology.ibo && int(mesh.positions.size()) == mesh.topology->counts.x &&
        topology.max_index < drawn)
    {
      GPUVertFormat format = {0};
      GPU_vertformat_attr_add(&format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
      GPU_vertformat_attr_add(&format, "nor", gpu::VertAttrType::SNORM_10_10_10_2);
      gpu::VertBuf *vbo = GPU_vertbuf_create_with_format(format);
      GPU_vertbuf_data_alloc(*vbo, uint(drawn));
      struct Vert {
        float3 pos;
        uint32_t nor;
      };
      static_assert(sizeof(Vert) == VERT_BYTES);
      MutableSpan<Vert> verts = vbo->data<Vert>();
      const bool has_normals = mesh.normals.size() == drawn;
      threading::parallel_for(IndexRange(drawn), 8192, [&](const IndexRange range) {
        for (const int64_t i : range) {
          verts[i] = {mesh.positions[split.is_empty() ? i : split[i]],
                      has_normals ? mesh.normals[i] : 0u};
        }
      });
      m.batch = GPU_batch_create_ex(GPU_PRIM_TRIS, vbo, topology.ibo, GPU_BATCH_OWNS_VBO);
      m.bytes = int64_t(drawn) * VERT_BYTES;
      gpu_bytes_ += m.bytes;
    }
    meshes_.emplace(key, m);
    return m.batch;
  }
};

}  // namespace blender::draw::overlay
