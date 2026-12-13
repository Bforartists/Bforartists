/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup RNA
 *
 * BFA - paint layers (research prototype): RNA of the layer stack of an Image, `Image.bfa_layers`.
 *
 * This file is included at the end of `rna_image.cc` (see the three BFA hunks there). makesrna
 * generates one translation unit per entry of its process list (`rna_image.cc` plus the single
 * `rna_image_api.cc` slot of that entry) and the getters and setters named by strings in a property
 * definition must be visible in the unit that defines the property; `Image.bfa_layers` is defined
 * on the existing Image struct, so the file is text included instead of being an entry of its own.
 * It has no .cc suffix so that no build list compiles it a second time on its own.
 *
 * No DNA and no mirror: a layer is the ID property group `L%03d` inside `bfa_paint` of the
 * image (FORMAT.md), and a `BfaPaintLayer` pointer has exactly that group as `data` and the image
 * as `owner_id`. Every property reads and writes the same keys as the native operators and the
 * Python add-on, so there is nothing to keep in sync. A property edit in the UI is covered by the
 * normal memfile undo of the button, one step per edit and one per slider drag. The stored picture
 * goes out of date by the signature rule of image_bfa_layers.cc and refreshes lazily, see
 * #layers_property_changed.
 *
 * Lifetime of a `BfaPaintLayer` reference: the layer operators rewrite the stack in place
 * (#stack_write), so a reference to a layer that still exists stays valid and follows its layer
 * through new, delete of other layers, moves and property changes, like a reference to a modifier.
 * References do NOT survive the removal of their layer, Flatten to Image, undo, or a file load.
 * Such a reference reads defaults and ignores writes (see #rna_bfa_layer_idp); it never touches
 * freed memory.
 *
 * Merge note: only the three hunks in rna_image.cc call into this file. If they are lost the
 * Layers panel has no data to show and the layer tree template draws nothing.
 *
 * Properties are not animatable: keyframes would store a path to a layer index, which any reorder
 * changes. Drivers do not work for the same reason, and Copy Data Path gives the current index
 * path (`bfa_layers.layers[i].<prop>`), which is only valid until the next reorder.
 */

#ifdef RNA_RUNTIME

#  include <fmt/format.h>

#  include "MEM_guardedalloc.h"

#  include <cstring>

#  include "BKE_context.hh"
#  include "BKE_idprop.hh"
#  include "BKE_image.hh"
#  include "BKE_lib_id.hh"

#  include "DNA_ID.h"
#  include "DNA_image_types.h"

#  include "DEG_depsgraph.hh"

#  include "ED_image_bfa_layers.hh"

#  include "IMB_colormanagement.hh"
#  include "IMB_imbuf_types.hh"

#  include "RNA_access.hh"
#  include "RNA_prototypes.hh"

namespace blender {

static Image *rna_bfa_image(const PointerRNA *ptr)
{
  return id_cast<Image *>(ptr->owner_id);
}

static int rna_bfa_idp_int(const IDProperty *group, const char *key, const int fallback)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(group, key);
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

static float rna_bfa_idp_float(const IDProperty *group, const char *key, const float fallback)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(group, key);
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

/* Writers keep the types the native writer uses: ints for flags, doubles for the rest. An existing
 * property of the right type is changed in place (a slider drag writes it every mouse move). */
static void rna_bfa_idp_set_int(IDProperty *group, const char *key, const int value)
{
  if (group == nullptr) {
    return;
  }
  IDProperty *p = IDP_GetPropertyFromGroup(group, key);
  if (p != nullptr && p->type == IDP_INT) {
    IDP_int_set(p, value);
    return;
  }
  IDP_ReplaceInGroup(group, IDP_NewInt(value, key));
}

static void rna_bfa_idp_set_double(IDProperty *group, const char *key, const float value)
{
  if (group == nullptr) {
    return;
  }
  IDProperty *p = IDP_GetPropertyFromGroup(group, key);
  if (p != nullptr && p->type == IDP_DOUBLE) {
    IDP_double_set(p, double(value));
    return;
  }
  IDPropertyTemplate val = {};
  val.d = double(value);
  IDP_ReplaceInGroup(group, IDP_New(IDP_DOUBLE, &val, key));
}

/* The layer's group when \a ptr still refers to a layer of the image, else null (every getter then
 * answers its default and every setter does nothing). A reference to a layer that was deleted, or
 * to a stack that undo or a file load replaced, would otherwise read freed memory. The check
 * compares pointers only, so it is safe on a dangling one; a new layer that happens to get the
 * address of a deleted one is taken for it (documented limit, see the header). */
static IDProperty *rna_bfa_layer_idp(PointerRNA *ptr)
{
  IDProperty *group = static_cast<IDProperty *>(ptr->data);
  return ed::image_layers::layer_index_of_group(rna_bfa_image(ptr), group) >= 0 ? group : nullptr;
}

static int rna_bfa_editable(const PointerRNA *ptr, const char ** /*r_info*/)
{
  return (ptr->owner_id && !ID_IS_LINKED(ptr->owner_id) && !ID_IS_OVERRIDE_LIBRARY(ptr->owner_id)) ?
             int(PROP_EDITABLE) :
             0;
}

/* The stack parameters changed: refresh the stored picture lazily. */
static void rna_BfaPaintLayer_update(const bContext *C, PointerRNA *ptr)
{
  ed::image_layers::layers_property_changed(const_cast<bContext *>(C), rna_bfa_image(ptr));
}

/* ---- Image.bfa_layers ---- */

static PointerRNA rna_Image_bfa_layers_get(PointerRNA *ptr)
{
  return RNA_pointer_create_with_parent(*ptr, RNA_BfaPaintLayers, ptr->data);
}

static std::optional<std::string> rna_BfaPaintLayers_path(const PointerRNA * /*ptr*/)
{
  return "bfa_layers";
}

static bool rna_BfaPaintLayers_auto_apply_get(PointerRNA *ptr)
{
  return ed::image_layers::auto_apply_get(rna_bfa_image(ptr));
}

static void rna_BfaPaintLayers_auto_apply_set(PointerRNA *ptr, const bool value)
{
  ed::image_layers::auto_apply_set(rna_bfa_image(ptr), value);
}

static int rna_BfaPaintLayers_orientation_get(PointerRNA *ptr)
{
  return ed::image_layers::orientation_global_get(rna_bfa_image(ptr)) ? 1 : 0;
}

static void rna_BfaPaintLayers_orientation_set(PointerRNA *ptr, const int value)
{
  ed::image_layers::orientation_global_set(rna_bfa_image(ptr), value == 1);
}

/* ---- Round 12: colour settings of the painting (Color Space, Alpha, View as Render) ----
 * Applied to the flat AND every layer image, one layer undo step (ed::image_layers::color_settings_set / _commit). The
 * enum lists are the Image's own (itemf below), the numbers are the same ones as `Image.colorspace_settings.name` and
 * `Image.alpha_mode` use. */
static const EnumPropertyItem *rna_BfaPaintLayers_image_enum_itemf(
    bContext *C, const char *identifier, bool *r_free)
{
  /* Neither list depends on the image (the colour spaces of the config, the fixed alpha modes), so no image is needed:
   * the property of the Image's own RNA is asked, which keeps both lists identical to the Image tab's, and a call without
   * an image (the type's own enum_items, Python's bl_rna) works. */
  PropertyRNA *src = nullptr;
  PointerRNA owner;
  if (STREQ(identifier, "colorspace")) {
    owner = RNA_pointer_create_discrete(nullptr, RNA_ColorManagedInputColorspaceSettings, nullptr);
    src = RNA_struct_type_find_property(RNA_ColorManagedInputColorspaceSettings, "name");
  }
  else {
    owner = RNA_pointer_create_discrete(nullptr, RNA_Image, nullptr);
    src = RNA_struct_type_find_property(RNA_Image, identifier);
  }
  const EnumPropertyItem *items = nullptr;
  int totitem = 0;
  bool free_items = false;
  RNA_property_enum_items(C, &owner, src, &items, &totitem, &free_items);
  *r_free = free_items;
  return items;
}

static const EnumPropertyItem *rna_BfaPaintLayers_colorspace_itemf(
    bContext *C, PointerRNA * /*ptr*/, PropertyRNA * /*prop*/, bool *r_free)
{
  return rna_BfaPaintLayers_image_enum_itemf(C, "colorspace", r_free);
}

static const EnumPropertyItem *rna_BfaPaintLayers_alpha_mode_itemf(
    bContext *C, PointerRNA * /*ptr*/, PropertyRNA * /*prop*/, bool *r_free)
{
  return rna_BfaPaintLayers_image_enum_itemf(C, "alpha_mode", r_free);
}

static int rna_BfaPaintLayers_colorspace_get(PointerRNA *ptr)
{
  char name[64];
  int unused = 0;
  if (!ed::image_layers::color_settings_get(
          rna_bfa_image(ptr), ed::image_layers::ColorSetting::ColorSpace, name, unused))
  {
    return 0;
  }
  return IMB_colormanagement_colorspace_get_named_index(name);
}

static void rna_BfaPaintLayers_colorspace_set(PointerRNA *ptr, const int value)
{
  const char *name = IMB_colormanagement_colorspace_get_indexed_name(value);
  if (name && name[0]) {
    ed::image_layers::color_settings_set(
        rna_bfa_image(ptr), ed::image_layers::ColorSetting::ColorSpace, name, 0);
  }
}

static int rna_BfaPaintLayers_alpha_mode_get(PointerRNA *ptr)
{
  char unused[64];
  int value = 0;
  ed::image_layers::color_settings_get(
      rna_bfa_image(ptr), ed::image_layers::ColorSetting::AlphaMode, unused, value);
  return value;
}

static void rna_BfaPaintLayers_alpha_mode_set(PointerRNA *ptr, const int value)
{
  ed::image_layers::color_settings_set(
      rna_bfa_image(ptr), ed::image_layers::ColorSetting::AlphaMode, nullptr, value);
}

/* A float painting is stored premultiplied (a float flat is made Premultiplied again when it is packed, see
 * image_bfa_layers.cc float_flat_needs_premul), so its alpha mode is not offered: a changed value would silently come back on
 * the next save. */
static int rna_BfaPaintLayers_alpha_mode_editable(const PointerRNA *ptr, const char **r_info)
{
  Image *image = rna_bfa_image(ptr);
  if (image == nullptr || ID_IS_LINKED(&image->id) || ID_IS_OVERRIDE_LIBRARY(&image->id)) {
    return 0;
  }
  ImBuf *ibuf = BKE_image_acquire_ibuf(image, nullptr, nullptr);
  const bool is_float = ibuf != nullptr && ibuf->float_data() != nullptr;
  BKE_image_release_ibuf(image, ibuf, nullptr);
  if (is_float) {
    if (r_info) {
      *r_info = "A 32-bit float painting is always Premultiplied";
    }
    return 0;
  }
  return PROP_EDITABLE;
}

static bool rna_BfaPaintLayers_view_as_render_get(PointerRNA *ptr)
{
  char unused[64];
  int value = 0;
  ed::image_layers::color_settings_get(
      rna_bfa_image(ptr), ed::image_layers::ColorSetting::ViewAsRender, unused, value);
  return value != 0;
}

static void rna_BfaPaintLayers_view_as_render_set(PointerRNA *ptr, const bool value)
{
  ed::image_layers::color_settings_set(
      rna_bfa_image(ptr), ed::image_layers::ColorSetting::ViewAsRender, nullptr, value ? 1 : 0);
}

/* The colour setting changed on every image: push the one layer step that the setter recorded. */
static void rna_BfaPaintLayers_color_update(const bContext *C, PointerRNA *ptr)
{
  ed::image_layers::color_settings_commit(const_cast<bContext *>(C), rna_bfa_image(ptr));
}

static bool rna_BfaPaintLayers_is_layered_get(PointerRNA *ptr)
{
  return ed::image_layers::is_layered(rna_bfa_image(ptr));
}

static int rna_BfaPaintLayers_active_index_get(PointerRNA *ptr)
{
  const Image *image = rna_bfa_image(ptr);
  const IDProperty *root = ed::image_layers::stack_root(image);
  if (root == nullptr) {
    return 0;
  }
  const int count = rna_bfa_idp_int(root, "count", 0);
  return std::clamp(rna_bfa_idp_int(root, "active", 0), 0, std::max(count - 1, 0));
}

static void rna_BfaPaintLayers_active_index_set(PointerRNA *ptr, const int value)
{
  IDProperty *root = ed::image_layers::stack_root(rna_bfa_image(ptr));
  if (root == nullptr) {
    return;
  }
  const int count = rna_bfa_idp_int(root, "count", 0);
  rna_bfa_idp_set_int(root, "active", std::clamp(value, 0, std::max(count - 1, 0)));
}

static void rna_BfaPaintLayers_active_index_range(
    PointerRNA *ptr, int *min, int *max, int * /*softmin*/, int * /*softmax*/)
{
  const IDProperty *root = ed::image_layers::stack_root(rna_bfa_image(ptr));
  *min = 0;
  *max = std::max(rna_bfa_idp_int(root, "count", 1) - 1, 0);
}

static PointerRNA rna_BfaPaintLayers_active_get(PointerRNA *ptr)
{
  Image *image = rna_bfa_image(ptr);
  IDProperty *group = ed::image_layers::layer_group_at(
      image, rna_BfaPaintLayers_active_index_get(ptr));
  if (group == nullptr) {
    return PointerRNA();
  }
  return RNA_pointer_create_with_parent(*ptr, RNA_BfaPaintLayer, group);
}

static void rna_BfaPaintLayers_layers_begin(CollectionPropertyIterator *iter, PointerRNA *ptr)
{
  /* Numeric key order (`L000`, `L001`, ...), whatever the storage order of the group is. */
  Image *image = rna_bfa_image(ptr);
  const IDProperty *root = ed::image_layers::stack_root(image);
  const int count = ed::image_layers::is_layered(image) ? rna_bfa_idp_int(root, "count", 0) : 0;
  IDProperty **items = static_cast<IDProperty **>(
      MEM_new_array_zeroed(size_t(std::max(count, 1)), sizeof(IDProperty *), __func__));
  for (int i = 0; i < count; i++) {
    items[i] = ed::image_layers::layer_group_at(image, i);
  }
  rna_iterator_array_begin(iter, ptr, items, sizeof(IDProperty *), count, true, nullptr);
}

static int rna_BfaPaintLayers_layers_length(PointerRNA *ptr)
{
  Image *image = rna_bfa_image(ptr);
  return ed::image_layers::is_layered(image) ?
             rna_bfa_idp_int(ed::image_layers::stack_root(image), "count", 0) :
             0;
}

static bool rna_BfaPaintLayers_layers_lookup_int(PointerRNA *ptr, int index, PointerRNA *r_ptr)
{
  Image *image = rna_bfa_image(ptr);
  IDProperty *group = ed::image_layers::is_layered(image) ?
                          ed::image_layers::layer_group_at(image, index) :
                          nullptr;
  if (group == nullptr) {
    return false;
  }
  *r_ptr = RNA_pointer_create_with_parent(*ptr, RNA_BfaPaintLayer, group);
  return true;
}

/* ---- BfaPaintLayer ---- */

static std::optional<std::string> rna_BfaPaintLayer_path(const PointerRNA *ptr)
{
  const int index = ed::image_layers::layer_index_of_group(
      rna_bfa_image(ptr), static_cast<const IDProperty *>(ptr->data));
  if (index < 0) {
    return std::nullopt;
  }
  return fmt::format("bfa_layers.layers[{}]", index);
}

static void rna_BfaPaintLayer_name_get(PointerRNA *ptr, char *value)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(rna_bfa_layer_idp(ptr), "name");
  const char *name = (p != nullptr && p->type == IDP_STRING) ? IDP_string_get(p) : "Layer";
  memcpy(value, name, strlen(name) + 1);
}

static int rna_BfaPaintLayer_name_length(PointerRNA *ptr)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(rna_bfa_layer_idp(ptr), "name");
  return int(strlen((p != nullptr && p->type == IDP_STRING) ? IDP_string_get(p) : "Layer"));
}

static void rna_BfaPaintLayer_name_set(PointerRNA *ptr, const char *value)
{
  IDProperty *group = rna_bfa_layer_idp(ptr);
  if (group == nullptr) {
    return;
  }
  IDProperty *p = IDP_GetPropertyFromGroup(group, "name");
  if (p != nullptr && p->type == IDP_STRING) {
    IDP_AssignString(p, value);
  }
  else {
    IDP_ReplaceInGroup(group, IDP_NewString(value, "name"));
  }
}

static PointerRNA rna_BfaPaintLayer_image_get(PointerRNA *ptr)
{
  const IDProperty *p = IDP_GetPropertyFromGroup_null(rna_bfa_layer_idp(ptr), "image");
  ID *id = (p != nullptr && p->type == IDP_ID) ? IDP_ID_get(p) : nullptr;
  return id ? RNA_id_pointer_create(id) : PointerRNA();
}

#  define BFA_LAYER_BOOL(prop_name, key, fallback) \
    static bool rna_BfaPaintLayer_##prop_name##_get(PointerRNA *ptr) \
    { \
      return rna_bfa_idp_int(rna_bfa_layer_idp(ptr), key, fallback) != 0; \
    } \
    static void rna_BfaPaintLayer_##prop_name##_set(PointerRNA *ptr, const bool value) \
    { \
      rna_bfa_idp_set_int(rna_bfa_layer_idp(ptr), key, value ? 1 : 0); \
    }

BFA_LAYER_BOOL(visible, "visible", 1)
BFA_LAYER_BOOL(locked, "locked", 0)
BFA_LAYER_BOOL(reference, "reference", 0)
BFA_LAYER_BOOL(expanded, "expanded", 1)
BFA_LAYER_BOOL(select, "selected", 0) /* BFA - paint layers (round 9): list selection, a display state */

#  undef BFA_LAYER_BOOL

#  define BFA_LAYER_FLOAT(prop_name, key, fallback) \
    static float rna_BfaPaintLayer_##prop_name##_get(PointerRNA *ptr) \
    { \
      return rna_bfa_idp_float(rna_bfa_layer_idp(ptr), key, fallback); \
    } \
    static void rna_BfaPaintLayer_##prop_name##_set(PointerRNA *ptr, const float value) \
    { \
      rna_bfa_idp_set_double(rna_bfa_layer_idp(ptr), key, value); \
    }

BFA_LAYER_FLOAT(depth, "depth", 0.0f)

#  undef BFA_LAYER_FLOAT

/* BFA - paint layers: scale, rotation and offset read what the native reader (#stack_read) reads
 * after its repair, so the cage, the fields and the drawing agree: a stored scale <= 1e-6 or a
 * non-finite value reads as 1 (scale) or 0. Without this the fields showed the raw stored 0. */
static float rna_bfa_scale_read(IDProperty *g, const char *key, const float fallback)
{
  const float v = rna_bfa_idp_float(g, key, fallback);
  return (v > 1e-6f && std::isfinite(v)) ? v : fallback;
}

/* BFA - paint layers: `scale` is a 2 float vector (X, Y). Key `scale` holds X, optional key
 * `scale_y` holds Y and is only stored when it differs from X (FORMAT.md v1.4), so uniform layers
 * stay what they were. The native reader (#stack_read) applies the same repair. */
static void rna_BfaPaintLayer_scale_get(PointerRNA *ptr, float *values)
{
  IDProperty *g = rna_bfa_layer_idp(ptr);
  values[0] = rna_bfa_scale_read(g, "scale", 1.0f);
  values[1] = rna_bfa_scale_read(g, "scale_y", values[0]);
}

static void rna_BfaPaintLayer_scale_set(PointerRNA *ptr, const float *values)
{
  IDProperty *g = rna_bfa_layer_idp(ptr);
  rna_bfa_idp_set_double(g, "scale", values[0]);
  if (values[1] != values[0]) {
    rna_bfa_idp_set_double(g, "scale_y", values[1]);
  }
  else if (g) {
    if (IDProperty *p = IDP_GetPropertyFromGroup(g, "scale_y")) {
      IDP_FreeFromGroup(g, p);
    }
  }
  /* BFA - paint layers: the version rule (FORMAT.md v1.4) holds for every writer of `scale_y`. */
  ed::image_layers::sync_stack_version(rna_bfa_image(ptr));
}

static float rna_BfaPaintLayer_rotation_get(PointerRNA *ptr)
{
  const float v = rna_bfa_idp_float(rna_bfa_layer_idp(ptr), "rotation", 0.0f);
  return std::isfinite(v) ? v : 0.0f;
}

static void rna_BfaPaintLayer_rotation_set(PointerRNA *ptr, const float value)
{
  rna_bfa_idp_set_double(rna_bfa_layer_idp(ptr), "rotation", value);
}
/* BFA - end */

static float rna_BfaPaintLayer_opacity_get(PointerRNA *ptr)
{
  return rna_bfa_idp_float(rna_bfa_layer_idp(ptr), "opacity", 1.0f);
}

static void rna_BfaPaintLayer_opacity_set_clamped(PointerRNA *ptr, const float value)
{
  rna_bfa_idp_set_double(rna_bfa_layer_idp(ptr), "opacity", std::clamp(value, 0.0f, 1.0f));
}

static int rna_BfaPaintLayer_blend_mode_get(PointerRNA *ptr)
{
  return rna_bfa_idp_int(rna_bfa_layer_idp(ptr), "blend", 0);
}

static void rna_BfaPaintLayer_blend_mode_set(PointerRNA *ptr, const int value)
{
  rna_bfa_idp_set_int(rna_bfa_layer_idp(ptr), "blend", value);
}

static void rna_BfaPaintLayer_offset_get(PointerRNA *ptr, float *values)
{
  values[0] = rna_bfa_idp_float(rna_bfa_layer_idp(ptr), "offset_x", 0.0f);
  values[1] = rna_bfa_idp_float(rna_bfa_layer_idp(ptr), "offset_y", 0.0f);
  for (int i = 0; i < 2; i++) {
    if (!std::isfinite(values[i])) { /* BFA - paint layers: as #stack_read */
      values[i] = 0.0f;
    }
  }
}

static void rna_BfaPaintLayer_offset_set(PointerRNA *ptr, const float *values)
{
  rna_bfa_idp_set_double(rna_bfa_layer_idp(ptr), "offset_x", values[0]);
  rna_bfa_idp_set_double(rna_bfa_layer_idp(ptr), "offset_y", values[1]);
}

/* Group, level and index are read from the layer's own group (no stack read, nothing allocated).
 * The stored level is returned as it is: a malformed nesting is only repaired where the stack is
 * read as a whole (parent below, the tree, the flatten). */
static bool rna_bfa_read_entry(PointerRNA *ptr, ed::image_layers::Stack &r_stack, int &r_index)
{
  Image *image = rna_bfa_image(ptr);
  r_index = ed::image_layers::layer_index_of_group(image, static_cast<IDProperty *>(ptr->data));
  return r_index >= 0 && ed::image_layers::stack_read(image, r_stack) &&
         r_index < int(r_stack.layers.size());
}

static bool rna_BfaPaintLayer_is_group_get(PointerRNA *ptr)
{
  return ed::image_layers::layer_is_group(rna_bfa_layer_idp(ptr));
}

static int rna_BfaPaintLayer_level_get(PointerRNA *ptr)
{
  return ed::image_layers::layer_level_of_group(rna_bfa_layer_idp(ptr));
}

static int rna_BfaPaintLayer_index_get(PointerRNA *ptr)
{
  return ed::image_layers::layer_index_of_group(rna_bfa_image(ptr),
                                                static_cast<IDProperty *>(ptr->data));
}

static PointerRNA rna_BfaPaintLayer_parent_get(PointerRNA *ptr)
{
  ed::image_layers::Stack stack;
  int index;
  if (!rna_bfa_read_entry(ptr, stack, index)) {
    return PointerRNA();
  }
  const int parent = stack.parent_of(index);
  IDProperty *group = parent >= 0 ? ed::image_layers::layer_group_at(rna_bfa_image(ptr), parent) :
                                    nullptr;
  return group ? RNA_pointer_create_with_parent(*ptr, RNA_BfaPaintLayer, group) : PointerRNA();
}

}  // namespace blender

#else /* RNA_RUNTIME */

#  include "UI_resources.hh"

namespace blender {

/* Values of IMB_BlendMode that the flatten and the GPU drawing implement (image_bfa_layers.cc). */
static const EnumPropertyItem rna_bfa_paint_layer_blend_items[] = {
    {0, "MIX", 0, "Mix", "Normal, straight over"},
    {1, "ADD", 0, "Add", "Add to the layers below"},
    {2, "SUBTRACT", 0, "Subtract", "Subtract from the layers below"},
    {3, "MULTIPLY", 0, "Multiply", "Multiply with the layers below"},
    {4, "LIGHTEN", 0, "Lighten", "Keep the lighter of the two"},
    {5, "DARKEN", 0, "Darken", "Keep the darker of the two"},
    {13, "SCREEN", 0, "Screen", "Screen with the layers below"},
    {8, "OVERLAY", 0, "Overlay", "Overlay on the layers below"},
    {9, "HARD_LIGHT", 0, "Hard Light", "Hard light on the layers below"},
    {18, "DIFFERENCE", 0, "Difference", "Absolute difference to the layers below"},
    {19, "EXCLUSION", 0, "Exclusion", "Exclusion with the layers below"},
    {0, nullptr, 0, nullptr, nullptr},
};

static void rna_def_bfa_paint_layer(BlenderRNA *brna)
{
  StructRNA *srna;
  PropertyRNA *prop;

  srna = RNA_def_struct(brna, "BfaPaintLayer", nullptr);
  RNA_def_struct_ui_text(srna,
                         "Paint Layer",
                         "A layer or a group of the layer stack of a layered image");
  RNA_def_struct_path_func(srna, "rna_BfaPaintLayer_path");

  prop = RNA_def_property(srna, "name", PROP_STRING, PROP_NONE);
  RNA_def_property_string_funcs(
      prop, "rna_BfaPaintLayer_name_get", "rna_BfaPaintLayer_name_length", "rna_BfaPaintLayer_name_set");
  RNA_def_property_ui_text(prop, "Name", "Name of the layer, shown in the layer list");
  RNA_def_struct_name_property(srna, prop);
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, nullptr);

  prop = RNA_def_property(srna, "image", PROP_POINTER, PROP_NONE);
  RNA_def_property_struct_type(prop, "Image");
  RNA_def_property_pointer_funcs(prop, "rna_BfaPaintLayer_image_get", nullptr, nullptr, nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Image", "The pixels of the layer, empty for a group");

  prop = RNA_def_property(srna, "visible", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(prop, "rna_BfaPaintLayer_visible_get", "rna_BfaPaintLayer_visible_set");
  /* The icon pair HIDE_ON / HIDE_OFF: shown (1) is the open eye. */
  RNA_def_property_ui_icon(prop, ICON_HIDE_ON, 1);
  RNA_def_property_ui_text(prop, "Visible", "Show the layer in the picture");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "locked", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(prop, "rna_BfaPaintLayer_locked_get", "rna_BfaPaintLayer_locked_set");
  RNA_def_property_ui_icon(prop, ICON_UNLOCKED, 1);
  RNA_def_property_ui_text(prop, "Locked", "Protect the layer from painting");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "reference", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(
      prop, "rna_BfaPaintLayer_reference_get", "rna_BfaPaintLayer_reference_set");
  RNA_def_property_ui_icon(prop, ICON_IMAGE_REFERENCE, 0);
  RNA_def_property_ui_text(
      prop, "Reference", "Show the layer in the editor but leave it out of the picture");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "opacity", PROP_FLOAT, PROP_FACTOR);
  RNA_def_property_float_funcs(
      prop, "rna_BfaPaintLayer_opacity_get", "rna_BfaPaintLayer_opacity_set_clamped", nullptr);
  RNA_def_property_range(prop, 0.0f, 1.0f);
  RNA_def_property_ui_text(prop, "Opacity", "How much of the layer shows over the layers below");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "blend_mode", PROP_ENUM, PROP_NONE);
  RNA_def_property_enum_items(prop, rna_bfa_paint_layer_blend_items);
  RNA_def_property_enum_funcs(
      prop, "rna_BfaPaintLayer_blend_mode_get", "rna_BfaPaintLayer_blend_mode_set", nullptr);
  RNA_def_property_ui_text(prop, "Blend Mode", "How the layer is combined with the layers below");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "depth", PROP_FLOAT, PROP_DISTANCE);
  RNA_def_property_float_funcs(prop, "rna_BfaPaintLayer_depth_get", "rna_BfaPaintLayer_depth_set", nullptr);
  RNA_def_property_range(prop, -1e6f, 1e6f);
  RNA_def_property_ui_range(prop, 0.0f, 1000.0f, 1, 3);
  RNA_def_property_ui_text(prop,
                           "Depth",
                           "Distance from the camera for 3D views of the stack, 0 = automatic. "
                           "Does not change the picture");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, nullptr);

  prop = RNA_def_property(srna, "offset", PROP_FLOAT, PROP_PIXEL);
  RNA_def_property_array(prop, 2);
  RNA_def_property_float_funcs(prop, "rna_BfaPaintLayer_offset_get", "rna_BfaPaintLayer_offset_set", nullptr);
  RNA_def_property_range(prop, -1e6f, 1e6f);
  RNA_def_property_ui_text(prop, "Offset", "Position of the layer in pixels");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "scale", PROP_FLOAT, PROP_XYZ);
  RNA_def_property_array(prop, 2);
  RNA_def_property_float_funcs(
      prop, "rna_BfaPaintLayer_scale_get", "rna_BfaPaintLayer_scale_set", nullptr);
  RNA_def_property_range(prop, 1e-3f, 1e3f);
  RNA_def_property_ui_text(
      prop, "Scale", "Size of the layer about its centre, X and Y in the layer's own axes");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "rotation", PROP_FLOAT, PROP_ANGLE);
  RNA_def_property_float_funcs(
      prop, "rna_BfaPaintLayer_rotation_get", "rna_BfaPaintLayer_rotation_set", nullptr);
  RNA_def_property_ui_text(prop, "Rotation", "Rotation of the layer about its centre");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayer_update");

  prop = RNA_def_property(srna, "is_group", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(prop, "rna_BfaPaintLayer_is_group_get", nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Is Group", "The entry is a group (folder) of layers");

  prop = RNA_def_property(srna, "expanded", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(
      prop, "rna_BfaPaintLayer_expanded_get", "rna_BfaPaintLayer_expanded_set");
  RNA_def_property_ui_text(prop, "Expanded", "Show the layers of the group in the list");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, nullptr);

  prop = RNA_def_property(srna, "select", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(
      prop, "rna_BfaPaintLayer_select_get", "rna_BfaPaintLayer_select_set");
  RNA_def_property_ui_text(prop, "Selected", "The layer is selected in the layer list (the active layer always is)");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, nullptr);

  prop = RNA_def_property(srna, "level", PROP_INT, PROP_NONE);
  RNA_def_property_int_funcs(prop, "rna_BfaPaintLayer_level_get", nullptr, nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Level", "How deep in groups the entry is, 0 = top level");

  prop = RNA_def_property(srna, "index", PROP_INT, PROP_NONE);
  RNA_def_property_int_funcs(prop, "rna_BfaPaintLayer_index_get", nullptr, nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Index", "Position in the stack, 0 = bottom");

  prop = RNA_def_property(srna, "parent", PROP_POINTER, PROP_NONE);
  RNA_def_property_struct_type(prop, "BfaPaintLayer");
  RNA_def_property_pointer_funcs(prop, "rna_BfaPaintLayer_parent_get", nullptr, nullptr, nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Parent", "The group the entry is in, none at the top level");
}

void rna_def_bfa_paint_layers(BlenderRNA *brna, StructRNA *image_srna)
{
  StructRNA *srna;
  PropertyRNA *prop;

  rna_def_bfa_paint_layer(brna);

  srna = RNA_def_struct(brna, "BfaPaintLayers", nullptr);
  RNA_def_struct_ui_text(srna,
                         "Paint Layers",
                         "The layer stack of a layered image (bottom layer first)");
  RNA_def_struct_path_func(srna, "rna_BfaPaintLayers_path");
  /* Round 12: the colour settings push their own layer undo step when they change (one step for the flat and every layer
   * image, see color_settings_commit), so the button must not push a second one: no struct-wide button undo. The other
   * properties of the struct keep it with #PROP_FORCE_UNDO below. */
  RNA_def_struct_clear_flag(srna, STRUCT_UNDO);

  prop = RNA_def_property(srna, "is_layered", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(prop, "rna_BfaPaintLayers_is_layered_get", nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Layered", "The image has a layer stack");

  {
    static const EnumPropertyItem orientation_items[] = {
        {0, "LOCAL", ICON_ORIENTATION_LOCAL, "Local", "The axes of the layer: handles and constraints follow its rotation"},
        {1, "GLOBAL", ICON_ORIENTATION_GLOBAL, "Global", "The axes of the canvas: the cage is the box around the layer"},
        {0, nullptr, 0, nullptr, nullptr},
    };
    prop = RNA_def_property(srna, "orientation", PROP_ENUM, PROP_NONE);
  RNA_def_property_flag(prop, PROP_FORCE_UNDO);
    RNA_def_property_enum_items(prop, orientation_items);
    RNA_def_property_enum_funcs(
        prop, "rna_BfaPaintLayers_orientation_get", "rna_BfaPaintLayers_orientation_set", nullptr);
    RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
    RNA_def_property_ui_text(prop, "Orientation", "Axes of the layer transform tools");
  }

  /* Round 12: colour settings of the painting. The Image's own block of these is greyed out for a layered image (its flat
   * is always dirty), so the Layers tab edits them here, for the flat and every layer image together. */
  prop = RNA_def_property(srna, "colorspace", PROP_ENUM, PROP_NONE);
  RNA_def_property_flag(prop, PROP_ENUM_NO_CONTEXT); /* the item function needs no context (lists the config's spaces) */
  RNA_def_property_enum_items(prop, rna_enum_dummy_NULL_items);
  RNA_def_property_enum_funcs(prop,
                              "rna_BfaPaintLayers_colorspace_get",
                              "rna_BfaPaintLayers_colorspace_set",
                              "rna_BfaPaintLayers_colorspace_itemf");
  RNA_def_property_translation_context(prop, BLT_I18NCONTEXT_COLOR_MANAGEMENT);
  RNA_def_property_ui_text(prop,
                           "Color Space",
                           "How the numbers of the painting are read: the encoding of the bytes of an 8-bit painting, the "
                           "meaning of the values of a float painting. The pixel values do not change, "
                           "for all layers together");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayers_color_update");

  prop = RNA_def_property(srna, "alpha_mode", PROP_ENUM, PROP_NONE);
  RNA_def_property_flag(prop, PROP_ENUM_NO_CONTEXT);
  RNA_def_property_enum_items(prop, rna_enum_dummy_NULL_items);
  RNA_def_property_enum_funcs(prop,
                              "rna_BfaPaintLayers_alpha_mode_get",
                              "rna_BfaPaintLayers_alpha_mode_set",
                              "rna_BfaPaintLayers_alpha_mode_itemf");
  RNA_def_property_ui_text(prop,
                           "Alpha",
                           "How the alpha of the painting is read: straight or premultiplied. The pixel values do not "
                           "change, for all layers together");
  RNA_def_property_editable_func(prop, "rna_BfaPaintLayers_alpha_mode_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayers_color_update");

  prop = RNA_def_property(srna, "view_as_render", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_boolean_funcs(
      prop, "rna_BfaPaintLayers_view_as_render_get", "rna_BfaPaintLayers_view_as_render_set");
  RNA_def_property_ui_text(prop,
                           "View as Render",
                           "Apply the render part of the display transformation when displaying the painting, for all "
                           "layers together");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_flag(prop, PROP_CONTEXT_UPDATE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, "rna_BfaPaintLayers_color_update");

  prop = RNA_def_property(srna, "auto_apply", PROP_BOOLEAN, PROP_NONE);
  RNA_def_property_flag(prop, PROP_FORCE_UNDO);
  RNA_def_property_boolean_funcs(
      prop, "rna_BfaPaintLayers_auto_apply_get", "rna_BfaPaintLayers_auto_apply_set");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_ui_text(prop,
                           "Auto Apply",
                           "Apply the transform to the layer's pixels as soon as a transform is finished, so the "
                           "layer can be painted on at once. This resamples the pixels and crops what leaves the "
                           "canvas, one Ctrl+Z undoes it");

  prop = RNA_def_property(srna, "active_index", PROP_INT, PROP_UNSIGNED);
  RNA_def_property_flag(prop, PROP_FORCE_UNDO);
  RNA_def_property_int_funcs(prop,
                             "rna_BfaPaintLayers_active_index_get",
                             "rna_BfaPaintLayers_active_index_set",
                             "rna_BfaPaintLayers_active_index_range");
  RNA_def_property_ui_text(prop, "Active Index", "Index of the active layer, 0 = bottom");
  RNA_def_property_editable_func(prop, "rna_bfa_editable");
  RNA_def_property_clear_flag(prop, PROP_ANIMATABLE);
  RNA_def_property_update(prop, NC_IMAGE | ND_DISPLAY, nullptr);

  prop = RNA_def_property(srna, "active", PROP_POINTER, PROP_NONE);
  RNA_def_property_struct_type(prop, "BfaPaintLayer");
  RNA_def_property_pointer_funcs(prop, "rna_BfaPaintLayers_active_get", nullptr, nullptr, nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Active Layer", "The active layer or group");

  prop = RNA_def_property(srna, "layers", PROP_COLLECTION, PROP_NONE);
  RNA_def_property_struct_type(prop, "BfaPaintLayer");
  RNA_def_property_collection_funcs(prop,
                                    "rna_BfaPaintLayers_layers_begin",
                                    "rna_iterator_array_next",
                                    "rna_iterator_array_end",
                                    "rna_iterator_array_dereference_get",
                                    "rna_BfaPaintLayers_layers_length",
                                    "rna_BfaPaintLayers_layers_lookup_int",
                                    nullptr,
                                    nullptr);
  RNA_def_property_ui_text(prop, "Layers", "Layers and groups, bottom first");

  /* The entry point on the image itself. */
  prop = RNA_def_property(image_srna, "bfa_layers", PROP_POINTER, PROP_NONE);
  RNA_def_property_flag(prop, PROP_NEVER_NULL);
  RNA_def_property_struct_type(prop, "BfaPaintLayers");
  RNA_def_property_pointer_funcs(prop, "rna_Image_bfa_layers_get", nullptr, nullptr, nullptr);
  RNA_def_property_clear_flag(prop, PROP_EDITABLE);
  RNA_def_property_ui_text(prop, "Paint Layers", "The layer stack, when the image is layered");
}

}  // namespace blender

#endif /* RNA_RUNTIME */
