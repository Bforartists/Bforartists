/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edtransform
 *
 * BFA - paint layers: transform conversion of the active layer of a layered image in the Image
 * Editor (View and Paint mode), so that `transform.translate / rotate / resize`, the 2D gizmo
 * groups (arrows, ring, scale boxes) and the Move / Rotate / Scale tools work on the layer. This
 * whole file is Bforartists code, modelled on `transform_convert_sequencer_image.cc`.
 *
 * Design: the layer has three TransData points, the centre of the placed layer and two control
 * points one unit away along its own X and Y axes (an "L"). The transform system moves them; the
 * result is read back: translation from the centre point, scale from the lengths of the two
 * control vectors, rotation from the transform value (sign flipped). This is exactly what the sequencer preview
 * does for a strip, so pivots (bounding box centre, 2D cursor), axis constraints, numeric input,
 * snapping increments, Esc and redo come for free.
 *
 * Invariants (a merger or a later change must keep them):
 * - Transform space is the one of UV editing: canvas pixels / canvas size, times `t->aspect`
 *   (isotropic). The 2D cursor (`sima->cursor`, a fraction of the canvas) then is the pivot
 *   with no conversion (`calculateCenterCursor2D`).
 * - Only the target of #ed::image_layers::layer_transform_target is transformed: the active
 *   leaf layer, visible and unlocked. Anything else: a warning and no data, the transform cancels
 *   cleanly. In View / Paint mode of a layered image this type is chosen BEFORE the UV one, so a
 *   transform there never moves UVs (also not with a mesh in Edit Mode).
 * - Values are written through the RNA properties of #BfaPaintLayer (same as the cage gizmo).
 *   Translation sets the offset only, rotation sets offset and rotation, scale sets offset and
 *   scale. Scale with the Local orientation acts along the layer's own axes (only scale / scale_y change, a shear the layer
 *   has stays); with any other orientation (Global: the canvas axes) the two control vectors give the linear map L the
 *   transform applied (L = [hx hy] * R^-1) and the placement becomes L * M, decomposed exactly into rotation, shear and
 *   the two scales (round 14, runtime shear, never stored): a stretch along the canvas X of a rotated layer is a shear, nothing is
 *   approximated. Rotation adds to the rotation and keeps scale and shear.
 * - One user undo step per finished transform: the target (with the stack description before) is read when
 *   the transform starts, the complete layer step is pushed from #special_aftertrans_update__bfa_image_layer
 *   (#layer_transform_complete: description before / after, the pixels of an Auto Apply) marked `skip`; the generic
 *   undo push of the finishing operator ("Move", "Transform" ...) is its visible follower. A cancel restores the start values and pushes nothing. While a transform runs the layer
 *   operators refuse (#layer_transform_running_set).
 *
 * Several layers (round 11, step 3b): when more than one layer is selected (#layer_transform_targets) every one of them
 * gets its own group of 7 points: the three control points above and four corner points (they only define the pivot:
 * the bounding box centre is the centre of the box of all corners, the median the mean of the layer centres; the control
 * points carry TD_NOCENTER). One layer keeps the 3 point layout, bit for bit. Move and Rotate read the control points of
 * each layer back (exact for any selection: each layer centre moves or turns about the common pivot, the rotation is
 * added to each layer's own). Scale: with layers of different rotations only a UNIFORM scale is representable (a
 * non-uniform one along the canvas axes is a shear), so the result is computed from the scale factor alone (centres
 * scale about the pivot, every scale is multiplied by the factor), a constraint is ignored with one report; with the
 * same rotation on every layer the control points are read as for one layer (own axes, constraints work). Never an
 * approximation. Undo: one step for all (#layer_transform_complete_multi), Esc restores all.
 *
 * Connection: `TransConvertType_BfaImageLayer` is chosen in `convert_type_get`
 * (transform_convert.cc), declared in transform_convert.hh, the file is listed in the CMake file
 * of this module. The 2D gizmo groups find the layer through transform_gizmo_2d.cc.
 */

#include "MEM_guardedalloc.h"

#include "DNA_screen_types.h"
#include "DNA_space_types.h"
#include "DNA_view3d_types.h" /* V3D_ORIENT_LOCAL */

#include "BKE_context.hh"
#include "BKE_report.hh"

#include "BLI_math_base.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_math_vector.hh"

#include "ED_image_bfa_layers.hh"

#include "transform.hh"
#include "transform_convert.hh"

namespace blender::ed::transform {

namespace {

namespace layers = ed::image_layers;

struct TransDataLayer {
  layers::TransformTarget target;
  /** Fixed when the transform starts (the mode does not change while it runs). */
  const char *undo_name;
  bool warned_negative = false;
};

/** BFA - paint layers (round 11): the several-layer transform, kept in `tc->data[0].extra` instead of #TransDataLayer
 * (`tc->data_len` is 7 per layer, never 3, which tells the two apart). */
constexpr int POINTS_PER_LAYER = 7;
struct TransDataLayers {
  Vector<layers::TransformTarget> targets;
  const char *undo_name;
  bool warned_negative = false;
  bool warned_uniform = false;
  /** Rotations differ: only a uniform scale is representable. */
  bool uniform_only = false;
};

}  // namespace

/** BFA - paint layers (round 14): true while the running transform uses the layer's own axes (Local orientation). Any other
 * orientation (Global, canvas axes) takes the exact decomposition path (#global_resize). Asked on every recalculation: the
 * X / Y keys cycle `orient_curr` while the transform runs. */
static bool orientation_is_local(const TransInfo *t)
{
  return t->orient[t->orient_curr].type == V3D_ORIENT_LOCAL;
}

/** BFA - paint layers (round 14): the layer \a tg after the transform applied the linear map L to its control points: \a hx and
 * \a hy are the images of its two unit control vectors (R(rotation) columns), so L = [hx hy] * R^-1 and the new linear part is
 * L * M with M = R * H * S. Decomposed back exactly. False when the result is a mirror or its scale leaves 1e-3 .. 1e3. */
static bool global_resize(const layers::TransformTarget &tg,
                          const float2 hx,
                          const float2 hy,
                          float r_scale[2],
                          float &r_rotation,
                          float &r_shear)
{
  const float c = std::cos(tg.rotation), s = std::sin(tg.rotation);
  /* columns of L: L * e_x = hx * c - hy * s, L * e_y = hx * s + hy * c */
  const float2 l0 = hx * c - hy * s;
  const float2 l1 = hx * s + hy * c;
  float m0[2][2], m1[2][2];
  layers::placement_matrix(tg.rotation, tg.shear, tg.scale, m0);
  for (int col = 0; col < 2; col++) {
    m1[col][0] = l0.x * m0[col][0] + l1.x * m0[col][1];
    m1[col][1] = l0.y * m0[col][0] + l1.y * m0[col][1];
  }
  if (!layers::placement_decompose(m1, tg.rotation, r_rotation, r_shear, r_scale)) {
    return false;
  }
  /* Does the result FIT the stored placement (offset, scale, scale_y, rotation)? Yes when the shear moves no corner of the layer
   * by more than #LAYER_SKEW_TOLERANCE_PX (0.05 px, one constant for this tool and the cage, fix round 9 item 4; it was 2e-3 px
   * of a doubled height, which baked a layer for the rounding of a nearly square result): uniform factors, unrotated layers,
   * quarter turns (axes swapped) and every case where the layer stays a rectangle. Then the shear is 0 and the values are exact
   * to that tolerance: no bake. Any larger shear is a real parallelogram: the caller keeps it as the RUNTIME shear and the end
   * of the transform applies it. */
  if (layers::layer_shear_negligible(r_shear, r_scale[1], tg.layer_size[1])) {
    r_shear = 0.0f;
  }
  return r_scale[0] >= 1e-3f && r_scale[0] <= 1e3f && r_scale[1] >= 1e-3f && r_scale[1] <= 1e3f;
}

static void layer_transform_free(TransInfo * /*t*/,
                                 TransDataContainer *tc,
                                 TransCustomData * /*custom_data*/)
{
  if (tc->data != nullptr && tc->data_len > 0) {
    if (tc->data_len == 3) {
      MEM_delete(static_cast<TransDataLayer *>(tc->data[0].extra));
    }
    else {
      MEM_delete(static_cast<TransDataLayers *>(tc->data[0].extra));
    }
  }
  layers::layer_transform_running_set(false);
}

static void layer_to_transdata(const TransInfo *t,
                               const layers::TransformTarget &target,
                               TransData *td,
                               TransData2D *td2d,
                               const int vert_index)
{
  const float cx = (0.5f * target.layer_size[0] + target.offset[0]) / target.canvas_size[0];
  const float cy = (0.5f * target.layer_size[1] + target.offset[1]) / target.canvas_size[1];
  float vertex[2] = {cx * t->aspect[0], cy * t->aspect[1]};
  const float origin[2] = {vertex[0], vertex[1]};
  if (vert_index == 1) {
    vertex[0] += std::cos(target.rotation);
    vertex[1] += std::sin(target.rotation);
  }
  else if (vert_index == 2) {
    vertex[0] -= std::sin(target.rotation);
    vertex[1] += std::cos(target.rotation);
  }
  td2d->loc[0] = vertex[0];
  td2d->loc[1] = vertex[1];
  td2d->loc2d = nullptr;
  td->loc = td2d->loc;
  copy_v3_v3(td->iloc, td->loc);
  td->center[0] = origin[0];
  td->center[1] = origin[1];
  unit_m3(td->mtx);
  unit_m3(td->smtx);
  axis_angle_to_mat3_single(td->axismtx, 'Z', target.rotation);
  normalize_m3(td->axismtx);
  td->flag |= TD_SELECTED;
  td->dist = 0.0f;
}

/** The 7 points of layer \a k of \a targets (see the header comment): 3 control points, 4 corners. */
static void layers_to_transdata(const TransInfo *t,
                                const layers::TransformTarget &target,
                                TransData *td,
                                TransData2D *td2d)
{
  for (int i = 0; i < 3; i++) {
    layer_to_transdata(t, target, td + i, td2d + i, i);
    td[i].flag |= TD_NOCENTER; /* only the corners define the pivot of several layers */
  }
  float corners[4][2];
  layers::layer_transform_corners(target, corners);
  for (int j = 0; j < 4; j++) {
    TransData *tj = td + 3 + j;
    TransData2D *t2 = td2d + 3 + j;
    t2->loc[0] = corners[j][0] / target.canvas_size[0] * t->aspect[0];
    t2->loc[1] = corners[j][1] / target.canvas_size[1] * t->aspect[1];
    t2->loc[2] = 0.0f;
    t2->loc2d = nullptr;
    tj->loc = t2->loc;
    copy_v3_v3(tj->iloc, tj->loc);
    copy_v3_v3(tj->center, tj->loc);
    unit_m3(tj->mtx);
    unit_m3(tj->smtx);
    unit_m3(tj->axismtx);
    tj->flag |= TD_SELECTED;
    tj->dist = 0.0f;
  }
}

static void createTransBfaImageLayer(bContext *C, TransInfo *t)
{
  TransDataContainer *tc = TRANS_DATA_CONTAINER_FIRST_SINGLE(t);
  layers::TransformTarget target;
  const char *reason = nullptr;
  /* Only these three modes have a meaning for a layer; mirror, shear, push / pull, to sphere, align ... are
   * refused instead of writing nonsense. */
  if (!ELEM(t->mode, TFM_TRANSLATION, TFM_ROTATION, TFM_RESIZE)) {
    BKE_report(t->reports, RPT_WARNING, "This transform is not available for a layer");
    tc->data_len = 0;
    return;
  }
  /* BFA - paint layers (round 11): one layer (the usual case) takes the old path unchanged, several the 7 point layout. */
  Vector<layers::TransformTarget> targets;
  if (!layers::layer_transform_targets(C, targets, &reason, true)) {
    BKE_report(t->reports, RPT_WARNING, reason ? reason : "The layer cannot be transformed");
    tc->data_len = 0;
    return;
  }
  if (targets.size() > 1) {
    const int n = int(targets.size());
    tc->custom.type.free_cb = layer_transform_free;
    tc->data_len = n * POINTS_PER_LAYER;
    TransData *td = tc->data = MEM_new_array_zeroed<TransData>(tc->data_len, "TransLayers TransData");
    TransData2D *td2d = tc->data_2d = MEM_new_array_zeroed<TransData2D>(tc->data_len, "TransLayers TransData2D");
    for (int k = 0; k < n; k++) {
      layers_to_transdata(t, targets[k], td + k * POINTS_PER_LAYER, td2d + k * POINTS_PER_LAYER);
    }
    TransDataLayers *set = MEM_new<TransDataLayers>("TransLayers TransDataLayers");
    set->targets = targets;
    set->undo_name = t->mode == TFM_ROTATION ? "Rotate Layers" :
                     t->mode == TFM_RESIZE   ? "Scale Layers" :
                                               "Move Layers";
    for (int k = 1; k < n; k++) {
      /* exact comparison on purpose: "the same rotation" must be the same stored value */
      set->uniform_only = set->uniform_only || targets[k].rotation != targets[0].rotation;
    }
    td->extra = set;
    layers::layer_transform_running_set(true);
    return;
  }
  target = targets[0];
  /* BFA - end */
  tc->custom.type.free_cb = layer_transform_free;
  tc->data_len = 3;
  TransData *td = tc->data = MEM_new_array_zeroed<TransData>(3, "TransLayer TransData");
  TransData2D *td2d = tc->data_2d = MEM_new_array_zeroed<TransData2D>(3,
                                                                      "TransLayer TransData2D");
  for (int i = 0; i < 3; i++) {
    layer_to_transdata(t, target, td + i, td2d + i, i);
  }
  TransDataLayer *tdl = MEM_new<TransDataLayer>("TransLayer TransDataLayer");
  tdl->target = target;
  tdl->undo_name = t->mode == TFM_ROTATION ? "Rotate Layer" :
                   t->mode == TFM_RESIZE   ? "Scale Layer" :
                                             "Move Layer";
  td->extra = tdl;
  layers::layer_transform_running_set(true);
}

/** Several layers: write the result of the running transform into every layer (see the header comment). */
static void recalc_layers(TransInfo *t, TransDataContainer *tc)
{
  TransDataLayers *set = static_cast<TransDataLayers *>(tc->data[0].extra);
  const bool resize = t->mode == TFM_RESIZE;
  /* the factor of a uniform scale: the value of the constrained axis when a constraint is on, else the (uniform) value */
  float factor = t->values_final[0];
  /* A constraint shows in the values: applyResize sets the unconstrained components to 1 (the axis bits of `con.mode` are not
   * reliable here, measured: all three stay set), a free scale has three equal values. The factor of a constrained scale is
   * the component that differs from 1 most. */
  const bool constrained = (t->con.mode & CON_APPLY) != 0 &&
                           !(t->values_final[0] == t->values_final[1] && t->values_final[1] == t->values_final[2]);
  if (resize && constrained) {
    for (int a = 0; a < 3; a++) {
      if (std::abs(t->values_final[a] - 1.0f) > std::abs(factor - 1.0f)) {
        factor = t->values_final[a];
      }
    }
  }
  /* BFA - paint layers (round 14): only the Local orientation is limited to a uniform scale for layers of different rotations;
   * the canvas axes work for every layer (each gets L * M, see #global_resize). */
  const bool global = resize && !orientation_is_local(t);
  const bool analytic = resize && set->uniform_only && !global;
  if (analytic && constrained && !set->warned_uniform) {
    set->warned_uniform = true;
    BKE_report(t->reports, RPT_WARNING, "Several layers: uniform scale only");
  }
  if (resize) {
    /* A zero, negative or tiny scale puts a layer on the wrong side of the pivot or at the clamp: every layer keeps its
     * state before the transform and the user is told (as for one layer). */
    bool bad = factor <= 0.0f;
    for (const layers::TransformTarget &tg : set->targets) {
      bad = bad || tg.scale[0] * factor < 1e-3f || tg.scale[1] * factor < 1e-3f;
    }
    if (global) {
      /* the factor of the uniform case is not meaningful here: every layer is checked on its own result */
      bad = t->values_final[0] <= 0.0f || t->values_final[1] <= 0.0f;
      for (int k = 0; k < int(set->targets.size()) && !bad; k++) {
        const TransData2D *p = tc->data_2d + k * POINTS_PER_LAYER;
        const float2 o = float2(p[0].loc);
        float sc[2], rot, sh;
        bad = !global_resize(set->targets[k], float2(p[1].loc) - o, float2(p[2].loc) - o, sc, rot, sh);
      }
    }
    else if (!analytic) {
      for (int k = 0; k < int(set->targets.size()); k++) {
        const TransData2D *p = tc->data_2d + k * POINTS_PER_LAYER;
        const float2 o = float2(p[0].loc);
        const layers::TransformTarget &tg = set->targets[k];
        const float sx = tg.scale[0] * math::length(float2(p[1].loc) - o);
        const float sy = tg.scale[1] * math::length(float2(p[2].loc) - o);
        bad = bad || t->values_final[0] <= 0.0f || t->values_final[1] <= 0.0f || sx < 1e-3f || sy < 1e-3f;
      }
    }
    if (bad) {
      if (!set->warned_negative) {
        set->warned_negative = true;
        BKE_report(t->reports, RPT_WARNING, "A negative, zero or tiny scale is not supported: the layers keep their size (use Flip)");
      }
      for (const layers::TransformTarget &tg : set->targets) {
        layers::layer_transform_write(t->context, tg, tg.offset, tg.scale, tg.rotation, tg.shear);
      }
      return;
    }
  }
  const bool individual = t->around == V3D_AROUND_LOCAL_ORIGINS;
  for (int k = 0; k < int(set->targets.size()); k++) {
    const layers::TransformTarget &tg = set->targets[k];
    const TransData2D *p = tc->data_2d + k * POINTS_PER_LAYER;
    float2 origin = float2(p[0].loc);
    float scale[2] = {tg.scale[0], tg.scale[1]};
    float rotation = tg.rotation;
    float shear = tg.shear;
    if (global) {
      /* BFA - paint layers (round 14): canvas axes (see #global_resize). Individual Origins: every layer scales about its own
       * centre, so its centre stays. */
      global_resize(tg, float2(p[1].loc) - origin, float2(p[2].loc) - origin, scale, rotation, shear);
      if (individual) {
        origin = float2((0.5f * tg.layer_size[0] + tg.offset[0]) / tg.canvas_size[0] * t->aspect[0],
                        (0.5f * tg.layer_size[1] + tg.offset[1]) / tg.canvas_size[1] * t->aspect[1]);
      }
    }
    else if (analytic) {
      const float2 start = float2((0.5f * tg.layer_size[0] + tg.offset[0]) / tg.canvas_size[0] * t->aspect[0],
                                  (0.5f * tg.layer_size[1] + tg.offset[1]) / tg.canvas_size[1] * t->aspect[1]);
      const float2 pivot = individual ? start : float2(t->center_global);
      origin = pivot + (start - pivot) * factor;
      scale[0] = tg.scale[0] * factor;
      scale[1] = tg.scale[1] * factor;
    }
    else if (resize) {
      const float2 o = float2(p[0].loc);
      scale[0] = math::clamp(tg.scale[0] * math::length(float2(p[1].loc) - o), 1e-3f, 1e3f);
      scale[1] = math::clamp(tg.scale[1] * math::length(float2(p[2].loc) - o), 1e-3f, 1e3f);
    }
    else if (t->mode == TFM_ROTATION) {
      rotation = tg.rotation - t->values_final[0];
      if (individual) {
        /* BFA - paint layers (fix round 8 item 7): Individual Origins: every layer turns about ITS OWN centre, so the centre
         * stays where it was. The control point of the layer is not reliable for that here: the transform system rotates the
         * points about the single pivot of the whole set (the layers orbited the common centre). Same rule as the analytic
         * scale above. Lost if reverted: Rotate with Individual Origins moves the layers around each other. */
        origin = float2((0.5f * tg.layer_size[0] + tg.offset[0]) / tg.canvas_size[0] * t->aspect[0],
                        (0.5f * tg.layer_size[1] + tg.offset[1]) / tg.canvas_size[1] * t->aspect[1]);
      }
    }
    const float cx = origin.x / t->aspect[0] * tg.canvas_size[0];
    const float cy = origin.y / t->aspect[1] * tg.canvas_size[1];
    const float offset[2] = {cx - 0.5f * tg.layer_size[0], cy - 0.5f * tg.layer_size[1]};
    layers::layer_transform_write(t->context, tg, offset, scale, rotation, shear);
  }
}

static void recalcData_bfa_image_layer(TransInfo *t)
{
  TransDataContainer *tc = TRANS_DATA_CONTAINER_FIRST_SINGLE(t);
  if (tc->data_len > 3) {
    recalc_layers(t, tc);
    return;
  }
  if (tc->data_len != 3) {
    return;
  }
  TransDataLayer *tdl = static_cast<TransDataLayer *>(tc->data[0].extra);
  const layers::TransformTarget &tg = tdl->target;
  const TransData2D *td2d = tc->data_2d;
  const float2 origin = float2(td2d[0].loc);
  const float2 hx = float2(td2d[1].loc) - origin;
  const float2 hy = float2(td2d[2].loc) - origin;

  /* Back to canvas pixels: the centre of the placed layer, then the offset of the layer. */
  const float centre_x = origin.x / t->aspect[0] * tg.canvas_size[0];
  const float centre_y = origin.y / t->aspect[1] * tg.canvas_size[1];
  const float offset[2] = {centre_x - 0.5f * tg.layer_size[0], centre_y - 0.5f * tg.layer_size[1]};

  float scale[2] = {tg.scale[0], tg.scale[1]};
  float rotation = tg.rotation;
  float shear = tg.shear;
  if (t->mode == TFM_RESIZE && !orientation_is_local(t)) {
    /* BFA - paint layers (round 14): canvas axes: the layer becomes L * M, decomposed exactly (see #global_resize). A mirror
     * or a scale outside 1e-3 .. 1e3 puts the layer back to its state before the transform, with the same warning. */
    float sc[2], rot, sh;
    if (t->values_final[0] <= 0.0f || t->values_final[1] <= 0.0f || !global_resize(tg, hx, hy, sc, rot, sh)) {
      if (!tdl->warned_negative) {
        tdl->warned_negative = true;
        BKE_report(t->reports, RPT_WARNING, "A negative, zero or tiny scale is not supported: the layer keeps its size (use Flip)");
      }
      layers::layer_transform_write(t->context, tg, tg.offset, tg.scale, tg.rotation, tg.shear);
      return;
    }
    scale[0] = sc[0];
    scale[1] = sc[1];
    rotation = rot;
    shear = sh;
  }
  else if (t->mode == TFM_RESIZE) {
    /* A zero or negative factor (a drag through the pivot, typed -1, a mirror), or one that would end at the clamp,
     * would put the layer on the other side of the pivot or leave it at the 1e-3 floor: the layer goes back to its
     * state before the transform (not "the last valid state", which could be the clamp) and the user is told (a
     * mirror is Flip Horizontal / Vertical). */
    const float sx = tg.scale[0] * math::length(hx), sy = tg.scale[1] * math::length(hy);
    if (t->values_final[0] <= 0.0f || t->values_final[1] <= 0.0f || sx < 1e-3f || sy < 1e-3f) {
      if (!tdl->warned_negative) {
        tdl->warned_negative = true;
        BKE_report(t->reports, RPT_WARNING, "A negative, zero or tiny scale is not supported: the layer keeps its size (use Flip)");
      }
      layers::layer_transform_write(t->context, tg, tg.offset, tg.scale, tg.rotation, tg.shear);
      return;
    }
    scale[0] = math::clamp(sx, 1e-3f, 1e3f);
    scale[1] = math::clamp(sy, 1e-3f, 1e3f);
  }
  else if (t->mode == TFM_ROTATION) {
    /* The 2D transform value is positive clockwise on screen (measured: a counter-clockwise ring drag
     * gave a negative value), the layer rotation is positive counter-clockwise. */
    rotation = tg.rotation - t->values_final[0];
  }
  layers::layer_transform_write(t->context, tg, offset, scale, rotation, shear);
}

static void special_aftertrans_update__bfa_image_layer(bContext *C, TransInfo *t)
{
  TransDataContainer *tc = TRANS_DATA_CONTAINER_FIRST_SINGLE(t);
  if (tc->data_len > 3) {
    /* BFA - paint layers (round 11): several layers, one step; a cancel restores all of them. */
    TransDataLayers *set = static_cast<TransDataLayers *>(tc->data[0].extra);
    if (t->state == TRANS_CANCEL) {
      for (const layers::TransformTarget &tg : set->targets) {
        layers::layer_transform_write(C, tg, tg.offset, tg.scale, tg.rotation, tg.shear);
      }
    }
    else {
      layers::layer_transform_complete_multi(C, set->undo_name, set->targets);
    }
    layers::layer_transform_running_set(false);
    return;
    /* BFA - end */
  }
  if (tc->data_len != 3) {
    return;
  }
  TransDataLayer *tdl = static_cast<TransDataLayer *>(tc->data[0].extra);
  const layers::TransformTarget &tg = tdl->target;
  if (t->state == TRANS_CANCEL) {
    layers::layer_transform_write(C, tg, tg.offset, tg.scale, tg.rotation, tg.shear);
  }
  else {
    layers::layer_transform_complete(C, tdl->undo_name, tg);
  }
  layers::layer_transform_running_set(false);
}

TransConvertTypeInfo TransConvertType_BfaImageLayer = {
    /*flags*/ (T_POINTS | T_2D_EDIT),
    /*create_trans_data*/ createTransBfaImageLayer,
    /*recalc_data*/ recalcData_bfa_image_layer,
    /*special_aftertrans_update*/ special_aftertrans_update__bfa_image_layer,
};

}  // namespace blender::ed::transform
