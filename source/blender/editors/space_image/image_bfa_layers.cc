/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers (research prototype, not shippable).
 *
 * Purpose: read a layer stack stored on an Image and blend it into that image's own pixels.
 *
 * Data model (see `_misc/spikes/paint-01-image-layers/FORMAT.md`): a "flat" Image carries the
 * ID property group `bfa_paint` that lists its layers; every layer is an ordinary Image datablock.
 * The flat's own buffer is the blended RESULT of the stack, kept so that materials, the compositor,
 * renders and plain Blender (which ignores `bfa_paint`) see the picture. The editor itself draws
 * the stack on the GPU (draw/engines/image/image_drawing_mode_layers.cc), so the flat only has to
 * be right when somebody other than the editor reads it. That gives the "out of date" rule below.
 *
 * Alpha convention (invariant everywhere in these files): float buffers are PREMULTIPLIED, byte
 * buffers are STRAIGHT, exactly as Blender stores them. Byte sRGB stacks are blended on the stored
 * (sRGB encoded) bytes, float stacks in scene linear.
 *
 * Out of date rule: #flatten records, for a whole-image flatten, a signature of the stack
 * (layer images, visibility, reference, opacity, blend, transform) and tags the ImBuf with
 * #FLATTENED_FLAG. #is_out_of_date compares both. Parameter changes and memfile undo never flatten,
 * they only make the signature differ; #reflatten_all (lazy timer, before save, render, image save
 * and pack) refreshes. A partial flatten (stroke end) never records the signature.
 *
 * Callers: paint_image_2d.cc (stroke redirect, #layer_region_painted), image_undo.cc,
 * memfile_undo.cc, image_ops.cc / rna_image_api.cc (refresh before save/pack), the draw engine
 * (#stack_read) and image_bfa_layer_ops.cc (layer operations).
 *
 * Known limits: single tile (no UDIM) images only; a visible layer must have the same float/byte
 * type as the flat; blend modes other than the ten listed below composite as Mix; the signature map
 * is keyed by Image pointer and is rebuilt on file load (#adopt_loaded_flats).
 */

#include "BLI_math_base.hh"
#include "BLI_listbase.hh"
#include "BLI_rect.hh"
#include "BLI_string.hh"
#include "BLI_task.hh"

#include "BKE_context.hh"
#include "BKE_idprop.hh"
#include "BKE_image.hh"
#include "BKE_lib_id.hh"
#include "BKE_report.hh"
#include "BKE_main.hh"

#include "DNA_ID.h"
#include "DNA_image_types.h"
#include "DNA_space_types.h"

#include "IMB_colormanagement.hh"
#include "IMB_imbuf.hh"
#include "IMB_imbuf_types.hh"
#include "IMB_partial_update.hh"

#include "DEG_depsgraph.hh"

#include "ED_image.hh"
#include "ED_image_bfa_layers.hh"

#include "RNA_access.hh"
#include "RNA_define.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "image_intern.hh"

#include "BLI_array.hh"
#include "BLI_map.hh"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>

namespace blender::ed::image_layers {

/* -------------------------------------------------------------------- */
/** \name Stack reader
 * \{ */

static const IDProperty *group_child(const IDProperty *group, const char *name, char type)
{
  if (group == nullptr || group->type != IDP_GROUP) {
    return nullptr;
  }
  const IDProperty *p = IDP_GetPropertyFromGroup_null(group, name);
  if (p == nullptr || p->type != type) {
    return nullptr;
  }
  return p;
}

static bool read_int(const IDProperty *group, const char *name, int fallback, int &r_val)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(group, name);
  if (p == nullptr) {
    r_val = fallback;
    return true;
  }
  if (p->type == IDP_INT) {
    r_val = IDP_int_get(p);
    return true;
  }
  if (p->type == IDP_BOOLEAN) {
    r_val = IDP_bool_get(p) ? 1 : 0;
    return true;
  }
  return false;
}

static bool read_float(const IDProperty *group, const char *name, float fallback, float &r_val)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(group, name);
  if (p == nullptr) {
    r_val = fallback;
    return true;
  }
  switch (p->type) {
    case IDP_DOUBLE:
      r_val = float(IDP_double_get(p));
      return true;
    case IDP_FLOAT:
      r_val = IDP_float_get(p);
      return true;
    case IDP_INT:
      r_val = float(IDP_int_get(p));
      return true;
    default:
      return false;
  }
}

/* Read the `bfa_paint` group of \a flat. Strict on purpose: any ill-typed or missing key makes the
 * image count as "not layered" (the GPU path and the paint redirect then treat it as a plain image),
 * a layer whose Image pointer is null stays as an empty slot. */
bool stack_read(const Image *flat, Stack &r_stack)
{
  r_stack.layers.clear();
  r_stack.active = 0;
  if (flat == nullptr || flat->id.properties == nullptr) {
    return false;
  }
  const IDProperty *root = group_child(flat->id.properties, "bfa_paint", IDP_GROUP);
  if (root == nullptr) {
    return false;
  }
  int version = 0, count = 0, active = 0;
  if (!read_int(root, "version", 0, version) || version != 1) {
    return false;
  }
  if (!read_int(root, "count", 0, count) || count <= 0 || count > 512) {
    return false;
  }
  if (!read_int(root, "active", 0, active)) {
    return false;
  }
  const IDProperty *layers = group_child(root, "layers", IDP_GROUP);
  if (layers == nullptr) {
    return false;
  }
  for (int i = 0; i < count; i++) {
    char key[16];
    SNPRINTF(key, "L%03d", i);
    const IDProperty *lg = group_child(layers, key, IDP_GROUP);
    if (lg == nullptr) {
      r_stack.layers.clear();
      return false;
    }
    const IDProperty *img = group_child(lg, "image", IDP_ID);
    /* A null ID pointer (layer image deleted) stays in the stack as an empty slot. */
    if (img == nullptr || (IDP_ID_get(img) != nullptr && GS(IDP_ID_get(img)->name) != ID_IM)) {
      r_stack.layers.clear();
      return false;
    }
    Layer l;
    l.image = reinterpret_cast<Image *>(IDP_ID_get(img));
    int vis, lock, ref;
    if (!read_int(lg, "visible", 1, vis) || !read_int(lg, "locked", 0, lock) ||
        !read_int(lg, "reference", 0, ref) || !read_int(lg, "blend", 0, l.blend) ||
        !read_float(lg, "opacity", 1.0f, l.opacity))
    {
      r_stack.layers.clear();
      return false;
    }
    if (!read_float(lg, "offset_x", 0.0f, l.offset_x) ||
        !read_float(lg, "offset_y", 0.0f, l.offset_y) ||
        !read_float(lg, "scale", 1.0f, l.scale) || !read_float(lg, "rotation", 0.0f, l.rotation))
    {
      r_stack.layers.clear();
      return false;
    }
    if (!(l.scale > 1e-6f) || !std::isfinite(l.scale)) {
      l.scale = 1.0f;
    }
    l.visible = vis != 0;
    l.locked = lock != 0;
    l.reference = ref != 0;
    l.opacity = math::clamp(l.opacity, 0.0f, 1.0f);
    r_stack.layers.append(l);
  }
  r_stack.active = math::clamp(active, 0, count - 1);
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Target / compatibility
 * \{ */

/* A layer can be painted (and merged) only when it matches the flat in size and byte/float type. */
bool layer_compatible(Image *flat, Image *layer)
{
  if (flat == nullptr || layer == nullptr || flat == layer) {
    return false;
  }
  /* v1: single tile images only (no UDIM). */
  if (flat->source == IMA_SRC_TILED || layer->source == IMA_SRC_TILED) {
    return false;
  }
  ImBuf *fb = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  ImBuf *lb = BKE_image_acquire_ibuf(layer, nullptr, nullptr);
  bool ok = fb && lb && fb->x == lb->x && fb->y == lb->y && fb->channels == 4 &&
            lb->channels == 4 && (fb->float_data() != nullptr) == (lb->float_data() != nullptr) &&
            (lb->float_data() != nullptr || lb->byte_data() != nullptr);
  BKE_image_release_ibuf(flat, fb, nullptr);
  BKE_image_release_ibuf(layer, lb, nullptr);
  return ok;
}

/* Where a stroke or fill must go. The flat of a layered image is never a target (the next flatten
 * would erase the stroke), a plain image paints itself. */
Image *paint_target(Image *flat, const char **r_error)
{
  *r_error = nullptr;
  Stack stack;
  if (!stack_read(flat, stack)) {
    return flat;
  }
  const Layer &l = stack.layers[stack.active];
  if (l.image == nullptr) {
    *r_error = "Active layer has no image";
  }
  else if (l.image == flat) {
    *r_error = "Active layer is the flat image itself";
  }
  else if (l.locked) {
    *r_error = "Active layer is locked";
  }
  else if (!l.visible) {
    *r_error = "Active layer is hidden";
  }
  else if (l.reference) {
    *r_error = "Active layer is a reference layer";
  }
  else if (!layer_compatible(flat, l.image)) {
    *r_error = "Active layer differs in size or type from the image";
  }
  else if (l.has_transform()) {
    /* Strokes land in the layer's own pixels, the editor shows the layer moved/scaled/rotated:
     * painting would put the stroke somewhere else than the cursor. */
    *r_error = "Active layer is moved, scaled or rotated";
  }
  return *r_error ? nullptr : l.image;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Flatten (W3C compositing: source-over with a separable blend function)
 *
 * Mapped #IMB_BlendMode values: MIX(0), ADD(1), SUB(2), MUL(3), LIGHTEN(4), DARKEN(5),
 * OVERLAY(8), HARDLIGHT(9), SCREEN(13), DIFFERENCE(18), EXCLUSION(19). Every other value
 * (erase/add alpha, burn/dodge, soft/pin/vivid/linear light, hue/sat/lum/color, interpolate, copy)
 * is NOT implemented and composites as MIX.
 * \{ */

/* scene-linear float layers can hold values above 1 (and below 0), so
 * multiply, add, subtract, lighten, darken and difference are not clamped. Only screen, overlay,
 * hard light and exclusion have formulas that need operands in 0..1, so they clamp the blend term
 * operands. The GPU shader (image_engine_layer_frag.glsl) uses the same functions. */
static float blend_channel(const int mode, const float cb_in, const float cs_in)
{
  switch (mode) {
    case IMB_BLEND_ADD:
      return cb_in + cs_in;
    case IMB_BLEND_SUB:
      return cb_in - cs_in;
    case IMB_BLEND_MUL:
      return cb_in * cs_in;
    case IMB_BLEND_LIGHTEN:
      return std::max(cb_in, cs_in);
    case IMB_BLEND_DARKEN:
      return std::min(cb_in, cs_in);
    case IMB_BLEND_DIFFERENCE:
      return std::abs(cb_in - cs_in);
    default:
      break;
  }
  const float cb = math::clamp(cb_in, 0.0f, 1.0f);
  const float cs = math::clamp(cs_in, 0.0f, 1.0f);
  switch (mode) {
    case IMB_BLEND_SCREEN:
      return cb + cs - cb * cs;
    case IMB_BLEND_OVERLAY: /* hard light with the operands swapped */
      return (cb <= 0.5f) ? 2.0f * cb * cs : (cs + (2.0f * cb - 1.0f) - cs * (2.0f * cb - 1.0f));
    case IMB_BLEND_HARDLIGHT:
      return (cs <= 0.5f) ? 2.0f * cb * cs : (cb + (2.0f * cs - 1.0f) - cb * (2.0f * cs - 1.0f));
    case IMB_BLEND_EXCLUSION:
      return cb + cs - 2.0f * cb * cs;
    default:
      return cs;
  }
}

static bool mode_is_mix(const int mode)
{
  switch (mode) {
    case IMB_BLEND_ADD:
    case IMB_BLEND_SUB:
    case IMB_BLEND_MUL:
    case IMB_BLEND_LIGHTEN:
    case IMB_BLEND_DARKEN:
    case IMB_BLEND_SCREEN:
    case IMB_BLEND_OVERLAY:
    case IMB_BLEND_HARDLIGHT:
    case IMB_BLEND_DIFFERENCE:
    case IMB_BLEND_EXCLUSION:
      return false;
    default:
      return true;
  }
}

/* Bit in ImBuf::userflags set on a flat buffer by a whole-image #flatten. A regenerated buffer
 * (colour space change, reload, undo) is a new ImBuf and does not carry it, so #is_out_of_date says
 * "stale" even when the stack signature is unchanged. Defined here and not in IMB_imbuf_types.hh to
 * avoid rebuilding everything that includes it; move it there when this leaves the prototype. */
static constexpr int FLATTENED_FLAG = 1 << 20;

/* Hash of everything in the stack that changes the flattened result except pixel content (pixel
 * changes are handled by the partial flatten at stroke end and by undo). */

static uint64_t stack_signature(const Stack &stack)
{
  uint64_t h = 1469598103934665603ull;
  auto mix = [&](uint64_t v) { h = (h ^ v) * 1099511628211ull; };
  auto bits = [](float f) {
    uint32_t b;
    memcpy(&b, &f, sizeof(b));
    return uint64_t(b);
  };
  for (const Layer &l : stack.layers) {
    mix(uint64_t(reinterpret_cast<uintptr_t>(l.image)));
    mix(uint64_t(l.visible) | uint64_t(l.reference) << 1 | uint64_t(l.blend) << 8 |
        bits(l.opacity) << 32);
    /* the transform is part of the flat result now. */
    mix(bits(l.offset_x) | bits(l.offset_y) << 32);
    mix(bits(l.scale) | bits(l.rotation) << 32);
  }
  return h;
}

/** Signature of the stack at the last successful flatten of each flat image. */
static Map<const Image *, uint64_t> &flatten_signatures()
{
  static Map<const Image *, uint64_t> map;
  return map;
}

bool eager_mode()
{
  static const bool eager = getenv("BFA_LAYERS_EAGER") != nullptr &&
                            getenv("BFA_LAYERS_EAGER")[0] == '1';
  return eager;
}

struct Src {
  ImBuf *ibuf;
  Image *image;
  float opacity;
  int mode;
  bool mix;
  /* same size, no transform: the layer is read pixel for pixel. */
  bool direct = true;
  /* Filtered (4 taps, premultiplied, edge clamped) instead of point sampled, like the GPU path. */
  bool bilinear = false;
  /* 8 bit sRGB layer in an sRGB stack: filtered in linear light, like the GPU path. */
  bool decode_srgb = false;
  int lw = 0, lh = 0;
  /* Flat pixel position (continuous, centre of pixel x is x + 0.5) -> layer pixel position. The
   * same placement as the GPU path (image_drawing_mode_layers.cc): lower left corner on the flat's
   * origin, offset in flat pixels, scale and rotation about the layer centre. */
  double m[2][3] = {{1, 0, 0}, {0, 1, 0}};
};

static float srgb_to_linear_f(const float c)
{
  return (c <= 0.04045f) ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f);
}

static float linear_to_srgb_f(float c)
{
  c = std::max(c, 0.0f);
  return (c <= 0.0031308f) ? c * 12.92f : 1.055f * std::pow(c, 1.0f / 2.4f) - 0.055f;
}

static const float *srgb_decode_table()
{
  static float table[256];
  static const bool init = [] {
    for (int i = 0; i < 256; i++) {
      table[i] = srgb_to_linear_f(float(i) / 255.0f);
    }
    return true;
  }();
  (void)init;
  return table;
}

static void src_setup_transform(Src &s, const Layer &l, const ImBuf *fb, const bool srgb_stack)
{
  s.lw = s.ibuf->x;
  s.lh = s.ibuf->y;
  s.direct = s.lw == fb->x && s.lh == fb->y && !l.has_transform();
  if (s.direct) {
    return;
  }
  const double cx = s.lw * 0.5, cy = s.lh * 0.5;
  const double pcx = cx + l.offset_x, pcy = cy + l.offset_y;
  const double c = std::cos(double(l.rotation)), sn = std::sin(double(l.rotation));
  const double inv = 1.0 / double(l.scale);
  s.m[0][0] = inv * c;
  s.m[0][1] = inv * sn;
  s.m[0][2] = cx - inv * (c * pcx + sn * pcy);
  s.m[1][0] = -inv * sn;
  s.m[1][1] = inv * c;
  s.m[1][2] = cy - inv * (-sn * pcx + c * pcy);
  /* Pixel aligned placements (integer offset, no scale or rotation) use plain point sampling. */
  const bool pixel_aligned = l.scale == 1.0f && l.rotation == 0.0f &&
                             l.offset_x == std::round(l.offset_x) &&
                             l.offset_y == std::round(l.offset_y);
  s.bilinear = !pixel_aligned;
  s.decode_srgb = s.bilinear && srgb_stack && s.ibuf->float_data() == nullptr &&
                  IMB_colormanagement_space_is_scene_linear_srgb(s.ibuf->byte_buffer.colorspace);
}

/** One texel as premultiplied RGBA (linear light for #Src::decode_srgb layers), edge clamped. */
static inline void fetch_tap_premul(const Src &s, const bool is_float, int x, int y, float r_t[4])
{
  x = math::clamp(x, 0, s.lw - 1);
  y = math::clamp(y, 0, s.lh - 1);
  const size_t i = (size_t(y) * s.lw + x) * 4;
  if (is_float) {
    memcpy(r_t, s.ibuf->float_data() + i, sizeof(float) * 4);
    return;
  }
  const uchar *p = s.ibuf->byte_data() + i;
  const float a = p[3] * (1.0f / 255.0f);
  if (s.decode_srgb) {
    const float *lut = srgb_decode_table();
    for (int c = 0; c < 3; c++) {
      r_t[c] = lut[p[c]] * a;
    }
  }
  else {
    for (int c = 0; c < 3; c++) {
      r_t[c] = p[c] * (1.0f / 255.0f) * a;
    }
  }
  r_t[3] = a;
}

/** Layer colour (straight, in the stack's blend space) and alpha at a flat pixel centre. False
 * when the layer does not cover it or is transparent there. */
static bool sample_layer(
    const Src &s, const bool is_float, const double px, const double py, float r_cs[3], float &r_a)
{
  const double lx = s.m[0][0] * px + s.m[0][1] * py + s.m[0][2];
  const double ly = s.m[1][0] * px + s.m[1][1] * py + s.m[1][2];
  if (!(lx >= 0.0 && ly >= 0.0 && lx < s.lw && ly < s.lh)) {
    return false;
  }
  if (!s.bilinear) {
    const int ix = int(lx), iy = int(ly);
    const size_t i = (size_t(iy) * s.lw + ix) * 4;
    if (is_float) {
      const float *f = s.ibuf->float_data() + i;
      if (f[3] <= 0.0f) {
        return false;
      }
      r_a = f[3];
      const float inv = 1.0f / r_a;
      for (int c = 0; c < 3; c++) {
        r_cs[c] = f[c] * inv;
      }
    }
    else {
      const uchar *b = s.ibuf->byte_data() + i;
      if (b[3] == 0) {
        return false;
      }
      r_a = b[3] * (1.0f / 255.0f);
      for (int c = 0; c < 3; c++) {
        r_cs[c] = b[c] * (1.0f / 255.0f);
      }
    }
    return true;
  }
  const double qx = lx - 0.5, qy = ly - 0.5;
  const int x0 = int(std::floor(qx)), y0 = int(std::floor(qy));
  const float fx = float(qx - x0), fy = float(qy - y0);
  float t00[4], t10[4], t01[4], t11[4], t[4];
  fetch_tap_premul(s, is_float, x0, y0, t00);
  fetch_tap_premul(s, is_float, x0 + 1, y0, t10);
  fetch_tap_premul(s, is_float, x0, y0 + 1, t01);
  fetch_tap_premul(s, is_float, x0 + 1, y0 + 1, t11);
  for (int c = 0; c < 4; c++) {
    const float a = t00[c] + (t10[c] - t00[c]) * fx;
    const float b = t01[c] + (t11[c] - t01[c]) * fx;
    t[c] = a + (b - a) * fy;
  }
  if (t[3] <= 0.0f) {
    return false;
  }
  r_a = t[3];
  const float inv = 1.0f / r_a;
  for (int c = 0; c < 3; c++) {
    r_cs[c] = t[c] * inv;
    if (s.decode_srgb) {
      r_cs[c] = linear_to_srgb_f(r_cs[c]);
    }
  }
  return true;
}

/* CPU blend of the whole stack (or only \a rect_in, in flat pixels) into the flat's buffer, W3C
 * source-over on a premultiplied accumulator. Layers are placed exactly as the GPU path places them
 * (#src_setup_transform). Leaves the flat untouched and returns false when a visible layer cannot be
 * read. Does not tag the depsgraph or notify (callers do, once). */
bool flatten(Image *flat, const rcti *rect_in, const char **r_error)
{
  const char *dummy_err = nullptr;
  const char *&err = r_error ? *r_error : dummy_err;
  err = nullptr;

  Stack stack;
  if (!stack_read(flat, stack)) {
    err = "Image is not layered";
    return false;
  }
  ImBuf *fb = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  if (fb == nullptr || fb->channels != 4 || (fb->float_data() == nullptr && fb->byte_data() == nullptr)) {
    BKE_image_release_ibuf(flat, fb, nullptr);
    err = "Image has no buffer";
    return false;
  }
  const bool is_float = fb->float_data() != nullptr;
  const bool srgb_stack = !is_float &&
                          IMB_colormanagement_space_is_scene_linear_srgb(fb->byte_buffer.colorspace);

  /* Validate every visible, non-reference layer first: the flat is left untouched on failure. */
  Vector<Src> srcs;
  int non_null_layers = 0;
  for (const Layer &l : stack.layers) {
    if (l.image == nullptr || l.image == flat) {
      continue;
    }
    non_null_layers++;
    if (!l.visible || l.reference || l.opacity <= 0.0f) {
      continue;
    }
    ImBuf *lb = BKE_image_acquire_ibuf(l.image, nullptr, nullptr);
    /* a layer may differ in size (it is placed like the GPU path does),
     * it still has to have the same byte/float type as the flat image. */
    if (lb == nullptr || lb->x < 1 || lb->y < 1 || lb->channels != 4 ||
        (lb->float_data() != nullptr) != is_float ||
        (lb->float_data() == nullptr && lb->byte_data() == nullptr))
    {
      BKE_image_release_ibuf(l.image, lb, nullptr);
      for (Src &s : srcs) {
        BKE_image_release_ibuf(s.image, s.ibuf, nullptr);
      }
      BKE_image_release_ibuf(flat, fb, nullptr);
      err = "A visible layer cannot be read (byte/float type or buffer differs)";
      return false;
    }
    Src s;
    s.ibuf = lb;
    s.image = l.image;
    s.opacity = l.opacity;
    s.mode = l.blend;
    s.mix = mode_is_mix(l.blend);
    src_setup_transform(s, l, fb, srgb_stack);
    srcs.append(s);
  }
  if (non_null_layers == 0) {
    BKE_image_release_ibuf(flat, fb, nullptr);
    err = "No layer image can be read";
    return false;
  }

  rcti rect;
  BLI_rcti_init(&rect, 0, fb->x, 0, fb->y);
  if (rect_in) {
    rcti full = rect, clip = *rect_in;
    if (!BLI_rcti_isect(&full, &clip, &rect)) {
      BLI_rcti_init(&rect, 0, 0, 0, 0);
    }
  }
  if (!BLI_rcti_is_empty(&rect)) {
    const int width = fb->x;
    const int x0 = rect.xmin, x1 = rect.xmax;
    const size_t n = size_t(x1 - x0);
    uchar *dst_b = is_float ? nullptr : fb->byte_data_for_write();
    float *dst_f = is_float ? fb->float_data_for_write() : nullptr;

    threading::parallel_for(IndexRange(rect.ymin, BLI_rcti_size_y(&rect)), 4, [&](IndexRange yr) {
      Array<float> acc(n * 4);
      for (const int y : yr) {
        std::fill(acc.begin(), acc.end(), 0.0f); /* Premultiplied accumulator. */
        for (const Src &s : srcs) {
          const size_t off = (size_t(y) * width + x0) * 4;
          const float op = s.opacity;
          const uchar *sb = (is_float || !s.direct) ? nullptr : s.ibuf->byte_data() + off;
          const float *sf = (is_float && s.direct) ? s.ibuf->float_data() + off : nullptr;
          for (size_t i = 0; i < n; i++) {
            float ps[3], a_l, cs[3];
            if (!s.direct) {
              /* moved, scaled, rotated or other-size layer. */
              if (!sample_layer(s, is_float, double(x0 + i) + 0.5, double(y) + 0.5, cs, a_l)) {
                continue;
              }
              for (int c = 0; c < 3; c++) {
                ps[c] = cs[c] * a_l * op;
              }
            }
            else if (is_float) {
              a_l = sf[i * 4 + 3];
              if (a_l <= 0.0f) {
                continue;
              }
              const float inv = 1.0f / a_l;
              for (int c = 0; c < 3; c++) {
                ps[c] = sf[i * 4 + c] * op;
                cs[c] = sf[i * 4 + c] * inv;
              }
            }
            else {
              if (sb[i * 4 + 3] == 0) {
                continue;
              }
              a_l = sb[i * 4 + 3] * (1.0f / 255.0f);
              for (int c = 0; c < 3; c++) {
                cs[c] = sb[i * 4 + c] * (1.0f / 255.0f);
                ps[c] = cs[c] * a_l * op;
              }
            }
            const float as = a_l * op;
            if (as <= 0.0f) {
              continue;
            }
            float *p = &acc[i * 4];
            const float ab = p[3];
            if (s.mix || ab <= 0.0f) {
              for (int c = 0; c < 3; c++) {
                p[c] = ps[c] + (1.0f - as) * p[c];
              }
            }
            else {
              const float invb = 1.0f / ab;
              for (int c = 0; c < 3; c++) {
                /* no clamp here, see blend_channel. */
                const float B = blend_channel(s.mode, p[c] * invb, cs[c]);
                p[c] = (1.0f - as) * p[c] + (1.0f - ab) * ps[c] + as * ab * B;
              }
            }
            p[3] = as + ab - as * ab;
          }
        }
        /* Store. */
        const size_t off = (size_t(y) * width + x0) * 4;
        if (is_float) {
          memcpy(dst_f + off, acc.data(), n * 4 * sizeof(float));
        }
        else {
          for (size_t i = 0; i < n; i++) {
            const float *p = &acc[i * 4];
            uchar *d = dst_b + off + i * 4;
            if (p[3] <= 0.0f) {
              d[0] = d[1] = d[2] = d[3] = 0;
              continue;
            }
            const float inv = 1.0f / p[3];
            for (int c = 0; c < 3; c++) {
              d[c] = uchar(math::clamp(p[c] * inv, 0.0f, 1.0f) * 255.0f + 0.5f);
            }
            d[3] = uchar(math::clamp(p[3], 0.0f, 1.0f) * 255.0f + 0.5f);
          }
        }
      }
    });

    IMB_partial_update_mark_region(fb, rect);
    IMB_mark_dirty(fb);
  }
  const bool whole = BLI_rcti_size_x(&rect) >= fb->x && BLI_rcti_size_y(&rect) >= fb->y;
  if (whole) {
    /* Only a whole-image flatten makes the buffer a valid flatten. */
    fb->userflags |= FLATTENED_FLAG;
  }

  for (Src &s : srcs) {
    BKE_image_release_ibuf(s.image, s.ibuf, nullptr);
  }
  BKE_image_release_ibuf(flat, fb, nullptr);

  /* a partial flatten (stroke end, undo of a stroke) refreshes only its
   * rectangle. It must not turn an out of date flat into an up to date one, so the signature is
   * only recorded by a whole image flatten, or kept when it already matched. */
  if (whole) {
    flatten_signatures().add_overwrite(flat, stack_signature(stack));
  }

  return true;
}

/* Another stack may use the same layer image: re-blend those flats too (rectangle in layer pixels). */
void flatten_users(Main *bmain, Image *layer, Image *exclude, const rcti *rect)
{
  if (bmain == nullptr || layer == nullptr) {
    return;
  }
  for (Image &flat : bmain->images) {
    if (&flat == layer || &flat == exclude || flat.id.properties == nullptr) {
      continue;
    }
    Stack stack;
    if (!stack_read(&flat, stack)) {
      continue;
    }
    for (const Layer &l : stack.layers) {
      if (l.image == layer) {
        /* the rectangle is in the layer's pixels. A user that moves,
         * scales, rotates or resizes the layer needs the whole image. */
        const bool plain = !l.has_transform() && layer_compatible(&flat, layer);
        flatten(&flat, plain ? rect : nullptr);
        DEG_id_tag_update(&flat.id, 0);
        break;
      }
    }
  }
}

/* Out of date = never flattened, or the stack differs from the last whole flatten, or the buffer is
 * not the one that flatten wrote (undo/reload regenerated it). Cheap: a hash and a flag test. */
bool is_out_of_date(Image *flat)
{
  Stack stack;
  if (flat == nullptr || flat->id.properties == nullptr || !stack_read(flat, stack)) {
    return false;
  }
  const uint64_t *old_sig = flatten_signatures().lookup_ptr(flat);
  if (old_sig == nullptr || *old_sig != stack_signature(stack)) {
    return true;
  }
  /* The buffer must be the one the last flatten wrote (a regenerated buffer lacks the flag). */
  ImBuf *fb = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  const bool valid = fb != nullptr && (fb->userflags & FLATTENED_FLAG) != 0;
  BKE_image_release_ibuf(flat, fb, nullptr);
  return !valid;
}

/* Forget the recorded signature: the next #is_out_of_date call says yes. */
void mark_out_of_date(Image *flat)
{
  flatten_signatures().remove(flat);
}

/* The one place that actually refreshes stale flats. Called by the lazy timer, before save, render,
 * image save and pack. */
int reflatten_all(Main *bmain)
{
  if (bmain == nullptr) {
    return 0;
  }
  int n = 0;
  for (Image &flat : bmain->images) {
    if (flat.id.properties == nullptr || !is_out_of_date(&flat)) {
      continue;
    }
    if (flatten(&flat, nullptr)) {
      DEG_id_tag_update(&flat.id, 0);
      n++;
    }
  }
  return n;
}

/* After a file load: trust the flats stored in the file (a file written through this code was
 * refreshed before saving), record their signatures and tag their buffers. Without this every load
 * would re-blend every layered picture. The map is keyed by pointer, so it is cleared first. */
void adopt_loaded_flats(Main *bmain)
{
  /* The map is keyed by pointer: forget everything of the previous file. */
  flatten_signatures().clear();
  if (bmain == nullptr) {
    return;
  }
  for (Image &flat : bmain->images) {
    Stack stack;
    if (flat.id.properties == nullptr || !stack_read(&flat, stack)) {
      continue;
    }
    ImBuf *fb = BKE_image_acquire_ibuf(&flat, nullptr, nullptr);
    if (fb) {
      fb->userflags |= FLATTENED_FLAG;
      flatten_signatures().add_overwrite(&flat, stack_signature(stack));
    }
    BKE_image_release_ibuf(&flat, fb, nullptr);
  }
}

static Map<Image *, rcti> &restored_map()
{
  static Map<Image *, rcti> map;
  return map;
}

/* Image undo restored \a rect of \a image: remembered until #flush_restored. */
void note_restored(Image *image, const rcti &rect)
{
  rcti &r = restored_map().lookup_or_add(image, rect);
  BLI_rcti_do_minmax_rcti(&r, &rect);
}

/* After an image undo step decoded: partial flatten of the users of every restored layer image. */
void flush_restored(Main *bmain)
{
  Map<Image *, rcti> &map = restored_map();
  /* Image pointers may be stale after a memfile undo, only look at ones still in bmain. */
  for (auto item : map.items()) {
    bool exists = false;
    for (Image &im : bmain->images) {
      if (&im == item.key) {
        exists = true;
        break;
      }
    }
    if (exists) {
      flatten_users(bmain, item.key, nullptr, &item.value);
    }
  }
  map.clear();
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Operator and paint tool hook
 * \{ */

/* Hook of the 2D paint tools (see paint_image_2d.cc): the flat picture gets the painted rectangle
 * only once the tool is done, never per dab. */
void layer_region_painted(bContext *C, Image *flat, Image *layer, const rcti &rect)
{
  if (BLI_rcti_is_empty(&rect)) {
    return;
  }
  flatten(flat, &rect);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, flat);
  DEG_id_tag_update(&flat->id, 0);
  flatten_users(CTX_data_main(C), layer, flat, &rect);
  /* A partial flatten does not make an out of date flat up to date: let the lazy refresh do it. */
  request_lazy_refresh(C);
}

static wmOperatorStatus bfa_layers_flatten_exec(bContext *C, wmOperator *op)
{
  Image *flat = nullptr;
  char name[MAX_ID_NAME];
  RNA_string_get(op->ptr, "image", name);
  if (name[0]) {
    flat = reinterpret_cast<Image *>(BKE_libblock_find_name(CTX_data_main(C), ID_IM, name));
  }
  else {
    SpaceImage *sima = CTX_wm_space_image(C);
    flat = sima ? ED_space_image(sima) : nullptr;
  }
  if (flat == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "No image");
    return OPERATOR_CANCELLED;
  }
  rcti rect;
  const int w = RNA_int_get(op->ptr, "width"), h = RNA_int_get(op->ptr, "height");
  const int x = RNA_int_get(op->ptr, "x"), y = RNA_int_get(op->ptr, "y");
  const char *error = nullptr;
  const bool ok = flatten(flat,
                          (w > 0 && h > 0) ? (BLI_rcti_init(&rect, x, x + w, y, y + h), &rect) :
                                             nullptr,
                          &error);
  if (!ok) {
    BKE_report(op->reports, RPT_ERROR, error ? error : "Flatten failed");
    return OPERATOR_CANCELLED;
  }
  DEG_id_tag_update(&flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, flat);
  return OPERATOR_FINISHED;
}

}  // namespace blender::ed::image_layers

namespace blender {

void IMAGE_OT_bfa_layers_flatten(wmOperatorType *ot)
{
  ot->name = "Flatten Paint Layers";
  ot->idname = "IMAGE_OT_bfa_layers_flatten";
  ot->description = "Spike: re-blend the bfa_paint layer stack into the flat image";
  ot->exec = ed::image_layers::bfa_layers_flatten_exec;
  ot->flag = OPTYPE_REGISTER;
  RNA_def_string(ot->srna, "image", nullptr, MAX_ID_NAME, "Image", "Name of the flat image");
  RNA_def_int(ot->srna, "x", 0, 0, INT_MAX, "X", "", 0, INT_MAX);
  RNA_def_int(ot->srna, "y", 0, 0, INT_MAX, "Y", "", 0, INT_MAX);
  RNA_def_int(ot->srna, "width", 0, 0, INT_MAX, "Width", "0 = whole image", 0, INT_MAX);
  RNA_def_int(ot->srna, "height", 0, 0, INT_MAX, "Height", "0 = whole image", 0, INT_MAX);
}

}  // namespace blender
