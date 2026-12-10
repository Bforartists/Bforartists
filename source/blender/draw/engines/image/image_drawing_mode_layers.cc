/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw_engine
 *
 * BFA - paint layers: GPU drawing of a layer stack (see the header). Compositing happens in a screen sized RGBA16F accumulator, layer by
 * layer, bottom to top:
 *
 * - Mix layers use fixed function premultiplied "over" blending into the current accumulator.
 * - Every other blend mode reads the accumulator (ping-pong between two textures) and blends in
 *   the fragment shader with the same formulas as the CPU flatten.
 * - 8 bit sRGB stacks are accumulated sRGB encoded (the sRGB texture is decoded by the sampler and
 *   re-encoded in the shader) and decoded in the final pass, so they match the CPU flatten, which
 *   blends the stored bytes. Float stacks are accumulated in scene linear.
 * - The final pass draws the accumulator into the editor like a single image: same alpha, channel
 *   and depth handling, so the colour management view transform is applied afterwards as usual.
 */

#include "BLI_math_matrix.hh"
#include "BLI_vector.hh"

#include "BKE_image.hh"
#include "BKE_image_gpu.hh"

#include "DNA_image_types.h"

#include "IMB_colormanagement.hh"
#include "IMB_imbuf.hh"
#include "IMB_imbuf_types.hh"

#include "GPU_framebuffer.hh"
#include "GPU_texture.hh"

#include "image_drawing_mode_layers.hh"
#include "image_instance.hh"
#include "image_shader.hh"

namespace blender::image_engine {

enum {
  LAYER_FLAG_ENCODE_SRGB = (1 << 0),
  LAYER_FLAG_TEX_PREMULTIPLIED = (1 << 1),
  LAYER_FLAG_USE_DST = (1 << 2),
  LAYER_FLAG_BILINEAR = (1 << 3),
};

bool LayersDrawingMode::is_layered(blender::Image *flat, ed::image_layers::Stack &r_stack)
{
  /* TEMPORARY test aid: env BFA_LAYERS_GPU=0 shows the flat picture instead of the stack. */
  static const bool disabled = getenv("BFA_LAYERS_GPU") != nullptr &&
                               getenv("BFA_LAYERS_GPU")[0] == '0';
  if (disabled || flat == nullptr || !ed::image_layers::stack_read(flat, r_stack)) {
    return false;
  }
  for (const ed::image_layers::Layer &l : r_stack.layers) {
    if (l.image != nullptr && l.image != flat) {
      return true;
    }
  }
  return false;
}

static float3x3 rotation_matrix(const float angle)
{
  const float c = std::cos(angle), s = std::sin(angle);
  float3x3 m = float3x3::identity();
  m[0][0] = c;
  m[0][1] = s;
  m[1][0] = -s;
  m[1][1] = c;
  return m;
}

void LayersDrawingMode::draw_viewport() const
{
  State &state = instance_.state;
  const int2 size(instance_.region->winx, instance_.region->winy);
  ShaderModule &shaders = ShaderModule::module_get();

  /* Flat image size and sRGB stack detection. */
  float2 flat_size(1.0f);
  bool srgb_stack = false;
  {
    ImBuf *fb = BKE_image_acquire_ibuf(flat_, nullptr, nullptr);
    if (fb) {
      flat_size = float2(fb->x, fb->y);
      srgb_stack = fb->float_data() == nullptr &&
                   IMB_colormanagement_space_is_scene_linear_srgb(fb->byte_buffer.colorspace);
    }
    BKE_image_release_ibuf(flat_, fb, nullptr);
  }

  /* Accumulation targets. */
  const eGPUTextureUsage usage = GPU_TEXTURE_USAGE_SHADER_READ | GPU_TEXTURE_USAGE_ATTACHMENT;
  bool realloc = state.layers_tx[0].ensure_2d(gpu::TextureFormat::SFLOAT_16_16_16_16, size, usage);
  realloc |= state.layers_tx[1].ensure_2d(gpu::TextureFormat::SFLOAT_16_16_16_16, size, usage);
  if (realloc || state.layers_fb[0] == nullptr) {
    state.layers_fb[0].ensure(GPU_ATTACHMENT_NONE, GPU_ATTACHMENT_TEXTURE(state.layers_tx[0]));
    state.layers_fb[1].ensure(GPU_ATTACHMENT_NONE, GPU_ATTACHMENT_TEXTURE(state.layers_tx[1]));
  }
  gpu::FrameBuffer *fbs[2] = {state.layers_fb[0], state.layers_fb[1]};

  PassSimple pass = {"Image.Layers"};
  pass.init();

  int cur = 0;
  pass.framebuffer_set(&fbs[0]);
  pass.clear_color(float4(0.0f));

  Vector<gpu::Texture *> owned_textures;
  /* Shader parameters need to outlive the submission: hold the per layer data. */
  const float3x3 ss_to_flat_uv = state.ss_to_texture;
  const float3x3 flat_uv_to_px = math::from_scale<float3x3, 2>(flat_size);

  for (const ed::image_layers::Layer &l : stack_.layers) {
    if (l.image == nullptr || l.image == flat_ || !l.visible || l.opacity <= 0.0f) {
      continue;
    }
    ImBuf *lb = BKE_image_acquire_ibuf(l.image, nullptr, nullptr);
    if (lb == nullptr) {
      BKE_image_release_ibuf(l.image, lb, nullptr);
      continue;
    }
    const float2 layer_size(lb->x, lb->y);
    const bool premultiplied_tex = BKE_image_has_gpu_texture_premultiplied_alpha(l.image, lb);
    const bool layer_srgb_byte = lb->float_data() == nullptr &&
                                 IMB_colormanagement_space_is_scene_linear_srgb(
                                     lb->byte_buffer.colorspace);
    BKE_image_release_ibuf(l.image, lb, nullptr);

    gpu::Texture *tex = BKE_image_acquire_gpu_texture(l.image, nullptr);
    if (tex == nullptr) {
      continue;
    }
    owned_textures.append(tex);

    /* Screen uv -> layer uv. Default placement: lower left corner on the image origin. */
    float3x3 m = ss_to_flat_uv;
    const bool transformed = l.has_transform() || layer_size != flat_size;
    if (transformed) {
      const float2 centre = layer_size / 2.0f;
      const float2 placed_centre = centre + float2(l.offset_x, l.offset_y);
      m = math::from_scale<float3x3, 2>(float2(1.0f) / layer_size) *
          math::from_location<float3x3>(centre) * rotation_matrix(-l.rotation) *
          math::from_scale<float3x3, 2>(float2(1.0f / l.scale)) *
          math::from_location<float3x3>(-placed_centre) * flat_uv_to_px * ss_to_flat_uv;
    }

    const bool use_dst = l.blend != IMB_BLEND_MIX;
    int flags = 0;
    if (srgb_stack && layer_srgb_byte) {
      flags |= LAYER_FLAG_ENCODE_SRGB;
    }
    if (premultiplied_tex) {
      flags |= LAYER_FLAG_TEX_PREMULTIPLIED;
    }
    if (use_dst) {
      flags |= LAYER_FLAG_USE_DST;
    }
    /* Pixel aligned placements (integer offset, no scale or rotation) use plain point sampling. */
    const bool pixel_aligned = l.scale == 1.0f && l.rotation == 0.0f &&
                               l.offset_x == std::round(l.offset_x) &&
                               l.offset_y == std::round(l.offset_y);
    if (transformed && !pixel_aligned) {
      flags |= LAYER_FLAG_BILINEAR;
    }
    const GPUSamplerState nearest = {.filtering = GPU_SAMPLER_FILTERING_DEFAULT,
                                     .extend_x = GPU_SAMPLER_EXTEND_MODE_EXTEND,
                                     .extend_yz = GPU_SAMPLER_EXTEND_MODE_EXTEND};
    const GPUSamplerState sampler = nearest;

    pass.shader_set(shaders.layer.get());
    pass.push_constant("layer_matrix", float4x4(m));
    pass.push_constant("opacity", l.opacity);
    pass.push_constant("blend_mode", int(l.blend));
    pass.push_constant("layer_flags", flags);
    pass.bind_texture("layer_tx", tex, sampler);
    if (use_dst) {
      const int next = 1 - cur;
      pass.framebuffer_set(&fbs[next]);
      pass.state_set(DRW_STATE_WRITE_COLOR);
      pass.bind_texture("dst_tx", state.layers_tx[cur], nearest);
      pass.draw_procedural(GPU_PRIM_TRIS, 1, 3);
      cur = next;
    }
    else {
      pass.framebuffer_set(&fbs[cur]);
      pass.state_set(DRW_STATE_WRITE_COLOR | DRW_STATE_BLEND_ALPHA_PREMUL);
      pass.bind_texture("dst_tx", tex, nearest);
      pass.draw_procedural(GPU_PRIM_TRIS, 1, 3);
    }
  }

  /* Final pass into the editor. */
  gpu::FrameBuffer *default_fb = DRW_context_get()->viewport_framebuffer_list_get()->default_fb;
  pass.framebuffer_set(&default_fb);
  pass.state_set(DRW_STATE_WRITE_COLOR | DRW_STATE_WRITE_DEPTH | DRW_STATE_DEPTH_ALWAYS);
  pass.shader_set(shaders.layers_final.get());
  pass.push_constant("image_matrix", float4x4(state.ss_to_texture));
  pass.push_constant("far_near_distances", state.sh_params.far_near);
  pass.push_constant("shuffle", state.sh_params.shuffle);
  pass.push_constant("draw_flags", int32_t(state.sh_params.flags));
  pass.push_constant("is_srgb_encoded", srgb_stack);
  const GPUSamplerState final_sampler = {.filtering = GPU_SAMPLER_FILTERING_DEFAULT,
                                         .extend_x = GPU_SAMPLER_EXTEND_MODE_EXTEND,
                                         .extend_yz = GPU_SAMPLER_EXTEND_MODE_EXTEND};
  pass.bind_texture("acc_tx", state.layers_tx[cur], final_sampler);
  pass.draw_procedural(GPU_PRIM_TRIS, 1, 3);

  instance_.manager->submit(pass, state.view);

  for (gpu::Texture *tex : owned_textures) {
    GPU_texture_free(tex);
  }
}

}  // namespace blender::image_engine
