/* SPDX-FileCopyrightText: 2024 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw_engine
 */

#pragma once

#include "DRW_render.hh"

#include "GPU_shader.hh"

namespace blender::image_engine {

/**
 * Shader module. Shared between instances.
 */
class ShaderModule {
 private:
  struct ShaderDeleter {
    void operator()(gpu::Shader *shader)
    {
      GPU_SHADER_FREE_SAFE(shader);
    }
  };
  using ShaderPtr = std::unique_ptr<gpu::Shader, ShaderDeleter>;

  /** Shared shader module across all engine instances. */
  static ShaderModule *g_shader_module;

 public:
  /** Shaders */
  ShaderPtr depth = shader("image_engine_depth_shader");
  ShaderPtr color = shader("image_engine_color_shader");
  ShaderPtr image = shader("image_engine_image_shader");
  ShaderPtr image_tiled = shader("image_engine_image_tiled_shader");
  /* BFA - paint layers: shaders of the GPU layer stack drawing (image_drawing_mode_layers.cc).
   * They live here and not in the BFA-only drawing mode because this module is the one owner that
   * is freed with the GPU context (#module_free). Lost in a merge: the image engine no longer
   * compiles. */
  ShaderPtr layer = shader("image_engine_layer_shader");
  ShaderPtr layers_final = shader("image_engine_layers_final_shader");
  /* BFA - end */

  /** Module */
  /** Only to be used by Instance constructor. */
  static ShaderModule &module_get();
  static void module_free();

 private:
  ShaderPtr shader(const char *create_info_name)
  {
    return ShaderPtr(GPU_shader_create_from_info_name(create_info_name));
  }
};

}  // namespace blender::image_engine
