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
 *   scale. Constrained scale (X or Y) acts on the canvas axes: for a rotated layer the lengths of
 *   the two control vectors are used, which is the same approximation as in the sequencer
 *   preview (a real shear is not representable).
 * - One user undo step per finished transform: the target (with the stack description before) is read when
 *   the transform starts, the complete layer step is pushed from #special_aftertrans_update__bfa_image_layer
 *   (#layer_transform_complete: description before / after, the pixels of an Auto Apply, its follower), with no
 *   help from the operator. A cancel restores the start values and pushes nothing. While a transform runs the layer
 *   operators refuse (#layer_transform_running_set).
 *
 * Connection: `TransConvertType_BfaImageLayer` is chosen in `convert_type_get`
 * (transform_convert.cc), declared in transform_convert.hh, the file is listed in the CMake file
 * of this module. The 2D gizmo groups find the layer through transform_gizmo_2d.cc.
 */

#include "MEM_guardedalloc.h"

#include "DNA_screen_types.h"
#include "DNA_space_types.h"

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
  /** Name of the operator that runs the transform: its generic undo push is dropped, see #layer_transform_complete. */
  const char *op_name;
  bool warned_negative = false;
};

}  // namespace

static void layer_transform_free(TransInfo * /*t*/,
                                 TransDataContainer *tc,
                                 TransCustomData * /*custom_data*/)
{
  if (tc->data != nullptr && tc->data_len > 0) {
    MEM_delete(static_cast<TransDataLayer *>(tc->data[0].extra));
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
  if (!layers::layer_transform_target(C, target, &reason, true)) {
    BKE_report(t->reports, RPT_WARNING, reason ? reason : "The layer cannot be transformed");
    tc->data_len = 0;
    return;
  }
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
  tdl->op_name = t->mode == TFM_ROTATION ? "Rotate" : t->mode == TFM_RESIZE ? "Resize" : "Move";
  td->extra = tdl;
  layers::layer_transform_running_set(true);
}

static void recalcData_bfa_image_layer(TransInfo *t)
{
  TransDataContainer *tc = TRANS_DATA_CONTAINER_FIRST_SINGLE(t);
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
  if (t->mode == TFM_RESIZE) {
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
      layers::layer_transform_write(t->context, tg, tg.offset, tg.scale, tg.rotation);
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
  layers::layer_transform_write(t->context, tg, offset, scale, rotation);
}

static void special_aftertrans_update__bfa_image_layer(bContext *C, TransInfo *t)
{
  TransDataContainer *tc = TRANS_DATA_CONTAINER_FIRST_SINGLE(t);
  if (tc->data_len != 3) {
    return;
  }
  TransDataLayer *tdl = static_cast<TransDataLayer *>(tc->data[0].extra);
  const layers::TransformTarget &tg = tdl->target;
  if (t->state == TRANS_CANCEL) {
    layers::layer_transform_write(C, tg, tg.offset, tg.scale, tg.rotation);
  }
  else {
    layers::layer_transform_complete(C, tdl->undo_name, tdl->op_name, tg);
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
