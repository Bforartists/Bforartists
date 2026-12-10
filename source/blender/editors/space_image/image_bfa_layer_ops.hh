/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers: native layer operations (`image.bfa_*`) with exact undo/redo. Implemented in
 * image_bfa_layer_ops.cc, registered from space_image.cc; hooked into the undo system by
 * undo_system_types.cc (undo type) and memfile_undo.cc (after every memfile decode).
 */

#pragma once

namespace blender {

struct Main;
struct UndoType;
struct wmOperatorType;

namespace ed::image_layers {

/** Register the `image.bfa_layer_*` operators. */
void layer_ops_register();

/** Undo type of the layer operation steps (registered in #ED_undosys_type_init). */
void layer_ops_undosys_type(UndoType *ut);

/**
 * Called after every memfile undo/redo decode: applies the pixel snapshots of layer images the
 * memfile read re-created (or regenerated), then re-flattens every layered image unconditionally.
 */
void layer_ops_after_memfile_decode(Main *bmain);

}  // namespace ed::image_layers
}  // namespace blender
