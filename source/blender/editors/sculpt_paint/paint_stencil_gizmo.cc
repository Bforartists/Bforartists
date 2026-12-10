/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edsculpt
 *
 * BFA - This whole file is Bforartists code (#7164). The stencil texture of a paint brush could
 * only be moved, rotated and scaled with hotkeys, which are hard to discover. These gizmo groups
 * put a 2D cage on the stencil, one for the brush texture and one for the mask texture, in the
 * 3D View (sculpt, vertex and texture paint) and in the Image Editor (paint mode). They read and
 * write the existing brush settings (`stencil_pos`, `stencil_dimension`, `mtex.stencil_angle` and
 * the mask counterparts), so nothing changes in the file format, and the hotkeys of
 * `BRUSH_OT_stencil_control` keep working.
 *
 * Texture paint in the 3D View and paint mode in the Image Editor share one brush, but the stencil
 * is independent per editor kind (#7231): the Image Editor in paint mode, and everything else
 * (the 3D View is the default). The brush fields always hold the stencil of the active kind,
 * which follows the area under the mouse (#ED_paint_stencil_editor_activate), so every consumer
 * (brush sampling, paint cursor, stencil operators, RNA) reads the brush unchanged. A session
 * only store, keyed by the brush `session_uid`, holds the stencil of the other kind per texture
 * paint brush. When the active kind changes the brush fields and the store are swapped. The
 * store is never saved: a loaded file starts with both editors on the stencil in the brush.
 *
 * Known limitations:
 * - Memfile undo of a local (non-asset) brush can restore the stencil of the other editor into
 *   the brush, after which both editors show the same stencil.
 * - What is saved to the file or the brush asset is the 3D View stencil, unless the mouse is in a
 *   paint mode Image Editor at that moment.
 * - The stencil angle (`MTex::stencil_angle`, "Rotation" in the UI) is only swapped between the
 *   editors while the mapping is Stencil. When the mapping is changed to another mode and back,
 *   the editor where Stencil is switched on again takes the current stencil angle, and the other
 *   editor the angle it had when it was last entered.
 *
 * The stencil is stored in region pixels (see `paint_draw_tex_overlay`), so the gizmo space is the
 * region space and the view zoom or pan does not move the cage.
 */

#include "MEM_guardedalloc.h"

#include "BLI_enum_flags.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_base.hh"
#include "BLI_math_constants.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_utildefines.hh"

#include "DNA_brush_types.h"
#include "DNA_screen_types.h"
#include "DNA_space_types.h"
#include "DNA_texture_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_brush.hh"
#include "BKE_context.hh"
#include "BKE_main.hh"
#include "BKE_paint.hh"
#include "BKE_paint_types.hh"

#include "ED_gizmo_library.hh"
#include "ED_paint.hh"
#include "ED_screen.hh"

#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_message.hh"
#include "WM_types.hh"

#include "paint_intern.hh"

namespace blender {

namespace {

struct StencilGizmoGroup;

/** Per cage data, handed to the matrix property callbacks as `user_data`. */
struct StencilGizmoSlot {
  StencilGizmoGroup *group = nullptr;
  /** True for the brush texture, false for the mask texture. */
  bool primary = true;
};

struct StencilGizmoGroup {
  /* Refreshed on every refresh / draw preparation, never owned. */
  Brush *brush = nullptr;
  ARegion *region = nullptr;
  Main *bmain = nullptr;
  wmWindowManager *wm = nullptr;
  /** Editor kind of the region (#SPACE_VIEW3D or #SPACE_IMAGE), see the file header. The Image
   * Editor group only exists in paint mode, see #stencil_poll_image. */
  int spacetype = SPACE_VIEW3D;
  float area_size[2] = {0.0f, 0.0f};

  wmGizmo *gizmo[2] = {nullptr, nullptr};
  StencilGizmoSlot slot[2];
};

/* Same limits as `stencil_control_calculate` in `paint_ops.cc`. */
constexpr float STENCIL_PIXEL_MARGIN = 5.0f;
constexpr float STENCIL_DIM_MIN = 5.0f;
constexpr float STENCIL_DIM_MAX = 10000.0f;

/** Handle size in pixels, the cage draws `0.15 * scale` (see `gizmo_calc_rect_view_margin`). */
constexpr float STENCIL_HANDLE_PIXELS = 10.0f;

/**
 * True when #paint_draw_tex_overlay draws the stencil of this slot: the same conditions, so the
 * gizmo is visible exactly when the stencil is.
 */
bool stencil_slot_is_shown(const Paint &paint,
                           const Brush &brush,
                           const PaintMode mode,
                           const bool primary)
{
  const MTex &mtex = primary ? brush.mtex : brush.mask_mtex;
  if (!mtex.tex || mtex.brush_map_mode != MTEX_MAP_MODE_STENCIL) {
    return false;
  }

  /* Without a colored overlay only the primary texture is drawn. */
  const bool col = ELEM(mode, PaintMode::Texture3D, PaintMode::Texture2D, PaintMode::Vertex);
  if (!primary && !col) {
    return false;
  }

  if (mode == PaintMode::Texture3D && primary &&
      brush.image_brush_type != IMAGE_PAINT_BRUSH_TYPE_DRAW)
  {
    /* All non-draw tools don't use the primary texture (clone, smear, soften.. etc). */
    return false;
  }

  const bke::paint::eOverlayControlFlags flags = bke::paint::get_overlay_flags(paint);
  const bke::paint::eOverlayControlFlags override_flag =
      primary ? bke::paint::eOverlayControlFlags::OverridePrimary :
                bke::paint::eOverlayControlFlags::OverrideSecondary;
  return !flag_is_set(flags, override_flag);
}

/** Paint, brush and mode that the stencil gizmos work on, null brush when there is none. */
struct StencilContext {
  PaintMode mode;
  Paint *paint = nullptr;
  Brush *brush = nullptr;
};

StencilContext stencil_context_get(const bContext *C)
{
  StencilContext stencil_ctx;
  stencil_ctx.mode = BKE_paintmode_get_active_from_context(C);
  if (!ed::sculpt_paint::paint_supports_texture(stencil_ctx.mode)) {
    return stencil_ctx;
  }
  stencil_ctx.paint = BKE_paint_get_active_from_context(C);
  if (stencil_ctx.paint == nullptr) {
    return stencil_ctx;
  }
  Brush *brush = BKE_paint_brush(stencil_ctx.paint);
  /* The paint cursor draws the stencil only when it draws the brush cursor, see
   * `paint_cursor_is_brush_cursor_enabled` and `paint_cursor_context_init`. */
  if (brush == nullptr || (stencil_ctx.paint->flags & PAINT_SHOW_BRUSH) == 0) {
    return stencil_ctx;
  }
  if (ELEM(stencil_ctx.mode, PaintMode::Texture2D, PaintMode::Texture3D) &&
      brush->image_brush_type == IMAGE_PAINT_BRUSH_TYPE_FILL)
  {
    return stencil_ctx;
  }
  if (!ed::sculpt_paint::paint_brush_tool_poll(CTX_wm_area(C),
                                               CTX_wm_region(C),
                                               stencil_ctx.paint,
                                               CTX_data_active_object(C)))
  {
    return stencil_ctx;
  }
  stencil_ctx.brush = brush;
  return stencil_ctx;
}

bool stencil_any_shown(const StencilContext &stencil_ctx)
{
  if (!stencil_ctx.brush) {
    return false;
  }
  return stencil_slot_is_shown(*stencil_ctx.paint, *stencil_ctx.brush, stencil_ctx.mode, true) ||
         stencil_slot_is_shown(*stencil_ctx.paint, *stencil_ctx.brush, stencil_ctx.mode, false);
}

/* -------------------------------------------------------------------- */
/** \name Per Editor Stencil Store
 * \{ */

/** Stencil transform of one texture slot, the brush fields it mirrors are in region pixels. */
struct StencilTransform {
  float pos[2];
  float dim[2];
  float rot;
};

/** Index of an editor kind (#SPACE_VIEW3D or #SPACE_IMAGE) in #StencilInactive::rot_by_kind. */
int stencil_kind_index(const int kind)
{
  return kind == SPACE_IMAGE ? 1 : 0;
}

/** Stored stencil data per brush, for the brush texture (0) and the mask (1). */
struct StencilInactive {
  /** Position and size of the editor kind that is not active (`rot` is not used, see below). */
  StencilTransform slot[2];
  /**
   * Stencil angle of both kinds, `[slot][kind index]`. Kept per kind (not swapped with the
   * position) since the angle only swaps in Stencil mapping, in the other modes it stays
   * untouched. The entry of the active kind is outdated, the brush holds it.
   */
  float rot_by_kind[2][2];
};

/** Editor kind (#SPACE_VIEW3D or #SPACE_IMAGE) whose stencil the brush fields hold. */
int stencil_active_spacetype = SPACE_VIEW3D;

/** Session only, by `ID::session_uid` (unique per session, so stale entries are harmless). */
Map<uint, StencilInactive> &stencil_inactive_store()
{
  static Map<uint, StencilInactive> store;
  return store;
}

StencilTransform stencil_brush_transform_get(const Brush &brush, const bool primary)
{
  StencilTransform transform;
  copy_v2_v2(transform.pos, primary ? brush.stencil_pos : brush.mask_stencil_pos);
  copy_v2_v2(transform.dim, primary ? brush.stencil_dimension : brush.mask_stencil_dimension);
  /* BFA - c08d0f00529 renamed MTex::rot to rot_legacy, the stencil uses MTex::stencil_angle now
   * (same field as BRUSH_OT_stencil_control). */
  transform.rot = primary ? brush.mtex.stencil_angle : brush.mask_mtex.stencil_angle;
  return transform;
}

void stencil_brush_transform_set(Brush &brush, const bool primary, const StencilTransform &t)
{
  copy_v2_v2(primary ? brush.stencil_pos : brush.mask_stencil_pos, t.pos);
  copy_v2_v2(primary ? brush.stencil_dimension : brush.mask_stencil_dimension, t.dim);
  /* BFA - see stencil_brush_transform_get (c08d0f00529). */
  (primary ? brush.mtex.stencil_angle : brush.mask_mtex.stencil_angle) = t.rot;
}

bool stencil_transform_equal(const StencilTransform &a, const StencilTransform &b)
{
  return equals_v2v2(a.pos, b.pos) && equals_v2v2(a.dim, b.dim) && a.rot == b.rot;
}

/** Swap the brush fields with the stored stencil of the other editor kind, true when changed. */
bool stencil_swap_brush(Brush &brush, const int old_kind, const int new_kind)
{
  StencilInactive &inactive = stencil_inactive_store().lookup_or_add_cb(
      brush.id.session_uid, [&]() {
        /* First time this brush is seen: both editors start with the same stencil. */
        StencilInactive init;
        for (int i = 0; i < 2; i++) {
          init.slot[i] = stencil_brush_transform_get(brush, i == 0);
          init.rot_by_kind[i][0] = init.rot_by_kind[i][1] = init.slot[i].rot;
        }
        return init;
      });

  bool changed = false;
  for (int i = 0; i < 2; i++) {
    const bool primary = (i == 0);
    const MTex &mtex = primary ? brush.mtex : brush.mask_mtex;
    const StencilTransform current = stencil_brush_transform_get(brush, primary);

    /* Position and size swap in every mapping mode. */
    StencilTransform next = inactive.slot[i];
    inactive.slot[i] = current;

    if (mtex.brush_map_mode == MTEX_MAP_MODE_STENCIL) {
      inactive.rot_by_kind[i][stencil_kind_index(old_kind)] = current.rot;
      next.rot = inactive.rot_by_kind[i][stencil_kind_index(new_kind)];
    }
    else {
      /* Not in Stencil mapping: leave the stencil angle alone in the brush and in the store. */
      next.rot = current.rot;
    }

    if (!stencil_transform_equal(current, next)) {
      stencil_brush_transform_set(brush, primary, next);
      changed = true;
    }
  }
  return changed;
}

/** Make \a kind (#SPACE_VIEW3D or #SPACE_IMAGE) the active one, swap texture paint brushes. */
void stencil_activate_kind(Main *bmain, const int kind)
{
  if (kind == stencil_active_spacetype) {
    return;
  }
  if (bmain == nullptr) {
    return;
  }
  const int old_kind = stencil_active_spacetype;
  stencil_active_spacetype = kind;

  bool changed = false;
  for (Brush &brush : bmain->brushes) {
    /* Sculpt and vertex paint brushes are never used in the Image Editor. */
    if ((brush.ob_mode & OB_MODE_TEXTURE_PAINT) == 0) {
      continue;
    }
    changed |= stencil_swap_brush(brush, old_kind, kind);
  }

  if (changed) {
    /* Not an edit, so no unsaved changes tag. Redraws the sidebar fields (Rotation). */
    WM_main_add_notifier(NC_BRUSH | NA_EDITED, nullptr);
  }
}

/** The stencil a cage of editor kind \a spacetype shows: the brush when that kind is active. */
StencilTransform stencil_transform_for_kind(const Brush &brush,
                                            const bool primary,
                                            const int spacetype)
{
  if (spacetype != stencil_active_spacetype) {
    if (const StencilInactive *inactive = stencil_inactive_store().lookup_ptr(
            brush.id.session_uid))
    {
      const int slot = primary ? 0 : 1;
      StencilTransform transform = inactive->slot[slot];
      transform.rot = inactive->rot_by_kind[slot][stencil_kind_index(spacetype)];
      return transform;
    }
  }
  return stencil_brush_transform_get(brush, primary);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Matrix Property Callbacks
 * \{ */

void stencil_prop_matrix_get(const wmGizmo * /*gz*/, wmGizmoProperty *gz_prop, void *value_p)
{
  float (*matrix)[4] = static_cast<float (*)[4]>(value_p);
  BLI_assert(gz_prop->type->array_length == 16);
  const StencilGizmoSlot *slot = static_cast<const StencilGizmoSlot *>(
      gz_prop->custom_func.user_data);
  const Brush *brush = slot->group->brush;

  unit_m4(matrix);
  if (!brush) {
    return;
  }

  const StencilTransform transform = stencil_transform_for_kind(
      *brush, slot->primary, slot->group->spacetype);

  /* The cage has a unit `dimensions`, so the matrix scale is the full size of the stencil. */
  const float loc[3] = {transform.pos[0], transform.pos[1], 0.0f};
  const float size[3] = {transform.dim[0] * 2.0f, transform.dim[1] * 2.0f, 1.0f};
  float rot[3][3];
  axis_angle_to_mat3_single(rot, 'Z', transform.rot);
  loc_rot_size_to_mat4(matrix, loc, rot, size);
}

void stencil_prop_matrix_set(const wmGizmo * /*gz*/, wmGizmoProperty *gz_prop, const void *value_p)
{
  const float (*matrix)[4] = static_cast<const float (*)[4]>(value_p);
  BLI_assert(gz_prop->type->array_length == 16);
  const StencilGizmoSlot *slot = static_cast<const StencilGizmoSlot *>(
      gz_prop->custom_func.user_data);
  const StencilGizmoGroup *group = slot->group;
  Brush *brush = group->brush;
  if (!brush) {
    return;
  }

  /* A drag starts under the mouse, which has made this kind active already. Make sure, so the
   * brush fields hold the stencil that is written. */
  stencil_activate_kind(group->bmain, group->spacetype);

  float loc[3], rot[3][3], size[3];
  mat4_to_loc_rot_size(loc, rot, size, matrix);

  /* Scale, same limits as the operator. */
  float dim[2] = {fabsf(size[0]) * 0.5f, fabsf(size[1]) * 0.5f};
  clamp_v2(dim, STENCIL_DIM_MIN, STENCIL_DIM_MAX);

  /* Position, same clamp to the region as the operator. */
  float pos[2] = {loc[0], loc[1]};
  CLAMP(pos[0],
        -dim[0] + STENCIL_PIXEL_MARGIN,
        group->area_size[0] + dim[0] - STENCIL_PIXEL_MARGIN);
  CLAMP(pos[1],
        -dim[1] + STENCIL_PIXEL_MARGIN,
        group->area_size[1] + dim[1] - STENCIL_PIXEL_MARGIN);

  /* Rotation can't be extracted when the cage is collapsed, keep the angle then. */
  /* BFA - c08d0f00529: the stencil angle is MTex::stencil_angle now. */
  float angle = slot->primary ? brush->mtex.stencil_angle : brush->mask_mtex.stencil_angle;
  if (len_v2(matrix[0]) > 1e-6f) {
    angle = atan2f(matrix[0][1], matrix[0][0]);
    /* The brush stores the angle in the 0..2pi range. */
    if (angle < 0.0f) {
      angle += float(2.0 * M_PI);
    }
    if (angle > float(2.0 * M_PI)) {
      angle -= float(2.0 * M_PI);
    }
  }

  StencilTransform transform;
  copy_v2_v2(transform.pos, pos);
  copy_v2_v2(transform.dim, dim);
  transform.rot = angle;
  stencil_brush_transform_set(*brush, slot->primary, transform);

  BKE_brush_tag_unsaved_changes(brush);
  /* Updates the sidebar fields (e.g. Rotation) while dragging. */
  WM_main_add_notifier(NC_BRUSH | NA_EDITED, brush);

  /* The stencil overlay is drawn by the paint cursor, which redraws with the region
   * (as `stencil_control_modal` does). */
  if (group->region) {
    ED_region_tag_redraw(group->region);
  }

  /* Other regions of the same editor kind (several 3D Views) show the same stencil: redraw them
   * so their cages follow while dragging. */
  if (group->wm) {
    for (wmWindow &win : group->wm->windows) {
      bScreen *screen = WM_window_get_active_screen(&win);
      if (screen == nullptr) {
        continue;
      }
      ED_screen_areas_iter (&win, screen, area) {
        if (area->spacetype != group->spacetype) {
          continue;
        }
        for (ARegion &region : area->regionbase) {
          if (region.regiontype == RGN_TYPE_WINDOW && &region != group->region) {
            ED_region_tag_redraw(&region);
          }
        }
      }
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Gizmo Group Callbacks
 * \{ */

bool stencil_poll_view3d(const bContext *C, wmGizmoGroupType * /*gzgt*/)
{
  const View3D *v3d = CTX_wm_view3d(C);
  if (v3d == nullptr) {
    return false;
  }
  /* The stencil is a brush tool aid, so it hides with the "Active Tools" gizmos
   * (#V3D_GIZMO_HIDE_TOOL) and with all viewport gizmos (#V3D_GIZMO_HIDE). */
  if (v3d->gizmo_flag & (V3D_GIZMO_HIDE | V3D_GIZMO_HIDE_TOOL)) {
    return false;
  }

  const StencilContext stencil_ctx = stencil_context_get(C);
  /* Outside the paint modes `BKE_paintmode_get_active_from_context` falls back to 2D texture
   * paint, which has no stencil in the 3D View. */
  if (!ELEM(stencil_ctx.mode, PaintMode::Sculpt, PaintMode::Vertex, PaintMode::Texture3D)) {
    return false;
  }
  return stencil_any_shown(stencil_ctx);
}

bool stencil_poll_image(const bContext *C, wmGizmoGroupType * /*gzgt*/)
{
  const SpaceImage *sima = CTX_wm_space_image(C);
  if (sima == nullptr || sima->mode != SI_MODE_PAINT) {
    return false;
  }
  if (sima->gizmo_flag & SI_GIZMO_HIDE) {
    return false;
  }

  const StencilContext stencil_ctx = stencil_context_get(C);
  if (stencil_ctx.mode != PaintMode::Texture2D) {
    return false;
  }
  return stencil_any_shown(stencil_ctx);
}

void stencil_setup(const bContext * /*C*/, wmGizmoGroup *gzgroup)
{
  StencilGizmoGroup *group = MEM_new<StencilGizmoGroup>(__func__);

  for (int i = 0; i < 2; i++) {
    wmGizmo *gz = WM_gizmo_new("GIZMO_GT_cage_2d", gzgroup, nullptr);
    group->gizmo[i] = gz;
    group->slot[i].group = group;
    group->slot[i].primary = (i == 0);

    RNA_enum_set(gz->ptr,
                 "transform",
                 ED_GIZMO_CAGE_XFORM_FLAG_TRANSLATE | ED_GIZMO_CAGE_XFORM_FLAG_ROTATE |
                     ED_GIZMO_CAGE_XFORM_FLAG_SCALE);
    /* Only the center handle moves, so a click inside the stencil still paints. */
    RNA_enum_set(gz->ptr,
                 "draw_options",
                 ED_GIZMO_CAGE_DRAW_FLAG_XFORM_CENTER_HANDLE |
                     ED_GIZMO_CAGE_DRAW_FLAG_CORNER_HANDLES);

    /* Unit dimensions, the matrix scale carries the size in pixels. */
    const float dims[2] = {1.0f, 1.0f};
    RNA_float_set_array(gz->ptr, "dimensions", dims);

    /* Handles are a fixed size in pixels (the cage draws `0.15 * scale`). */
    WM_gizmo_set_scale(gz, STENCIL_HANDLE_PIXELS / 0.15f);

    /* The mask cage gets another color to tell two overlapping cages apart. */
    ui::theme::get_color_3fv(i == 0 ? TH_GIZMO_PRIMARY : TH_GIZMO_SECONDARY, gz->color);
    ui::theme::get_color_3fv(TH_GIZMO_HI, gz->color_hi);

    /* No undo flag, `BRUSH_OT_stencil_control` has no undo either. */
  }

  gzgroup->customdata = group;
  gzgroup->customdata_free = [](void *customdata) {
    MEM_delete(static_cast<StencilGizmoGroup *>(customdata));
  };
}

/** Keep the cages in sync with the brush: it can change and the hotkeys can move the stencil. */
void stencil_update_state(const bContext *C, wmGizmoGroup *gzgroup)
{
  StencilGizmoGroup *group = static_cast<StencilGizmoGroup *>(gzgroup->customdata);
  const StencilContext stencil_ctx = stencil_context_get(C);
  ARegion *region = CTX_wm_region(C);

  group->brush = stencil_ctx.brush;
  group->region = region;
  group->bmain = CTX_data_main(C);
  group->wm = CTX_wm_manager(C);
  if (const ScrArea *area = CTX_wm_area(C)) {
    group->spacetype = area->spacetype;
  }
  if (region) {
    group->area_size[0] = float(region->winx);
    group->area_size[1] = float(region->winy);
  }

  for (int i = 0; i < 2; i++) {
    const bool shown = stencil_ctx.brush &&
                       stencil_slot_is_shown(
                           *stencil_ctx.paint, *stencil_ctx.brush, stencil_ctx.mode, i == 0);
    WM_gizmo_set_flag(group->gizmo[i], WM_GIZMO_HIDDEN, !shown);
  }
}

void stencil_refresh(const bContext *C, wmGizmoGroup *gzgroup)
{
  StencilGizmoGroup *group = static_cast<StencilGizmoGroup *>(gzgroup->customdata);
  stencil_update_state(C, gzgroup);

  for (int i = 0; i < 2; i++) {
    wmGizmoPropertyFnParams params{};
    params.value_get_fn = stencil_prop_matrix_get;
    params.value_set_fn = stencil_prop_matrix_set;
    params.range_get_fn = nullptr;
    params.user_data = &group->slot[i];
    WM_gizmo_target_property_def_func(group->gizmo[i], "matrix", &params);
  }
}

void stencil_draw_prepare(const bContext *C, wmGizmoGroup *gzgroup)
{
  stencil_update_state(C, gzgroup);

  /* The stencil lives in region pixels, the same space the paint cursor draws it in. */
  StencilGizmoGroup *group = static_cast<StencilGizmoGroup *>(gzgroup->customdata);
  for (int i = 0; i < 2; i++) {
    wmGizmo *gz = group->gizmo[i];
    unit_m4(gz->matrix_space);

    /* Read the matrix back on every draw: the stencil hotkeys, Reset Transform, Fit Image Aspect
     * and the stencil Rotation field change the brush without a gizmo refresh, and a clamped drag
     * leaves the unclamped matrix in the cage. */
    wmGizmoProperty *gz_prop = WM_gizmo_target_property_find(gz, "matrix");
    if (WM_gizmo_target_property_is_valid(gz_prop)) {
      WM_gizmo_target_property_float_get_array(gz, gz_prop, &gz->matrix_offset[0][0]);
    }
  }
}

void stencil_invoke_prepare(const bContext *C,
                            wmGizmoGroup *gzgroup,
                            wmGizmo * /*gz*/,
                            const wmEvent * /*event*/)
{
  /* Make sure brush and region are current before a drag starts. */
  stencil_update_state(C, gzgroup);
}

void stencil_message_subscribe(const bContext *C, wmGizmoGroup * /*gzgroup*/, wmMsgBus *mbus)
{
  ARegion *region = CTX_wm_region(C);
  if (region == nullptr) {
    return;
  }

  /* Changes through RNA (Python, the sidebar Rotation field, Reset and aspect buttons) only tag a
   * cursor redraw in the 3D View listener, so the cage would lag behind the overlay. Redraw the
   * whole region so that `stencil_draw_prepare` reads the stencil back. */
  wmMsgSubscribeValue msg_sub_value_region_tag_redraw{};
  msg_sub_value_region_tag_redraw.owner = region;
  msg_sub_value_region_tag_redraw.user_data = region;
  msg_sub_value_region_tag_redraw.notify = ED_region_do_msg_notify_tag_redraw;

  WM_msg_subscribe_rna_anon_prop(mbus, Brush, stencil_pos, &msg_sub_value_region_tag_redraw);
  WM_msg_subscribe_rna_anon_prop(mbus, Brush, stencil_dimension, &msg_sub_value_region_tag_redraw);
  WM_msg_subscribe_rna_anon_prop(mbus, Brush, mask_stencil_pos, &msg_sub_value_region_tag_redraw);
  WM_msg_subscribe_rna_anon_prop(
      mbus, Brush, mask_stencil_dimension, &msg_sub_value_region_tag_redraw);
  /* BFA - c08d0f00529: the stencil Rotation field is stencil_angle now, angle is legacy. */
  WM_msg_subscribe_rna_anon_prop(
      mbus, BrushTextureSlot, stencil_angle, &msg_sub_value_region_tag_redraw);
}

void stencil_gizmo_group_init(wmGizmoGroupType *gzgt)
{
  /* The scale flag keeps the handles at a fixed size in pixels. The 2D tools pass is the one
   * the compositor and camera view gizmos use. */
  gzgt->flag = (WM_GIZMOGROUPTYPE_PERSISTENT | WM_GIZMOGROUPTYPE_SCALE |
                WM_GIZMOGROUPTYPE_2D_TOOL);

  gzgt->setup = stencil_setup;
  gzgt->setup_keymap = WM_gizmogroup_setup_keymap_generic_maybe_drag;
  gzgt->refresh = stencil_refresh;
  gzgt->draw_prepare = stencil_draw_prepare;
  gzgt->invoke_prepare = stencil_invoke_prepare;
  gzgt->message_subscribe = stencil_message_subscribe;
}

/** \} */

}  // namespace

/* -------------------------------------------------------------------- */
/** \name Gizmo Group Types
 * \{ */

void ED_paint_stencil_editor_activate(Main *bmain, const ScrArea *area)
{
  if (area == nullptr) {
    /* The mouse is over no area (e.g. on an edge), keep the current kind. */
    return;
  }
  /* Only an Image Editor in paint mode has a stencil of its own, the same condition as
   * #stencil_poll_image. Every other area (UV editor, view mode, 3D View, Properties...) uses
   * the 3D View stencil, which is the one the file and the brush asset keep. */
  bool use_image = false;
  if (area->spacetype == SPACE_IMAGE) {
    const SpaceImage *sima = area->spacedata.first_as<SpaceImage>();
    use_image = (sima != nullptr && sima->mode == SI_MODE_PAINT);
  }
  stencil_activate_kind(bmain, use_image ? SPACE_IMAGE : SPACE_VIEW3D);
}

void VIEW3D_GGT_paint_stencil(wmGizmoGroupType *gzgt)
{
  gzgt->name = "Paint Stencil Widgets";
  gzgt->idname = "VIEW3D_GGT_paint_stencil";
  stencil_gizmo_group_init(gzgt);
  gzgt->poll = stencil_poll_view3d;
}

void IMAGE_GGT_paint_stencil(wmGizmoGroupType *gzgt)
{
  gzgt->name = "Paint Stencil Widgets";
  gzgt->idname = "IMAGE_GGT_paint_stencil";
  stencil_gizmo_group_init(gzgt);
  gzgt->poll = stencil_poll_image;
}

/** \} */

}  // namespace blender
