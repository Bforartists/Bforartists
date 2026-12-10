/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw_engine
 *
 * BFA - paint layers: drawing mode of the Image Editor for a layered image. The image has the
 * ID property group `bfa_paint` (FORMAT.md in `_misc/spikes/paint-01-image-layers/`), whose layers
 * are composited on the GPU, reference layers included. Why: the stored flat picture leaves
 * reference layers out and is only refreshed lazily, the editor must show the true stack at once.
 * Chosen in image_instance.hh (`get_drawing_mode`, one call of #try_create); layer reading and
 * placement rules are shared with the CPU flatten in `editors/space_image/image_bfa_layers.cc`, keep
 * both in step.
 * Known limits: not mip-mapped (minifying more than 2x aliases), graphics memory grows with the
 * layer count, a float layer in a byte stack and non-sRGB byte colour spaces draw wrongly.
 */

#pragma once

#include <memory>

#include "ED_image_bfa_layers.hh"

#include "image_private.hh"

namespace blender::image_engine {

class Instance;

class LayersDrawingMode : public AbstractDrawingMode {
 private:
  Instance &instance_;
  blender::Image *flat_;
  ed::image_layers::Stack stack_;

 public:
  LayersDrawingMode(Instance &instance, blender::Image *flat, ed::image_layers::Stack &&stack)
      : instance_(instance), flat_(flat), stack_(std::move(stack))
  {
  }
  ~LayersDrawingMode() override = default;
  void begin_sync() const override {}
  void image_sync(blender::Image * /*image*/, ImageUser * /*iuser*/) const override {}
  void draw_viewport() const override;

  /** True when the image carries a readable stack with at least one layer to draw. */
  static bool is_layered(blender::Image *flat, ed::image_layers::Stack &r_stack);

  /** The drawing mode for the image of \a instance, or null when it is not layered, tiled (UDIM) or
   * drawn repeated (tile drawing): the engine then picks one of its own modes. */
  static std::unique_ptr<AbstractDrawingMode> try_create(Instance &instance);
};

}  // namespace blender::image_engine
