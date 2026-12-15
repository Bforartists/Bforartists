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
 * Round 10: Delete, Duplicate, Move, New Group act on the SELECTED set (#in_selection, #selection_roots: the key `selected`
 * plus the active layer; a selected group acts once with its children) when they get no explicit `index`; Merge Selected
 * (`bfa_layer_merge_selected`) and the key operator `bfa_layer_key` (Ctrl+G / Ctrl+J / Shift+D / Delete / A / Alt+A, poll =
 * transform context) are new; #selection_share_toggle gives the eye / lock of a selected row to the whole selection. Every
 * one records its ONE layer step through #op_finish like the single-layer operators, so the undo design below holds unchanged.
 *
 * Data model: FORMAT.md in `_misc/spikes/paint-01-image-layers/`; the stack is read and written
 * through #stack_read / #stack_write (image_bfa_layers.cc), the native reader and writer. Python
 * writes the group in two places (the Layers add-on while an opacity slider is dragged, and its
 * OpenRaster import); the reader accepts what they write. Layer images
 * are named `.<flat name>.<layer name>`; the layer's display name is only the `name` key.
 * Operators carry no OPTYPE_UNDO: each pushes its own undo step (below). Every layer operator
 * refuses to run while another undo step is being built (a brush stroke or other modal tool):
 * starting a second step would replace the running one. Known limits: snapshots are keyed by
 * datablock NAME (a layer image renamed outside the panel is not restored), a step stores whole-tile
 * copies (see FINDINGS.md for the cost), mixed byte/float images are refused, an undo group
 * (`bfa_undo_group_*`) describes the stack of the flat of its first operator only.
 *
 * Undo design (one rule: every layer change is ONE complete, self-contained layer step):
 *  1. The step (type BFA_LAYER_OP, #Impl) stores the stack description of the flat before and after (all layer
 *     parameters, order, groups, active, version, extra keys: the parsed #Stack plus the layer image NAMES) and, per
 *     layer image it changed, created or freed, sparse tile snapshots before / after plus what is needed to make the
 *     image again (size, float, alpha mode, colour space). It never needs a memfile step to know its data.
 *  2. Decode puts that state back by itself, absolute not relative (#impl_apply): images that must exist are made
 *     (recreated BY NAME from the record, not kept alive: a memfile read gives every datablock a new address, the
 *     name is the only identity that survives), then the description, then images that must not exist are freed,
 *     then the pixels. It works in every mode, with Global Undo on or off, whoever called the operator (UI, script,
 *     macro, nested operator).
 *  3. The step is pushed complete by #push_step and never left open: no step_init is kept across operator
 *     boundaries, nothing is pushed from a poll or from drawing. The visible follower is the step of the undo type the
 *     context picks: memfile in Object Mode (it holds the other datablocks, the layer step is marked `skip`), the edit
 *     mesh / sculpt / pose ... step in those modes (layer step `skip`), nothing without such a type (Global Undo off
 *     in Object Mode): then the layer step is visible itself (decode un-applies it as the active step through
 *     UNDOTYPE_FLAG_DECODE_ACTIVE_STEP, and keeps it applied when it is the target). The follower only carries what
 *     the layer step does not know, so an Edit Mode walk never lands on a memfile step and drops the mode.
 *  4. Why the pending queue stays: a memfile step decoded AFTER a layer step re-reads the datablocks it finds
 *     changed and gives them blank buffers. Decode therefore applies the pixels at once and also notes them in
 *     #g_pending, #after_memfile_decode applies them again after the memfile read; #undo_begin (a hook at the start of
 *     every undo / redo) empties it, so it cannot outlive one.
 *  5. Transforms (Move / Rotate / Scale / Transform): the target with the description before is read when the
 *     transform starts; at confirm, in the convert type's after-transform callback, #layer_transform_complete pushes
 *     the complete step marked `skip` and NO follower (an Auto Apply is part of it: the resampled pixels are recorded
 *     in the same step). Cancel pushes nothing. The generic undo push of the finishing operator, named like it
 *     ("Move", "Transform" ...), is the visible follower: one Ctrl+Z per transform, and the redo panel / Adjust Last
 *     Operation find their step by the operator's own name. When no such push comes (`undo=False`, nested in another
 *     operator, a macro without UNDO) the layer step gets its OWN visible follower, like any layer operator (a `skip`
 *     step must never be the active one when the main loop runs, so "wait and merge with the next step" does not work).
 *     Consequence (checked by test_multi_undo_walk): an operator with UNDO that calls N layer transforms makes N + 1
 *     undo steps (one per transform plus its own), the intermediate ones being real states between the calls. The cage
 *     drag pushes its own follower from the gizmo tweak end. (Fix round 8: the earlier text here said "merges".)
 *  5b. Selection (fix round 8 item 3): the description before / after holds the `selected` flags, so the step knows the
 *     selection its operation acted on. A memfile read overwrites it afterwards, so decode records the wanted
 *     selection (#g_pending_selection) and #layer_ops_after_memfile_decode / #undo_end put it back. No step is pushed
 *     for a selection change itself. Colour Settings steps (item 4) keep the settings only, no pixel copy.
 *  6. Identity: images and the painting are found by `session_uid` first, by name second (a rename between a step and
 *     its undo, Global Undo off, must not lose them; a memfile read changes the uids, the names survive it). When the
 *     painting of a step cannot be found the step is not applied and a warning is reported, nothing is deleted.
 *  7. Cost of a step: sparse 256x256 tiles, all-zero tiles omitted, unchanged tiles shared with the "before"
 *     snapshot. A property change (move, rotate, opacity) stores no pixels; Flip stores the "before" snapshot only (the "after" state is that snapshot flipped).
 *
 * Session state (every static of this file, how it is reset): #g_layer_undo_type (set once at registration, no
 * state), #g_transform_running (reset by the transform end and by #reset_session_state), #g_pending and
 * #g_memfile_decoded (#undo_begin, and #reset_session_state), #g_group (the open undo group, #reset_session_state),
 * #g_last_row_activation (a time stamp, harmless), #g_lazy (#reset_session_state), the callback stores (static
 * registrations). #reset_session_state runs before a file load (BKE_CB_EVT_LOAD_PRE) and before the guarded allocator
 * is shut down (BKE_CB_EVT_EXIT_PRE), so no static holds guarded memory at exit.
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
#include "BKE_image_gpu.hh"
#include "BKE_lib_id.hh"
#include "BKE_main.hh"
#include "BKE_paint.hh"
#include "BKE_report.hh"
#include "BKE_screen.hh" /* BFA - paint layers (round 14): region runtime (gizmo map) */
#include "BKE_undo_system.hh"
#include "BLI_path_utils.hh"
#include "BLI_time.hh"

#include "DNA_ID.h"
#include "DNA_image_types.h"
#include "DNA_brush_types.h"
#include "DNA_scene_types.h"
#include "DNA_space_types.h"
#include "DNA_userdef_types.h"
#include "DNA_windowmanager_types.h"
#include "DNA_workspace_types.h"

#include "IMB_colormanagement.hh"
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
#include "WM_toolsystem.hh"
#include "WM_types.hh"

#include "ED_screen.hh"

#include "UI_interface_c.hh"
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

/** How to make a layer image again (undo of a delete, redo of a create): what the generated image needs. */
struct ImageInfo {
  bool valid = false;
  int w = 0, h = 0;
  bool is_float = false;
  short alpha_mode = IMA_ALPHA_STRAIGHT;
  std::string colorspace;
  /* BFA - paint layers (round 12): View as Render, part of the colour settings of the painting (see #ColorState). */
  bool view_as_render = false;
};

/** BFA - paint layers (round 12): the three colour settings of an image (Color Space, Alpha, View as Render), what the
 * Color section of the Layers tab edits for the flat and every layer image together. Lost: a colour step could not be undone. */
struct ColorState {
  std::string colorspace;
  short alpha_mode = IMA_ALPHA_STRAIGHT;
  bool view_as_render = false;
};

struct Rec {
  /** The datablock name at the time of the last look; the identity is #uid first (a rename by the user or a script
   * between the step and its undo must not lose the image), the name second (a memfile read gives every datablock a
   * new `session_uid`, the names survive it). Both are refreshed whenever the image is found. */
  mutable std::string name;
  mutable uint32_t uid = 0;
  /** Flip Horizontal (1) / Vertical (2): only the "before" snapshot is stored, the "after" state is that snapshot flipped
   * (a flip is its own inverse and exact), half the memory of a Flip. A parameter-only record (no snapshot at all) was
   * tried first and failed a long mixed walk: a memfile read that re-creates the image leaves nothing to rebuild it from. */
  short flip = 0;
  std::shared_ptr<Snap> pre, post;
  /** The image exists before / after the operation (a created image has no "before", a deleted one no "after"). */
  bool pre_exists = true;
  bool post_exists = true;
  ImageInfo info;
  /** Round 12: a Color Settings record also restores the colour settings of the image (before / after), the pixels
   * stay as they are (only their interpretation changes). */
  bool color = false;
  ColorState color_pre, color_post;
  /** BFA - paint layers (fix round 8 item 4): the record of a Color Settings step has settings only, no pixel snapshot (see
   * #Impl::add_color). Everything that walks the records for pixels skips it (it says nothing about the pixels). */
  bool color_only = false;
};

/** The stack description of a flat image: the parsed stack plus the NAMES of the layer images (a memfile undo gives
 * every datablock a new address, so pointers are not kept; the images are found again by name when the description
 * is restored). Holds no user of any image. */
struct LayerDesc {
  Stack stack;
  std::vector<std::string> image_names;
  /** Parallel to #image_names: the `session_uid` of the layer images (0 = none), see #Rec::uid. */
  std::vector<uint32_t> image_uids;
};

static std::shared_ptr<LayerDesc> desc_copy(const Image *flat)
{
  auto d = std::make_shared<LayerDesc>();
  if (!stack_read(flat, d->stack)) {
    return nullptr;
  }
  for (Layer &l : d->stack.layers) {
    d->image_names.push_back(l.image ? std::string(l.image->id.name + 2) : std::string());
    d->image_uids.push_back(l.image ? l.image->id.session_uid : 0);
    l.src = nullptr;
    l.image = nullptr;
  }
  return d;
}

static ImageInfo image_info_of(Image *im)
{
  ImageInfo info;
  ImBuf *ibuf = BKE_image_acquire_ibuf(im, nullptr, nullptr);
  if (ibuf && ibuf->x > 0 && ibuf->y > 0) {
    info.valid = true;
    info.w = ibuf->x;
    info.h = ibuf->y;
    info.is_float = ibuf->float_data() != nullptr;
    info.alpha_mode = im->alpha_mode;
    info.colorspace = im->colorspace_settings.name;
    info.view_as_render = (im->flag & IMA_VIEW_AS_RENDER) != 0;
  }
  BKE_image_release_ibuf(im, ibuf, nullptr);
  return info;
}

static ColorState color_state_of(const Image *im)
{
  ColorState c;
  c.colorspace = im->colorspace_settings.name;
  c.alpha_mode = im->alpha_mode;
  c.view_as_render = (im->flag & IMA_VIEW_AS_RENDER) != 0;
  return c;
}

/** BFA - paint layers (round 12): put the colour settings \a c on \a im WITHOUT freeing its buffers (the RNA update of
 * the Image does, which would blank a generated layer image: its pixels exist only in memory). Only the interpretation
 * changes: the name, the alpha mode, the flag, the colour space tag and alpha flags of the buffer, and the GPU texture
 * (the editor makes it again with the new colour space). Float buffers keep their values: for them the colour space says
 * what the numbers mean (scene linear by default), for 8-bit buffers it is the encoding of the bytes (sRGB by default).
 * Lost: Color Space / Alpha of a painting could not be changed without erasing the layers. */
static void image_apply_color(Image *im, const ColorState &c)
{
  if (!c.colorspace.empty()) {
    IMB_colormanagement_colorspace_settings_set(&im->colorspace_settings, c.colorspace.c_str());
  }
  im->alpha_mode = eImageAlphaMode(c.alpha_mode);
  SET_FLAG_FROM_TEST(im->flag, c.view_as_render, IMA_VIEW_AS_RENDER);
  ImBuf *ibuf = BKE_image_acquire_ibuf(im, nullptr, nullptr);
  if (ibuf) {
    if (ibuf->float_data()) {
      IMB_colormanagement_assign_float_colorspace(ibuf, im->colorspace_settings.name);
    }
    else {
      IMB_colormanagement_assign_byte_colorspace(ibuf, im->colorspace_settings.name);
    }
    ibuf->flags &= ~(ImBufFlags::AlphaPremul | ImBufFlags::AlphaChannelPacked | ImBufFlags::AlphaIgnore);
    switch (im->alpha_mode) {
      case IMA_ALPHA_PREMUL:
        ibuf->flags |= ImBufFlags::AlphaPremul;
        break;
      case IMA_ALPHA_CHANNEL_PACKED:
        ibuf->flags |= ImBufFlags::AlphaChannelPacked;
        break;
      case IMA_ALPHA_IGNORE:
        ibuf->flags |= ImBufFlags::AlphaIgnore;
        break;
      default:
        break;
    }
    IMB_partial_update_mark_full(ibuf);
  }
  BKE_image_release_ibuf(im, ibuf, nullptr);
  BKE_image_free_gpu_texture_caches(im);
  DEG_id_tag_update(&im->id, ID_RECALC_EDITORS);
}

struct Impl {
  std::vector<Rec> recs;
  size_t bytes = 0;
  /** The flat image of the operation and its stack description before / after (null before: it was not layered). The
   * step restores them itself, see the design at the top of this section. */
  mutable std::string desc_flat;
  mutable uint32_t flat_uid = 0;
  std::shared_ptr<LayerDesc> desc_before, desc_after;
  /** The step pushed a memfile step (Object Mode) as its visible follower. */
  bool follower_memfile = false;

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
    r.uid = im->id.session_uid;
    r.info = image_info_of(im);
    ImBuf *ibuf = BKE_image_acquire_ibuf(im, nullptr, nullptr);
    if (ibuf) {
      r.pre = snap_capture(ibuf, nullptr);
    }
    BKE_image_release_ibuf(im, ibuf, nullptr);
    recs.push_back(std::move(r));
  }
  /** Round 12: image whose colour settings the operation changes (the pixels do not change). */
  void add_color(Image *im)
  {
    /* BFA - paint layers (fix round 8 item 4): a record of colour settings holds NO pixel copy, only the settings before
     * (here) and after (#color_settings_commit's callers set #Rec::color_post). It used to go through #add_modified, which
     * copied every tile of every layer (5 MB for a 512 x 512 byte painting of 4 layers, 21 MB as float) for a change that
     * does not touch a pixel. The pixels of such an image come from the records of the OTHER steps (#pixel_repair and
     * #impl_apply skip a colour-only record). Lost if reverted: a Color Settings step costs as much as a full copy. */
    if (Rec *have = find(std::string(im->id.name + 2))) {
      have->color = true;
      have->color_pre = color_state_of(im);
      return;
    }
    Rec r;
    r.name = im->id.name + 2;
    r.uid = im->id.session_uid;
    r.info = image_info_of(im);
    r.color = true;
    r.color_only = true;
    r.color_pre = color_state_of(im);
    recs.push_back(std::move(r));
  }
  /** Image the operation flips in place: the "before" pixels are kept, "after" is derived (see #Rec::flip). */
  void add_flip(Image *im, const bool horizontal)
  {
    add_modified(im);
    find(std::string(im->id.name + 2))->flip = horizontal ? 1 : 2;
  }
  /** Image the operation is going to free: only the "before" state is kept. */
  void add_deleted(Image *im)
  {
    add_modified(im);
    find(std::string(im->id.name + 2))->post_exists = false;
  }
  /** Image the operation created: only the "after" state is kept (taken when the step is pushed). */
  void add_created(Image *im)
  {
    if (Rec *have = find(std::string(im->id.name + 2))) {
      /* A freed image of that name was replaced by a new one (apply with another size, replace pixels): one record,
       * the image exists before and after, with another size after. */
      have->post_exists = true;
      have->uid = im->id.session_uid;
      return;
    }
    Rec r;
    r.name = im->id.name + 2;
    r.uid = im->id.session_uid;
    r.pre_exists = false;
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

struct Pending {
  std::string name;
  std::shared_ptr<const Snap> snap;
  /** The snapshot is the state BEFORE a flip and the wanted state is the flipped one (1 horizontal, 2 vertical, 0 none). */
  short flip = 0;
};
/** The pixels the layer images must have after the memfile step that is decoded next, see the design. Cleared at
 * the start of every undo / redo (#undo_begin) so it can never outlive one. */
static std::vector<Pending> g_pending;
/** A memfile step was decoded during the undo / redo that is running (see #undo_end). */
static bool g_memfile_decoded = false;
/** Names of the layer images that had no pixel buffer right after a memfile read (the read re-created them, they start
 * blank) and of those #g_pending restored. Both emptied by #undo_begin. See #pixel_repair. */
static std::set<std::string> g_reread, g_restored;
static void pending_set(const std::string &name, const std::shared_ptr<const Snap> &snap, const short flip = 0)
{
  for (Pending &p : g_pending) {
    if (p.name == name) {
      p.snap = snap;
      p.flip = flip;
      return;
    }
  }
  g_pending.push_back({name, snap, flip});
}

/* BFA - paint layers (fix round 8 item 3): selection and undo.
 *
 * Design chosen: the layer step already stores the stack description before / after, and that description carries the
 * `selected` flags, so the step knows the selection the operation acted on. What was missing is the memfile case (Global
 * Undo on, Object Mode and Edit Mode): the layer step is decoded first and writes the selection, then the memfile read of the
 * target state overwrites every ID property of the painting with the selection of THAT memfile step, which was taken before
 * the user clicked or pressed A (a selection change makes no step). So the decode only RECORDS the selection it wants (the
 * last decoded step wins: for an undo the oldest undone step's "before", for a redo the newest redone step's "after") and the
 * hooks after the memfile read (#layer_ops_after_memfile_decode, #undo_end) put it on the painting. The structure of the
 * stack is already the right one then (the same hooks restored it), so the flags are matched by index and only when the
 * number of entries is equal. Not chosen: a step per selection change (an undo step for every Shift+click, A and Alt+A, and a
 * script that sets `selected` through RNA could never push one) or a selection stored in the memfile only (the Move
 * would come back with the selection of the click before it, not the one it acted on). No step is pushed, so the undo stack
 * stays as valid as before (an active step is never a skip step). Session state, emptied by #undo_begin. */
static Image *find_image(Main *bmain, const char *name);

struct PendingSelection {
  std::string flat;
  std::shared_ptr<LayerDesc> desc;
};
static std::vector<PendingSelection> g_pending_selection;

static void pending_selection_set(const std::string &flat, const std::shared_ptr<LayerDesc> &desc)
{
  if (!desc) {
    return;
  }
  for (PendingSelection &p : g_pending_selection) {
    if (p.flat == flat) {
      p.desc = desc;
      return;
    }
  }
  g_pending_selection.push_back({flat, desc});
}

/* BFA - paint layers (fix round 9 item 1): the layer image that came back as the flat itself.
 *
 * Mechanism (measured on build 84f4e4c476e, 8 of 8 failures: raw pointer == address of the temporary block of the flat ==
 * address of the freed layer image): an operator frees a layer image (Apply Transform, Delete, Merge ...). The memfile of the
 * step BEFORE it holds the flat with an ID property `image` that still carries the ADDRESS the layer image had when the
 * memfile was written. On undo the read puts the flat into a temporary block first (read_libblock_undo_restore_at_old_address),
 * and malloc may hand out exactly the address of the image that was just freed (both are Image blocks, same size). The self
 * reference remap of the swap (BKE_lib_id_swap_full) then rewrites every raw pointer that equals the temporary block to the
 * old address of the flat, so the not yet linked `image` pointer of the layer becomes the flat. A layer whose image is the
 * flat itself (or none, for a layer that is not a group) can never be valid: the flat is the output of the stack, never one of
 * its inputs. The same can happen on redo (the image the redo made exists in the memfile at an address that is now free and
 * reused). It needs the freed address to be reused, so it was seen in about 5 percent of the undos after a delete, never when
 * a fake user kept the image alive.
 *
 * Repair, from what the layer undo step reliably has: the wanted description of the painting (#g_pending_selection, the
 * state the decoded steps lead to: the oldest undone step's "before", the newest redone step's "after") names the image of
 * every entry (#LayerDesc::image_names). It is matched BY INDEX when the stack has as many entries as the description (the
 * memfile of the target and the description describe the same state); several deleted layers, groups and duplicated layers
 * with the same display name are all right then, image datablock names are unique. With another number of entries the
 * layer NAME picks, only when it is unambiguous. A painting that no decoded layer step describes (the image was freed by
 * something that left no step) gets the one orphan image named like the layer, when there is exactly one. Anything else is
 * reported and left as it is. Lost if removed: Ctrl+Z after Apply / Delete shows the flat as a layer, ~5 percent of the time.
 * Not changed: Global Undo off in Object Mode never reads a memfile, so the pointer is never raw there. */
static void layer_image_repair(Main *bmain)
{
  for (Image &flat : bmain->images) {
    Stack st;
    if (flat.id.properties == nullptr || !stack_read(&flat, st)) {
      continue;
    }
    std::vector<int> bad;
    for (int i = 0; i < int(st.layers.size()); i++) {
      const Layer &e = st.layers[i];
      if (!e.is_group && (e.image == nullptr || e.image == &flat)) {
        bad.push_back(i);
      }
    }
    if (bad.empty()) {
      continue;
    }
    const std::string flat_name = flat.id.name + 2;
    const LayerDesc *desc = nullptr;
    for (const PendingSelection &p : g_pending_selection) {
      if (p.flat == flat_name) {
        desc = p.desc.get();
      }
    }
    std::set<const Image *> used;
    for (const Layer &e : st.layers) {
      if (e.image && e.image != &flat) {
        used.insert(e.image);
      }
    }
    bool changed = false;
    bool unresolved = false;
    for (const int i : bad) {
      Image *found = nullptr;
      if (desc && desc->stack.layers.size() == st.layers.size() && size_t(i) < desc->image_names.size() &&
          !desc->image_names[i].empty())
      {
        found = find_image(bmain, desc->image_names[i].c_str());
      }
      else if (desc) {
        /* Another number of entries: the display name, only when exactly one entry of the description has it. */
        int hits = 0;
        size_t at = 0;
        for (size_t k = 0; k < desc->stack.layers.size(); k++) {
          if (!desc->stack.layers[k].is_group && desc->stack.layers[k].name == st.layers[i].name &&
              k < desc->image_names.size() && !desc->image_names[k].empty())
          {
            hits++;
            at = k;
          }
        }
        if (hits == 1) {
          found = find_image(bmain, desc->image_names[at].c_str());
        }
      }
      else if (st.layers[i].image == &flat) {
        /* No step describes this painting: the one image named after the layer that nothing else uses. A null image alone is
         * legal (a deleted layer image leaves its slot), only the flat itself is certainly wrong. */
        const std::string base = "." + flat_name + "." + st.layers[i].name;
        Image *only = nullptr;
        int hits = 0;
        for (Image &im : bmain->images) {
          const std::string nm = im.id.name + 2;
          const bool named = nm == base || (nm.size() == base.size() + 4 && nm.compare(0, base.size(), base) == 0 &&
                                            nm[base.size()] == '.');
          if (named && &im != &flat && used.count(&im) == 0) {
            only = &im;
            hits++;
          }
        }
        if (hits == 1) {
          found = only;
        }
      }
      if (found && found != &flat && used.count(found) == 0) {
        st.layers[i].image = found;
        used.insert(found);
        changed = true;
      }
      else if (found && found != &flat && desc) {
        /* Shared on purpose (Image.copy): the description says so. */
        st.layers[i].image = found;
        changed = true;
      }
      else {
        unresolved = true;
      }
    }
    if (changed) {
      stack_write(&flat, st);
      DEG_id_tag_update(&flat.id, 0);
    }
    if (unresolved) {
      fprintf(stderr, "BFA layer undo: a layer of '%s' has no image after the undo and none could be found\n", flat_name.c_str());
    }
  }
}
/* BFA - end */

/** Puts the recorded selections on the paintings (see above). Idempotent, a painting that is gone or has another number of
 * entries is left alone. */
static void pending_selection_apply(Main *bmain)
{
  /* BFA - paint layers (fix round 9 item 1): the layer images first, see #layer_image_repair. */
  layer_image_repair(bmain);
  /* BFA - end */
  for (const PendingSelection &p : g_pending_selection) {
    Image *flat = find_image(bmain, p.flat.c_str());
    Stack st;
    if (flat == nullptr || !stack_read(flat, st) || st.layers.size() != p.desc->stack.layers.size()) {
      continue;
    }
    /* The active layer counts as selected, so it is part of "the selection the operation acted on" (a memfile read also
     * rolls `active` back to the value of the older step). */
    bool differs = st.active != p.desc->stack.active;
    st.active = p.desc->stack.active;
    for (size_t i = 0; i < st.layers.size(); i++) {
      differs = differs || st.layers[i].selected != p.desc->stack.layers[i].selected;
      st.layers[i].selected = p.desc->stack.layers[i].selected;
    }
    if (differs) {
      stack_write(flat, st);
      DEG_id_tag_update(&flat->id, 0);
    }
  }
}
/* BFA - end */

static Image *find_image(Main *bmain, const char *name)
{
  return reinterpret_cast<Image *>(BKE_libblock_find_name(bmain, ID_IM, name));
}

/** The image of a record: by `session_uid` first, then by name (see #Rec::uid). */
static Image *find_image_ref(Main *bmain, const uint32_t uid, const std::string &name)
{
  if (uid != 0) {
    for (Image &im : bmain->images) {
      if (im.id.session_uid == uid) {
        return &im;
      }
    }
  }
  return find_image(bmain, name.c_str());
}

/** Mirrors the pixels of \a im about the vertical (horizontal flip) or horizontal axis through its centre. */
static bool flip_pixels(Image *im, const bool horizontal)
{
  ImBuf *ibuf = BKE_image_acquire_ibuf(im, nullptr, nullptr);
  if (ibuf == nullptr || ibuf->channels != 4 || ibuf->x < 1 || ibuf->y < 1 ||
      (ibuf->float_data() == nullptr && ibuf->byte_data() == nullptr))
  {
    BKE_image_release_ibuf(im, ibuf, nullptr);
    return false;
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
  BKE_image_release_ibuf(im, ibuf, nullptr);
  return true;
}

/** A layer image made again from its record (same rules as #new_layer_image). Pixels are applied by the caller. */
static Image *image_recreate(Main *bmain, const Rec &r)
{
  if (!r.info.valid) {
    return nullptr;
  }
  const float transparent[4] = {0.0f, 0.0f, 0.0f, 0.0f};
  Image *im = BKE_image_add_generated(bmain,
                                      r.info.w,
                                      r.info.h,
                                      r.name.c_str(),
                                      32,
                                      r.info.is_float,
                                      IMA_GENTYPE_BLANK,
                                      transparent,
                                      false,
                                      false,
                                      false);
  if (im == nullptr) {
    return nullptr;
  }
  im->alpha_mode = eImageAlphaMode(r.info.alpha_mode);
  SET_FLAG_FROM_TEST(im->flag, r.info.view_as_render, IMA_VIEW_AS_RENDER); /* BFA - round 12 */
  /* BFA - paint layers (fix round 8 item 2): ROOT CAUSE of "a layer image made again by undo / redo comes back in the default
   * colour space". #ColorManagedColorspaceSettings holds TWO fields, `name` and `interop_id`, and the colour management code
   * resolves the space from the interop id first when a datablock is read back (memfile undo / redo, also behind the mode steps
   * of Edit Mode). Copying only the name left the interop id of the default space (sRGB), so the image came back as sRGB although
   * its name said Non-Color; images that went through the RNA setter (which sets both) survived, which hid it. The one setter
   * #IMB_colormanagement_colorspace_settings_set writes both. Lost if reverted: the layers of a painting that is not in the
   * default colour space change colour space on undo / redo. */
  if (!r.info.colorspace.empty() && !STREQ(im->colorspace_settings.name, r.info.colorspace.c_str())) {
    IMB_colormanagement_colorspace_settings_set(&im->colorspace_settings, r.info.colorspace.c_str());
    BKE_image_signal(bmain, im, nullptr, IMA_SIGNAL_FREE);
  }
  /* BFA - end */
  /* The stack property owns the only user. */
  id_us_min(&im->id);
  r.uid = im->id.session_uid;
  r.name = im->id.name + 2;
  return im;
}

/** Puts the layer stack of the flat and the images the step touched into the state before or after the operation.
 * Order matters: images that must exist are made first (the description names them), then the description, then the
 * images that must not exist are freed (nothing refers to them any more), then the pixels. Idempotent. */
/** Repair after an undo (see #undo_end): the names and flats that a newer step already settled, and what the
 * repair has to leave alone (the images that survived are right, only missing ones are made again). */
struct Repair {
  std::set<std::string> names, flats;
};

static void impl_apply(
    bContext *C, Main *bmain, const Impl &impl, const bool to_after, Repair *repair = nullptr)
{
  /* The painting first: when it cannot be found (deleted, or renamed beyond a name fallback) nothing is created,
   * freed or written, an image of a painting that was not found must never be deleted. */
  Image *flat = impl.desc_flat.empty() ? nullptr : find_image_ref(bmain, impl.flat_uid, impl.desc_flat);
  if (!impl.desc_flat.empty() && flat == nullptr) {
    /* Nothing is created, freed or written. The pixels of the images are still queued by name for the memfile step that
     * follows (Object Mode): that step brings the painting back (the undo of "Pull Render into no image" removed it, the
     * redo has to make it again) and its images start blank. Without such a step the painting is simply gone (deleted
     * since): reported, not applied. */
    if (repair == nullptr) {
      for (const Rec &r : impl.recs) {
        const std::shared_ptr<Snap> &sn = (to_after && r.flip == 0) ? r.post : r.pre;
        if (sn && (to_after ? r.post_exists : r.pre_exists)) {
          pending_set(r.name, sn, (to_after && r.flip != 0) ? r.flip : 0);
        }
      }
      if (!impl.follower_memfile) {
        fprintf(stderr, "BFA layer undo: the painting '%s' was not found, this step is not applied\n", impl.desc_flat.c_str());
        BKE_report(CTX_wm_reports(C), RPT_WARNING, "Layer undo: the painting of this step was not found, it is left as it is");
      }
    }
    return;
  }
  if (flat) {
    impl.desc_flat = flat->id.name + 2;
    impl.flat_uid = flat->id.session_uid;
  }
  std::set<std::string> remade;
  for (const Rec &r : impl.recs) {
    if (r.color_only || !(to_after ? r.post_exists : r.pre_exists) || (repair && repair->names.count(r.name))) {
      continue;
    }
    const std::shared_ptr<Snap> &sn = to_after ? r.post : r.pre;
    Image *cur = find_image_ref(bmain, r.uid, r.name);
    if (cur && sn) {
      /* An operation that resamples a layer (apply, fit) leaves an image of another size or type under the same
       * name: it is made again with the size of the target state (the description is written below). */
      const ImageInfo have = image_info_of(cur);
      if (!have.valid || have.w != sn->w || have.h != sn->h || have.is_float != sn->is_float) {
        BKE_id_delete(bmain, cur);
        cur = nullptr;
      }
    }
    if (cur == nullptr) {
      Rec made = r;
      if (sn) {
        made.info.w = sn->w;
        made.info.h = sn->h;
        made.info.is_float = sn->is_float;
        made.info.valid = true;
      }
      if (image_recreate(bmain, made)) {
        r.uid = made.uid;
        r.name = made.name;
        remade.insert(r.name);
      }
    }
    else {
      r.uid = cur->id.session_uid;
      r.name = cur->id.name + 2;
    }
  }
  const std::shared_ptr<LayerDesc> &desc = to_after ? impl.desc_after : impl.desc_before;
  if (flat && !(repair && repair->flats.count(impl.desc_flat))) {
    if (desc) {
      Stack st = desc->stack;
      for (size_t i = 0; i < st.layers.size() && i < desc->image_names.size(); i++) {
        st.layers[i].image = desc->image_names[i].empty() ?
                                 nullptr :
                                 find_image_ref(bmain,
                                                i < desc->image_uids.size() ? desc->image_uids[i] : 0,
                                                desc->image_names[i]);
        st.layers[i].src = nullptr;
      }
      stack_write(flat, st);
      if (!repair) {
        pending_selection_set(impl.desc_flat, desc); /* item 3: put on the painting after a memfile read */
      }
    }
    else if (IDProperty *bfa = IDP_GetPropertyFromGroup(flat->id.properties, "bfa_paint")) {
      IDP_FreeFromGroup(flat->id.properties, bfa);
    }
  }
  for (const Rec &r : impl.recs) {
    if (!(to_after ? r.post_exists : r.pre_exists) && !(repair && repair->names.count(r.name))) {
      if (Image *im = find_image_ref(bmain, r.uid, r.name)) {
        BKE_id_delete(bmain, im);
      }
    }
  }
  for (const Rec &r : impl.recs) {
    /* a Flip record has only the "before" snapshot: the "after" state is that snapshot, flipped */
    const std::shared_ptr<Snap> &sn = (to_after && r.flip == 0) ? r.post : r.pre;
    if (!(to_after ? r.post_exists : r.pre_exists) || !sn || (repair && !remade.count(r.name))) {
      continue;
    }
    const short flip = (to_after && r.flip != 0) ? r.flip : 0;
    if (Image *im = find_image_ref(bmain, r.uid, r.name)) {
      if (!image_apply_snap(im, *sn) || (flip != 0 && !flip_pixels(im, flip == 1))) {
        fprintf(stderr, "BFA layer undo: could not apply snapshot to '%s'\n", r.name.c_str());
      }
      pending_set(r.name, sn, flip);
    }
  }
  /* Round 12: the colour settings of an image of a Color Settings step (the pixels are right already, only their
   * meaning is put back). Skipped for an image the repair already settled. */
  for (const Rec &r : impl.recs) {
    if (r.color && (to_after ? r.post_exists : r.pre_exists) &&
        (r.color_only || !(repair && repair->names.count(r.name))))
    {
      if (Image *im = find_image_ref(bmain, r.uid, r.name)) {
        image_apply_color(im, to_after ? r.color_post : r.color_pre);
      }
    }
  }
  if (repair) {
    for (const Rec &r : impl.recs) {
      if (!r.color_only) {
        repair->names.insert(r.name);
      }
    }
    repair->flats.insert(impl.desc_flat);
  }
  if (flat) {
    mark_out_of_date(flat);
    DEG_id_tag_update(&flat->id, 0);
    WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, flat);
    request_lazy_refresh(C);
  }
}

static void step_encode_init(bContext * /*C*/, UndoStep *us_p)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  us->impl = MEM_new<Impl>(__func__);
}

/** Called by BKE_undosys_step_push: takes the "after" state (the pixels of the images the operation created or
 * rewrote, the stack description) and publishes the byte size. */
static bool step_encode(bContext * /*C*/, Main *bmain, UndoStep *us_p)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  Impl &impl = *us->impl;
  for (Rec &r : impl.recs) {
    Image *im = find_image_ref(bmain, r.uid, r.name);
    if (im == nullptr) {
      r.post_exists = false;
      continue;
    }
    r.name = im->id.name + 2;
    r.uid = im->id.session_uid;
    if (r.color) {
      r.color_post = color_state_of(im);
    }
    if (r.color_only) {
      continue; /* settings only, no pixels (item 4) */
    }
    if (r.flip != 0) {
      continue; /* the "after" state is derived from the "before" snapshot */
    }
    if (!r.post_exists) {
      continue; /* freed by the operation, nothing to keep (an image of that name made later is not ours) */
    }
    r.info = r.info.valid ? r.info : image_info_of(im);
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
  Image *flat = impl.desc_flat.empty() ? nullptr : find_image_ref(bmain, impl.flat_uid, impl.desc_flat);
  if (flat) {
    impl.desc_flat = flat->id.name + 2;
    impl.flat_uid = flat->id.session_uid;
  }
  impl.desc_after = flat ? desc_copy(flat) : nullptr;
  /* In Object Mode the visible follower is a memfile step: the undo system pushes it right after this one and
   * marks this one `skip`. The step itself is complete either way. */
  us->step.use_memfile_step = impl.follower_memfile;
  us->step.is_applied = true;
  return true;
}

static void step_decode(
    bContext *C, Main *bmain, UndoStep *us_p, const eUndoStepDir dir, bool is_final)
{
  LayerOpStep *us = reinterpret_cast<LayerOpStep *>(us_p);
  if (dir == STEP_UNDO && is_final && !us_p->skip) {
    /* The target is the state AFTER this step (it is the visible step, no follower): already in place. */
    return;
  }
  impl_apply(C, bmain, *us->impl, dir == STEP_REDO);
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
  /* An undo from a layer step that is the active one has to un-apply that very step (only when it is visible
   * itself, see the design); the same flag as the image paint undo. */
  ut->flags = UNDOTYPE_FLAG_DECODE_ACTIVE_STEP;
  ut->step_size = sizeof(LayerOpStep);
  g_layer_undo_type = ut;
}

/** Push the layer step, complete: description + pixels of what it changed, created or freed.
 *
 * The visible follower is the step of the undo type the context picks (memfile in Object Mode, the edit mesh step in
 * Edit Mode, ...), which restores everything the layer step does not know. Without such a type (Global Undo off in
 * Object Mode) the layer step is visible itself.
 *
 * \a follower_by_caller: the caller is an operator that ends right after this and makes its own generic undo push (a
 * Move / Rotate / Scale / Transform of a layer): only the layer step is pushed, marked `skip`, and that generic push,
 * named like the operator, is its visible follower. Without such a generic push (`undo=False`, nested in another
 * operator, a macro without UNDO) the caller passes false and the layer step gets its own visible follower: a `skip` step
 * that waits for the next step is impossible (the main loop needs a valid, not-skipped active step), see design item 5.
 * Returns the step's data size. */
static size_t push_step(bContext *C, const char *name, Impl &impl, const bool follower_by_caller = false)
{
  UndoStack *ustack = ED_undo_stack_get();
  if (ustack == nullptr || g_layer_undo_type == nullptr || ustack->step_init != nullptr) {
    return 0;
  }
  const UndoType *follow = BKE_undosys_type_from_context(C);
  if (follow == BKE_UNDOSYS_TYPE_SCULPT && !(U.uiflag & USER_GLOBALUNDO)) {
    /* Global Undo off in Sculpt Mode: a follower of the sculpt type pushed without any sculpt data chains with the
     * real sculpt steps, whose undo then walks the layer steps out of phase (reviewer walk, SCULPT + Global Undo
     * off). The layer step is visible itself there, between the sculpt steps, like in Object Mode. */
    follow = nullptr;
  }
  if (ustack->steps.is_empty() ||
      (follow == nullptr && (ustack->step_active == nullptr || ustack->step_active->type == BKE_UNDOSYS_TYPE_MEMFILE)))
  {
    /* Global Undo off: below the first layer step is nothing, or only the "Original" memfile step of the file load,
     * and an undo from the first layer step would load THAT: everything made since (the painting itself) would
     * vanish. An empty layer step (same description before and after) is the state the first operation starts from.
     * The file-load memfile step below it is marked `skip`: Ctrl+Z at the bottom then finds no step to go to and does
     * nothing, like plain Blender, and the session cannot be undone away. */
    if (ustack->step_active && ustack->step_active->type == BKE_UNDOSYS_TYPE_MEMFILE &&
        ustack->step_active->prev == nullptr)
    {
      ustack->step_active->skip = true;
    }
    Impl base;
    base.desc_flat = impl.desc_flat;
    base.flat_uid = impl.flat_uid;
    base.desc_before = impl.desc_before;
    UndoStep *bs = BKE_undosys_step_push_init_with_type(ustack, C, "Original", g_layer_undo_type);
    *reinterpret_cast<LayerOpStep *>(bs)->impl = std::move(base);
    BKE_undosys_step_push(ustack, C, "Original", UndoEncodeHints::None);
    /* its "after" is the state the operation started from, not what the encode just read */
    reinterpret_cast<LayerOpStep *>(bs)->impl->desc_after = reinterpret_cast<LayerOpStep *>(bs)->impl->desc_before;
  }
  impl.follower_memfile = follow != nullptr && follow == BKE_UNDOSYS_TYPE_MEMFILE && !follower_by_caller;
  UndoStep *us = BKE_undosys_step_push_init_with_type(ustack, C, name, g_layer_undo_type);
  LayerOpStep *ls = reinterpret_cast<LayerOpStep *>(us);
  *ls->impl = std::move(impl);
  BKE_undosys_step_push(ustack, C, name, UndoEncodeHints::None);
  UndoStep *ours = us;
  const size_t size = ours->data_size;
  if (follow != nullptr && !ls->impl->follower_memfile) {
    ours->skip = true;
    if (!follower_by_caller) {
      BKE_undosys_step_push_with_type(ustack, C, name, UndoEncodeHints::None, follow);
    }
  }
  BKE_undosys_stack_limit_steps_and_memory_defaults(ustack);
  WM_file_tag_modified();
  return size;
}

/** After an undo / redo that decoded a memfile step: a layer image the memfile read re-created (it has no pixel buffer right
 * after the read, see #g_reread) starts blank, its pixels live in no memfile. The layer steps in the path restore the
 * images they decoded (#g_pending), but an undo whose path holds no layer step, such as a sculpt step undone onto the memfile
 * below an Apply, gets the images blank (found by the matrix walk: Apply, a sculpt step, undo, undo). The state of an
 * image at the active step is known from the records: the "after" of the newest layer step at or below the active step
 * that touched it, else the "before" of the first one above it. Only those images are written, and not the ones a layer step of
 * this undo restored, so an ordinary undo costs a look at the records. */
static void pixel_repair(bContext *C, Main *bmain, const UndoStep *at)
{
  std::vector<LayerOpStep *> below, above;
  for (const UndoStep *us = at; us; us = us->prev) {
    if (us->type == g_layer_undo_type) {
      below.push_back(const_cast<LayerOpStep *>(reinterpret_cast<const LayerOpStep *>(us)));
    }
  }
  for (const UndoStep *us = at->next; us; us = us->next) {
    if (us->type == g_layer_undo_type) {
      above.push_back(const_cast<LayerOpStep *>(reinterpret_cast<const LayerOpStep *>(us)));
    }
  }
  std::set<std::string> done;
  bool wrote = false;
  auto visit = [&](LayerOpStep *ls, const bool after) {
    for (const Rec &r : ls->impl->recs) {
      if (r.color_only || done.count(r.name) || !(after ? r.post_exists : r.pre_exists)) {
        continue; /* a colour-only record says nothing about the pixels: the next older record of the image does */
      }
      done.insert(r.name);
      if (!g_reread.count(r.name) || g_restored.count(r.name)) {
        continue; /* the image kept its buffer (or a layer step of this undo already restored it) */
      }
      Image *im = find_image(bmain, r.name.c_str());
      const std::shared_ptr<Snap> &sn = (after && r.flip == 0) ? r.post : r.pre;
      if (im == nullptr || !sn) {
        continue;
      }
      const short flip = (after && r.flip != 0) ? r.flip : 0;
      if (image_apply_snap(im, *sn) && (flip == 0 || flip_pixels(im, flip == 1))) {
        wrote = true;
      }
      /* every record of this image follows its new uid */
      for (std::vector<LayerOpStep *> *list : {&below, &above}) {
        for (LayerOpStep *other : *list) {
          for (const Rec &o : other->impl->recs) {
            if (o.name == r.name) {
              o.uid = im->id.session_uid;
            }
          }
        }
      }
    }
  };
  for (LayerOpStep *ls : below) {
    visit(ls, true);
  }
  for (LayerOpStep *ls : above) { /* nearest first: the first step above the active one that touched the image */
    visit(ls, false);
  }
  if (wrote) {
    for (Image &flat : bmain->images) {
      if (flat.id.properties != nullptr && is_layered(&flat)) {
        mark_out_of_date(&flat);
        DEG_id_tag_update(&flat.id, 0);
      }
    }
    request_lazy_refresh(C);
  }
}

/** After an undo / redo that ended on a step that is not a memfile step (Edit Mode, sculpt ...): decoding a mode
 * step makes the undo system load the previous memfile first (so its datablocks resolve), which rolls the
 * `bfa_paint` properties back to the state of THAT memfile step and drops layer images made since. The layer steps
 * between that memfile step and the active step are not decoded again, so exactly those are replayed here, newest
 * first: per flat the description after its newest layer step in that window, and the images that are missing or have
 * the wrong size. The window ends at the nearest memfile step below the active step, which is the one the undo
 * system loaded, so older steps, other paintings and changes a script made before that memfile step are never
 * touched, and the cost is the length of the window, not of the history. Surviving images are right as they are (the
 * memfile read keeps them), so no pixel is copied for them. Lost: undo in Edit Mode shows stale or missing layers. */
void undo_end(bContext *C)
{
  UndoStack *ustack = ED_undo_stack_get();
  Main *bmain = CTX_data_main(C);
  /* BFA - paint layers (fix round 8 item 3): also after the Edit Mode repair below, which replays older steps. */
  struct SelectionGuard {
    Main *bmain;
    ~SelectionGuard()
    {
      pending_selection_apply(bmain);
    }
  } selection_guard{bmain};
  /* BFA - end */
  if (ustack == nullptr || ustack->step_active == nullptr || g_layer_undo_type == nullptr || !g_memfile_decoded) {
    /* Only an undo that loaded a memfile rolled the stacks back. */
    return;
  }
  if (ustack->step_active->type == BKE_UNDOSYS_TYPE_MEMFILE) {
    return;
  }
  Repair repair;
  for (UndoStep *us = ustack->step_active; us && us->type != BKE_UNDOSYS_TYPE_MEMFILE; us = us->prev) {
    if (us->type == g_layer_undo_type) {
      impl_apply(C, bmain, *reinterpret_cast<LayerOpStep *>(us)->impl, true, &repair);
    }
  }
  /* BFA - paint layers (fix round 8 items 2 + 4): a colour-only record is replayed while the steps are walked newest first,
   * but the image it names can be made by an OLDER step of the same walk (its New Layer), after the colour record was
   * visited. So the colour settings are put on the images again, oldest step first, where they differ. */
  std::vector<LayerOpStep *> window;
  for (UndoStep *us = ustack->step_active; us && us->type != BKE_UNDOSYS_TYPE_MEMFILE; us = us->prev) {
    if (us->type == g_layer_undo_type) {
      window.push_back(reinterpret_cast<LayerOpStep *>(us));
    }
  }
  for (auto it = window.rbegin(); it != window.rend(); ++it) {
    for (const Rec &r : (*it)->impl->recs) {
      if (!r.color || !r.post_exists) {
        continue;
      }
      if (Image *im = find_image_ref(bmain, r.uid, r.name)) {
        const ColorState have = color_state_of(im);
        if (have.colorspace != r.color_post.colorspace || have.alpha_mode != r.color_post.alpha_mode ||
            have.view_as_render != r.color_post.view_as_render)
        {
          image_apply_color(im, r.color_post);
        }
      }
    }
  }
  /* BFA - end */
}

void undo_begin()
{
  layer_runtime_shear_clear(); /* BFA - paint layers (fix round 9 item 6): a runtime shear never outlives an undo step */
  g_memfile_decoded = false;
  g_reread.clear();
  g_restored.clear();
  g_pending.clear();
  g_pending_selection.clear(); /* BFA - fix round 8 item 3 */
}

/* Applies the pixels the layer steps decoded in this undo / redo left in #g_pending, after a memfile step was
 * decoded (it re-creates the changed datablocks with blank buffers), then marks the layered flats out of date when
 * pixels were put back (the stack signature cannot tell). Changed parameters or a regenerated buffer are found by
 * #is_out_of_date in #after_memfile_undo.
 */
static void layer_ops_after_memfile_decode(bContext *C, Main *bmain, const UndoStep *memfile_step)
{
  if (bmain == nullptr) {
    return;
  }
  g_memfile_decoded = true;
  pending_selection_apply(bmain); /* BFA - fix round 8 item 3: the memfile read just overwrote the selection */
  /* before anything acquires a buffer: an image the read re-created has none yet */
  for (Image &flat : bmain->images) {
    Stack st;
    if (flat.id.properties == nullptr || !stack_read(&flat, st)) {
      continue;
    }
    for (const Layer &e : st.layers) {
      if (e.image) {
        /* cached only: looking must not create the buffer (BKE_image_has_ibuf would) */
        void *lock = nullptr;
        ImBuf *cached = BKE_image_acquire_ibuf_gpu(e.image, nullptr, &lock, nullptr, true);
        BKE_image_release_ibuf(e.image, cached, lock);
        if (cached == nullptr) {
          g_reread.insert(e.image->id.name + 2);
        }
      }
    }
  }
  for (const Pending &p : g_pending) {
    g_restored.insert(p.name);
  }
  const bool applied_pixels = !g_pending.empty();
  for (const Pending &p : g_pending) {
    Image *im = find_image(bmain, p.name.c_str());
    if (im && p.snap && (!image_apply_snap(im, *p.snap) || (p.flip != 0 && !flip_pixels(im, p.flip == 1)))) {
      fprintf(stderr, "BFA layer undo: could not apply snapshot to '%s'\n", p.name.c_str());
    }
  }
  g_pending.clear();
  /* the images this read re-created and no layer step of this undo restored: their pixels from the records, NOW, before
   * the steps that follow in the path (a stroke's tiles) write on top of them */
  if (memfile_step != nullptr && !g_reread.empty()) {
    pixel_repair(C, bmain, memfile_step);
  }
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

/** Poll of every layer operator. Reads state only: a poll also runs while a region is drawn, no undo step is ever
 * pushed from here. */
static bool layer_ops_poll(bContext *C)
{
  /* BFA - paint layers: not while the layer cage is being dragged (the drag addresses its layer by
   * identity, a delete or reorder in between would still be survivable, but one drag is one step). */
  if (layer_gizmo_tweaking() || g_transform_running) {
    CTX_wm_operator_poll_msg_set(C, "Finish the transform first");
    return false;
  }
  return !undo_step_busy(C);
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

/** The layer tools are only offered for a layered image (View and Paint mode). The active tool of an area stays when
 * the editor switches to a plain image, which then ran a layer tool with the UV gizmo and keymap of a mesh image: it
 * falls back to the default tool of the mode. Called from the refresh of the Image Editor (an image change asks for
 * one), never from drawing. */
void tool_fallback_if_not_layered(const bContext *C, ScrArea *area)
{
  SpaceImage *sima = area ? area->spacedata.first_as<SpaceImage>() : nullptr;
  if (sima == nullptr || !ELEM(sima->mode, SI_MODE_VIEW, SI_MODE_PAINT)) {
    return;
  }
  const Image *ima = ED_space_image(sima);
  if (ima != nullptr && is_layered(ima)) {
    return;
  }
  WorkSpace *workspace = CTX_wm_workspace(C);
  if (workspace == nullptr) {
    return;
  }
  /* The active tool belongs to the workspace and mode, not to this editor: another Image Editor of the workspace that
   * shows a layered image in the same mode keeps its tool. Only when none does, the tool goes back. In an editor with a
   * plain image the layer tools then do nothing: no gizmo (its poll needs a layered image), a transform finds no layer
   * and cancels. */
  const wmWindowManager *wm = CTX_wm_manager(C);
  if (wm != nullptr) {
    for (const wmWindow &win : wm->windows) {
      if (WM_window_get_active_workspace(&win) != workspace) {
        continue;
      }
      const bScreen *screen = WM_window_get_active_screen(&win);
      for (const ScrArea &other : screen->areabase) {
        if (other.spacetype != SPACE_IMAGE) {
          continue;
        }
        const SpaceImage *osima = other.spacedata.first_as<SpaceImage>();
        if (osima == nullptr || osima->mode != sima->mode) {
          continue;
        }
        const Image *oima = ED_space_image(osima);
        if (oima != nullptr && is_layered(oima)) {
          return;
        }
      }
    }
  }
  bToolKey tkey;
  if (!WM_toolsystem_key_from_context(*CTX_data_main(C),
                                      CTX_data_scene(C),
                                      CTX_data_view_layer(C),
                                      area,
                                      &tkey))
  {
    return;
  }
  const bToolRef *tref = WM_toolsystem_ref_find(workspace, &tkey);
  if (tref == nullptr || !ELEM(StringRef(tref->idname),
                               "builtin.move",
                               "builtin.rotate",
                               "builtin.scale",
                               "builtin.transform",
                               "builtin.layer_transform"))
  {
    return;
  }
  bContext *C_mut = const_cast<bContext *>(C);
  ScrArea *area_old = CTX_wm_area(C);
  CTX_wm_area_set(C_mut, area);
  WM_toolsystem_ref_set_by_id_ex(
      C_mut, workspace, &tkey, sima->mode == SI_MODE_PAINT ? "builtin.brush" : "builtin.sample", false);
  CTX_wm_area_set(C_mut, area_old);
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

/* BFA - paint layers (round 11): with several layers the "own" rotation is the one all of them share, 0 when they differ (a
 * common frame does not exist then, and a scale is uniform only). One layer: its own rotation, as before. */
float layer_own_rotation(const bContext *C)
{
  Vector<TransformTarget> targets;
  const char *reason = nullptr;
  if (!layer_transform_targets(C, targets, &reason)) {
    return 0.0f;
  }
  for (const TransformTarget &t : targets) {
    if (t.rotation != targets[0].rotation) {
      return 0.0f;
    }
  }
  return targets[0].rotation;
}
/* BFA - end */

float layer_gizmo2d_rotation(const bContext *C)
{
  if (!layer_orientation_local(C)) {
    return 0.0f;
  }
  return layer_own_rotation(C);
}

bool layer_gizmo2d_pivot(const bContext *C, float r_pivot[2])
{
  Vector<TransformTarget> targets;
  const char *reason = nullptr;
  if (!layer_transform_targets(C, targets, &reason)) {
    return false;
  }
  const TransformTarget &target = targets[0];
  const SpaceImage *sima = CTX_wm_space_image(C);
  if (sima->around == V3D_AROUND_CURSOR) {
    copy_v2_v2(r_pivot, sima->cursor);
  }
  else if (targets.size() > 1) {
    /* BFA - paint layers (round 11): the centre of the box of all the layers (the pivot the transform uses; the mean of the
     * layer centres for the median point). */
    float lo[2], hi[2];
    layer_targets_bounds(targets, lo, hi);
    r_pivot[0] = 0.5f * (lo[0] + hi[0]) / target.canvas_size[0];
    r_pivot[1] = 0.5f * (lo[1] + hi[1]) / target.canvas_size[1];
    if (sima->around == V3D_AROUND_CENTER_MEDIAN) {
      float sum[2] = {0.0f, 0.0f};
      for (const TransformTarget &t : targets) {
        sum[0] += 0.5f * t.layer_size[0] + t.offset[0];
        sum[1] += 0.5f * t.layer_size[1] + t.offset[1];
      }
      r_pivot[0] = sum[0] / float(targets.size()) / target.canvas_size[0];
      r_pivot[1] = sum[1] / float(targets.size()) / target.canvas_size[1];
    }
    /* BFA - end */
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
  /* BFA - paint layers (round 11, fix round 8 item 10): the axis aligned box of ALL the targets of #layer_transform_targets
   * (UV units), also when that is one layer that is not the active one (same list as the cage, the pivot and the tool). One
   * target in the single-layer case gives the same box as the corners of #layer_transform_target did. */
  Vector<TransformTarget> targets;
  if (layer_transform_targets(C, targets, &reason) && !targets.is_empty()) {
    float lo[2] = {1e30f, 1e30f}, hi[2] = {-1e30f, -1e30f};
    for (const TransformTarget &t : targets) {
      float p[4][2];
      layer_transform_corners(t, p);
      for (int j = 0; j < 4; j++) {
        lo[0] = std::min(lo[0], p[j][0] / t.canvas_size[0]);
        lo[1] = std::min(lo[1], p[j][1] / t.canvas_size[1]);
        hi[0] = std::max(hi[0], p[j][0] / t.canvas_size[0]);
        hi[1] = std::max(hi[1], p[j][1] / t.canvas_size[1]);
      }
    }
    copy_v2_v2(r_min, lo);
    copy_v2_v2(r_max, hi);
    return true;
  }
  reason = nullptr;
  /* BFA - end */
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
  /* View and Paint mode alike: the cursor is drawn (overlay_cursor.hh) and has its sidebar panel in both, so it can be
   * set in both. */
  return sima != nullptr && ELEM(sima->mode, SI_MODE_VIEW, SI_MODE_PAINT) && layer_transform_context(C);
}

bool layer_transform_target(const bContext *C, TransformTarget &r_target, const char **r_reason, const bool with_desc)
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
  r_target.shear = l.shear; /* BFA - paint layers (round 14) */
  /* parsing the whole stack is for the start of a transform; the gizmo groups ask for the target on every redraw */
  r_target.desc_before = with_desc ? desc_copy(flat) : nullptr;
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
    const float ly = sy[i] * 0.5f * t.layer_size[1] * t.scale[1];
    /* BFA - paint layers (round 14): the shear H = [[1, shear], [0, 1]] acts on the scaled layer, before the rotation
     * (runtime shear). Zero shear adds 0 * ly and gives the old corners. */
    const float lx = sx[i] * 0.5f * t.layer_size[0] * t.scale[0] + t.shear * ly;
    r_corners[i][0] = cx + c * lx - s * ly;
    r_corners[i][1] = cy + s * lx + c * ly;
  }
}

void layer_transform_write(bContext *C,
                           const TransformTarget &target,
                           const float offset[2],
                           const float scale[2],
                           const float rotation,
                           const float shear)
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
  /* BFA - paint layers (round 14): the shear never reaches the stored placement, it is the runtime shear of the running transform */
  layer_runtime_shear_set(target.idp, shear);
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
  /* the stack description before the operation (null: not layered), restored by the undo step itself */
  c.undo.desc_flat = c.flat->id.name + 2;
  c.undo.flat_uid = c.flat->id.session_uid;
  c.undo.desc_before = layered ? desc_copy(c.flat) : nullptr;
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

/* BFA - paint layers (round 10): the selected set. A layer is in it when its key `selected` is set or when it is the active
 * layer (the active layer always counts as selected, see Layer::selected). An operator that gets no explicit `index`
 * acts on the whole set; with an `index` it acts on that entry only (what the old callers and the tree's delete key
 * pass). A selected group is one node with all its children: the entries inside it never act a second time (they are
 * not "roots"). Lost: every layer operator acts on the active layer only. */
static bool in_selection(const Stack &st, const int i)
{
  return i == st.active || st.layers[i].selected;
}

/** Storage indices (ascending) of the nodes the selection acts on: selected entries without a selected group above. */
static Vector<int> selection_roots(const Stack &st)
{
  Vector<int> roots;
  for (const int64_t i : st.layers.index_range()) {
    if (!in_selection(st, int(i))) {
      continue;
    }
    bool covered = false;
    for (int p = st.parent_of(int(i)); p >= 0; p = st.parent_of(p)) {
      if (in_selection(st, p)) {
        covered = true;
        break;
      }
    }
    if (!covered) {
      roots.append(int(i));
    }
  }
  return roots;
}

/** The nodes an operator acts on: the entry of the `index` property, else the selected set. */
static bool target_roots(wmOperator *op, const OpCtx &c, Vector<int> &r_roots)
{
  const int idx = RNA_struct_find_property(op->ptr, "index") ? RNA_int_get(op->ptr, "index") : -1;
  if (idx >= 0) {
    if (idx >= int(c.st.layers.size())) {
      BKE_report(op->reports, RPT_ERROR, "Layer index out of range");
      return false;
    }
    r_roots.append(idx);
    return true;
  }
  if (c.st.active < 0 || c.st.active >= int(c.st.layers.size())) {
    BKE_report(op->reports, RPT_ERROR, "Layer index out of range");
    return false;
  }
  r_roots = selection_roots(c.st);
  return !r_roots.is_empty();
}

/** Clear the selection keys (a new selection, or a structure change that makes the old one meaningless). */
static void selection_clear(Stack &st)
{
  for (Layer &l : st.layers) {
    l.selected = false;
  }
}
/* BFA - end */

/* BFA - paint layers (round 11, step 3b): see ED_image_bfa_layers.hh. Placed after #in_selection. */
bool layer_transform_targets(const bContext *C,
                             Vector<TransformTarget> &r_targets,
                             const char **r_reason,
                             const bool with_desc)
{
  *r_reason = nullptr;
  SpaceImage *sima = CTX_wm_space_image(C);
  Image *flat = sima ? ED_space_image(sima) : nullptr;
  Stack st;
  if (!layer_transform_context(C) || flat == nullptr || !stack_read(flat, st) || st.active < 0 ||
      st.active >= int(st.layers.size()))
  {
    TransformTarget one;
    if (!layer_transform_target(C, one, r_reason, with_desc)) {
      return false;
    }
    r_targets.append(one);
    return true;
  }
  int in_sel = 0;
  for (const int64_t i : st.layers.index_range()) {
    in_sel += in_selection(st, int(i)) ? 1 : 0;
  }
  if (in_sel <= 1 && !st.layers[st.active].is_group) {
    TransformTarget one;
    if (!layer_transform_target(C, one, r_reason, with_desc)) {
      return false;
    }
    r_targets.append(one);
    return true;
  }
  if (ID_IS_LINKED(&flat->id)) {
    *r_reason = "The image is linked";
    return false;
  }
  const Vector<EffectiveParams> eff = st.effective_params();
  int fw, fh;
  bool f_float;
  if (!px_size_of(flat, fw, fh, f_float)) {
    *r_reason = "The image has no pixels";
    return false;
  }
  std::shared_ptr<LayerDesc> desc = with_desc ? desc_copy(flat) : nullptr;
  for (const int r : selection_roots(st)) {
    for (int k = st.node_begin(r); k <= r; k++) {
      const Layer &l = st.layers[k];
      int lw, lh;
      bool l_float;
      if (l.is_group || l.image == nullptr || l.image == flat || eff[k].locked || !eff[k].visible ||
          !px_size_of(l.image, lw, lh, l_float))
      {
        continue;
      }
      TransformTarget t;
      t.flat = flat;
      t.index = k;
      t.idp = layer_group_at(flat, k);
      t.layer_size[0] = float(lw);
      t.layer_size[1] = float(lh);
      t.canvas_size[0] = float(fw);
      t.canvas_size[1] = float(fh);
      t.offset[0] = l.offset_x;
      t.offset[1] = l.offset_y;
      t.scale[0] = l.scale;
      t.scale[1] = l.scale_y;
      t.rotation = l.rotation;
      t.shear = l.shear; /* BFA - paint layers (round 14) */
      t.desc_before = desc;
      if (t.idp != nullptr) {
        r_targets.append(t);
      }
    }
  }
  if (r_targets.is_empty()) {
    *r_reason = "No visible, unlocked layer in the selection";
    return false;
  }
  return true;
}

bool layer_targets_bounds(const Vector<TransformTarget> &targets, float r_min[2], float r_max[2])
{
  if (targets.is_empty()) {
    return false;
  }
  r_min[0] = r_min[1] = 1e30f;
  r_max[0] = r_max[1] = -1e30f;
  for (const TransformTarget &t : targets) {
    float p[4][2];
    layer_transform_corners(t, p);
    for (int j = 0; j < 4; j++) {
      for (int a = 0; a < 2; a++) {
        r_min[a] = std::min(r_min[a], p[j][a]);
        r_max[a] = std::max(r_max[a], p[j][a]);
      }
    }
  }
  return true;
}
/* BFA - end */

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
  /* Same rules as the Python prototype: float buffers are premultiplied.
   * BFA - paint layers (round 12): a byte layer takes the alpha mode of the painting and every layer takes its View as
   * Render flag (the colour space is copied below), so a new layer shows like the others. Lost: a layer added to a
   * painting with a changed Alpha or View as Render would show differently from the rest. */
  im->alpha_mode = is_float ? IMA_ALPHA_PREMUL : eImageAlphaMode(flat->alpha_mode);
  SET_FLAG_FROM_TEST(im->flag, (flat->flag & IMA_VIEW_AS_RENDER) != 0, IMA_VIEW_AS_RENDER);
  /* BFA - end */
  /* BFA - paint layers (fix round 8 item 2): the setter that writes the name AND the interop id, see #image_recreate. */
  if (!STREQ(im->colorspace_settings.name, flat->colorspace_settings.name)) {
    IMB_colormanagement_colorspace_settings_set(&im->colorspace_settings, flat->colorspace_settings.name);
    BKE_image_signal(bmain, im, nullptr, IMA_SIGNAL_FREE);
  }
  /* BFA - end */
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
  if (!g_group.touched) {
    /* the description before the FIRST operation of the group (a group spans one flat in practice) */
    g_group.impl.desc_flat = from.desc_flat;
    g_group.impl.flat_uid = from.flat_uid;
    g_group.impl.desc_before = from.desc_before;
  }
  g_group.touched = true;
  for (Rec &r : from.recs) {
    if (Rec *have = g_group.impl.find(r.name)) {
      /* Keep the oldest "before" snapshot; an image deleted later in the group has no "after". */
      have->post_exists = have->post_exists && r.post_exists;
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
  Vector<int> roots;
  if (!op_begin(C, op, c, true) || !target_roots(op, c, roots)) {
    return OPERATOR_CANCELLED;
  }
  /* BFA - paint layers (round 10): every selected node is copied; the copy of a node sits right above its own source (not
   * stacked on top of the whole selection: each copy stays next to what it was made from), so the relative order of the copies is the order of the
   * sources, and the copies become the selection. Lost: Duplicate copies the active node only. */
  /* A temporary stack that sees the names of the copies made so far, so they stay unique. */
  Stack names = c.st;
  Vector<Vector<Layer>> copies_of(roots.size());
  Vector<Image *> created;
  const char *err = nullptr;
  for (const int64_t r : roots.index_range()) {
    const int i = roots[r];
    const int begin = c.st.node_begin(i);
    for (int k = begin; k <= i && err == nullptr; k++) {
      Layer l = c.st.layers[k];
      l.src = nullptr; /* a copy is a new layer: it gets its own stored group */
      l.selected = false;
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
      copies_of[r].append(std::move(l));
    }
    if (err != nullptr) {
      break;
    }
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
  /* Insert from the top down so the indices of the sources below stay valid; the new active entry is the copy of the
   * old one (same place in the copied block), counted with the copies inserted below it. */
  const int old_active = c.st.active;
  int new_active = old_active;
  Vector<int> copy_roots; /* storage index of the copy of each root, in the stack as it is after all inserts */
  int offset = 0;
  for (const int64_t r : roots.index_range()) {
    const int i = roots[r];
    const int begin = c.st.node_begin(i);
    const int count = int(copies_of[r].size());
    if (old_active >= begin && old_active <= i) {
      new_active = i + offset + 1 + (old_active - begin);
    }
    copy_roots.append(i + offset + count);
    offset += count;
  }
  selection_clear(c.st);
  for (int64_t r = roots.size() - 1; r >= 0; r--) {
    for (const int64_t k : copies_of[r].index_range()) {
      c.st.layers.insert(roots[r] + 1 + int(k), copies_of[r][k]);
    }
  }
  if (roots.size() > 1) {
    for (const int ci : copy_roots) {
      c.st.layers[ci].selected = true;
    }
  }
  c.st.active = new_active;
  /* BFA - end */
  return op_finish(C, op, c, true);
}

/** Delete a layer and its image, or a group with all the layers in it; the whole selection when there is one. Refused
 * when nothing would be left, and when one of the layers (or a layer in a group) is locked. */
static wmOperatorStatus layer_delete_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  Vector<int> roots;
  if (!op_begin(C, op, c, true) || !target_roots(op, c, roots)) {
    return OPERATOR_CANCELLED;
  }
  const Vector<EffectiveParams> eff = c.st.effective_params();
  /* BFA - paint layers (round 10): the entries of every selected node, a group with its children once. Lost: Delete
   * removes the active node only. */
  std::vector<char> doomed(c.st.layers.size(), 0);
  for (const int i : roots) {
    for (int k = c.st.node_begin(i); k <= i; k++) {
      doomed[k] = 1;
    }
  }
  int leaves_left = 0;
  for (const int64_t k : c.st.layers.index_range()) {
    if (!c.st.layers[k].is_group && !doomed[k]) {
      leaves_left++;
    }
  }
  if (leaves_left == 0) {
    BKE_report(op->reports, RPT_ERROR, "Cannot delete the last layer");
    return OPERATOR_CANCELLED;
  }
  Vector<Image *> gone;
  for (const int64_t k : c.st.layers.index_range()) {
    if (!doomed[k]) {
      continue;
    }
    if (eff[k].locked) {
      BKE_report(op->reports,
                 RPT_ERROR,
                 ("Layer '" + c.st.layers[k].name + "' is locked").c_str());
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
  /* The new active entry: the same entry when it stays (shifted by the removed ones below it), else the one below the
   * run of removed entries it was in (the single layer rule: the entry below the deleted node). */
  int act = c.st.active;
  int removed_below = 0;
  for (int k = 0; k < act; k++) {
    removed_below += doomed[k];
  }
  if (!doomed[act]) {
    act -= removed_below;
  }
  else {
    int b = act;
    while (b > 0 && doomed[b - 1]) {
      b--;
    }
    int before_b = 0;
    for (int k = 0; k < b; k++) {
      before_b += doomed[k];
    }
    act = math::max(b - before_b - 1, 0);
  }
  for (int k = int(c.st.layers.size()) - 1; k >= 0; k--) {
    if (doomed[k]) {
      c.st.layers.remove(k);
    }
  }
  c.st.active = math::clamp(act, 0, int(c.st.layers.size()) - 1);
  /* BFA - end */
  stack_write(c.flat, c.st); /* drops the old group: user counts of the images fall */
  for (Image *im : gone) {
    if (im->id.us == 0) {
      Rec *r = c.undo.find(im->id.name + 2);
      if (r) {
        r->post_exists = false;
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
      r->post_exists = false;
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

/** Storage indices (ascending) of the layers (no groups) in the selected set. */
static Vector<int> selected_leaves(const Stack &st)
{
  Vector<int> out;
  for (const int64_t i : st.layers.index_range()) {
    if (!st.layers[i].is_group && in_selection(st, int(i))) {
      out.append(int(i));
    }
  }
  return out;
}

/** BFA - paint layers (round 10): Merge Selected. The selected layers (groups in the selection are ignored, their children
 * count only when selected themselves) are blended in stack order, each with its blend mode and opacity (#merge_layers,
 * the code of the flatten and of Merge Down), into the LOWEST of them, which keeps its name, position and group. The
 * result is a Mix layer at opacity 1 (what Merge Down does: a blend mode that is not Mix would apply a second time over
 * the layers below). Rules are those of Merge Down for every layer: visible, not a reference, not in a partly
 * transparent group, not locked (refused with the layer named), a placed layer is applied first (same undo step). Layers
 * that are not selected and sit between the merged ones stay where they are: the picture changes where they overlap an
 * upper merged layer (the merged layers all sit at the place of the lowest). Lost: only two neighbours can be merged. */
static wmOperatorStatus layer_merge_selected_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  if (!op_begin(C, op, c, true)) {
    return OPERATOR_CANCELLED;
  }
  const Vector<int> sel = selected_leaves(c.st);
  if (sel.size() < 2) {
    BKE_report(op->reports, RPT_ERROR, "Select at least two layers to merge");
    return OPERATOR_CANCELLED;
  }
  const Vector<EffectiveParams> eff = c.st.effective_params();
  auto named = [&](const int k, const char *what) {
    return "Layer '" + c.st.layers[k].name + "' " + what;
  };
  for (const int k : sel) {
    if (eff[k].locked) {
      BKE_report(op->reports, RPT_ERROR, named(k, "is locked").c_str());
      return OPERATOR_CANCELLED;
    }
  }
  bool any_not_mix = false;
  for (const int k : sel) {
    const Layer &l = c.st.layers[k];
    if (!eff[k].visible || eff[k].reference || l.image == nullptr) {
      BKE_report(op->reports,
                 RPT_ERROR,
                 named(k, "is hidden or a reference layer: merging needs visible, non-reference layers")
                     .c_str());
      return OPERATOR_CANCELLED;
    }
    if (eff[k].opacity != l.opacity) {
      BKE_report(op->reports,
                 RPT_ERROR,
                 named(k, "is in a partly transparent group: merging would change the picture. Set the group "
                          "to full opacity first")
                     .c_str());
      return OPERATOR_CANCELLED;
    }
    if (l.image == c.flat) {
      BKE_report(op->reports, RPT_ERROR, named(k, "shares an image").c_str());
      return OPERATOR_CANCELLED;
    }
    for (const int m : sel) {
      if (m < k && c.st.layers[m].image == l.image) {
        BKE_report(op->reports, RPT_ERROR, named(k, "shares an image").c_str());
        return OPERATOR_CANCELLED;
      }
    }
    any_not_mix = any_not_mix || !composites_as_mix(l.blend);
  }
  const int low_index = sel[0];
  if (any_not_mix) {
    for (int k = 0; k < low_index; k++) {
      if (eff[k].visible && !eff[k].reference && !c.st.layers[k].is_group && c.st.layers[k].image) {
        BKE_report(op->reports,
                   RPT_ERROR,
                   "Blend mode is not Mix and visible layers exist below: merging would change the picture");
        return OPERATOR_CANCELLED;
      }
    }
  }
  /* A placed layer (or one of another size) is applied first, recorded in this very undo step. */
  for (const int k : sel) {
    if ((c.st.layers[k].has_transform() || !layer_compatible(c.flat, c.st.layers[k].image)) &&
        !apply_core(op->reports, c, k))
    {
      return OPERATOR_CANCELLED;
    }
  }
  for (const int k : sel) {
    if (!layer_compatible(c.flat, c.st.layers[k].image)) {
      BKE_report(op->reports,
                 RPT_ERROR,
                 named(k, "differs in size or type from the image (Apply Transform fixes the size)").c_str());
      return OPERATOR_CANCELLED;
    }
  }
  Image *low_image = c.st.layers[low_index].image;
  c.undo.add_modified(low_image);
  /* The first call bakes the lowest layer's own opacity and blend, the later ones add on top of a plain layer. */
  Layer acc = c.st.layers[low_index];
  Vector<Image *> gone;
  for (const int64_t n : sel.index_range()) {
    if (n == 0) {
      continue;
    }
    const Layer &top = c.st.layers[sel[n]];
    const char *merge_err = nullptr;
    if (!merge_layers(c.flat, acc, top, &merge_err)) {
      BKE_report(op->reports, RPT_ERROR, merge_err ? merge_err : "Merge failed");
      return OPERATOR_CANCELLED;
    }
    acc.opacity = 1.0f;
    acc.blend = 0;
    gone.append(top.image);
  }
  ImBuf *lb = BKE_image_acquire_ibuf(low_image, nullptr, nullptr);
  if (lb) {
    IMB_partial_update_mark_full(lb);
    IMB_mark_dirty(lb);
  }
  BKE_image_release_ibuf(low_image, lb, nullptr);
  c.st.layers[low_index].opacity = 1.0f;
  c.st.layers[low_index].blend = 0;
  for (Image *im : gone) {
    c.undo.add_modified(im); /* its pixels go to the undo step before it is freed */
  }
  for (int64_t n = sel.size() - 1; n >= 1; n--) {
    c.st.layers.remove(sel[n]);
  }
  selection_clear(c.st);
  c.st.active = low_index;
  stack_write(c.flat, c.st);
  for (Image *im : gone) {
    if (im->id.us == 0) {
      Rec *r = c.undo.find(im->id.name + 2);
      if (r) {
        r->post_exists = false;
      }
      BKE_id_delete(c.bmain, im);
    }
    else {
      const std::string nm = im->id.name + 2;
      c.undo.recs.erase(std::remove_if(c.undo.recs.begin(),
                                       c.undo.recs.end(),
                                       [&](const Rec &r) { return r.name == nm; }),
                        c.undo.recs.end());
    }
  }
  return op_finish(C, op, c, true);
}

/** Poll of Merge Selected: the layer operators' poll, and two layers selected in the image of the editor. */
static bool layer_merge_selected_poll(bContext *C)
{
  if (!layer_ops_poll(C)) {
    return false;
  }
  SpaceImage *sima = CTX_wm_space_image(C);
  Image *flat = sima ? ED_space_image(sima) : nullptr;
  Stack st;
  if (flat == nullptr || !stack_read(flat, st)) {
    return false;
  }
  if (selected_leaves(st).size() < 2) {
    CTX_wm_operator_poll_msg_set(C, "Select at least two layers");
    return false;
  }
  return true;
}

void selection_share_toggle(bContext *C, Image *flat, const int index, const bool lock)
{
  Stack st;
  if (flat == nullptr || ID_IS_LINKED(&flat->id) || !stack_read(flat, st) || index < 0 ||
      index >= int(st.layers.size()) || !in_selection(st, index))
  {
    return;
  }
  const bool value = lock ? st.layers[index].locked : st.layers[index].visible;
  bool changed = false;
  for (const int64_t i : st.layers.index_range()) {
    if (int(i) == index || !in_selection(st, int(i))) {
      continue;
    }
    bool &state = lock ? st.layers[i].locked : st.layers[i].visible;
    changed = changed || state != value;
    state = value;
  }
  if (changed) {
    stack_write(flat, st);
    layers_property_changed(C, flat);
  }
}

/* BFA - paint layers (fix round 9 item 10, user decision, replaces round 14): the Reference button acts on the CLICKED layer ONLY, also
 * when its row is selected together with others (eye and lock keep sharing the selection). The click already changed `reference` of
 * that layer; what is left here is the rule "off unlocks": a pulled layer is a locked reference layer, so a layer whose Reference is now
 * OFF is unlocked, that one layer only. Reference ON never changes the lock. No other layer's reference, lock or visibility is touched,
 * selection and active layer stay. Runs in the undo step of the click. Lost if reverted: a click on a selected row changes every
 * selected layer. */
void selection_share_reference(bContext *C, Image *flat, const int index)
{
  Stack st;
  if (flat == nullptr || ID_IS_LINKED(&flat->id) || !stack_read(flat, st) || index < 0 || index >= int(st.layers.size())) {
    return;
  }
  Layer &l = st.layers[index];
  if (!l.reference && l.locked) {
    l.locked = false;
    stack_write(flat, st);
    layers_property_changed(C, flat);
  }
}

/* BFA - paint layers (round 10): the keys of the layer list (Ctrl+G, Ctrl+J, Shift+D, Delete, A, Alt+A in the Image Editor).
 * One operator, `image.bfa_layer_key`, with the action as a property: its poll is the transform context (View or Paint mode of
 * a LAYERED image, no paint curve brush), so on a plain image, in UV or Mask mode and with a paint curve brush the key is not
 * handled here and passes through to what is bound there. The layer operators themselves keep their own polls (the panel
 * buttons and scripts do not depend on the mode of the editor). Each action calls the real operator (one undo step of its
 * own, with its own reports); select all / none only write the `selected` keys (no undo step, like clicking a row). Lost:
 * no layer keys. */
enum eLayerKey {
  LAYER_KEY_DELETE = 0,
  LAYER_KEY_DUPLICATE = 1,
  LAYER_KEY_GROUP = 2,
  LAYER_KEY_MERGE_SELECTED = 3,
  LAYER_KEY_SELECT_ALL = 4,
  LAYER_KEY_DESELECT_ALL = 5,
};

static bool layer_key_poll(bContext *C)
{
  if (!layer_transform_context(C)) {
    return false;
  }
  return layer_ops_poll(C);
}

static wmOperatorStatus layer_key_exec(bContext *C, wmOperator *op)
{
  const int action = RNA_enum_get(op->ptr, "action");
  const char *idname = nullptr;
  switch (action) {
    case LAYER_KEY_DELETE:
      idname = "IMAGE_OT_bfa_layer_delete";
      break;
    case LAYER_KEY_DUPLICATE:
      idname = "IMAGE_OT_bfa_layer_duplicate";
      break;
    case LAYER_KEY_GROUP:
      idname = "IMAGE_OT_bfa_layer_group_new";
      break;
    case LAYER_KEY_MERGE_SELECTED:
      idname = "IMAGE_OT_bfa_layer_merge_selected";
      break;
    default:
      break;
  }
  if (idname != nullptr) {
    const wmOperatorStatus status = WM_operator_name_call(
        C, idname, wm::OpCallContext::ExecDefault, nullptr, nullptr);
    return (status & OPERATOR_FINISHED) ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
  }
  SpaceImage *sima = CTX_wm_space_image(C);
  Image *flat = sima ? ED_space_image(sima) : nullptr;
  if (flat == nullptr || ID_IS_LINKED(&flat->id) || !is_layered(flat)) {
    return OPERATOR_CANCELLED;
  }
  const bool value = action == LAYER_KEY_SELECT_ALL;
  Stack st;
  if (!stack_read(flat, st)) {
    return OPERATOR_CANCELLED;
  }
  for (const int64_t i : st.layers.index_range()) {
    PointerRNA ptr = RNA_pointer_create_discrete(&flat->id, RNA_BfaPaintLayer, layer_group_at(flat, int(i)));
    RNA_boolean_set(&ptr, "select", value);
  }
  WM_event_add_notifier(C, NC_IMAGE | ND_DISPLAY, flat);
  return OPERATOR_FINISHED;
}
/* BFA - end */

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

/** Move the layer or group one step up or down among its siblings; the whole selected set when there is one. */
static wmOperatorStatus layer_move_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  Vector<int> roots;
  if (!op_begin(C, op, c, true) || !target_roots(op, c, roots)) {
    return OPERATOR_CANCELLED;
  }
  const int direction = RNA_int_get(op->ptr, "direction") < 0 ? -1 : 1;
  /* BFA - paint layers (round 10): the selected nodes move together, each one step past its next sibling, the node that
   * leads in the direction of travel first. A node that has no sibling in that direction (the end of its group), or whose
   * next sibling is a selected node, stays: the selected set keeps its relative order and stops at the ends. Nodes are
   * followed by the identity of their stored group (#Layer::src), the indices change with every move. Lost: Move acts on
   * the active node only. */
  Vector<IDProperty *> ids;
  for (const int i : roots) {
    ids.append(c.st.layers[i].src);
  }
  auto is_selected_id = [&](const IDProperty *id) { return id != nullptr && ids.contains(const_cast<IDProperty *>(id)); };
  bool moved = false;
  for (int64_t n = 0; n < ids.size(); n++) {
    IDProperty *id = direction > 0 ? ids[ids.size() - 1 - n] : ids[n];
    int i = -1;
    for (const int64_t k : c.st.layers.index_range()) {
      if (c.st.layers[k].src == id) {
        i = int(k);
        break;
      }
    }
    const int j = i >= 0 ? sibling_of(c.st, i, direction) : -1;
    if (j < 0 || is_selected_id(c.st.layers[j].src)) {
      continue;
    }
    if (node_move(c.st, i, j, direction > 0 ? NodeDrop::Above : NodeDrop::Below)) {
      moved = true;
    }
  }
  if (!moved) {
    return OPERATOR_CANCELLED;
  }
  /* BFA - end */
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

/* -------------------------------------------------------------------- */
/** \name Colour settings of the painting (round 12)
 * \{ */

/** The change in progress: the RNA setters (`image.bfa_layers.colorspace`, `alpha_mode`, `view_as_render`) apply their
 * value at once and record the images in this pending step, the RNA update callback of the property pushes it (#color_settings_commit).
 * It is one layer step with the colour settings of the flat and of every layer image before and after, so one Ctrl+Z
 * puts all of them back, exactly like the other layer operators (the visible follower is the generic push of the UI
 * button). Session state: emptied by #reset_session_state. */
struct ColorPending {
  bool active = false;
  Impl impl;
  uint32_t flat_uid = 0;
};
static ColorPending g_color;

/** The images a colour change of \a flat touches: the painting itself, its layer images and (fix round 8 item 5) every OTHER
 * painting that shares a layer image with them, with that painting's own layer images, transitively. `Image.copy()` of a
 * layered painting makes a second flat that shares the SAME layer images (FORMAT.md; Apply / Flip already copy on write for
 * them), so a colour setting that reached the shared layer images but not the copy's flat would leave the copy with a flat
 * and layers of different colour spaces. Both paintings change together instead; the changed paintings are in \a r_flats.
 * Not copy on write for colours (that would be a layer image per painting, the limit of copies stays documented in FINDINGS).
 * Lost if reverted: a copied painting looks wrong after the colour space of the original is changed. */
static void color_images(Image *flat, Vector<Image *> &r_images, Vector<Image *> *r_flats = nullptr)
{
  Vector<Image *> flats;
  flats.append(flat);
  for (size_t f = 0; f < flats.size(); f++) {
    Image *cur = flats[f];
    if (!r_images.contains(cur)) {
      r_images.append(cur);
    }
    Stack st;
    if (stack_read(cur, st)) {
      for (const Layer &l : st.layers) {
        if (l.image && l.image != cur && !r_images.contains(l.image)) {
          r_images.append(l.image);
        }
      }
    }
    for (Image &other : G_MAIN->images) {
      if (flats.contains(&other) || other.id.properties == nullptr || ID_IS_LINKED(&other.id)) {
        continue;
      }
      Stack ost;
      if (!stack_read(&other, ost)) {
        continue;
      }
      for (const Layer &l : ost.layers) {
        if (l.image && l.image != &other && r_images.contains(l.image)) {
          flats.append(&other);
          break;
        }
      }
    }
  }
  if (r_flats) {
    *r_flats = flats;
  }
}

bool color_settings_get(Image *flat, ColorSetting which, char r_colorspace[64], int &r_value)
{
  Stack st;
  if (flat == nullptr || !stack_read(flat, st)) {
    return false;
  }
  r_colorspace[0] = '\0';
  switch (which) {
    case ColorSetting::ColorSpace:
      BLI_strncpy(r_colorspace, flat->colorspace_settings.name, 64);
      break;
    case ColorSetting::AlphaMode:
      r_value = flat->alpha_mode;
      break;
    case ColorSetting::ViewAsRender:
      r_value = (flat->flag & IMA_VIEW_AS_RENDER) ? 1 : 0;
      break;
  }
  return true;
}

bool color_settings_set(Image *flat, const ColorSetting which, const char *colorspace, const int value)
{
  Stack st;
  if (flat == nullptr || ID_IS_LINKED(&flat->id) || !stack_read(flat, st) || undo_step_running() ||
      layer_gizmo_tweaking() || g_transform_running)
  {
    return false;
  }
  Vector<Image *> images, flats;
  color_images(flat, images, &flats);
  /* The target state: the flat's own settings with the one value changed, for every image. */
  ColorState target = color_state_of(flat);
  switch (which) {
    case ColorSetting::ColorSpace:
      if (colorspace == nullptr || colorspace[0] == '\0') {
        return false;
      }
      target.colorspace = colorspace;
      break;
    case ColorSetting::AlphaMode:
      target.alpha_mode = short(value);
      break;
    case ColorSetting::ViewAsRender:
      target.view_as_render = value != 0;
      break;
  }
  bool changed = false;
  for (Image *im : images) {
    const ColorState have = color_state_of(im);
    ColorState want = have;
    switch (which) {
      case ColorSetting::ColorSpace:
        want.colorspace = target.colorspace;
        break;
      case ColorSetting::AlphaMode:
        want.alpha_mode = target.alpha_mode;
        break;
      case ColorSetting::ViewAsRender:
        want.view_as_render = target.view_as_render;
        break;
    }
    if (want.colorspace != have.colorspace || want.alpha_mode != have.alpha_mode ||
        want.view_as_render != have.view_as_render)
    {
      changed = true;
    }
  }
  if (!changed) {
    return true;
  }
  if (!g_color.active || g_color.flat_uid != flat->id.session_uid) {
    g_color = ColorPending();
    g_color.active = true;
    g_color.flat_uid = flat->id.session_uid;
    g_color.impl.desc_flat = flat->id.name + 2;
    g_color.impl.flat_uid = flat->id.session_uid;
    g_color.impl.desc_before = desc_copy(flat);
  }
  for (Image *im : images) {
    if (g_color.impl.find(std::string(im->id.name + 2)) == nullptr) {
      g_color.impl.add_color(im);
    }
    ColorState want = color_state_of(im);
    switch (which) {
      case ColorSetting::ColorSpace:
        want.colorspace = target.colorspace;
        break;
      case ColorSetting::AlphaMode:
        want.alpha_mode = target.alpha_mode;
        break;
      case ColorSetting::ViewAsRender:
        want.view_as_render = target.view_as_render;
        break;
    }
    image_apply_color(im, want);
  }
  for (Image *f : flats) {
    mark_out_of_date(f); /* item 5: a painting that shares layer images with this one is stale too */
    DEG_id_tag_update(&f->id, 0);
  }
  return true;
}

void color_settings_commit(bContext *C, Image *flat)
{
  if (!g_color.active) {
    return;
  }
  Impl impl = std::move(g_color.impl);
  g_color = ColorPending();
  if (flat) {
    DEG_id_tag_update(&flat->id, 0);
    WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, flat);
    request_lazy_refresh(C);
  }
  /* The step brings its own visible follower (memfile, edit mesh, ...), like the layer operators: a hidden step that waits
   * for the generic push of the UI button is not safe here, a toggle button pushes at the RELEASE of the mouse and the undo
   * stack is invalid until then. The properties carry no button undo of their own (see rna_def_bfa_paint_layers), so a
   * click is one step. */
  push_step(C, "Color Settings", impl);
}

/** \} */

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

/** Add an empty group above the active layer, or inside the active group. With several nodes selected (and no explicit
 * position) the group takes them instead, see #group_from_selection. */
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
  /* BFA - paint layers (round 10): two or more selected nodes (the active layer counts) move into the new group, which
   * takes the place of the topmost of them (on its level, inside its group). One selected node, or an explicit
   * `above_index`, keeps the old behaviour: an empty group next to the active layer (it would be a surprise if the
   * button wrapped the layer you only clicked). Their order, their own groups and the levels inside are kept; a node
   * from another group leaves that group. Lost: the New Group button never groups. */
  if (RNA_int_get(op->ptr, "above_index") < 0) {
    const Vector<int> roots = selection_roots(c.st);
    if (roots.size() >= 2) {
      std::vector<char> in(c.st.layers.size(), 0);
      for (const int r : roots) {
        for (int k = c.st.node_begin(r); k <= r; k++) {
          in[k] = 1;
        }
      }
      const int top = roots.last();
      g.level = c.st.layers[top].level;
      Vector<Layer> out;
      for (const int64_t i : c.st.layers.index_range()) {
        if (!in[i]) {
          out.append(c.st.layers[i]);
        }
        if (int(i) == top) {
          for (const int r : roots) {
            for (int k = c.st.node_begin(r); k <= r; k++) {
              Layer l = c.st.layers[k];
              l.level += (g.level + 1) - c.st.layers[r].level;
              out.append(std::move(l));
            }
          }
          out.append(g);
        }
      }
      for (const int64_t i : out.index_range()) {
        if (out[i].is_group && out[i].src == nullptr) {
          c.st.active = int(i);
        }
      }
      c.st.layers = std::move(out);
      selection_clear(c.st);
      return op_finish(C, op, c, true);
    }
  }
  /* BFA - end */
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
        r->post_exists = false;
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
  /* BFA - paint layers (round 12): the colour settings of the new painting, like #new_layer_image. */
  bg->alpha_mode = is_float ? IMA_ALPHA_PREMUL : eImageAlphaMode(flat->alpha_mode);
  SET_FLAG_FROM_TEST(bg->flag, (flat->flag & IMA_VIEW_AS_RENDER) != 0, IMA_VIEW_AS_RENDER);
  /* BFA - end */
  if (is_float) {
    flat->alpha_mode = IMA_ALPHA_PREMUL; /* see make_layered_exec */
  }
  if (!STREQ(bg->colorspace_settings.name, flat->colorspace_settings.name)) {
    /* BFA - fix round 8 item 2: name AND interop id, see #image_recreate */
    IMB_colormanagement_colorspace_settings_set(&bg->colorspace_settings, flat->colorspace_settings.name);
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
  /* BFA - paint layers (fix round 8 item 1): the guard lives in the one function that resamples, so no caller (Apply, Auto
   * Apply, a script) can resample a locked or hidden layer or a group: an Auto Apply that chose its layers wrongly then
   * reports and changes nothing, instead of destroying the pixels of a locked layer. Locked is inherited from the groups
   * above. (Hidden layers are not refused here: an explicit Apply on a hidden layer is allowed, Auto Apply never gets one.) Lost if removed: a layer the user locked is resampled. */
  if (e.is_group || e.image == nullptr || e.image == c.flat) {
    BKE_report(reports, RPT_ERROR, "Layer has no image");
    return false;
  }
  if (c.st.effective_params()[i].locked) {
    BKE_report(reports, RPT_ERROR, "Layer is locked");
    return false;
  }
  /* BFA - end */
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
  /* BFA - paint layers (fix round 9 item 5): a SKEWED layer (runtime shear of a Global scale) is baked into an image the size of
   * the bounding box of its parallelogram, rounded outwards to whole pixels, and keeps its place in the offset (scale 1,
   * rotation 0): nothing outside the canvas is lost, the canvas crop of the ordinary Apply would cut it. Only for the skew
   * bake; Apply / Auto Apply of a layer without shear stay canvas sized. Above BOX_MAX_SIDE per side (or BOX_MAX_AREA pixels,
   * memory) the bake falls back to the canvas crop and says so. Lost if removed: the part of a skewed layer outside the canvas
   * is destroyed by the bake and cannot come back by moving the layer. */
  int box_origin[2] = {0, 0}, box_size[2] = {0, 0};
  bool box = false;
  if (e.shear != 0.0f) {
    const double cxl = 0.5 * lw + e.offset_x, cyl = 0.5 * lh + e.offset_y;
    const double cs = std::cos(double(e.rotation)), sn = std::sin(double(e.rotation));
    double lo[2] = {1e300, 1e300}, hi[2] = {-1e300, -1e300};
    for (int k = 0; k < 4; k++) {
      const double ly = ((k & 2) ? 0.5 : -0.5) * lh * e.scale_y;
      const double lx = ((k & 1) ? 0.5 : -0.5) * lw * e.scale + double(e.shear) * ly;
      const double px = cxl + cs * lx - sn * ly, py = cyl + sn * lx + cs * ly;
      lo[0] = std::min(lo[0], px);
      hi[0] = std::max(hi[0], px);
      lo[1] = std::min(lo[1], py);
      hi[1] = std::max(hi[1], py);
    }
    /* 1e-3 px of float noise at a pixel boundary must not add a whole row or column of transparent pixels */
    const double x0 = std::floor(lo[0] + 1e-3), y0 = std::floor(lo[1] + 1e-3);
    const double x1 = std::ceil(hi[0] - 1e-3), y1 = std::ceil(hi[1] - 1e-3);
    constexpr double BOX_MAX_SIDE = 16384.0, BOX_MAX_AREA = 1.0e8;
    if (x1 > x0 && y1 > y0 && x1 - x0 <= BOX_MAX_SIDE && y1 - y0 <= BOX_MAX_SIDE && (x1 - x0) * (y1 - y0) <= BOX_MAX_AREA &&
        std::abs(x0) < 1e6 && std::abs(y0) < 1e6)
    {
      box = true;
      box_origin[0] = int(x0);
      box_origin[1] = int(y0);
      box_size[0] = int(x1 - x0);
      box_size[1] = int(y1 - y0);
    }
    else {
      BKE_report(reports, RPT_WARNING, "Skewed layer: too large to keep outside the canvas, it is cropped to the canvas");
    }
  }
  /* BFA - end */
  const bool resize = box || (lw != fw || lh != fh) || shared;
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
    Image *fresh = new_layer_image(c.bmain, c.flat, e.name, box ? box_size[0] : 0, box ? box_size[1] : 0);
    if (fresh == nullptr) {
      BKE_report(reports, RPT_ERROR, "The image has no pixels");
      return false;
    }
    if (!resample_layer_to_canvas(c.flat, e, fresh, &err, box ? box_origin : nullptr)) {
      BKE_id_delete(c.bmain, fresh);
      BKE_report(reports, RPT_ERROR, err ? err : "Cannot apply the transform");
      return false;
    }
    const std::string old_name = old->id.name + 2;
    c.undo.add_modified(old); /* its pixels go to the undo step before it is freed */
    e.image = fresh;
    e.offset_x = box ? float(box_origin[0]) : 0.0f; /* BFA - fix round 9 item 5: the place of the box of a skew bake */
    e.offset_y = box ? float(box_origin[1]) : 0.0f;
    e.scale = e.scale_y = 1.0f;
    e.rotation = 0.0f;
    e.shear = 0.0f; /* BFA - paint layers (round 14): the resample holds the shear, the placement is the identity again */
    stack_write(c.flat, c.st); /* the old image loses its user */
    if (old->id.us == 0) {
      if (Rec *r = c.undo.find(old->id.name + 2)) {
        r->post_exists = false;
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
  e.shear = 0.0f; /* BFA - paint layers (round 14) */
  return true;
}

/* BFA - paint layers (round 11, step 3a): the layers the transform operators act on. With an explicit `index`, or when the
 * selected set is one entry (the active layer alone: every single-layer behaviour, report and test stays as it was), that
 * entry. With several selected entries: every unlocked layer of the selected set, a selected group giving all its layers
 * (nested groups included), locked layers (themselves or through a group) and layers without an image left out without a
 * report. Ascending storage order, no duplicates. Lost: the transform operators act on the active layer only. */
static bool transform_targets(wmOperator *op, const OpCtx &c, Vector<int> &r_targets)
{
  const int idx = RNA_struct_find_property(op->ptr, "index") ? RNA_int_get(op->ptr, "index") : -1;
  int in_sel = 0;
  for (const int64_t i : c.st.layers.index_range()) {
    in_sel += in_selection(c.st, int(i)) ? 1 : 0;
  }
  int single = idx;
  /* the active layer alone is the single-layer case, unless it is a group (a group gives its layers) */
  if (single < 0 && in_sel <= 1 && !c.st.layers[c.st.active].is_group) {
    single = c.st.active;
  }
  if (single >= 0) {
    if (single >= int(c.st.layers.size())) {
      BKE_report(op->reports, RPT_ERROR, "Layer index out of range");
      return false;
    }
    if (!transform_target_ok(op, c, single)) {
      return false;
    }
    r_targets.append(single);
    return true;
  }
  const Vector<EffectiveParams> eff = c.st.effective_params();
  std::vector<char> take(c.st.layers.size(), 0);
  for (const int r : selection_roots(c.st)) {
    for (int k = c.st.node_begin(r); k <= r; k++) {
      const Layer &l = c.st.layers[k];
      if (!l.is_group && l.image != nullptr && l.image != c.flat && !eff[k].locked) {
        take[k] = 1;
      }
    }
  }
  for (const int64_t k : c.st.layers.index_range()) {
    if (take[k]) {
      r_targets.append(int(k));
    }
  }
  if (r_targets.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, "No unlocked layer in the selection");
    return false;
  }
  return true;
}

/** The four corners of the layer as placed on the canvas (canvas pixels): the layer's own rectangle, scaled about its centre
 * by scale / scale_y in its own axes, turned by its rotation, moved by its offset. False when the layer has no pixels. */
static bool layer_placed_corners(const OpCtx &c, const Layer &e, float r_corners[4][2])
{
  int lw, lh;
  bool l_float;
  if (!image_size_type(e.image, lw, lh, l_float)) {
    return false;
  }
  const float cx = 0.5f * float(lw) + e.offset_x, cy = 0.5f * float(lh) + e.offset_y;
  const float hw = 0.5f * float(lw) * e.scale, hh = 0.5f * float(lh) * e.scale_y;
  const float co = std::cos(e.rotation), si = std::sin(e.rotation);
  const float sx[4] = {-1.0f, 1.0f, 1.0f, -1.0f}, sy[4] = {-1.0f, -1.0f, 1.0f, 1.0f};
  for (int k = 0; k < 4; k++) {
    const float y = sy[k] * hh;
    const float x = sx[k] * hw + e.shear * y; /* BFA - paint layers (round 14): shear before rotation */
    r_corners[k][0] = cx + co * x - si * y;
    r_corners[k][1] = cy + si * x + co * y;
  }
  UNUSED_VARS(c);
  return true;
}

/** Centre of the axis-aligned bounding box of the placed layers \a targets (canvas pixels). For one layer this is its own
 * centre (the rectangle is symmetric). False when a layer has no pixels. */
static bool targets_bbox_center(const OpCtx &c, const Vector<int> &targets, float r_center[2])
{
  float lo[2] = {1e30f, 1e30f}, hi[2] = {-1e30f, -1e30f};
  for (const int k : targets) {
    float p[4][2];
    if (!layer_placed_corners(c, c.st.layers[k], p)) {
      return false;
    }
    for (int j = 0; j < 4; j++) {
      for (int a = 0; a < 2; a++) {
        lo[a] = std::min(lo[a], p[j][a]);
        hi[a] = std::max(hi[a], p[j][a]);
      }
    }
  }
  r_center[0] = 0.5f * (lo[0] + hi[0]);
  r_center[1] = 0.5f * (lo[1] + hi[1]);
  return true;
}

/** Whether #apply_core can and must run on layer \a k: it has a transform, another size or a shared image, and both images
 * are of the same kind (byte / float). Several layers are checked first so a refusal changes nothing. */
static bool apply_needed(const OpCtx &c, const int k, bool &r_possible)
{
  const Layer &e = c.st.layers[k];
  int fw, fh, lw, lh;
  bool f_float, l_float;
  r_possible = image_size_type(c.flat, fw, fh, f_float) && image_size_type(e.image, lw, lh, l_float) &&
               f_float == l_float;
  return e.has_transform() || lw != fw || lh != fh || layer_image_shared(c, k);
}
/* BFA - end */

static wmOperatorStatus layer_transform_apply_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  Vector<int> targets;
  if (!op_begin(C, op, c, true) || !transform_targets(op, c, targets)) {
    return OPERATOR_CANCELLED;
  }
  if (targets.size() == 1) {
    if (!apply_core(op->reports, c, targets[0])) {
      return OPERATOR_CANCELLED;
    }
    return op_finish(C, op, c, true);
  }
  /* BFA - paint layers (round 11): every selected unlocked layer in one step; layers with nothing to apply are skipped. */
  Vector<int> todo;
  for (const int k : targets) {
    bool possible;
    if (apply_needed(c, k, possible)) {
      if (!possible) {
        BKE_report(op->reports,
                   RPT_ERROR,
                   ("Layer '" + c.st.layers[k].name + "' cannot be resampled (8-bit layer in a float image or the other way round)").c_str());
        return OPERATOR_CANCELLED;
      }
      todo.append(k);
    }
  }
  if (todo.is_empty()) {
    BKE_report(op->reports, RPT_INFO, "None of the selected layers has a transform to apply");
    return OPERATOR_CANCELLED;
  }
  /* BFA - paint layers (fix round 8 item 12): apply_core can still fail for one layer after others were changed (no pixels,
   * a resample error). Cancelling then would leave those layers changed WITHOUT an undo step, so the step is pushed for what
   * was done (and the failure reported); only when nothing was done is the operator cancelled. Lost if reverted: a partly
   * applied selection that Ctrl+Z cannot take back. */
  int done = 0;
  for (const int k : todo) {
    if (!apply_core(op->reports, c, k)) {
      if (done == 0) {
        return OPERATOR_CANCELLED;
      }
      BKE_report(op->reports, RPT_WARNING, "Apply Transform stopped at a layer that could not be applied, the layers before it were applied");
      break;
    }
    done++;
  }
  /* BFA - end */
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

/** BFA - paint layers (round 14): a finished transform needs the apply code when Auto Apply is on OR a target was skewed by a
 * Global scale (runtime shear, see #layer_runtime_shear_set). */
static bool auto_apply_needed(const bContext *C, const Vector<TransformTarget> &targets)
{
  if (layer_auto_apply_enabled(C)) {
    return true;
  }
  for (const TransformTarget &t : targets) {
    if (layer_runtime_shear_get(t.idp) != 0.0f) {
      return true;
    }
  }
  return false;
}

/** BFA - paint layers (round 11, fix round 8 item 1): Auto Apply of the layers that were TRANSFORMED (\a targets: one layer or
 * several, of one flat), never of `st.active` when that was not a target (the active layer can be locked, hidden or a group
 * while another selected layer was moved). Layers the transform did not change are skipped, apply_core refuses locked / hidden
 * ones. Recorded in \a c.undo. False when nothing was applied. */
static bool auto_apply_layers(bContext *C,
                              OpCtx &c,
                              const std::shared_ptr<LayerDesc> &before,
                              const Vector<TransformTarget> &targets)
{
  SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr) {
    return false;
  }
  c.bmain = CTX_data_main(C);
  c.flat = ED_space_image(sima);
  if (c.flat == nullptr || !stack_read(c.flat, c.st)) {
    return false;
  }
  ReportList *reports = CTX_wm_reports(C);
  bool any = false;
  /* BFA - paint layers (round 14): with Auto Apply OFF only the layers that a Global scale SKEWED (runtime shear != 0, their
   * stored placement cannot hold a parallelogram) are applied: "skew overrides the setting". With it on every transformed
   * layer is applied as before. A skewed layer that cannot be applied (8-bit layer in a float painting) goes back to its
   * values from before the transform and the user is told. Lost if reverted: a skewing Global scale stays a plain scale. */
  const bool option = layer_auto_apply_enabled(C);
  int skewed = 0;
  for (const TransformTarget &t : targets) {
    const int k = layer_index_of_group(c.flat, t.idp);
    if (k < 0 || k >= int(c.st.layers.size()) || !c.st.layers[k].has_transform() ||
        !c.st.effective_params()[k].visible || c.st.effective_params()[k].locked)
    {
      continue; /* never resample a hidden or locked layer (the targets exclude them already, belt and braces) */
    }
    const bool skew = c.st.layers[k].shear != 0.0f;
    if (!option && !skew) {
      continue;
    }
    if (!apply_core(reports, c, k)) {
      if (skew) {
        BKE_report(reports, RPT_WARNING, "Global scale: the skewed layer could not be applied, it keeps its size from before");
        c.st.layers[k].offset_x = t.offset[0];
        c.st.layers[k].offset_y = t.offset[1];
        c.st.layers[k].scale = t.scale[0];
        c.st.layers[k].scale_y = t.scale[1];
        c.st.layers[k].rotation = t.rotation;
        c.st.layers[k].shear = 0.0f;
        layer_runtime_shear_set(t.idp, 0.0f);
        any = true; /* the stack is written back with the restored values */
      }
      else {
        BKE_report(reports, RPT_WARNING, "Auto Apply: a transform was kept as it is, it could not be applied");
      }
      continue;
    }
    if (skew) {
      skewed++;
    }
    layer_runtime_shear_set(t.idp, 0.0f); /* baked: the placement is the identity now */
    any = true;
  }
  if (skewed > 0) {
    BKE_reportf(reports, RPT_INFO, "Global scale skewed %d layer(s): applied to the pixels", skewed);
  }
  /* BFA - end */
  if (!any) {
    return false;
  }
  stack_write(c.flat, c.st);
  mark_out_of_date(c.flat);
  DEG_id_tag_update(&c.flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, c.flat);
  request_lazy_refresh(C);
  c.undo.desc_flat = c.flat->id.name + 2;
  c.undo.flat_uid = c.flat->id.session_uid;
  c.undo.desc_before = before;
  return true;
}
/* BFA - end */

/** Whether the transform operator that runs now will make a generic undo push when it ends (see
 * #layer_transform_operator_note). */
static bool g_transform_op_pushes = false;

void layer_transform_operator_note(const wmOperator *op)
{
  g_transform_op_pushes = (op->type->flag & OPTYPE_UNDO) != 0 && op->opm == nullptr;
}

/** The transform of the active layer is confirmed: records ONE complete layer step (stack description before / after,
 * plus the pixels when Auto Apply resampled the layer). Called from the convert type's after-transform callback, so it
 * needs nothing else from the operator that runs the transform.
 *
 * When that operator makes its own generic undo push right after (top level: `wm->op_undo_depth <= 1`, has undo, no
 * macro) the layer step is pushed `skip` WITHOUT a follower and the generic push, named like the operator ("Move",
 * "Transform" ...), is the visible step, so the redo panel and Adjust Last Operation find "their" step by name and
 * nothing is swallowed or merged by name. Otherwise (`undo=False` script, nested in another operator, a macro) no
 * generic push of this operator comes, and a `skip` step must never be the active one when the main loop runs (an
 * invalid state), so the layer step gets its own visible follower like any layer operator. With no undo type (Global
 * Undo off in Object Mode) the layer step is visible itself. */
void layer_transform_complete(bContext *C, const char *name, const TransformTarget &target)
{
  UndoStack *ustack = ED_undo_stack_get();
  const wmWindowManager *wm = CTX_wm_manager(C);
  const bool caller_pushes = g_transform_op_pushes && wm != nullptr && wm->op_undo_depth <= 1;
  g_transform_op_pushes = false;
  OpCtx c;
  const bool applied = auto_apply_needed(C, Vector<TransformTarget>{target}) && auto_apply_layers(C, c, target.desc_before, Vector<TransformTarget>{target});
  layer_runtime_shear_clear(); /* BFA - paint layers (round 14): the transform is over, nothing stays sheared */
  if (ustack == nullptr || ustack->step_init != nullptr) {
    return;
  }
  Impl impl = applied ? std::move(c.undo) : Impl();
  if (!applied) {
    impl.desc_flat = target.flat ? target.flat->id.name + 2 : "";
    impl.flat_uid = target.flat ? target.flat->id.session_uid : 0;
    impl.desc_before = target.desc_before;
  }
  push_step(C, name, impl, caller_pushes);
}

/* BFA - paint layers (round 11): the several-layer form of #layer_transform_complete (same push rules, one step). */
void layer_transform_complete_multi(bContext *C, const char *name, const Vector<TransformTarget> &targets)
{
  if (targets.is_empty()) {
    return;
  }
  UndoStack *ustack = ED_undo_stack_get();
  const wmWindowManager *wm = CTX_wm_manager(C);
  const bool caller_pushes = g_transform_op_pushes && wm != nullptr && wm->op_undo_depth <= 1;
  g_transform_op_pushes = false;
  OpCtx c;
  const TransformTarget &first = targets[0];
  const bool applied = auto_apply_needed(C, targets) && auto_apply_layers(C, c, first.desc_before, targets);
  layer_runtime_shear_clear(); /* BFA - paint layers (round 14) */
  if (ustack == nullptr || ustack->step_init != nullptr) {
    return;
  }
  Impl impl = applied ? std::move(c.undo) : Impl();
  if (!applied) {
    impl.desc_flat = first.flat ? first.flat->id.name + 2 : "";
    impl.flat_uid = first.flat ? first.flat->id.session_uid : 0;
    impl.desc_before = first.desc_before;
  }
  push_step(C, name, impl, caller_pushes);
}
/* BFA - end */

/* BFA - paint layers (round 11): the cage drag of several layers ended (confirm): one step, its own visible follower. */
void layer_gizmo_complete_multi(bContext *C, const char *name, const Vector<TransformTarget> &targets)
{
  if (targets.is_empty()) {
    return;
  }
  UndoStack *ustack = ED_undo_stack_get();
  OpCtx c;
  const TransformTarget &first = targets[0];
  const bool applied = auto_apply_needed(C, targets) && auto_apply_layers(C, c, first.desc_before, targets);
  layer_runtime_shear_clear(); /* BFA - paint layers (round 14) */
  if (ustack == nullptr || ustack->step_init != nullptr) {
    return;
  }
  Impl impl = applied ? std::move(c.undo) : Impl();
  if (!applied) {
    impl.desc_flat = first.flat ? first.flat->id.name + 2 : "";
    impl.flat_uid = first.flat ? first.flat->id.session_uid : 0;
    impl.desc_before = first.desc_before;
  }
  push_step(C, name, impl, false);
}
/* BFA - end */

/** The cage drag ended (confirm): the same step, with its own visible follower (no operator pushes one). */
void layer_gizmo_complete(bContext *C, const char *name, const TransformTarget &target)
{
  UndoStack *ustack = ED_undo_stack_get();
  OpCtx c;
  const bool applied = auto_apply_needed(C, Vector<TransformTarget>{target}) && auto_apply_layers(C, c, target.desc_before, Vector<TransformTarget>{target});
  layer_runtime_shear_clear(); /* BFA - paint layers (round 14): the transform is over, nothing stays sheared */
  if (ustack == nullptr || ustack->step_init != nullptr) {
    return;
  }
  Impl impl = applied ? std::move(c.undo) : Impl();
  if (!applied) {
    impl.desc_flat = target.flat ? target.flat->id.name + 2 : "";
    impl.flat_uid = target.flat ? target.flat->id.session_uid : 0;
    impl.desc_before = target.desc_before;
  }
  push_step(C, name, impl, false);
}

/** \} */

/** Back to the default placement, nothing is resampled. */
static wmOperatorStatus layer_transform_clear_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  Vector<int> targets;
  if (!op_begin(C, op, c, true) || !transform_targets(op, c, targets)) {
    return OPERATOR_CANCELLED;
  }
  /* BFA - paint layers (round 11): every selected unlocked layer that has a transform. */
  bool any = false;
  for (const int i : targets) {
    Layer &e = c.st.layers[i];
    if (!e.has_transform()) {
      continue;
    }
    any = true;
    e.offset_x = e.offset_y = 0.0f;
    e.scale = e.scale_y = 1.0f;
    e.rotation = 0.0f;
  }
  if (!any) {
    BKE_report(op->reports,
               RPT_INFO,
               targets.size() == 1 ? "The layer has no transform to clear" :
                                     "None of the selected layers has a transform to clear");
    return OPERATOR_CANCELLED;
  }
  /* BFA - end */
  return op_finish(C, op, c, true);
}

enum {
  LAYER_FIT_FIT = 0,
  LAYER_FIT_FILL = 1,
  LAYER_FIT_CENTER = 2,
  /** Both axes fill the canvas independently (aspect not kept). */
  LAYER_FIT_STRETCH = 3,
};

static bool fit_one_layer(wmOperator *op, OpCtx &c, int i);

/** Place the layer on the canvas by offset and scale only (no resample). The rotation is kept. */
static wmOperatorStatus layer_fit_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  Vector<int> targets;
  if (!op_begin(C, op, c, true) || !transform_targets(op, c, targets)) {
    return OPERATOR_CANCELLED;
  }
  /* BFA - paint layers (round 11): each selected unlocked layer is fitted against the canvas on its own. */
  for (const int i : targets) {
    if (!fit_one_layer(op, c, i)) {
      return OPERATOR_CANCELLED;
    }
  }
  /* BFA - end */
  return op_finish(C, op, c, true);
}

/** Fit / Fill / Stretch / Center of one layer (the body of the single-layer operator). */
static bool fit_one_layer(wmOperator *op, OpCtx &c, const int i)
{
  Layer &e = c.st.layers[i];
  int fw, fh, lw, lh;
  bool f_float, l_float;
  if (!image_size_type(c.flat, fw, fh, f_float) || !image_size_type(e.image, lw, lh, l_float)) {
    BKE_report(op->reports, RPT_ERROR, "The image has no pixels");
    return false;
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
  return true;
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
  Vector<int> targets;
  if (!op_begin(C, op, c, true) || !transform_targets(op, c, targets)) {
    return OPERATOR_CANCELLED;
  }
  const SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "The 2D cursor belongs to an Image Editor");
    return OPERATOR_CANCELLED;
  }
  /* BFA - paint layers (round 11): with several layers the CENTRE OF THEIR BOUNDING BOX goes onto the cursor, the layers
   * keep their places relative to each other (a layer on its own: its own centre, as before). Lost: one layer only. */
  if (targets.size() > 1) {
    int fw, fh;
    bool f_float;
    float center[2];
    if (!image_size_type(c.flat, fw, fh, f_float) || !targets_bbox_center(c, targets, center)) {
      BKE_report(op->reports, RPT_ERROR, "The image has no pixels");
      return OPERATOR_CANCELLED;
    }
    const float dx = sima->cursor[0] * float(fw) - center[0];
    const float dy = sima->cursor[1] * float(fh) - center[1];
    for (const int k : targets) {
      c.st.layers[k].offset_x += dx;
      c.st.layers[k].offset_y += dy;
    }
    return op_finish(C, op, c, true);
  }
  const int i = targets[0];
  /* BFA - end */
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
static bool flip_one_layer(wmOperator *op, OpCtx &c, int i, bool horizontal);

static wmOperatorStatus layer_flip_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  Vector<int> targets;
  if (!op_begin(C, op, c, true) || !transform_targets(op, c, targets)) {
    return OPERATOR_CANCELLED;
  }
  const bool horizontal = RNA_enum_get(op->ptr, "direction") == 0;
  /* BFA - paint layers (round 11): every selected unlocked layer is flipped about its own centre, in one step. */
  for (const int i : targets) {
    if (!flip_one_layer(op, c, i, horizontal)) {
      return OPERATOR_CANCELLED;
    }
  }
  /* BFA - end */
  return op_finish(C, op, c, true);
}

/** Flip of one layer (the body of the single-layer operator). */
static bool flip_one_layer(wmOperator *op, OpCtx &c, const int i, const bool horizontal)
{
  Layer &e = c.st.layers[i];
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
      return false;
    }
    c.undo.add_created(fresh);
    e.image = fresh;
    target = fresh;
  }
  else if (g_group.active) {
    c.undo.add_modified(e.image); /* a group merges records by name: pixels, not a parameter */
  }
  else {
    c.undo.add_flip(e.image, horizontal);
  }
  if (!flip_pixels(target, horizontal)) {
    BKE_report(op->reports, RPT_ERROR, "The layer has no pixels");
    return false;
  }
  e.rotation = -e.rotation;
  return true;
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

/** Every static of this file back to its initial state (see the list in the header comment). */
static void reset_session_state()
{
  g_color = ColorPending(); /* round 12 */
  g_pending.clear();
  g_pending.shrink_to_fit();
  /* BFA - fix round 8 item 3: the recorded selections hold stack descriptions (guarded IDProperty copies): freed here, before
   * the guarded allocator is checked at exit. Without it "Not freed memory blocks" and a crash at quit. */
  g_pending_selection.clear();
  g_pending_selection.shrink_to_fit();
  /* BFA - end */
  g_reread.clear();
  g_restored.clear();
  g_memfile_decoded = false;
  g_transform_running = false;
  g_transform_op_pushes = false;
  g_group = UndoGroup();
  g_lazy.running = false; /* its modal operator and timer go away with the old windows */
  forget_session_state();
}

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
  /* BFA - paint layers (round 14): never end while a gizmo of this region is being dragged. The cage drag asks for a refresh
   * (#request_lazy_refresh from its value setter), so this operator's handler belongs to the region of the cage; when a modal
   * handler ends, #wm_gizmomaps_handled_modal_update (wm_event_system.cc) ends the MODAL gizmo of that region too (it frees its
   * interaction data) while the gizmo tweak operator keeps running: its next event (a timer tick is enough) called the modal
   * callback of the cage with null interaction data (EXCEPTION_ACCESS_VIOLATION in gizmo_cage2d_modal after a pause of the
   * mouse of 0.35 s or more in the middle of a drag). The refresh simply waits until the drag is over. Lost if reverted: the
   * crash comes back, for every handle and orientation. */
  {
    const ARegion *region = CTX_wm_region(C);
    if (layer_gizmo_tweaking() ||
        (region && region->runtime && region->runtime->gizmo_map && WM_gizmomap_get_modal(region->runtime->gizmo_map)))
    {
      return OPERATOR_RUNNING_MODAL | OPERATOR_PASS_THROUGH;
    }
  }
  /* BFA - end */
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

/** BFA - paint layers (round 14), test support: put a RUNTIME shear on a layer (the state of a Global scale in progress) so the tests
 * can compare the live drawing and the flatten of a sheared layer with a numpy reference without driving a transform. Nothing is
 * stored; `shear` 0 (or #layer_runtime_shear_clear through any transform end) removes it. */
static wmOperatorStatus layer_test_shear_exec(bContext *C, wmOperator *op)
{
  OpCtx c;
  int i = 0;
  if (!op_begin(C, op, c, true) || !layer_index(op, c, i)) {
    return OPERATOR_CANCELLED;
  }
  layer_runtime_shear_set(layer_group_at(c.flat, i), RNA_float_get(op->ptr, "shear"));
  mark_out_of_date(c.flat);
  DEG_id_tag_update(&c.flat->id, 0);
  WM_event_add_notifier(C, NC_IMAGE | NA_EDITED, c.flat);
  return OPERATOR_FINISHED;
}

/** Test aid (fix round 8 item 10): write what the transform tools, the pivot, the box and the cage gizmo work on to the file
 * `filepath` (overwritten): the target layers (storage indices), the bounds of the 2D box (UV units), the pivot and the layer
 * the cage is on. The tests compare them, one list must feed all of them. */
static wmOperatorStatus layer_info_exec(bContext *C, wmOperator *op)
{
  char path[FILE_MAX];
  RNA_string_get(op->ptr, "filepath", path);
  FILE *f = path[0] ? fopen(path, "w") : stdout;
  if (f == nullptr) {
    return OPERATOR_CANCELLED;
  }
  Vector<TransformTarget> targets;
  const char *reason = nullptr;
  const bool ok = layer_transform_targets(C, targets, &reason);
  fprintf(f, "targets_ok=%d targets=", int(ok));
  for (const TransformTarget &t : targets) {
    fprintf(f, "%d,", t.index);
  }
  fprintf(f, "\n");
  float lo[2] = {0, 0}, hi[2] = {0, 0}, pv[2] = {0, 0};
  const bool has_bounds = layer_gizmo2d_bounds(C, lo, hi);
  const bool has_pivot = layer_gizmo2d_pivot(C, pv);
  fprintf(f, "bounds=%d %.6f %.6f %.6f %.6f\n", int(has_bounds), lo[0], lo[1], hi[0], hi[1]);
  fprintf(f, "pivot=%d %.6f %.6f\n", int(has_pivot), pv[0], pv[1]);
  int gi;
  bool multi, hidden;
  const bool linked = layer_gizmo_debug(gi, multi, hidden);
  fprintf(f, "cage=%d index=%d multi=%d hidden=%d\n", int(linked), gi, int(multi), int(hidden));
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
BFA_LAYER_OT(
    OT_layer_merge_selected,
    "IMAGE_OT_bfa_layer_merge_selected",
    "Merge Selected Layers",
    "Merge the selected layers into the lowest of them, blending them in stack order with their "
    "blend modes and opacity. The merged layer keeps the name and the place of the lowest. Not "
    "possible when one of them is locked",
    ed::image_layers::layer_merge_selected_exec,
    0,
    ed::image_layers::layer_merge_selected_poll)
static void OT_layer_key(wmOperatorType *ot)
{
  static const EnumPropertyItem items[] = {
      {ed::image_layers::LAYER_KEY_DELETE, "DELETE", 0, "Delete", "Delete the selected layers"},
      {ed::image_layers::LAYER_KEY_DUPLICATE, "DUPLICATE", 0, "Duplicate", "Duplicate the selected layers"},
      {ed::image_layers::LAYER_KEY_GROUP, "GROUP", 0, "Group", "Group the selected layers"},
      {ed::image_layers::LAYER_KEY_MERGE_SELECTED, "MERGE_SELECTED", 0, "Merge Selected", "Merge the selected layers"},
      {ed::image_layers::LAYER_KEY_SELECT_ALL, "SELECT_ALL", 0, "Select All", "Select every layer"},
      {ed::image_layers::LAYER_KEY_DESELECT_ALL, "DESELECT_ALL", 0, "Select None", "Deselect every layer"},
      {0, nullptr, 0, nullptr, nullptr},
  };
  ot->name = "Layer Key";
  ot->idname = "IMAGE_OT_bfa_layer_key";
  ot->description = "Layer list actions for the keyboard: only active in View and Paint mode of a layered image";
  ot->exec = ed::image_layers::layer_key_exec;
  ot->poll = ed::image_layers::layer_key_poll;
  ot->flag = OPTYPE_INTERNAL;
  RNA_def_enum(ot->srna, "action", items, 0, "Action", "");
  /* One name per action, so the keymap preferences list what the key does. */
  ot->get_name = [](wmOperatorType *ot, PointerRNA *ptr) -> std::string {
    if (ptr && RNA_struct_find_property(ptr, "action")) {
      switch (RNA_enum_get(ptr, "action")) {
        case ed::image_layers::LAYER_KEY_DELETE:
          return "Delete Layers";
        case ed::image_layers::LAYER_KEY_DUPLICATE:
          return "Duplicate Layers";
        case ed::image_layers::LAYER_KEY_GROUP:
          return "Group Layers";
        case ed::image_layers::LAYER_KEY_MERGE_SELECTED:
          return "Merge Selected Layers";
        case ed::image_layers::LAYER_KEY_SELECT_ALL:
          return "Select All Layers";
        default:
          return "Deselect All Layers";
      }
    }
    return ot->name;
  };
}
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
/** BFA - paint layers (round 12): test support for the tests that click with real events. Finds the rectangle (window pixels) of every
 * interactive button of the REGION it runs in (a 2 px grid of #ui::region_but_find_rect_over, the same hit test the mouse uses) and
 * writes one line per button: `x0 y0 x1 y1 <TAB> label <TAB> property identifier <TAB> tooltip label`. The tests find
 * their click targets here instead of using positions measured on one window size. Lost: the tests would need constants. */
static wmOperatorStatus ui_rects_exec(bContext *C, wmOperator *op)
{
  ARegion *region = CTX_wm_region(C);
  if (region == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "No region");
    return OPERATOR_CANCELLED;
  }
  struct Hit {
    ui::Button *but;
    int x0, y0, x1, y1;
  };
  std::vector<Hit> hits;
  const rcti &win = region->winrct;
  for (int y = win.ymin; y <= win.ymax; y += 2) {
    for (int x = win.xmin; x <= win.xmax; x += 2) {
      rcti r;
      r.xmin = r.xmax = x;
      r.ymin = r.ymax = y;
      ui::Button *b = ui::region_but_find_rect_over(region, &r);
      if (b == nullptr) {
        continue;
      }
      Hit *h = nullptr;
      for (Hit &k : hits) {
        if (k.but == b) {
          h = &k;
          break;
        }
      }
      if (h == nullptr) {
        hits.push_back({b, x, y, x, y});
      }
      else {
        h->x0 = std::min(h->x0, x);
        h->y0 = std::min(h->y0, y);
        h->x1 = std::max(h->x1, x);
        h->y1 = std::max(h->y1, y);
      }
    }
  }
  char path[FILE_MAX];
  RNA_string_get(op->ptr, "filepath", path);
  FILE *f = path[0] ? fopen(path, "w") : stdout;
  if (f == nullptr) {
    BKE_report(op->reports, RPT_ERROR, "Cannot write the file");
    return OPERATOR_CANCELLED;
  }
  for (const Hit &h : hits) {
    fprintf(f,
            "%d %d %d %d\t%s\t%s\t%s\n",
            h.x0,
            h.y0,
            h.x1,
            h.y1,
            ui::button_string_get_label(*h.but).c_str(),
            ui::button_string_get_rna_property_identifier(*h.but).c_str(),
            ui::button_string_get_tooltip_label(*h.but).c_str());
  }
  if (f != stdout) {
    fclose(f);
  }
  return OPERATOR_FINISHED;
}

BFA_LAYER_OT(OT_ui_rects,
             "IMAGE_OT_bfa_ui_rects",
             "Dump Button Rectangles",
             "Write the rectangles of the buttons of the region to a text file (internal, used by the tests)",
             ui_rects_exec,
             OPTYPE_INTERNAL,
             nullptr)
BFA_LAYER_OT(OT_layer_test_shear,
             "IMAGE_OT_bfa_layer_test_shear",
             "Set Runtime Shear",
             "Put a runtime shear on a layer, as a Global scale in progress does (internal, used by the tests, nothing is stored)",
             ed::image_layers::layer_test_shear_exec,
             OPTYPE_INTERNAL,
             nullptr)
BFA_LAYER_OT(OT_layer_info,
             "IMAGE_OT_bfa_layer_info",
             "Dump Layer Targets",
             "Write the layers the transform, the pivot, the box and the cage work on to a text file (internal, used by the tests)",
             ed::image_layers::layer_info_exec,
             OPTYPE_INTERNAL,
             nullptr)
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
  if (CTX_wm_manager(C) == nullptr) {
    return;
  }
  /* BFA - paint layers (fix round 9 item 6): never start a second refresh while one is alive. The old test (a tick in the last
   * second) started a second modal operator whenever the main loop stalled for a second (a long flatten inside a tick), and two
   * of them re-flatten and fight over the timer. Alive = the modal operator is really on a window, asked of the window manager;
   * the flag alone can be stale (a window closed under it, see #reset_session_state). */
  if (g_lazy.running) {
    const wmOperatorType *ot = WM_operatortype_find("IMAGE_OT_bfa_layers_lazy_refresh", true);
    for (wmWindow &win : CTX_wm_manager(C)->windows) {
      if (ot && WM_operator_find_modal_by_type(&win, ot)) {
        return;
      }
    }
    g_lazy.running = false;
  }
  /* BFA - end */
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

void ed::image_layers::after_memfile_decode(bContext *C, Main *bmain, const UndoStep *memfile_step)
{
  layer_ops_after_memfile_decode(C, bmain, memfile_step);
  after_memfile_undo(C, bmain);
}

static bCallbackFuncStore g_cb_save_pre = {};
static bCallbackFuncStore g_cb_render_init = {};
static bCallbackFuncStore g_cb_load_pre = {};
static bCallbackFuncStore g_cb_load_post = {};
static bCallbackFuncStore g_cb_exit_pre = {};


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
  g_cb_load_pre.func = [](Main *, PointerRNA **, int, void *) { ed::image_layers::reset_session_state(); };
  /* Before the guarded allocator shuts down: statics that own guarded memory (an open undo group holds parsed stacks
   * with their IDProperties) must be empty by then, or the quit reports a leak and can crash. */
  g_cb_exit_pre.func = [](Main *, PointerRNA **, int, void *) { ed::image_layers::reset_session_state(); };
  g_cb_load_post.func = [](Main *bmain, PointerRNA **, int, void *) { adopt_loaded_flats(bmain); };
  BKE_callback_add(&g_cb_save_pre, BKE_CB_EVT_SAVE_PRE);
  BKE_callback_add(&g_cb_render_init, BKE_CB_EVT_RENDER_INIT);
  BKE_callback_add(&g_cb_load_pre, BKE_CB_EVT_LOAD_PRE);
  BKE_callback_add(&g_cb_load_post, BKE_CB_EVT_LOAD_POST);
  BKE_callback_add(&g_cb_exit_pre, BKE_CB_EVT_EXIT_PRE);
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
  add(OT_layer_merge_selected, "IMAGE_OT_bfa_layer_merge_selected", false);
  add(OT_layer_key, "IMAGE_OT_bfa_layer_key", false);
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
  ot = add(OT_ui_rects, "IMAGE_OT_bfa_ui_rects", false);
  RNA_def_string_file_path(ot->srna, "filepath", nullptr, FILE_MAX, "File Path", "Text file to write");
  ot = add(OT_layer_test_shear, "IMAGE_OT_bfa_layer_test_shear", false);
  RNA_def_int(ot->srna, "index", -1, -1, 4096, "Index", "Layer, -1 = the active one", -1, 4096);
  RNA_def_float(ot->srna, "shear", 0.0f, -1e3f, 1e3f, "Shear", "Runtime shear along the layer's own X axis", -2.0f, 2.0f);
  ot = add(OT_layer_info, "IMAGE_OT_bfa_layer_info", false);
  RNA_def_string_file_path(ot->srna, "filepath", nullptr, FILE_MAX, "File Path", "Text file to write");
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
