/* SPDX-FileCopyrightText: 2023 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

#ifdef GPU_SHADER
#  pragma once

#  include "draw_view_infos.hh"
#  include "gpu_shader_fullscreen_infos.hh"
#endif

#include "gpu_shader_create_info.hh"

GPU_SHADER_INTERFACE_INFO(image_engine_color_iface)
SMOOTH(float2, uv_screen)
GPU_SHADER_INTERFACE_END()

GPU_SHADER_CREATE_INFO(image_engine_color_shader)
VERTEX_IN(0, int2, pos)
VERTEX_OUT(image_engine_color_iface)
FRAGMENT_OUT(0, float4, out_color)
PUSH_CONSTANT(float4, shuffle)
PUSH_CONSTANT(float2, far_near_distances)
PUSH_CONSTANT(int2, offset)
PUSH_CONSTANT(int, draw_flags)
PUSH_CONSTANT(bool, is_image_premultiplied)
SAMPLER(0, sampler2D, image_tx)
SAMPLER(1, sampler2DDepth, depth_tx)
VERTEX_SOURCE("image_engine_color_vert.glsl")
FRAGMENT_SOURCE("image_engine_color_frag.glsl")
ADDITIONAL_INFO(draw_view)
ADDITIONAL_INFO(draw_modelmat)
DO_STATIC_COMPILATION()
GPU_SHADER_CREATE_END()

GPU_SHADER_INTERFACE_INFO(image_engine_depth_iface)
SMOOTH(float2, uv_image)
GPU_SHADER_INTERFACE_END()

GPU_SHADER_CREATE_INFO(image_engine_depth_shader)
VERTEX_IN(0, int2, pos)
VERTEX_IN(1, float2, uv)
VERTEX_OUT(image_engine_depth_iface)
PUSH_CONSTANT(float4, min_max_uv)
VERTEX_SOURCE("image_engine_depth_vert.glsl")
FRAGMENT_SOURCE("image_engine_depth_frag.glsl")
ADDITIONAL_INFO(draw_view)
ADDITIONAL_INFO(draw_modelmat)
DEPTH_WRITE(DepthWrite::ANY)
DO_STATIC_COMPILATION()
GPU_SHADER_CREATE_END()

GPU_SHADER_CREATE_INFO(image_engine_image_shared)
FRAGMENT_OUT(0, float4, out_color)
PUSH_CONSTANT(float4x4, image_matrix)
PUSH_CONSTANT(float4, shuffle)
PUSH_CONSTANT(float2, far_near_distances)
PUSH_CONSTANT(int, draw_flags)
PUSH_CONSTANT(bool, is_image_premultiplied)
ADDITIONAL_INFO(gpu_fullscreen)
DEPTH_WRITE(DepthWrite::ANY)
GPU_SHADER_CREATE_END()

GPU_SHADER_CREATE_INFO(image_engine_image_shader)
ADDITIONAL_INFO(image_engine_image_shared)
PUSH_CONSTANT(bool, is_repeated)
SAMPLER(0, sampler2D, image_tx)
FRAGMENT_SOURCE("image_engine_image_frag.glsl")
DO_STATIC_COMPILATION()
GPU_SHADER_CREATE_END()

GPU_SHADER_CREATE_INFO(image_engine_image_tiled_shader)
ADDITIONAL_INFO(image_engine_image_shared)
SAMPLER(0, sampler2DArray, image_tile_array)
SAMPLER(1, sampler1DArray, image_tile_data)
FRAGMENT_SOURCE("image_engine_image_tiled_frag.glsl")
DO_STATIC_COMPILATION()
GPU_SHADER_CREATE_END()

/* BFA - paint layers: shader create infos of the GPU layer stack drawing, next to the sources
 * image_engine_layer_frag.glsl and image_engine_layers_final_frag.glsl. Lost in a merge: the image
 * engine cannot build its two layer shaders. */
GPU_SHADER_CREATE_INFO(image_engine_layer_shader)
FRAGMENT_OUT(0, float4, out_color)
PUSH_CONSTANT(float4x4, flat_matrix)
PUSH_CONSTANT(float4x4, layer_matrix)
PUSH_CONSTANT(float2, flat_size)
PUSH_CONSTANT(float, opacity)
PUSH_CONSTANT(int, blend_mode)
PUSH_CONSTANT(int, layer_flags)
SAMPLER(0, sampler2D, layer_tx)
SAMPLER(1, sampler2D, dst_tx)
ADDITIONAL_INFO(gpu_fullscreen)
FRAGMENT_SOURCE("image_engine_layer_frag.glsl")
DO_STATIC_COMPILATION()
GPU_SHADER_CREATE_END()

GPU_SHADER_CREATE_INFO(image_engine_layers_final_shader)
FRAGMENT_OUT(0, float4, out_color)
PUSH_CONSTANT(float4x4, image_matrix)
PUSH_CONSTANT(float4, shuffle)
PUSH_CONSTANT(float2, far_near_distances)
PUSH_CONSTANT(int, draw_flags)
PUSH_CONSTANT(bool, is_srgb_encoded)
SAMPLER(0, sampler2D, acc_tx)
ADDITIONAL_INFO(gpu_fullscreen)
DEPTH_WRITE(DepthWrite::ANY)
FRAGMENT_SOURCE("image_engine_layers_final_frag.glsl")
DO_STATIC_COMPILATION()
GPU_SHADER_CREATE_END()
/* BFA - end */
