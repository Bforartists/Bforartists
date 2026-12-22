/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), slice 2a (#7368): hover and highlight.
 *
 * - A gizmo group tied to the Puppet tool (`widget=` of the ToolDef). Its one gizmo only has a
 *   `test_select`, which runs on every mouse move, finds the section under the mouse with
 *   #puppet_pick and redraws the views when the section changed. Its `invoke` passes the event
 *   through, so a press reaches `POSE_OT_puppet` and the keymap of the tool. The gizmo never
 *   reports a hit (returns -1): it never becomes the highlighted gizmo, so it cannot take a click
 *   from selection, navigation or the other gizmos.
 * - A region draw callback (POST_VIEW, same slot as the Python prototype) draws the hovered
 *   section as a soft tint on the deformed surface of every mesh the armature deforms. Each
 *   gizmo group registers one on the shared #ARegionType but its callback draws only in the region
 *   that owns the group AND that the mouse is over (#PuppetHover::region). With several 3D views
 *   or Quad View the other views therefore draw nothing and build nothing, and a hover change
 *   redraws only the region that gains the tint and the one that loses it.
 * - Hidden viewport gizmos (`V3D_GIZMO_HIDE`, `V3D_GIZMO_HIDE_TOOL`) mean no hover and no tint.
 *   The tint is an overlay: with the overlays of the view turned off (`V3D_HIDE_OVERLAYS`) it is
 *   not drawn either. The hover state is kept, so it returns with the overlays.
 * - Known limit: when the mouse leaves the 3D view for another editor, no event reaches the
 *   gizmo (upstream only clears gizmo highlights, and ours never highlights, and it redraws only
 *   the headers of the area), so the tint can stay in the last view until the mouse comes back or
 *   that view redraws for another reason. At that redraw `screen->active_region` is no longer the
 *   region, and the draw callback skips it.
 *
 * Soft look (Puppet UX spec, section 8; the document is not in this tree): vertex alpha =
 * weight^1.2 times the opacity of the body section tint (0.55); the colour is the theme's "object
 * selected" colour. Hover only: pins, locks and drag colours are slice 3.
 *
 * Not in this part (HOOKs below): Crisp and the outline (needs a shader, part 2b), the overlay
 * settings, the mode bubble, face and finger controls, Level, and the rule "the hand dims when a
 * finger is grabbed".
 */

#include <cmath>
#include <cstdio>
#include <cstring>

#include "MEM_guardedalloc.h"

#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"
#include "BLI_time.hh"

#include "DNA_mesh_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_screen_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_object.hh"
#include "BKE_screen.hh"
#include "BKE_view3d_runtime.hh"

#include "DEG_depsgraph.hh"

#include "ED_armature.hh"
#include "ED_gizmo_utils.hh"
#include "ED_screen.hh"
#include "ED_space_api.hh"

#include "GPU_batch.hh"
#include "GPU_index_buffer.hh"
#include "GPU_matrix.hh"
#include "GPU_state.hh"
#include "GPU_vertex_buffer.hh"
#include "GPU_vertex_format.hh"

#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "puppet_pick.hh"

namespace blender {

/* -------------------------------------------------------------------- */
/** \name Constants
 * \{ */

/** Peak opacity of the hovered body section (spec section 8, "Body section tint"). */
static constexpr float PUPPET_TINT_OPACITY = 0.55f;
/** Soft falloff exponent: alpha = weight ^ 1.2 (spec section 8, "Skin highlight"). */
static constexpr float PUPPET_SOFT_EXPONENT = 1.2f;
/** Triangles with no corner above this weight are not drawn. */
static constexpr float PUPPET_DRAW_MIN_WEIGHT = 0.02f;
/**
 * The tint is lifted towards the camera by this share of the size of the mesh (the prototype
 * lifts by 1.5 mm on a 1.8 m character): enough to stay in front of the real surface, small
 * enough to be invisible. Done in view space, so it is the same in perspective and orthographic
 * views and for a scaled object.
 */
static constexpr float PUPPET_LIFT_RATIO = 8.0e-4f;

/** \} */

/* -------------------------------------------------------------------- */
/** \name Draw Cache
 *
 * One cache entry per mesh object of the hovered rig, in two parts with different lifetimes:
 *
 * - "Shape" (colour VBO + index buffer): colour alpha = the weight of the hovered section, and the
 *   triangles that carry any weight of it. Rebuilt only when the section, the skin table, the
 * theme colour or the mesh topology size (vertex and triangle count) change. This is the expensive
 *   part (a pow and a weight lookup per vertex). Invariant: a topology edit that keeps both counts
 *   and the weights is not possible while posing, so the counts are enough here.
 * - "Positions" (position VBO + the batch that joins the three buffers): refreshed with a plain
 *   copy when the geometry stamp (#PuppetMeshStamp) says the object was re-evaluated, which is
 *   every pose change. The old code compared all positions every frame.
 *
 * Per gizmo group, i.e. per 3D view that has the tool (the group draws only in its own region, see
 * #puppet_highlight_draw), so every view owns the GPU resources it draws with. Sharing one cache
 * between the views is possible (batches are not tied to a region) but was left out: it needs a
 * lifetime owner for the batches that is not a group, and the cost is one extra copy per view.
 * \{ */

struct PuppetDrawMesh {
  /* Shape key. */
  int section = -1;
  uint64_t skin_version = 0;
  float3 color = float3(0.0f);
  int verts_num = 0;
  int tris_num = 0;
  gpu::VertBuf *color_vbo = nullptr;
  gpu::IndexBuf *ibo = nullptr;

  /* Positions key. */
  bool has_stamp = false;
  PuppetMeshStamp stamp;
  /** Bounding box of the positions in object space (for the lift). */
  float3 local_lo = float3(0.0f);
  float3 local_hi = float3(0.0f);
  /** Owns the position VBO; uses `color_vbo` and `ibo` without owning them. */
  gpu::Batch *batch = nullptr;
};

struct PuppetDrawData {
  Map<uint, PuppetDrawMesh> meshes;
  /** The region this group (and so this data) belongs to, see #puppet_highlight_draw. */
  const ARegion *region = nullptr;
  ARegionType *art = nullptr;
  void *draw_handle = nullptr;
};

static void draw_mesh_free_batch(PuppetDrawMesh &dm)
{
  /* The batch first: it references the other two buffers. */
  if (dm.batch) {
    GPU_batch_discard(dm.batch);
    dm.batch = nullptr;
  }
  dm.has_stamp = false;
}

static void draw_mesh_free(PuppetDrawMesh &dm)
{
  draw_mesh_free_batch(dm);
  if (dm.color_vbo) {
    GPU_vertbuf_discard(dm.color_vbo);
    dm.color_vbo = nullptr;
  }
  if (dm.ibo) {
    GPU_indexbuf_discard(dm.ibo);
    dm.ibo = nullptr;
  }
  dm.section = -1;
}

/** Colour VBO and index buffer for `section` (the "shape"). */
static void draw_mesh_build_shape(PuppetDrawMesh &dm,
                                  const PuppetRigMesh &rm,
                                  const PuppetSkinMesh &sm,
                                  const int section,
                                  const float3 &color)
{
  draw_mesh_free(dm);
  const int verts_num = rm.mesh_eval->verts_num;

  static GPUVertFormat format = {};
  static uint col_id;
  if (format.attr_len == 0) {
    col_id = GPU_vertformat_attr_add(&format, "color", gpu::VertAttrType::SFLOAT_32_32_32_32);
  }

  /* Alpha per vertex = weight of the hovered section, shaped by the Soft curve. */
  Array<float> alpha(verts_num, 0.0f);
  for (const int v : IndexRange(verts_num)) {
    const float w = sm.weight_at(v, section);
    alpha[v] = (w > 0.0f) ?
                   std::pow(std::min(w, 1.0f), PUPPET_SOFT_EXPONENT) * PUPPET_TINT_OPACITY :
                   0.0f;
  }

  dm.color_vbo = GPU_vertbuf_create_with_format(format);
  GPU_vertbuf_data_alloc(*dm.color_vbo, verts_num);
  for (const int v : IndexRange(verts_num)) {
    GPU_vertbuf_attr_set(dm.color_vbo, col_id, v, float4(color.x, color.y, color.z, alpha[v]));
  }

  /* Triangles that carry weight of the section. */
  const Span<int3> tris = rm.mesh_eval->corner_tris();
  const Span<int> corner_verts = rm.mesh_eval->corner_verts();
  GPUIndexBufBuilder builder;
  GPU_indexbuf_init(&builder, GPU_PRIM_TRIS, uint(tris.size()), uint(verts_num));
  const float min_alpha = std::pow(PUPPET_DRAW_MIN_WEIGHT, PUPPET_SOFT_EXPONENT) *
                          PUPPET_TINT_OPACITY;
  for (const int3 &t : tris) {
    const int a = corner_verts[t.x], b = corner_verts[t.y], c = corner_verts[t.z];
    if (alpha[a] > min_alpha || alpha[b] > min_alpha || alpha[c] > min_alpha) {
      GPU_indexbuf_add_tri_verts(&builder, a, b, c);
    }
  }
  dm.ibo = GPU_indexbuf_build(&builder);

  dm.section = section;
  dm.color = color;
  dm.verts_num = verts_num;
  dm.tris_num = int(tris.size());
}

/** Position VBO and the batch that joins it with the shape buffers. */
static void draw_mesh_build_positions(PuppetDrawMesh &dm, const PuppetRigMesh &rm)
{
  draw_mesh_free_batch(dm);
  const Span<float3> positions = rm.mesh_eval->vert_positions();

  static GPUVertFormat format = {};
  if (format.attr_len == 0) {
    GPU_vertformat_attr_add(&format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  }
  gpu::VertBuf *pos_vbo = GPU_vertbuf_create_with_format(format);
  GPU_vertbuf_data_alloc(*pos_vbo, positions.size());
  pos_vbo->data<float3>().copy_from(positions);

  dm.batch = GPU_batch_create_ex(GPU_PRIM_TRIS, pos_vbo, dm.ibo, GPU_BATCH_OWNS_VBO);
  GPU_batch_vertbuf_add(dm.batch, dm.color_vbo, false);
  GPU_batch_program_set_builtin(dm.batch, GPU_SHADER_3D_SMOOTH_COLOR);

  float3 lo(FLT_MAX), hi(-FLT_MAX);
  for (const float3 &p : positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  dm.local_lo = lo;
  dm.local_hi = hi;
  dm.stamp = rm.stamp;
  dm.has_stamp = true;
}

/** Size of the object-space box in world units (the lift is a share of it). */
static float draw_mesh_world_size(const PuppetDrawMesh &dm, const float4x4 &obmat)
{
  float3 lo(FLT_MAX), hi(-FLT_MAX);
  for (int i = 0; i < 8; i++) {
    const float3 corner((i & 1) ? dm.local_hi.x : dm.local_lo.x,
                        (i & 2) ? dm.local_hi.y : dm.local_lo.y,
                        (i & 4) ? dm.local_hi.z : dm.local_lo.z);
    const float3 w = math::transform_point(obmat, corner);
    lo = math::min(lo, w);
    hi = math::max(hi, w);
  }
  return math::distance(lo, hi);
}

static void puppet_highlight_draw(const bContext *C, ARegion *region, void *arg)
{
  PuppetDrawData *dd = static_cast<PuppetDrawData *>(arg);
  /* The callback is registered on the ARegionType, which is shared by every 3D view region of
   * every window, and runs for each of them. Draw only in the region that owns this group: this
   * keeps the tint out of views and workspaces where Puppet is not the tool (their group does not
   * exist) and stops it stacking once per view (Quad View, two 3D views). */
  if (region != dd->region) {
    return;
  }
  const PuppetHover &hover = puppet_hover();
  if (hover.region != region) {
    /* Not the region under the mouse (another view of Quad View or of the window): draw nothing
     * and build nothing. The GPU buffers of this view are freed here, at its first redraw after it
     * lost the hover (a hover change tags it, see #puppet_hover_set): idle views hold no memory,
     * and coming back costs one rebuild, which happens once per view change, not per mouse move.
     */
    if (!dd->meshes.is_empty()) {
      for (PuppetDrawMesh &dm : dd->meshes.values()) {
        draw_mesh_free(dm);
      }
      dd->meshes.clear();
    }
    return;
  }
  const View3D *v3d = CTX_wm_view3d(C);
  /* The tint is an overlay: no tint when the view's overlays are turned off. The hover state is
   * kept, so the tint is back on the next redraw after they are turned on. The caches are kept as
   * well (the user toggles overlays for a moment, not for good). */
  if (v3d == nullptr || (v3d->flag2 & V3D_HIDE_OVERLAYS)) {
    return;
  }
  /* HOOK (#7368 part 2b): the overlay settings will decide the final rule for hidden gizmos. Until
   * then the tint follows the gizmo toggles, like the hover (see the group poll). */
  if (v3d->gizmo_flag & (V3D_GIZMO_HIDE | V3D_GIZMO_HIDE_TOOL)) {
    return;
  }
  if (hover.section < 0) {
    return;
  }
  /* The mouse left this region for another one without a hover change here (see the known limit
   * in the file header): a redraw for any other reason clears the tint. Compared, never used. */
  const bScreen *screen = CTX_wm_screen(C);
  if (screen == nullptr || screen->active_region != region) {
    return;
  }
  /* Only while the mode is Pose Mode and the hovered armature is still the active one. */
  Object *ob_arm = puppet_active_pose_armature(C);
  if (ob_arm == nullptr || ob_arm->id.session_uid != hover.arm_uid) {
    return;
  }
  const PuppetSkin *skin = puppet_skin_find(ob_arm);
  Depsgraph *depsgraph = CTX_data_depsgraph_pointer(C);
  if (skin == nullptr || depsgraph == nullptr || hover.section >= skin->section_names.size()) {
    return;
  }
  const Vector<PuppetRigMesh> meshes = puppet_rig_meshes(depsgraph, v3d, ob_arm);
  if (meshes.is_empty()) {
    return;
  }

  float3 color;
  ui::theme::get_color_3fv(TH_SELECT, color);

  /* GPU state: remember it, the other overlays draw after us. */
  const GPUBlend blend_prev = GPU_blend_get();
  const GPUDepthTest depth_test_prev = GPU_depth_test_get();
  const bool depth_mask_prev = GPU_depth_mask_get();

  float4x4 view_mat;
  GPU_matrix_model_view_get(view_mat.ptr());

  Set<uint> seen;
  for (const PuppetRigMesh &rm : meshes) {
    const PuppetSkinMesh *sm = nullptr;
    for (const PuppetSkinMesh &candidate : skin->meshes) {
      if (candidate.ob_uid == rm.ob_orig->id.session_uid) {
        sm = &candidate;
        break;
      }
    }
    /* A table older than the mesh (the next mouse move rebuilds it): draw nothing for it. */
    if (sm == nullptr || sm->verts_num != rm.mesh_eval->verts_num) {
      continue;
    }
    seen.add(rm.ob_orig->id.session_uid);
    PuppetDrawMesh &dm = dd->meshes.lookup_or_add_default(rm.ob_orig->id.session_uid);
    const int tris_num = int(rm.mesh_eval->corner_tris().size());
    if (dm.color_vbo == nullptr || dm.section != hover.section ||
        dm.skin_version != skin->version || dm.color != color || dm.verts_num != sm->verts_num ||
        dm.tris_num != tris_num)
    {
      draw_mesh_build_shape(dm, rm, *sm, hover.section, color);
      dm.skin_version = skin->version;
    }
    if (dm.batch == nullptr || !dm.has_stamp || dm.stamp != rm.stamp) {
      draw_mesh_build_positions(dm, rm);
    }
    if (dm.batch == nullptr) {
      continue;
    }

    /* Model-view with the lift: a translation of the view-space z (towards the camera). */
    const float4x4 obmat = rm.ob_eval->object_to_world();
    float4x4 lift = float4x4::identity();
    lift[3][2] = PUPPET_LIFT_RATIO * draw_mesh_world_size(dm, obmat);
    GPU_matrix_push();
    GPU_matrix_set((lift * view_mat * obmat).ptr());

    /* Pass 1, depth only: so the tint of a part that overlaps itself is painted once, by the
     * front-most skin. It passes against the real surface because it is lifted in front of it. */
    GPU_blend(GPU_BLEND_NONE);
    GPU_depth_test(GPU_DEPTH_LESS_EQUAL);
    GPU_depth_mask(true);
    GPU_color_mask(false, false, false, false);
    GPU_batch_draw(dm.batch);

    /* Pass 2, the tint: blended, depth write off, only where pass 1 left the front-most layer. */
    GPU_color_mask(true, true, true, true);
    GPU_depth_mask(false);
    GPU_blend(GPU_BLEND_ALPHA);
    GPU_batch_draw(dm.batch);

    GPU_matrix_pop();
  }

  /* Forget the meshes that are not part of the rig any more (deleted, hidden, other rig): they
   * would keep their GPU buffers until the group dies. */
  Vector<uint> stale;
  for (const auto item : dd->meshes.items()) {
    if (!seen.contains(item.key)) {
      stale.append(item.key);
    }
  }
  for (const uint key : stale) {
    draw_mesh_free(dd->meshes.lookup(key));
    dd->meshes.remove(key);
  }

  /* HOOK (part 2b): Crisp look and outline (fragment shader), Highlight opacity from the
   * overlay settings, fades in and out, the colour of the level ramp. */
  /* HOOK (part 2b): the mode bubble in the navigation gizmo row. */
  /* HOOK (part 2b): when a finger is grabbed on a hand that is lit whole, dim the hand. */
  /* HOOK (slice 3): pins (red-orange), locks (blue) and the drag colour (theme "object active")
   * for the section that is being dragged. */

  GPU_blend(blend_prev);
  GPU_depth_test(depth_test_prev);
  GPU_depth_mask(depth_mask_prev);
  GPU_color_mask(true, true, true, true);
}

static void puppet_draw_data_free(void *arg)
{
  PuppetDrawData *dd = static_cast<PuppetDrawData *>(arg);
  for (PuppetDrawMesh &dm : dd->meshes.values()) {
    draw_mesh_free(dm);
  }
  MEM_delete(dd);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Hover Gizmo
 * \{ */

/**
 * Redraw one region. `region` may be a stale pointer (see #PuppetHover::region), so it is looked
 * up among the live 3D view regions first and only tagged when found. Searching costs a few
 * pointer compares (a handful of areas per window) and happens only when the hovered part or view
 * changes, not on every mouse move.
 */
static void puppet_tag_redraw_region(const bContext *C, const ARegion *region)
{
  const wmWindowManager *wm = CTX_wm_manager(C);
  if (wm == nullptr || region == nullptr) {
    return;
  }
  for (const wmWindow &win : wm->windows) {
    const bScreen *screen = WM_window_get_active_screen(&win);
    if (screen == nullptr) {
      continue;
    }
    for (const ScrArea &area : screen->areabase) {
      if (area.spacetype != SPACE_VIEW3D) {
        continue;
      }
      for (const ARegion &candidate : area.regionbase) {
        if (&candidate == region) {
          /* No UI rebuild: only the 3D draw callback changes. */
          ED_region_tag_redraw_no_rebuild(const_cast<ARegion *>(&candidate));
          return;
        }
      }
    }
  }
}

/**
 * Store the hover and redraw what changes: the region the mouse is over now (it gains or changes
 * the tint) and, when the mouse came from another region, that one (it loses the tint). Nothing
 * else: the other 3D views draw no tint, so redrawing them on every hover change would be wasted
 * frames of a whole scene (the cost grew with the number of views).
 */
static void puppet_hover_set(const bContext *C,
                             ARegion *region,
                             const uint arm_uid,
                             const int section)
{
  PuppetHover &hover = puppet_hover();
  if (hover.arm_uid == arm_uid && hover.section == section && hover.region == region) {
    return;
  }
  const ARegion *region_prev = hover.region;
  /* A change between two "nothing hovered" states needs no redraw at all. */
  const bool visible_before = hover.section >= 0;
  const bool visible_after = section >= 0;
  hover.arm_uid = arm_uid;
  hover.section = section;
  hover.region = region;

  if (visible_before && region_prev && region_prev != region) {
    puppet_tag_redraw_region(C, region_prev);
  }
  /* The current region needs a redraw when it shows a tint now, or showed one before (the mouse
   * stayed in it and the part changed or went away). A region that never showed one needs none. */
  if (region && (visible_after || (visible_before && region_prev == region))) {
    ED_region_tag_redraw_no_rebuild(region);
  }
}

static int gizmo_puppet_preselect_test_select(bContext *C, wmGizmo * /*gz*/, const int mval[2])
{
  /* Navigation in progress: the picture changes under the mouse every frame, nothing to compute
   * and the tint would trail behind (same rule as the mesh preselect gizmo). */
  if (G.moving) {
    return -1;
  }
  if (const RegionView3D *rv3d = CTX_wm_region_view3d(C)) {
    /* NDOF and trackpad navigation set this tag instead of G.moving. */
    if (rv3d->runtime->tags & bke::RV3D_TAG_NAVIGATING) {
      return -1;
    }
  }
  Object *ob_arm = puppet_active_pose_armature(C);
  ARegion *region = CTX_wm_region(C);
  if (ob_arm == nullptr || region == nullptr) {
    puppet_hover_set(C, region, 0, -1);
    return -1;
  }

  const bool debug = puppet_debug_enabled();
  const double t0 = debug ? BLI_time_now_seconds() : 0.0;
  PuppetHit hit;
  const bool found = puppet_pick(C, region, mval, hit);
  const int section = (found && hit.section >= 0) ? hit.section : -1;
  puppet_hover_set(C, region, ob_arm->id.session_uid, section);

  if (debug) {
    /* For tests only (env var BFA_PUPPET_DEBUG); never printed in normal use. */
    const double pick_us = (BLI_time_now_seconds() - t0) * 1.0e6;
    std::printf("PUPPET_PICK|%d|%d|%s|%s|%d|%.1f|%.3f\n",
                mval[0],
                mval[1],
                found ? hit.ob_orig->id.name + 2 : "-",
                section >= 0 ? hit.bone.c_str() : "-",
                found ? hit.tri : -1,
                pick_us,
                hit.build_ms);
    std::fflush(stdout);
  }

  /* Never a hit: this gizmo only watches the mouse. */
  return -1;
}

static wmOperatorStatus gizmo_puppet_preselect_invoke(bContext * /*C*/,
                                                      wmGizmo * /*gz*/,
                                                      const wmEvent * /*event*/)
{
  /* Let the press reach the tool keymap (POSE_OT_puppet). */
  return OPERATOR_PASS_THROUGH;
}

static void gizmo_puppet_preselect_draw(const bContext * /*C*/, wmGizmo * /*gz*/)
{
  /* Nothing: the tint is a region draw callback (it needs the scene depth buffer). */
}

static void gizmo_puppet_preselect_setup(wmGizmo *gz)
{
  /* So it can be "highlighted" without the tweak operator handling its input (as the mesh
   * preselect gizmo does). */
  gz->flag |= WM_GIZMO_HIDDEN_KEYMAP;
}

static void GIZMO_GT_puppet_preselect_3d(wmGizmoType *gzt)
{
  gzt->idname = "GIZMO_GT_puppet_preselect_3d";
  gzt->invoke = gizmo_puppet_preselect_invoke;
  gzt->draw = gizmo_puppet_preselect_draw;
  gzt->test_select = gizmo_puppet_preselect_test_select;
  gzt->setup = gizmo_puppet_preselect_setup;
  gzt->struct_size = sizeof(wmGizmo);
}

void ED_gizmotypes_puppet_preselect_3d()
{
  WM_gizmotype_append(GIZMO_GT_puppet_preselect_3d);
  puppet_pick_callbacks_register();
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Gizmo Group
 * \{ */

static bool WIDGETGROUP_puppet_preselect_poll(const bContext *C, wmGizmoGroupType *gzgt)
{
  if (!ED_gizmo_poll_or_unlink_delayed_from_tool(C, gzgt)) {
    return false;
  }
  /* HOOK (#7368 part 2b): the overlay settings will decide the final rule for hidden gizmos. Until
   * then the hover follows the gizmo toggles (like the stencil and tool gizmos): no hover while
   * the viewport's gizmos or its tool gizmos are hidden. The poll also decides whether the hover
   * gizmo is tested at all, which is why this lives here and not in the draw callback only. */
  const View3D *v3d = CTX_wm_view3d(C);
  if (v3d == nullptr || (v3d->gizmo_flag & (V3D_GIZMO_HIDE | V3D_GIZMO_HIDE_TOOL))) {
    return false;
  }
  /* Pose Mode of an armature only. */
  return puppet_active_pose_armature(C) != nullptr;
}

static void WIDGETGROUP_puppet_preselect_setup(const bContext *C, wmGizmoGroup *gzgroup)
{
  const wmGizmoType *gzt = WM_gizmotype_find("GIZMO_GT_puppet_preselect_3d", true);
  WM_gizmo_new_ptr(gzt, gzgroup, nullptr);

  /* The region draw callback lives and dies with the group, so it exists only while the tool is
   * active in this view. The group, and with it this data, is freed together with the region's
   * gizmo map, so the region pointer cannot dangle. */
  ARegion *region = CTX_wm_region(C);
  BLI_assert(region != nullptr);
  PuppetDrawData *dd = MEM_new<PuppetDrawData>(__func__);
  dd->region = region;
  dd->art = region->runtime->type;
  dd->draw_handle = ED_region_draw_cb_activate(
      dd->art, puppet_highlight_draw, dd, REGION_DRAW_POST_VIEW);
  gzgroup->customdata = dd;
  gzgroup->customdata_free = [](void *arg) {
    PuppetDrawData *dd = static_cast<PuppetDrawData *>(arg);
    ED_region_draw_cb_exit(dd->art, dd->draw_handle);
    puppet_draw_data_free(dd);
    /* No stale tint in the other views when the tool goes away here. Must not allocate the
     * storage: at exit this can run after #puppet_pick_exit. */
    puppet_hover_clear();
  };
}

void VIEW3D_GGT_puppet_preselect(wmGizmoGroupType *gzgt)
{
  gzgt->name = "Puppet Preselect";
  gzgt->idname = "VIEW3D_GGT_puppet_preselect";

  /* No WM_GIZMOGROUPTYPE_TOOL_FALLBACK_KEYMAP: this gizmo never reports a hit, so with that flag
   * the fallback (select) keymap would run BEFORE the Puppet tool keymap whenever the header's
   * Drag is Select, and a plain drag would box-select instead of puppeting. */
  gzgt->flag = WM_GIZMOGROUPTYPE_3D;

  gzgt->gzmap_params.spaceid = SPACE_VIEW3D;
  gzgt->gzmap_params.regionid = RGN_TYPE_WINDOW;

  gzgt->poll = WIDGETGROUP_puppet_preselect_poll;
  gzgt->setup = WIDGETGROUP_puppet_preselect_setup;
}

void ED_puppet_pick_exit()
{
  puppet_pick_exit();
}

/** \} */

}  // namespace blender
