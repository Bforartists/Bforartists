/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spimage
 *
 * BFA - paint layers: the layer operators of the Layers panel (`image.bfa_make_layered`,
 * `bfa_layer_new`, `_new_from_image`, `_duplicate`, `_delete`, `_merge_down`, `_move`, `_set`,
 * `bfa_layers_pack`), the layer transform operators (`bfa_layer_transform_apply`, `_clear`,
 * `bfa_layer_fit`, `bfa_layer_flip`, section "Layer transform operators"; the cage gizmo that edits
 * the same values is in image_bfa_layer_gizmo.cc), their undo step type, and the refresh machinery
 * (refresh/lazy refresh operators, save/render/load callbacks).
 *
 * Data model: FORMAT.md in `_misc/spikes/paint-01-image-layers/`; the stack is read and written
 * through #stack_read / #stack_write (image_bfa_layers.cc), the native reader and writer. Python
 * writes the group in two places (the Layers add-on while an opacity slider is dragged, and its
 * OpenRaster import); the reader accepts what they write. Layer images
 * are named `.<flat name>.<layer name>`; the layer's display name is only the `name` key.
 * Operators carry no OPTYPE_UNDO: each pushes its own undo step (below). Every layer operator
 * refuses to run while another undo step is being built (a brush stroke or other modal tool):
 * starting a second step would replace the running one. References and undo: every operator here
 * creates or deletes layer images only inside its own undo step (layer-op step + memfile step),
 * and the memfile step stores the datablocks together with everything that references them, so an
 * undo that removes a layer image or a flat restores the referencing data from the same state. The
 * one way to get a dangling pointer is to change a reference (a camera background, a material or
 * compositor node using the flat) from a script WITHOUT an undo step and then undo past the
 * creation of the flat: the memfile read then reuses the unchanged referencing datablock. The
 * add-on operators that link a flat (camera background, planes, compositor) all carry OPTYPE_UNDO;
 * a script that links by hand has to push an undo step too. Known limits: snapshots are keyed by
 * datablock NAME (a layer image renamed outside the panel is not restored), full-layer copies for
 * dense layers, a layer operation in sculpt mode may lose pixels, mixed byte/float images are
 * refused.
 *
 * Design ("B+"): a layer operation is ONE user visible undo step made of two stack entries:
 *
 *   [layer-op step (skip=true, pixels)] [memfile step (visible, IDs + the `bfa_paint` properties)]
 *
 * The layer-op step stores sparse (256x256 tile, all-zero tiles omitted, unchanged tiles shared)
 * pixel snapshots of every layer image the operation created, deleted or rewrote. The memfile step
 * (requested through #UndoStep::use_memfile_step, the same way sculpt dyntopo does) restores the
 * datablocks and the stack description. Image buffers of datablocks that the memfile read
 * re-creates or regenerates are wrong (black / generated colour), so decoding the layer-op step
 * only QUEUES the pixels, and #after_memfile_decode applies them after the memfile decode, when
 * the datablocks exist. Layer images are created and freed freely inside the operators.
 */

#include "BLI_array.hh"
#include "BLI_listbase.hh"
#include "BLI_math_base.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_rect.hh"
#include "BLI_string.hh"
#include "BLI_task.hh"
#include "BLI_utildefines.hh"
#include "BLI_vector.hh"

#include "MEM_guardedalloc.h"

#include "BKE_callbacks.hh"
#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_idprop.hh"
#include "BKE_image.hh"
#include "BKE_lib_id.hh"
#include "BKE_main.hh"
#include "BKE_paint.hh"
#include "BKE_report.hh"
#include "BKE_undo_system.hh"
#include "BLI_path_utils.hh"
#include "BLI_time.hh"

#include "DNA_ID.h"
#include "DNA_image_types.h"
#include "DNA_brush_types.h"
#include "DNA_scene_types.h"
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
#include "RNA_prototypes.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_screen.hh"

#include "UI_interface_layout.hh"
#include "UI_view2d.hh"
#include "UI_resources.hh"

#include "image_bfa_layer_ops.hh"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <set>
#include <string>
#include <vector>

namespace blender::ed::image_layers {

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

/** Write the snapshot into the image buffer (acquires the buffer, which regenerates it if needed).
 */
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

/** The stack description of a flat image for the Edit Mode undo: the parsed stack plus the NAMES of the layer images
 * (an undo that goes through a memfile step gives every datablock a new address, so pointers are not kept; the images are
 * found again by name when the description is restored). Holds no user of any image. */
struct LayerDesc {
  Stack stack;
  std::vector<std::string> image_names;
};

static std::shared_ptr<LayerDesc> desc_copy(const Image *flat)
{
  auto d = std::make_shared<LayerDesc>();
  if (!stack_read(flat, d->stack)) {
    return nullptr;
  }
  for (Layer &l : d->stack.layers) {
    d->image_names.push_back(l.image ? std::string(l.image->id.name + 2) : std::string());
    l.src = nullptr;
    l.image = nullptr;
  }
  return d;
}

struct Impl {
  std::vector<Rec> recs;
  size_t bytes = 0;
  /* BFA - paint layers: description mode. While an object is in Edit Mode (or another non-object mode) the
   * step cannot rely on the memfile step that follows it: landing on a memfile step by undo or redo drops
   * the object out of Edit Mode. The step then keeps the stack description (the `bfa_paint` group) of the
   * flat before and after, and restores it itself. Only for operations that rewrite existing images in
   * place (no image created or freed: that needs the memfile). */
  std::string desc_flat;
  std::shared_ptr<LayerDesc> desc_before, desc_after;
  bool desc_mode = false;
  /* BFA - end */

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
  /** Image the operation created: only the "after" state is kept (taken when the step is pushed).
   */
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
/** True while a Move / Rotate / Scale of the active layer runs (see layer_transform_running_set). */
static bool g_transform_running = false;
/** A layer step was started by #layer_transform_undo_begin and not pushed yet (see there). */
static bool g_open_step = false;

struct Pending {
  std::string name;
  std::shared_ptr<const Snap> snap;
  /** Queued by an undo: an image that does not exist then was created by the undone step (or by a
   * script before it), there is nothing to restore and nothing to report. */
  bool from_undo = false;
};
static std::vector<Pending> g_pending;

/* Undo type contract: #step_encode_init allocates the recording (#Impl, filled by the operator
 * while it runs), #step_encode (called by BKE_undosys_step_push) takes the "after" snapshots of
 * the images the operation created or rewrote and publishes the byte size, #step_decode only
 * QUEUES the snapshot of the target state (undo: "before", redo: "after") into #g_pending,
 * #step_free drops the recording. The queue is applied by #after_memfile_decode. */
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
  if (impl.desc_mode) {
    Image *flat = reinterpret_cast<Image *>(
        BKE_libblock_find_name(bmain, ID_IM, impl.desc_flat.c_str()));
    impl.desc_after = flat ? desc_copy(flat) : nullptr;
    if (impl.desc_before && impl.desc_after) {
      /* No memfile step: this step restores the description and the pixels itself (see #step_decode). */
      us->step.use_memfile_step = false;
      us->step.is_applied = true;
      g_open_step = false;
      return true;
    }
    impl.desc_mode = false;
  }
  g_open_step = false;
  /* The visible undo state is a memfile step pushed right after this one (datablocks + stack
   * description). This step is marked `skip` by the undo system. */
  us->step.use_memfile_step = true;
  us->step.is_applied = true;
  return true;
}

static void layer_ops_after_memfile_decode(Main *bmain);

static void step_decode(
    bContext *C, Main *bmain, UndoStep *us_p, const eUndoStepDir dir, bool /*is_final*/)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  if (us->impl->desc_mode) {
    /* Description mode: put the stack description of the target state back, then the pixels. */
    Image *flat = reinterpret_cast<Image *>(
        BKE_libblock_find_name(bmain, ID_IM, us->impl->desc_flat.c_str()));
    const std::shared_ptr<LayerDesc> &desc = (dir == STEP_UNDO) ? us->impl->desc_before :
                                                                  us->impl->desc_after;
    if (flat && desc) {
      Stack st = desc->stack;
      for (size_t i = 0; i < st.layers.size() && i < desc->image_names.size(); i++) {
        st.layers[i].image = desc->image_names[i].empty() ?
                                 nullptr :
                                 reinterpret_cast<Image *>(BKE_libblock_find_name(
                                     bmain, ID_IM, desc->image_names[i].c_str()));
        st.layers[i].src = nullptr;
      }
      stack_write(flat, st);
    }
    for (const Rec &r : us->impl->recs) {
      const std::shared_ptr<Snap> &sn = (dir == STEP_UNDO) ? r.pre : r.post;
      if (sn) {
        g_pending.push_back({r.name, sn, dir == STEP_UNDO});
      }
    }
    layer_ops_after_memfile_decode(bmain);
    if (flat) {
      mark_out_of_date(flat);
      DEG_id_tag_update(&flat->id, 0);
      WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, flat);
    }
    return;
  }
  /* Only queue: the datablocks of this state are put in place by the memfile step decoded next. */
  for (const Rec &r : us->impl->recs) {
    const std::shared_ptr<Snap> &s = (dir == STEP_UNDO) ? r.pre : r.post;
    if (s) {
      g_pending.push_back({r.name, s, dir == STEP_UNDO});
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

/** An object is in Edit Mode (or another non-object mode): see #Impl::desc_mode. */
static bool non_object_mode(const bContext *C)
{
  const Object *ob = CTX_data_active_object(C);
  return ob != nullptr && ob->mode != OB_MODE_OBJECT;
}

/** Operations that only rewrite images in place can be undone without the memfile step. */
static void impl_pick_desc_mode(const bContext *C, Impl &impl)
{
  impl.desc_mode = false;
  if (!impl.desc_before || impl.desc_flat.empty() || !non_object_mode(C)) {
    return;
  }
  for (const Rec &r : impl.recs) {
    if (!r.pre || !r.want_post) {
      return;
    }
  }
  impl.desc_mode = true;
}

/** Push the layer step. In description mode (Edit Mode, see #Impl::desc_mode) the step has no memfile step:
 * it is marked `skip` (a user never lands on it) and, with \a follow_with_context_step, followed by a step of
 * the undo type the context picks (the edit mesh step), which is the visible state. A step of the layer type
 * between two edit mesh steps would otherwise break the chain the edit mesh undo relies on. Without it the
 * caller is an operator whose generic undo push comes next and makes that step. */
static size_t push_step_ex(bContext *C, const char *name, Impl &impl, const bool follow_with_context_step)
{
  UndoStack *ustack = ED_undo_stack_get();
  if (ustack == nullptr || g_layer_undo_type == nullptr || ustack->step_init != nullptr) {
    return 0;
  }
  impl_pick_desc_mode(C, impl);
  UndoStep *us = BKE_undosys_step_push_init_with_type(ustack, C, name, g_layer_undo_type);
  LayerOpStep *ls = reinterpret_cast<LayerOpStep *>(us);
  *ls->impl = std::move(impl);
  BKE_undosys_step_push(ustack, C, name, UndoEncodeHints::None);
  UndoStep *ours = ustack->step_active;
  if (ours && ours->type == g_layer_undo_type && !ours->use_memfile_step &&
      reinterpret_cast<LayerOpStep *>(ours)->impl->desc_mode)
  {
    ours->skip = true;
    if (follow_with_context_step) {
      BKE_undosys_step_push_with_type(
          ustack, C, name, UndoEncodeHints::None, BKE_undosys_type_from_context(C));
    }
    BKE_undosys_stack_limit_steps_and_memory_defaults(ustack);
    WM_file_tag_modified();
    return ours->data_size;
  }
  BKE_undosys_stack_limit_steps_and_memory_defaults(ustack);
  WM_file_tag_modified();
  UndoStep *prev = ustack->step_active ? ustack->step_active->prev : nullptr;
  return (prev && prev->type == g_layer_undo_type) ? prev->data_size : 0;
}

/** Push the layer-op step (+ the memfile step it requests, or in Edit Mode the context step). Returns the step's data size. */
static size_t push_step(bContext *C, const char *name, Impl &impl)
{
  return push_step_ex(C, name, impl, true);
}

/* Applies the queued pixels of the layer operation step that this memfile step belongs to, then
 * marks the layered flats out of date when pixels were put back (the stack signature cannot tell).
 * Changed parameters or a regenerated buffer are found by #is_out_of_date in #after_memfile_undo.
 */
static void layer_ops_after_memfile_decode(Main *bmain)
{
  if (bmain == nullptr) {
    return;
  }
  const bool applied_pixels = !g_pending.empty();
  for (const Pending &p : g_pending) {
    Image *im = reinterpret_cast<Image *>(BKE_libblock_find_name(bmain, ID_IM, p.name.c_str()));
    if (im && p.snap) {
      if (!image_apply_snap(im, *p.snap)) {
        fprintf(stderr, "BFA layer undo: could not apply snapshot to '%s'\n", p.name.c_str());
      }
    }
    else if (im == nullptr && p.snap && !p.from_undo) {
      /* The snapshots are keyed by datablock name (known weakness). A layer image renamed from
       * outside the panel (Outliner, Python) cannot be found. */
      fprintf(stderr,
              "BFA layer undo: no image named '%s' (renamed since the step was recorded?), its "
              "pixels are not restored\n",
              p.name.c_str());
    }
  }
  g_pending.clear();
  /* An Image the memfile read created gets `recalc = ID_RECALC_ALL`, and only an evaluated
   * depsgraph clears it. Layer images are in no depsgraph, so the SOURCE bit would stay and make
   * the NEXT memfile read drop the pixel buffer (blo_cache_storage_entry_restore_in_new). Clear
   * it. */
  for (Image &flat : bmain->images) {
    Stack st;
    if (flat.id.properties == nullptr || !stack_read(&flat, st)) {
      continue;
    }
    flat.id.recalc &= ~ID_RECALC_SOURCE;
    for (const Layer &e : st.layers) {
      if (e.image) {
        e.image->id.recalc &= ~ID_RECALC_SOURCE;
      }
    }
  }
  /* The flats are only marked out of date (refreshed lazily): re-blending every layered image
   * after every undo would make an ordinary undo cost a full flatten per image. */
  if (applied_pixels) {
    for (Image &flat : bmain->images) {
      if (flat.id.properties != nullptr && is_layered(&flat)) {
        mark_out_of_date(&flat);
        DEG_id_tag_update(&flat.id, 0);
      }
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Helpers
 * \{ */

struct OpCtx {
  Main *bmain = nullptr;
  Image *flat = nullptr;
  Stack st;
  Impl undo;
};

static bool apply_core(ReportList *reports, OpCtx &c, const int i);

static Image *find_image(Main *bmain, const char *name)
{
  return reinterpret_cast<Image *>(BKE_libblock_find_name(bmain, ID_IM, name));
}

/** True while an undo step is being built (a brush stroke or other modal tool is running). */
static bool undo_step_running()
{
  UndoStack *ustack = ED_undo_stack_get();
  return ustack != nullptr && ustack->step_init != nullptr;
}

bool undo_step_busy(bContext *C)
{
  if (!undo_step_running()) {
    return false;
  }
  CTX_wm_operator_poll_msg_set(C, "Finish the running stroke or tool first");
  return true;
}

bool poll_not_layered(bContext *C, const Image *image)
{
  if (image != nullptr && is_layered(image)) {
    CTX_wm_operator_poll_msg_set(C, "This is a layered image: paint or edit one of its layers");
    return false;
  }
  return true;
}

static void close_open_step(bContext *C);

/** Poll of every layer operator. */
static bool layer_ops_poll(bContext *C)
{
  close_open_step(C);
  /* BFA - paint layers: not while the layer cage is being dragged (the drag addresses its layer by
   * identity, a delete or reorder in between would still be survivable, but one drag is one step). */
  if (layer_gizmo_tweaking() || g_transform_running) {
    CTX_wm_operator_poll_msg_set(C, "Finish the transform first");
    return false;
  }
  return !undo_step_busy(C);
}

void push_property_step(bContext *C, const char *name)
{
  Impl none;
  push_step(C, name, none);
}

/* -------------------------------------------------------------------- */
/** \name Layer transform (real transform system)
 * \{ */

static bool px_size_of(Image *image, int &r_w, int &r_h, bool &r_float)
{
  ImBuf *ibuf = BKE_image_acquire_ibuf(image, nullptr, nullptr);
  const bool ok = ibuf != nullptr && ibuf->x > 0 && ibuf->y > 0;
  if (ok) {
    r_w = ibuf->x;
    r_h = ibuf->y;
    r_float = ibuf->float_data() != nullptr;
  }
  BKE_image_release_ibuf(image, ibuf, nullptr);
  return ok;
}

void layer_transform_running_set(const bool running)
{
  g_transform_running = running;
}

bool layer_transform_context(const bContext *C)
{
  const SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr || !ELEM(sima->mode, SI_MODE_VIEW, SI_MODE_PAINT)) {
    return false;
  }
  const Image *flat = ED_space_image(sima);
  if (flat == nullptr || !is_layered(flat)) {
    return false;
  }
  /* A paint curve brush edits its curve with the same transform tools (CTX_PAINT_CURVE): never the layer. */
  if (sima->mode == SI_MODE_PAINT) {
    const Scene *scene = CTX_data_scene(C);
    Paint *paint = scene ? &scene->toolsettings->imapaint.paint : nullptr;
    const Brush *brush = paint ? BKE_paint_brush(paint) : nullptr;
    if (brush && brush->stroke_method == BRUSH_STROKE_CURVE) {
      return false;
    }
  }
  return true;
}

bool layer_gizmo2d_poll(const bContext *C)
{
  const SpaceImage *sima = CTX_wm_space_image(C);
  return layer_transform_context(C) && !(sima->gizmo_flag & SI_GIZMO_HIDE);
}

bool layer_orientation_local(const bContext *C)
{
  const SpaceImage *sima = CTX_wm_space_image(C);
  const Image *flat = sima ? ED_space_image(sima) : nullptr;
  return flat != nullptr && is_layered(flat) && !orientation_global_get(flat);
}

float layer_gizmo2d_rotation(const bContext *C)
{
  if (!layer_orientation_local(C)) {
    return 0.0f;
  }
  TransformTarget target;
  const char *reason = nullptr;
  return layer_transform_target(C, target, &reason) ? target.rotation : 0.0f;
}

bool layer_gizmo2d_pivot(const bContext *C, float r_pivot[2])
{
  TransformTarget target;
  const char *reason = nullptr;
  if (!layer_transform_target(C, target, &reason)) {
    return false;
  }
  const SpaceImage *sima = CTX_wm_space_image(C);
  if (sima->around == V3D_AROUND_CURSOR) {
    copy_v2_v2(r_pivot, sima->cursor);
  }
  else {
    r_pivot[0] = (0.5f * target.layer_size[0] + target.offset[0]) / target.canvas_size[0];
    r_pivot[1] = (0.5f * target.layer_size[1] + target.offset[1]) / target.canvas_size[1];
  }
  return true;
}

bool layer_gizmo2d_bounds(const bContext *C, float r_min[2], float r_max[2])
{
  TransformTarget target;
  const char *reason = nullptr;
  if (!layer_transform_target(C, target, &reason)) {
    return false;
  }
  float corners[4][2];
  layer_transform_corners(target, corners);
  INIT_MINMAX2(r_min, r_max);
  for (int i = 0; i < 4; i++) {
    const float uv[2] = {corners[i][0] / target.canvas_size[0], corners[i][1] / target.canvas_size[1]};
    minmax_v2v2_v2(r_min, r_max, uv);
  }
  return true;
}

bool layer_cursor_context(const bContext *C)
{
  const SpaceImage *sima = CTX_wm_space_image(C);
  return sima != nullptr && sima->mode == SI_MODE_VIEW && layer_transform_context(C);
}

bool layer_transform_target(const bContext *C, TransformTarget &r_target, const char **r_reason)
{
  *r_reason = nullptr;
  if (!layer_transform_context(C)) {
    *r_reason = "Not a layered image";
    return false;
  }
  SpaceImage *sima = CTX_wm_space_image(C);
  Image *flat = ED_space_image(sima);
  if (ID_IS_LINKED(&flat->id)) {
    *r_reason = "The image is linked";
    return false;
  }
  if (flat->source == IMA_SRC_VIEWER || ELEM(flat->type, IMA_TYPE_R_RESULT, IMA_TYPE_COMPOSITE)) {
    *r_reason = "Render results and viewers have no layers";
    return false;
  }
  Stack st;
  if (!stack_read(flat, st) || st.active < 0 || st.active >= int(st.layers.size())) {
    *r_reason = "Not a layered image";
    return false;
  }
  const Layer &l = st.layers[st.active];
  if (l.is_group) {
    *r_reason = "Select a layer: groups cannot be transformed yet";
    return false;
  }
  if (l.image == nullptr || l.image == flat) {
    *r_reason = "The layer has no image";
    return false;
  }
  const EffectiveParams eff = st.effective_params()[st.active];
  if (eff.locked) {
    *r_reason = "The layer is locked";
    return false;
  }
  if (!eff.visible) {
    *r_reason = "The layer is hidden";
    return false;
  }
  int fw, fh, lw, lh;
  bool f_float, l_float;
  if (!px_size_of(flat, fw, fh, f_float) || !px_size_of(l.image, lw, lh, l_float)) {
    *r_reason = "The image has no pixels";
    return false;
  }
  r_target.flat = flat;
  r_target.index = st.active;
  r_target.idp = layer_group_at(flat, st.active);
  r_target.layer_size[0] = float(lw);
  r_target.layer_size[1] = float(lh);
  r_target.canvas_size[0] = float(fw);
  r_target.canvas_size[1] = float(fh);
  r_target.offset[0] = l.offset_x;
  r_target.offset[1] = l.offset_y;
  r_target.scale[0] = l.scale;
  r_target.scale[1] = l.scale_y;
  r_target.rotation = l.rotation;
  r_target.desc_before = desc_copy(flat);
  return r_target.idp != nullptr;
}

void layer_transform_corners(const TransformTarget &t, float r_corners[4][2])
{
  const float cx = 0.5f * t.layer_size[0] + t.offset[0];
  const float cy = 0.5f * t.layer_size[1] + t.offset[1];
  const float c = std::cos(t.rotation), s = std::sin(t.rotation);
  const float sx[4] = {-1.0f, 1.0f, 1.0f, -1.0f};
  const float sy[4] = {-1.0f, -1.0f, 1.0f, 1.0f};
  for (int i = 0; i < 4; i++) {
    const float lx = sx[i] * 0.5f * t.layer_size[0] * t.scale[0];
    const float ly = sy[i] * 0.5f * t.layer_size[1] * t.scale[1];
    r_corners[i][0] = cx + c * lx - s * ly;
    r_corners[i][1] = cy + s * lx + c * ly;
  }
}

void layer_transform_write(bContext *C,
                           const TransformTarget &target,
                           const float offset[2],
                           const float scale[2],
                           const float rotation)
{
  if (target.flat == nullptr || target.idp == nullptr) {
    return;
  }
  Main *bmain = CTX_data_main(C);
  bool alive = false;
  for (Image &im : bmain->images) {
    alive = alive || &im == target.flat;
  }
  if (!alive || layer_index_of_group(target.flat, target.idp) < 0) {
    return;
  }
  PointerRNA ptr = RNA_pointer_create_discrete(&target.flat->id, RNA_BfaPaintLayer, target.idp);
  RNA_float_set_array(&ptr, "offset", offset);
  RNA_float_set_array(&ptr, "scale", scale);
  RNA_float_set(&ptr, "rotation", rotation);
  layers_property_changed(C, target.flat);
  WM_event_add_notifier(C, NC_IMAGE | ND_DISPLAY, target.flat);
}

/** \} */

/* Time of the last click-activation of a tree row (#note_row_activation), see move_node_action. */
static double g_last_row_activation = -1.0;

void note_row_activation()
{
  g_last_row_activation = BLI_time_now_seconds();
}

/** Start of every layer operator: finds the flat image (property `image`, else the editor's) and
 * checks it is (need_layered) or is not layered. Reports and returns false otherwise. */
static bool op_begin(bContext *C, wmOperator *op, OpCtx &c, const bool need_layered)
{
  if (undo_step_running()) {
    /* Same rule as the poll, for callers that skip it. */
    BKE_report(op->reports, RPT_ERROR, "Finish the running stroke or tool first");
    return false;
  }
  if (layer_gizmo_tweaking() || g_transform_running) {
    BKE_report(op->reports, RPT_ERROR, "Finish the transform first");
    return false;
  }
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
  const bool layered = stack_read(c.flat, c.st);
  if (layered) {
    /* the description before the operation, for the Edit Mode undo (Impl::desc_mode) */
    c.undo.desc_flat = c.flat->id.name + 2;
    c.undo.desc_before = desc_copy(c.flat);
  }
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
  if (idx < 0 || idx >= int(c.st.layers.size())) {
    BKE_report(op->reports, RPT_ERROR, "Layer index out of range");
    return false;
  }
  r_index = idx;
  return true;
}

static std::string unique_name(const Stack &st, const std::string &base)
{
  auto used = [&](const std::string &n) {
    for (const Layer &e : st.layers) {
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
static Image *new_layer_image(Main *bmain,
                              const Image *flat,
                              const std::string &layer_name,
                              const int size_x = 0,
                              const int size_y = 0)
{
  int w = 0, h = 0;
  bool is_float = false;
  ImBuf *fb = BKE_image_acquire_ibuf(const_cast<Image *>(flat), nullptr, nullptr);
  if (fb) {
    w = size_x > 0 ? size_x : fb->x; /* BFA - paint layers: Flip copies a layer of its own size */
    h = size_y > 0 ? size_y : fb->y;
    is_float = fb->float_data() != nullptr;
  }
  BKE_image_release_ibuf(const_cast<Image *>(flat), fb, nullptr);
  if (w <= 0 || h <= 0) {
    return nullptr;
  }
  /* The leading dot hides the layer images from every image picker, so a painting shows as one
   * image. The layer's display name is the `name` key of the stack and is never written to the
   * datablock name afterwards: the undo snapshots are keyed by datablock name, so a rename only
   * changes the key. */
  const std::string name = "." + std::string(flat->id.name + 2) + "." + layer_name;
  const float transparent[4] = {0.0f, 0.0f, 0.0f, 0.0f};
  Image *im = BKE_image_add_generated(bmain,
                                      w,
                                      h,
                                      name.c_str(),
                                      32,
                                      is_float,
                                      IMA_GENTYPE_BLANK,
                                      transparent,
                                      false,
                                      false,
                                      false);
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

/** Copy of the pixels of \a src into \a dst. Both must have the same byte/float type unless
 * \a convert: then a source of the other type is converted first, respecting colour space and
 * alpha (byte buffers are straight alpha in the image's byte colour space, float buffers
 * premultiplied scene linear). Without \a convert the values are copied raw (the layer has the
 * flat's colour space and alpha mode). Sizes may differ only with \a nearest_resample. */
static bool copy_pixels(Image *dst,
                        Image *src,
                        const bool nearest_resample,
                        const char **r_err,
                        const bool convert = false)
{
  ImBuf *db = BKE_image_acquire_ibuf(dst, nullptr, nullptr);
  ImBuf *sb = BKE_image_acquire_ibuf(src, nullptr, nullptr);
  ImBuf *converted = nullptr;
  bool ok = false;
  if (db == nullptr || sb == nullptr) {
    *r_err = "The image has no pixels";
  }
  else if ((db->float_data() != nullptr) != (sb->float_data() != nullptr) && !convert) {
    *r_err = "Byte and float images cannot be mixed";
  }
  else if (db->channels != 4 || sb->channels != 4) {
    *r_err = "The image has no four channels";
  }
  else if ((db->x != sb->x || db->y != sb->y) && !nearest_resample) {
    *r_err = "The sizes differ";
  }
  else {
    const bool is_float = db->float_data() != nullptr;
    if ((sb->float_data() != nullptr) != is_float) {
      /* Work on a copy, the source image keeps its buffer. */
      converted = IMB_dupImBuf(sb);
      if (converted == nullptr) {
        *r_err = "Not enough memory to convert the image";
        BKE_image_release_ibuf(dst, db, nullptr);
        BKE_image_release_ibuf(src, sb, nullptr);
        return false;
      }
      if (is_float) {
        IMB_float_from_byte(converted); /* scene linear, premultiplied */
      }
      else {
        /* Straight alpha in the byte colour space of the painting. */
        converted->byte_buffer.colorspace = db->byte_buffer.colorspace;
        IMB_byte_from_float(converted);
      }
    }
    const ImBuf *from = converted ? converted : sb;
    const size_t bpp = is_float ? 16 : 4;
    uint8_t *d = is_float ? reinterpret_cast<uint8_t *>(db->float_data_for_write()) :
                            db->byte_data_for_write();
    const uint8_t *s = is_float ? reinterpret_cast<const uint8_t *>(from->float_data()) :
                                  from->byte_data();
    if (s == nullptr || d == nullptr) {
      *r_err = "The image cannot be converted";
    }
    else {
      if (db->x == from->x && db->y == from->y) {
        memcpy(d, s, size_t(db->x) * db->y * bpp);
      }
      else {
        threading::parallel_for(IndexRange(db->y), 16, [&](IndexRange rows) {
          for (const int y : rows) {
            const int sy = int((int64_t(y) * from->y) / db->y);
            for (int x = 0; x < db->x; x++) {
              const int sx = int((int64_t(x) * from->x) / db->x);
              memcpy(
                  d + (size_t(y) * db->x + x) * bpp, s + (size_t(sy) * from->x + sx) * bpp, bpp);
            }
          }
        });
      }
      IMB_partial_update_mark_full(db);
      IMB_mark_dirty(db);
      ok = true;
    }
  }
  if (converted) {
    IMB_freeImBuf(converted);
  }
  BKE_image_release_ibuf(dst, db, nullptr);
  BKE_image_release_ibuf(src, sb, nullptr);
  return ok;
}

/* Undo grouping: between `image.bfa_undo_group_begin` and `_end` the layer operators do not push
 * their own undo step, they hand their recording over to #g_group, and `_end` pushes ONE step for
 * the lot (one Ctrl+Z for an import of many layers or a drop of many files). Internal operators
 * for script callers; the group must always be ended (try / finally). */
struct UndoGroup {
  bool active = false;
  /** An operator ran in the group (also one that records no pixels, like a new group). */
  bool touched = false;
  Impl impl;
};
static UndoGroup g_group;

static void group_absorb(Impl &from)
{
  g_group.touched = true;
  for (Rec &r : from.recs) {
    if (Rec *have = g_group.impl.find(r.name)) {
      /* Keep the oldest "before" snapshot; an image deleted later in the group has no "after". */
      have->want_post = have->want_post && r.want_post;
    }
    else {
      g_group.impl.recs.push_back(std::move(r));
    }
  }
  from.recs.clear();
}

/** After the operation: write the stack, mark the flat out of date, tag and push the undo step. */
static wmOperatorStatus op_finish(bContext *C, wmOperator *op, OpCtx &c, const bool push)
{
  stack_write(c.flat, c.st);
  /* The stored (flat) picture is only marked out of date here and refreshed lazily, before save,
   * render and pack (see ED_image_bfa_layers.hh). The editor draws the stack on the GPU meanwhile.
   */
  mark_out_of_date(c.flat);
  DEG_id_tag_update(&c.flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, c.flat);
  if (push && g_group.active) {
    group_absorb(c.undo);
  }
  else if (push) {
    push_step(C, op->type->name, c.undo);
  }
  request_lazy_refresh(C);
  return OPERATOR_FINISHED;
}

static wmOperatorStatus undo_group_begin_exec(bContext * /*C*/, wmOperator *op)
{
  if (g_group.active || undo_step_running()) {
    BKE_report(op->reports, RPT_ERROR, "An undo group is already running");
    return OPERATOR_CANCELLED;
  }
  g_group.active = true;
  g_group.touched = false;
  g_group.impl = Impl();
  return OPERATOR_FINISHED;
}

/** Ends the group and pushes its single step. CANCELLED (nothing pushed) when nothing was
 * recorded. */
static wmOperatorStatus undo_group_end_exec(bContext *C, wmOperator *op)
{
  if (!g_group.active) {
    return OPERATOR_CANCELLED;
  }
  g_group.active = false;
  Impl impl = std::move(g_group.impl);
  g_group.impl = Impl();
  if (!g_group.touched) {
    return OPERATOR_CANCELLED;
  }
  g_group.touched = false;
  char name[64];
  RNA_string_get(op->ptr, "name", name);
  push_step(C, name[0] ? name : "Paint Layers", impl);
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

/** Where a new entry goes: above the layer \a above on its level, or on top inside it when it is a
 * group (the group is what the user picked as the place to work in), unless \a sibling asks for
 * the place right above the group on its own level. */
static void new_entry_slot(
    const Stack &st, const int above, const bool sibling, int &r_at, int &r_level)
{
  const Layer &a = st.layers[above];
  if (a.is_group && !sibling) {
    r_at = above; /* just before the group entry = the top child of the group */
    r_level = a.level + 1;
  }
  else {
    r_at = above + 1;
    r_level = a.level;
  }
}

/** Put \a e into the stack above the entry \a above (-1 = the active one). The new entry becomes
 * active when \a make_active, otherwise the active entry stays the same layer. */
static void insert_new_entry(
    Stack &st, Layer e, int above, const bool make_active, const bool sibling = false)
{
  if (above < 0 || above >= int(st.layers.size())) {
    above = st.active;
  }
  int at, level;
  new_entry_slot(st, above, sibling, at, level);
  e.level = level;
  st.layers.insert(at, e);
  if (make_active) {
    st.active = at;
  }
  else if (at <= st.active) {
    st.active++;
  }
}

/** New transparent layer above the active one, which becomes active. */
static wmOperatorStatus layer_new_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  const std::string name = unique_name(c.st, "Layer");
  Image *im = new_layer_image(c.bmain, c.flat, name);
  if (im == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "The image has no pixels");
    return OPERATOR_CANCELLED;
  }
  c.undo.add_created(im);
  Layer e;
  e.image = im;
  e.name = name;
  insert_new_entry(c.st, e, -1, true);
  return op_finish(C, op, c, true);
}

/** True when the buffer of \a image holds floats (a 32-bit or 16-bit picture), false for 8-bit. */
static bool image_is_float(Image *image)
{
  ImBuf *ibuf = BKE_image_acquire_ibuf(image, nullptr, nullptr);
  const bool is_float = ibuf != nullptr && ibuf->float_data() != nullptr;
  BKE_image_release_ibuf(image, ibuf, nullptr);
  return is_float;
}

/** What kind of image can become a layer: one picture with its own pixels. */
static const char *source_refusal(const Image *src)
{
  if (src->source == IMA_SRC_TILED) {
    return "This is a UDIM image: layers are not supported for tiled images yet. Use Open Image "
           "instead";
  }
  if (src->source == IMA_SRC_SEQUENCE || src->source == IMA_SRC_MOVIE) {
    return "This is an image sequence or movie: it cannot be a layer. Use Open Image instead";
  }
  if (src->source == IMA_SRC_VIEWER || ELEM(src->type, IMA_TYPE_R_RESULT, IMA_TYPE_COMPOSITE)) {
    return "Render results and viewers cannot be a layer. Save it as an image first, then add "
           "that image";
  }
  return nullptr;
}

static bool image_size_type_early(Image *image, int &r_w, int &r_h, bool &r_float)
{
  ImBuf *ibuf = BKE_image_acquire_ibuf(image, nullptr, nullptr);
  const bool ok = ibuf != nullptr && ibuf->x > 0 && ibuf->y > 0;
  if (ok) {
    r_w = ibuf->x;
    r_h = ibuf->y;
    r_float = ibuf->float_data() != nullptr;
  }
  BKE_image_release_ibuf(image, ibuf, nullptr);
  return ok;
}

/** New layer holding the pixels of an image (or image file), kept at its own size (a layer
 * transform fits it to the canvas, see the BFA hunk) and converted to the type of the painting (byte or float). Name, reference, locked, position and
 * activation are arguments so a caller needs one undo step, not one per setting. */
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
    BKE_report(op->reports, RPT_ERROR, "The image could not be found or opened");
    return OPERATOR_CANCELLED;
  }
  if (const char *refusal = source_refusal(src)) {
    if (tmp_loaded) {
      BKE_id_delete(c.bmain, tmp_loaded);
    }
    BKE_report(op->reports, RPT_ERROR, refusal);
    return OPERATOR_CANCELLED;
  }
  char given[64];
  RNA_string_get(op->ptr, "name", given);
  /* A name given by the caller is used as it is (an imported file keeps its layer names), only the
   * default name is made unique. */
  const std::string name = given[0] ? std::string(given) : unique_name(c.st, base_name);
  /* BFA - paint layers: the layer image keeps the pixel size of the source (round 2, was resampled
   * to the canvas with nearest neighbour, which stretched a picture of another aspect). The fit to
   * the canvas is the layer transform below. Lost if reverted: dropped images get distorted. */
  int src_w = 0, src_h = 0;
  {
    ImBuf *sb = BKE_image_acquire_ibuf(src, nullptr, nullptr);
    if (sb) {
      src_w = sb->x;
      src_h = sb->y;
    }
    BKE_image_release_ibuf(src, sb, nullptr);
  }
  /* `resample` (Paint Over reference layers: the picture must have the size of the painting) keeps the
   * old behaviour, nearest neighbour to the canvas size. */
  const bool resample = RNA_boolean_get(op->ptr, "resample");
  Image *im = resample ? new_layer_image(c.bmain, c.flat, name) :
                         new_layer_image(c.bmain, c.flat, name, src_w, src_h);
  /* BFA - end */
  if (im == nullptr) {
    if (tmp_loaded) {
      BKE_id_delete(c.bmain, tmp_loaded);
    }
    BKE_report(op->reports, RPT_ERROR, "The image has no pixels");
    return OPERATOR_CANCELLED;
  }
  const char *err = nullptr;
  const bool src_float = image_is_float(src);
  const bool dst_float = image_is_float(c.flat);
  const bool copied = copy_pixels(im, src, resample, &err, true);
  if (tmp_loaded) {
    BKE_id_delete(c.bmain, tmp_loaded);
  }
  if (!copied) {
    BKE_id_delete(c.bmain, im);
    BKE_report(op->reports, RPT_ERROR, err);
    return OPERATOR_CANCELLED;
  }
  if (!src_float && dst_float) {
    BKE_report(op->reports, RPT_INFO, "Layer converted to 32-bit float to match the painting");
  }
  else if (src_float && !dst_float) {
    BKE_report(op->reports,
               RPT_WARNING,
               "Layer converted to 8-bit to match the painting: bright values and fine gradients "
               "are reduced");
  }
  c.undo.add_created(im);
  Layer e;
  e.image = im;
  e.name = name;
  e.reference = RNA_boolean_get(op->ptr, "reference");
  e.locked = RNA_boolean_get(op->ptr, "locked");
  {
    /* BFA - paint layers: a picture of another size is centred on the canvas and, only when it
     * is larger than the canvas on an axis, scaled down uniformly to fit inside (aspect kept). A
     * smaller one stays 1:1. No resampling: offset and scale of the layer transform. */
    int fw = 0, fh = 0;
    bool f_float;
    if (!resample && image_size_type_early(c.flat, fw, fh, f_float) && (src_w != fw || src_h != fh)) {
      e.offset_x = 0.5f * float(fw - src_w);
      e.offset_y = 0.5f * float(fh - src_h);
      if (src_w > fw || src_h > fh) {
        e.scale = e.scale_y = math::clamp(
            std::min(float(fw) / float(src_w), float(fh) / float(src_h)), 1e-3f, 1e3f);
      }
    }
  }
  insert_new_entry(c.st,
                   e,
                   RNA_int_get(op->ptr, "above_index"),
                   RNA_boolean_get(op->ptr, "make_active"),
                   RNA_boolean_get(op->ptr, "sibling"));
  /* BFA - paint layers: Pull Render / Composite / Viewport add the picture as a locked reference layer and, in
   * this same undo step, an empty layer above it that becomes the active one, so the user can paint at once.
   * Lost if reverted: a pull would need two undo steps and the new reference layer would be the active one
   * (locked, nothing to paint on). */
  if (RNA_boolean_get(op->ptr, "paint_layer")) {
    int ref_index = -1;
    for (int k = 0; k < int(c.st.layers.size()); k++) {
      if (c.st.layers[k].image == im) {
        ref_index = k;
        break;
      }
    }
    const std::string paint_name = unique_name(c.st, "Paint");
    Image *paint_im = new_layer_image(c.bmain, c.flat, paint_name);
    if (paint_im == nullptr || ref_index < 0) {
      BKE_report(op->reports, RPT_ERROR, "Cannot create layer image");
      return OPERATOR_CANCELLED;
    }
    c.undo.add_created(paint_im);
    Layer p;
    p.image = paint_im;
    p.name = paint_name;
    insert_new_entry(c.st, p, ref_index, true, true);
  }
  /* BFA - end */
  /* BFA - paint layers: with Auto Apply on, a picture of another size is placed AND applied at once, so the new
   * layer can be painted on. With it off the placement stays (painting is refused until Apply Transform). */
  if (!resample && auto_apply_get(c.flat) && e.has_transform()) {
    for (int k = 0; k < int(c.st.layers.size()); k++) {
      if (c.st.layers[k].image == im) {
        apply_core(op->reports, c, k);
        break;
      }
    }
  }
  /* BFA - end */
  return op_finish(C, op, c, true);
}

/** Copy a layer (pixels and settings), or a group with everything in it, and put the copy above
 * the original. */
static wmOperatorStatus layer_duplicate_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  const int begin = c.st.node_begin(i);
  /* A temporary stack that sees the names of the copies made so far, so they stay unique. */
  Stack names = c.st;
  Vector<Layer> copies;
  Vector<Image *> created;
  const char *err = nullptr;
  for (int k = begin; k <= i; k++) {
    Layer l = c.st.layers[k];
    l.src = nullptr; /* a copy is a new layer: it gets its own stored group */
    if (!l.is_group && l.image == nullptr) {
      BKE_report(op->reports, RPT_ERROR, "Layer has no image");
      err = "";
      break;
    }
    if (k == i || !l.is_group) {
      l.name = unique_name(names, l.name + " copy");
    }
    if (!l.is_group) {
      /* BFA - paint layers: the copy has the size of the layer it copies (layers keep their own
       * size since round 2, a dropped picture is not resampled to the canvas). */
      int dw = 0, dh = 0;
      bool d_float;
      image_size_type_early(c.st.layers[k].image, dw, dh, d_float);
      Image *im = new_layer_image(c.bmain, c.flat, l.name, dw, dh);
      /* BFA - end */
      if (im == nullptr || !copy_pixels(im, c.st.layers[k].image, false, &err)) {
        if (im) {
          BKE_id_delete(c.bmain, im);
        }
        if (err == nullptr) {
          err = "Cannot create layer image";
        }
        break;
      }
      created.append(im);
      l.image = im;
    }
    names.layers.append(l);
    copies.append(std::move(l));
  }
  if (err != nullptr) {
    for (Image *im : created) {
      BKE_id_delete(c.bmain, im);
    }
    if (err[0]) {
      BKE_report(op->reports, RPT_ERROR, err);
    }
    return OPERATOR_CANCELLED;
  }
  for (Image *im : created) {
    c.undo.add_created(im);
  }
  for (const int64_t k : copies.index_range()) {
    c.st.layers.insert(i + 1 + int(k), copies[k]);
  }
  c.st.active = i + int(copies.size());
  return op_finish(C, op, c, true);
}

/** Delete a layer and its image, or a group with all the layers in it. Refused when nothing
 * would be left, and when the layer (or a layer in the group) is locked. */
static wmOperatorStatus layer_delete_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  const int begin = c.st.node_begin(i);
  const Vector<EffectiveParams> eff = c.st.effective_params();
  int leaves_left = 0;
  for (const int64_t k : c.st.layers.index_range()) {
    if (!c.st.layers[k].is_group && (k < begin || k > i)) {
      leaves_left++;
    }
  }
  if (leaves_left == 0) {
    BKE_report(op->reports, RPT_ERROR, "Cannot delete the last layer");
    return OPERATOR_CANCELLED;
  }
  Vector<Image *> gone;
  for (int k = begin; k <= i; k++) {
    if (eff[k].locked) {
      BKE_report(op->reports, RPT_ERROR, "Layer is locked");
      return OPERATOR_CANCELLED;
    }
    if (c.st.layers[k].image) {
      gone.append(c.st.layers[k].image);
    }
  }
  /* Snapshots before the user count drops (an image is freed once the stack lets go of it). */
  for (Image *im : gone) {
    c.undo.add_modified(im);
  }
  const int count = i - begin + 1;
  for (int k = i; k >= begin; k--) {
    c.st.layers.remove(k);
  }
  int act = c.st.active;
  if (act > i) {
    act -= count;
  }
  else if (act >= begin) {
    act = math::max(begin - 1, 0);
  }
  c.st.active = math::clamp(act, 0, int(c.st.layers.size()) - 1);
  stack_write(c.flat, c.st); /* drops the old group: user counts of the images fall */
  for (Image *im : gone) {
    if (im->id.us == 0) {
      Rec *r = c.undo.find(im->id.name + 2);
      if (r) {
        r->want_post = false;
      }
      BKE_id_delete(c.bmain, im);
    }
    else {
      /* Still used elsewhere: it was not deleted, nothing to restore. */
      const std::string nm = im->id.name + 2;
      c.undo.recs.erase(std::remove_if(c.undo.recs.begin(),
                                       c.undo.recs.end(),
                                       [&](const Rec &r) { return r.name == nm; }),
                        c.undo.recs.end());
    }
  }
  return op_finish(C, op, c, true);
}

/** Merge the layer into the one below it (the blend is #merge_layers, the code of the flatten). */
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
  Layer &top = c.st.layers[i];
  Layer &low = c.st.layers[i - 1];
  if (top.is_group || low.is_group || top.level != low.level) {
    BKE_report(
        op->reports, RPT_ERROR, "Merge needs two layers next to each other in the same group");
    return OPERATOR_CANCELLED;
  }
  /* Lock, visibility and reference are inherited from the groups above, as for Delete. */
  const Vector<EffectiveParams> eff = c.st.effective_params();
  if (eff[i].locked || eff[i - 1].locked) {
    BKE_report(op->reports, RPT_ERROR, "Layer is locked");
    return OPERATOR_CANCELLED;
  }
  if (!eff[i].visible || eff[i].reference || !eff[i - 1].visible || eff[i - 1].reference ||
      !top.image || !low.image)
  {
    BKE_report(op->reports, RPT_ERROR, "Merge needs two visible, non-reference layers");
    return OPERATOR_CANCELLED;
  }
  /* A group below full opacity multiplies into each of its layers (groups are pass-through), so
   * two layers of it show as "over" of two partly transparent layers. One merged layer shown at
   * the group's opacity is a different picture wherever the layers overlap, so it is refused. */
  if (eff[i].opacity != top.opacity || eff[i - 1].opacity != low.opacity) {
    BKE_report(op->reports,
               RPT_ERROR,
               "The group is partly transparent: merging would change the picture. Set the group "
               "to full opacity first");
    return OPERATOR_CANCELLED;
  }
  if (low.image == top.image || low.image == c.flat || top.image == c.flat) {
    BKE_report(op->reports, RPT_ERROR, "Layers share an image");
    return OPERATOR_CANCELLED;
  }
  if (!composites_as_mix(low.blend) || !composites_as_mix(top.blend)) {
    for (int k = 0; k < i - 1; k++) {
      if (eff[k].visible && !eff[k].reference && !c.st.layers[k].is_group && c.st.layers[k].image)
      {
        BKE_report(op->reports,
                   RPT_ERROR,
                   "Blend mode is not Mix and visible layers exist below: merging would change "
                   "the picture");
        return OPERATOR_CANCELLED;
      }
    }
  }
  /* BFA - paint layers: a placed layer is applied first (Apply Transform, recorded in this very undo step), so the
   * merged layer has what the picture shows. Lost: Merge Down refuses a moved, scaled or rotated layer. */
  for (const int k : {i - 1, i}) {
    if ((c.st.layers[k].has_transform() || !layer_compatible(c.flat, c.st.layers[k].image)) &&
        !apply_core(op->reports, c, k))
    {
      return OPERATOR_CANCELLED;
    }
  }
  /* BFA - end */
  if (!layer_compatible(c.flat, low.image) || !layer_compatible(c.flat, top.image)) {
    BKE_report(op->reports,
               RPT_ERROR,
               "Layers differ in size or type from the image (Apply Transform fixes the size)");
    return OPERATOR_CANCELLED;
  }
  c.undo.add_modified(low.image);
  Image *gone = top.image;
  const char *merge_err = nullptr;
  if (!merge_layers(c.flat, low, top, &merge_err)) {
    BKE_report(op->reports, RPT_ERROR, merge_err ? merge_err : "Merge failed");
    return OPERATOR_CANCELLED;
  }
  ImBuf *lb = BKE_image_acquire_ibuf(low.image, nullptr, nullptr);
  if (lb) {
    IMB_partial_update_mark_full(lb);
    IMB_mark_dirty(lb);
  }
  BKE_image_release_ibuf(low.image, lb, nullptr);
  low.opacity = 1.0f;
  low.blend = 0;
  if (gone) {
    c.undo.add_modified(gone); /* its pixels go to the undo step before it is freed */
  }
  c.st.layers.remove(i);
  c.st.active = i - 1;
  stack_write(c.flat, c.st);
  if (gone && gone->id.us == 0) {
    Rec *r = c.undo.find(gone->id.name + 2);
    if (r) {
      r->want_post = false;
    }
    BKE_id_delete(c.bmain, gone);
  }
  else if (gone) {
    c.undo.recs.erase(std::remove_if(c.undo.recs.begin(),
                                     c.undo.recs.end(),
                                     [&](const Rec &r) { return r.name == gone->id.name + 2; }),
                      c.undo.recs.end());
  }
  return op_finish(C, op, c, true);
}

/** Storage index of the sibling node above (direction 1) or below (-1) the node at \a i, -1 when
 * it is the last one in its group. */
static int sibling_of(const Stack &st, const int i, const int direction)
{
  const int level = st.layers[i].level;
  if (direction < 0) {
    const int j = st.node_begin(i) - 1;
    return (j >= 0 && st.layers[j].level == level) ? j : -1;
  }
  for (int j = i + 1; j < int(st.layers.size()); j++) {
    if (st.layers[j].level < level) {
      return -1;
    }
    if (st.layers[j].level == level) {
      return j;
    }
  }
  return -1;
}

/** Move a layer or group one step up or down among its siblings. */
static wmOperatorStatus layer_move_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  const int direction = RNA_int_get(op->ptr, "direction") < 0 ? -1 : 1;
  const int j = sibling_of(c.st, i, direction);
  if (j < 0) {
    return OPERATOR_CANCELLED;
  }
  if (!node_move(c.st, i, j, direction > 0 ? NodeDrop::Above : NodeDrop::Below)) {
    return OPERATOR_CANCELLED;
  }
  /* Property-only change: a layer-op step without pixel records (the memfile step it requests is
   * the user visible one). Pushed here, not through OPTYPE_UNDO, so Python callers get it too. */
  return op_finish(C, op, c, true);
}

bool move_node_action(bContext *C,
                      Image *flat,
                      const int from,
                      const int target,
                      const NodeDrop where,
                      ReportList *reports)
{
  if (undo_step_running() || flat == nullptr || ID_IS_LINKED(&flat->id)) {
    return false;
  }
  OpCtx c;
  c.bmain = CTX_data_main(C);
  c.flat = flat;
  /* The dragged node becomes active as part of this step (one Ctrl+Z undoes the whole drag). */
  int active_before = -1;
  if (stack_read(flat, c.st) && from >= 0 && from < int(c.st.layers.size())) {
    active_before = c.st.active;
    c.st.active = from;
  }
  if (c.st.layers.is_empty() || !node_move(c.st, from, target, where)) {
    if (reports) {
      BKE_report(reports, RPT_ERROR, "Cannot move the layer there");
    }
    return false;
  }
  stack_write(c.flat, c.st);
  mark_out_of_date(c.flat);
  DEG_id_tag_update(&c.flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, c.flat);
  /* BFA - paint layers: the press that starts a drag of a row that is not active has already
   * activated it with its own undo step ("Active Paint Layer", tree template on_activate). The
   * drop makes the node active inside its own step, so that step is dropped: one Ctrl+Z undoes
   * the whole drag. The undo state is the same (the activation is part of the move's state); only
   * the extra stack entry goes. */
  if (UndoStack *ustack = ED_undo_stack_get()) {
    UndoStep *us = ustack->step_active;
    if (us != nullptr && active_before == from && BLI_time_now_seconds() - g_last_row_activation < 3.0 &&
        STREQ(us->name, "Active Paint Layer") && us->type == BKE_UNDOSYS_TYPE_MEMFILE)
    {
      BKE_undosys_stack_clear_active(ustack);
    }
  }
  g_last_row_activation = -1.0;
  push_step(C, "Reorder Layers", c.undo);
  request_lazy_refresh(C);
  return true;
}

void layers_property_changed(bContext *C, Image *flat)
{
  if (flat == nullptr) {
    return;
  }
  /* The stack parameters are in ID properties: the stored picture no longer matches. The runtime
   * signature sees that by itself (#is_out_of_date), so nothing is forgotten here: undoing back to
   * the state of the last refresh needs no new flatten. The undo step is the one the button pushed
   * for the property edit. */
  DEG_id_tag_update(&flat->id, 0);
  request_lazy_refresh(C);
}

/** Move a layer or group next to, or into, another node (the code of the tree's drop). */
static wmOperatorStatus layer_move_to_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  char name[MAX_ID_NAME];
  RNA_string_get(op->ptr, "image", name);
  Image *flat = name[0] ? find_image(bmain, name) : nullptr;
  if (flat == nullptr) {
    if (SpaceImage *sima = CTX_wm_space_image(C)) {
      flat = ED_space_image(sima);
    }
  }
  const int where = RNA_enum_get(op->ptr, "location");
  const bool ok = move_node_action(C,
                                   flat,
                                   RNA_int_get(op->ptr, "index"),
                                   RNA_int_get(op->ptr, "target"),
                                   where == 0 ? NodeDrop::Above :
                                   where == 1 ? NodeDrop::Below :
                                                NodeDrop::Into,
                                   op->reports);
  return ok ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

/** Add an empty group above the active layer, or inside the active group. */
static wmOperatorStatus layer_group_new_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  Layer g;
  g.is_group = true;
  char given[64];
  RNA_string_get(op->ptr, "name", given);
  g.name = given[0] ? std::string(given) : unique_name(c.st, "Group");
  insert_new_entry(
      c.st, g, RNA_int_get(op->ptr, "above_index"), true, RNA_boolean_get(op->ptr, "sibling"));
  return op_finish(C, op, c, true);
}

/** Remove the stack, keep the picture. */
static wmOperatorStatus layers_bake_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  const char *err = nullptr;
  /* The result of the layers goes into the flat's own pixels now: after this nobody refreshes it.
   */
  mark_out_of_date(c.flat);
  if (!flatten(c.flat, nullptr, &err)) {
    BKE_report(op->reports, RPT_ERROR, err ? err : "The layers cannot be flattened");
    return OPERATOR_CANCELLED;
  }
  /* Undo gets the flat's pixels back as they are now (they are not otherwise stored: the memfile
   * step regenerates a generated picture) and the pixels of every layer image that is deleted. */
  c.undo.add_modified(c.flat);
  Vector<Image *> gone;
  for (const Layer &l : c.st.layers) {
    if (l.image != nullptr && l.image != c.flat) {
      c.undo.add_modified(l.image);
      gone.append(l.image);
    }
  }
  IDProperty *old = IDP_GetPropertyFromGroup(c.flat->id.properties, "bfa_paint");
  if (old) {
    IDP_FreeFromGroup(c.flat->id.properties, old);
  }
  mark_out_of_date(c.flat);
  for (Image *im : gone) {
    if (im->id.us == 0) {
      Rec *r = c.undo.find(im->id.name + 2);
      if (r) {
        r->want_post = false;
      }
      BKE_id_delete(c.bmain, im);
    }
  }
  /* A generated picture keeps its pixels only in memory: pack them like Blender does when a
   * generated picture is painted on. */
  if (c.flat->source == IMA_SRC_GENERATED && !BKE_image_has_packedfile(c.flat)) {
    BKE_image_memorypack(c.flat);
  }
  DEG_id_tag_update(&c.flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, c.flat);
  push_step(C, op->type->name, c.undo);
  return OPERATOR_FINISHED;
}

/** Change the properties of a layer that are set on the operator (a property left out stays). */
static wmOperatorStatus layer_set_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  Layer &e = c.st.layers[i];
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
    /* Setting only `scale` makes the layer uniform again; `scale_y` below overrides Y. */
    e.scale = RNA_float_get(op->ptr, "scale");
    e.scale_y = e.scale;
  }
  if (RNA_struct_property_is_set(op->ptr, "scale_y")) {
    e.scale_y = RNA_float_get(op->ptr, "scale_y");
  }
  if (RNA_struct_property_is_set(op->ptr, "rotation")) {
    e.rotation = RNA_float_get(op->ptr, "rotation");
  }
  if (RNA_struct_property_is_set(op->ptr, "depth")) {
    e.depth = RNA_float_get(op->ptr, "depth");
  }
  if (RNA_struct_property_is_set(op->ptr, "make_active") &&
      RNA_boolean_get(op->ptr, "make_active"))
  {
    c.st.active = i;
  }
  return op_finish(C, op, c, true);
}

/** Turn a plain image into a one layer stack: a copy of its pixels becomes layer "Background". */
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
  /* A float flat is stored premultiplied: with alpha mode Straight (the default of a new float
   * image) its saved EXR would be premultiplied a second time on reload. */
  ImBuf *kind = BKE_image_acquire_ibuf(c.flat, nullptr, nullptr);
  if (kind && kind->float_data() != nullptr) {
    c.flat->alpha_mode = IMA_ALPHA_PREMUL;
  }
  BKE_image_release_ibuf(c.flat, kind, nullptr);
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
  Layer e;
  e.image = im;
  char bottom_name[64];
  RNA_string_get(op->ptr, "name", bottom_name);
  e.name = bottom_name[0] ? bottom_name : "Background";
  if (RNA_boolean_get(op->ptr, "as_reference")) {
    e.locked = true;
    e.reference = true;
  }
  c.st.layers.append(e);
  c.st.active = 0;
  if (RNA_boolean_get(op->ptr, "paint_layer")) {
    /* "Paint Over": the picture below as a reference, an empty layer above it to paint on, all in
     * this one undo step. */
    const std::string paint_name = unique_name(c.st, "Paint");
    Image *paint_im = new_layer_image(c.bmain, c.flat, paint_name);
    if (paint_im == nullptr) {
      BKE_id_delete(c.bmain, im);
      BKE_report(op->reports, RPT_ERROR, "Cannot create layer image");
      return OPERATOR_CANCELLED;
    }
    c.undo.add_created(paint_im);
    Layer p;
    p.image = paint_im;
    p.name = paint_name;
    c.st.layers.append(p);
    c.st.active = 1;
  }
  return op_finish(C, op, c, true);
}

bool make_new_image_layered(Main *bmain, Image *flat)
{
  Stack st;
  if (flat == nullptr || flat->source != IMA_SRC_GENERATED || flat->gen_x <= 0 ||
      flat->gen_y <= 0 || stack_read(flat, st))
  {
    return false;
  }
  /* The background layer is generated with the very parameters of the new image, so the memfile
   * undo (redo of the New Image step) regenerates the same fill and no pixel snapshot is needed.
   */
  const bool is_float = (int(flat->gen_flag) & IMA_GEN_FLOAT) != 0;
  const std::string bg_name = "." + std::string(flat->id.name + 2) + ".Background";
  Image *bg = BKE_image_add_generated(bmain,
                                      flat->gen_x,
                                      flat->gen_y,
                                      bg_name.c_str(),
                                      flat->gen_depth,
                                      is_float,
                                      flat->gen_type,
                                      flat->gen_color,
                                      false,
                                      false,
                                      false);
  Image *paint = new_layer_image(bmain, flat, "Layer");
  if (bg == nullptr || paint == nullptr) {
    if (bg) {
      BKE_id_delete(bmain, bg);
    }
    if (paint) {
      BKE_id_delete(bmain, paint);
    }
    return false;
  }
  bg->alpha_mode = is_float ? IMA_ALPHA_PREMUL : IMA_ALPHA_STRAIGHT;
  if (is_float) {
    flat->alpha_mode = IMA_ALPHA_PREMUL; /* see make_layered_exec */
  }
  if (!STREQ(bg->colorspace_settings.name, flat->colorspace_settings.name)) {
    STRNCPY(bg->colorspace_settings.name, flat->colorspace_settings.name);
    BKE_image_signal(bmain, bg, nullptr, IMA_SIGNAL_FREE);
  }
  id_us_min(&bg->id); /* the stack property owns the only user */
  id_fake_user_set(&flat->id);
  Layer b;
  b.image = bg;
  b.name = "Background";
  Layer t;
  t.image = paint;
  t.name = "Layer";
  st.layers.append(b);
  st.layers.append(t);
  st.active = 1;
  stack_write(flat, st);
  mark_out_of_date(flat);
  DEG_id_tag_update(&flat->id, 0);
  return true;
}

void new_image_define_layered(wmOperatorType *ot)
{
  RNA_def_boolean(ot->srna,
                  "bfa_layered",
                  false,
                  "Layered",
                  "Create a layered image: a background layer with the fill and an empty layer to "
                  "paint on. Not for tiled images");
}

void new_image_draw_layered(ui::Layout &layout, wmOperator *op)
{
  layout.prop(op->ptr, "bfa_layered", UI_ITEM_NONE, std::nullopt, ICON_NONE);
}

void new_image_apply_layered(Main *bmain, wmOperator *op, Image *ima)
{
  if (RNA_boolean_get(op->ptr, "bfa_layered")) {
    make_new_image_layered(bmain, ima);
  }
}

/** Give a layer the pixels of another image (a new render for a reference layer), keeping its
 * settings, in one undo step. Works on a locked layer: the lock only refuses strokes. */
static wmOperatorStatus layer_replace_pixels_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  char sname[MAX_ID_NAME];
  RNA_string_get(op->ptr, "source", sname);
  Image *src = sname[0] ? find_image(c.bmain, sname) : nullptr;
  Image *dst = c.st.layers[i].image;
  if (src == nullptr || src == c.flat || src == dst) {
    BKE_report(op->reports, RPT_ERROR, "Source image not found");
    return OPERATOR_CANCELLED;
  }
  if (dst == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "Layer has no image");
    return OPERATOR_CANCELLED;
  }
  c.undo.add_modified(dst);
  const char *err = nullptr;
  if (!copy_pixels(dst, src, false, &err, true)) {
    BKE_report(op->reports, RPT_ERROR, err ? err : "Cannot copy pixels");
    return OPERATOR_CANCELLED;
  }
  if (RNA_boolean_get(op->ptr, "delete_source")) {
    /* A temporary image made only to carry the pixels: gone before the undo step is pushed, so
     * redo does not bring it back. */
    BKE_id_delete(c.bmain, src);
  }
  return op_finish(C, op, c, true);
}

/* -------------------------------------------------------------------- */
/** \name Layer transform operators
 *
 * Apply / Clear / Fit / Flip. They work on the active (or `index`) LAYER and refuse a group, a
 * locked layer (the same lock that hides the transform gizmo) and a plain image. Each is one undo
 * step through #op_finish. Apply Transform writes pixels (so it records snapshots, like the other
 * pixel changing operators); Clear and Fit only change the stored parameters.
 * \{ */

/** Size and buffer type of an image, false when it has no readable pixels. */
static bool image_size_type(Image *image, int &r_w, int &r_h, bool &r_float)
{
  ImBuf *ibuf = BKE_image_acquire_ibuf(image, nullptr, nullptr);
  const bool ok = ibuf != nullptr && ibuf->x > 0 && ibuf->y > 0 && ibuf->channels == 4 &&
                  (ibuf->float_data() != nullptr || ibuf->byte_data() != nullptr);
  if (ok) {
    r_w = ibuf->x;
    r_h = ibuf->y;
    r_float = ibuf->float_data() != nullptr;
  }
  BKE_image_release_ibuf(image, ibuf, nullptr);
  return ok;
}

/** True when the image of layer \a index is used by another entry of this stack or by any other
 * layered image (Image.copy() shares the layer images). */
static bool layer_image_shared(const OpCtx &c, const int index)
{
  Image *im = c.st.layers[index].image;
  for (const int64_t k : c.st.layers.index_range()) {
    if (int(k) != index && c.st.layers[k].image == im) {
      return true;
    }
  }
  for (Image &other : c.bmain->images) {
    if (&other == c.flat || other.id.properties == nullptr) {
      continue;
    }
    Stack st;
    if (!stack_read(&other, st)) {
      continue;
    }
    for (const Layer &l : st.layers) {
      if (l.image == im) {
        return true;
      }
    }
  }
  return false;
}

/** Common refusals of the transform operators: the entry has to be an unlocked layer with an
 * image. Reports and returns false otherwise. */
static bool transform_target_ok(wmOperator *op, const OpCtx &c, const int i)
{
  const Layer &e = c.st.layers[i];
  if (e.is_group) {
    BKE_report(op->reports, RPT_ERROR, "Select a layer: groups cannot be transformed yet");
    return false;
  }
  if (e.image == nullptr || e.image == c.flat) {
    BKE_report(op->reports, RPT_ERROR, "Layer has no image");
    return false;
  }
  /* Locked is inherited from the groups above, as for Delete. */
  if (c.st.effective_params()[i].locked) {
    BKE_report(op->reports, RPT_ERROR, "Layer is locked");
    return false;
  }
  return true;
}

/** Replace the placement of the layer by its pixels: the layer image gets the size of the picture
 * and holds what the picture shows of the layer, offset, scale and rotation go back to identity. */
static bool apply_core(ReportList *reports, OpCtx &c, const int i)
{
  Layer &e = c.st.layers[i];
  int fw, fh, lw, lh;
  bool f_float, l_float;
  if (!image_size_type(c.flat, fw, fh, f_float) || !image_size_type(e.image, lw, lh, l_float)) {
    BKE_report(reports, RPT_ERROR, "The image has no pixels");
    return false;
  }
  if (f_float != l_float) {
    BKE_report(reports,
               RPT_ERROR,
               "The layer is 8-bit and the image is float (or the other way round): it cannot be "
               "resampled");
    return false;
  }
  /* A layer image that another layer or another painting uses (Image.copy() shares them) is never
   * written in place: the other user would change silently and be transformed twice. This stack
   * gets a new image instead, the shared one stays as it is (copy on write). */
  const bool shared = layer_image_shared(c, i);
  const bool resize = (lw != fw || lh != fh) || shared;
  if (!resize && !e.has_transform()) {
    BKE_report(reports, RPT_INFO, "The layer has no transform to apply");
    return false;
  }
  const char *err = nullptr;
  if (!resize) {
    /* Same size: the pixels of the layer image are replaced in place. */
    Image *im = e.image;
    c.undo.add_modified(im);
    if (!resample_layer_to_canvas(c.flat, e, im, &err)) {
      BKE_report(reports, RPT_ERROR, err ? err : "Cannot apply the transform");
      return false;
    }
  }
  else {
    /* Another size: the layer gets a new image of the size of the picture (an image cannot change
     * its size in place) and the old one goes, like Delete does. */
    Image *old = e.image;
    Image *fresh = new_layer_image(c.bmain, c.flat, e.name);
    if (fresh == nullptr) {
      BKE_report(reports, RPT_ERROR, "The image has no pixels");
      return false;
    }
    if (!resample_layer_to_canvas(c.flat, e, fresh, &err)) {
      BKE_id_delete(c.bmain, fresh);
      BKE_report(reports, RPT_ERROR, err ? err : "Cannot apply the transform");
      return false;
    }
    const std::string old_name = old->id.name + 2;
    c.undo.add_modified(old); /* its pixels go to the undo step before it is freed */
    e.image = fresh;
    e.offset_x = e.offset_y = 0.0f;
    e.scale = e.scale_y = 1.0f;
    e.rotation = 0.0f;
    stack_write(c.flat, c.st); /* the old image loses its user */
    if (old->id.us == 0) {
      if (Rec *r = c.undo.find(old->id.name + 2)) {
        r->want_post = false;
      }
      BKE_id_delete(c.bmain, old);
      /* The new image takes the name of the old one (no ".001" drift). The undo records are keyed
       * by name: the "before" record of the old image was made above, the "after" record of the
       * new one is made now, under the final name. */
      BKE_libblock_rename(*c.bmain, fresh->id, old_name);
    }
    else {
      /* Still used by another stack: it was not deleted, nothing to restore. */
      const std::string nm = old->id.name + 2;
      c.undo.recs.erase(std::remove_if(c.undo.recs.begin(),
                                       c.undo.recs.end(),
                                       [&](const Rec &r) { return r.name == nm; }),
                        c.undo.recs.end());
    }
    c.undo.add_created(fresh);
    return true;
  }
  e.offset_x = e.offset_y = 0.0f;
  e.scale = e.scale_y = 1.0f;
  e.rotation = 0.0f;
  return true;
}

static wmOperatorStatus layer_transform_apply_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i) || !transform_target_ok(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  if (!apply_core(op->reports, c, i)) {
    return OPERATOR_CANCELLED;
  }
  return op_finish(C, op, c, true);
}

/* -------------------------------------------------------------------- */
/** \name Auto Apply of the transform tools
 *
 * Option of the Move / Rotate / Scale / Transform and cage tools: a finished transform is applied at
 * once (the code of Apply Transform), as part of the same undo step. Stored per image as the key
 * `auto_apply` of the `bfa_paint` group (RNA `Image.bfa_layers.auto_apply`), so it survives save and
 * load without a DNA change and without an add-on; absent = off.
 * \{ */

bool layer_auto_apply_enabled(const bContext *C)
{
  const SpaceImage *sima = CTX_wm_space_image(C);
  const Image *flat = sima ? ED_space_image(sima) : nullptr;
  return flat != nullptr && is_layered(flat) && auto_apply_get(flat);
}

/** Applies the transform of the active layer of the Image Editor and records the pixels in \a c.undo.
 * False when there is nothing to apply, or when it was refused (then reported and nothing changed). */
static bool auto_apply_active(bContext *C, OpCtx &c, const std::shared_ptr<LayerDesc> &before)
{
  SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr) {
    return false;
  }
  c.bmain = CTX_data_main(C);
  c.flat = ED_space_image(sima);
  if (c.flat == nullptr || !stack_read(c.flat, c.st) || c.st.active < 0 ||
      c.st.active >= int(c.st.layers.size()))
  {
    return false;
  }
  if (!c.st.layers[c.st.active].has_transform()) {
    return false;
  }
  ReportList *reports = CTX_wm_reports(C);
  if (!apply_core(reports, c, c.st.active)) {
    BKE_report(reports, RPT_WARNING, "Auto Apply: the transform was kept as it is, it could not be applied");
    return false;
  }
  stack_write(c.flat, c.st);
  mark_out_of_date(c.flat);
  DEG_id_tag_update(&c.flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, c.flat);
  request_lazy_refresh(C);
  c.undo.desc_flat = c.flat->id.name + 2;
  c.undo.desc_before = before;
  return true;
}

/** A step started by #layer_transform_undo_begin that nobody completed (the operator did not push) is
 * pushed as it is, so it can never swallow the next unrelated push or block the layer operators. */
static void close_open_step(bContext *C)
{
  if (!g_open_step) {
    return;
  }
  g_open_step = false;
  UndoStack *ustack = ED_undo_stack_get();
  if (ustack && ustack->step_init && ustack->step_init->type == g_layer_undo_type) {
    BKE_undosys_step_push(ustack, C, ustack->step_init->name, UndoEncodeHints::None);
  }
}

void layer_transform_undo_begin(bContext *C, const char *name, const TransformTarget &target)
{
  UndoStack *ustack = ED_undo_stack_get();
  wmWindowManager *wm = CTX_wm_manager(C);
  /* The generic push after the operator only happens when no other operator pushes for it: from a script
   * with `undo=False`, or inside another operator, the depth is above 1 (an exec runs at depth 1 itself).
   * Starting a step then would leave it open. */
  if (ustack == nullptr || g_layer_undo_type == nullptr || ustack->step_init != nullptr ||
      wm == nullptr || wm->op_undo_depth > 1)
  {
    if (layer_auto_apply_enabled(C) && wm && wm->op_undo_depth > 1) {
      /* not undoable here, still apply: the caller asked for it (no step) */
      OpCtx c;
      auto_apply_active(C, c, target.desc_before);
    }
    return;
  }
  OpCtx c;
  const bool applied = layer_auto_apply_enabled(C) && auto_apply_active(C, c, target.desc_before);
  Impl impl = applied ? std::move(c.undo) : Impl();
  if (!applied) {
    impl.desc_flat = target.flat ? target.flat->id.name + 2 : "";
    impl.desc_before = target.desc_before;
  }
  impl_pick_desc_mode(C, impl);
  if (impl.desc_mode) {
    /* Edit Mode: the layer step is pushed complete and `skip` right now; the generic push of the finished
     * operator that follows (same depth rule as above) makes the visible edit mesh step after it. */
    push_step_ex(C, name, impl, false);
    return;
  }
  UndoStep *us = BKE_undosys_step_push_init_with_type(ustack, C, name, g_layer_undo_type);
  LayerOpStep *ls = reinterpret_cast<LayerOpStep *>(us);
  *ls->impl = std::move(impl);
  g_open_step = true;
}

void layer_transform_finish(bContext *C, const char *name, const TransformTarget &target)
{
  OpCtx c;
  if (layer_auto_apply_enabled(C) && auto_apply_active(C, c, target.desc_before)) {
    push_step(C, name, c.undo);
    return;
  }
  Impl impl;
  impl.desc_flat = target.flat ? target.flat->id.name + 2 : "";
  impl.desc_before = target.desc_before;
  push_step(C, name, impl);
}

/** \} */

/** Back to the default placement, nothing is resampled. */
static wmOperatorStatus layer_transform_clear_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i) || !transform_target_ok(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  Layer &e = c.st.layers[i];
  if (!e.has_transform()) {
    BKE_report(op->reports, RPT_INFO, "The layer has no transform to clear");
    return OPERATOR_CANCELLED;
  }
  e.offset_x = e.offset_y = 0.0f;
  e.scale = e.scale_y = 1.0f;
  e.rotation = 0.0f;
  return op_finish(C, op, c, true);
}

enum {
  LAYER_FIT_FIT = 0,
  LAYER_FIT_FILL = 1,
  LAYER_FIT_CENTER = 2,
  /** Both axes fill the canvas independently (aspect not kept). */
  LAYER_FIT_STRETCH = 3,
};

/** Place the layer on the canvas by offset and scale only (no resample). The rotation is kept. */
static wmOperatorStatus layer_fit_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i) || !transform_target_ok(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  Layer &e = c.st.layers[i];
  int fw, fh, lw, lh;
  bool f_float, l_float;
  if (!image_size_type(c.flat, fw, fh, f_float) || !image_size_type(e.image, lw, lh, l_float)) {
    BKE_report(op->reports, RPT_ERROR, "The image has no pixels");
    return OPERATOR_CANCELLED;
  }
  /* The layer keeps its rotation. Fit and Fill use the bounding box of the rotated layer, so a
   * turned layer still lies inside (Fit) or covers (Fill) the canvas; Center keeps scale and
   * rotation and only moves the layer. */
  const float cs = std::abs(std::cos(e.rotation)), sn = std::abs(std::sin(e.rotation));
  const float bw = float(lw) * cs + float(lh) * sn, bh = float(lw) * sn + float(lh) * cs;
  const float sx = float(fw) / bw, sy = float(fh) / bh;
  float scale = e.scale;
  float scale_y = e.scale_y;
  switch (RNA_enum_get(op->ptr, "mode")) {
    case LAYER_FIT_FIT:
      /* Fit and Fill keep the aspect ratio of the layer pixels: they make the layer uniform. */
      scale = scale_y = std::min(sx, sy);
      break;
    case LAYER_FIT_FILL:
      scale = scale_y = std::max(sx, sy);
      break;
    case LAYER_FIT_STRETCH:
      /* Exact for an unrotated layer. A rotated one is stretched by the bounding box of the
       * unscaled layer (the scale is in the layer's own axes), so it is not pixel-exact. */
      scale = sx;
      scale_y = sy;
      break;
    default:
      break;
  }
  /* The layer's lower left corner sits on the origin by default and it turns about its centre, so
   * the centre of the layer moves onto the centre of the canvas by this offset. */
  e.offset_x = 0.5f * float(fw - lw);
  e.offset_y = 0.5f * float(fh - lh);
  e.scale = math::clamp(scale, 1e-3f, 1e3f);
  e.scale_y = math::clamp(scale_y, 1e-3f, 1e3f);
  return op_finish(C, op, c, true);
}

/** Place the 2D cursor with the mouse (Alt+RMB) in View mode of a layered image. A BFA operator of its own,
 * so `uv.cursor_set` and its poll (paint curves, masks, UV editing) stay as they are. */
static wmOperatorStatus bfa_cursor_set_invoke(bContext *C, wmOperator * /*op*/, const wmEvent *event)
{
  ARegion *region = CTX_wm_region(C);
  SpaceImage *sima = CTX_wm_space_image(C);
  if (region == nullptr || sima == nullptr || region->regiontype != RGN_TYPE_WINDOW) {
    return OPERATOR_PASS_THROUGH;
  }
  float location[2];
  ui::view2d_region_to_view(&region->v2d, event->mval[0], event->mval[1], &location[0], &location[1]);
  copy_v2_v2(sima->cursor, location);
  WM_event_add_notifier(C, NC_SPACE | ND_SPACE_IMAGE, nullptr);
  return OPERATOR_FINISHED;
}

/** Cursor to Canvas: the 2D cursor to the centre of the canvas or to its origin (lower left corner). */
static wmOperatorStatus bfa_cursor_to_canvas_exec(bContext *C, wmOperator *op)
{
  SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr) {
    return OPERATOR_CANCELLED;
  }
  const bool origin = RNA_enum_get(op->ptr, "target") == 1;
  sima->cursor[0] = origin ? 0.0f : 0.5f;
  sima->cursor[1] = origin ? 0.0f : 0.5f;
  WM_event_add_notifier(C, NC_SPACE | ND_SPACE_IMAGE, nullptr);
  return OPERATOR_FINISHED;
}

static bool bfa_cursor_poll(bContext *C)
{
  return layer_transform_context(C);
}

static bool bfa_cursor_set_poll(bContext *C)
{
  return layer_cursor_context(C);
}

/** Layer to Cursor: the centre of the layer goes onto the 2D cursor of the Image Editor (the
 * cursor is stored as a fraction of the canvas, like in UV editing). Only the offset changes. */
static wmOperatorStatus layer_to_cursor_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i) || !transform_target_ok(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  const SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "The 2D cursor belongs to an Image Editor");
    return OPERATOR_CANCELLED;
  }
  Layer &e = c.st.layers[i];
  int fw, fh, lw, lh;
  bool f_float, l_float;
  if (!image_size_type(c.flat, fw, fh, f_float) || !image_size_type(e.image, lw, lh, l_float)) {
    BKE_report(op->reports, RPT_ERROR, "The image has no pixels");
    return OPERATOR_CANCELLED;
  }
  e.offset_x = sima->cursor[0] * float(fw) - 0.5f * float(lw);
  e.offset_y = sima->cursor[1] * float(fh) - 0.5f * float(lh);
  return op_finish(C, op, c, true);
}

/** Cursor to Layer: the 2D cursor goes onto the placed centre of the layer. Changes the editor
 * only, so no undo step (the cursor of UV editing is not undone either). */
static wmOperatorStatus layer_cursor_to_layer_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i) || !transform_target_ok(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "The 2D cursor belongs to an Image Editor");
    return OPERATOR_CANCELLED;
  }
  const Layer &e = c.st.layers[i];
  int fw, fh, lw, lh;
  bool f_float, l_float;
  if (!image_size_type(c.flat, fw, fh, f_float) || !image_size_type(e.image, lw, lh, l_float)) {
    BKE_report(op->reports, RPT_ERROR, "The image has no pixels");
    return OPERATOR_CANCELLED;
  }
  sima->cursor[0] = (0.5f * float(lw) + e.offset_x) / float(fw);
  sima->cursor[1] = (0.5f * float(lh) + e.offset_y) / float(fh);
  ED_area_tag_redraw(CTX_wm_area(C));
  return OPERATOR_FINISHED;
}

/** Mirror the pixels of the layer image about the vertical or horizontal axis through its centre.
 * The picture shows a flip on the canvas axes: a rotated layer turns the other way. */
static wmOperatorStatus layer_flip_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i) || !transform_target_ok(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  Layer &e = c.st.layers[i];
  const bool horizontal = RNA_enum_get(op->ptr, "direction") == 0;
  /* Copy on write: a layer image another layer or painting uses is not flipped in place, this
   * stack gets a flipped copy (see layer_transform_apply_exec). */
  Image *target = e.image;
  if (layer_image_shared(c, i)) {
    int lw, lh;
    bool l_float;
    const char *err = nullptr;
    Image *fresh = image_size_type(e.image, lw, lh, l_float) ?
                       new_layer_image(c.bmain, c.flat, e.name, lw, lh) :
                       nullptr;
    if (fresh == nullptr || !copy_pixels(fresh, e.image, false, &err)) {
      if (fresh) {
        BKE_id_delete(c.bmain, fresh);
      }
      BKE_report(op->reports, RPT_ERROR, err ? err : "Cannot copy the layer");
      return OPERATOR_CANCELLED;
    }
    c.undo.add_created(fresh);
    e.image = fresh;
    target = fresh;
  }
  else {
    c.undo.add_modified(e.image);
  }
  ImBuf *ibuf = BKE_image_acquire_ibuf(target, nullptr, nullptr);
  if (ibuf == nullptr || ibuf->channels != 4 || ibuf->x < 1 || ibuf->y < 1 ||
      (ibuf->float_data() == nullptr && ibuf->byte_data() == nullptr))
  {
    BKE_image_release_ibuf(target, ibuf, nullptr);
    BKE_report(op->reports, RPT_ERROR, "The layer has no pixels");
    return OPERATOR_CANCELLED;
  }
  const bool is_float = ibuf->float_data() != nullptr;
  const size_t bpp = is_float ? 16 : 4;
  uint8_t *data = is_float ? reinterpret_cast<uint8_t *>(ibuf->float_data_for_write()) :
                             ibuf->byte_data_for_write();
  const int w = ibuf->x, h = ibuf->y;
  if (horizontal) {
    threading::parallel_for(IndexRange(h), 16, [&](IndexRange rows) {
      std::vector<uint8_t> tmp(bpp);
      for (const int y : rows) {
        uint8_t *row = data + size_t(y) * w * bpp;
        for (int x = 0; x < w / 2; x++) {
          uint8_t *a = row + size_t(x) * bpp;
          uint8_t *b = row + size_t(w - 1 - x) * bpp;
          memcpy(tmp.data(), a, bpp);
          memcpy(a, b, bpp);
          memcpy(b, tmp.data(), bpp);
        }
      }
    });
  }
  else {
    std::vector<uint8_t> tmp(size_t(w) * bpp);
    for (int y = 0; y < h / 2; y++) {
      uint8_t *a = data + size_t(y) * w * bpp;
      uint8_t *b = data + size_t(h - 1 - y) * w * bpp;
      memcpy(tmp.data(), a, tmp.size());
      memcpy(a, b, tmp.size());
      memcpy(b, tmp.data(), tmp.size());
    }
  }
  IMB_partial_update_mark_full(ibuf);
  IMB_mark_dirty(ibuf);
  BKE_image_release_ibuf(target, ibuf, nullptr);
  e.rotation = -e.rotation;
  return op_finish(C, op, c, true);
}

/** \} */

/** Pack every layer image and the flat so a saved file keeps generated pixels (not undoable).
 * Saving the file does this by itself (#prepare_for_save), this is for the Layers panel button. */
static wmOperatorStatus layers_pack_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  /* Refreshes the flat first, packs what changed or has no file, stores the signature. */
  pack_stack(c.flat);
  if (is_out_of_date(c.flat)) {
    BKE_report(
        op->reports, RPT_WARNING, "The stored picture could not be refreshed from the layers");
  }
  UNUSED_VARS(C);
  return OPERATOR_FINISHED;
}

/** Refresh the flat pictures that are out of date (test and script aid, the pictures refresh
 * themselves when needed). With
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
  const int n = reflatten_all(bmain, op->reports);
  if (n > 0) {
    WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, nullptr);
  }
  return OPERATOR_FINISHED;
}

/* Lazy refresh: a modal operator with a timer, started by #request_lazy_refresh, that refreshes
 * the out of date flats once nothing was changed for a short while and then ends. Nothing runs
 * while the user keeps changing things. */
static constexpr double LAZY_REFRESH_DELAY = 0.35;

struct LazyState {
  double last_change = 0.0;
  double last_tick = 0.0;
  bool running = false;
};
static LazyState g_lazy;

/** Start the lazy refresh: a timer that ticks while the modal operator runs. */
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

/** Remove the timer and mark the lazy refresh as not running. */
static void lazy_refresh_end(bContext *C, wmOperator *op)
{
  wmTimer *timer = static_cast<wmTimer *>(op->customdata);
  wmWindowManager *wm = CTX_wm_manager(C);
  if (timer && wm) {
    /* No window argument: the window the timer was created for may be gone by now. */
    WM_event_timer_remove(wm, nullptr, timer);
  }
  op->customdata = nullptr;
  g_lazy.running = false;
}

/** On each timer tick: wait until nothing changed for #LAZY_REFRESH_DELAY, then refresh and end.
 */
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
  if (reflatten_all(CTX_data_main(C), op->reports) > 0) {
    WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, nullptr);
  }
  lazy_refresh_end(C, op);
  return OPERATOR_FINISHED;
}

/** The operator was cancelled from outside (window closed, file loaded). */
static void lazy_refresh_cancel(bContext *C, wmOperator *op)
{
  lazy_refresh_end(C, op);
}

/** Test aid: write the undo stack (index, type, skip, active, size, name) to the file `filepath`
 * (appended), or to stdout when no path is given. */
static wmOperatorStatus undo_dump_exec(bContext * /*C*/, wmOperator *op)
{
  UndoStack *ustack = ED_undo_stack_get();
  if (ustack == nullptr) {
    return OPERATOR_CANCELLED;
  }
  char path[FILE_MAX];
  RNA_string_get(op->ptr, "filepath", path);
  FILE *f = path[0] ? fopen(path, "a") : stdout;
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
  if (f != stdout) {
    fclose(f);
  }
  return OPERATOR_FINISHED;
}

}  // namespace blender::ed::image_layers

namespace blender {

/* The layer operators carry neither OPTYPE_UNDO nor OPTYPE_REGISTER: each pushes its own undo step
 * (a layer step plus a memfile step), and a REGISTER operator would be offered by Adjust Last
 * Operation, whose redo undoes the last step, which may belong to another operator (Blender
 * #101743), and shows internal properties (image, index). */
#define BFA_LAYER_OT(fn, ident, label, desc, exec_fn, op_flag, poll_fn) \
  static void fn(wmOperatorType *ot) \
  { \
    ot->name = label; \
    ot->idname = ident; \
    ot->description = desc; \
    ot->exec = exec_fn; \
    ot->poll = poll_fn; \
    ot->flag = op_flag; \
    ed::image_layers::def_image_prop(ot); \
  }

BFA_LAYER_OT(OT_layer_new,
             "IMAGE_OT_bfa_layer_new",
             "New Layer",
             "Add a new, empty layer above the active layer",
             ed::image_layers::layer_new_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_new_from_image,
             "IMAGE_OT_bfa_layer_new_from_image",
             "Add Image as Layer",
             "New layer with the pixels of an image or image file. It is resized to the canvas "
             "and converted to the colour depth of the image",
             ed::image_layers::layer_new_from_image_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_duplicate,
             "IMAGE_OT_bfa_layer_duplicate",
             "Duplicate Layer",
             "Make a copy of the layer, with its pixels and settings, above the original",
             ed::image_layers::layer_duplicate_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_delete,
             "IMAGE_OT_bfa_layer_delete",
             "Delete Layer",
             "Delete the layer and everything painted on it. The last layer and locked layers "
             "cannot be deleted",
             ed::image_layers::layer_delete_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(
    OT_layer_merge_down,
    "IMAGE_OT_bfa_layer_merge_down",
    "Merge Paint Layer Down",
    "Merge the layer into the layer below it, so both become one layer. Not possible when "
    "one of them is locked",
    ed::image_layers::layer_merge_down_exec,
    0,
    ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_move,
             "IMAGE_OT_bfa_layer_move",
             "Move Paint Layer",
             "Move the layer one step up or down in the layer list",
             ed::image_layers::layer_move_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_set,
             "IMAGE_OT_bfa_layer_set",
             "Set Paint Layer",
             "Change a layer: name, opacity, blend mode, visibility, lock, reference, or its "
             "position, scale and rotation",
             ed::image_layers::layer_set_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_replace_pixels,
             "IMAGE_OT_bfa_layer_replace_pixels",
             "Replace Paint Layer Pixels",
             "Give the layer the pixels of another image of the same size, keeping its settings",
             ed::image_layers::layer_replace_pixels_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_transform_apply,
             "IMAGE_OT_bfa_layer_transform_apply",
             "Apply Transform",
             "Resample the layer through its position, scale and rotation into the size of the "
             "image and reset the transform, so the layer can be painted on. Content outside the "
             "canvas is cropped and cannot be brought back, except by undo",
             ed::image_layers::layer_transform_apply_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_transform_clear,
             "IMAGE_OT_bfa_layer_transform_clear",
             "Clear Transform",
             "Put the layer back to its place: no offset, scale 1, no rotation. Nothing is "
             "resampled",
             ed::image_layers::layer_transform_clear_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_fit,
             "IMAGE_OT_bfa_layer_fit",
             "Fit to Canvas",
             "Place the layer in the middle of the canvas and scale it to fit inside it, to fill "
             "it, or keep its size and rotation. Fit and Fill keep the rotation and count the "
             "turned layer's bounding box. Nothing is resampled",
             ed::image_layers::layer_fit_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_to_cursor,
             "IMAGE_OT_bfa_layer_to_cursor",
             "Layer to Cursor",
             "Move the layer so that its centre is on the 2D cursor",
             ed::image_layers::layer_to_cursor_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_cursor_to_layer,
             "IMAGE_OT_bfa_layer_cursor_to_layer",
             "Cursor to Layer",
             "Move the 2D cursor to the centre of the layer",
             ed::image_layers::layer_cursor_to_layer_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_flip,
             "IMAGE_OT_bfa_layer_flip",
             "Flip Layer",
             "Mirror the pixels of the layer about its centre, horizontally or vertically",
             ed::image_layers::layer_flip_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_make_layered,
             "IMAGE_OT_bfa_make_layered",
             "Convert to Layered Image",
             "Turn the image into a layered image: its picture becomes the first layer, and new "
             "strokes are painted on layers",
             ed::image_layers::make_layered_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_group_new,
             "IMAGE_OT_bfa_layer_group_new",
             "New Group",
             "Add an empty group (folder) for layers above the active layer, or inside the active "
             "group. Move layers into it by dragging them in the layer list",
             ed::image_layers::layer_group_new_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layer_move_to,
             "IMAGE_OT_bfa_layer_move_to",
             "Move Layer To",
             "Move a layer or group above, below or into another layer or group of the list",
             ed::image_layers::layer_move_to_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_layers_bake,
             "IMAGE_OT_bfa_layers_bake",
             "Flatten to Image",
             "Merge all visible layers into the picture and remove the layers. The image stays "
             "as it looks now and paints on itself again",
             ed::image_layers::layers_bake_exec,
             0,
             ed::image_layers::layer_ops_poll)
BFA_LAYER_OT(OT_undo_dump,
             "IMAGE_OT_bfa_undo_dump",
             "Dump Undo Stack",
             "Write the undo stack to a text file (internal, used by the tests)",
             ed::image_layers::undo_dump_exec,
             OPTYPE_INTERNAL,
             nullptr)
BFA_LAYER_OT(
    OT_layers_pack,
    "IMAGE_OT_bfa_layers_pack",
    "Pack Paint Layers",
    "Store the layer images and the picture inside the .blend file, so a saved file keeps "
    "what was painted",
    ed::image_layers::layers_pack_exec,
    0,
    ed::image_layers::layer_ops_poll)

/** True when any image carries a `bfa_paint` group (a cheap test: files without layers never
 * start the lazy refresh). */
static bool any_layered_image(Main *bmain)
{
  for (Image &im : bmain->images) {
    if (im.id.properties && IDP_GetPropertyFromGroup_null(im.id.properties, "bfa_paint")) {
      return true;
    }
  }
  return false;
}

void ed::image_layers::request_lazy_refresh(bContext *C)
{
  const double now = BLI_time_now_seconds();
  g_lazy.last_change = now;
  Main *bmain = C ? CTX_data_main(C) : nullptr;
  if (bmain == nullptr || !any_layered_image(bmain)) {
    return;
  }
  if (G.background || CTX_wm_window(C) == nullptr) {
    /* No window to run the timer in (background mode, or called from a script before the window
     * exists): refresh at once, otherwise a script that reads the pixels would always read a stale
     * picture. Costs one flatten per request there. */
    reflatten_all(bmain);
    return;
  }
  if (CTX_wm_manager(C) == nullptr || (g_lazy.running && now - g_lazy.last_tick < 1.0)) {
    return;
  }
  WM_operator_name_call(
      C, "IMAGE_OT_bfa_layers_lazy_refresh", wm::OpCallContext::InvokeDefault, nullptr, nullptr);
}

void ed::image_layers::refresh_if_stale(bContext *C)
{
  Main *bmain = CTX_data_main(C);
  for (Image &flat : bmain->images) {
    if (flat.id.properties && is_out_of_date(&flat) && !refresh_failed(&flat)) {
      request_lazy_refresh(C);
      return;
    }
  }
}

void ed::image_layers::after_memfile_undo(bContext *C, Main *bmain)
{
  UNUSED_VARS(bmain);
  refresh_if_stale(C);
}

void ed::image_layers::after_memfile_decode(bContext *C, Main *bmain)
{
  layer_ops_after_memfile_decode(bmain);
  after_memfile_undo(C, bmain);
}

static bCallbackFuncStore g_cb_save_pre = {};
static bCallbackFuncStore g_cb_render_init = {};
static bCallbackFuncStore g_cb_load_pre = {};
static bCallbackFuncStore g_cb_load_post = {};

void ed::image_layers::register_refresh_callbacks()
{
  /* Before the file is written: refresh the flats and pack what has no file, so a file saved
   * without the Python add-on keeps its layers and pictures. */
  g_cb_save_pre.func = [](Main *bmain, PointerRNA **, int, void *) { prepare_for_save(bmain); };
  /* Background renders only (`blender -b -f 1`, a script calling render): the render operators of
   * the editor refresh on the main thread before their job starts (render_internal.cc). The Main
   * passed to RENDER_INIT is the previous render's (null on the first one): use the global. */
  g_cb_render_init.func = [](Main *, PointerRNA **, int, void *) {
    if (G.background) {
      reflatten_all(G_MAIN);
    }
  };
  /* Nothing of the session survives a file load: queued pixels and signatures are keyed by
   * datablocks of the old file. */
  g_cb_load_pre.func = [](Main *, PointerRNA **, int, void *) {
    g_pending.clear();
    g_lazy.running = false; /* its modal operator and timer go away with the old windows */
    forget_session_state();
  };
  g_cb_load_post.func = [](Main *bmain, PointerRNA **, int, void *) { adopt_loaded_flats(bmain); };
  BKE_callback_add(&g_cb_save_pre, BKE_CB_EVT_SAVE_PRE);
  BKE_callback_add(&g_cb_render_init, BKE_CB_EVT_RENDER_INIT);
  BKE_callback_add(&g_cb_load_pre, BKE_CB_EVT_LOAD_PRE);
  BKE_callback_add(&g_cb_load_post, BKE_CB_EVT_LOAD_POST);
}

void ed::image_layers::layer_ops_register()
{
  register_refresh_callbacks();
  WM_operatortype_append(IMAGE_OT_bfa_layers_flatten);
  {
    WM_operatortype_append([](wmOperatorType *ot) {
      ot->name = "Refresh Paint Layers Picture";
      ot->idname = "IMAGE_OT_bfa_layers_refresh";
      /* Internal: the pictures refresh themselves, tests and scripts call this to force it. */
      ot->description = "Bring the stored picture of every layered image up to date";
      ot->exec = ed::image_layers::layers_refresh_exec;
      ot->flag = OPTYPE_INTERNAL;
      RNA_def_boolean(
          ot->srna,
          "check_only",
          false,
          "Check Only",
          "Test helper: FINISHED when any picture is out of date, CANCELLED when none is");
      RNA_def_boolean(ot->srna, "force", false, "Force", "Mark the named image out of date first");
      RNA_def_string(
          ot->srna, "image", nullptr, MAX_ID_NAME, "Image", "Name of the flat image for force");
    });
    WM_operatortype_append([](wmOperatorType *ot) {
      ot->name = "Begin Paint Layers Undo Group";
      ot->idname = "IMAGE_OT_bfa_undo_group_begin";
      ot->description = "Internal: the layer operators that follow share one undo step";
      ot->exec = ed::image_layers::undo_group_begin_exec;
      ot->flag = OPTYPE_INTERNAL;
    });
    WM_operatortype_append([](wmOperatorType *ot) {
      ot->name = "End Paint Layers Undo Group";
      ot->idname = "IMAGE_OT_bfa_undo_group_end";
      ot->description = "Internal: push the one undo step of the layer operators since the begin";
      ot->exec = ed::image_layers::undo_group_end_exec;
      ot->flag = OPTYPE_INTERNAL;
      RNA_def_string(ot->srna, "name", nullptr, 64, "Name", "Name of the undo step");
    });
    WM_operatortype_append([](wmOperatorType *ot) {
      ot->name = "Lazy Refresh Paint Layers Picture";
      ot->idname = "IMAGE_OT_bfa_layers_lazy_refresh";
      ot->description = "Refresh the stored picture shortly after the last change";
      ot->invoke = ed::image_layers::lazy_refresh_invoke;
      ot->modal = ed::image_layers::lazy_refresh_modal;
      ot->cancel = ed::image_layers::lazy_refresh_cancel;
      ot->flag = OPTYPE_INTERNAL;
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
  RNA_def_boolean(ot->srna,
                  "resample",
                  false,
                  "Resample",
                  "Resample the picture to the size of the image (nearest neighbour) instead of keeping "
                  "its own size and placing it by the layer transform");
  RNA_def_string_file_path(ot->srna,
                           "filepath",
                           nullptr,
                           FILE_MAX,
                           "File Path",
                           "Image file to load as the layer (used when no source is given)");
  RNA_def_string(ot->srna,
                 "name",
                 nullptr,
                 64,
                 "Name",
                 "Name of the new layer, empty = the name of the image");
  RNA_def_boolean(ot->srna,
                  "reference",
                  false,
                  "Reference",
                  "Show the layer in the editor but leave it out of the picture");
  RNA_def_boolean(ot->srna, "locked", false, "Locked", "Protect the layer from painting");
  RNA_def_int(ot->srna,
              "above_index",
              -1,
              -1,
              511,
              "Above",
              "Put the layer above this layer or inside this group, -1 = above the active layer",
              -1,
              511);
  RNA_def_boolean(ot->srna,
                  "make_active",
                  true,
                  "Make Active",
                  "Make the new layer the one that is painted on");
  RNA_def_boolean(
      ot->srna,
      "sibling",
      false,
      "Sibling",
      "When Above is a group: put the layer right above it on its own level instead of inside it");
  RNA_def_boolean(ot->srna,
                  "paint_layer",
                  false,
                  "Paint Layer",
                  "Also add an empty layer named Paint above the new one and make it active (one undo step)");
  add(OT_layer_transform_apply, "IMAGE_OT_bfa_layer_transform_apply", true);
  add(OT_layer_transform_clear, "IMAGE_OT_bfa_layer_transform_clear", true);
  ot = add(OT_layer_fit, "IMAGE_OT_bfa_layer_fit", true);
  {
    static const EnumPropertyItem fit_items[] = {
        {ed::image_layers::LAYER_FIT_FIT,
         "FIT",
         0,
         "Fit",
         "Scale the layer so that all of it is inside the canvas"},
        {ed::image_layers::LAYER_FIT_FILL,
         "FILL",
         0,
         "Fill",
         "Scale the layer so that it covers the whole canvas"},
        {ed::image_layers::LAYER_FIT_CENTER,
         "CENTER",
         0,
         "Center",
         "Move the layer to the middle of the canvas, keep its size and rotation"},
        {ed::image_layers::LAYER_FIT_STRETCH,
         "STRETCH",
         0,
         "Stretch",
         "Scale the layer on both axes so that it fills the canvas exactly, the aspect ratio of the "
         "layer is not kept"},
        {0, nullptr, 0, nullptr, nullptr},
    };
    RNA_def_enum(ot->srna, "mode", fit_items, ed::image_layers::LAYER_FIT_FIT, "Mode", "How to place the layer");
    /* BFA - paint layers: one name and tooltip per mode, so the icon-only buttons of the tool shelf (Fit, Fill,
     * Stretch, Center share this operator) do not all say "Fit to Canvas". Lost if reverted: four icons, one tooltip. */
    ot->get_name = [](wmOperatorType *ot, PointerRNA *ptr) -> std::string {
      if (ptr && RNA_struct_find_property(ptr, "mode")) {
        switch (RNA_enum_get(ptr, "mode")) {
          case ed::image_layers::LAYER_FIT_FILL:
            return "Fill Canvas";
          case ed::image_layers::LAYER_FIT_CENTER:
            return "Center on Canvas";
          case ed::image_layers::LAYER_FIT_STRETCH:
            return "Stretch to Canvas";
          default:
            break;
        }
      }
      return ot->name;
    };
    /* BFA - end */
  }
  WM_operatortype_append([](wmOperatorType *ot) {
    ot->name = "Set 2D Cursor";
    ot->idname = "IMAGE_OT_bfa_cursor_set";
    ot->description = "Set the 2D cursor of a layered image (View mode) to the mouse position";
    ot->invoke = ed::image_layers::bfa_cursor_set_invoke;
    ot->poll = ed::image_layers::bfa_cursor_set_poll;
    ot->flag = OPTYPE_INTERNAL;
  });
  {
    WM_operatortype_append([](wmOperatorType *ot) {
      static const EnumPropertyItem items[] = {
          {0, "CENTER", 0, "Cursor to Canvas Center", ""},
          {1, "ORIGIN", 0, "Cursor to Origin", "Lower left corner of the canvas"},
          {0, nullptr, 0, nullptr, nullptr},
      };
      ot->name = "Cursor to Canvas";
      ot->idname = "IMAGE_OT_bfa_cursor_to_canvas";
      ot->description = "Move the 2D cursor to the centre or the origin of the canvas";
      ot->exec = ed::image_layers::bfa_cursor_to_canvas_exec;
      ot->poll = ed::image_layers::bfa_cursor_poll;
      RNA_def_enum(ot->srna, "target", items, 0, "Target", "");
      /* BFA - paint layers: one name per target for the icon-only buttons of the tool shelf. */
      ot->get_name = [](wmOperatorType *ot, PointerRNA *ptr) -> std::string {
        if (ptr && RNA_struct_find_property(ptr, "target")) {
          return RNA_enum_get(ptr, "target") == 1 ? "Cursor to Origin" : "Cursor to Canvas Center";
        }
        return ot->name;
      };
      /* BFA - end */
    });
  }
  add(OT_layer_to_cursor, "IMAGE_OT_bfa_layer_to_cursor", true);
  add(OT_layer_cursor_to_layer, "IMAGE_OT_bfa_layer_cursor_to_layer", true);
  ot = add(OT_layer_flip, "IMAGE_OT_bfa_layer_flip", true);
  {
    static const EnumPropertyItem flip_items[] = {
        {0, "HORIZONTAL", 0, "Horizontal", "Mirror left and right"},
        {1, "VERTICAL", 0, "Vertical", "Mirror top and bottom"},
        {0, nullptr, 0, nullptr, nullptr},
    };
    RNA_def_enum(ot->srna, "direction", flip_items, 0, "Direction", "Which way to mirror");
    /* BFA - paint layers: one name per direction for the icon-only buttons (see the Fit operator). */
    ot->get_name = [](wmOperatorType *ot, PointerRNA *ptr) -> std::string {
      if (ptr && RNA_struct_find_property(ptr, "direction")) {
        return RNA_enum_get(ptr, "direction") == 1 ? "Flip Vertical" : "Flip Horizontal";
      }
      return ot->name;
    };
    /* BFA - end */
  }
  add(OT_layer_duplicate, "IMAGE_OT_bfa_layer_duplicate", true);
  add(OT_layer_delete, "IMAGE_OT_bfa_layer_delete", true);
  add(OT_layer_merge_down, "IMAGE_OT_bfa_layer_merge_down", true);
  ot = add(OT_layer_move, "IMAGE_OT_bfa_layer_move", true);
  RNA_def_int(ot->srna, "direction", 1, -1, 1, "Direction", "-1 down, 1 up", -1, 1);
  ot = add(OT_layer_set, "IMAGE_OT_bfa_layer_set", true);
  RNA_def_float(ot->srna,
                "opacity",
                1.0f,
                0.0f,
                1.0f,
                "Opacity",
                "How much of the layer shows over the layers below",
                0.0f,
                1.0f);
  RNA_def_int(ot->srna,
              "blend",
              0,
              0,
              40,
              "Blend",
              "How the layer is combined with the layers below, as a blend mode number",
              0,
              40);
  RNA_def_boolean(ot->srna, "visible", true, "Visible", "Show the layer in the picture");
  RNA_def_boolean(ot->srna, "locked", false, "Locked", "Protect the layer from painting");
  RNA_def_boolean(ot->srna,
                  "reference",
                  false,
                  "Reference",
                  "Show the layer in the editor but leave it out of the picture");
  RNA_def_string(ot->srna, "name", nullptr, 64, "Name", "Name of the layer");
  RNA_def_boolean(
      ot->srna, "make_active", false, "Make Active", "Make the layer the one that is painted on");
  RNA_def_float(ot->srna,
                "depth",
                0.0f,
                -1e6f,
                1e6f,
                "Depth",
                "Distance of the layer for clients that place layers in space, 0 = automatic",
                -1e3f,
                1e3f);
  RNA_def_float(ot->srna, "offset_x", 0.0f, -1e6f, 1e6f, "Offset X", "Pixels", -1e4f, 1e4f);
  RNA_def_float(ot->srna, "offset_y", 0.0f, -1e6f, 1e6f, "Offset Y", "Pixels", -1e4f, 1e4f);
  RNA_def_float(
      ot->srna, "scale", 1.0f, 1e-3f, 1e3f, "Scale", "About the layer centre", 0.01f, 10.0f);
  RNA_def_float(ot->srna,
                "scale_y",
                1.0f,
                1e-3f,
                1e3f,
                "Scale Y",
                "Vertical scale in the layer's own axes, when not set the layer is scaled uniformly",
                0.01f,
                10.0f);
  RNA_def_float(ot->srna,
                "rotation",
                0.0f,
                -1e3f,
                1e3f,
                "Rotation",
                "Radians, counter-clockwise",
                -6.3f,
                6.3f);
  ot = add(OT_layer_replace_pixels, "IMAGE_OT_bfa_layer_replace_pixels", true);
  RNA_def_string(ot->srna,
                 "source",
                 nullptr,
                 MAX_ID_NAME,
                 "Source",
                 "Name of the image to copy the pixels from");
  RNA_def_boolean(ot->srna,
                  "delete_source",
                  false,
                  "Delete Source",
                  "Delete the source image after copying (it was only a carrier of the pixels)");
  ot = add(OT_make_layered, "IMAGE_OT_bfa_make_layered", false);
  RNA_def_string(
      ot->srna, "name", nullptr, 64, "Name", "Name of the first layer, empty = Background");
  RNA_def_boolean(ot->srna,
                  "as_reference",
                  false,
                  "As Reference",
                  "Make the first layer a locked reference layer");
  RNA_def_boolean(ot->srna,
                  "paint_layer",
                  false,
                  "Paint Layer",
                  "Add an empty layer named Paint above the first and make it active");
  add(OT_layers_pack, "IMAGE_OT_bfa_layers_pack", false);
  ot = add(OT_layer_group_new, "IMAGE_OT_bfa_layer_group_new", false);
  RNA_def_string(ot->srna, "name", nullptr, 64, "Name", "Name of the new group, empty = Group");
  RNA_def_int(ot->srna,
              "above_index",
              -1,
              -1,
              511,
              "Above",
              "Put the group above this layer or inside this group, -1 = above the active layer",
              -1,
              511);
  RNA_def_boolean(ot->srna,
                  "sibling",
                  false,
                  "Sibling",
                  "When Above is a group: put the new group right above it on its own level "
                  "instead of inside it");
  add(OT_layers_bake, "IMAGE_OT_bfa_layers_bake", false);
  ot = add(OT_layer_move_to, "IMAGE_OT_bfa_layer_move_to", true);
  RNA_def_int(ot->srna,
              "target",
              0,
              0,
              511,
              "Target",
              "Layer or group the node is placed next to or into",
              0,
              511);
  {
    static const EnumPropertyItem location_items[] = {
        {0, "ABOVE", 0, "Above", "Above the target in the list"},
        {1, "BELOW", 0, "Below", "Below the target in the list"},
        {2, "INTO", 0, "Into", "On top inside the target group"},
        {0, nullptr, 0, nullptr, nullptr},
    };
    RNA_def_enum(ot->srna,
                 "location",
                 location_items,
                 0,
                 "Location",
                 "Where the node goes relative to the target");
  }
  ot = add(OT_undo_dump, "IMAGE_OT_bfa_undo_dump", false);
  RNA_def_string(ot->srna, "tag", nullptr, 64, "Tag", "Text written before the dump");
  RNA_def_string_file_path(ot->srna,
                           "filepath",
                           nullptr,
                           FILE_MAX,
                           "File Path",
                           "Text file to append to, empty = standard output");
}

}  // namespace blender
