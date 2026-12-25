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
 * - A mask holds the depth of the real meshes of the subjects. No ghost is drawn there, so a ghost
 *   never covers the character at its current frame, also in X-ray and wireframe.
 * - Every ghost gets a private depth buffer (cleared, depth pass, colour pass), so only its front
 *   layer is blended and there is no depth test between ghosts that could flicker.
 * - A fragment behind the scene depth is dropped (not in X-ray and wireframe, which have no
 *   reliable scene depth).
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

#include "BLI_math_color_c.hh"
#include "BLI_set.hh"
#include "BLI_vector.hh"

#include "GPU_batch.hh"
#include "GPU_index_buffer.hh"
#include "GPU_vertex_buffer.hh"

#include "DEG_depsgraph_query.hh"

#include "draw_cache.hh"
#include "draw_manager_text.hh"
#include "draw_meshlet.hh"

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

  /* Ghosts. */

  PassSimple mask_ps_ = {"MotionView.Mask"};
  PassSimple ghost_ps_ = {"MotionView.Ghosts"};
  TextureFromPool ghost_depth_tx_ = {"motion_view_ghost_depth_tx"};
  TextureFromPool mask_tx_ = {"motion_view_mask_depth_tx"};
  Framebuffer ghost_fb_ = {"motion_view.ghost_fb"};
  Framebuffer mask_fb_ = {"motion_view.mask_fb"};
  bool ghosts_enabled_ = false;
  Set<std::string> mask_names_;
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
  int builds_this_draw_ = 0;
  bool pending_builds_ = false;

  /** Bytes of the GPU cache of one view above which the least recently used batches go. */
  static constexpr int64_t GPU_BUDGET = int64_t(192) * 1024 * 1024;
  /** Batches built per redraw, more follow with the next one so no redraw takes long. */
  static constexpr int BUILDS_PER_DRAW = 6;

 public:
  ~MotionView()
  {
    clear_cache();
  }

  void begin_sync(Resources &res, const State &state) final
  {
    snapshot_ = ed::motion_view::snapshot_get();
    batches_.clear();
    ghost_wrappers_.clear();
    mask_names_.clear();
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
    status_sync(state);
    ghosts_enabled_ = !snapshot_->ghosts.is_empty();
    if (ghosts_enabled_) {
      mask_sync(res, state);
    }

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

  void object_sync(Manager &manager,
                   const ObjectRef &ob_ref,
                   Resources & /*res*/,
                   const State &state) final
  {
    if (!enabled_) {
      return;
    }
    if (ghosts_enabled_ && ob_ref.object->type == OB_MESH &&
        mask_names_.contains_as(StringRef(ob_ref.object->id.name + 2)))
    {
      if (Batch *geometry = DRW_cache_object_surface_get(const_cast<Object *>(ob_ref.object))) {
        mask_ps_.draw(geometry, manager.unique_handle(ob_ref));
      }
    }
    if (ob_ref.is_dupli()) {
      return;
    }
    const Object *ob = DEG_get_original(ob_ref.object);
    synced_.add(ob->id.session_uid);
    for (const int i : snapshot_->paths.index_range()) {
      if (!added_[i] && snapshot_->paths[i]->object_uid == ob->id.session_uid) {
        added_[i] = true;
        path_sync(state, *snapshot_->paths[i]);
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
    ghost_sync(res, state, view);

    const int2 size = int2(res.depth_tx.size());
    const eGPUTextureUsage usage = GPU_TEXTURE_USAGE_SHADER_READ | GPU_TEXTURE_USAGE_ATTACHMENT;
    ghost_depth_tx_.acquire_2d(size, gpu::TextureFormat::SFLOAT_32_DEPTH_UINT_8, usage);
    mask_tx_.acquire_2d(size, gpu::TextureFormat::SFLOAT_32_DEPTH_UINT_8, usage);
    ghost_fb_.ensure(GPU_ATTACHMENT_TEXTURE(ghost_depth_tx_),
                     GPU_ATTACHMENT_TEXTURE(res.overlay_tx));
    mask_fb_.ensure(GPU_ATTACHMENT_TEXTURE(mask_tx_));

    manager.submit(mask_ps_, view);
    manager.submit(ghost_ps_, view);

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
      if (path.subject_id == snapshot_->hover_subject && path.label == snapshot_->hover_label &&
          path.frame_start + i == snapshot_->hover_frame)
      {
        flag |= 8;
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
     * it): frame dot, key point, current frame, hovered point. */
    const float dot = std::max(3.0f, settings.path_thickness * 1.8f);
    point_ps_->push_constant("sizes", float4(dot, dot * 2.1f, dot * 2.7f, dot * 3.4f));
    float4 hover_color = theme_linear(TH_GIZMO_HI);
    hover_color.w = 1.0f;
    point_ps_->push_constant("hover_color", hover_color);
    point_ps_->push_constant("key_color", theme_linear(TH_VERTEX_SELECT));
    point_ps_->push_constant("current_color", theme_linear(TH_CFRAME));
    point_ps_->push_constant("path_alpha", settings.path_alpha);
    point_ps_->push_constant("show_dots", settings.dots);
    point_ps_->draw(batch, 1, uint(n), 0);
  }

  /* -------------------------------------------------------------------- */

  /** The "Motion cache" text. The 3D view text cache has no screen space mode, so it is anchored
   * at the subject and pushed below it. */
  void status_sync(const State &state)
  {
    const std::string &status = snapshot_->status;
    if (status.empty() || !state.show_text) {
      return;
    }
    uchar4 color;
    ui::theme::get_color_3ubv(TH_TEXT_HI, color);
    color.w = 255;
    DRW_text_cache_add(state.dt,
                       snapshot_->status_position,
                       status.c_str(),
                       status.size(),
                       0,
                       short(-26.0f * UI_SCALE_FAC),
                       DRW_TEXT_CACHE_GLOBALSPACE,
                       color,
                       true,
                       true);
  }

  /** The mask pass is filled by #object_sync. */
  void mask_sync(Resources &res, const State &state)
  {
    for (const std::string &name : snapshot_->mask_names) {
      mask_names_.add(name);
    }
    PassSimple &pass = mask_ps_;
    pass.framebuffer_set(&mask_fb_);
    pass.clear_depth(1.0f);
    pass.bind_ubo(OVERLAY_GLOBALS_SLOT, &res.globals_buf);
    pass.bind_ubo(DRW_CLIPPING_UBO_SLOT, &res.clip_planes_buf);
    pass.state_set(DRW_STATE_WRITE_DEPTH | DRW_STATE_DEPTH_LESS_EQUAL, state.clipping_plane_count);
    res.select_bind(pass);
    pass.shader_set(res.shaders->depth_mesh.get());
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
    builds_this_draw_ = 0;
    pending_builds_ = false;

    PassSimple &pass = ghost_ps_;
    pass.framebuffer_set(&ghost_fb_);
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
    pass.push_constant("use_mask", !snapshot_->mask_names.is_empty());
    /* Edges of the wireframe shading are lines of about two UI pixels centred on the edge. */
    pass.push_constant("mask_radius",
                       state.is_wireframe_mode ? 1 + int(std::ceil(U.pixelsize)) : 1);

    const ed::motion_view::Settings &settings = snapshot_->settings;
    const float4 before = side_color(TH_FRAME_BEFORE, settings.ghost_before);
    const float4 after = side_color(TH_FRAME_AFTER, settings.ghost_after);
    const float4 highlight = theme_linear(TH_GIZMO_HI);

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
      const float4 rim = g.side == 0 ? highlight : (g.side < 0 ? before : after);
      float4 fill = rim;
      if (g.use_heat) {
        fill = float4(g.heat.x, g.heat.y, g.heat.z, 1.0f);
        srgb_to_linearrgb_v4(fill, fill);
      }
      fill.w = g.alpha;

      auto draw_all = [&](const bool depth_pass) {
        for (const auto &[batch, matrix] : draws) {
          pass.push_constant("depth_pass", depth_pass);
          pass.push_constant("obmat", matrix);
          pass.push_constant("fill_color", fill);
          pass.push_constant("rim_color", rim);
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
    const int triangles = int(topology.triangles.size());
    const int verts = topology.counts.x;
    int max_index = -1;
    for (const int3 &tri : topology.triangles) {
      max_index = std::max({max_index, tri.x, tri.y, tri.z});
    }
    /* Never index past the vertices. */
    if (triangles > 0 && verts > 0 && max_index < verts) {
      GPUIndexBufBuilder builder;
      GPU_indexbuf_init(&builder, GPU_PRIM_TRIS, uint(triangles), uint(verts));
      for (const int3 &tri : topology.triangles) {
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
    if (builds_this_draw_ >= BUILDS_PER_DRAW) {
      pending_builds_ = true;
      /* Keep showing the older batch while the new one waits. */
      return (it != meshes_.end() && it->second.topology == mesh.topology->id) ? it->second.batch :
                                                                                 nullptr;
    }
    builds_this_draw_++;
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
    if (topology.ibo && int(mesh.positions.size()) == mesh.topology->counts.x &&
        topology.max_index < int(mesh.positions.size()))
    {
      GPUVertFormat format = {0};
      GPU_vertformat_attr_add(&format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
      gpu::VertBuf *vbo = GPU_vertbuf_create_with_format(format);
      GPU_vertbuf_data_alloc(*vbo, uint(mesh.positions.size()));
      vbo->data<float3>().copy_from(mesh.positions);
      m.batch = GPU_batch_create_ex(GPU_PRIM_TRIS, vbo, topology.ibo, GPU_BATCH_OWNS_VBO);
      m.bytes = int64_t(mesh.positions.size()) * sizeof(float3);
      gpu_bytes_ += m.bytes;
    }
    meshes_.emplace(key, m);
    return m.batch;
  }
};

}  // namespace blender::draw::overlay
