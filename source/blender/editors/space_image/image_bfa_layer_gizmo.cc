/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers: the gizmo of the "Transform Layer" tool of the Image Editor (View and Paint
 * mode). This whole file is Bforartists code.
 *
 * What it is: one #GIZMO_GT_cage_2d around the active layer of a layered image, drawn and used
 * like the cage of the compositor Transform node (compositor_gizmos.cc: same gizmo type, same
 * `transform` flags with uniform scale, same `draw_options` (centre handle and corner handles),
 * theme colours and handle size are the gizmo defaults, matrix bound through custom property
 * callbacks). Nothing is drawn by hand. Move: the centre handle. Scale: the corner and edge
 * handles: corners scale both axes, edges one axis, Shift makes it uniform for the drag (the flag
 * is SCALE, like the mask / stencil cages, not SCALE_UNIFORM like the compositor Transform node
 * cage; the data model has `scale` + optional `scale_y`, FORMAT.md v1.4). Rotate: the handle above the cage.
 *
 * Invariants (a merger or a later change must keep them):
 * - The target is the active entry of the stack of the image shown, a visible, unlocked LEAF
 *   layer with an image (#layer_target_get). Groups, hidden or locked layers, plain images, UV
 *   edit and Mask mode: no gizmo.
 * - The cage "dimensions" are the pixel size of the layer image, the `matrix` property is the
 *   layer's placement in flat (canvas) pixels: location = placed layer centre
 *   (size / 2 + offset), rotation about Z = layer rotation, scale = layer scale. This is the very
 *   placement the GPU drawing and the CPU flatten use (image_drawing_mode_layers.cc,
 *   image_bfa_layers.cc #src_setup_transform): lower left corner of the layer on the canvas
 *   origin, scale and rotation about the layer CENTRE. If one of the three changes its pivot, this
 *   file has to follow.
 * - `matrix_space` maps canvas pixels to region pixels exactly like the image drawing does
 *   (image_instance.hh #compute_screen_space_to_sampler_space_transformation, sima zoom, pan,
 *   aspect). It is recomputed at every draw, so zoom and pan need no message.
 * - The values are written through the RNA properties of #BfaPaintLayer (offset, scale,
 *   rotation) while dragging, plus #layers_property_changed (marks the stored picture stale, the
 *   editor draws the stack on the GPU). No undo step is pushed while dragging. When the drag ends the window manager
 *   calls #layer_gizmo_tweak_finished (BFA hook in wm_gizmo_group.cc, not draw code): if it was confirmed and the
 *   values differ from those at the start, ONE complete layer step is pushed (#layer_gizmo_complete: description
 *   before / after, the pixels of an Auto Apply, its visible follower). The gizmo flag #WM_GIZMO_NEEDS_UNDO is NOT
 *   used: it would push a generic step of the context's undo type. A cancel (Esc, right click) writes the start
 *   values back through the same callback and pushes nothing.
 * - The target is PINNED when a drag starts (#layer_invoke_prepare): the image (pointer and
 *   session uid), the layer's IDProperty group (its identity: the native writer keeps the group of
 *   a surviving layer through reorders) and the values at the start. The setter writes to that
 *   layer only, and does nothing when it is gone (deleted, image removed), so a stack change in the
 *   middle of a drag (a script, a timer) can not make the drag or the Esc restore write another
 *   layer. While the cage is modal #layer_update_state does not run, and the layer operators
 *   refuse (#layer_gizmo_tweaking in their poll), so the stack normally does not change at all
 *   during a drag.
 * - Round 14 (runtime shear, never stored): the placement is M = R * H(shear) * S. Orientation GLOBAL: the cage is the axis aligned
 *   box around the layer (or around all selected layers) and every handle works: the change since the start of the drag is
 *   an affine map A of the canvas, the layer becomes A_linear * M (its centre goes through A) and that is decomposed back
 *   exactly (#placement_decompose): a side handle stretches along the canvas axis. When the result is still a rectangle the
 *   stored values hold it (no shear); when it is a parallelogram the shear is RUNTIME only (#layer_runtime_shear_set), the
 *   cage box and the preview follow it, and the end of the drag applies (bakes) the layer. Orientation LOCAL: the layer's own
 *   rectangle as before (bit for bit the old code path), no shear ever arises. Several layers: Local keeps the uniform corner
 *   handles and inert side handles.
 * - Pixel aspect other than 1: the cage space is stretched vertically, and the cage rotates in that
 *   stretched space, which shears the matrix. During a rotate drag the scale is therefore kept and
 *   the angle is taken from the first axis of the matrix (#layer_matrix_set).
 *
 * Connection: registered (not linked) in space_image.cc by one line; the tool "Transform Layer"
 * (`builtin.layer_transform`, space_toolsystem_toolbar.py) names it as its `widget`, and the tool
 * system links it while the tool is active. #ED_gizmo_poll_or_unlink_delayed_from_tool in the poll
 * keeps the group away while another tool is active.
 *
 * Known differences to the compositor cage: it is bound to the layer, not to a node, so the
 * pivot of scale and rotation is the layer centre, and the group is tool bound (linked by the
 * tool, flags of IMAGE_GGT_gizmo2d) instead of always linked and polled like the compositor ones.
 * `matrix_space` is the exact formula of the image drawing; the compositor gizmo spaces use a
 * simpler form (integer half width, a 0.5 zoom offset), which can differ from the drawing by a
 * fraction of a screen pixel. The pixel aspect of the image is taken into account for the vertical
 * scale of the space only. Move is the centre handle only (CENTER_HANDLE draw option, as the
 * compositor cage): dropping that draw option would make the whole inside of the cage move the
 * layer, the one change to make if drag-inside is wanted.
 */

#include "MEM_guardedalloc.h"

#include "BLI_listbase_iterator.hh"
#include "BLI_math_base.hh"
#include "BLI_math_constants.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_utildefines.hh"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_image.hh"
#include "BKE_main.hh"

#include "DNA_ID.h"
#include "DNA_image_types.h"
#include "DNA_screen_types.h"
#include "DNA_space_types.h"
#include "DNA_userdef_types.h"
#include "DNA_windowmanager_types.h"

#include "ED_gizmo_library.hh"
#include "ED_gizmo_utils.hh"
#include "ED_image.hh"
#include "ED_image_bfa_layers.hh"
#include "ED_screen.hh"

#include "IMB_imbuf.hh"
#include "IMB_imbuf_types.hh"

#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "image_bfa_layer_ops.hh"

namespace blender {

namespace {

namespace layers = ed::image_layers;

/** Smallest and largest scale of the RNA property `BfaPaintLayer.scale`. */
constexpr float LAYER_SCALE_MIN = 1e-3f;
constexpr float LAYER_SCALE_MAX = 1e3f;

struct LayerGizmoGroup {
  wmGizmo *cage = nullptr;
  /* Refreshed by every callback that gets a context (never owned). The property callbacks of the
   * gizmo system get no context but need one for the notifier and the lazy refresh. */
  bContext *C = nullptr;
  ARegion *region = nullptr;
  Image *flat = nullptr;
  uint flat_uid = 0;
  /** The layer's own group in the ID properties of #flat: the identity of the layer (the index
   * changes with every reorder, the group does not). Only compared, dereferenced after #flat was
   * found again in Main. */
  IDProperty *layer_idp = nullptr;
  /** Pixel size of the layer image. */
  float layer_size[2] = {1.0f, 1.0f};
  float aspect_y = 1.0f;
  /** A drag wrote values and no undo step was pushed for it yet. */
  bool changed = false;
  /** Offset x, y, scale x, rotation, scale y when the drag started. */
  float start[5] = {0.0f, 0.0f, 1.0f, 0.0f, 1.0f};
  /** BFA - paint layers (round 14): the runtime shear when the drag started (always 0: a shear never outlives a drag). */
  float start_shear = 0.0f;
  /** Several layers in Global orientation: every handle works (non-uniform scale shears), see multi_matrix_set. */
  bool multi_general = false;
  /** The target as read when the drag started (its stack description is the "before" of the undo step). */
  layers::TransformTarget start_target;
  /** Orientation Global (the cage is the axis aligned box around the layer) and, for the drag, the box and the
   * layer values at its start. Local is the layer's own cage. */
  bool global = false;
  float start_box[4] = {0.0f, 0.0f, 1.0f, 1.0f}; /* centre x, y, size x, y in canvas pixels */
  /** BFA - paint layers (round 11, step 3c): several layers are selected. The cage is then the axis aligned box around ALL of
   * them (the `global` matrix path), corner handles scale uniformly, the rotate handle turns them about the box centre, the
   * side handles do nothing. #targets are the layers (their values as they were when the drag started once it runs). */
  bool multi = false;
  Vector<layers::TransformTarget> targets;
  /** The layers with their values (and the stack description) as they were when the drag started: #targets is refreshed from
   * the live values by every update, which can run between the end of the drag and #layer_gizmo_tweak_finished. */
  Vector<layers::TransformTarget> drag_targets;
};

bool pinned_image_alive_ptr(const LayerGizmoGroup *group, const Image *flat);

/** Live values of one target layer (read through RNA by the layer's identity). */
bool target_values_get(const LayerGizmoGroup *group,
                       const layers::TransformTarget &tg,
                       float r_offset[2],
                       float r_scale[2],
                       float *r_rotation,
                       float *r_shear)
{
  if (!pinned_image_alive_ptr(group, tg.flat) || layers::layer_index_of_group(tg.flat, tg.idp) < 0) {
    return false;
  }
  PointerRNA ptr = RNA_pointer_create_discrete(&tg.flat->id, RNA_BfaPaintLayer, tg.idp);
  RNA_float_get_array(&ptr, "offset", r_offset);
  RNA_float_get_array(&ptr, "scale", r_scale);
  *r_rotation = RNA_float_get(&ptr, "rotation");
  *r_shear = layers::layer_runtime_shear_get(tg.idp); /* BFA - round 14: runtime only */
  return true;
}

/** The box (centre x, y, size x, y) around the live placements of all targets. */
void multi_box_live(const LayerGizmoGroup *group, float r_box[4])
{
  float lo[2] = {1e30f, 1e30f}, hi[2] = {-1e30f, -1e30f};
  for (const layers::TransformTarget &tg : group->targets) {
    layers::TransformTarget live = tg;
    float rot, shear;
    if (!target_values_get(group, tg, live.offset, live.scale, &rot, &shear)) {
      continue;
    }
    live.rotation = rot;
    live.shear = shear;
    float p[4][2];
    layers::layer_transform_corners(live, p);
    for (int j = 0; j < 4; j++) {
      for (int a = 0; a < 2; a++) {
        lo[a] = std::min(lo[a], p[j][a]);
        hi[a] = std::max(hi[a], p[j][a]);
      }
    }
  }
  r_box[0] = 0.5f * (lo[0] + hi[0]);
  r_box[1] = 0.5f * (lo[1] + hi[1]);
  r_box[2] = std::max(hi[0] - lo[0], 1e-3f);
  r_box[3] = std::max(hi[1] - lo[1], 1e-3f);
}

/** Axis aligned box (centre and size, canvas pixels) around the placed layer. */
void layer_box_get(const LayerGizmoGroup *group,
                   const float offset[2],
                   const float scale[2],
                   const float rotation,
                   const float shear,
                   float r_box[4])
{
  const float cx = group->layer_size[0] * 0.5f + offset[0];
  const float cy = group->layer_size[1] * 0.5f + offset[1];
  /* BFA - paint layers (round 14): the half extent of M * (+-hw, +-hh) with M = R * H * S, i.e. of the parallelogram
   * (the box of a sheared layer). With shear 0 this is the old |c| hw + |s| hh form. */
  const float c = std::cos(rotation), s = std::sin(rotation);
  const float hw = group->layer_size[0] * 0.5f * scale[0], hh = group->layer_size[1] * 0.5f * scale[1];
  const float ex = std::abs(c) * hw + std::abs(c * shear - s) * hh;
  const float ey = std::abs(s) * hw + std::abs(s * shear + c) * hh;
  r_box[0] = cx;
  r_box[1] = cy;
  r_box[2] = std::max(2.0f * ex, 1e-3f);
  r_box[3] = std::max(2.0f * ey, 1e-3f);
}

/** The group that is linked now (one per region type of the editor), for #layer_gizmo_tweaking. */
LayerGizmoGroup *g_group = nullptr;

/** The image and layer the gizmo works on. False when there should be no gizmo. Reads the stack,
 * so it is cheap but not free: the poll runs on every event of the region. */
bool layer_target_get(const bContext *C, Image **r_flat, int *r_index, Image **r_layer_image)
{
  /* BFA - paint layers (round 11, fix round 8 item 10): the target list is resolved ONCE, by #layer_transform_targets, the
   * same function the transform operators, the pivot and the bounds use. Several layers get the cage around all of them (see
   * #LayerGizmoGroup::multi); ONE target that is not the active layer (the active one is locked, hidden or a group and
   * another layer is selected) is that layer, not the active one, so the cage, the pivot and the tool agree. */
  {
    const SpaceImage *s = CTX_wm_space_image(C);
    Vector<layers::TransformTarget> many;
    const char *why = nullptr;
    if (s && ELEM(s->mode, SI_MODE_VIEW, SI_MODE_PAINT) && !(s->gizmo_flag & SI_GIZMO_HIDE) &&
        layers::layer_transform_targets(C, many, &why) && !many.is_empty())
    {
      layers::Stack st;
      if (many.size() == 1 && layers::stack_read(many[0].flat, st) && many[0].index < int(st.layers.size())) {
        *r_flat = many[0].flat;
        *r_index = many[0].index;
        *r_layer_image = st.layers[many[0].index].image;
        return true;
      }
      if (many.size() > 1) {
        *r_flat = many[0].flat;
        *r_index = many[0].index;
        *r_layer_image = nullptr;
        return true;
      }
    }
  }
  /* BFA - end */
  const SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr || !ELEM(sima->mode, SI_MODE_VIEW, SI_MODE_PAINT)) {
    /* UV edit and Mask mode have their own gizmos (IMAGE_GGT_gizmo2d*). */
    return false;
  }
  /* The header's gizmo toggle: without the poll an invisible cage would still be hit. */
  if (sima->gizmo_flag & SI_GIZMO_HIDE) {
    return false;
  }
  Image *flat = ED_space_image(sima);
  if (flat == nullptr || ID_IS_LINKED(&flat->id) || !layers::is_layered(flat)) {
    return false;
  }
  /* The compositor Transform node has its own cage on the Viewer image in this editor. A viewer or
   * render result is never layered through the UI (make layered refuses them), but a script can
   * write the stack into one: never show two cages there. */
  if (flat->source == IMA_SRC_VIEWER || ELEM(flat->type, IMA_TYPE_R_RESULT, IMA_TYPE_COMPOSITE)) {
    return false;
  }
  layers::Stack stack;
  if (!layers::stack_read(flat, stack) || stack.active < 0 ||
      stack.active >= int(stack.layers.size()))
  {
    return false;
  }
  const layers::Layer &layer = stack.layers[stack.active];
  if (layer.is_group || layer.image == nullptr || layer.image == flat) {
    return false;
  }
  /* Hidden and locked are inherited from the groups above the layer. */
  const layers::EffectiveParams eff = stack.effective_params()[stack.active];
  if (eff.locked || !eff.visible) {
    return false;
  }
  *r_flat = flat;
  *r_index = stack.active;
  *r_layer_image = layer.image;
  return true;
}

bool layer_poll(const bContext *C, wmGizmoGroupType *gzgt)
{
  if (!ED_gizmo_poll_or_unlink_delayed_from_tool(C, gzgt)) {
    return false;
  }
  if ((U.gizmo_flag & USER_GIZMO_DRAW) == 0 || G.moving) {
    return false;
  }
  Image *flat, *layer_image;
  int index;
  return layer_target_get(C, &flat, &index, &layer_image);
}

/** The same for an image given (a target's flat). */
bool pinned_image_alive_ptr(const LayerGizmoGroup *group, const Image *flat)
{
  if (flat == nullptr || group->C == nullptr) {
    return false;
  }
  Main *bmain = CTX_data_main(group->C);
  for (Image &im : bmain->images) {
    if (&im == flat) {
      return true;
    }
  }
  return false;
}

/** True when the pinned image is still in Main (same pointer and session uid). */
bool pinned_image_alive(const LayerGizmoGroup *group)
{
  if (group->flat == nullptr || group->C == nullptr) {
    return false;
  }
  Main *bmain = CTX_data_main(group->C);
  for (Image &im : bmain->images) {
    if (&im == group->flat) {
      return im.id.session_uid == group->flat_uid;
    }
  }
  return false;
}

/** Pointer to the RNA struct of the layer the gizmo works on, false when it is gone. The layer is
 * found by its identity (its IDProperty group), not by a stored index. */
bool layer_pointer_get(const LayerGizmoGroup *group, PointerRNA *r_ptr)
{
  if (group->layer_idp == nullptr || !pinned_image_alive(group)) {
    return false;
  }
  if (layers::layer_index_of_group(group->flat, group->layer_idp) < 0) {
    return false;
  }
  *r_ptr = RNA_pointer_create_discrete(&group->flat->id, RNA_BfaPaintLayer, group->layer_idp);
  return true;
}

void layer_values_get(const LayerGizmoGroup *group,
                      float r_offset[2],
                      float r_scale[2],
                      float *r_rotation,
                      float *r_shear)
{
  r_offset[0] = r_offset[1] = 0.0f;
  r_scale[0] = r_scale[1] = 1.0f;
  *r_rotation = 0.0f;
  *r_shear = 0.0f;
  PointerRNA ptr;
  if (!layer_pointer_get(group, &ptr)) {
    return;
  }
  RNA_float_get_array(&ptr, "offset", r_offset);
  RNA_float_get_array(&ptr, "scale", r_scale);
  *r_rotation = RNA_float_get(&ptr, "rotation");
  *r_shear = layers::layer_runtime_shear_get(group->layer_idp); /* BFA - round 14: runtime only */
}

/** BFA - paint layers (round 14): the layer \a tg as it was at the start of a drag, with the linear map \a lin (2x2, column
 * major) applied to its linear part and its centre moved to \a centre; returns the decomposed values (the shear is the
 * RUNTIME shear, 0 when the result fits the stored placement). False (nothing written) when the result would be a mirror or
 * degenerate.
 *
 * BFA - paint layers (fix round 9 items 2 + 3): the maps a cage makes most of the time are handled ANALYTICALLY, never through
 * the decomposition, because the decomposition of a product of floats returns values a few ulp off and, for a rotation in the
 * stretched space of a pixel aspect other than 1, a shear that is no shear at all:
 *  - identity (a move, a click): the scale, rotation and shear of the start come back bit exact, only the offset changes
 *    (the centre handle used to perturb scale and rotation by rounding);
 *  - \a rotating (the rotate handle): the map is a rotation of the SCREEN, in canvas pixels it is S^-1 R S with S = diag(1,
 *    aspect_y), no similarity when the aspect is not 1. What a rotation of the layer means is the direction its own X axis
 *    points to, taken from the image of that axis (the rule of the Local path); scale stays, shear stays 0. The centre of a
 *    single layer does not move (the cage centre is the layer centre), its offset stays bit exact;
 *  - similarity (uniform scale by a corner, a rotation of several layers about the box): scale by the factor, rotation added;
 *  - anything else (a side handle, a stretch of several layers) is decomposed exactly, a shear below
 *    #LAYER_SKEW_TOLERANCE_PX is dropped.
 * Lost if reverted: a Global rotate on a non-square pixel image bakes the layer, a move perturbs scale and rotation. */
bool layer_apply_linear(const layers::TransformTarget &tg,
                        const float lin[2][2],
                        const float centre[2],
                        const bool rotating,
                        float r_offset[2],
                        float r_scale[2],
                        float &r_rotation,
                        float &r_shear)
{
  const float cx0 = tg.layer_size[0] * 0.5f + tg.offset[0], cy0 = tg.layer_size[1] * 0.5f + tg.offset[1];
  const bool same_centre = std::abs(centre[0] - cx0) < 1e-3f && std::abs(centre[1] - cy0) < 1e-3f;
  auto set_offset = [&]() {
    /* a centre that did not move keeps the offset of the start exactly (a cancelled drag has to give it back) */
    r_offset[0] = same_centre ? tg.offset[0] : centre[0] - tg.layer_size[0] * 0.5f;
    r_offset[1] = same_centre ? tg.offset[1] : centre[1] - tg.layer_size[1] * 0.5f;
  };
  if (std::abs(lin[0][0] - 1.0f) < 1e-5f && std::abs(lin[1][1] - 1.0f) < 1e-5f && std::abs(lin[0][1]) < 1e-5f &&
      std::abs(lin[1][0]) < 1e-5f)
  {
    set_offset();
    r_scale[0] = tg.scale[0];
    r_scale[1] = tg.scale[1];
    r_rotation = tg.rotation;
    r_shear = tg.shear;
    return true;
  }
  if (tg.shear == 0.0f) {
    if (rotating) {
      const float c = std::cos(tg.rotation), s = std::sin(tg.rotation);
      const float dx = lin[0][0] * c + lin[1][0] * s, dy = lin[0][1] * c + lin[1][1] * s;
      if (std::hypot(dx, dy) > 1e-6f) {
        float angle = std::atan2(dy, dx);
        const float two_pi = float(2.0 * M_PI);
        while (angle - tg.rotation > float(M_PI)) {
          angle -= two_pi;
        }
        while (angle - tg.rotation < -float(M_PI)) {
          angle += two_pi;
        }
        set_offset();
        r_scale[0] = tg.scale[0];
        r_scale[1] = tg.scale[1];
        r_rotation = angle;
        r_shear = 0.0f;
        return true;
      }
    }
    /* lin = [[a, -b], [b, a]] (rotation times a factor) within the shear tolerance of the layer: a similarity */
    const float a = 0.5f * (lin[0][0] + lin[1][1]);
    /* float noise of the cage matrices (1e-7 relative) is not a rotation: a pure factor keeps the rotation of the start exactly */
    const float b_raw = 0.5f * (lin[0][1] - lin[1][0]);
    const float b = std::abs(b_raw) < 1e-6f * std::abs(a) ? 0.0f : b_raw;
    const float resid = std::max(std::abs(lin[0][0] - lin[1][1]), std::abs(lin[0][1] + lin[1][0]));
    const float half_diag = 0.5f * std::hypot(tg.layer_size[0] * tg.scale[0], tg.layer_size[1] * tg.scale[1]);
    const float k = std::hypot(a, b);
    if (k > 1e-6f && resid * half_diag < layers::LAYER_SKEW_TOLERANCE_PX) {
      set_offset();
      r_scale[0] = math::clamp(tg.scale[0] * k, LAYER_SCALE_MIN, LAYER_SCALE_MAX);
      r_scale[1] = math::clamp(tg.scale[1] * k, LAYER_SCALE_MIN, LAYER_SCALE_MAX);
      r_rotation = tg.rotation + std::atan2(b, a);
      r_shear = 0.0f;
      return true;
    }
  }
  float m0[2][2], m1[2][2];
  layers::placement_matrix(tg.rotation, tg.shear, tg.scale, m0);
  for (int col = 0; col < 2; col++) {
    m1[col][0] = lin[0][0] * m0[col][0] + lin[1][0] * m0[col][1];
    m1[col][1] = lin[0][1] * m0[col][0] + lin[1][1] * m0[col][1];
  }
  float scale[2], rot, shear;
  if (!layers::placement_decompose(m1, tg.rotation, rot, shear, scale)) {
    return false;
  }
  r_scale[0] = math::clamp(scale[0], LAYER_SCALE_MIN, LAYER_SCALE_MAX);
  r_scale[1] = math::clamp(scale[1], LAYER_SCALE_MIN, LAYER_SCALE_MAX);
  r_rotation = rot;
  /* the result fits the stored placement when the shear moves no corner by more than #LAYER_SKEW_TOLERANCE_PX (the same
   * constant as global_resize in transform_convert_bfa_image_layer.cc): then no shear, no bake */
  r_shear = layers::layer_shear_negligible(shear, r_scale[1], tg.layer_size[1]) ? 0.0f : shear;
  set_offset();
  return true;
}

/** BFA - paint layers (round 14): the header text of a cage drag that skews (the Scale transform has the same warning in its
 * header, transform_mode_resize.cc): the result is a parallelogram that is applied to the pixels when the drag ends. \a skew
 * false (or null area) gives the header back. */
static void skew_status_text(const bContext *C, const bool skew)
{
  ScrArea *area = C ? CTX_wm_area(C) : nullptr;
  if (area == nullptr) {
    return;
  }
  ED_area_status_text(area, skew ? "Skew: the layer will be applied to the pixels when you release" : nullptr);
}

/* -------------------------------------------------------------------- */
/** \name Matrix Property Callbacks
 * \{ */

void layer_matrix_get(const wmGizmo *gz, wmGizmoProperty * /*gz_prop*/, void *value_p)
{
  float (*matrix)[4] = static_cast<float (*)[4]>(value_p);
  const LayerGizmoGroup *group = static_cast<const LayerGizmoGroup *>(
      gz->parent_gzgroup->customdata);
  unit_m4(matrix);
  if (group->multi) {
    float box[4];
    multi_box_live(group, box);
    const float bloc[3] = {box[0], box[1], 0.0f};
    const float bsize[3] = {box[2], box[3], 1.0f};
    float brot[3][3];
    unit_m3(brot);
    loc_rot_size_to_mat4(matrix, bloc, brot, bsize);
    return;
  }
  float offset[2], scale[2], rotation, shear;
  layer_values_get(group, offset, scale, &rotation, &shear);
  if (group->global) {
    /* Global: the box around the layer, no rotation (the cage dimensions are 1 x 1, the matrix carries the size). */
    float box[4];
    layer_box_get(group, offset, scale, rotation, shear, box);
    const float bloc[3] = {box[0], box[1], 0.0f};
    const float bsize[3] = {box[2], box[3], 1.0f};
    float brot[3][3];
    unit_m3(brot);
    loc_rot_size_to_mat4(matrix, bloc, brot, bsize);
    return;
  }
  /* The placed centre of the layer in canvas pixels. */
  const float loc[3] = {
      group->layer_size[0] * 0.5f + offset[0], group->layer_size[1] * 0.5f + offset[1], 0.0f};
  float rot[3][3];
  axis_angle_to_mat3_single(rot, 'Z', rotation);
  /* Scale first, then rotate: the cage matrix is R * S, the layer's own axes are scaled. */
  const float size[3] = {scale[0], scale[1], 1.0f};
  loc_rot_size_to_mat4(matrix, loc, rot, size);
}

/** Several layers: the change of the box since the drag started (an affine map A of the canvas: the cage was scaled uniformly,
 * turned or moved) is applied to every layer as it was at the start, exactly like the Global path of one layer: the centre goes
 * through A, the two axes through its linear part (their length scales the two stored scales, the rotation of the cage is added
 * to the layer's own). A is a similarity here (uniform corner handles, rotate handle, move), so this is exact. The side handles
 * do nothing. */
void multi_matrix_set(const wmGizmo *gz, const LayerGizmoGroup *group, const float (*matrix)[4])
{
  if (group->C == nullptr) {
    return;
  }
  const int part = gz->highlight_part;
  /* BFA - paint layers (round 14): Local orientation keeps the old behaviour (side handles do nothing); Global makes them
   * work, the layers are stretched along the canvas axes (and sheared, see below). */
  if (!group->multi_general &&
      ELEM(part,
           ED_GIZMO_CAGE2D_PART_SCALE_MIN_X,
           ED_GIZMO_CAGE2D_PART_SCALE_MAX_X,
           ED_GIZMO_CAGE2D_PART_SCALE_MIN_Y,
           ED_GIZMO_CAGE2D_PART_SCALE_MAX_Y))
  {
    return;
  }
  float m0[4][4], m0_inv[4][4], a[4][4], brot[3][3];
  unit_m3(brot);
  const float b_loc[3] = {group->start_box[0], group->start_box[1], 0.0f};
  const float b_size[3] = {group->start_box[2], group->start_box[3], 1.0f};
  loc_rot_size_to_mat4(m0, b_loc, brot, b_size);
  invert_m4_m4(m0_inv, m0);
  mul_m4_m4m4(a, matrix, m0_inv);
  float eul[3];
  const float zero_rot[3] = {0.0f, 0.0f, 0.0f};
  mat4_to_compatible_eulO(eul, zero_rot, EULER_ORDER_XYZ, matrix);
  bool any = false, any_skew = false;
  for (const layers::TransformTarget &tg : group->drag_targets) {
    if (!pinned_image_alive_ptr(group, tg.flat) || layers::layer_index_of_group(tg.flat, tg.idp) < 0) {
      continue;
    }
    float c0[3] = {tg.layer_size[0] * 0.5f + tg.offset[0], tg.layer_size[1] * 0.5f + tg.offset[1], 0.0f};
    float c1[3];
    mul_v3_m4v3(c1, a, c0);
    /* BFA - paint layers (round 14): the linear part of A goes through the whole placement matrix (also non-uniform, a
     * stretch of a rotated layer is a shear), then the result is decomposed exactly. Replaces the old per axis length rule,
     * which gave the same values for the similarities of before. */
    const float lin[2][2] = {{a[0][0], a[0][1]}, {a[1][0], a[1][1]}};
    const float c1_2[2] = {c1[0], c1[1]};
    float scale[2], rotation, shear, offset[2];
    if (!layer_apply_linear(tg, lin, c1_2, part == ED_GIZMO_CAGE2D_PART_ROTATE, offset, scale, rotation, shear)) {
      continue; /* a mirror (a handle dragged through the opposite side): this layer keeps its last value */
    }
    UNUSED_VARS(eul);
    PointerRNA ptr = RNA_pointer_create_discrete(&tg.flat->id, RNA_BfaPaintLayer, tg.idp);
    RNA_float_set_array(&ptr, "offset", offset);
    RNA_float_set_array(&ptr, "scale", scale);
    RNA_float_set(&ptr, "rotation", rotation);
    layers::layer_runtime_shear_set(tg.idp, shear); /* BFA - round 14: runtime only, baked when the drag ends */
    any = true;
    any_skew = any_skew || shear != 0.0f;
  }
  if (any) {
    skew_status_text(group->C, any_skew); /* BFA - round 14 */
    const_cast<LayerGizmoGroup *>(group)->changed = true;
    layers::layers_property_changed(group->C, group->drag_targets[0].flat);
    WM_event_add_notifier(group->C, NC_IMAGE | ND_DISPLAY, group->drag_targets[0].flat);
    if (group->region) {
      ED_region_tag_redraw(group->region);
    }
  }
}

void layer_matrix_set(const wmGizmo *gz, wmGizmoProperty * /*gz_prop*/, const void *value_p)
{
  const float (*matrix)[4] = static_cast<const float (*)[4]>(value_p);
  const LayerGizmoGroup *group = static_cast<const LayerGizmoGroup *>(
      gz->parent_gzgroup->customdata);
  if (group->multi) {
    multi_matrix_set(gz, group, matrix);
    return;
  }
  PointerRNA ptr;
  if (group->C == nullptr || !layer_pointer_get(group, &ptr)) {
    return;
  }

  float loc[3], rot[3][3], size[3];
  mat4_to_loc_rot_size(loc, rot, size, matrix);

  float offset_old[2], scale_old[2], rotation_old, shear_old;
  layer_values_get(group, offset_old, scale_old, &rotation_old, &shear_old);

  if (group->global) {
    /* Global: the matrix is the box around the layer, scaled / turned / moved by the handles. The change since the start of
     * the drag (an affine map A of the canvas) is applied to the layer as it was at the start: its centre goes through A, its
     * two axes go through the linear part of A (their lengths scale the two stored scales, the layer keeps its angle, plus the
     * rotation of the cage). A scale along the canvas axes of a rotated layer therefore changes both stored scales. */
    const float *st = group->start;
    const float start_offset[2] = {st[0], st[1]};
    const float start_scale[2] = {st[2], st[4]};
    const float start_rot = st[3];
    float m0[4][4], m0_inv[4][4], a[4][4];
    float brot[3][3];
    unit_m3(brot);
    const float b_loc[3] = {group->start_box[0], group->start_box[1], 0.0f};
    const float b_size[3] = {group->start_box[2], group->start_box[3], 1.0f};
    loc_rot_size_to_mat4(m0, b_loc, brot, b_size);
    invert_m4_m4(m0_inv, m0);
    mul_m4_m4m4(a, matrix, m0_inv);
    float c0[3] = {group->layer_size[0] * 0.5f + start_offset[0], group->layer_size[1] * 0.5f + start_offset[1], 0.0f};
    float c1[3];
    mul_v3_m4v3(c1, a, c0);
    /* BFA - paint layers (round 14): the layer becomes L * M0 (L = the linear part of A), decomposed exactly into rotation,
     * shear and the two scales: a side handle stretches along the canvas axis and shears a rotated layer, the rotate handle
     * adds its angle, nothing else changes. Replaces the old per axis length rule (exact only for rotations of 0 / 90
     * degrees). Lost if reverted: Global cage drags of a rotated layer are skewed again. */
    layers::TransformTarget tg0 = group->start_target;
    tg0.layer_size[0] = group->layer_size[0];
    tg0.layer_size[1] = group->layer_size[1];
    tg0.scale[0] = start_scale[0];
    tg0.scale[1] = start_scale[1];
    tg0.rotation = start_rot;
    tg0.shear = group->start_shear;
    const float lin[2][2] = {{a[0][0], a[0][1]}, {a[1][0], a[1][1]}};
    const float c1_2[2] = {c1[0], c1[1]};
    float g_offset[2], g_scale[2], g_rotation, g_shear;
    if (!layer_apply_linear(tg0, lin, c1_2, gz->highlight_part == ED_GIZMO_CAGE2D_PART_ROTATE, g_offset, g_scale, g_rotation, g_shear)) {
      return; /* a mirror: the layer keeps its last value */
    }
    UNUSED_VARS(start_offset);
    if (g_offset[0] == offset_old[0] && g_offset[1] == offset_old[1] && g_scale[0] == scale_old[0] &&
        g_scale[1] == scale_old[1] && g_rotation == rotation_old && g_shear == shear_old)
    {
      return;
    }
    RNA_float_set_array(&ptr, "offset", g_offset);
    RNA_float_set_array(&ptr, "scale", g_scale);
    RNA_float_set(&ptr, "rotation", g_rotation);
    layers::layer_runtime_shear_set(group->layer_idp, g_shear); /* BFA - round 14: runtime only, baked when the drag ends */
    skew_status_text(group->C, g_shear != 0.0f);
    const_cast<LayerGizmoGroup *>(group)->changed = true;
    layers::layers_property_changed(group->C, group->flat);
    WM_event_add_notifier(group->C, NC_IMAGE | ND_DISPLAY, group->flat);
    if (group->region) {
      ED_region_tag_redraw(group->region);
    }
    return;
  }

  /* Rotation can't be extracted from the matrix when the cage width or height is zero. Take the
   * angle closest to the current one, like the compositor Transform node gizmo does. */
  float rotation = rotation_old;
  float scale[2] = {math::clamp(size[0], LAYER_SCALE_MIN, LAYER_SCALE_MAX),
                    math::clamp(size[1], LAYER_SCALE_MIN, LAYER_SCALE_MAX)};
  const bool rotating = gz->highlight_part == ED_GIZMO_CAGE2D_PART_ROTATE;
  if (rotating && group->aspect_y != 1.0f) {
    /* The cage rotated in the vertically stretched space of the editor: the matrix is sheared and
     * its scale is not the layer's. Keep the scale, take the angle of the first axis (a direction
     * of the canvas, which is the layer's rotation). */
    scale[0] = scale_old[0];
    scale[1] = scale_old[1];
    if (len_v2(matrix[0]) > 1e-6f) {
      float angle = atan2f(matrix[0][1], matrix[0][0]);
      const float two_pi = float(2.0 * M_PI);
      while (angle - rotation_old > float(M_PI)) {
        angle -= two_pi;
      }
      while (angle - rotation_old < -float(M_PI)) {
        angle += two_pi;
      }
      rotation = angle;
    }
  }
  else if (size[0] != 0.0f && size[1] != 0.0f) {
    float eul[3];
    const float oldrot[3] = {0.0f, 0.0f, rotation_old};
    mat4_to_compatible_eulO(eul, oldrot, EULER_ORDER_XYZ, matrix);
    rotation = eul[2];
  }
  const float offset[2] = {loc[0] - group->layer_size[0] * 0.5f,
                           loc[1] - group->layer_size[1] * 0.5f};

  if (offset[0] == offset_old[0] && offset[1] == offset_old[1] && scale[0] == scale_old[0] &&
      scale[1] == scale_old[1] &&
      rotation == rotation_old)
  {
    return;
  }
  RNA_float_set_array(&ptr, "offset", offset);
  RNA_float_set_array(&ptr, "scale", scale);
  RNA_float_set(&ptr, "rotation", rotation);
  const_cast<LayerGizmoGroup *>(group)->changed = true;

  /* What the property update of the Layers panel does: the stored picture is stale (refreshed
   * lazily), the editor and the panel redraw. */
  layers::layers_property_changed(group->C, group->flat);
  WM_event_add_notifier(group->C, NC_IMAGE | ND_DISPLAY, group->flat);
  if (group->region) {
    ED_region_tag_redraw(group->region);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Gizmo Group Callbacks
 * \{ */

void layer_setup(const bContext * /*C*/, wmGizmoGroup *gzgroup)
{
  LayerGizmoGroup *group = MEM_new<LayerGizmoGroup>(__func__);
  group->cage = WM_gizmo_new("GIZMO_GT_cage_2d", gzgroup, nullptr);

  /* The same flags as the compositor Transform node gizmo. */
  RNA_enum_set(group->cage->ptr,
               "transform",
               ED_GIZMO_CAGE_XFORM_FLAG_TRANSLATE | ED_GIZMO_CAGE_XFORM_FLAG_ROTATE |
                   ED_GIZMO_CAGE_XFORM_FLAG_SCALE);
  RNA_enum_set(group->cage->ptr,
               "draw_options",
               ED_GIZMO_CAGE_DRAW_FLAG_XFORM_CENTER_HANDLE |
                   ED_GIZMO_CAGE_DRAW_FLAG_CORNER_HANDLES);

  /* No WM_GIZMO_NEEDS_UNDO: the drag pushes its own step, see the file header. */
  g_group = group;
  gzgroup->customdata = group;
  gzgroup->customdata_free = [](void *customdata) {
    LayerGizmoGroup *g = static_cast<LayerGizmoGroup *>(customdata);
    if (g_group == g) {
      g_group = nullptr;
    }
    MEM_delete(g);
  };
}

/** Pick up the layer, its size and the context. Hides the cage when there is nothing to show. */
void layer_update_state(const bContext *C, wmGizmoGroup *gzgroup)
{
  LayerGizmoGroup *group = static_cast<LayerGizmoGroup *>(gzgroup->customdata);
  group->C = const_cast<bContext *>(C);
  group->region = CTX_wm_region(C);
  if (group->cage->state & WM_GIZMO_STATE_MODAL) {
    /* The target is pinned for the whole drag. */
    return;
  }

  Image *flat = nullptr;
  Image *layer_image = nullptr;
  int index = -1;
  if (!layer_target_get(C, &flat, &index, &layer_image)) {
    group->flat = nullptr;
    group->layer_idp = nullptr;
    WM_gizmo_set_flag(group->cage, WM_GIZMO_HIDDEN, true);
    return;
  }
  group->flat = flat;
  group->flat_uid = flat->id.session_uid;
  group->layer_idp = layers::layer_group_at(flat, index);
  /* BFA - paint layers (round 11): several layers: one cage around all of them, uniform corners, no side handles. */
  {
    Vector<layers::TransformTarget> many;
    const char *why = nullptr;
    group->multi = layers::layer_transform_targets(C, many, &why) && many.size() > 1;

    if (group->multi) {
      group->targets = many;
      group->global = true;
      /* BFA - paint layers (round 14): Global orientation: every handle works (non-uniform corner and side handles); Local
       * keeps the uniform corners and the inert side handles. */
      group->multi_general = layers::orientation_global_get(flat);
      float aspx = 1.0f, aspy = 1.0f;
      ED_space_image_get_aspect(CTX_wm_space_image(C), &aspx, &aspy);
      group->aspect_y = aspy;
      const float dims_one[2] = {1.0f, 1.0f};
      RNA_enum_set(group->cage->ptr,
                   "transform",
                   ED_GIZMO_CAGE_XFORM_FLAG_TRANSLATE | ED_GIZMO_CAGE_XFORM_FLAG_ROTATE |
                       (group->multi_general ? ED_GIZMO_CAGE_XFORM_FLAG_SCALE :
                                               ED_GIZMO_CAGE_XFORM_FLAG_SCALE_UNIFORM));
      RNA_float_set_array(group->cage->ptr, "dimensions", dims_one);
      WM_gizmo_set_flag(group->cage, WM_GIZMO_HIDDEN, false);
      return;
    }
    group->targets.clear();
    group->multi_general = false;
    RNA_enum_set(group->cage->ptr,
                 "transform",
                 ED_GIZMO_CAGE_XFORM_FLAG_TRANSLATE | ED_GIZMO_CAGE_XFORM_FLAG_ROTATE |
                     ED_GIZMO_CAGE_XFORM_FLAG_SCALE);
  }
  /* BFA - end */
  {
    float aspx = 1.0f, aspy = 1.0f;
    ED_space_image_get_aspect(CTX_wm_space_image(C), &aspx, &aspy);
    group->aspect_y = aspy;
  }

  /* The layer image can have any size, also another one than the canvas. */
  float size[2] = {1.0f, 1.0f};
  if (layer_image) {
    ImBuf *ibuf = BKE_image_acquire_ibuf(layer_image, nullptr, nullptr);
    if (ibuf && ibuf->x > 0 && ibuf->y > 0) {
      size[0] = float(ibuf->x);
      size[1] = float(ibuf->y);
    }
    BKE_image_release_ibuf(layer_image, ibuf, nullptr);
  }
  copy_v2_v2(group->layer_size, size);
  /* BFA - paint layers (round 14): the Orientation setting decides again (round 8 had forced the layer's own rectangle
   * because the format could not store a stretch along the canvas axes of a rotated layer; with `shear` it can). Global: the
   * axis aligned box around the layer with working side handles (a rotated layer is sheared); Local: the layer's own
   * rectangle, or its parallelogram when it is sheared. Lost if reverted: the cage is always the layer's own rectangle. */
  group->global = layers::orientation_global_get(flat);
  /* BFA - end */
  const float dims_global[2] = {1.0f, 1.0f};
  RNA_float_set_array(group->cage->ptr, "dimensions", group->global ? dims_global : size);
  WM_gizmo_set_flag(group->cage, WM_GIZMO_HIDDEN, false);
}

void layer_refresh(const bContext *C, wmGizmoGroup *gzgroup)
{
  LayerGizmoGroup *group = static_cast<LayerGizmoGroup *>(gzgroup->customdata);
  layer_update_state(C, gzgroup);

  wmGizmoPropertyFnParams params{};
  params.value_get_fn = layer_matrix_get;
  params.value_set_fn = layer_matrix_set;
  params.range_get_fn = nullptr;
  params.user_data = group;
  WM_gizmo_target_property_def_func(group->cage, "matrix", &params);
}

/** Space of the cage: canvas pixels (origin in the lower left corner of the image) to region
 * pixels, with the very formula of the image drawing (#compute_screen_space_to_sampler_space_
 * transformation: zoom, pan = -offset * zoom, half pixel offsets, pixel aspect on y). */
void layer_matrix_space_set(const SpaceImage *sima,
                            const ARegion *region,
                            const float canvas_size[2],
                            float r_matrix[4][4])
{
  float aspx = 1.0f, aspy = 1.0f;
  ED_space_image_get_aspect(const_cast<SpaceImage *>(sima), &aspx, &aspy);
  const float zoom = sima->zoom;
  unit_m4(r_matrix);
  r_matrix[0][0] = zoom;
  r_matrix[1][1] = zoom * aspy;
  r_matrix[3][0] = 0.5f * float(region->winx) + 0.5f - sima->xof * zoom -
                   zoom * (0.5f + 0.5f * canvas_size[0]);
  r_matrix[3][1] = 0.5f * float(region->winy) + 0.5f - sima->yof * zoom -
                   zoom * aspy * (0.5f + 0.5f * canvas_size[1]);
}

void layer_draw_prepare(const bContext *C, wmGizmoGroup *gzgroup)
{
  LayerGizmoGroup *group = static_cast<LayerGizmoGroup *>(gzgroup->customdata);
  wmGizmo *gz = group->cage;
  layer_update_state(C, gzgroup);
  const SpaceImage *sima = CTX_wm_space_image(C);
  const ARegion *region = CTX_wm_region(C);
  if (group->flat == nullptr || sima == nullptr || region == nullptr) {
    return;
  }
  int w = 1, h = 1;
  ED_space_image_get_size(const_cast<SpaceImage *>(sima), &w, &h);
  const float canvas_size[2] = {float(w), float(h)};
  layer_matrix_space_set(sima, region, canvas_size, gz->matrix_space);

  /* Read the placement back on every draw: the sidebar fields, Clear / Fit / Apply and undo change
   * the layer without a gizmo refresh. */
  wmGizmoProperty *gz_prop = WM_gizmo_target_property_find(gz, "matrix");
  if (WM_gizmo_target_property_is_valid(gz_prop)) {
    WM_gizmo_target_property_float_get_array(gz, gz_prop, &gz->matrix_offset[0][0]);
  }
}

void layer_invoke_prepare(const bContext *C,
                          wmGizmoGroup *gzgroup,
                          wmGizmo * /*gz*/,
                          const wmEvent * /*event*/)
{
  /* The layer, the size and the context have to be current when a drag starts: pin them. */
  layer_update_state(C, gzgroup);
  LayerGizmoGroup *group = static_cast<LayerGizmoGroup *>(gzgroup->customdata);
  group->changed = false;
  if (group->multi) {
    /* the layers as they are now (with the stack description for the undo step), and the box they make */
    const char *why = nullptr;
    group->drag_targets.clear();
    layers::layer_transform_targets(C, group->drag_targets, &why, true);
    multi_box_live(group, group->start_box);
    return;
  }
  {
    const char *reason = nullptr;
    group->start_target = layers::TransformTarget();
    /* BFA - paint layers (fix round 8 item 10): the one target of the resolver, not always the active layer. */
    Vector<layers::TransformTarget> one;
    if (layers::layer_transform_targets(C, one, &reason, true) && one.size() == 1) {
      group->start_target = one[0];
    }
    /* BFA - end */
  }
  float offset[2], scale[2], rotation, shear;
  layer_values_get(group, offset, scale, &rotation, &shear);
  group->start[0] = offset[0];
  group->start[1] = offset[1];
  group->start[2] = scale[0];
  group->start[3] = rotation;
  group->start[4] = scale[1];
  group->start_shear = shear;
  layer_box_get(group, offset, scale, rotation, shear, group->start_box);
}

/** \} */

}  // namespace

void ed::image_layers::layer_gizmo_tweak_finished(bContext *C, wmGizmoGroup *gzgroup, const bool cancel)
{
  if (gzgroup == nullptr || gzgroup->type == nullptr ||
      !STREQ(gzgroup->type->idname, "IMAGE_GGT_bfa_layer_transform") || gzgroup->customdata == nullptr)
  {
    return;
  }
  LayerGizmoGroup *group = static_cast<LayerGizmoGroup *>(gzgroup->customdata);
  const bool changed = group->changed;
  group->changed = false;
  skew_status_text(C, false); /* BFA - paint layers (round 14): the header comes back */
  if (cancel || !changed) {
    layers::layer_runtime_shear_clear(); /* BFA - paint layers (round 14): a cancelled drag leaves no runtime shear behind */
    return;
  }
  if (group->multi) {
    bool moved = false;
    for (const layers::TransformTarget &tg : group->drag_targets) {
      float o[2], s[2], r, sh;
      if (target_values_get(group, tg, o, s, &r, &sh)) {
        moved = moved || o[0] != tg.offset[0] || o[1] != tg.offset[1] || s[0] != tg.scale[0] ||
                s[1] != tg.scale[1] || r != tg.rotation || sh != tg.shear;
      }
    }
    if (moved) {
      layers::layer_gizmo_complete_multi(C, "Transform Layers", group->drag_targets);
    }
    return;
  }
  /* Unless it ended where it started (a click without a move). */
  float offset[2], scale[2], rotation, shear;
  layer_values_get(group, offset, scale, &rotation, &shear);
  if (offset[0] != group->start[0] || offset[1] != group->start[1] || scale[0] != group->start[2] ||
      rotation != group->start[3] || scale[1] != group->start[4] || shear != group->start_shear)
  {
    layers::layer_gizmo_complete(C, "Transform Layer", group->start_target);
  }
}

bool ed::image_layers::layer_gizmo_tweaking()
{
  return g_group != nullptr && g_group->cage != nullptr &&
         (g_group->cage->state & WM_GIZMO_STATE_MODAL) != 0;
}

bool ed::image_layers::layer_gizmo_debug(int &r_index, bool &r_multi, bool &r_hidden)
{
  r_index = -1;
  r_multi = false;
  r_hidden = true;
  if (g_group == nullptr || g_group->cage == nullptr) {
    return false;
  }
  r_multi = g_group->multi;
  r_hidden = (g_group->cage->flag & WM_GIZMO_HIDDEN) != 0;
  if (g_group->flat != nullptr && g_group->layer_idp != nullptr) {
    r_index = layers::layer_index_of_group(g_group->flat, g_group->layer_idp);
  }
  return true;
}

void IMAGE_GGT_bfa_layer_transform(wmGizmoGroupType *gzgt)
{
  gzgt->name = "Transform Layer";
  gzgt->idname = "IMAGE_GGT_bfa_layer_transform";

  /* Flags of the other tool gizmo groups of this editor (IMAGE_GGT_gizmo2d): the group follows
   * the tool, draws in the 2D tools pass, and its refresh waits until a drag is over. */
  gzgt->flag |= (WM_GIZMOGROUPTYPE_DRAW_MODAL_EXCLUDE | WM_GIZMOGROUPTYPE_TOOL_FALLBACK_KEYMAP |
                 WM_GIZMOGROUPTYPE_DELAY_REFRESH_FOR_TWEAK | WM_GIZMOGROUPTYPE_2D_TOOL);

  gzgt->gzmap_params.spaceid = SPACE_IMAGE;
  gzgt->gzmap_params.regionid = RGN_TYPE_WINDOW;

  gzgt->poll = layer_poll;
  gzgt->setup = layer_setup;
  gzgt->setup_keymap = WM_gizmogroup_setup_keymap_generic_maybe_drag;
  gzgt->draw_prepare = layer_draw_prepare;
  gzgt->refresh = layer_refresh;
  gzgt->invoke_prepare = layer_invoke_prepare;
}

}  // namespace blender
