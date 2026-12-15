/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers: registration of the native layer operators (`image.bfa_*`), implemented in
 * image_bfa_layer_ops.cc. Included by space_image.cc (the one registration call) and by
 * image_bfa_layers.cc (the flatten operator). The undo type and the memfile hook the operators
 * need are declared in ED_image_bfa_layers.hh, which is what the other upstream files include.
 */

#pragma once

namespace blender {

struct wmGizmoGroupType;
struct wmOperatorType;

/** Operator that re-blends a layered image into its stored picture (image_bfa_layers.cc). */
void IMAGE_OT_bfa_layers_flatten(wmOperatorType *ot);

/** Gizmo group of the "Transform Layer" tool (image_bfa_layer_gizmo.cc): a 2D cage on the active
 * layer, registered (not linked: the tool links it) by one line in space_image.cc. */
void IMAGE_GGT_bfa_layer_transform(wmGizmoGroupType *gzgt);

namespace ed::image_layers {

/**
 * Register everything the layered image feature needs in the window manager: the
 * `image.bfa_layer_*` / `image.bfa_make_layered` / `image.bfa_layers_pack` operators, the flatten,
 * refresh and lazy refresh operators and the callbacks (save, render, load). One call from
 * space_image.cc.
 */
void layer_ops_register();

/** Test aid (fix round 8 item 10): what the cage gizmo works on now. True when a gizmo group is linked; \a r_index = storage
 * index of its (first) layer or -1, \a r_multi = it works on several layers, \a r_hidden = the cage is not drawn. Read by
 * `image.bfa_layer_info`, the tests compare it with the targets the transform uses. */
bool layer_gizmo_debug(int &r_index, bool &r_multi, bool &r_hidden);

}  // namespace ed::image_layers
}  // namespace blender
