/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/* BFA - paint layers: draws the composited layer stack (the accumulator written by
 * image_engine_layer_frag.glsl; premultiplied, sRGB encoded for 8 bit sRGB stacks) into the editor
 * like `image_engine_image_frag.glsl` draws a single image: same image parameters (alpha, channel
 * shuffling), same depth values outside the image. */

#include "infos/engine_image_infos.hh"

#include "gpu_shader_math_matrix_transform.bsl.hh"
#include "image_engine_lib.glsl"

float srgb_to_linear_channel(float c)
{
  c = max(c, 0.0f);
  return (c <= 0.04045f) ? c / 12.92f : pow((c + 0.055f) / 1.055f, 2.4f);
}

void main()
{
  const float2 coordinates = transform_point(to_float3x3(image_matrix), screen_uv);
  if (any(lessThan(coordinates, float2(0.0))) || any(greaterThan(coordinates, float2(1.0)))) {
    out_color = float4(0.0f);
    gl_FragDepth = Z_DEPTH_BORDER;
    return;
  }

  float4 c = texelFetch(acc_tx, int2(gl_FragCoord.xy), 0);
  if (is_srgb_encoded) {
    const float inv = (c.a > 0.0f) ? 1.0f / c.a : 0.0f;
    float3 s = c.rgb * inv;
    s = float3(srgb_to_linear_channel(s.r), srgb_to_linear_channel(s.g), srgb_to_linear_channel(s.b));
    c.rgb = s * c.a;
  }
  out_color = image_engine_apply_parameters(
      c, draw_flags, true, shuffle, FAR_DISTANCE, NEAR_DISTANCE);
  gl_FragDepth = Z_DEPTH_IMAGE;
}
