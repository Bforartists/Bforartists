/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers spike (layer undo): native layer operations with exact undo/redo.
 * Prototype, not shippable code. See `_misc/spikes/paint-01-image-layers/undo/`.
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
