/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup overlay
 *
 * BFA - Motion View shaders: path line, spacing ticks, points and ghosts. BFA-only.
 *
 * The line and point shaders follow `overlay_motion_path.bsl.hh`, changed to read a colour per
 * frame (the speed ramp is computed on the CPU), to draw premultiplied with a whole-path alpha and
 * to cut segments at the camera. All three read the same batch, one point per frame, and the line
 * and ticks expand it to triangles in the vertex shader, so they work on every GPU backend.
 *
 * Ghosts are one program with two passes selected by a push constant. The depth pass writes the
 * ghost's own private depth, the colour pass then draws its front layer only, so overlapping parts
 * of one ghost neither z-fight nor blend twice. A fragment is dropped where a real mesh of the
 * subject covers the pixel (mask) and where scene geometry is in front of it.
 */

#pragma once

#include "draw_view.bsl.hh"
#include "gpu_shader_attribute_load.bsl.hh"
#include "gpu_shader_index_load.bsl.hh"
#include "gpu_shader_math_matrix_transform.bsl.hh"
#include "gpu_shader_math_vector.bsl.hh"
#include "overlay_common.bsl.hh"

namespace overlay::motion_view {

namespace line {

struct Lines {
  [[resource_table]] IndexLoad indices;
  [[resource_table]] Uniform uni;
  [[resource_table]] Clipping clip;
  [[resource_table]] draw::View views;

  [[storage(0, read), frequency(GEOMETRY)]] float (&pos)[];
  [[storage(1, read), frequency(GEOMETRY)]] float (&col)[];
  [[push_constant]] int2 gpu_attr_0;
  [[push_constant]] int2 gpu_attr_1;

  /* In pixels, before the pixel size factor. */
  [[push_constant]] float line_thickness;
  [[push_constant]] float path_alpha;

  struct VertIn {
    float3 P;
    float4 color;
  };

  VertIn input_assembly(uint in_vertex_id) const
  {
    uint v_i = indices.load(in_vertex_id);
    float3 P = gpu_attr_load_float3(pos, gpu_attr_0, v_i);
    uint c_i = gpu_attr_load_index(v_i, gpu_attr_1);
    float4 color = float4(col[c_i + 0], col[c_i + 1], col[c_i + 2], col[c_i + 3]);
    return {.P = P, .color = color};
  }

  struct VertOut {
    float3 P;
    float4 hs_P;
    float2 ss_P;
    float4 color;
  };

  VertOut vertex_main(ViewMatrices view, VertIn vert_in) const
  {
    VertOut vert_out;
    vert_out.P = vert_in.P;
    vert_out.hs_P = view.point_world_to_homogenous(vert_out.P);
    vert_out.ss_P = view.ndc_to_screen(view.perspective_divide(vert_out.hs_P)).xy *
                    uni.uniform_buf.size_viewport;
    /* Premultiplied. The alpha of the vertex is 0 where the frame is not cached yet. */
    float a = vert_in.color.a * path_alpha;
    vert_out.color = float4(vert_in.color.rgb * a, a);
    return vert_out;
  }

  /* The screen space direction of a segment comes from the perspective divide of its two ends,
   * which has no value on the camera plane (w = 0) and mirrors a point behind the camera (w < 0).
   * Such an end is moved along the segment to just in front of the camera (the GPU then clips at
   * the near plane), so the direction is always made of visible points. Returns false when
   * nothing of the segment is in front. In orthographic views w is always 1. */
  bool clip_to_camera(ViewMatrices view, VertOut (&ends)[2]) const
  {
    constexpr float w_min = 1e-3f;
    const float w0 = ends[0].hs_P.w;
    const float w1 = ends[1].hs_P.w;
    if (w0 < w_min && w1 < w_min) {
      return false;
    }
    if (w0 < w_min || w1 < w_min) {
      const int i = (w0 < w_min) ? 0 : 1;
      const float t = (w_min - ends[i].hs_P.w) / (ends[1 - i].hs_P.w - ends[i].hs_P.w);
      ends[i].P = mix(ends[i].P, ends[1 - i].P, t);
      ends[i].hs_P = mix(ends[i].hs_P, ends[1 - i].hs_P, t);
      ends[i].ss_P = view.ndc_to_screen(view.perspective_divide(ends[i].hs_P)).xy *
                     uni.uniform_buf.size_viewport;
    }
    return true;
  }

  struct GeomOut {
    float4 gpu_position;
    float4 color;
    float3 P;
  };

  void strip_EmitVertex(const uint strip_index,
                        uint out_vertex_id,
                        uint out_primitive_id,
                        GeomOut geom_out,
                        GeomOut &out_geom) const
  {
    bool is_odd_primitive = (out_primitive_id & 1u) != 0u;
    /* Maps triangle list primitives to triangle strip indices. */
    uint out_strip_index = (is_odd_primitive ? (2u - out_vertex_id) : out_vertex_id) +
                           out_primitive_id;

    if (out_strip_index != strip_index) {
      return;
    }

    out_geom = geom_out;
  }

  void geometry_main(ViewMatrices view,
                     VertOut geom_in[2],
                     uint out_vertex_id,
                     uint out_primitive_id,
                     uint /*out_invocation_id*/,
                     GeomOut &out_geom) const
  {
    const UniformData &theme = uni.uniform_buf;

    /* A segment with an end that has no position yet is not drawn. */
    if (geom_in[0].color.a <= 0.0f || geom_in[1].color.a <= 0.0f) {
      return;
    }

    float2 ss_P0 = geom_in[0].ss_P;
    float2 ss_P1 = geom_in[1].ss_P;

    float2 edge_dir = orthogonal(normalize(ss_P1 - ss_P0 + 1e-8f)) *
                      uni.uniform_buf.size_viewport_inv;

    bool is_persp = (view.winmat[3][3] == 0.0f);
    float line_size = line_thickness * theme.sizes.pixel;

    GeomOut geom_out;

    float2 t0 = edge_dir * (line_size * (is_persp ? geom_in[0].hs_P.w : 1.0f));
    geom_out.gpu_position = geom_in[0].hs_P + float4(t0, 0.0f, 0.0f);
    geom_out.color = geom_in[0].color;
    geom_out.P = geom_in[0].P;
    strip_EmitVertex(0, out_vertex_id, out_primitive_id, geom_out, out_geom);

    geom_out.gpu_position = geom_in[0].hs_P - float4(t0, 0.0f, 0.0f);
    strip_EmitVertex(1, out_vertex_id, out_primitive_id, geom_out, out_geom);

    float2 t1 = edge_dir * (line_size * (is_persp ? geom_in[1].hs_P.w : 1.0f));
    geom_out.gpu_position = geom_in[1].hs_P + float4(t1, 0.0f, 0.0f);
    geom_out.P = geom_in[1].P;
    geom_out.color = geom_in[1].color;
    strip_EmitVertex(2, out_vertex_id, out_primitive_id, geom_out, out_geom);

    geom_out.gpu_position = geom_in[1].hs_P - float4(t1, 0.0f, 0.0f);
    strip_EmitVertex(3, out_vertex_id, out_primitive_id, geom_out, out_geom);
  }
};

[[vertex]]
void vert_main([[resource_table]] const Lines &srt,
               [[vertex_id]] const int vert_id,
               [[clip_distance, condition(use_clipping)]] float (&clip_distances)[6],
               [[out]] VertOutSmooth &v_out,
               [[position]] float4 &out_pos)
{
  /* Point list primitive. */
  constexpr uint input_primitive_vertex_count = 1u;
  /* Triangle list primitive. */
  constexpr uint output_primitive_vertex_count = 3u;
  constexpr uint output_primitive_count = 2u;
  constexpr uint output_invocation_count = 1u;

  constexpr uint output_vertex_count_per_invocation = output_primitive_count *
                                                      output_primitive_vertex_count;
  constexpr uint output_vertex_count_per_input_primitive = output_vertex_count_per_invocation *
                                                           output_invocation_count;

  uint in_primitive_id = uint(vert_id) / output_vertex_count_per_input_primitive;
  uint in_primitive_first_vertex = in_primitive_id * input_primitive_vertex_count;

  uint out_vertex_id = uint(vert_id) % output_primitive_vertex_count;
  uint out_primitive_id = (uint(vert_id) / output_primitive_vertex_count) % output_primitive_count;
  uint out_invocation_id = (uint(vert_id) / output_vertex_count_per_invocation) %
                           output_invocation_count;

  const ViewMatrices view = srt.views.get(0);

  /* Read current and next point. */
  Lines::VertIn vert_in[2];
  vert_in[0] = srt.input_assembly(in_primitive_first_vertex + 0u);
  vert_in[1] = srt.input_assembly(in_primitive_first_vertex + 1u);

  Lines::VertOut vert_out[2];
  vert_out[0] = srt.vertex_main(view, vert_in[0]);
  vert_out[1] = srt.vertex_main(view, vert_in[1]);

  /* Discard by default. */
  Lines::GeomOut geom = {.gpu_position = float4(NAN_FLT)};
  if (srt.clip_to_camera(view, vert_out)) {
    srt.geometry_main(view, vert_out, out_vertex_id, out_primitive_id, out_invocation_id, geom);
  }

  out_pos = geom.gpu_position;
  v_out.final_color = geom.color;
  v_out.edge_pos = v_out.edge_start = float2(0.0f);

  if (srt.clip.constants.use_clipping) [[static_branch]] {
    srt.clip.set_clipping_distances(geom.P,
                                    clip_distances[0],
                                    clip_distances[1],
                                    clip_distances[2],
                                    clip_distances[3],
                                    clip_distances[4],
                                    clip_distances[5]);
  }
}

}  // namespace line

/* Spacing ticks: a short mark across the path at every cached frame, so the spacing of the frames
 * reads as timing. The perpendicular is found in screen space here, so one batch serves every view
 * (quad view, orthographic, perspective).
 * One input primitive per frame point `i`, expanded to a quad of two triangles. The direction is
 * the screen space difference of the neighbouring frame points (central difference, one sided at
 * the ends and next to a frame that is not cached or is behind the camera).
 * Invariant: `count` is the number of points of the batch, neighbours are read clamped to it. */
namespace tick {

struct Ticks {
  [[resource_table]] IndexLoad indices;
  [[resource_table]] Uniform uni;
  [[resource_table]] Clipping clip;
  [[resource_table]] draw::View views;

  [[storage(0, read), frequency(GEOMETRY)]] float (&pos)[];
  [[storage(1, read), frequency(GEOMETRY)]] float (&col)[];
  [[push_constant]] int2 gpu_attr_0;
  [[push_constant]] int2 gpu_attr_1;

  /* Number of points of the path. */
  [[push_constant]] int count;
  /* Half length across the path and thickness, in pixels (the UI scale is applied already). */
  [[push_constant]] float half_length;
  [[push_constant]] float thickness;
  [[push_constant]] float path_alpha;

  struct Pt {
    float3 P;
    float4 hs_P;
    float2 ss_P;
    float4 color;
    bool valid;
  };

  Pt load_point(ViewMatrices view, int i) const
  {
    uint v_i = uint(clamp(i, 0, count - 1));
    float3 P = gpu_attr_load_float3(pos, gpu_attr_0, v_i);
    uint c_i = gpu_attr_load_index(v_i, gpu_attr_1);
    float4 color = float4(col[c_i + 0], col[c_i + 1], col[c_i + 2], col[c_i + 3]);
    float4 hs_P = view.point_world_to_homogenous(P);
    float3 ndc = view.perspective_divide(hs_P);
    float2 ss_P = view.ndc_to_screen(ndc).xy * uni.uniform_buf.size_viewport;
    /* Not drawn yet (alpha 0) or behind the camera (perspective only, w is 1 in orthographic). */
    bool valid = color.a > 0.0f && hs_P.w > 1e-6f;
    return {.P = P, .hs_P = hs_P, .ss_P = ss_P, .color = color, .valid = valid};
  }
};

[[vertex]]
void vert_main([[resource_table]] const Ticks &srt,
               [[vertex_id]] const int vert_id,
               [[clip_distance, condition(use_clipping)]] float (&clip_distances)[6],
               [[out]] VertOutSmooth &v_out,
               [[position]] float4 &out_pos)
{
  /* Two triangles (6 vertices) per point. */
  const uint in_primitive_id = uint(vert_id) / 6u;
  const uint out_vertex_id = uint(vert_id) % 3u;
  const uint out_primitive_id = (uint(vert_id) / 3u) % 2u;
  /* Triangle list to the corner of the quad (same mapping as the line shader's strip). */
  const bool is_odd_primitive = (out_primitive_id & 1u) != 0u;
  const uint corner = (is_odd_primitive ? (2u - out_vertex_id) : out_vertex_id) + out_primitive_id;

  const ViewMatrices view = srt.views.get(0);
  const UniformData &theme = srt.uni.uniform_buf;
  const int i = int(in_primitive_id);

  const Ticks::Pt cur = srt.load_point(view, i);
  Ticks::Pt prev = srt.load_point(view, i - 1);
  Ticks::Pt next = srt.load_point(view, i + 1);
  /* One sided at the ends and next to a frame that has no position yet. */
  float2 a = prev.valid ? prev.ss_P : cur.ss_P;
  float2 b = next.valid ? next.ss_P : cur.ss_P;
  float2 tangent = b - a;
  const float len = length(tangent);

  /* Discard by default: no position, behind the camera, or no direction (a resting point). */
  out_pos = float4(NAN_FLT);
  v_out.final_color = float4(0.0f);
  v_out.edge_pos = v_out.edge_start = float2(0.0f);
  if (cur.valid && len > 1e-3f) {
    const float2 along = tangent / len;
    const float2 across = float2(-along.y, along.x);
    const float L = srt.half_length;
    const float h = 0.5f * srt.thickness;
    /* Corner 0..3: (+across, -along), (-across, -along), (+across, +along), (-across, +along). */
    const float side = ((corner & 1u) == 0u) ? 1.0f : -1.0f;
    const float end = (corner < 2u) ? -1.0f : 1.0f;
    const float2 offset_px = across * (side * L) + along * (end * h);
    /* Pixels to clip space: 2 / viewport size per pixel in NDC, times w. */
    const float2 offset = offset_px * (2.0f * theme.size_viewport_inv) * cur.hs_P.w;
    out_pos = cur.hs_P + float4(offset, 0.0f, 0.0f);
    const float a_ = cur.color.a * srt.path_alpha;
    v_out.final_color = float4(cur.color.rgb * a_, a_);
  }

  if (srt.clip.constants.use_clipping) [[static_branch]] {
    srt.clip.set_clipping_distances(cur.P,
                                    clip_distances[0],
                                    clip_distances[1],
                                    clip_distances[2],
                                    clip_distances[3],
                                    clip_distances[4],
                                    clip_distances[5]);
  }
}

}  // namespace tick

namespace point {

/* Flag bits of the vertex (set by the CPU). */
static constexpr int FLAG_HAVE = 1;
static constexpr int FLAG_KEY = 2;
static constexpr int FLAG_CURRENT = 4;
static constexpr int FLAG_HOVER = 8;
static constexpr int FLAG_SELECTED = 16;
/* The key can be edited: it shows whether it is selected. */
static constexpr int FLAG_EDITABLE = 32;

struct VertIn {
  [[attribute(0)]] float3 pos;
  [[attribute(1)]] float4 col;
  [[attribute(2)]] int flag;
};

struct Points {
  /* Sizes in pixels: frame dot, key point, current frame, hovered point. */
  [[push_constant]] float4 sizes;
  /* Theme colours (linear). */
  [[push_constant]] float4 key_color;
  [[push_constant]] float4 selected_color;
  [[push_constant]] float4 current_color;
  [[push_constant]] float4 hover_color;
  [[push_constant]] float path_alpha;
  [[push_constant]] bool show_dots;
};

[[vertex]]
void vert_main([[resource_table]] const Points &srt,
               [[resource_table]] Uniform uni,
               [[resource_table]] Clipping clip,
               [[resource_table]] draw::View views,
               [[clip_distance, condition(use_clipping)]] float (&clip_distances)[6],
               [[in]] const VertIn &v_in,
               [[out]] VertOut &v_out,
               [[point_size]] float &out_pt_size,
               [[position]] float4 &out_pos)
{
  const ViewMatrices view = views.get(0);
  const UniformData &theme = uni.uniform_buf;

  const int flag = v_in.flag;
  const bool have = (flag & FLAG_HAVE) != 0;
  const bool key = (flag & FLAG_KEY) != 0;
  const bool current = (flag & FLAG_CURRENT) != 0;
  const bool hover = (flag & FLAG_HOVER) != 0;

  float3 P = v_in.pos;
  out_pos = view.point_world_to_homogenous(P);

  float size = srt.sizes.x;
  float4 color = float4(v_in.col.rgb, 1.0f);
  const bool shown = srt.show_dots || key || current || hover;
  if (key) {
    size = srt.sizes.y;
    /* A path that is only shown keeps the bright points. */
    const bool plain = (flag & FLAG_EDITABLE) != 0 && (flag & FLAG_SELECTED) == 0;
    color = plain ? srt.key_color : srt.selected_color;
  }
  if (current) {
    size = srt.sizes.z;
    color = srt.current_color;
  }
  if (hover) {
    size = srt.sizes.w;
    color = srt.hover_color;
  }
  if (!have || !shown) {
    out_pos = float4(NAN_FLT);
  }
  float a = color.a * srt.path_alpha;
  v_out.final_color = float4(color.rgb * a, a);
  out_pt_size = size * theme.sizes.pixel;

  if (clip.constants.use_clipping) [[static_branch]] {
    clip.set_clipping_distances(P,
                                clip_distances[0],
                                clip_distances[1],
                                clip_distances[2],
                                clip_distances[3],
                                clip_distances[4],
                                clip_distances[5]);
  }
}

}  // namespace point

namespace ghost {

struct VertIn {
  [[attribute(0)]] float3 pos;
};

struct Resources {
  [[push_constant]] float4x4 obmat;
  /* Fill colour (rgb, linear) and opacity (a). */
  [[push_constant]] float4 fill_color;
  [[push_constant]] float4 rim_color;
  /* Rim: facing where it starts, facing where it is complete, opacity gain, colour share. */
  [[push_constant]] float4 rim_params;
  /* Perspective: camera position. Orthographic: direction towards the camera. */
  [[push_constant]] float3 camera;
  [[push_constant]] float scene_tolerance;
  [[push_constant]] bool is_persp;
  [[push_constant]] bool depth_pass;
  [[push_constant]] bool use_scene_test;
  [[push_constant]] bool use_mask;
  /* Pixels looked at to each side of a mask pixel. */
  [[push_constant]] int mask_radius;

  [[sampler(0)]] sampler2DDepth scene_depth_tx;
  [[sampler(1)]] sampler2DDepth mask_tx;
};

struct VertOut {
  [[smooth]] float3 P;
};

[[vertex]]
void vert_main([[resource_table]] const Resources &srt,
               [[resource_table]] const Clipping &clip,
               [[resource_table]] const draw::View &views,
               [[clip_distance, condition(use_clipping)]] float (&clip_distances)[6],
               [[in]] const VertIn &v_in,
               [[out]] VertOut &v_out,
               [[position]] float4 &out_pos)
{
  const ViewMatrices view = views.get(0);
  const float3 P = transform_point(srt.obmat, v_in.pos);
  v_out.P = P;
  out_pos = view.point_world_to_homogenous(P);

  if (clip.constants.use_clipping) [[static_branch]] {
    clip.set_clipping_distances(P,
                                clip_distances[0],
                                clip_distances[1],
                                clip_distances[2],
                                clip_distances[3],
                                clip_distances[4],
                                clip_distances[5]);
  }
}

struct FragOut {
  [[frag_color(0)]] float4 color;
};

[[fragment]]
void frag_main([[resource_table]] const Resources &srt,
               [[resource_table]] const draw::View &views,
               [[frag_coord]] const float4 frag_co,
               [[in]] const VertOut &v_in,
               [[out]] FragOut &frag_out)
{
  frag_out.color = float4(0.0f);
  const int2 texel = int2(frag_co.xy);

  /* Never over a real mesh of the subject: the mask holds their depth, anything below 1 is
   * covered. The mask has no anti-aliasing but the real mesh has (the viewport's sample filter
   * spreads its edge over about 1.5 pixels), so the pixels around are looked at too, diagonals
   * included: no ghost colour stays under the soft edge. Wireframe needs a wider look, its lines
   * reach further out than the surface. */
  if (srt.use_mask) {
    const int2 last = textureSize(srt.mask_tx, 0) - 1;
    float m = 1.0f;
    for (int y = -srt.mask_radius; y <= srt.mask_radius; y++) {
      for (int x = -srt.mask_radius; x <= srt.mask_radius; x++) {
        m = min(m, texelFetch(srt.mask_tx, clamp(texel + int2(x, y), int2(0), last), 0).r);
      }
    }
    if (m < 1.0f) {
      gpu_discard_fragment();
      return;
    }
  }
  /* Behind other scene geometry: hidden. The test compares distances from the view, with a
   * tolerance that is a fraction of the distance, so feet stay on the floor. */
  if (srt.use_scene_test) {
    const ViewMatrices scene_view = views.get(0);
    const float scene_z = texelFetch(srt.scene_depth_tx, texel, 0).r;
    const float d_ghost = -scene_view.depth_screen_to_view(frag_co.z);
    const float d_scene = -scene_view.depth_screen_to_view(scene_z);
    if (d_ghost > d_scene + srt.scene_tolerance * (0.5f + max(d_scene, 0.0f))) {
      gpu_discard_fragment();
      return;
    }
  }
  if (srt.depth_pass) {
    return;
  }

  /* Flat normal from screen space derivatives, the meshes come without normals. Turned towards
   * the viewer, its sign differs between GPU backends. */
  const ViewMatrices view = views.get(0);
  const float3 V = srt.is_persp ? normalize(srt.camera - v_in.P) : srt.camera;
  float3 n = normalize(cross(gpu_dfdx(v_in.P), gpu_dfdy(v_in.P)) + 1e-12f);
  if (dot(n, V) < 0.0f) {
    n = -n;
  }
  const float facing = saturate(dot(n, V));
  /* A light fixed to the view, from the upper left: one side of every limb is darker than the
   * other, so an arm in front of the body reads against it. Facing alone shades both alike. */
  const float3 L = normalize(view.forward() * 0.6f + view.up() * 0.55f - view.right() * 0.6f);
  const float shade = 0.3f + 0.5f * saturate(dot(n, L)) + 0.2f * facing;
  /* Rim where the surface turns away, it draws the outline of each part. */
  const float rim = 1.0f - smoothstep(srt.rim_params.y, srt.rim_params.x, facing);
  const float3 rgb = mix(srt.fill_color.rgb * shade, srt.rim_color.rgb, rim * srt.rim_params.w);
  const float alpha = min(srt.fill_color.a * mix(1.0f, srt.rim_params.z, rim), 1.0f);
  frag_out.color = float4(rgb * alpha, alpha);
}

}  // namespace ghost

}  // namespace overlay::motion_view

namespace overlay {

/* clang-format off */
PipelineGraphic motion_view_line(         motion_view::line::vert_main,  wire_frag_smooth_no_aa, ClippingConstant{.use_clipping = false}, draw::SelectConstant{.selectable = false});
PipelineGraphic motion_view_line_clipped( motion_view::line::vert_main,  wire_frag_smooth_no_aa, ClippingConstant{.use_clipping = true},  draw::SelectConstant{.selectable = false});
PipelineGraphic motion_view_tick(         motion_view::tick::vert_main,  wire_frag_smooth_no_aa, ClippingConstant{.use_clipping = false}, draw::SelectConstant{.selectable = false});
PipelineGraphic motion_view_tick_clipped( motion_view::tick::vert_main,  wire_frag_smooth_no_aa, ClippingConstant{.use_clipping = true},  draw::SelectConstant{.selectable = false});
PipelineGraphic motion_view_point(        motion_view::point::vert_main, point_frag,             ClippingConstant{.use_clipping = false}, draw::SelectConstant{.selectable = false});
PipelineGraphic motion_view_point_clipped(motion_view::point::vert_main, point_frag,             ClippingConstant{.use_clipping = true},  draw::SelectConstant{.selectable = false});
PipelineGraphic motion_view_ghost(        motion_view::ghost::vert_main, motion_view::ghost::frag_main, ClippingConstant{.use_clipping = false});
PipelineGraphic motion_view_ghost_clipped(motion_view::ghost::vert_main, motion_view::ghost::frag_main, ClippingConstant{.use_clipping = true});
/* clang-format on */

}  // namespace overlay
