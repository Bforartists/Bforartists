/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/* BFA - paint layers: composites one layer of a paint layer stack into the screen-sized
 * accumulation buffer. The accumulator holds premultiplied colour. For 8 bit sRGB stacks the
 * accumulator holds sRGB encoded values (the GPU decodes the sRGB texture, this shader encodes it
 * again) so the blending matches the CPU flatten, which blends the stored bytes. The formulas
 * mirror `blend_channel` and `blend_srcs` in `image_bfa_layers.cc` (W3C source-over with a
 * separable blend function). Blend mode numbers are IMB_BlendMode values.
 *
 * Sampling: every screen pixel is snapped to the centre of the flat image pixel it lies in BEFORE
 * the layer matrix is applied, so a layer is sampled where the CPU flatten samples it (flat pixel
 * centres) and a filtered (moved, scaled, rotated) layer is not half a pixel off. Zoomed out this
 * equals nearest sampling of the flat result, zoomed in each flat pixel shows one value. */

#include "infos/engine_image_infos.hh"

#include "gpu_shader_math_matrix_transform.bsl.hh"

#define LAYER_FLAG_ENCODE_SRGB (1 << 0)
#define LAYER_FLAG_TEX_PREMULTIPLIED (1 << 1)
#define LAYER_FLAG_USE_DST (1 << 2)
#define LAYER_FLAG_BILINEAR (1 << 3)

float linear_to_srgb_channel(float c)
{
  c = max(c, 0.0f);
  return (c <= 0.0031308f) ? c * 12.92f : 1.055f * pow(c, 1.0f / 2.4f) - 0.055f;
}

float blend_channel(int mode, float cb_in, float cs_in)
{
  if (mode == 1) {
    return cb_in + cs_in;
  }
  if (mode == 2) {
    return cb_in - cs_in;
  }
  if (mode == 3) {
    return cb_in * cs_in;
  }
  if (mode == 4) {
    return max(cb_in, cs_in);
  }
  if (mode == 5) {
    return min(cb_in, cs_in);
  }
  if (mode == 18) {
    return abs(cb_in - cs_in);
  }
  float cb = clamp(cb_in, 0.0f, 1.0f);
  float cs = clamp(cs_in, 0.0f, 1.0f);
  if (mode == 13) {
    return cb + cs - cb * cs;
  }
  if (mode == 8) {
    return (cb <= 0.5f) ? 2.0f * cb * cs : (cs + (2.0f * cb - 1.0f) - cs * (2.0f * cb - 1.0f));
  }
  if (mode == 9) {
    return (cs <= 0.5f) ? 2.0f * cb * cs : (cb + (2.0f * cs - 1.0f) - cb * (2.0f * cs - 1.0f));
  }
  if (mode == 19) {
    return cb + cs - 2.0f * cb * cs;
  }
  return cs;
}

void main()
{
  float2 flat_uv = transform_point(to_float3x3(flat_matrix), screen_uv);
  flat_uv = (floor(flat_uv * flat_size) + 0.5f) / flat_size;
  const float2 uv = transform_point(to_float3x3(layer_matrix), flat_uv);
  const bool use_dst = (layer_flags & LAYER_FLAG_USE_DST) != 0;
  float4 dst = use_dst ? texelFetch(dst_tx, int2(gl_FragCoord.xy), 0) : float4(0.0f);

  if (any(lessThan(uv, float2(0.0f))) || any(greaterThanEqual(uv, float2(1.0f)))) {
    out_color = dst;
    return;
  }

  /* Premultiplied texel. Transformed layers are filtered by hand (4 taps, premultiplied, clamped
   * to the edge) so the filtering does not depend on sampler state. Not mip-mapped: minifying a
   * layer by more than 2x aliases. */
  float4 texel;
  if ((layer_flags & LAYER_FLAG_BILINEAR) != 0) {
    const int2 tsz = textureSize(layer_tx, 0);
    const float2 q = uv * float2(tsz) - 0.5f;
    const int2 i0 = int2(floor(q));
    const float2 f = q - float2(i0);
    float4 t00 = texelFetch(layer_tx, clamp(i0, int2(0), tsz - 1), 0);
    float4 t10 = texelFetch(layer_tx, clamp(i0 + int2(1, 0), int2(0), tsz - 1), 0);
    float4 t01 = texelFetch(layer_tx, clamp(i0 + int2(0, 1), int2(0), tsz - 1), 0);
    float4 t11 = texelFetch(layer_tx, clamp(i0 + int2(1, 1), int2(0), tsz - 1), 0);
    if ((layer_flags & LAYER_FLAG_TEX_PREMULTIPLIED) == 0) {
      t00.rgb *= t00.a;
      t10.rgb *= t10.a;
      t01.rgb *= t01.a;
      t11.rgb *= t11.a;
    }
    texel = mix(mix(t00, t10, f.x), mix(t01, t11, f.x), f.y);
  }
  else {
    texel = texture(layer_tx, uv);
    if ((layer_flags & LAYER_FLAG_TEX_PREMULTIPLIED) == 0) {
      texel.rgb *= texel.a;
    }
  }
  float a_l = texel.a;
  float3 cs = (a_l > 0.0f) ? texel.rgb / a_l : float3(0.0f);
  if ((layer_flags & LAYER_FLAG_ENCODE_SRGB) != 0) {
    cs = float3(linear_to_srgb_channel(cs.r),
                linear_to_srgb_channel(cs.g),
                linear_to_srgb_channel(cs.b));
  }
  const float as = a_l * opacity;
  const float3 ps = cs * as;

  if (!use_dst) {
    /* Mix, drawn with premultiplied "over" fixed function blending. */
    out_color = float4(ps, as);
    return;
  }

  const float ab = dst.a;
  float3 p = dst.rgb;
  if (blend_mode == 0 || ab <= 0.0f) {
    p = ps + (1.0f - as) * p;
  }
  else {
    const float3 cb = p / ab;
    const float3 B = float3(blend_channel(blend_mode, cb.r, cs.r),
                            blend_channel(blend_mode, cb.g, cs.g),
                            blend_channel(blend_mode, cb.b, cs.b));
    p = (1.0f - as) * p + (1.0f - ab) * ps + as * ab * B;
  }
  out_color = float4(p, as + ab - as * ab);
}
