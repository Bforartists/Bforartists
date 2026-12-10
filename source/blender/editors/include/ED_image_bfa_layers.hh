/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup editors
 *
 * BFA - paint layers spike: read the `bfa_paint` layer stack stored as custom properties on an
 * Image (see `_misc/spikes/paint-01-image-layers/FORMAT.md`) and re-blend it into the flat image.
 * Prototype, not shippable. No DNA changes.
 */

#pragma once

#include "BLI_rect.hh"
#include "BLI_vector.hh"

namespace blender {

struct Image;
struct Main;

namespace ed::image_layers {

struct Layer {
  /** May be null (layer image deleted): the slot stays in the stack but is skipped. */
  Image *image = nullptr;
  bool visible = true;
  bool locked = false;
  bool reference = false;
  float opacity = 1.0f;
  int blend = 0; /* IMB_BlendMode */
  /* BFA - paint layers spike v1.1: optional transform keys, used by the GPU display only (the CPU
   * flatten ignores them, so display and flat differ for transformed layers). Offset in flat image
   * pixels, scale about the layer centre, rotation in radians (counter-clockwise, y up). */
  float offset_x = 0.0f;
  float offset_y = 0.0f;
  float scale = 1.0f;
  float rotation = 0.0f;
  bool has_transform() const
  {
    return offset_x != 0.0f || offset_y != 0.0f || scale != 1.0f || rotation != 0.0f;
  }
};

struct Stack {
  Vector<Layer> layers; /* Bottom first. */
  int active = 0;
};

/** Returns false when the image is not layered (or the data is ill-typed). */
bool stack_read(const Image *flat, Stack &r_stack);

/** True when layer image has the same size and byte/float type as the flat image. */
bool layer_compatible(Image *flat, Image *layer);

/**
 * Image strokes and fills go to. \a flat itself when it is not layered, the active layer image
 * when it is layered and the layer can be painted. Returns null and sets \a r_error (a static
 * message) when the image is layered but the active layer cannot be painted (locked, hidden,
 * reference, missing, incompatible): the flat image of a layered image is never painted.
 */
Image *paint_target(Image *flat, const char **r_error);

/**
 * Re-blend the stack into the flat ImBuf. \a rect is in pixels, null = whole image.
 * Leaves the flat untouched and returns false (with \a r_error) when it is not layered or a
 * visible, non-reference layer cannot be read. Does not tag the depsgraph (callers do, once).
 */
bool flatten(Image *flat, const rcti *rect, const char **r_error = nullptr);

/** Flatten every layered image (other than \a exclude) that uses \a layer as a layer. */
void flatten_users(Main *bmain, Image *layer, Image *exclude, const rcti *rect);

/**
 * After memfile undo/redo: re-flatten (whole image) every layered image whose stack parameters
 * (layer images, visibility, reference, opacity, blend) differ from its last flatten.
 */
void reflatten_all(Main *bmain);

/** Image undo: remember that \a image had \a rect restored; flushed by #flush_restored. */
void note_restored(Image *image, const rcti &rect);
/** Image undo: flatten the users of every image noted since the last flush (only that rect). */
void flush_restored(Main *bmain);

/** Temporary measuring helpers (env var BFA_LAYERS_STATS=1 prints a line at stroke end). */
void stats_print_reset(const char *tag);

}  // namespace ed::image_layers
}  // namespace blender
