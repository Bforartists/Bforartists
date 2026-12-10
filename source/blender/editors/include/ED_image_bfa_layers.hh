/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup editors
 *
 * BFA - paint layers (research prototype): public interface of image_bfa_layers.cc.
 *
 * A layered "flat" Image keeps its stack in the ID property group `bfa_paint` (FORMAT.md next to
 * `_misc/spikes/paint-01-image-layers/`), each layer being another Image. No DNA changes. This header
 * is included by the draw engine, the image paint code, undo code and image save/pack code; the
 * implementation (reader, CPU flatten, out of date rule) is in
 * `editors/space_image/image_bfa_layers.cc`, the layer operators are in `image_bfa_layer_ops.cc`.
 * Pixel convention: float premultiplied, byte straight.
 */

#pragma once

#include "BLI_rect.hh"
#include "BLI_vector.hh"

namespace blender {

struct Image;
struct Main;
struct bContext;

namespace ed::image_layers {

struct Layer {
  /** May be null (layer image deleted): the slot stays in the stack but is skipped. */
  Image *image = nullptr;
  bool visible = true;
  bool locked = false;
  bool reference = false;
  float opacity = 1.0f;
  int blend = 0; /* IMB_BlendMode */
  /* Optional transform keys (FORMAT.md v1.1), used by the GPU drawing AND the CPU flatten, which
   * place a layer the same way: lower left corner on the flat's origin, offset in flat pixels,
   * scale and rotation about the layer centre, rotation in radians (counter-clockwise, y up). */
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
 * Refresh (whole image) every layered image that is out of date, see #is_out_of_date. Returns the
 * number of images re-blended.
 */
int reflatten_all(Main *bmain);

/* "out of date" rule for the stored (flat) picture: a change to the stack
 * parameters (opacity, visibility, blend, order, layer images, transforms) or a memfile undo only
 * marks the flat as out of date. The editor keeps drawing the stack on the GPU. The flat is
 * refreshed (a) before the file is saved, (b) before a render starts and before the image is
 * packed or saved as an image file, (c) lazily, a short time after the last change. */

/** True when \a flat is layered and its pixels no longer match its stack (parameters or buffer). */
bool is_out_of_date(Image *flat);
/** Mark \a flat as out of date (forget the stack signature of its last flatten). */
void mark_out_of_date(Image *flat);
/** Ask for a lazy refresh (a modal operator with a timer) a short time after the last request. */
void request_lazy_refresh(bContext *C);
/** TEMPORARY test aid: env BFA_LAYERS_EAGER=1 makes every change re-flatten at once (the behaviour
 * before the out of date rule), so old tests and before/after measurements can run on one build. */
bool eager_mode();
/** After loading a file: the flat images stored in it are trusted (the file was refreshed on save). */
void adopt_loaded_flats(Main *bmain);
/** Register the callbacks that refresh before saving the file and before a render starts. */
void register_refresh_callbacks();
/** After memfile undo/redo: only mark what changed, the refresh is lazy (or immediate when eager). */
void after_memfile_undo(bContext *C, Main *bmain);

/** Image undo: remember that \a image had \a rect restored; flushed by #flush_restored. */
void note_restored(Image *image, const rcti &rect);
/** Image undo: flatten the users of every image noted since the last flush (only that rect). */
void flush_restored(Main *bmain);

/**
 * Called by the 2D paint tools after they painted \a rect (pixels of \a layer): re-blend the rectangle
 * into \a flat, tag it, update other stacks using \a layer, and schedule the lazy refresh.
 */
void layer_region_painted(bContext *C, Image *flat, Image *layer, const rcti &rect);

}  // namespace ed::image_layers
}  // namespace blender
