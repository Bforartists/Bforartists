/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup draw_engine
 *
 * BFA - paint layers: GPU drawing of a layer stack (see the header). Compositing happens in a
 * screen sized RGBA16F accumulator, layer by layer, bottom to top:
 *
 * - Mix layers use fixed function premultiplied "over" blending into the current accumulator.
 * - Every other blend mode reads the accumulator (ping-pong between two textures) and blends in
 *   the fragment shader with the same formulas as the CPU flatten.
 * - 8 bit sRGB stacks are accumulated sRGB encoded (the sRGB texture is decoded by the sampler and
 *   re-encoded in the shader) and decoded in the final pass, so they match the CPU flatten, which
 *   blends the stored bytes. Float stacks are accumulated in scene linear.
 * - The final pass draws the accumulator into the editor like a single image: same alpha, channel
 *   and depth handling, so the colour management view transform is applied afterwards as usual.
 *
 * Sampling happens in SCREEN space: the accumulator has one texel per screen pixel, each layer is
 * evaluated per screen pixel. The shader first snaps the screen pixel to the centre of the flat
 * image pixel under it, then applies the layer placement (see image_engine_layer_frag.glsl), so at
 * any zoom a layer is sampled where the CPU flatten samples it. Consequence: zoomed in, a filtered
 * (moved, scaled, rotated) layer shows the same values as the flat picture, not a smoothed
 * magnification; zoomed out the result is the nearest flat pixel, not an average.
 * The two accumulator textures come from the draw texture pool for the duration of one draw.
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
  if (flat == nullptr || !ed::image_layers::stack_read(flat, r_stack)) {
    return false;
  }
  for (const ed::image_layers::Layer &l : r_stack.layers) {
    if (l.image != nullptr && l.image != flat) {
      return true;
    }
  }
  return false;
}

std::unique_ptr<AbstractDrawingMode> LayersDrawingMode::try_create(Instance &instance)
{
  State &state = instance.state;
  if (state.image->source == IMA_SRC_TILED || state.flags.do_tile_drawing) {
    return nullptr;
  }
  ed::image_layers::Stack stack;
  if (!is_layered(state.image, stack)) {
    return nullptr;
  }
  /* BFA - paint layers: groups pass their opacity, visibility and reference state down to their
   * layers (FORMAT.md v1.3); the drawing only knows leaf layers. Without this a hidden group would
   * still be drawn in the editor but not in the flat picture. */
  stack.layers = stack.effective_layers();
  /* BFA - end */
  return std::make_unique<LayersDrawingMode>(instance, state.image, std::move(stack));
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

/* BFA - paint layers (round 14): the inverse of the shear H = [[1, shear], [0, 1]] of a layer placement
 * M = R * H * S (runtime shear): [[1, -shear], [0, 1]]. Column major: m[col][row]. */
static float3x3 shear_inverse_matrix(const float shear)
{
  float3x3 m = float3x3::identity();
  m[1][0] = -shear;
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

  /* Accumulation targets (ping-pong pair), valid for this draw only. */
  const eGPUTextureUsage usage = GPU_TEXTURE_USAGE_SHADER_READ | GPU_TEXTURE_USAGE_ATTACHMENT;
  draw::TextureFromPool acc_tx[2] = {{"Image.Layers.A"}, {"Image.Layers.B"}};
  draw::Framebuffer acc_fb[2] = {{"Image.Layers.A"}, {"Image.Layers.B"}};
  for (int i = 0; i < 2; i++) {
    acc_tx[i].acquire_2d(size, gpu::TextureFormat::SFLOAT_16_16_16_16, usage);
    acc_fb[i].ensure(GPU_ATTACHMENT_NONE, GPU_ATTACHMENT_TEXTURE(acc_tx[i]));
  }
  gpu::FrameBuffer *fbs[2] = {acc_fb[0], acc_fb[1]};

  /* No filtering (GPU_SAMPLER_FILTERING_DEFAULT is point sampling), no mip maps, edge clamped. The
   * filtering of moved/scaled/rotated layers is done by hand in the shader. */
  const GPUSamplerState point_sampler = {.filtering = GPU_SAMPLER_FILTERING_DEFAULT,
                                         .extend_x = GPU_SAMPLER_EXTEND_MODE_EXTEND,
                                         .extend_yz = GPU_SAMPLER_EXTEND_MODE_EXTEND};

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

    /* Flat uv -> layer uv (the shader maps screen -> flat uv with #ss_to_flat_uv and snaps to flat
     * pixel centres first). Default placement: lower left corner on the image origin. */
    float3x3 m = float3x3::identity();
    const bool transformed = l.has_transform() || layer_size != flat_size;
    if (transformed) {
      const float2 centre = layer_size / 2.0f;
      const float2 placed_centre = centre + float2(l.offset_x, l.offset_y);
      m = math::from_scale<float3x3, 2>(float2(1.0f) / layer_size) *
          math::from_location<float3x3>(centre) *
          math::from_scale<float3x3, 2>(float2(1.0f / l.scale, 1.0f / l.scale_y)) *
          shear_inverse_matrix(l.shear) * /* BFA - round 14: identity without shear */
          rotation_matrix(-l.rotation) * math::from_location<float3x3>(-placed_centre) * flat_uv_to_px;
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
    /* BFA - paint layers: scale is in the layer's own axes (scale, rotate, offset): the inverse
     * rotates back first and divides per axis, same as src_setup_transform on the CPU. Swapping
     * these two matrices makes non-uniform rotated layers shear. */
    const bool pixel_aligned = l.scale == 1.0f && l.scale_y == 1.0f && l.rotation == 0.0f && l.shear == 0.0f &&
                               l.offset_x == std::round(l.offset_x) &&
                               l.offset_y == std::round(l.offset_y);
    if (transformed && !pixel_aligned) {
      flags |= LAYER_FLAG_BILINEAR;
    }
    pass.shader_set(shaders.layer.get());
    pass.push_constant("flat_matrix", float4x4(ss_to_flat_uv));
    pass.push_constant("layer_matrix", float4x4(m));
    pass.push_constant("flat_size", flat_size);
    pass.push_constant("opacity", l.opacity);
    pass.push_constant("blend_mode", int(l.blend));
    pass.push_constant("layer_flags", flags);
    pass.bind_texture("layer_tx", tex, point_sampler);
    if (use_dst) {
      const int next = 1 - cur;
      pass.framebuffer_set(&fbs[next]);
      pass.state_set(DRW_STATE_WRITE_COLOR);
      pass.bind_texture("dst_tx", acc_tx[cur], point_sampler);
      pass.draw_procedural(GPU_PRIM_TRIS, 1, 3);
      cur = next;
    }
    else {
      pass.framebuffer_set(&fbs[cur]);
      pass.state_set(DRW_STATE_WRITE_COLOR | DRW_STATE_BLEND_ALPHA_PREMUL);
      pass.bind_texture("dst_tx", tex, point_sampler); /* unused without a destination read */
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
  pass.bind_texture("acc_tx", acc_tx[cur], point_sampler);
  pass.draw_procedural(GPU_PRIM_TRIS, 1, 3);

  instance_.manager->submit(pass, state.view);

  acc_tx[0].release();
  acc_tx[1].release();

  for (gpu::Texture *tex : owned_textures) {
    GPU_texture_free(tex);
  }
}

}  // namespace blender::image_engine
