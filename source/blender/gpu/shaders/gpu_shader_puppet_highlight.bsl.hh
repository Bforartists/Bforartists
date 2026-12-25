/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup gpu
 *
 * BFA - Puppet highlight shader (#7368). The one shader of the native Puppet pose tool that tints
 * the skin under the pointer (`editors/armature/puppet_highlight.cc` is its only user).
 *
 * Both styles use this shader and the same buffers, so changing the style, the tightness, the
 * opacity or the color rebuilds nothing: they are push constants. The vertex data is the position
 * and the raw weight (0..1) of the highlighted part.
 *
 * - Soft: alpha = weight ^ 1.2 (`pw`, computed once per vertex like the tint always was, so it
 * looks exactly as before), no outline (`line_px` = 0).
 * - Crisp: the soft curve mixed (`k`) with a smoothstep between two thresholds (`lo`, `hi`) around
 *   a weight of 0.5, plus an outline: a screen space band `line_px` pixels wide (half width) on
 *   the contour where the interpolated weight crosses 0.5, anti-aliased with the screen derivative
 *   of the weight, so it keeps its width at every zoom. It is drawn in the patch color at
 *   `line_alpha`.
 *
 * It is a port of the weight shader of the Python prototype (`look.py`, `_WF`), keep both in step.
 * Differences from the prototype, so nobody "fixes" them by accident (the full list of the Look is
 * in the header of `editors/armature/puppet_highlight.cc`):
 * - `pow(w, 1.2)` is evaluated per vertex (`pw`) and interpolated, the prototype evaluates it per
 *   fragment. It keeps Soft pixel-identical to the first native tint. Visible only in Soft and in
 *   Crisp with Tightness below 0.2.
 * - The outline width `line_px` is multiplied by `UI_SCALE_FAC` by the caller (system DPI scale x
 * UI Scale), not by "UI scale x native pixel size" as `look.py` does; the half width is 1.0 px
 * (the prototype 0.75).
 * - The dimmed hand around a lit finger gets an outline of its own strength from the caller.
 * - Tightness is not used by Soft (the caller sends k = 0), the prototype shows it greyed.
 * Invariants:
 * - `lo` and `hi` must differ even for Soft (the caller sends 0 and 1), `smoothstep` with equal
 *   edges is undefined.
 * - The outline is not drawn where the weight has no gradient (the `smoothstep(1e-4, 4e-4, gw)`
 *   guard): a flat 0.5 across a triangle would otherwise paint the whole triangle in the line
 *   color.
 * - The color goes through the same `builtin::ColorSpace` conversion as the 3D smooth color
 *   shader, so Soft, Crisp and the rest of the viewport agree on the color.
 */

#pragma once

#include "gpu_shader_colorspace.bsl.hh"

namespace puppet::highlight {

struct Resources {
  [[push_constant]] float4x4 ModelViewProjectionMatrix;
  /** Patch color (sRGB as the theme or the level color gives it), alpha unused. */
  [[push_constant]] float4 color;
  /** Opacity gain: peak opacity of the layer times the Highlight setting. */
  [[push_constant]] float gain;
  /** Crisp share of the curve, 0 is Soft. */
  [[push_constant]] float k;
  /** The two thresholds of the Crisp smoothstep (0 and 1 for Soft). */
  [[push_constant]] float lo;
  [[push_constant]] float hi;
  /** Outline half width in pixels, 0 for no outline. */
  [[push_constant]] float line_px;
  /** Outline strength 0..1. */
  [[push_constant]] float line_alpha;
};

struct VertIn {
  [[attribute(0)]] float3 pos;
  [[attribute(1)]] float weight;
};

struct VertOut {
  [[smooth]] float w;
  [[smooth]] float pw;
};

struct FragOut {
  [[frag_color(0)]] float4 color;
};

[[vertex]] void main_vert([[resource_table]] const Resources &srt,
                          [[in]] const VertIn &v_in,
                          [[out]] VertOut &v_out,
                          [[position]] float4 &position)
{
  position = srt.ModelViewProjectionMatrix * float4(v_in.pos, 1.0f);
  v_out.w = v_in.weight;
  v_out.pw = pow(clamp(v_in.weight, 0.0f, 1.0f), 1.2f);
}

[[fragment]] void main_frag([[resource_table]] const Resources &srt,
                            [[resource_table]] const builtin::ColorSpace &colorspace,
                            [[in]] const VertOut &v_out,
                            [[out]] FragOut &frag_out)
{
  float w = clamp(v_out.w, 0.0f, 1.0f);
  float a = mix(v_out.pw, smoothstep(srt.lo, srt.hi, w), srt.k);
  float fa = min(1.0f, a * srt.gain);
  if (srt.line_px > 0.0f) {
    float gw = gpu_fwidth(w);
    float d = abs(w - 0.5f) / max(gw, 1e-5f);
    float cov = (1.0f - smoothstep(srt.line_px - 0.5f, srt.line_px + 0.5f, d)) *
                smoothstep(1e-4f, 4e-4f, gw);
    fa = max(fa, cov * min(1.0f, srt.line_alpha) * step(0.02f, w));
  }
  frag_out.color = colorspace.rec709_srgb_to_output_space(float4(srt.color.rgb, fa));
}

}  // namespace puppet::highlight

PipelineGraphic gpu_shader_puppet_highlight(puppet::highlight::main_vert,
                                            puppet::highlight::main_frag);
