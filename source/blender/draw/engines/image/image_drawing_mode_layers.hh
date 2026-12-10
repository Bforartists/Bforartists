/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw_engine
 *
 * BFA - paint layers spike: draw a layered image (the `bfa_paint` stack, see
 * `_misc/spikes/paint-01-image-layers/FORMAT.md`) by compositing every visible layer, reference
 * layers included, on the GPU. Prototype, not shippable code.
 */

#pragma once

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
};

}  // namespace blender::image_engine
