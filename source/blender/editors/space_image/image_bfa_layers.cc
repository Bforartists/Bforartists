/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers spike. Prototype to measure feasibility, not shippable code.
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

/* BFA - paint layers spike: scene-linear float layers can hold values above 1 (and below 0), so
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

/* Temporary measuring counters. */
static std::atomic<int> g_stat_calls{0};
static std::atomic<int64_t> g_stat_us{0};
static std::atomic<int64_t> g_stat_max_area{0};
static std::atomic<int> g_stat_whole{0};

static std::chrono::steady_clock::time_point g_stat_start;

void stats_print_reset(const char *tag)
{
  const auto now = std::chrono::steady_clock::now();
  if (getenv("BFA_LAYERS_STATS") != nullptr) {
    printf("BFASTATS %s wall_ms_since_last_reset=%.1f flatten calls=%d total_ms=%.2f max_rect_px=%lld whole_image_calls=%d\n",
           tag,
           std::chrono::duration<double, std::milli>(now - g_stat_start).count(),
           g_stat_calls.load(),
           double(g_stat_us.load()) / 1000.0,
           (long long)g_stat_max_area.load(),
           g_stat_whole.load());
    fflush(stdout);
  }
  g_stat_start = now;
  g_stat_calls = 0;
  g_stat_us = 0;
  g_stat_max_area = 0;
  g_stat_whole = 0;
}

/** Hash of everything in the stack that changes the flattened result except pixel content. */
/* BFA - paint layers spike: bit in ImBuf::userflags set on a flat buffer by #flatten. A regenerated
 * buffer (colour space change, reload, undo) is a new ImBuf and does not carry it, so
 * #reflatten_all re-blends it even when the stack hash is unchanged. Not in IMB_imbuf_types.hh to
 * avoid a full rebuild in the spike. */
static constexpr int FLATTENED_FLAG = 1 << 20;

static uint64_t stack_signature(const Stack &stack)
{
  uint64_t h = 1469598103934665603ull;
  auto mix = [&](uint64_t v) { h = (h ^ v) * 1099511628211ull; };
  for (const Layer &l : stack.layers) {
    uint32_t op;
    memcpy(&op, &l.opacity, sizeof(op));
    mix(uint64_t(reinterpret_cast<uintptr_t>(l.image)));
    mix(uint64_t(l.visible) | uint64_t(l.reference) << 1 | uint64_t(l.blend) << 8 | uint64_t(op) << 32);
  }
  return h;
}

/** Signature of the stack at the last successful flatten of each flat image. */
static Map<const Image *, uint64_t> &flatten_signatures()
{
  static Map<const Image *, uint64_t> map;
  return map;
}

struct Src {
  ImBuf *ibuf;
  Image *image;
  float opacity;
  int mode;
  bool mix;
};

bool flatten(Image *flat, const rcti *rect_in, const char **r_error)
{
  const char *dummy_err = nullptr;
  const char *&err = r_error ? *r_error : dummy_err;
  err = nullptr;
  const auto t0 = std::chrono::steady_clock::now();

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
    if (lb == nullptr || lb->x != fb->x || lb->y != fb->y || lb->channels != 4 ||
        (lb->float_data() != nullptr) != is_float ||
        (lb->float_data() == nullptr && lb->byte_data() == nullptr))
    {
      BKE_image_release_ibuf(l.image, lb, nullptr);
      for (Src &s : srcs) {
        BKE_image_release_ibuf(s.image, s.ibuf, nullptr);
      }
      BKE_image_release_ibuf(flat, fb, nullptr);
      err = "A visible layer cannot be read (size, byte/float type or buffer differs)";
      return false;
    }
    srcs.append({lb, l.image, l.opacity, l.blend, mode_is_mix(l.blend)});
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
          const uchar *sb = is_float ? nullptr : s.ibuf->byte_data() + off;
          const float *sf = is_float ? s.ibuf->float_data() + off : nullptr;
          for (size_t i = 0; i < n; i++) {
            float ps[3], a_l, cs[3];
            if (is_float) {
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
                /* BFA - paint layers spike: no clamp here, see blend_channel. */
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
  if (BLI_rcti_size_x(&rect) >= fb->x && BLI_rcti_size_y(&rect) >= fb->y) {
    /* Only a whole-image flatten makes the buffer a valid flatten. */
    fb->userflags |= FLATTENED_FLAG;
  }

  for (Src &s : srcs) {
    BKE_image_release_ibuf(s.image, s.ibuf, nullptr);
  }
  BKE_image_release_ibuf(flat, fb, nullptr);

  flatten_signatures().add_overwrite(flat, stack_signature(stack));

  const auto t1 = std::chrono::steady_clock::now();
  g_stat_calls++;
  g_stat_us += std::chrono::duration_cast<std::chrono::microseconds>(t1 - t0).count();
  const int64_t area = int64_t(BLI_rcti_size_x(&rect)) * BLI_rcti_size_y(&rect);
  if (area > g_stat_max_area) {
    g_stat_max_area = area;
  }
  if (!rect_in) {
    g_stat_whole++;
  }
  return true;
}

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
        flatten(&flat, rect);
        DEG_id_tag_update(&flat.id, 0);
        break;
      }
    }
  }
}

void reflatten_all(Main *bmain)
{
  if (bmain == nullptr) {
    return;
  }
  for (Image &flat : bmain->images) {
    if (flat.id.properties == nullptr) {
      continue;
    }
    Stack stack;
    if (!stack_read(&flat, stack)) {
      continue;
    }
    /* Skip flats whose stack parameters are unchanged since their last flatten (pixel changes of
     * the layers are handled by the image undo path, not here). */
    const uint64_t *old_sig = flatten_signatures().lookup_ptr(&flat);
    if (old_sig != nullptr && *old_sig == stack_signature(stack)) {
      /* BFA - paint layers spike: only skip when the flat's current buffer carries the flag. */
      ImBuf *fb = BKE_image_acquire_ibuf(&flat, nullptr, nullptr);
      const bool valid = fb != nullptr && (fb->userflags & FLATTENED_FLAG) != 0;
      BKE_image_release_ibuf(&flat, fb, nullptr);
      if (valid) {
        continue;
      }
    }
    if (flatten(&flat, nullptr)) {
      DEG_id_tag_update(&flat.id, 0);
    }
  }
}

static Map<Image *, rcti> &restored_map()
{
  static Map<Image *, rcti> map;
  return map;
}

void note_restored(Image *image, const rcti &rect)
{
  rcti &r = restored_map().lookup_or_add(image, rect);
  BLI_rcti_do_minmax_rcti(&r, &rect);
}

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
/** \name Operator
 * \{ */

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
