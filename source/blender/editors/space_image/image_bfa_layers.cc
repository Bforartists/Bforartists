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
 * The flat's own buffer is the blended RESULT of the stack, kept so that materials, the
 * compositor, renders and plain Blender (which ignores `bfa_paint`) see the picture. The editor
 * itself draws the stack on the GPU (draw/engines/image/image_drawing_mode_layers.cc), so the flat
 * only has to be right when somebody other than the editor reads it. That gives the "out of date"
 * rule below.
 *
 * Alpha convention (invariant everywhere in these files): float buffers are PREMULTIPLIED, byte
 * buffers are STRAIGHT, exactly as Blender stores them. Byte sRGB stacks are blended on the stored
 * (sRGB encoded) bytes, float stacks in scene linear.
 *
 * Out of date rule: a whole-image #flatten records, for the flat, (1) a runtime signature of the
 * stack (layer image session ids, visibility, reference, opacity, blend, transform), (2) a pixel
 * token per layer image, (3) the full update id of the flat's own buffer, and tags that buffer
 * with #FLATTENED_FLAG. #is_out_of_date compares all of it. The pixel token is the ImBuf's full
 * update id (replaced by every whole-buffer write: Python pixel writes, undo snapshots, resize)
 * and its dirty flag. The dirty flag is what notices a Python write into a layer image: the write
 * leaves the buffer dirty, a token recorded earlier says clean. A Python write into the flat
 * itself replaces the flat's full update id. A regenerated flat buffer (colour space change,
 * reload, undo) has no #FLATTENED_FLAG. Parameter changes and memfile undo never flatten, they
 * only make the signature differ; #reflatten_all (lazy timer, before save, render, image save and
 * pack) refreshes. A partial flatten (stroke end) never records anything. Strokes of the editor
 * change a layer by regions only (no full-update id), the stroke end flattens the region itself.
 *
 * The pointer-free `signature` string in the group (layer image names, parameters and a checksum
 * of the packed bytes of every layer image and of the flat, see #persistent_signature) is written
 * only by #pack_stack: from the save callback, from the Layers panel's pack operator and from
 * nothing else. #IMAGE_OT_pack and Image.pack() store no signature (a flat packed that way and
 * written without the save callback is re-blended on load, which is always correct). After a file
 * load a flat is trusted only when the string matches the stack as loaded and the flat's pixels
 * were saved (packed), see #adopt_loaded_flats. Pixels changed by vanilla Blender (a layer painted
 * and packed, or the flat painted) change the checksum, so such a flat is re-blended.
 *
 * Callers: paint_image_2d.cc (stroke redirect, #layer_region_painted, #layer_image_edited),
 * image_undo.cc, memfile_undo.cc, image_ops.cc / rna_image_api.cc / render_internal.cc (refresh
 * before save, pack, render), the draw engine (#stack_read) and image_bfa_layer_ops.cc (layer
 * operations, callbacks).
 *
 * Known limits: single tile (no UDIM) images only; a visible layer must have the same float/byte
 * type as the flat; blend modes other than the ten listed below composite as Mix; the runtime maps
 * are keyed by session uid and are cleared before a file load; pixel changes of a layer image by
 * 3D texture painting on that layer image itself are not noticed (paint it in the Image Editor).
 */

#include "BLI_listbase.hh"
#include "BLI_math_base.hh"
#include "BLI_rect.hh"
#include "BLI_string.hh"
#include "BLI_task.hh"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_idprop.hh"
#include "BKE_image.hh"
#include "BKE_lib_id.hh"
#include "BKE_main.hh"
#include "BKE_report.hh"

#include "DNA_ID.h"
#include "DNA_image_types.h"
#include "DNA_packedFile_types.h"
#include "DNA_scene_types.h"
#include "DNA_space_types.h"
#include "DNA_windowmanager_types.h"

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

#include "image_bfa_layer_ops.hh"

#include "BLI_array.hh"
#include "BLI_map.hh"
#include "BLI_set.hh"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace blender::ed::image_layers {

/* -------------------------------------------------------------------- */
/** \name Stack reader and writer
 * \{ */

/** Child \a name of \a group when it has exactly \a type, else null (also for a null or non-group
 * \a group). */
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

/** Integer key \a name of \a group; \a fallback when absent or of a type that is not numeric.
 * Python writes ints, bools or doubles for the same key, all read the same. */
static int read_int(const IDProperty *group, const char *name, const int fallback)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(group, name);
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
    case IDP_FLOAT:
      return int(IDP_float_get(p));
    default:
      return fallback;
  }
}

/** Float key \a name of \a group; \a fallback when absent or not numeric (Python writes doubles).
 */
static float read_float(const IDProperty *group, const char *name, const float fallback)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(group, name);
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
    case IDP_BOOLEAN:
      return IDP_bool_get(p) ? 1.0f : 0.0f;
    default:
      return fallback;
  }
}

static bool key_in(const char *key, const char *const *list)
{
  for (; *list; list++) {
    if (STREQ(key, *list)) {
      return true;
    }
  }
  return false;
}

static const char *const ROOT_KEYS[] = {
    "version", "active", "count", "layers", "signature", nullptr};
static const char *const LAYER_KEYS[] = {"image",
                                         "name",
                                         "visible",
                                         "locked",
                                         "opacity",
                                         "blend",
                                         "reference",
                                         "offset_x",
                                         "offset_y",
                                         "scale",
                                         "scale_y",
                                         "rotation",
                                         "depth",
                                         "group",
                                         "level",
                                         "expanded",
                                         "selected",
                                         nullptr};

/** Deep copies of the children of \a group whose key is not in \a known. */
static void copy_unknown_keys(const IDProperty *group,
                              const char *const *known,
                              std::vector<std::shared_ptr<IDProperty>> &r_out)
{
  r_out.clear();
  for (const IDProperty &child : group->data.group) {
    if (!key_in(child.name, known)) {
      r_out.push_back(std::shared_ptr<IDProperty>(IDP_CopyProperty(&child),
                                                  [](IDProperty *p) { IDP_FreeProperty(p); }));
    }
  }
}

/* A stack whose nesting does not hold together (written by a script, a hand edited file, an older
 * build that inserted a layer between the children of a group) must still open, and must keep as
 * much of its structure as possible: the repair is local. Walking from the top of the stack down,
 * the levels allowed for an entry are 0 up to one above the innermost group still open; a level
 * outside that range is clamped to the nearest valid one. A group is never turned into a layer and
 * never dropped; the image pointer of a group (a group has none) is ignored. */
static void sanitize_levels(Vector<Layer> &layers)
{
  Vector<int> open; /* levels of the groups open at the current position, outermost first */
  for (int64_t i = layers.size() - 1; i >= 0; i--) {
    Layer &l = layers[i];
    const int allowed = open.is_empty() ? 0 : open.last() + 1;
    l.level = math::min(l.level, allowed);
    while (!open.is_empty() && open.last() >= l.level) {
      open.remove_last();
    }
    if (l.is_group) {
      l.image = nullptr;
      open.append(l.level);
    }
  }
}

bool stack_read(const Image *flat, Stack &r_stack)
{
  r_stack.layers.clear();
  r_stack.active = 0;
  r_stack.signature.clear();
  r_stack.extra.clear();
  if (flat == nullptr || flat->id.properties == nullptr) {
    return false;
  }
  const IDProperty *root = group_child(flat->id.properties, "bfa_paint", IDP_GROUP);
  if (root == nullptr) {
    return false;
  }
  r_stack.version = read_int(root, "version", 0);
  const int count = read_int(root, "count", 0);
  if (r_stack.version < 1 || r_stack.version > 3 || count <= 0 || count > 512) {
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
    const IDProperty *img = group_child(lg, "image", IDP_ID);
    /* A group needs no image pointer: Python cannot store a null ID pointer, so a group written by
     * a script (the OpenRaster import) has none. The native writer always stores one (null), which
     * is what keeps the group readable as an empty slot by a reader from before groups existed. */
    const bool entry_is_group = read_int(lg, "group", 0) != 0;
    /* A null ID pointer (layer image deleted) stays in the stack as an empty slot. */
    if ((img == nullptr && !entry_is_group) ||
        (img != nullptr && IDP_ID_get(img) != nullptr && GS(IDP_ID_get(img)->name) != ID_IM))
    {
      r_stack.layers.clear();
      return false;
    }
    Layer l;
    l.src = const_cast<IDProperty *>(lg);
    l.image = img ? reinterpret_cast<Image *>(IDP_ID_get(img)) : nullptr;
    if (const IDProperty *nm = group_child(lg, "name", IDP_STRING)) {
      l.name = IDP_string_get(nm);
    }
    l.visible = read_int(lg, "visible", 1) != 0;
    l.locked = read_int(lg, "locked", 0) != 0;
    l.reference = read_int(lg, "reference", 0) != 0;
    l.blend = read_int(lg, "blend", 0);
    l.opacity = math::clamp(read_float(lg, "opacity", 1.0f), 0.0f, 1.0f);
    l.offset_x = read_float(lg, "offset_x", 0.0f);
    l.offset_y = read_float(lg, "offset_y", 0.0f);
    l.scale = read_float(lg, "scale", 1.0f);
    /* BFA - paint layers: non-uniform scale. `scale_y` is optional, absent = same as `scale`, so a
     * file without it (every uniform layer) reads and writes exactly as before. */
    l.scale_y = read_float(lg, "scale_y", l.scale);
    /* BFA - end */
    l.rotation = read_float(lg, "rotation", 0.0f);
    /* BFA - paint layers (round 14): the RUNTIME shear of a Global scale in progress (never stored, see #layer_runtime_shear_set):
     * 0 for every layer outside such a transform. Lost if reverted: the live preview of a skewing scale is not drawn. */
    l.shear = layer_runtime_shear_get(lg);
    /* BFA - end */
    l.depth = read_float(lg, "depth", 0.0f);
    l.is_group = read_int(lg, "group", 0) != 0;
    l.level = math::max(read_int(lg, "level", 0), 0);
    l.expanded = read_int(lg, "expanded", 1) != 0;
    /* BFA - paint layers (round 9): optional key `selected` (FORMAT.md v1.7), a display state like `expanded`: not in the
     * signature, never marks the flat stale. Lost if reverted: the multi-selection of layers is dropped by every rewrite. */
    l.selected = read_int(lg, "selected", 0) != 0;
    /* BFA - end */
    if (!(l.scale > 1e-6f) || !std::isfinite(l.scale)) {
      l.scale = 1.0f;
    }
    if (!(l.scale_y > 1e-6f) || !std::isfinite(l.scale_y)) {
      /* A bad `scale_y` falls back to the repaired X scale (uniform), not to 1. */
      l.scale_y = l.scale;
    }
    /* BFA - paint layers: a script can store NaN / inf; every user of the placement (flatten, GPU
     * drawing, Apply Transform, the cage) would otherwise place the layer nowhere and Apply
     * Transform would wipe it. The RNA getters apply the same repair (rna_image_bfa_layers.inc). */
    if (!std::isfinite(l.offset_x)) {
      l.offset_x = 0.0f;
    }
    if (!std::isfinite(l.offset_y)) {
      l.offset_y = 0.0f;
    }
    if (!std::isfinite(l.rotation)) {
      l.rotation = 0.0f;
    }
    /* BFA - end */
    copy_unknown_keys(lg, LAYER_KEYS, l.extra);
    r_stack.layers.append(std::move(l));
  }
  sanitize_levels(r_stack.layers);
  r_stack.active = math::clamp(read_int(root, "active", 0), 0, count - 1);
  if (const IDProperty *sig = group_child(root, "signature", IDP_STRING)) {
    r_stack.signature = IDP_string_get(sig);
  }
  copy_unknown_keys(root, ROOT_KEYS, r_stack.extra);
  return true;
}

/* In place setters of the writer. An existing key of the right type is changed where it is, any
 * other state of the key is replaced; they never touch the group itself. */
static void set_int_key(IDProperty *group, const char *key, const int value)
{
  IDProperty *p = IDP_GetPropertyFromGroup(group, key);
  if (p != nullptr && p->type == IDP_INT) {
    IDP_int_set(p, value);
    return;
  }
  IDP_ReplaceInGroup(group, IDP_NewInt(value, key));
}

static void set_double_key(IDProperty *group, const char *key, const double value)
{
  IDProperty *p = IDP_GetPropertyFromGroup(group, key);
  if (p != nullptr && p->type == IDP_DOUBLE) {
    IDP_double_set(p, value);
    return;
  }
  IDPropertyTemplate dv = {};
  dv.d = value;
  IDP_ReplaceInGroup(group, IDP_New(IDP_DOUBLE, &dv, key));
}

/** Whole numbers stay ints (as the Python side writes them), anything else is a double. */
static void set_num_key(IDProperty *group, const char *key, const float v)
{
  if (v == std::round(v) && std::abs(v) < 1e9f) {
    set_int_key(group, key, int(v));
  }
  else {
    set_double_key(group, key, double(v));
  }
}

static void remove_key(IDProperty *group, const char *key)
{
  if (IDProperty *p = IDP_GetPropertyFromGroup(group, key)) {
    IDP_FreeFromGroup(group, p);
  }
}

/** Write the values of \a en into the layer group \a lg (new or reused). The user count of the
 * layer image only changes when the image pointer does. */
static void write_layer_values(IDProperty *lg, const Layer &en, const bool is_new)
{
  ID *id = en.image ? &en.image->id : nullptr;
  const IDProperty *old_image = IDP_GetPropertyFromGroup(lg, "image");
  if (old_image == nullptr || old_image->type != IDP_ID || IDP_ID_get(old_image) != id) {
    IDPropertyTemplate idv = {};
    idv.id = id;
    IDP_ReplaceInGroup(lg, IDP_New(IDP_ID, &idv, "image"));
  }
  IDProperty *nm = IDP_GetPropertyFromGroup(lg, "name");
  if (nm != nullptr && nm->type == IDP_STRING) {
    IDP_AssignString(nm, en.name.c_str());
  }
  else {
    IDP_ReplaceInGroup(lg, IDP_NewString(en.name.c_str(), "name"));
  }
  set_int_key(lg, "visible", en.visible ? 1 : 0);
  set_int_key(lg, "locked", en.locked ? 1 : 0);
  set_double_key(lg, "opacity", double(en.opacity));
  set_int_key(lg, "blend", en.blend);
  set_int_key(lg, "reference", en.reference ? 1 : 0);
  set_num_key(lg, "offset_x", en.offset_x);
  set_num_key(lg, "offset_y", en.offset_y);
  /* Optional keys are written only when used, so a stack without them stays what it was. */
  auto optional_num = [&](const char *key, const float v, const float neutral) {
    if (v != neutral) {
      set_num_key(lg, key, v);
    }
    else {
      remove_key(lg, key);
    }
  };
  optional_num("scale", en.scale, 1.0f);
  /* `scale_y` is only stored when it differs from `scale` (non-uniform), see FORMAT.md v1.4. */
  if (en.scale_y != en.scale) {
    set_num_key(lg, "scale_y", en.scale_y);
  }
  else {
    remove_key(lg, "scale_y");
  }
  optional_num("rotation", en.rotation, 0.0f);
  optional_num("depth", en.depth, 0.0f);
  if (en.is_group) {
    set_int_key(lg, "group", 1);
    set_int_key(lg, "expanded", en.expanded ? 1 : 0);
  }
  else {
    remove_key(lg, "group");
    remove_key(lg, "expanded");
  }
  if (en.selected) {
    set_int_key(lg, "selected", 1); /* BFA - paint layers (round 9) */
  }
  else {
    remove_key(lg, "selected");
  }
  if (en.level > 0) {
    set_int_key(lg, "level", en.level);
  }
  else {
    remove_key(lg, "level");
  }
  if (is_new) {
    /* A reused group still holds the unknown keys it was read with. */
    for (const std::shared_ptr<IDProperty> &x : en.extra) {
      IDP_ReplaceInGroup(lg, IDP_CopyProperty(x.get()));
    }
  }
}

void stack_write(Image *flat, const Stack &st)
{
  IDProperty *props = IDP_EnsureProperties(&flat->id);
  IDPropertyTemplate val = {};
  IDProperty *bfa = IDP_GetPropertyFromGroup(props, "bfa_paint");
  const bool fresh_root = bfa == nullptr || bfa->type != IDP_GROUP;
  if (fresh_root) {
    if (bfa != nullptr) {
      IDP_FreeFromGroup(props, bfa);
    }
    bfa = IDP_New(IDP_GROUP, &val, "bfa_paint");
    IDP_AddToGroup(props, bfa);
  }
  bool has_groups = false;
  for (const Layer &en : st.layers) {
    has_groups = has_groups || en.is_group;
  }
  /* BFA - paint layers: version 3 when a layer is scaled non-uniformly (`scale_y` != `scale`).
   * A build that does not know `scale_y` reads only versions 1 and 2, so it counts the image as a
   * plain one instead of editing it and flattening the Y scale. Uniform stacks stay 1 / 2. */
  bool non_uniform = false;
  for (const Layer &en : st.layers) {
    non_uniform = non_uniform || en.scale_y != en.scale;
  }
  set_int_key(bfa, "version", non_uniform ? 3 : (has_groups ? 2 : 1));
  /* BFA - end */
  set_int_key(bfa, "active", st.active);
  set_int_key(bfa, "count", int(st.layers.size()));
  remove_key(bfa, "signature");
  if (fresh_root) {
    for (const std::shared_ptr<IDProperty> &x : st.extra) {
      IDP_ReplaceInGroup(bfa, IDP_CopyProperty(x.get()));
    }
  }
  IDProperty *layers = IDP_GetPropertyFromGroup(bfa, "layers");
  if (layers == nullptr || layers->type != IDP_GROUP) {
    if (layers != nullptr) {
      IDP_FreeFromGroup(bfa, layers);
    }
    layers = IDP_New(IDP_GROUP, &val, "layers");
    IDP_AddToGroup(bfa, layers);
  }

  /* Take every entry group out of `layers` (unlinked, not freed), then link them back in the new
   * order under their new keys. A group nobody claims is freed last: its layer image loses the
   * user the stack held. Names are compared only after all are unlinked, so a key can move to a
   * group that is still holding it. */
  Vector<IDProperty *> old_groups;
  for (IDProperty &child : layers->data.group) {
    old_groups.append(&child);
  }
  for (IDProperty *g : old_groups) {
    IDP_RemoveFromGroup(layers, g);
  }
  Set<IDProperty *> unclaimed;
  for (IDProperty *g : old_groups) {
    unclaimed.add(g);
  }
  for (const int64_t i : st.layers.index_range()) {
    const Layer &en = st.layers[i];
    IDProperty *lg = nullptr;
    bool is_new = true;
    if (en.src != nullptr && unclaimed.remove(en.src)) {
      lg = en.src;
      is_new = false;
    }
    else {
      lg = IDP_New(IDP_GROUP, &val, "L000");
    }
    SNPRINTF(lg->name, "L%03d", int(i));
    write_layer_values(lg, en, is_new);
    IDP_AddToGroup(layers, lg);
  }
  for (IDProperty *g : unclaimed) {
    IDP_FreeProperty(g);
  }
}

bool is_layered(const Image *image)
{
  const IDProperty *root = stack_root(image);
  if (root == nullptr) {
    return false;
  }
  const int version = read_int(root, "version", 0);
  const int count = read_int(root, "count", 0);
  if (version < 1 || version > 3 || count <= 0 || count > 512) {
    return false;
  }
  const IDProperty *layers = group_child(root, "layers", IDP_GROUP);
  if (layers == nullptr) {
    return false;
  }
  char key[16];
  SNPRINTF(key, "L%03d", 0);
  if (group_child(layers, key, IDP_GROUP) == nullptr) {
    return false;
  }
  SNPRINTF(key, "L%03d", count - 1);
  return group_child(layers, key, IDP_GROUP) != nullptr;
}

int layer_level_of_group(const IDProperty *group)
{
  return math::max(read_int(group, "level", 0), 0);
}

bool layer_is_group(const IDProperty *group)
{
  return read_int(group, "group", 0) != 0;
}

/* BFA - paint layers: the version of the stack follows what it contains (FORMAT.md v1.3 / v1.4):
 * 3 when a layer has `scale_y` != `scale`, else 2 with a group, else 1. One function for every writer that
 * does not go through #stack_write (the RNA scale setter, the transform write). */
void sync_stack_version(Image *flat)
{
  IDProperty *root = stack_root(flat);
  if (root == nullptr) {
    return;
  }
  const IDProperty *layers = group_child(root, "layers", IDP_GROUP);
  bool groups = false, non_uniform = false;
  if (layers != nullptr) {
    for (const IDProperty &child : layers->data.group) {
      const IDProperty *lg = &child;
      if (lg->type != IDP_GROUP) {
        continue;
      }
      groups = groups || read_int(lg, "group", 0) != 0;
      const float sx = read_float(lg, "scale", 1.0f);
      non_uniform = non_uniform || (IDP_GetPropertyFromGroup_null(lg, "scale_y") != nullptr &&
                                    read_float(lg, "scale_y", sx) != sx);
    }
  }
  set_int_key(root, "version", non_uniform ? 3 : (groups ? 2 : 1));
}

/* BFA - paint layers (round 14): the RUNTIME shear. A Global scale of a rotated layer turns its rectangle into a parallelogram,
 * which the stored placement (offset, scale, scale_y, rotation) cannot hold and the file format must not learn (FORMAT.md: shear
 * is never stored). While such a transform runs the shear lives in this session table, keyed by the layer's IDProperty group, and
 * #stack_read puts it into #Layer::shear, so the GPU drawing, the flatten and the cage show the layer sheared. It is never
 * written (#stack_write ignores it), the transform end bakes the layer (Apply Transform with the shear) and clears the table; a
 * cancel clears it. The table is only filled between the start and the end of one transform or cage drag. */
static Map<const IDProperty *, float> &runtime_shear_table()
{
  static Map<const IDProperty *, float> table;
  return table;
}

void layer_runtime_shear_set(const IDProperty *group, const float shear)
{
  if (shear == 0.0f) {
    runtime_shear_table().remove(group); /* returns false for an absent key, fine */
  }
  else {
    runtime_shear_table().add_overwrite(group, shear);
  }
}

float layer_runtime_shear_get(const IDProperty *group)
{
  const float *v = runtime_shear_table().lookup_ptr(group);
  return v ? *v : 0.0f;
}

bool layer_runtime_shear_any()
{
  return !runtime_shear_table().is_empty();
}

void layer_runtime_shear_clear()
{
  runtime_shear_table().clear();
}

/* BFA - paint layers (round 14): the linear part of a placement, M = R(rotation) * H(shear) * S(scale_x, scale_y), and its
 * exact decomposition. Convention (see FORMAT.md, "shear is never stored"): column major m[col][row]; S = diag(sx, sy); H = [[1, shear], [0, 1]]
 * (x += shear * y of the already scaled layer); R = counter-clockwise rotation. M = [[a, b], [c, d]] decomposes as
 *   sx = |(a, c)|, rotation = atan2(c, a), sy = det / sx, shear = (cos * b + sin * d) / sy
 * (QR: the first column fixes sx and the rotation, the second gives the rest). The decomposition is unique while sx, sy > 0,
 * i.e. det > 0, which is what every placement the format can store has (a mirror is the Flip operator, done in the pixels).
 * `prev_rotation` only chooses which multiple of 2 pi is returned, the one closest to it, so a rotation never jumps by a
 * turn when the angle crosses +-pi. A shear below 2e-7 reads as 0. A matrix with det <= 1e-12 (a mirror, or collapsed) returns false and changes nothing. */
void placement_matrix(const float rotation, const float shear, const float scale[2], float r_m[2][2])
{
  const double c = std::cos(double(rotation)), s = std::sin(double(rotation));
  const double sx = scale[0], sy = scale[1], sh = shear;
  /* R * [[sx, sh * sy], [0, sy]] */
  r_m[0][0] = float(c * sx);
  r_m[0][1] = float(s * sx);
  r_m[1][0] = float(c * sh * sy - s * sy);
  r_m[1][1] = float(s * sh * sy + c * sy);
}

bool placement_decompose(
    const float m[2][2], const float prev_rotation, float &r_rotation, float &r_shear, float r_scale[2])
{
  const double a = m[0][0], c = m[0][1], b = m[1][0], d = m[1][1];
  const double sx = std::hypot(a, c);
  const double det = a * d - b * c;
  if (!(sx > 1e-12) || !(det > 1e-12 * sx) || !std::isfinite(det)) {
    return false;
  }
  const double sy = det / sx;
  const double cs = a / sx, sn = c / sx;
  double rot = std::atan2(sn, cs);
  const double two_pi = 6.283185307179586;
  rot += two_pi * std::round((double(prev_rotation) - rot) / two_pi);
  r_rotation = float(rot);
  r_scale[0] = float(sx);
  r_scale[1] = float(sy);
  r_shear = float((cs * b + sn * d) / sy);
  /* A shear at the noise level of the float rotation (cos(pi / 2) is not 0) is 0: otherwise every Global scale of a layer
   * rotated by a quarter turn would store a key of 1e-8 (and make the file version 4). 2e-7 of a layer 1000 px high is
   * 2e-4 px. */
  if (std::abs(r_shear) < 2e-7f) {
    r_shear = 0.0f;
  }
  return true;
}
/* BFA - end */

/* The two options of the layer transform tools (orientation: Local = the layer's own axes, the default, Global = the canvas
 * axes; Auto Apply) are TOOL STATE, not content of the painting: they live in two properties of the SCENE
 * (`Scene.bfa_layer_orientation` / `bfa_layer_auto_apply`, registered by bl_ui/bfa_image_layer_tools.py, kept as the ID
 * system properties where bpy.props values are stored, no DNA), the way Blender keeps its tool settings in the scene:
 * saved with the file, undone with the scene, and a new file starts at the defaults (Local / off). Changing them touches
 * no image, so the stack signature, version and stale state stay. The \a flat arguments stay for the callers, they are
 * not used: one setting per scene (the one of the first window), for every image. An older file that has the keys inside a
 * stack is not migrated (the keys stay in the stack's `extra` and are written back untouched). */
static Scene *tool_state_scene()
{
  Main *bmain = G_MAIN;
  if (bmain == nullptr) {
    return nullptr;
  }
  wmWindowManager *wm = bmain->wm.first();
  if (wm != nullptr && wm->windows.first() != nullptr) {
    return WM_window_get_active_scene(wm->windows.first());
  }
  return bmain->scenes.first();
}

static IDProperty *tool_state_prop(const char *key, const bool create_group)
{
  Scene *scene = tool_state_scene();
  if (scene == nullptr) {
    return nullptr;
  }
  IDProperty *props = create_group ? IDP_ID_system_properties_ensure(&scene->id) :
                                     IDP_ID_system_properties_get(&scene->id);
  return props ? IDP_GetPropertyFromGroup(props, key) : nullptr;
}

static void tool_state_set(const char *key, const bool is_bool, const int value)
{
  Scene *scene = tool_state_scene();
  if (scene == nullptr) {
    return;
  }
  IDProperty *props = IDP_ID_system_properties_ensure(&scene->id);
  IDProperty *p = IDP_GetPropertyFromGroup(props, key);
  if (p != nullptr && p->type == IDP_BOOLEAN) {
    IDP_bool_set(p, value != 0);
  }
  else if (p != nullptr && p->type == IDP_INT) {
    IDP_int_set(p, value);
  }
  else {
    IDP_ReplaceInGroup(props,
                       is_bool ? bke::idprop::create_bool(key, value != 0).release() : IDP_NewInt(value, key));
  }
}

static int tool_state_get(const char *key)
{
  const IDProperty *p = tool_state_prop(key, false);
  if (p == nullptr) {
    return 0;
  }
  return p->type == IDP_BOOLEAN ? (IDP_bool_get(p) ? 1 : 0) : (p->type == IDP_INT ? IDP_int_get(p) : 0);
}

bool orientation_global_get(const Image * /*flat*/)
{
  return tool_state_get("bfa_layer_orientation") == 1;
}

void orientation_global_set(Image * /*flat*/, const bool global)
{
  tool_state_set("bfa_layer_orientation", false, global ? 1 : 0);
}

bool auto_apply_get(const Image * /*flat*/)
{
  return tool_state_get("bfa_layer_auto_apply") != 0;
}

void auto_apply_set(Image * /*flat*/, const bool value)
{
  tool_state_set("bfa_layer_auto_apply", true, value ? 1 : 0);
}
/* BFA - end */

IDProperty *stack_root(const Image *flat)
{
  if (flat == nullptr || flat->id.properties == nullptr) {
    return nullptr;
  }
  return const_cast<IDProperty *>(group_child(flat->id.properties, "bfa_paint", IDP_GROUP));
}

IDProperty *layer_group_at(const Image *flat, const int index)
{
  const IDProperty *root = stack_root(flat);
  const IDProperty *layers = group_child(root, "layers", IDP_GROUP);
  if (layers == nullptr || index < 0 || index >= 512) {
    return nullptr;
  }
  char key[16];
  SNPRINTF(key, "L%03d", index);
  return const_cast<IDProperty *>(group_child(layers, key, IDP_GROUP));
}

int layer_index_of_group(const Image *flat, const IDProperty *group)
{
  const IDProperty *layers = group_child(stack_root(flat), "layers", IDP_GROUP);
  if (layers == nullptr || group == nullptr) {
    return -1;
  }
  /* Pointer comparison only: \a group may be a reference that outlived its layer (never read). */
  for (const IDProperty &child : layers->data.group) {
    if (&child == group) {
      int index = 0;
      return (child.name[0] == 'L' && sscanf(child.name + 1, "%d", &index) == 1) ? index : -1;
    }
  }
  return -1;
}

/* Combined values of every entry, one pass from the top of the stack down: a group comes after its
 * children in storage, so walking backwards meets the group first and its children afterwards, and
 * the open groups sit on a small stack. */
Vector<EffectiveParams> Stack::effective_params() const
{
  struct Open {
    int level;
    EffectiveParams params;
  };
  Vector<EffectiveParams> out(layers.size());
  Vector<Open> open;
  for (int64_t i = layers.size() - 1; i >= 0; i--) {
    const Layer &l = layers[i];
    while (!open.is_empty() && open.last().level >= l.level) {
      open.remove_last();
    }
    EffectiveParams p;
    p.opacity = l.opacity;
    p.visible = l.visible;
    p.reference = l.reference;
    p.locked = l.locked;
    if (!open.is_empty()) {
      const EffectiveParams &up = open.last().params;
      p.opacity *= up.opacity;
      p.visible = p.visible && up.visible;
      p.reference = p.reference || up.reference;
      p.locked = p.locked || up.locked;
    }
    out[i] = p;
    if (l.is_group) {
      open.append({l.level, p});
    }
  }
  return out;
}

Vector<Layer> Stack::effective_layers() const
{
  const Vector<EffectiveParams> eff = effective_params();
  Vector<Layer> out;
  for (const int64_t i : layers.index_range()) {
    if (layers[i].is_group) {
      continue;
    }
    Layer l = layers[i];
    l.opacity = eff[i].opacity;
    l.visible = eff[i].visible;
    l.reference = eff[i].reference;
    l.locked = eff[i].locked;
    out.append(std::move(l));
  }
  return out;
}

int Stack::node_begin(const int index) const
{
  if (index < 0 || index >= layers.size() || !layers[index].is_group) {
    return index;
  }
  int j = index - 1;
  while (j >= 0 && layers[j].level > layers[index].level) {
    j--;
  }
  return j + 1;
}

int Stack::parent_of(const int index) const
{
  if (index < 0 || index >= layers.size() || layers[index].level == 0) {
    return -1;
  }
  int j = index + 1;
  while (j < layers.size() && layers[j].level >= layers[index].level) {
    j++;
  }
  return j < layers.size() ? j : -1;
}

bool node_move(Stack &st, const int from, const int target, const NodeDrop where)
{
  const int n = int(st.layers.size());
  if (from < 0 || from >= n || target < 0 || target >= n || from == target) {
    return false;
  }
  const int begin = st.node_begin(from);
  /* Not into itself or one of its own children. */
  if (target >= begin && target <= from) {
    return false;
  }
  if (where == NodeDrop::Into && !st.layers[target].is_group) {
    return false;
  }
  const int count = from - begin + 1;
  const int tbegin = st.node_begin(target);
  /* Insert position in the ORIGINAL storage order, and the new level of the moved node. */
  int at;
  int new_level;
  switch (where) {
    case NodeDrop::Above:
      at = target + 1;
      new_level = st.layers[target].level;
      break;
    case NodeDrop::Below:
      at = tbegin;
      new_level = st.layers[target].level;
      break;
    default:
      at = target; /* top of the group's children, just before the group entry */
      new_level = st.layers[target].level + 1;
      break;
  }
  const int delta = new_level - st.layers[from].level;
  /* Order of old indices after the move. */
  Vector<int> order;
  for (int i = 0; i < n; i++) {
    if (i == at) {
      for (int k = begin; k <= from; k++) {
        order.append(k);
      }
    }
    if (i < begin || i > from) {
      order.append(i);
    }
  }
  if (at >= n) {
    for (int k = begin; k <= from; k++) {
      order.append(k);
    }
  }
  Vector<Layer> moved;
  moved.reserve(n);
  int new_active = st.active;
  for (const int64_t pos : order.index_range()) {
    Layer l = st.layers[order[pos]];
    if (order[pos] >= begin && order[pos] <= from) {
      l.level += delta;
    }
    if (order[pos] == st.active) {
      new_active = int(pos);
    }
    moved.append(std::move(l));
  }
  st.layers = std::move(moved);
  st.active = new_active;
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Target / compatibility
 * \{ */

/* A layer can be painted (and merged) only when it matches the flat in size and byte/float type.
 */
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

/* BFA - paint layers: true when both images hold the same kind of buffer (byte or float, four
 * channels), whatever their size. Used to tell "Apply Transform can fix this" from "it cannot". */
bool layer_same_type(Image *flat, Image *layer)
{
  if (flat == nullptr || layer == nullptr || flat == layer) {
    return false;
  }
  ImBuf *fb = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  ImBuf *lb = BKE_image_acquire_ibuf(layer, nullptr, nullptr);
  const bool ok = fb && lb && fb->channels == 4 && lb->channels == 4 &&
                  (fb->float_data() != nullptr) == (lb->float_data() != nullptr) &&
                  (lb->float_data() != nullptr || lb->byte_data() != nullptr);
  BKE_image_release_ibuf(flat, fb, nullptr);
  BKE_image_release_ibuf(layer, lb, nullptr);
  return ok;
}
/* BFA - end */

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
  /* Locked, hidden and reference are inherited from the groups above the layer. */
  const EffectiveParams eff = stack.effective_params()[stack.active];
  if (l.is_group) {
    *r_error = "Active item is a group, pick a layer inside it";
  }
  else if (l.image == nullptr) {
    *r_error = "Active layer has no image";
  }
  else if (l.image == flat) {
    *r_error = "This is a layered image: paint or edit one of its layers";
  }
  else if (eff.locked) {
    *r_error = "Active layer is locked";
  }
  else if (!eff.visible) {
    *r_error = "Active layer is hidden";
  }
  else if (eff.reference) {
    *r_error = "Active layer is a reference layer";
  }
  else if (!layer_compatible(flat, l.image)) {
    /* The way forward is named in the message: Apply Transform resamples the layer to the size of
     * the image (layer_transform_apply), so the artist is never stuck. Only a byte/float mismatch
     * has no such way. */
    *r_error = layer_same_type(flat, l.image) ?
                   "Active layer differs in size from the image: use Apply Transform first" :
                   "Active layer differs in size or type from the image";
  }
  else if (l.has_transform()) {
    /* Strokes land in the layer's own pixels, the editor shows the layer moved/scaled/rotated:
     * painting would put the stroke somewhere else than the cursor. */
    *r_error = "Active layer is moved, scaled or rotated: use Apply Transform first";
  }
  return *r_error ? nullptr : l.image;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Blend (W3C compositing: source-over with a separable blend function)
 *
 * Mapped #IMB_BlendMode values: MIX(0), ADD(1), SUB(2), MUL(3), LIGHTEN(4), DARKEN(5),
 * OVERLAY(8), HARDLIGHT(9), SCREEN(13), DIFFERENCE(18), EXCLUSION(19). Every other value
 * (erase/add alpha, burn/dodge, soft/pin/vivid/linear light, hue/sat/lum/color, interpolate, copy)
 * is NOT implemented and composites as MIX.
 * \{ */

/* Scene-linear float layers can hold values above 1 (and below 0), so multiply, add, subtract,
 * lighten, darken and difference are not clamped. Only screen, overlay, hard light and exclusion
 * have formulas that need operands in 0..1, so they clamp the blend term operands. The GPU shader
 * (image_engine_layer_frag.glsl) uses the same functions. */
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

/** True for Mix and for every mode that is not implemented (those composite as Mix, see above):
 * plain source-over, no blend function. */
bool composites_as_mix(const int mode)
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
 * (colour space change, reload, undo) is a new ImBuf and does not carry it, so #is_out_of_date
 * says "stale" even when the stack signature is unchanged. Defined here and not in
 * IMB_imbuf_types.hh to avoid rebuilding everything that includes it; move it there when this
 * leaves the prototype. */
static constexpr int FLATTENED_FLAG = 1 << 20;

/** FNV-1a style mixing of 64 bit words. */
struct Hasher {
  uint64_t h = 1469598103934665603ull;
  void mix(const uint64_t v)
  {
    h = (h ^ v) * 1099511628211ull;
  }
  void mix_bytes(const char *s)
  {
    for (; *s; s++) {
      mix(uint64_t(uchar(*s)));
    }
    mix(0xffu);
  }
  /** Mix a byte range, eight bytes per step (the packed bytes of a 4K image are tens of MB). */
  void mix_bytes_range(const void *data, const size_t size)
  {
    const uint8_t *p = static_cast<const uint8_t *>(data);
    size_t i = 0;
    for (; i + 8 <= size; i += 8) {
      uint64_t w;
      memcpy(&w, p + i, sizeof(w));
      mix(w);
    }
    uint64_t tail = 0;
    for (size_t k = 0; i + k < size; k++) {
      tail |= uint64_t(p[i + k]) << (8 * k);
    }
    mix(tail);
    mix(uint64_t(size));
  }
  static uint64_t bits(const float f)
  {
    uint32_t b;
    memcpy(&b, &f, sizeof(b));
    return uint64_t(b);
  }
  void mix_layer_params(const Layer &l)
  {
    mix(uint64_t(l.visible) | uint64_t(l.reference) << 1 | uint64_t(l.blend) << 8 |
        bits(l.opacity) << 32);
    mix(bits(l.offset_x) | bits(l.offset_y) << 32);
    mix(bits(l.scale) | bits(l.rotation) << 32);
    /* BFA - paint layers (round 14): only mixed in while a Global scale shears the layer (runtime), so every stored stack hashes as before. */
    if (l.shear != 0.0f) {
      mix(bits(l.shear) | uint64_t(1) << 62);
    }
    /* Only mixed in when non-uniform, so a uniform stack hashes as before scale_y existed. */
    if (l.scale_y != l.scale) {
      mix(bits(l.scale_y) | uint64_t(1) << 63);
    }
    /* Only mixed in when used, so a stack without groups hashes as it did before groups existed
     * (a stored signature of such a file stays valid). */
    if (l.is_group || l.level > 0) {
      mix(uint64_t(l.is_group) | uint64_t(l.level) << 1);
    }
  }
};

/** Hash of the packed bytes of \a image (every view and tile), 0 when it has none. Detects pixels
 * that changed while the stack parameters did not: vanilla Blender painted a layer or the flat and
 * packed it. */
static uint64_t packed_checksum(const Image *image)
{
  if (image == nullptr) {
    return 0;
  }
  Hasher h;
  bool any = false;
  for (const ImagePackedFile &ipf : image->packedfiles) {
    if (ipf.packedfile != nullptr && ipf.packedfile->data != nullptr) {
      h.mix_bytes_range(ipf.packedfile->data, size_t(ipf.packedfile->size));
      any = true;
    }
  }
  return any ? h.h : 0;
}

/** Pointer-free signature of a stack: layer image NAMES, every parameter that changes the
 * flattened result (not locked/active/display names) and the checksum of the packed bytes of the
 * flat and of each layer image. Stored in the group so a loaded file can tell whether its flat
 * picture belongs to its stack and to those very pixels. Hex string of a 64 bit hash. */
static std::string persistent_signature(const Image *flat, const Stack &stack)
{
  Hasher h;
  h.mix_bytes("bfa_paint v1");
  h.mix(packed_checksum(flat));
  for (const Layer &l : stack.layers) {
    h.mix_bytes(l.image ? l.image->id.name + 2 : "");
    h.mix_layer_params(l);
    h.mix(packed_checksum(l.image));
  }
  char buf[20];
  SNPRINTF(buf, "%016llx", static_cast<unsigned long long>(h.h));
  return buf;
}

/** What is known about the pixels of one layer image at the last whole flatten. #id is the unique
 * id every ImBuf gets when it is allocated (ImBuf::full_update_changeset_id) and that every whole
 * buffer write (Python pixels, undo snapshot, resize) replaces by a new one: -1 = the buffer was
 * not loaded. #dirty is the buffer's "edited since loaded or packed" flag. */
struct PixelToken {
  int64_t id = -1;
  bool dirty = false;
};

static PixelToken pixel_token(Image *image)
{
  PixelToken t;
  if (image == nullptr || !BKE_image_has_loaded_ibuf(image)) {
    return t;
  }
  ImBuf *ib = BKE_image_acquire_ibuf(image, nullptr, nullptr);
  if (ib) {
    t.id = ib->full_update_changeset_id.load();
    t.dirty = (ib->userflags & IB_BITMAPDIRTY) != 0;
  }
  BKE_image_release_ibuf(image, ib, nullptr);
  return t;
}

static Vector<PixelToken> pixel_tokens(const Stack &stack)
{
  Vector<PixelToken> tokens;
  for (const Layer &l : stack.layers) {
    tokens.append(pixel_token(l.image));
  }
  return tokens;
}

/** Session signature of a stack: the persistent parameters plus layer image session ids. Only
 * meaningful inside this session (see #forget_session_state). The pixel tokens are compared apart
 * (#tokens_changed): a buffer that was not loaded when the flat was refreshed (a file just loaded)
 * must be allowed to load without making the flat out of date. */
static uint64_t runtime_signature(const Stack &stack)
{
  Hasher h;
  for (const Layer &l : stack.layers) {
    h.mix(l.image ? uint64_t(l.image->id.session_uid) : 0);
    h.mix_layer_params(l);
  }
  return h.h;
}

/** Pixel tokens of the layers at the last whole flatten of each flat image (by session uid). */
static Map<uint32_t, Vector<PixelToken>> &flatten_tokens()
{
  static Map<uint32_t, Vector<PixelToken>> map;
  return map;
}

/** True when a layer buffer was replaced or edited since the tokens were recorded. A buffer that
 * was not loaded then adopts its first loaded state, unless that already has edits (dirty). A
 * buffer that is not loaded now cannot have changed. A buffer that turned dirty is a stroke or a
 * script write. */
static bool tokens_changed(const Stack &stack, Vector<PixelToken> &recorded)
{
  const Vector<PixelToken> now = pixel_tokens(stack);
  if (recorded.size() != now.size()) {
    return true;
  }
  for (const int64_t i : now.index_range()) {
    const PixelToken &c = now[i];
    PixelToken &o = recorded[i];
    if (c.id == -1) {
      continue;
    }
    if (o.id == -1) {
      if (c.dirty) {
        return true;
      }
      o = c;
    }
    else if (c.id != o.id || (c.dirty && !o.dirty)) {
      return true;
    }
  }
  return false;
}

/** Full update id of the flat's own buffer after the last whole flatten (by session uid): a Python
 * `pixels` write into the flat itself replaces it, which makes the flat out of date. */
static Map<uint32_t, int64_t> &flatten_flat_ids()
{
  static Map<uint32_t, int64_t> map;
  return map;
}

/** Runtime signature of the stack at the last whole flatten of each flat image (by session uid).
 */
static Map<uint32_t, uint64_t> &flatten_signatures()
{
  static Map<uint32_t, uint64_t> map;
  return map;
}

/** Flats whose last refresh failed: session uid -> runtime signature of the failed state, so a
 * failure is reported once per state and not at every save/render. */
static Map<uint32_t, uint64_t> &reported_failures()
{
  static Map<uint32_t, uint64_t> map;
  return map;
}

/** One visible layer prepared for blending. */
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
  /* Flat pixel position (continuous, centre of pixel x is x + 0.5) -> layer pixel position. */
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

/* Fills Src::m: the matrix from a flat pixel position to the layer pixel position, the INVERSE of
 * the placement the GPU path applies to the layer (image_drawing_mode_layers.cc builds the matrix
 * from flat uv to layer uv by the same chain: lower left corner on the flat's origin, offset in
 * flat pixels, scale and rotation about the layer centre). */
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
  /* Scale in the layer's own axes (scale, then rotate, then offset): the inverse divides the
   * rotated-back position per axis, row 0 by the X scale, row 1 by the Y scale. */
  const double inv = 1.0 / double(l.scale);
  const double inv_y = 1.0 / double(l.scale_y);
  /* BFA - paint layers (round 14): the placement is M = R * H(shear) * S (shear = runtime only), so the sampling matrix is
   * S^-1 * H^-1 * R^-1 with H^-1 = [[1, -shear], [0, 1]]. With shear 0 the two shear terms vanish and this is the matrix of
   * before bit for bit (`c + 0 * sn` is `c`). Lost if reverted: a sheared layer is flattened as a plain rotated one. */
  const double sh = double(l.shear);
  const double a00 = c + sh * sn, a01 = sn - sh * c; /* row 0 of H^-1 * R^-1; row 1 is (-sn, c) */
  s.m[0][0] = inv * a00;
  s.m[0][1] = inv * a01;
  s.m[0][2] = cx - inv * (a00 * pcx + a01 * pcy);
  s.m[1][0] = -inv_y * sn;
  s.m[1][1] = inv_y * c;
  s.m[1][2] = cy - inv_y * (-sn * pcx + c * pcy);
  /* BFA - end */
  /* Pixel aligned placements (integer offset, no scale or rotation) use plain point sampling. */
  const bool pixel_aligned = l.scale == 1.0f && l.scale_y == 1.0f && l.shear == 0.0f && /* BFA - round 14 */
                             l.rotation == 0.0f && l.offset_x == std::round(l.offset_x) &&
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

static void release_srcs(Vector<Src> &srcs)
{
  for (Src &s : srcs) {
    BKE_image_release_ibuf(s.image, s.ibuf, nullptr);
  }
  srcs.clear();
}

/** Acquire and prepare the visible, non-reference layers of \a layers (bottom first). Returns
 * false with \a r_error when one cannot be read, then \a r_srcs is empty. \a r_non_null counts the
 * layers that have an image (other than the flat), visible or not. */
static bool build_srcs(Image *flat,
                       const ImBuf *fb,
                       Span<Layer> layers,
                       Vector<Src> &r_srcs,
                       int &r_non_null,
                       const char **r_error)
{
  const bool is_float = fb->float_data() != nullptr;
  const bool srgb_stack = !is_float && IMB_colormanagement_space_is_scene_linear_srgb(
                                           fb->byte_buffer.colorspace);
  r_non_null = 0;
  for (const Layer &l : layers) {
    if (l.image == nullptr || l.image == flat) {
      continue;
    }
    r_non_null++;
    if (!l.visible || l.reference || l.opacity <= 0.0f) {
      continue;
    }
    ImBuf *lb = BKE_image_acquire_ibuf(l.image, nullptr, nullptr);
    /* A layer may differ in size (it is placed like the GPU path places it), it still has to have
     * the same byte/float type as the flat image. */
    if (lb == nullptr || lb->x < 1 || lb->y < 1 || lb->channels != 4 ||
        (lb->float_data() != nullptr) != is_float ||
        (lb->float_data() == nullptr && lb->byte_data() == nullptr))
    {
      BKE_image_release_ibuf(l.image, lb, nullptr);
      release_srcs(r_srcs);
      *r_error = "A visible layer cannot be read (byte/float type or buffer differs)";
      return false;
    }
    Src s;
    s.ibuf = lb;
    s.image = l.image;
    s.opacity = l.opacity;
    s.mode = l.blend;
    s.mix = composites_as_mix(l.blend);
    src_setup_transform(s, l, fb, srgb_stack);
    r_srcs.append(s);
  }
  return true;
}

/** THE blend code: W3C source-over of \a srcs (bottom first) on a premultiplied accumulator into
 * the rectangle \a rect (flat pixels, inside \a dst) of \a dst. Used by #flatten and
 * #merge_layers. \a dst may be the buffer of the first source (rows are accumulated before they
 * are stored). Marks the region changed. */
static void blend_srcs(ImBuf *dst, const Vector<Src> &srcs, const rcti &rect, const bool is_float)
{
  const int width = dst->x;
  const int x0 = rect.xmin, x1 = rect.xmax;
  const size_t n = size_t(x1 - x0);
  uchar *dst_b = is_float ? nullptr : dst->byte_data_for_write();
  float *dst_f = is_float ? dst->float_data_for_write() : nullptr;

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

  IMB_partial_update_mark_region(dst, rect);
  IMB_mark_dirty(dst);
}

/** Store the persistent signature of \a stack in the group (no undo, no tagging: it describes the
 * packed pixels of the flat, which are not undoable state either). */
static void store_signature(Image *flat, const Stack &stack)
{
  IDProperty *root = flat->id.properties ?
                         IDP_GetPropertyFromGroup(flat->id.properties, "bfa_paint") :
                         nullptr;
  if (root == nullptr || root->type != IDP_GROUP) {
    return;
  }
  IDP_ReplaceInGroup(root, IDP_NewString(persistent_signature(flat, stack).c_str(), "signature"));
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Flatten
 * \{ */

/* CPU blend of the whole stack (or only \a rect_in, in flat pixels) into the flat's buffer.
 * Layers are placed exactly as the GPU path places them (#src_setup_transform). Leaves the flat
 * untouched and returns false when a visible layer cannot be read. Does not tag the depsgraph or
 * notify (callers do, once). */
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
  if (fb == nullptr || fb->channels != 4 ||
      (fb->float_data() == nullptr && fb->byte_data() == nullptr))
  {
    BKE_image_release_ibuf(flat, fb, nullptr);
    err = "Image has no buffer";
    return false;
  }
  const bool is_float = fb->float_data() != nullptr;

  /* Validate every visible, non-reference layer first: the flat is left untouched on failure. */
  Vector<Src> srcs;
  int non_null_layers = 0;
  /* Groups are resolved first: the blend sees leaf layers with the opacity, visibility and
   * reference state of their groups applied (pass-through groups). */
  const Vector<Layer> leaves = stack.effective_layers();
  if (!build_srcs(flat, fb, leaves.as_span(), srcs, non_null_layers, &err)) {
    BKE_image_release_ibuf(flat, fb, nullptr);
    return false;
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
    blend_srcs(fb, srcs, rect, is_float);
  }
  const bool whole = BLI_rcti_size_x(&rect) >= fb->x && BLI_rcti_size_y(&rect) >= fb->y;
  int64_t flat_id = -1;
  if (whole) {
    /* Only a whole-image flatten makes the buffer a valid flatten. */
    fb->userflags |= FLATTENED_FLAG;
    flat_id = fb->full_update_changeset_id.load();
  }

  release_srcs(srcs);
  BKE_image_release_ibuf(flat, fb, nullptr);

  /* A partial flatten (stroke end, undo of a stroke) refreshes only its rectangle. It must not
   * turn an out of date flat into an up to date one, so the signatures are only recorded by a
   * whole image flatten. */
  if (whole) {
    flatten_signatures().add_overwrite(flat->id.session_uid, runtime_signature(stack));
    flatten_tokens().add_overwrite(flat->id.session_uid, pixel_tokens(stack));
    flatten_flat_ids().add_overwrite(flat->id.session_uid, flat_id);
    reported_failures().remove(flat->id.session_uid);
  }

  return true;
}

bool merge_layers(Image *flat, const Layer &low, const Layer &top, const char **r_error)
{
  *r_error = nullptr;
  ImBuf *fb = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  ImBuf *dst = BKE_image_acquire_ibuf(low.image, nullptr, nullptr);
  bool ok = false;
  if (fb == nullptr || dst == nullptr || fb->channels != 4 || dst->channels != 4 ||
      (fb->float_data() == nullptr && fb->byte_data() == nullptr))
  {
    *r_error = "No pixels";
  }
  else {
    const Layer pair[2] = {low, top};
    Vector<Src> srcs;
    int non_null = 0;
    if (build_srcs(flat, fb, Span<Layer>(pair, 2), srcs, non_null, r_error)) {
      rcti rect;
      BLI_rcti_init(&rect, 0, dst->x, 0, dst->y);
      blend_srcs(dst, srcs, rect, dst->float_data() != nullptr);
      release_srcs(srcs);
      ok = true;
    }
  }
  BKE_image_release_ibuf(low.image, dst, nullptr);
  BKE_image_release_ibuf(flat, fb, nullptr);
  return ok;
}

bool resample_layer_to_canvas(Image *flat,
                              const Layer &layer,
                              Image *target,
                              const char **r_error,
                              const int origin[2])
{
  *r_error = nullptr;
  ImBuf *fb = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  ImBuf *tb = BKE_image_acquire_ibuf(target, nullptr, nullptr);
  bool ok = false;
  if (fb == nullptr || tb == nullptr || fb->channels != 4 || tb->channels != 4 ||
      (fb->float_data() == nullptr && fb->byte_data() == nullptr))
  {
    *r_error = "No pixels";
  }
  else if (origin == nullptr && (fb->x != tb->x || fb->y != tb->y)) {
    *r_error = "The target is not the size of the image";
  }
  else if ((fb->float_data() != nullptr) != (tb->float_data() != nullptr)) {
    *r_error = "Byte and float images cannot be mixed";
  }
  else {
    const bool is_float = fb->float_data() != nullptr;
    /* The layer alone, at full opacity, Mix: the blend code then stores exactly the layer's
     * sample (premultiplied for float, straight for byte) and a pixel the layer does not cover
     * becomes transparent. Same sampling as the flatten and the GPU drawing by construction. */
    Layer one = layer;
    one.visible = true;
    one.reference = false;
    one.opacity = 1.0f;
    one.blend = 0;
    /* BFA - paint layers (fix round 9 item 5): a target that is a rectangle of the canvas plane (the box of a skewed layer):
     * the layer moves by minus the corner of that rectangle, which only shifts the sampling (it reads the layer offset and the
     * sizes of the layer image, never the size of the flat, once the layer has a transform). The size of the flat is only used
     * for the "direct copy" shortcut of an untransformed layer of the canvas size: the shifted layer is never that. */
    if (origin != nullptr) {
      one.offset_x -= float(origin[0]);
      one.offset_y -= float(origin[1]);
    }
    /* BFA - end */
    Vector<Src> srcs;
    int non_null = 0;
    if (build_srcs(flat, fb, Span<Layer>(&one, 1), srcs, non_null, r_error)) {
      /* Rendered into a scratch copy: the target may be the very image the layer is read from. */
      ImBuf *scratch = IMB_dupImBuf(tb);
      if (scratch == nullptr) {
        release_srcs(srcs);
        *r_error = "Not enough memory";
      }
      else {
        rcti rect;
        BLI_rcti_init(&rect, 0, tb->x, 0, tb->y);
        blend_srcs(scratch, srcs, rect, is_float);
        release_srcs(srcs);
        const size_t bytes = size_t(tb->x) * tb->y * (is_float ? 16 : 4);
        if (is_float) {
          memcpy(tb->float_data_for_write(), scratch->float_data(), bytes);
        }
        else {
          memcpy(tb->byte_data_for_write(), scratch->byte_data(), bytes);
        }
        IMB_freeImBuf(scratch);
        IMB_partial_update_mark_full(tb);
        IMB_mark_dirty(tb);
        ok = true;
      }
    }
  }
  BKE_image_release_ibuf(target, tb, nullptr);
  BKE_image_release_ibuf(flat, fb, nullptr);
  return ok;
}

/* Another stack may use the same layer image: re-blend those flats too (rectangle in layer
 * pixels). */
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
        /* The rectangle is in the layer's pixels. A user that moves, scales, rotates or resizes
         * the layer needs the whole image. */
        const bool plain = !l.has_transform() && layer_compatible(&flat, layer);
        flatten(&flat, plain ? rect : nullptr);
        DEG_id_tag_update(&flat.id, 0);
        break;
      }
    }
  }
}

/* Out of date = never flattened, or the stack differs from the last whole flatten, or the buffer
 * is not the one that flatten wrote (undo/reload regenerated it). Cheap: a hash and a flag test.
 */
bool is_out_of_date(Image *flat)
{
  Stack stack;
  if (flat == nullptr || flat->id.properties == nullptr || !stack_read(flat, stack)) {
    return false;
  }
  const uint64_t *old_sig = flatten_signatures().lookup_ptr(flat->id.session_uid);
  Vector<PixelToken> *tokens = flatten_tokens().lookup_ptr(flat->id.session_uid);
  const int64_t *flat_id = flatten_flat_ids().lookup_ptr(flat->id.session_uid);
  if (old_sig == nullptr || tokens == nullptr || flat_id == nullptr ||
      *old_sig != runtime_signature(stack) || tokens_changed(stack, *tokens))
  {
    return true;
  }
  /* The buffer must be the one the last flatten wrote (a regenerated buffer lacks the flag) and
   * nobody replaced its content since (a Python write into the flat itself). */
  ImBuf *fb = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  const bool valid = fb != nullptr && (fb->userflags & FLATTENED_FLAG) != 0 &&
                     fb->full_update_changeset_id.load() == *flat_id;
  BKE_image_release_ibuf(flat, fb, nullptr);
  return !valid;
}

/* Forget the recorded signature: the next #is_out_of_date call says yes. */
void mark_out_of_date(Image *flat)
{
  flatten_signatures().remove(flat->id.session_uid);
  flatten_tokens().remove(flat->id.session_uid);
  flatten_flat_ids().remove(flat->id.session_uid);
}

/* The one place that actually refreshes stale flats. Called by the lazy timer, before save,
 * render, image save and pack. */
int reflatten_all(Main *bmain, ReportList *reports)
{
  if (bmain == nullptr) {
    return 0;
  }
  int n = 0;
  for (Image &flat : bmain->images) {
    if (flat.id.properties == nullptr || !is_out_of_date(&flat)) {
      continue;
    }
    const char *err = nullptr;
    if (flatten(&flat, nullptr, &err)) {
      DEG_id_tag_update(&flat.id, 0);
      n++;
      continue;
    }
    /* Stays out of date (no signature recorded). Say so once per state of the stack. */
    Stack stack;
    if (!stack_read(&flat, stack)) {
      continue;
    }
    const uint64_t sig = runtime_signature(stack);
    const uint64_t *seen = reported_failures().lookup_ptr(flat.id.session_uid);
    if (seen == nullptr || *seen != sig) {
      reported_failures().add_overwrite(flat.id.session_uid, sig);
      if (reports) {
        BKE_reportf(reports,
                    RPT_WARNING,
                    "Layered image '%s' cannot be refreshed: %s",
                    flat.id.name + 2,
                    err ? err : "unknown error");
      }
      else {
        fprintf(stderr,
                "BFA paint layers: layered image '%s' cannot be refreshed: %s\n",
                flat.id.name + 2,
                err ? err : "unknown error");
      }
    }
  }
  return n;
}

bool refresh_failed(Image *flat)
{
  Stack stack;
  const uint64_t *seen = reported_failures().lookup_ptr(flat->id.session_uid);
  return seen != nullptr && stack_read(flat, stack) && *seen == runtime_signature(stack);
}

/** Pack \a im when saving it would lose its pixels: generated (no file) or packed but changed. */
static void pack_for_save(Image *im)
{
  if (im == nullptr || !BKE_image_has_loaded_ibuf(im)) {
    return;
  }
  const bool packed = BKE_image_has_packedfile(im);
  if ((!packed && im->source != IMA_SRC_GENERATED) || (packed && !BKE_image_is_dirty(im))) {
    return;
  }
  BKE_image_memorypack(im);
}

/* A float flat that is packed as EXR comes back through the image loader, which premultiplies a
 * file whose alpha mode is Straight (the default of a new float image) a second time. Float
 * buffers here are premultiplied (header), so a float flat must say Premultiplied, as its layer
 * images do. */
static bool float_flat_needs_premul(Image *flat)
{
  ImBuf *ibuf = BKE_image_acquire_ibuf(flat, nullptr, nullptr);
  const bool needs = ibuf != nullptr && ibuf->float_data() != nullptr &&
                     flat->alpha_mode != IMA_ALPHA_PREMUL;
  BKE_image_release_ibuf(flat, ibuf, nullptr);
  return needs;
}

void pack_stack(Image *flat)
{
  Stack stack;
  if (!stack_read(flat, stack)) {
    return;
  }
  if (float_flat_needs_premul(flat)) {
    flat->alpha_mode = IMA_ALPHA_PREMUL;
  }
  if (is_out_of_date(flat)) {
    flatten(flat, nullptr);
  }
  pack_for_save(flat);
  for (const Layer &l : stack.layers) {
    if (l.image != flat) {
      pack_for_save(l.image);
    }
  }
  /* The signature says "the packed pixels of the flat belong to this stack". It is stored here,
   * when the pixels are serialised, and not at every flatten: a flat that is flattened after it
   * was packed and then written without a pack (no save hook, e.g. bpy.data.libraries.write) has
   * no matching signature and is re-blended on load. A flat that could not be refreshed gets none.
   */
  if (!is_out_of_date(flat)) {
    store_signature(flat, stack);
  }
}

void prepare_for_save(Main *bmain)
{
  if (bmain == nullptr) {
    return;
  }
  for (Image &flat : bmain->images) {
    if (flat.id.properties != nullptr) {
      pack_stack(&flat);
    }
  }
}

/* After a file load. A flat picture is trusted when the signature stored with it matches its stack
 * (so the pixels packed with it belong to this very stack) and its pixels come from the file
 * (packed): its runtime signature is recorded and its buffer tagged, without it every load would
 * re-blend every layered picture. Every other flat (no or different signature: written by a
 * script, saved without the save callback, packed pixels changed by vanilla Blender; or a
 * generated picture, whose pixels are blank after a load) is re-blended at once. */
void adopt_loaded_flats(Main *bmain)
{
  /* The maps are keyed by session uids of the previous file. */
  forget_session_state();
  if (bmain == nullptr) {
    return;
  }
  for (Image &flat : bmain->images) {
    Stack stack;
    if (flat.id.properties == nullptr || !stack_read(&flat, stack)) {
      continue;
    }
    /* A float flat saved with alpha mode Straight (an older save) came back premultiplied twice.
     */
    const bool trusted = !stack.signature.empty() &&
                         stack.signature == persistent_signature(&flat, stack) &&
                         BKE_image_has_packedfile(&flat) && !float_flat_needs_premul(&flat);
    if (!trusted) {
      const char *err = nullptr;
      if (!flatten(&flat, nullptr, &err)) {
        fprintf(stderr,
                "BFA paint layers: layered image '%s' cannot be refreshed after loading: %s\n",
                flat.id.name + 2,
                err ? err : "unknown error");
      }
      continue;
    }
    ImBuf *fb = BKE_image_acquire_ibuf(&flat, nullptr, nullptr);
    if (fb) {
      fb->userflags |= FLATTENED_FLAG;
      flatten_signatures().add_overwrite(flat.id.session_uid, runtime_signature(stack));
      flatten_tokens().add_overwrite(flat.id.session_uid, pixel_tokens(stack));
      flatten_flat_ids().add_overwrite(flat.id.session_uid, fb->full_update_changeset_id.load());
    }
    BKE_image_release_ibuf(&flat, fb, nullptr);
  }
}

/** Rectangle of each layer image that image undo restored since the last #flush_restored, by
 * session uid of the layer image. */
static Map<uint32_t, rcti> &restored_map()
{
  static Map<uint32_t, rcti> map;
  return map;
}

void forget_session_state()
{
  flatten_signatures().clear();
  flatten_tokens().clear();
  flatten_flat_ids().clear();
  reported_failures().clear();
  restored_map().clear();
  layer_runtime_shear_clear(); /* BFA - paint layers (round 14) */
}

/* Image undo restored \a rect of \a image: remembered until #flush_restored. */
void note_restored(Image *image, const rcti &rect)
{
  rcti &r = restored_map().lookup_or_add(image->id.session_uid, rect);
  BLI_rcti_do_minmax_rcti(&r, &rect);
}

/* After an image undo step decoded: partial flatten of the users of every restored layer image. */
void flush_restored(Main *bmain)
{
  Map<uint32_t, rcti> &map = restored_map();
  if (map.is_empty()) {
    return;
  }
  /* An Image may be gone after a memfile undo: only the ones still in bmain are looked up. */
  for (Image &im : bmain->images) {
    if (const rcti *r = map.lookup_ptr(im.id.session_uid)) {
      flatten_users(bmain, &im, nullptr, r);
    }
  }
  map.clear();
}

void layer_image_edited(bContext *C, Image *layer)
{
  Main *bmain = CTX_data_main(C);
  bool any = false;
  for (Image &flat : bmain->images) {
    Stack stack;
    if (&flat == layer || flat.id.properties == nullptr || !stack_read(&flat, stack)) {
      continue;
    }
    for (const Layer &l : stack.layers) {
      if (l.image == layer) {
        mark_out_of_date(&flat);
        DEG_id_tag_update(&flat.id, 0);
        any = true;
        break;
      }
    }
  }
  if (any) {
    request_lazy_refresh(C);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Operator and paint tool hook
 * \{ */

Image *paint_target_for_editor(SpaceImage *sima, ReportList *reports, Image **r_flat)
{
  Image *flat = sima ? ED_space_image(sima) : nullptr;
  *r_flat = flat;
  if (flat == nullptr) {
    return nullptr;
  }
  const char *error = nullptr;
  Image *target = paint_target(flat, &error);
  if (error != nullptr && reports != nullptr) {
    BKE_report(reports, RPT_WARNING, error);
  }
  return target;
}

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

/** Test operator: re-blend the named (or the editor's) layered image, whole or only a rectangle.
 */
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
  ot->description =
      "Re-blend the layers of a layered image into its picture (the whole picture, or only a "
      "rectangle). Internal: the picture refreshes itself when needed, tests and scripts call "
      "this";
  ot->exec = ed::image_layers::bfa_layers_flatten_exec;
  ot->flag = OPTYPE_INTERNAL;
  RNA_def_string(ot->srna, "image", nullptr, MAX_ID_NAME, "Image", "Name of the layered image");
  RNA_def_int(
      ot->srna, "x", 0, 0, INT_MAX, "X", "Left edge of the rectangle in pixels", 0, INT_MAX);
  RNA_def_int(
      ot->srna, "y", 0, 0, INT_MAX, "Y", "Bottom edge of the rectangle in pixels", 0, INT_MAX);
  RNA_def_int(ot->srna, "width", 0, 0, INT_MAX, "Width", "0 = whole image", 0, INT_MAX);
  RNA_def_int(ot->srna, "height", 0, 0, INT_MAX, "Height", "0 = whole image", 0, INT_MAX);
}

}  // namespace blender
