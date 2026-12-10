/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers: the layer operators of the Layers panel (`image.bfa_make_layered`,
 * `bfa_layer_new`, `_new_from_image`, `_duplicate`, `_delete`, `_merge_down`, `_move`, `_set`,
 * `bfa_layers_pack`), their undo step type, and the refresh machinery (refresh/lazy refresh
 * operators, save/render/load callbacks).
 *
 * Data model: FORMAT.md in `_misc/spikes/paint-01-image-layers/`; the stack is read and written here
 * as a #FullStack (all keys including names and transform) and as a #Stack (image_bfa_layers.cc) for
 * blending. Layer images are named `.<flat name>.<layer name>`; the layer's display name is only the
 * `name` key. Operators carry no OPTYPE_UNDO: each pushes its own undo step (below).
 * Known limits: snapshots are keyed by datablock NAME (a layer image renamed outside the panel
 * is not restored), full-layer copies for dense layers, a layer operation in sculpt mode may lose
 * pixels, mixed byte/float images are refused. Env vars BFA_LAYERS_LOG and BFA_LAYERS_NEG are TEMPORARY
 * test aids (log file, negative control) to be removed with the prototype.
 *
 * Design ("B+"): a layer operation is ONE user visible undo step made of two stack entries:
 *
 *   [layer-op step (skip=true, pixels)] [memfile step (visible, IDs + the `bfa_paint` properties)]
 *
 * The layer-op step stores sparse (256x256 tile, all-zero tiles omitted, unchanged tiles shared)
 * pixel snapshots of every layer image the operation created, deleted or rewrote. The memfile step
 * (requested through #UndoStep::use_memfile_step, the same way sculpt dyntopo does) restores the
 * datablocks and the stack description. Image buffers of datablocks that the memfile read re-creates
 * or regenerates are wrong (black / generated colour), so decoding the layer-op step only QUEUES the
 * pixels, and #layer_ops_after_memfile_decode applies them after the memfile decode, when the
 * datablocks exist. Layer images are created and freed freely inside the operators.
 */

#include "BLI_array.hh"
#include "BLI_listbase.hh"
#include "BLI_math_base.hh"
#include "BLI_rect.hh"
#include "BLI_string.hh"
#include "BLI_utildefines.hh"
#include "BLI_task.hh"
#include "BLI_vector.hh"

#include "MEM_guardedalloc.h"

#include "BKE_context.hh"
#include "BKE_idprop.hh"
#include "BKE_image.hh"
#include "BKE_lib_id.hh"
#include "BKE_main.hh"
#include "BKE_report.hh"
#include "BKE_callbacks.hh"
#include "BKE_global.hh"
#include "BKE_undo_system.hh"
#include "BLI_path_utils.hh"
#include "BLI_time.hh"

#include "DNA_ID.h"
#include "DNA_image_types.h"
#include "DNA_space_types.h"
#include "DNA_windowmanager_types.h"

#include "IMB_imbuf.hh"
#include "IMB_imbuf_types.hh"
#include "IMB_partial_update.hh"

#include "DEG_depsgraph.hh"

#include "ED_image.hh"
#include "ED_image_bfa_layers.hh"
#include "ED_undo.hh"

#include "RNA_access.hh"
#include "RNA_define.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_screen.hh"

#include "image_bfa_layer_ops.hh"

#include <algorithm>
#include <cmath>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <set>
#include <string>
#include <vector>

namespace blender::ed::image_layers {

/* -------------------------------------------------------------------- */
/** \name Full stack description (names and offsets too)
 * \{ */

struct Entry {
  Image *image = nullptr;
  std::string name;
  int visible = 1, locked = 0, blend = 0, reference = 0;
  float opacity = 1.0f;
  /* the transform keys (FORMAT.md v1.1) were dropped by the stack writer
   * before, so any layer operation reset them. They are kept now. */
  float offset_x = 0.0f, offset_y = 0.0f, scale = 1.0f, rotation = 0.0f;
  bool has_transform() const
  {
    return offset_x != 0.0f || offset_y != 0.0f || scale != 1.0f || rotation != 0.0f;
  }
};

struct FullStack {
  std::vector<Entry> e;
  int active = 0;
};

static int idp_int(const IDProperty *g, const char *key, int fallback)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(g, key);
  if (p == nullptr) {
    return fallback;
  }
  switch (p->type) {
    case IDP_INT:
      return IDP_int_get(p);
    case IDP_BOOLEAN:
      return IDP_bool_get(p) ? 1 : 0;
    case IDP_DOUBLE:
      return int(IDP_double_get(p));
    default:
      return fallback;
  }
}

static float idp_float(const IDProperty *g, const char *key, float fallback)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(g, key);
  if (p == nullptr) {
    return fallback;
  }
  switch (p->type) {
    case IDP_DOUBLE:
      return float(IDP_double_get(p));
    case IDP_FLOAT:
      return IDP_float_get(p);
    case IDP_INT:
      return float(IDP_int_get(p));
    default:
      return fallback;
  }
}

static bool stack_read_full(const Image *flat, FullStack &r)
{
  r.e.clear();
  r.active = 0;
  if (flat == nullptr || flat->id.properties == nullptr) {
    return false;
  }
  const IDProperty *root = IDP_GetPropertyFromGroup_null(flat->id.properties, "bfa_paint");
  if (root == nullptr || root->type != IDP_GROUP) {
    return false;
  }
  const int count = idp_int(root, "count", 0);
  const IDProperty *layers = IDP_GetPropertyFromGroup_null(root, "layers");
  if (count <= 0 || count > 512 || layers == nullptr || layers->type != IDP_GROUP) {
    return false;
  }
  for (int i = 0; i < count; i++) {
    char key[16];
    SNPRINTF(key, "L%03d", i);
    const IDProperty *lg = IDP_GetPropertyFromGroup_null(layers, key);
    if (lg == nullptr || lg->type != IDP_GROUP) {
      r.e.clear();
      return false;
    }
    Entry en;
    const IDProperty *img = IDP_GetPropertyFromGroup_null(lg, "image");
    if (img == nullptr || img->type != IDP_ID) {
      r.e.clear();
      return false;
    }
    en.image = reinterpret_cast<Image *>(IDP_ID_get(img));
    const IDProperty *nm = IDP_GetPropertyFromGroup_null(lg, "name");
    en.name = (nm && nm->type == IDP_STRING) ? IDP_string_get(nm) : "Layer";
    en.visible = idp_int(lg, "visible", 1);
    en.locked = idp_int(lg, "locked", 0);
    en.reference = idp_int(lg, "reference", 0);
    en.blend = idp_int(lg, "blend", 0);
    en.offset_x = idp_float(lg, "offset_x", 0.0f);
    en.offset_y = idp_float(lg, "offset_y", 0.0f);
    en.scale = idp_float(lg, "scale", 1.0f);
    en.rotation = idp_float(lg, "rotation", 0.0f);
    if (!(en.scale > 1e-6f)) {
      en.scale = 1.0f;
    }
    en.opacity = math::clamp(idp_float(lg, "opacity", 1.0f), 0.0f, 1.0f);
    r.e.push_back(std::move(en));
  }
  r.active = math::clamp(idp_int(root, "active", 0), 0, count - 1);
  return true;
}

static void stack_write_full(Image *flat, const FullStack &st)
{
  IDProperty *props = IDP_EnsureProperties(&flat->id);
  IDPropertyTemplate val = {};
  IDProperty *bfa = IDP_New(IDP_GROUP, &val, "bfa_paint");
  IDP_AddToGroup(bfa, IDP_NewInt(1, "version"));
  IDP_AddToGroup(bfa, IDP_NewInt(st.active, "active"));
  IDP_AddToGroup(bfa, IDP_NewInt(int(st.e.size()), "count"));
  IDProperty *layers = IDP_New(IDP_GROUP, &val, "layers");
  for (size_t i = 0; i < st.e.size(); i++) {
    const Entry &en = st.e[i];
    char key[16];
    SNPRINTF(key, "L%03d", int(i));
    IDProperty *lg = IDP_New(IDP_GROUP, &val, key);
    IDPropertyTemplate idv = {};
    idv.id = en.image ? &en.image->id : nullptr;
    IDP_AddToGroup(lg, IDP_New(IDP_ID, &idv, "image"));
    IDP_AddToGroup(lg, IDP_NewString(en.name.c_str(), "name"));
    IDP_AddToGroup(lg, IDP_NewInt(en.visible, "visible"));
    IDP_AddToGroup(lg, IDP_NewInt(en.locked, "locked"));
    IDPropertyTemplate dv = {};
    dv.d = double(en.opacity);
    IDP_AddToGroup(lg, IDP_New(IDP_DOUBLE, &dv, "opacity"));
    IDP_AddToGroup(lg, IDP_NewInt(en.blend, "blend"));
    IDP_AddToGroup(lg, IDP_NewInt(en.reference, "reference"));
    /* Whole numbers stay ints (as the Python side writes them), anything else is a double. */
    auto add_num = [&](float v, const char *key) {
      if (v == std::round(v) && std::abs(v) < 1e9f) {
        IDP_AddToGroup(lg, IDP_NewInt(int(v), key));
      }
      else {
        IDPropertyTemplate nv = {};
        nv.d = double(v);
        IDP_AddToGroup(lg, IDP_New(IDP_DOUBLE, &nv, key));
      }
    };
    add_num(en.offset_x, "offset_x");
    add_num(en.offset_y, "offset_y");
    if (en.scale != 1.0f) {
      add_num(en.scale, "scale");
    }
    if (en.rotation != 0.0f) {
      add_num(en.rotation, "rotation");
    }
    IDP_AddToGroup(layers, lg);
  }
  IDP_AddToGroup(bfa, layers);
  /* New group first (takes its user counts), then drop the old one. */
  IDProperty *old = IDP_GetPropertyFromGroup(props, "bfa_paint");
  if (old) {
    IDP_FreeFromGroup(props, old);
  }
  IDP_AddToGroup(props, bfa);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Sparse pixel snapshots
 * \{ */

constexpr int SNAP_TILE = 256;

struct Snap {
  int w = 0, h = 0, nx = 0, ny = 0;
  bool is_float = false;
  /** Null entry = the tile is all zero bytes. Equal tiles of two snapshots share the buffer. */
  std::vector<std::shared_ptr<const std::vector<uint8_t>>> tiles;
};

static bool all_zero(const uint8_t *p, size_t n)
{
  size_t i = 0;
  for (; i + 8 <= n; i += 8) {
    uint64_t v;
    memcpy(&v, p + i, 8);
    if (v != 0) {
      return false;
    }
  }
  for (; i < n; i++) {
    if (p[i] != 0) {
      return false;
    }
  }
  return true;
}

static const uint8_t *ibuf_bytes(const ImBuf *ibuf, bool &r_float)
{
  r_float = ibuf->float_data() != nullptr;
  return r_float ? reinterpret_cast<const uint8_t *>(ibuf->float_data()) : ibuf->byte_data();
}

static std::shared_ptr<Snap> snap_capture(const ImBuf *ibuf, const Snap *ref)
{
  auto s = std::make_shared<Snap>();
  bool is_float;
  const uint8_t *src = ibuf_bytes(ibuf, is_float);
  s->is_float = is_float;
  s->w = ibuf->x;
  s->h = ibuf->y;
  s->nx = (s->w + SNAP_TILE - 1) / SNAP_TILE;
  s->ny = (s->h + SNAP_TILE - 1) / SNAP_TILE;
  s->tiles.resize(size_t(s->nx) * s->ny);
  const size_t bpp = is_float ? 16 : 4;
  const bool ref_ok = ref && ref->w == s->w && ref->h == s->h && ref->is_float == is_float;
  if (src == nullptr) {
    return s;
  }
  threading::parallel_for(IndexRange(s->tiles.size()), 1, [&](IndexRange range) {
    for (const int64_t i : range) {
      const int tx = int(i % s->nx), ty = int(i / s->nx);
      const int x0 = tx * SNAP_TILE, y0 = ty * SNAP_TILE;
      const int tw = std::min(SNAP_TILE, s->w - x0), th = std::min(SNAP_TILE, s->h - y0);
      std::vector<uint8_t> buf(size_t(tw) * th * bpp);
      for (int y = 0; y < th; y++) {
        memcpy(buf.data() + size_t(y) * tw * bpp,
               src + ((size_t(y0 + y) * s->w) + x0) * bpp,
               size_t(tw) * bpp);
      }
      if (all_zero(buf.data(), buf.size())) {
        continue;
      }
      if (ref_ok) {
        const auto &rt = ref->tiles[i];
        if (rt && rt->size() == buf.size() && memcmp(rt->data(), buf.data(), buf.size()) == 0) {
          s->tiles[i] = rt;
          continue;
        }
      }
      s->tiles[i] = std::make_shared<const std::vector<uint8_t>>(std::move(buf));
    }
  });
  return s;
}

static bool snap_apply(ImBuf *ibuf, const Snap &s)
{
  bool is_float = ibuf->float_data() != nullptr;
  if (ibuf->x != s.w || ibuf->y != s.h || is_float != s.is_float) {
    return false;
  }
  uint8_t *dst = is_float ? reinterpret_cast<uint8_t *>(ibuf->float_data_for_write()) :
                            ibuf->byte_data_for_write();
  if (dst == nullptr) {
    return false;
  }
  const size_t bpp = is_float ? 16 : 4;
  threading::parallel_for(IndexRange(s.tiles.size()), 1, [&](IndexRange range) {
    for (const int64_t i : range) {
      const int tx = int(i % s.nx), ty = int(i / s.nx);
      const int x0 = tx * SNAP_TILE, y0 = ty * SNAP_TILE;
      const int tw = std::min(SNAP_TILE, s.w - x0), th = std::min(SNAP_TILE, s.h - y0);
      const auto &t = s.tiles[i];
      for (int y = 0; y < th; y++) {
        uint8_t *d = dst + ((size_t(y0 + y) * s.w) + x0) * bpp;
        if (t) {
          memcpy(d, t->data() + size_t(y) * tw * bpp, size_t(tw) * bpp);
        }
        else {
          memset(d, 0, size_t(tw) * bpp);
        }
      }
    }
  });
  return true;
}

static void snap_count_bytes(const Snap *s, std::set<const void *> &seen, size_t &r_bytes)
{
  if (s == nullptr) {
    return;
  }
  for (const auto &t : s->tiles) {
    if (t && seen.insert(t.get()).second) {
      r_bytes += t->size();
    }
  }
}

/** Write the snapshot into the image buffer (acquires the buffer, which regenerates it if needed). */
static bool image_apply_snap(Image *image, const Snap &s)
{
  ImBuf *ibuf = BKE_image_acquire_ibuf(image, nullptr, nullptr);
  bool ok = false;
  if (ibuf) {
    ok = snap_apply(ibuf, s);
    if (ok) {
      IMB_partial_update_mark_full(ibuf);
      IMB_mark_dirty(ibuf);
      /* No DEG_id_tag_update on layer images (precaution, flag 0 does not set SOURCE): an
       * ID_RECALC_SOURCE tag makes the next memfile read drop the pixel buffer, see the recalc
       * clearing in #layer_ops_after_memfile_decode. */
    }
  }
  BKE_image_release_ibuf(image, ibuf, nullptr);
  return ok;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Layer operation undo step
 * \{ */

struct Rec {
  std::string name;
  std::shared_ptr<Snap> pre, post;
  bool want_post = true;
};

struct Impl {
  std::vector<Rec> recs;
  size_t bytes = 0;

  Rec *find(const std::string &name)
  {
    for (Rec &r : recs) {
      if (r.name == name) {
        return &r;
      }
    }
    return nullptr;
  }
  /** Image that exists before and after the operation and gets rewritten. */
  void add_modified(Image *im)
  {
    const std::string name = im->id.name + 2;
    if (find(name)) {
      return;
    }
    Rec r;
    r.name = name;
    ImBuf *ibuf = BKE_image_acquire_ibuf(im, nullptr, nullptr);
    if (ibuf) {
      r.pre = snap_capture(ibuf, nullptr);
    }
    BKE_image_release_ibuf(im, ibuf, nullptr);
    recs.push_back(std::move(r));
  }
  /** Image the operation is going to free: only the "before" state is kept. */
  void add_deleted(Image *im)
  {
    add_modified(im);
    find(std::string(im->id.name + 2))->want_post = false;
  }
  /** Image the operation created: only the "after" state is kept (taken when the step is pushed). */
  void add_created(Image *im)
  {
    Rec r;
    r.name = im->id.name + 2;
    recs.push_back(std::move(r));
  }
};

struct LayerOpStep {
  UndoStep step;
  Impl *impl;
};

static const UndoType *g_layer_undo_type = nullptr;

struct Pending {
  std::string name;
  std::shared_ptr<const Snap> snap;
};
static std::vector<Pending> g_pending;

static void step_encode_init(bContext * /*C*/, UndoStep *us_p)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  us->impl = MEM_new<Impl>(__func__);
}

static bool step_encode(bContext * /*C*/, Main *bmain, UndoStep *us_p)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  Impl &impl = *us->impl;
  for (Rec &r : impl.recs) {
    if (!r.want_post) {
      continue;
    }
    Image *im = reinterpret_cast<Image *>(BKE_libblock_find_name(bmain, ID_IM, r.name.c_str()));
    if (im == nullptr) {
      continue;
    }
    ImBuf *ibuf = BKE_image_acquire_ibuf(im, nullptr, nullptr);
    if (ibuf) {
      r.post = snap_capture(ibuf, r.pre.get());
    }
    BKE_image_release_ibuf(im, ibuf, nullptr);
  }
  std::set<const void *> seen;
  size_t bytes = 0;
  for (Rec &r : impl.recs) {
    snap_count_bytes(r.pre.get(), seen, bytes);
    snap_count_bytes(r.post.get(), seen, bytes);
  }
  impl.bytes = bytes;
  us->step.data_size = bytes;
  /* The visible undo state is a memfile step pushed right after this one (datablocks + stack
   * description). This step is marked `skip` by the undo system. */
  us->step.use_memfile_step = true;
  us->step.is_applied = true;
  return true;
}

static void step_decode(
    bContext * /*C*/, Main * /*bmain*/, UndoStep *us_p, const eUndoStepDir dir, bool /*is_final*/)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  /* Only queue: the datablocks of this state are put in place by the memfile step decoded next. */
  for (const Rec &r : us->impl->recs) {
    const std::shared_ptr<Snap> &s = (dir == STEP_UNDO) ? r.pre : r.post;
    if (s) {
      g_pending.push_back({r.name, s});
    }
  }
}

static void step_free(UndoStep *us_p)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  MEM_delete(us->impl);
  us->impl = nullptr;
}

void layer_ops_undosys_type(UndoType *ut)
{
  ut->identifier = "BFA_LAYER_OP";
  ut->step_encode_init = step_encode_init;
  ut->step_encode = step_encode;
  ut->step_decode = step_decode;
  ut->step_free = step_free;
  ut->flags = 0;
  ut->step_size = sizeof(LayerOpStep);
  g_layer_undo_type = ut;
}

/** Push the layer-op step (+ the memfile step it requests). Returns the step's data size. */
static size_t push_step(bContext *C, const char *name, Impl &impl)
{
  UndoStack *ustack = ED_undo_stack_get();
  if (ustack == nullptr || g_layer_undo_type == nullptr) {
    return 0;
  }
  /* Negative control for the acceptance test: BFA_LAYERS_NEG=<operator name> drops the pixel records. */
  if (const char *neg = getenv("BFA_LAYERS_NEG")) {
    if (STREQ(neg, name)) {
      impl.recs.clear();
    }
  }
  UndoStep *us = BKE_undosys_step_push_init_with_type(ustack, C, name, g_layer_undo_type);
  LayerOpStep *ls = reinterpret_cast<LayerOpStep *>(us);
  *ls->impl = std::move(impl);
  BKE_undosys_step_push(ustack, C, name, UndoEncodeHints::None);
  BKE_undosys_stack_limit_steps_and_memory_defaults(ustack);
  WM_file_tag_modified();
  UndoStep *prev = ustack->step_active ? ustack->step_active->prev : nullptr;
  return (prev && prev->type == g_layer_undo_type) ? prev->data_size : 0;
}

void layer_ops_after_memfile_decode(Main *bmain)
{
  if (bmain == nullptr) {
    return;
  }
  if (const char *path = getenv("BFA_LAYERS_LOG")) {
    if (FILE *f = fopen(path, "a")) {
      fprintf(f, "MEMFILE_DECODED pending=%d loaded:", int(g_pending.size()));
      for (Image &im : bmain->images) {
        fprintf(f, " %s=%d/r%x", im.id.name + 2, int(BKE_image_has_loaded_ibuf(&im)), uint(im.id.recalc));
      }
      fprintf(f, "\n");
      fclose(f);
    }
  }
  const bool applied_pixels = !g_pending.empty();
  for (const Pending &p : g_pending) {
    Image *im = reinterpret_cast<Image *>(BKE_libblock_find_name(bmain, ID_IM, p.name.c_str()));
    if (im && p.snap) {
      if (!image_apply_snap(im, *p.snap)) {
        fprintf(stderr, "BFA layer undo: could not apply snapshot to '%s'\n", p.name.c_str());
      }
    }
    else if (im == nullptr && p.snap) {
      /* the snapshots are keyed by datablock name (known weakness). A layer
       * image renamed from outside the panel (Outliner, Python) cannot be found any more. */
      fprintf(stderr,
              "BFA layer undo: no image named '%s' (renamed since the step was recorded?), its "
              "pixels are not restored\n",
              p.name.c_str());
    }
  }
  g_pending.clear();
  /* An Image the memfile read created gets `recalc = ID_RECALC_ALL`, and only an evaluated depsgraph
   * clears it. Layer images are in no depsgraph, so the SOURCE bit would stay and make the NEXT
   * memfile read drop the pixel buffer (blo_cache_storage_entry_restore_in_new). Clear it. */
  for (Image &flat : bmain->images) {
    FullStack st;
    if (flat.id.properties == nullptr || !stack_read_full(&flat, st)) {
      continue;
    }
    flat.id.recalc &= ~ID_RECALC_SOURCE;
    for (const Entry &e : st.e) {
      if (e.image) {
        e.image->id.recalc &= ~ID_RECALC_SOURCE;
      }
    }
  }
  /* this used to re-flatten every layered image unconditionally after
   * EVERY memfile decode (157 ms with 30 layers at 4K, on any undo). Now the flats are only marked
   * out of date when it matters: when layer pixels were put back here the stack signature cannot
   * tell, so every layered flat is marked. Changed parameters or a regenerated buffer are found by
   * #is_out_of_date in #after_memfile_undo. The refresh is lazy. BFA_LAYERS_EAGER=1 restores the
   * unconditional flatten. */
  for (Image &flat : bmain->images) {
    if (flat.id.properties == nullptr) {
      continue;
    }
    Stack stack;
    if (!stack_read(&flat, stack)) {
      continue;
    }
    if (eager_mode()) {
      if (flatten(&flat, nullptr)) {
        DEG_id_tag_update(&flat.id, 0);
      }
    }
    else if (applied_pixels) {
      mark_out_of_date(&flat);
      DEG_id_tag_update(&flat.id, 0);
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Helpers
 * \{ */

static void log_stat(const char *op, double ms, size_t undo_bytes)
{
  const char *path = getenv("BFA_LAYERS_LOG");
  if (path == nullptr) {
    return;
  }
  FILE *f = fopen(path, "a");
  if (f) {
    fprintf(f, "OPSTAT %s ms=%.2f undo_bytes=%zu\n", op, ms, undo_bytes);
    fclose(f);
  }
}

using Clock = std::chrono::steady_clock;

struct OpCtx {
  Main *bmain = nullptr;
  Image *flat = nullptr;
  FullStack st;
  Impl undo;
  Clock::time_point t0 = Clock::now();
};

static Image *find_image(Main *bmain, const char *name)
{
  return reinterpret_cast<Image *>(BKE_libblock_find_name(bmain, ID_IM, name));
}

static bool op_begin(bContext *C, wmOperator *op, OpCtx &c, const bool need_layered)
{
  c.bmain = CTX_data_main(C);
  char name[MAX_ID_NAME];
  RNA_string_get(op->ptr, "image", name);
  if (name[0]) {
    c.flat = find_image(c.bmain, name);
  }
  else if (SpaceImage *sima = CTX_wm_space_image(C)) {
    c.flat = ED_space_image(sima);
  }
  if (c.flat == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "No image");
    return false;
  }
  if (ID_IS_LINKED(&c.flat->id)) {
    BKE_report(op->reports, RPT_ERROR, "Image is linked");
    return false;
  }
  const bool layered = stack_read_full(c.flat, c.st);
  if (need_layered && !layered) {
    BKE_report(op->reports, RPT_ERROR, "Image is not layered");
    return false;
  }
  if (!need_layered && layered) {
    BKE_report(op->reports, RPT_ERROR, "Image is already layered");
    return false;
  }
  return true;
}

static bool layer_index(wmOperator *op, const OpCtx &c, int &r_index)
{
  int idx = RNA_struct_find_property(op->ptr, "index") ? RNA_int_get(op->ptr, "index") : -1;
  if (idx < 0) {
    idx = c.st.active;
  }
  if (idx < 0 || idx >= int(c.st.e.size())) {
    BKE_report(op->reports, RPT_ERROR, "Layer index out of range");
    return false;
  }
  r_index = idx;
  return true;
}

static std::string unique_name(const FullStack &st, const std::string &base)
{
  auto used = [&](const std::string &n) {
    for (const Entry &e : st.e) {
      if (e.name == n) {
        return true;
      }
    }
    return false;
  };
  if (!used(base)) {
    return base;
  }
  for (int n = 1;; n++) {
    std::string cand = base + " " + std::to_string(n);
    if (!used(cand)) {
      return cand;
    }
  }
}

/** Create a transparent layer image with the flat's size and buffer type. */
static Image *new_layer_image(Main *bmain, const Image *flat, const std::string &layer_name)
{
  int w = 0, h = 0;
  bool is_float = false;
  ImBuf *fb = BKE_image_acquire_ibuf(const_cast<Image *>(flat), nullptr, nullptr);
  if (fb) {
    w = fb->x;
    h = fb->y;
    is_float = fb->float_data() != nullptr;
  }
  BKE_image_release_ibuf(const_cast<Image *>(flat), fb, nullptr);
  if (w <= 0 || h <= 0) {
    return nullptr;
  }
  /* the leading dot hides the layer images from every image picker
   * (OPTIONS.md, option B), so a painting shows as one image. The layer's display name is the
   * `name` key of the stack and is never written to the datablock name afterwards: the undo
   * snapshots are keyed by datablock name, so the panel renames only the key. */
  const std::string name = "." + std::string(flat->id.name + 2) + "." + layer_name;
  const float transparent[4] = {0.0f, 0.0f, 0.0f, 0.0f};
  Image *im = BKE_image_add_generated(
      bmain, w, h, name.c_str(), 32, is_float, IMA_GENTYPE_BLANK, transparent, false, false, false);
  if (im == nullptr) {
    return nullptr;
  }
  /* Same rules as the Python prototype: float buffers are premultiplied. */
  im->alpha_mode = is_float ? IMA_ALPHA_PREMUL : IMA_ALPHA_STRAIGHT;
  if (!STREQ(im->colorspace_settings.name, flat->colorspace_settings.name)) {
    STRNCPY(im->colorspace_settings.name, flat->colorspace_settings.name);
    BKE_image_signal(bmain, im, nullptr, IMA_SIGNAL_FREE);
  }
  /* The stack property owns the only user, like `bpy.data.images.new` plus a property pointer. */
  id_us_min(&im->id);
  return im;
}

static bool copy_pixels(Image *dst, Image *src, const bool nearest_resample, const char **r_err)
{
  ImBuf *db = BKE_image_acquire_ibuf(dst, nullptr, nullptr);
  ImBuf *sb = BKE_image_acquire_ibuf(src, nullptr, nullptr);
  bool ok = false;
  if (db == nullptr || sb == nullptr) {
    *r_err = "No pixels";
  }
  else if ((db->float_data() != nullptr) != (sb->float_data() != nullptr)) {
    *r_err = "Byte and float images cannot be mixed";
  }
  else if (db->channels != 4 || sb->channels != 4) {
    *r_err = "Image has no four channels";
  }
  else if ((db->x != sb->x || db->y != sb->y) && !nearest_resample) {
    *r_err = "Sizes differ";
  }
  else {
    const bool is_float = db->float_data() != nullptr;
    const size_t bpp = is_float ? 16 : 4;
    uint8_t *d = is_float ? reinterpret_cast<uint8_t *>(db->float_data_for_write()) :
                            db->byte_data_for_write();
    const uint8_t *s = is_float ? reinterpret_cast<const uint8_t *>(sb->float_data()) :
                                  sb->byte_data();
    if (db->x == sb->x && db->y == sb->y) {
      memcpy(d, s, size_t(db->x) * db->y * bpp);
    }
    else {
      threading::parallel_for(IndexRange(db->y), 16, [&](IndexRange rows) {
        for (const int y : rows) {
          const int sy = int((int64_t(y) * sb->y) / db->y);
          for (int x = 0; x < db->x; x++) {
            const int sx = int((int64_t(x) * sb->x) / db->x);
            memcpy(d + (size_t(y) * db->x + x) * bpp, s + (size_t(sy) * sb->x + sx) * bpp, bpp);
          }
        }
      });
    }
    IMB_partial_update_mark_full(db);
    IMB_mark_dirty(db);
    ok = true;
  }
  BKE_image_release_ibuf(dst, db, nullptr);
  BKE_image_release_ibuf(src, sb, nullptr);
  return ok;
}

/** After the operation: write the stack, re-flatten, tag and push the undo step. */
static wmOperatorStatus op_finish(bContext *C, wmOperator *op, OpCtx &c, const bool push)
{
  stack_write_full(c.flat, c.st);
  /* the stored (flat) picture is only marked out of date here and
   * refreshed lazily, before save, render and pack (see ED_image_bfa_layers.hh). The editor draws
   * the stack on the GPU meanwhile. BFA_LAYERS_EAGER=1 restores the immediate flatten. */
  if (eager_mode()) {
    const char *err = nullptr;
    if (!flatten(c.flat, nullptr, &err)) {
      BKE_report(op->reports, RPT_WARNING, err ? err : "Flatten failed");
    }
  }
  else {
    mark_out_of_date(c.flat);
  }
  DEG_id_tag_update(&c.flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, c.flat);
  size_t bytes = 0;
  if (push) {
    bytes = push_step(C, op->type->name, c.undo);
  }
  const double ms = std::chrono::duration<double, std::milli>(Clock::now() - c.t0).count();
  log_stat(op->type->idname, ms, bytes);
  request_lazy_refresh(C);
  return OPERATOR_FINISHED;
}

static void def_image_prop(wmOperatorType *ot)
{
  RNA_def_string(ot->srna, "image", nullptr, MAX_ID_NAME, "Image", "Name of the flat image");
}

static void def_index_prop(wmOperatorType *ot)
{
  RNA_def_int(ot->srna, "index", -1, -1, 511, "Layer", "Layer index, -1 = active layer", -1, 511);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Operators
 * \{ */

static wmOperatorStatus layer_new_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  const std::string name = unique_name(c.st, "Layer");
  Image *im = new_layer_image(c.bmain, c.flat, name);
  if (im == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "Image has no pixels");
    return OPERATOR_CANCELLED;
  }
  c.undo.add_created(im);
  Entry e;
  e.image = im;
  e.name = name;
  const int at = c.st.active + 1;
  c.st.e.insert(c.st.e.begin() + at, e);
  c.st.active = at;
  return op_finish(C, op, c, true);
}

static wmOperatorStatus layer_new_from_image_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  char sname[MAX_ID_NAME];
  RNA_string_get(op->ptr, "source", sname);
  /* "Add Image as Layer" gives a file path. The file is loaded into a
   * temporary image datablock that is deleted again before the undo step is pushed. */
  char filepath[FILE_MAX] = "";
  if (RNA_struct_find_property(op->ptr, "filepath")) {
    RNA_string_get(op->ptr, "filepath", filepath);
  }
  Image *src = nullptr;
  Image *tmp_loaded = nullptr;
  std::string base_name;
  if (sname[0]) {
    src = find_image(c.bmain, sname);
    base_name = sname;
  }
  else if (filepath[0]) {
    char abs[FILE_MAX];
    STRNCPY(abs, filepath);
    BLI_path_abs(abs, BKE_main_blendfile_path(c.bmain));
    src = tmp_loaded = BKE_image_load(c.bmain, abs, false);
    char file[FILE_MAX];
    STRNCPY(file, BLI_path_basename(abs));
    BLI_path_extension_strip(file);
    base_name = file;
  }
  if (src == nullptr || src == c.flat) {
    BKE_report(op->reports, RPT_ERROR, "Source image not found");
    return OPERATOR_CANCELLED;
  }
  const std::string name = unique_name(c.st, base_name);
  Image *im = new_layer_image(c.bmain, c.flat, name);
  if (im == nullptr) {
    if (tmp_loaded) {
      BKE_id_delete(c.bmain, tmp_loaded);
    }
    BKE_report(op->reports, RPT_ERROR, "Image has no pixels");
    return OPERATOR_CANCELLED;
  }
  const char *err = nullptr;
  const bool copied = copy_pixels(im, src, true, &err);
  if (tmp_loaded) {
    BKE_id_delete(c.bmain, tmp_loaded);
  }
  if (!copied) {
    BKE_id_delete(c.bmain, im);
    BKE_report(op->reports, RPT_ERROR, err);
    return OPERATOR_CANCELLED;
  }
  c.undo.add_created(im);
  Entry e;
  e.image = im;
  e.name = name;
  const int at = c.st.active + 1;
  c.st.e.insert(c.st.e.begin() + at, e);
  c.st.active = at;
  return op_finish(C, op, c, true);
}

static wmOperatorStatus layer_duplicate_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  Entry src = c.st.e[i];
  if (src.image == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "Layer has no image");
    return OPERATOR_CANCELLED;
  }
  src.name = unique_name(c.st, src.name + " copy");
  Image *im = new_layer_image(c.bmain, c.flat, src.name);
  const char *err = nullptr;
  if (im == nullptr || !copy_pixels(im, c.st.e[i].image, false, &err)) {
    if (im) {
      BKE_id_delete(c.bmain, im);
    }
    BKE_report(op->reports, RPT_ERROR, err ? err : "Cannot create layer image");
    return OPERATOR_CANCELLED;
  }
  c.undo.add_created(im);
  src.image = im;
  c.st.e.insert(c.st.e.begin() + i + 1, src);
  c.st.active = i + 1;
  return op_finish(C, op, c, true);
}

static wmOperatorStatus layer_delete_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  if (c.st.e.size() <= 1) {
    BKE_report(op->reports, RPT_ERROR, "Cannot delete the last layer");
    return OPERATOR_CANCELLED;
  }
  if (c.st.e[i].locked) {
    BKE_report(op->reports, RPT_ERROR, "Layer is locked");
    return OPERATOR_CANCELLED;
  }
  Image *gone = c.st.e[i].image;
  /* Snapshot before the user count drops (the image is freed once the stack lets go of it). */
  if (gone) {
    c.undo.add_modified(gone);
  }
  c.st.e.erase(c.st.e.begin() + i);
  int act = c.st.active;
  act = (act >= i && act > 0) ? act - 1 : act;
  c.st.active = act;
  stack_write_full(c.flat, c.st); /* drops the old group: user count of `gone` falls */
  if (gone && gone->id.us == 0) {
    Rec *r = c.undo.find(gone->id.name + 2);
    if (r) {
      r->want_post = false;
    }
    BKE_id_delete(c.bmain, gone);
  }
  else if (gone) {
    /* Still used elsewhere: it was not deleted, nothing to restore. */
    c.undo.recs.erase(
        std::remove_if(c.undo.recs.begin(),
                       c.undo.recs.end(),
                       [&](const Rec &r) { return r.name == gone->id.name + 2; }),
        c.undo.recs.end());
  }
  return op_finish(C, op, c, true);
}

static float blend_channel(const int mode, const float cb, const float cs)
{
  switch (mode) {
    case IMB_BLEND_ADD:
      return std::min(1.0f, cb + cs);
    case IMB_BLEND_SUB:
      return std::max(0.0f, cb - cs);
    case IMB_BLEND_MUL:
      return cb * cs;
    case IMB_BLEND_LIGHTEN:
      return std::max(cb, cs);
    case IMB_BLEND_DARKEN:
      return std::min(cb, cs);
    case IMB_BLEND_SCREEN:
      return cb + cs - cb * cs;
    case IMB_BLEND_OVERLAY:
      return (cb <= 0.5f) ? 2.0f * cb * cs : (cs + (2.0f * cb - 1.0f) - cs * (2.0f * cb - 1.0f));
    case IMB_BLEND_HARDLIGHT:
      return (cs <= 0.5f) ? 2.0f * cb * cs : (cb + (2.0f * cs - 1.0f) - cb * (2.0f * cs - 1.0f));
    case IMB_BLEND_DIFFERENCE:
      return std::abs(cb - cs);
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

/** Same arithmetic as #flatten, for exactly two layers, written into the buffer of the first. */
static void composite_two(ImBuf *low,
                          const float op_low,
                          const int mode_low,
                          const ImBuf *top,
                          const float op_top,
                          const int mode_top)
{
  const bool is_float = low->float_data() != nullptr;
  const int width = low->x;
  const ImBuf *srcs_ib[2] = {low, top};
  const float ops[2] = {op_low, op_top};
  const int modes[2] = {mode_low, mode_top};
  uchar *dst_b = is_float ? nullptr : low->byte_data_for_write();
  float *dst_f = is_float ? low->float_data_for_write() : nullptr;
  threading::parallel_for(IndexRange(low->y), 4, [&](IndexRange yr) {
    Array<float> acc(size_t(width) * 4);
    for (const int y : yr) {
      std::fill(acc.begin(), acc.end(), 0.0f);
      const size_t off = size_t(y) * width * 4;
      for (int k = 0; k < 2; k++) {
        const float op = ops[k];
        const bool mix = mode_is_mix(modes[k]);
        const uchar *sb = is_float ? nullptr : srcs_ib[k]->byte_data() + off;
        const float *sf = is_float ? srcs_ib[k]->float_data() + off : nullptr;
        for (int i = 0; i < width; i++) {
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
          float *p = &acc[size_t(i) * 4];
          const float ab = p[3];
          if (mix || ab <= 0.0f) {
            for (int c = 0; c < 3; c++) {
              p[c] = ps[c] + (1.0f - as) * p[c];
            }
          }
          else {
            const float invb = 1.0f / ab;
            for (int c = 0; c < 3; c++) {
              const float cb = math::clamp(p[c] * invb, 0.0f, 1.0f);
              const float B = blend_channel(modes[k], cb, math::clamp(cs[c], 0.0f, 1.0f));
              p[c] = (1.0f - as) * p[c] + (1.0f - ab) * ps[c] + as * ab * B;
            }
          }
          p[3] = as + ab - as * ab;
        }
      }
      if (is_float) {
        memcpy(dst_f + off, acc.data(), size_t(width) * 4 * sizeof(float));
      }
      else {
        for (int i = 0; i < width; i++) {
          const float *p = &acc[size_t(i) * 4];
          uchar *d = dst_b + off + size_t(i) * 4;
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
}

static wmOperatorStatus layer_merge_down_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  if (i <= 0) {
    BKE_report(op->reports, RPT_ERROR, "Nothing below");
    return OPERATOR_CANCELLED;
  }
  Entry &top = c.st.e[i];
  Entry &low = c.st.e[i - 1];
  if (low.locked) {
    BKE_report(op->reports, RPT_ERROR, "Layer below is locked");
    return OPERATOR_CANCELLED;
  }
  if (!top.visible || top.reference || !low.visible || low.reference || !top.image || !low.image) {
    BKE_report(op->reports, RPT_ERROR, "Merge needs two visible, non-reference layers");
    return OPERATOR_CANCELLED;
  }
  if (low.has_transform() || top.has_transform()) {
    BKE_report(op->reports, RPT_ERROR, "Layer is moved, scaled or rotated: merge would lose the placement");
    return OPERATOR_CANCELLED;
  }
  if (low.image == top.image || low.image == c.flat || top.image == c.flat) {
    BKE_report(op->reports, RPT_ERROR, "Layers share an image");
    return OPERATOR_CANCELLED;
  }
  if (!mode_is_mix(low.blend) || !mode_is_mix(top.blend)) {
    for (int k = 0; k < i - 1; k++) {
      if (c.st.e[k].visible && !c.st.e[k].reference && c.st.e[k].image) {
        BKE_report(op->reports,
                   RPT_ERROR,
                   "Blend mode is not Mix and visible layers exist below: merging would change "
                   "the picture");
        return OPERATOR_CANCELLED;
      }
    }
  }
  if (!layer_compatible(c.flat, low.image) || !layer_compatible(c.flat, top.image)) {
    BKE_report(op->reports, RPT_ERROR, "Layers differ in size or type from the image");
    return OPERATOR_CANCELLED;
  }
  c.undo.add_modified(low.image);
  Image *gone = top.image;
  ImBuf *lb = BKE_image_acquire_ibuf(low.image, nullptr, nullptr);
  ImBuf *tb = BKE_image_acquire_ibuf(top.image, nullptr, nullptr);
  composite_two(lb, low.opacity, low.blend, tb, top.opacity, top.blend);
  IMB_partial_update_mark_full(lb);
  IMB_mark_dirty(lb);
  BKE_image_release_ibuf(top.image, tb, nullptr);
  BKE_image_release_ibuf(low.image, lb, nullptr);
  low.opacity = 1.0f;
  low.blend = 0;
  if (gone) {
    c.undo.add_modified(gone); /* its pixels go to the undo step before it is freed */
  }
  c.st.e.erase(c.st.e.begin() + i);
  c.st.active = i - 1;
  stack_write_full(c.flat, c.st);
  if (gone && gone->id.us == 0) {
    Rec *r = c.undo.find(gone->id.name + 2);
    if (r) {
      r->want_post = false;
    }
    BKE_id_delete(c.bmain, gone);
  }
  else if (gone) {
    c.undo.recs.erase(
        std::remove_if(c.undo.recs.begin(),
                       c.undo.recs.end(),
                       [&](const Rec &r) { return r.name == gone->id.name + 2; }),
        c.undo.recs.end());
  }
  return op_finish(C, op, c, true);
}

static wmOperatorStatus layer_move_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  const int j = i + (RNA_int_get(op->ptr, "direction") < 0 ? -1 : 1);
  if (j < 0 || j >= int(c.st.e.size())) {
    return OPERATOR_CANCELLED;
  }
  std::swap(c.st.e[i], c.st.e[j]);
  int act = c.st.active;
  act = (act == i) ? j : (act == j) ? i : act;
  c.st.active = act;
  /* Property-only change: a layer-op step without pixel records (the memfile step it requests is
   * the user visible one). Pushed here, not through OPTYPE_UNDO, so Python callers get it too. */
  return op_finish(C, op, c, true);
}

static wmOperatorStatus layer_set_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  Entry &e = c.st.e[i];
  if (RNA_struct_property_is_set(op->ptr, "opacity")) {
    e.opacity = math::clamp(RNA_float_get(op->ptr, "opacity"), 0.0f, 1.0f);
  }
  if (RNA_struct_property_is_set(op->ptr, "blend")) {
    e.blend = RNA_int_get(op->ptr, "blend");
  }
  if (RNA_struct_property_is_set(op->ptr, "visible")) {
    e.visible = RNA_boolean_get(op->ptr, "visible");
  }
  if (RNA_struct_property_is_set(op->ptr, "locked")) {
    e.locked = RNA_boolean_get(op->ptr, "locked");
  }
  if (RNA_struct_property_is_set(op->ptr, "reference")) {
    e.reference = RNA_boolean_get(op->ptr, "reference");
  }
  if (RNA_struct_property_is_set(op->ptr, "name")) {
    char nm[64];
    RNA_string_get(op->ptr, "name", nm);
    e.name = nm;
  }
  if (RNA_struct_property_is_set(op->ptr, "offset_x")) {
    e.offset_x = RNA_float_get(op->ptr, "offset_x");
  }
  if (RNA_struct_property_is_set(op->ptr, "offset_y")) {
    e.offset_y = RNA_float_get(op->ptr, "offset_y");
  }
  if (RNA_struct_property_is_set(op->ptr, "scale")) {
    e.scale = RNA_float_get(op->ptr, "scale");
  }
  if (RNA_struct_property_is_set(op->ptr, "rotation")) {
    e.rotation = RNA_float_get(op->ptr, "rotation");
  }
  if (RNA_struct_property_is_set(op->ptr, "make_active") && RNA_boolean_get(op->ptr, "make_active"))
  {
    c.st.active = i;
  }
  return op_finish(C, op, c, true);
}

static wmOperatorStatus make_layered_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, false)) {
    return OPERATOR_CANCELLED;
  }
  if (c.flat->source == IMA_SRC_TILED) {
    BKE_report(op->reports, RPT_ERROR, "UDIM images are not supported");
    return OPERATOR_CANCELLED;
  }
  ImBuf *fb = BKE_image_acquire_ibuf(c.flat, nullptr, nullptr);
  const bool has_pixels = fb && fb->channels == 4 && (fb->float_data() || fb->byte_data());
  BKE_image_release_ibuf(c.flat, fb, nullptr);
  if (!has_pixels) {
    BKE_report(op->reports, RPT_ERROR, "Image has no pixels");
    return OPERATOR_CANCELLED;
  }
  /* The flat keeps its picture, but undoing this step must give the original picture back even
   * when the flat was re-flattened from layers in between. */
  c.undo.add_modified(c.flat);
  Image *im = new_layer_image(c.bmain, c.flat, "Background");
  const char *err = nullptr;
  if (im == nullptr || !copy_pixels(im, c.flat, false, &err)) {
    if (im) {
      BKE_id_delete(c.bmain, im);
    }
    BKE_report(op->reports, RPT_ERROR, err ? err : "Cannot create layer image");
    return OPERATOR_CANCELLED;
  }
  c.undo.add_created(im);
  id_fake_user_set(&c.flat->id); /* the flat must be saved, see FORMAT.md */
  Entry e;
  e.image = im;
  e.name = "Background";
  c.st.e.push_back(e);
  c.st.active = 0;
  return op_finish(C, op, c, true);
}

/** Pack every layer image and the flat so a saved file keeps generated pixels (not undoable). */
static wmOperatorStatus layers_pack_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  int n = 0;
  /* the flat is refreshed before it is packed. */
  if (is_out_of_date(c.flat)) {
    flatten(c.flat, nullptr);
  }
  for (const Entry &e : c.st.e) {
    if (e.image) {
      n += BKE_image_memorypack(e.image) ? 1 : 0;
    }
  }
  n += BKE_image_memorypack(c.flat) ? 1 : 0;
  UNUSED_VARS(C, n);
  return OPERATOR_FINISHED;
}

/** Test helper and Flatten command: refresh the flat pictures that are out of date. With
 * `check_only` nothing is changed and the result says whether any flat is out of date:
 * FINISHED = at least one is, CANCELLED = all are up to date. */
static wmOperatorStatus layers_refresh_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  if (RNA_boolean_get(op->ptr, "check_only")) {
    for (Image &flat : bmain->images) {
      if (flat.id.properties && is_out_of_date(&flat)) {
        return OPERATOR_FINISHED;
      }
    }
    return OPERATOR_CANCELLED;
  }
  if (RNA_boolean_get(op->ptr, "force")) {
    char name[MAX_ID_NAME];
    RNA_string_get(op->ptr, "image", name);
    Image *flat = name[0] ? find_image(bmain, name) : nullptr;
    if (flat) {
      mark_out_of_date(flat);
    }
  }
  const int n = reflatten_all(bmain);
  if (n > 0) {
    WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, nullptr);
  }
  return OPERATOR_FINISHED;
}

/* lazy refresh. A modal operator with a timer, started by
 * #request_lazy_refresh, that refreshes the out of date flats once nothing was changed for a
 * short while and then ends. Nothing runs while the user keeps changing things. */
static constexpr double LAZY_REFRESH_DELAY = 0.35;

struct LazyState {
  double last_change = 0.0;
  double last_tick = 0.0;
  bool running = false;
};
static LazyState g_lazy;

static wmOperatorStatus lazy_refresh_invoke(bContext *C, wmOperator *op, const wmEvent * /*event*/)
{
  wmWindowManager *wm = CTX_wm_manager(C);
  wmWindow *win = CTX_wm_window(C);
  if (win == nullptr && wm) {
    win = wm->windows.first();
  }
  if (wm == nullptr || win == nullptr) {
    return OPERATOR_CANCELLED;
  }
  op->customdata = WM_event_timer_add(wm, win, TIMER, 0.1);
  g_lazy.running = true;
  g_lazy.last_tick = BLI_time_now_seconds();
  WM_event_add_modal_handler(C, op);
  return OPERATOR_RUNNING_MODAL;
}

static void lazy_refresh_end(bContext *C, wmOperator *op)
{
  wmTimer *timer = static_cast<wmTimer *>(op->customdata);
  if (timer) {
    WM_event_timer_remove(CTX_wm_manager(C), timer->win, timer);
    op->customdata = nullptr;
  }
  g_lazy.running = false;
}

static wmOperatorStatus lazy_refresh_modal(bContext *C, wmOperator *op, const wmEvent *event)
{
  if (event->type != TIMER || event->customdata != op->customdata) {
    return OPERATOR_PASS_THROUGH;
  }
  const double now = BLI_time_now_seconds();
  g_lazy.last_tick = now;
  if (now - g_lazy.last_change < LAZY_REFRESH_DELAY) {
    return OPERATOR_RUNNING_MODAL | OPERATOR_PASS_THROUGH;
  }
  if (reflatten_all(CTX_data_main(C)) > 0) {
    WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, nullptr);
  }
  lazy_refresh_end(C, op);
  return OPERATOR_FINISHED;
}

static void lazy_refresh_cancel(bContext *C, wmOperator *op)
{
  lazy_refresh_end(C, op);
}

/** Test helper: write the undo stack (index, type, skip, active, name) to BFA_LAYERS_LOG. */
static wmOperatorStatus undo_dump_exec(bContext * /*C*/, wmOperator *op)
{
  const char *path = getenv("BFA_LAYERS_LOG");
  UndoStack *ustack = ED_undo_stack_get();
  if (path == nullptr || ustack == nullptr) {
    return OPERATOR_CANCELLED;
  }
  FILE *f = fopen(path, "a");
  if (f == nullptr) {
    return OPERATOR_CANCELLED;
  }
  char tag[64];
  RNA_string_get(op->ptr, "tag", tag);
  fprintf(f, "UNDODUMP %s\n", tag);
  int i = 0;
  for (UndoStep &us : ustack->steps) {
    fprintf(f,
            "UNDOSTEP %d %s skip=%d active=%d bytes=%zu name=%s\n",
            i++,
            us.type->identifier,
            int(us.skip),
            int(&us == ustack->step_active),
            us.data_size,
            us.name);
  }
  fclose(f);
  return OPERATOR_FINISHED;
}

}  // namespace blender::ed::image_layers

namespace blender {

#define BFA_LAYER_OT(fn, ident, label, desc, exec_fn, undo_flag) \
  static void fn(wmOperatorType *ot) \
  { \
    ot->name = label; \
    ot->idname = ident; \
    ot->description = desc; \
    ot->exec = exec_fn; \
    ot->flag = OPTYPE_REGISTER | undo_flag; \
    ed::image_layers::def_image_prop(ot); \
  }

BFA_LAYER_OT(OT_layer_new,
             "IMAGE_OT_bfa_layer_new",
             "New Paint Layer",
             "Spike: new transparent layer above the active one",
             ed::image_layers::layer_new_exec,
             0)
BFA_LAYER_OT(OT_layer_new_from_image,
             "IMAGE_OT_bfa_layer_new_from_image",
             "Add Image as Layer",
             "New layer with the pixels of an image or image file, resampled to the canvas size",
             ed::image_layers::layer_new_from_image_exec,
             0)
BFA_LAYER_OT(OT_layer_duplicate,
             "IMAGE_OT_bfa_layer_duplicate",
             "Duplicate Paint Layer",
             "Spike: duplicate a layer",
             ed::image_layers::layer_duplicate_exec,
             0)
BFA_LAYER_OT(OT_layer_delete,
             "IMAGE_OT_bfa_layer_delete",
             "Delete Paint Layer",
             "Spike: delete a layer",
             ed::image_layers::layer_delete_exec,
             0)
BFA_LAYER_OT(OT_layer_merge_down,
             "IMAGE_OT_bfa_layer_merge_down",
             "Merge Paint Layer Down",
             "Spike: merge a layer into the one below",
             ed::image_layers::layer_merge_down_exec,
             0)
BFA_LAYER_OT(OT_layer_move,
             "IMAGE_OT_bfa_layer_move",
             "Move Paint Layer",
             "Spike: move a layer up or down",
             ed::image_layers::layer_move_exec,
             0)
BFA_LAYER_OT(OT_layer_set,
             "IMAGE_OT_bfa_layer_set",
             "Set Paint Layer",
             "Spike: change opacity, blend, visibility, lock or reference of a layer",
             ed::image_layers::layer_set_exec,
             0)
BFA_LAYER_OT(OT_make_layered,
             "IMAGE_OT_bfa_make_layered",
             "Make Image Layered",
             "Spike: turn a plain image into a layer stack with the picture as layer 0",
             ed::image_layers::make_layered_exec,
             0)
BFA_LAYER_OT(OT_undo_dump,
             "IMAGE_OT_bfa_undo_dump",
             "Dump Undo Stack",
             "Spike test helper: write the undo stack to the log file",
             ed::image_layers::undo_dump_exec,
             0)
BFA_LAYER_OT(OT_layers_pack,
             "IMAGE_OT_bfa_layers_pack",
             "Pack Paint Layers",
             "Spike: pack all layer images and the flat (before saving)",
             ed::image_layers::layers_pack_exec,
             0)

void ed::image_layers::request_lazy_refresh(bContext *C)
{
  const double now = BLI_time_now_seconds();
  g_lazy.last_change = now;
  if (C == nullptr || eager_mode() || CTX_wm_manager(C) == nullptr) {
    return;
  }
  if (g_lazy.running && now - g_lazy.last_tick < 1.0) {
    return;
  }
  if (G.background || CTX_wm_window(C) == nullptr) {
    /* No window to run the timer in (background mode, or called from a script before the window
     * exists): the refresh then happens before save, render, pack, or on the next request. */
    return;
  }
  WM_operator_name_call(
      C, "IMAGE_OT_bfa_layers_lazy_refresh", wm::OpCallContext::InvokeDefault, nullptr, nullptr);
}

void ed::image_layers::after_memfile_undo(bContext *C, Main *bmain)
{
  if (eager_mode()) {
    reflatten_all(bmain);
    return;
  }
  for (Image &flat : bmain->images) {
    if (flat.id.properties && is_out_of_date(&flat)) {
      request_lazy_refresh(C);
      return;
    }
  }
}

static bCallbackFuncStore g_cb_save_pre = {};
static bCallbackFuncStore g_cb_render_init = {};
static bCallbackFuncStore g_cb_load_post = {};

void ed::image_layers::register_refresh_callbacks()
{
  /* refresh the out of date flats before the file is written and before a
   * render starts (the render reads the flat as a texture), and trust the flats of a loaded file. */
  g_cb_save_pre.func = [](Main *bmain, PointerRNA **, int, void *) { reflatten_all(bmain); };
  /* The Main passed to RENDER_INIT is the previous render's (null on the first one): use the global. */
  g_cb_render_init.func = [](Main *, PointerRNA **, int, void *) { reflatten_all(G_MAIN); };
  g_cb_load_post.func = [](Main *bmain, PointerRNA **, int, void *) { adopt_loaded_flats(bmain); };
  BKE_callback_add(&g_cb_save_pre, BKE_CB_EVT_SAVE_PRE);
  BKE_callback_add(&g_cb_render_init, BKE_CB_EVT_RENDER_INIT);
  BKE_callback_add(&g_cb_load_post, BKE_CB_EVT_LOAD_POST);
}

void ed::image_layers::layer_ops_register()
{
  register_refresh_callbacks();
  {
    WM_operatortype_append([](wmOperatorType *ot) {
      ot->name = "Refresh Paint Layers Picture";
      ot->idname = "IMAGE_OT_bfa_layers_refresh";
      ot->description =
          "Re-blend the stored picture of every layered image whose layers changed since";
      ot->exec = ed::image_layers::layers_refresh_exec;
      ot->flag = 0;
      RNA_def_boolean(ot->srna, "check_only", false, "Check Only", "Test helper: FINISHED when any picture is out of date, CANCELLED when none is");
      RNA_def_boolean(ot->srna, "force", false, "Force", "Mark the named image out of date first");
      RNA_def_string(ot->srna, "image", nullptr, MAX_ID_NAME, "Image", "Name of the flat image for force");
    });
    WM_operatortype_append([](wmOperatorType *ot) {
      ot->name = "Lazy Refresh Paint Layers Picture";
      ot->idname = "IMAGE_OT_bfa_layers_lazy_refresh";
      ot->description = "Refresh the stored picture shortly after the last change";
      ot->invoke = ed::image_layers::lazy_refresh_invoke;
      ot->modal = ed::image_layers::lazy_refresh_modal;
      ot->cancel = ed::image_layers::lazy_refresh_cancel;
      ot->flag = 0;
    });
  }
  wmOperatorType *ot;
  auto add = [&](void (*fn)(wmOperatorType *), const char *idname, bool index) {
    WM_operatortype_append(fn);
    ot = WM_operatortype_find(idname, false);
    if (index) {
      def_index_prop(ot);
    }
    return ot;
  };
  add(OT_layer_new, "IMAGE_OT_bfa_layer_new", false);
  ot = add(OT_layer_new_from_image, "IMAGE_OT_bfa_layer_new_from_image", false);
  RNA_def_string(ot->srna, "source", nullptr, MAX_ID_NAME, "Source", "Name of the image to copy");
  RNA_def_string_file_path(ot->srna, "filepath", nullptr, FILE_MAX, "File Path", "Image file to load as the layer (used when no source is given)");
  add(OT_layer_duplicate, "IMAGE_OT_bfa_layer_duplicate", true);
  add(OT_layer_delete, "IMAGE_OT_bfa_layer_delete", true);
  add(OT_layer_merge_down, "IMAGE_OT_bfa_layer_merge_down", true);
  ot = add(OT_layer_move, "IMAGE_OT_bfa_layer_move", true);
  RNA_def_int(ot->srna, "direction", 1, -1, 1, "Direction", "-1 down, 1 up", -1, 1);
  ot = add(OT_layer_set, "IMAGE_OT_bfa_layer_set", true);
  RNA_def_float(ot->srna, "opacity", 1.0f, 0.0f, 1.0f, "Opacity", "", 0.0f, 1.0f);
  RNA_def_int(ot->srna, "blend", 0, 0, 40, "Blend", "IMB_BlendMode value", 0, 40);
  RNA_def_boolean(ot->srna, "visible", true, "Visible", "");
  RNA_def_boolean(ot->srna, "locked", false, "Locked", "");
  RNA_def_boolean(ot->srna, "reference", false, "Reference", "");
  RNA_def_string(ot->srna, "name", nullptr, 64, "Name", "");
  RNA_def_boolean(ot->srna, "make_active", false, "Make Active", "");
  RNA_def_float(ot->srna, "offset_x", 0.0f, -1e6f, 1e6f, "Offset X", "Pixels", -1e4f, 1e4f);
  RNA_def_float(ot->srna, "offset_y", 0.0f, -1e6f, 1e6f, "Offset Y", "Pixels", -1e4f, 1e4f);
  RNA_def_float(ot->srna, "scale", 1.0f, 1e-3f, 1e3f, "Scale", "About the layer centre", 0.01f, 10.0f);
  RNA_def_float(ot->srna, "rotation", 0.0f, -1e3f, 1e3f, "Rotation", "Radians, counter-clockwise", -6.3f, 6.3f);
  add(OT_make_layered, "IMAGE_OT_bfa_make_layered", false);
  add(OT_layers_pack, "IMAGE_OT_bfa_layers_pack", false);
  ot = add(OT_undo_dump, "IMAGE_OT_bfa_undo_dump", false);
  RNA_def_string(ot->srna, "tag", nullptr, 64, "Tag", "");
}

}  // namespace blender
