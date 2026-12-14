/* SPDX-FileCopyrightText: 2008 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * PopUp Region (Generic)
 */

#include <algorithm>
#include <cstdarg>
#include <cstdlib>
#include <cstring>

#include "MEM_guardedalloc.h"

#include "DNA_userdef_types.h"
#include "DNA_workspace_types.h" /* BFA - Tear-Off Menu/Panel: WorkSpace::id. */

#include "BLF_api.hh"

#include "GPU_matrix.hh" /* BFA - Tear-Off Menu/Panel: the collapsed pin. */

#include "BLI_listbase.hh"
#include "BLI_math_base.hh"
#include "BLI_math_base_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_rect.hh"
#include "BLI_utildefines.hh"
#include "BLI_vector_set.hh"

#include "BKE_context.hh"
#include "BKE_screen.hh"

/* BFA - Tear-Off Menu/Panel: the active tool's message bus subscription. */
#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "WM_api.hh"
#include "WM_message.hh" /* BFA - Tear-Off Menu/Panel */
#include "WM_types.hh"

#include "ED_buttons.hh" /* BFA - Tear-Off Menu/Panel: #TearOffPropertiesTabScope. */
#include "ED_screen.hh"

/* BFA - Tear-Off Menu/Panel: used to draw the collapsed pin widget. */
#include "UI_interface_c.hh"
#include "UI_interface_icons.hh"
#include "UI_resources.hh"
#include "UI_view2d.hh" /* BFA - Tear-Off Menu/Panel: the scrollbar's width. */

#include "interface_intern.hh"
#include "interface_regions_intern.hh"

namespace blender::ui {

/* -------------------------------------------------------------------- */
/** \name Utility Functions
 * \{ */

/* BFA - Tear-Off Menu/Panel: `win` is an addition, so a dragged tear-off can be clamped to the
 * window. Other popups aren't affected. */
void popup_translate(ARegion *region, const int mdiff[2], const wmWindow *win)
{
  BLI_rcti_translate(&region->winrct, UNPACK2(mdiff));

  ED_region_update_rect(region);

  ED_region_tag_redraw(region);

  /* update blocks */
  for (Block &block : region->runtime->uiblocks) {
    PopupBlockHandle *handle = block.handle;
    /* Make empty, will be initialized on next use, see #60608. */
    BLI_rctf_init(&handle->prev_block_rect, 0, 0, 0, 0);

    /* BFA - Tear-Off Menu/Panel: keep the collapsed pin widget position in sync when the
     * expanded panel is dragged, so collapsing later shows the pin where the panel is. */
    if (handle->is_tear_off) {
      handle->tear_off_pin_xy[0] += mdiff[0];
      handle->tear_off_pin_xy[1] += mdiff[1];
    }

    for (SafetyRect &saferct : block.saferct) {
      BLI_rctf_translate(&saferct.parent, UNPACK2(mdiff));
      BLI_rctf_translate(&saferct.safety, UNPACK2(mdiff));
    }
  }

  /* BFA - Tear-Off Menu/Panel: clamp expanded tear-off panels so they can't be dragged
   * past the window edges. */
  if (win) {
    for (Block &block : region->runtime->uiblocks) {
      PopupBlockHandle *handle = block.handle;
      if (handle && handle->is_tear_off && !handle->tear_off_collapsed) {
        tear_off_clamp_to_window(win, handle, &block, region);
      }
    }
  }
}

/* BFA - Tear-Off Menu/Panel: clamp a tear-off panel so it stays entirely within the window
 * bounds (with margin). Handles both collapsed and expanded states. */
bool tear_off_clamp_to_window(const wmWindow *win,
                              PopupBlockHandle *handle,
                              Block *block,
                              ARegion *region)
{
  const int2 win_size = WM_window_native_pixel_size(win);
  const float margin = UI_SCREEN_MARGIN;

  if (handle->tear_off_collapsed) {
    /* --- Collapsed state: clamp the pin widget position --- */
    rctf widget;
    tear_off_pin_widget_rect(handle, &widget);
    const float widget_w = BLI_rctf_size_x(&widget);
    const float widget_h = BLI_rctf_size_y(&widget);

    /* The upper limits can be below the lower ones in a window smaller than the pin, and
     * #std::clamp is undefined then. A restored pin can be wider than a small window. */
    const int min_x = int(margin);
    const int min_y = int(widget_h + margin);
    const int clamped_x = std::clamp(handle->tear_off_pin_xy[0],
                                     min_x,
                                     std::max(min_x, int(win_size[0] - widget_w - margin)));
    const int clamped_y = std::clamp(
        handle->tear_off_pin_xy[1], min_y, std::max(min_y, int(win_size[1] - margin)));

    if (clamped_x != handle->tear_off_pin_xy[0] || clamped_y != handle->tear_off_pin_xy[1]) {
      const int dx = clamped_x - handle->tear_off_pin_xy[0];
      const int dy = clamped_y - handle->tear_off_pin_xy[1];
      handle->tear_off_pin_xy[0] = clamped_x;
      handle->tear_off_pin_xy[1] = clamped_y;
      handle->popup_create_vars.event_xy[0] += dx;
      handle->popup_create_vars.event_xy[1] += dy;
      return true;
    }
    return false;
  }

  /* --- Expanded state: clamp the region position so the panel stays on-screen --- */
  /* The block is in region-space. The on-screen content bounds are:
   *   region->winrct.xmin + block->rect.xmin ... region->winrct.xmin + block->rect.xmax
   * Clamp so these stay within [margin, win_size - margin]. */
  const int content_xmin = region->winrct.xmin + int(block->rect.xmin);
  const int content_xmax = region->winrct.xmin + int(block->rect.xmax);
  const int content_ymin = region->winrct.ymin + int(block->rect.ymin);
  const int content_ymax = region->winrct.ymin + int(block->rect.ymax);

  int dx = 0, dy = 0;

  if (content_xmin < int(margin)) {
    dx = int(margin) - content_xmin;
  }
  else if (content_xmax > int(win_size[0] - margin)) {
    dx = int(win_size[0] - margin) - content_xmax;
  }

  if (content_ymin < int(margin)) {
    dy = int(margin) - content_ymin;
  }
  else if (content_ymax > int(win_size[1] - margin)) {
    dy = int(win_size[1] - margin) - content_ymax;
  }

  if (dx != 0 || dy != 0) {
    BLI_rcti_translate(&region->winrct, dx, dy);
    ED_region_update_rect(region);

    /* Sync pin and event_xy so collapsing/expanding is consistent. */
    handle->tear_off_pin_xy[0] += dx;
    handle->tear_off_pin_xy[1] += dy;
    handle->popup_create_vars.event_xy[0] += dx;
    handle->popup_create_vars.event_xy[1] += dy;

    ED_region_tag_redraw(region);
    return true;
  }
  return false;
}

/* position block relative to but, result is in window space */
static void popup_block_position(wmWindow *window, ARegion *butregion, Button *but, Block *block)
{
  PopupBlockHandle *handle = block->handle;

  /* Compute button position in window coordinates using the source
   * button region/block, to position the popup attached to it. */
  rctf butrct;
  if (!handle->refresh) {
    block_to_window_rctf(butregion, but->block, &butrct, &but->rect);

    /* widget_roundbox_set has this correction too, keep in sync */
    if (but->type != ButtonType::Pulldown) {
      if (but->drawflag & BUT_ALIGN_TOP) {
        butrct.ymax += U.pixelsize;
      }
      if (but->drawflag & BUT_ALIGN_LEFT) {
        butrct.xmin -= U.pixelsize;
      }
    }

    handle->prev_butrct = butrct;
  }
  else {
    /* For refreshes, keep same button position so popup doesn't move. */
    butrct = handle->prev_butrct;
  }

  /* Compute block size in window space, based on buttons contained in it. */
  if (block->rect.xmin == 0.0f && block->rect.xmax == 0.0f) {
    if (!block->buttons_ptrs.is_empty()) {
      BLI_rctf_init_minmax(&block->rect);

      for (Button &bt : block->buttons()) {
        if (block->content_hints & BLOCK_CONTAINS_SUBMENU_BUT) {
          bt.rect.xmax += UI_MENU_SUBMENU_PADDING;
        }
        BLI_rctf_union(&block->rect, &bt.rect);
      }
    }
    else {
      /* we're nice and allow empty blocks too */
      block->rect.xmin = block->rect.ymin = 0;
      block->rect.xmax = block->rect.ymax = 20;
    }
  }

  /* Trim the popup and its contents to the width of the button if the size difference
   * is small. This avoids cases where the rounded corner clips underneath the button. */
  const int delta = BLI_rctf_size_x(&block->rect) - BLI_rctf_size_x(&butrct);
  const float max_radius = (0.5f * U.widget_unit);

  if (delta >= 0 && delta < max_radius) {
    for (Button &bt : block->buttons()) {
      /* Only trim the right most buttons in multi-column popovers. */
      if (bt.rect.xmax == block->rect.xmax) {
        bt.rect.xmax -= delta;
      }
    }
    block->rect.xmax -= delta;
  }

  block_to_window_rctf(butregion, but->block, &block->rect, &block->rect);

  /* `block->rect` is already scaled with `butregion->winrct`,
   * apply this scale to layout panels too. */
  if (Panel *panel = block->panel) {
    for (LayoutPanelBody &body : panel->runtime->layout_panels.bodies) {
      body.start_y /= block->aspect;
      body.end_y /= block->aspect;
    }
    for (LayoutPanelHeader &header : panel->runtime->layout_panels.headers) {
      header.start_y /= block->aspect;
      header.end_y /= block->aspect;
    }
  }

  /* Compute direction relative to button, based on available space. */
  const int size_x = BLI_rctf_size_x(&block->rect) + 0.2f * UI_UNIT_X; /* 4 for shadow */
  const int size_y = BLI_rctf_size_y(&block->rect) + 0.2f * UI_UNIT_Y;
  const int center_x = (block->direction & UI_DIR_CENTER_X) ? size_x / 2 : 0;
  const int center_y = (block->direction & UI_DIR_CENTER_Y) ? size_y / 2 : 0;

  const int2 win_size = WM_window_native_pixel_size(window);

  /* Take into account maximum size so we don't have to flip on refresh. */
  const float2 max_size = {
      max_ff(size_x, handle->max_size_x),
      max_ff(size_y, handle->max_size_y),
  };

  short dir1 = 0, dir2 = 0;

  if (!handle->refresh) {
    bool left = false, right = false, top = false, down = false;

    /* check if there's space at all */
    if (butrct.xmin - max_size[0] + center_x > 0.0f) {
      left = true;
    }
    if (butrct.xmax + max_size[0] - center_x < win_size[0]) {
      right = true;
    }
    if (butrct.ymin - max_size[1] + center_y > 0.0f) {
      down = true;
    }
    if (butrct.ymax + max_size[1] - center_y < win_size[1]) {
      top = true;
    }

    if (top == 0 && down == 0) {
      if (butrct.ymin - max_size[1] < win_size[1] - butrct.ymax - max_size[1]) {
        top = true;
      }
      else {
        down = true;
      }
    }

    dir1 = (block->direction & UI_DIR_ALL);

    /* Secondary directions. */
    if (dir1 & (UI_DIR_UP | UI_DIR_DOWN)) {
      if (dir1 & UI_DIR_LEFT) {
        dir2 = UI_DIR_LEFT;
      }
      else if (dir1 & UI_DIR_RIGHT) {
        dir2 = UI_DIR_RIGHT;
      }
      dir1 &= (UI_DIR_UP | UI_DIR_DOWN);
    }

    if ((dir2 == 0) && ELEM(dir1, UI_DIR_LEFT, UI_DIR_RIGHT)) {
      dir2 = UI_DIR_DOWN;
    }
    if ((dir2 == 0) && ELEM(dir1, UI_DIR_UP, UI_DIR_DOWN)) {
      dir2 = UI_DIR_LEFT;
    }

    /* no space at all? don't change */
    if (left || right) {
      if (dir1 == UI_DIR_LEFT && left == 0) {
        dir1 = UI_DIR_RIGHT;
      }
      if (dir1 == UI_DIR_RIGHT && right == 0) {
        dir1 = UI_DIR_LEFT;
      }
      /* this is aligning, not append! */
      if (dir2 == UI_DIR_LEFT && right == 0) {
        dir2 = UI_DIR_RIGHT;
      }
      if (dir2 == UI_DIR_RIGHT && left == 0) {
        dir2 = UI_DIR_LEFT;
      }
    }
    if (down || top) {
      if (dir1 == UI_DIR_UP && top == 0) {
        dir1 = UI_DIR_DOWN;
      }
      if (dir1 == UI_DIR_DOWN && down == 0) {
        dir1 = UI_DIR_UP;
      }
      BLI_assert(dir2 != UI_DIR_UP);
      //          if (dir2 == UI_DIR_UP   && top == 0)  { dir2 = UI_DIR_DOWN; }
      if (dir2 == UI_DIR_DOWN && down == 0) {
        dir2 = UI_DIR_UP;
      }
    }

    handle->prev_dir1 = dir1;
    handle->prev_dir2 = dir2;
  }
  else {
    /* For refreshes, keep same popup direct so popup doesn't move
     * to a totally different position while editing in it. */
    dir1 = handle->prev_dir1;
    dir2 = handle->prev_dir2;
  }

  /* Compute offset based on direction. */
  float offset_x = 0, offset_y = 0;

  /* Ensure buttons don't come between the parent button and the popup, see: #63566. */
  const float offset_overlap = max_ff(U.pixelsize, 1.0f);

  if (dir1 == UI_DIR_LEFT) {
    offset_x = (butrct.xmin - block->rect.xmax) + offset_overlap;
    if (dir2 == UI_DIR_UP) {
      offset_y = butrct.ymin - block->rect.ymin - center_y - UI_MENU_PADDING;
    }
    else {
      offset_y = butrct.ymax - block->rect.ymax + center_y + UI_MENU_PADDING;
    }
  }
  else if (dir1 == UI_DIR_RIGHT) {
    offset_x = (butrct.xmax - block->rect.xmin) - offset_overlap;
    if (dir2 == UI_DIR_UP) {
      offset_y = butrct.ymin - block->rect.ymin - center_y - UI_MENU_PADDING;
    }
    else {
      offset_y = butrct.ymax - block->rect.ymax + center_y + UI_MENU_PADDING;
    }
  }
  else if (dir1 == UI_DIR_UP) {
    offset_y = (butrct.ymax - block->rect.ymin) - offset_overlap;

    if (but->type == ButtonType::Color &&
        block->rect.ymax + offset_y > win_size[1] - UI_POPUP_MENU_TOP)
    {
      /* Shift this down, aligning the top edge close to the window top. */
      offset_y = win_size[1] - block->rect.ymax - UI_POPUP_MENU_TOP;
      /* All four corners should be rounded since this no longer button-aligned. */
      block->direction = UI_DIR_CENTER_Y;
      dir1 = UI_DIR_CENTER_Y;
    }

    if (dir2 == UI_DIR_RIGHT) {
      offset_x = butrct.xmax - block->rect.xmax + center_x;
    }
    else {
      offset_x = butrct.xmin - block->rect.xmin - center_x;
    }
  }
  else if (dir1 == UI_DIR_DOWN) {
    offset_y = (butrct.ymin - block->rect.ymax) + offset_overlap;

    if (but->type == ButtonType::Color && block->rect.ymin + offset_y < UI_SCREEN_MARGIN) {
      /* Shift this up, aligning the bottom edge close to the window bottom. */
      offset_y = -block->rect.ymin + UI_SCREEN_MARGIN;
      /* All four corners should be rounded since this no longer button-aligned. */
      block->direction = UI_DIR_CENTER_Y;
      dir1 = UI_DIR_CENTER_Y;
    }

    if (dir2 == UI_DIR_RIGHT) {
      offset_x = butrct.xmax - block->rect.xmax + center_x;
    }
    else {
      offset_x = butrct.xmin - block->rect.xmin - center_x;
    }
  }

  /* Center over popovers for eg. */
  if (block->direction & UI_DIR_CENTER_X) {
    offset_x += BLI_rctf_size_x(&butrct) / ((dir2 == UI_DIR_LEFT) ? 2 : -2);
  }

  /* Apply offset, buttons in window coords. */
  for (Button &bt : block->buttons()) {
    block_to_window_rctf(butregion, but->block, &bt.rect, &bt.rect);

    BLI_rctf_translate(&bt.rect, offset_x, offset_y);

    /* ui_but_update recalculates drawstring size in pixels */
    button_update(&bt);
  }

  BLI_rctf_translate(&block->rect, offset_x, offset_y);

  /* Safety calculus. */
  {
    const float midx = BLI_rctf_cent_x(&butrct);
    const float midy = BLI_rctf_cent_y(&butrct);

    /* when you are outside parent button, safety there should be smaller */

    const int s1 = (U.flag & USER_MENU_CLOSE_LEAVE) ? 40 * UI_SCALE_FAC : win_size[0];
    const int s2 = 3 * UI_SCALE_FAC;

    /* parent button to left */
    if (midx < block->rect.xmin) {
      block->safety.xmin = block->rect.xmin - s2;
    }
    else {
      block->safety.xmin = block->rect.xmin - s1;
    }
    /* parent button to right */
    if (midx > block->rect.xmax) {
      block->safety.xmax = block->rect.xmax + s2;
    }
    else {
      block->safety.xmax = block->rect.xmax + s1;
    }

    /* parent button on bottom */
    if (midy < block->rect.ymin) {
      block->safety.ymin = block->rect.ymin - s2;
    }
    else {
      block->safety.ymin = block->rect.ymin - s1;
    }
    /* parent button on top */
    if (midy > block->rect.ymax) {
      block->safety.ymax = block->rect.ymax + s2;
    }
    else {
      block->safety.ymax = block->rect.ymax + s1;
    }

    /* Exception for switched pull-downs. */
    if (dir1 && (dir1 & block->direction) == 0) {
      if (dir2 == UI_DIR_RIGHT) {
        block->safety.xmax = block->rect.xmax + s2;
      }
      if (dir2 == UI_DIR_LEFT) {
        block->safety.xmin = block->rect.xmin - s2;
      }
    }

    const bool fully_aligned_with_button = BLI_rctf_size_x(&block->rect) <=
                                           BLI_rctf_size_x(&butrct) + 1;
    const bool off_screen_left = (block->rect.xmin < 0);
    const bool off_screen_right = (block->rect.xmax > win_size[0]);

    if (fully_aligned_with_button) {
      /* Popup is neither left or right from the button. */
      dir2 &= ~(UI_DIR_LEFT | UI_DIR_RIGHT);
    }
    else if (off_screen_left || off_screen_right) {
      /* Popup is both left and right from the button. */
      dir2 |= (UI_DIR_LEFT | UI_DIR_RIGHT);
    }

    /* Popovers don't need secondary direction. Pull-downs to
     * the left or right are currently not supported. */
    const bool no_2nd_dir = (but->type == ButtonType::Popover ||
                             button_menu_draw_as_popover(but) ||
                             dir1 & (UI_DIR_RIGHT | UI_DIR_LEFT));
    block->direction = no_2nd_dir ? dir1 : (dir1 | dir2);
  }

  /* Keep a list of these, needed for pull-down menus. */
  SafetyRect *saferct = MEM_new<SafetyRect>(__func__);
  saferct->parent = butrct;
  saferct->safety = block->safety;
  block->saferct.free_no_destruct();
  BLI_duplicatelist(&block->saferct, &but->block->saferct);
  BLI_addhead(&block->saferct, saferct);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Menu Block Creation
 * \{ */

static void block_region_refresh(const bContext *C, ARegion *region)
{
  BLI_assert(region->regiontype == RGN_TYPE_TEMPORARY);

  ScrArea *ctx_area = CTX_wm_area(C);
  ARegion *ctx_region = CTX_wm_region(C);

  /* BFA - Tear-Off Menu/Panel: this runs on every window draw, so it's the one place that
   * sees a tear-off becoming visible again, and scale changes from all paths (macOS native
   * resolution, DPI hint, Resolution Scale). */
  for (Block &block : region->runtime->uiblocks) {
    PopupBlockHandle *handle = block.handle;
    if (!handle || !handle->is_tear_off || !tear_off_is_visible(C, handle)) {
      continue;
    }
    if (handle->tear_off_refresh_pending || (handle->tear_off_scale_fac != UI_SCALE_FAC)) {
      /* Unlike the size fields this one is in pixels, and must show the same rows afterwards. */
      if (handle->tear_off_scale_fac != UI_SCALE_FAC && handle->tear_off_scale_fac > 0.0f) {
        handle->scrolloffset *= UI_SCALE_FAC / handle->tear_off_scale_fac;
      }
      handle->tear_off_refresh_pending = false;
      handle->tear_off_scale_fac = UI_SCALE_FAC;
      region->runtime->do_draw |= RGN_REFRESH_UI;
    }
  }

  if (region->runtime->do_draw & RGN_REFRESH_UI) {
    ScrArea *handle_ctx_area;
    ARegion *handle_ctx_region;

    region->runtime->do_draw &= ~RGN_REFRESH_UI;
    for (Block &block : region->runtime->uiblocks.items_mutable()) {
      PopupBlockHandle *handle = block.handle;

      /* BFA - Tear-Off Menu/Panel: a hidden tear-off may reference another screen or a
       * freed area. Defer its refresh until it is visible. */
      if (handle->is_tear_off && !tear_off_is_visible(C, handle)) {
        handle->tear_off_refresh_pending = true;
        continue;
      }

      if (handle->can_refresh) {
        tear_off_context_ensure(const_cast<bContext *>(C), handle); /* BFA - Tear-Off Menu/Panel */
        handle_ctx_area = handle->ctx_area;
        handle_ctx_region = handle->ctx_region;

        if (handle_ctx_area) {
          CTX_wm_area_set(const_cast<bContext *>(C), handle_ctx_area);
        }
        if (handle_ctx_region) {
          CTX_wm_region_set(const_cast<bContext *>(C), handle_ctx_region);
        }

        Button *but = handle->popup_create_vars.but;
        ARegion *butregion = handle->popup_create_vars.butregion;
        /* BFA - Tear-Off Menu/Panel: a Properties panel draws with its own tab's context. */
        TearOffPropertiesTabScope tab_scope(const_cast<bContext *>(C), handle);
        popup_block_refresh(const_cast<bContext *>(C), handle, butregion, but);
      }
    }
  }

  CTX_wm_area_set(const_cast<bContext *>(C), ctx_area);
  CTX_wm_region_set(const_cast<bContext *>(C), ctx_region);
}

/* BFA - Tear-Off Menu/Panel: the header button that pins a tear-off to its mode, #7114. Its icon
 * changes with the mode, so it goes by its operator. */
static bool but_is_tear_off_mode_toggle(const Button &but)
{
  return but.optype && STREQ(but.optype->idname, "WM_OT_tear_off_mode_toggle");
}

/* BFA - Tear-Off Menu/Panel: where a button of the open header is when collapsed. A collapsed
 * block keeps its layout but not its position, so this goes by its top left corner. */
static rctf tear_off_pin_but_rect(const PopupBlockHandle *handle,
                                  const Block *block,
                                  const Button &but)
{
  rctf rect = but.rect;
  BLI_rctf_translate(&rect,
                     handle->tear_off_pin_xy[0] - block->rect.xmin,
                     handle->tear_off_pin_xy[1] - block->rect.ymax);
  return rect;
}

/* BFA - Tear-Off Menu/Panel: see the declaration. */
bool tear_off_pin_icon_rect(const PopupBlockHandle *handle, const int icon, rctf *r_rect)
{
  const Block *block = handle->region->runtime->uiblocks.first();
  if (block) {
    for (const Button &but : block->buttons()) {
      if (but.tear_off_header && but.icon == icon) {
        *r_rect = tear_off_pin_but_rect(handle, block, but);
        return true;
      }
    }
  }
  return false;
}

/* BFA - Tear-Off Menu/Panel: geometry of the collapsed pin widget, shared by draw and
 * event handling. `r_rect` is in region-local coordinates. Collapsing only moves the bottom edge
 * up, so the open header's buttons stay under the cursor: double-clicking the title can't end up
 * on the close icon. As much is left below the row as there is above it. */
void tear_off_pin_widget_rect(const PopupBlockHandle *handle, rctf *r_rect)
{
  float width = 4.0f * UI_UNIT_X;
  float height = UI_UNIT_Y;
  rctf icon;
  if (tear_off_pin_icon_rect(handle, ICON_PANEL_CLOSE, &icon)) {
    const Block *block = handle->region->runtime->uiblocks.first();
    width = BLI_rctf_size_x(&block->rect);
    height = 2.0f * (handle->tear_off_pin_xy[1] - BLI_rctf_cent_y(&icon));
  }
  r_rect->xmin = handle->tear_off_pin_xy[0];
  r_rect->xmax = handle->tear_off_pin_xy[0] + width;
  r_rect->ymin = handle->tear_off_pin_xy[1] - height;
  r_rect->ymax = handle->tear_off_pin_xy[1];
}

/* BFA - Tear-Off Menu/Panel: collapse or expand a pinned tear-off popup.
 *
 * Collapsing switches the popup to the small draggable pin widget. The region must cover the
 * whole window (same approach as pie menus) so the GPU scissor never clips the widget, and so
 * region-local coordinates equal window coordinates (which `tear_off_pin_xy` relies on).
 *
 * Expanding switches back to the full panel. The panel is re-laid-out through the normal
 * refresh path (`popup_block_refresh`), which resets the region `winrct` to the panel size.
 */
void tear_off_set_collapsed(PopupBlockHandle *handle, const bool collapsed, const wmWindow *win)
{
  ARegion *region = handle->region;
  handle->tear_off_collapsed = collapsed;

  if (collapsed) {
    Block *block = region->runtime->uiblocks.first();
    if (block) {
      /* BFA - Tear-Off Menu/Panel: capture the current header position so the collapsed pin
       * widget appears exactly where the panel header was (top-left corner in window coords).
       * The block is in region-space; add region origin for window-space coords. */
      handle->tear_off_pin_xy[0] = region->winrct.xmin + int(block->rect.xmin);
      handle->tear_off_pin_xy[1] = region->winrct.ymin + int(block->rect.ymax);
      handle->popup_create_vars.event_xy[0] = handle->tear_off_pin_xy[0];
      handle->popup_create_vars.event_xy[1] = handle->tear_off_pin_xy[1];
    }

    /* Cover the whole window so the widget is never clipped and region-local == window. */
    const int2 win_size = WM_window_native_pixel_size(win);
    region->winrct.xmin = 0;
    region->winrct.ymin = 0;
    region->winrct.xmax = win_size[0];
    region->winrct.ymax = win_size[1];
    ED_region_update_rect(region);

    /* Clamp the pin widget to window bounds (basic visibility only, so the pin stays
     * exactly where the header was). */
    if (block) {
      tear_off_clamp_to_window(win, handle, block, region);
    }

    /* It collapses under the cursor, and must not fade until the cursor leaves. If the cursor is
     * elsewhere, the next mouse move starts it. */
    handle->tear_off_pin_fade = 1.0f;
    rctf widget;
    tear_off_pin_widget_rect(handle, &widget);
    const int *xy = win->runtime->eventstate->xy;
    handle->tear_off_pin_hover = BLI_rctf_isect_pt(&widget, xy[0], xy[1]);
  }
  else {
    /* Re-layout the full panel; `popup_block_refresh` resets `winrct` to the panel size. */
    ED_region_tag_refresh_ui(region);
    handle->tear_off_pin_hover = false;
    handle->tear_off_pin_hover_x = false;
    handle->tear_off_pin_hover_pin = false;
    handle->tear_off_move_cursor = false;
  }

  ED_region_tag_redraw(region);
}

/* BFA - Tear-Off Menu/Panel: how far a collapsed pin recedes while the cursor is elsewhere, so it
 * doesn't clutter the view. REST_ALPHA fades it as one layer, which keeps the title readable over a
 * bright viewport, because the text blends toward the viewport and not toward its own color.
 * REST_BACK_ALPHA lowers the color and outline further, to 0.6 overall. A title over a white
 * viewport then has a contrast of about 3:1 (2.9 for a menu, 3.0 for a panel), and less would make
 * it hard to read. */
static constexpr float TEAR_OFF_PIN_REST_ALPHA = 0.8f;
static constexpr float TEAR_OFF_PIN_REST_BACK_ALPHA = 0.75f;
/* BFA - Tear-Off Menu/Panel: seconds. Coming back is quick, as the user is reaching for it. Going
 * is slower, so passing over a pin doesn't read as a flash. */
static constexpr double TEAR_OFF_PIN_FADE_IN_TIME = 0.08;
static constexpr double TEAR_OFF_PIN_FADE_OUT_TIME = 0.3;
static constexpr double TEAR_OFF_PIN_FADE_STEP = 1.0 / 60.0;

static float tear_off_pin_fade_target(const PopupBlockHandle *handle)
{
  return (handle->tear_off_pin_hover || handle->tear_off_pin_dragging) ? 1.0f : 0.0f;
}

void tear_off_pin_fade_start(const bContext *C, PopupBlockHandle *handle)
{
  if (handle->tear_off_pin_fade_timer == nullptr && handle->tear_off_collapsed &&
      handle->tear_off_pin_fade != tear_off_pin_fade_target(handle))
  {
    handle->tear_off_pin_fade_timer = WM_event_timer_add(
        CTX_wm_manager(C), CTX_wm_window(C), TIMER, TEAR_OFF_PIN_FADE_STEP);
  }
}

bool tear_off_pin_fade_tick(const bContext *C, PopupBlockHandle *handle, const wmEvent *event)
{
  wmTimer *timer = handle->tear_off_pin_fade_timer;
  if (timer == nullptr || event->customdata != timer) {
    return false;
  }
  const float target = tear_off_pin_fade_target(handle);
  const double time = (target > handle->tear_off_pin_fade) ? TEAR_OFF_PIN_FADE_IN_TIME :
                                                             TEAR_OFF_PIN_FADE_OUT_TIME;
  const float step = float(timer->time_delta / time);
  handle->tear_off_pin_fade = (target > handle->tear_off_pin_fade) ?
                                  std::min(handle->tear_off_pin_fade + step, target) :
                                  std::max(handle->tear_off_pin_fade - step, target);
  ED_region_tag_redraw(handle->region);
  /* An expanded pin has nothing left to fade. */
  if (handle->tear_off_pin_fade == target || !handle->tear_off_collapsed) {
    WM_event_timer_remove(CTX_wm_manager(C), CTX_wm_window(C), timer);
    handle->tear_off_pin_fade_timer = nullptr;
  }
  return true;
}

/* BFA - Tear-Off Menu/Panel: seconds, for the bar of the Tear Off row to grow under the cursor and
 * to shrink back, #7115. Quick, as it answers the cursor, and a little slower on the way out so
 * passing over the row doesn't flash. */
static constexpr double TEAR_OFF_ROW_FADE_IN_TIME = 0.1;
static constexpr double TEAR_OFF_ROW_FADE_OUT_TIME = 0.2;

float tear_off_row_fade_sync(const bContext *C, PopupBlockHandle *handle, const bool is_hovered)
{
  const float target = is_hovered ? 1.0f : 0.0f;
  if (handle == nullptr) {
    return target;
  }
  handle->tear_off_row_hover = is_hovered;
  if (U.uiflag & USER_REDUCE_MOTION) {
    handle->tear_off_row_fade = target;
  }
  else if (handle->tear_off_row_fade != target && handle->tear_off_row_fade_timer == nullptr) {
    handle->tear_off_row_fade_timer = WM_event_timer_add(
        CTX_wm_manager(C), CTX_wm_window(C), TIMER, TEAR_OFF_PIN_FADE_STEP);
  }
  /* Eased, as a straight line starts and stops with a visible step. */
  const float fade = handle->tear_off_row_fade;
  return fade * fade * (3.0f - 2.0f * fade);
}

bool tear_off_row_fade_tick(const bContext *C, PopupBlockHandle *handle, const wmEvent *event)
{
  wmTimer *timer = handle->tear_off_row_fade_timer;
  if (timer == nullptr || event->customdata != timer) {
    return false;
  }
  const float target = handle->tear_off_row_hover ? 1.0f : 0.0f;
  const double time = (target > handle->tear_off_row_fade) ? TEAR_OFF_ROW_FADE_IN_TIME :
                                                             TEAR_OFF_ROW_FADE_OUT_TIME;
  const float step = float(timer->time_delta / time);
  handle->tear_off_row_fade = (target > handle->tear_off_row_fade) ?
                                  std::min(handle->tear_off_row_fade + step, target) :
                                  std::max(handle->tear_off_row_fade - step, target);
  ED_region_tag_redraw(handle->region);
  if (handle->tear_off_row_fade == target) {
    WM_event_timer_remove(CTX_wm_manager(C), CTX_wm_window(C), timer);
    handle->tear_off_row_fade_timer = nullptr;
  }
  return true;
}

/* BFA - Tear-Off Menu/Panel: seconds, for what covered a clicked tear-off to give way to it. Only a
 * touch, because it follows a click and shouldn't feel like a wait. */
static constexpr double TEAR_OFF_RAISE_TIME = 0.18;
/* BFA - Tear-Off Menu/Panel: how far through it the copy where it was starts to go. Only once the
 * one at the front is solid, or the tear-off would dip. Removing that copy at once instead would
 * show as a step in its shadow, which is doubled until then. */
static constexpr float TEAR_OFF_RAISE_UNDER_START = 0.7f;

void tear_off_raise_fade_start(const bContext *C,
                               PopupBlockHandle *handle,
                               const ARegion *under_next)
{
  bke::ARegionRuntime &runtime = *handle->region->runtime;
  runtime.tear_off_raise_next = under_next;
  runtime.tear_off_raise_alpha = 0.0f;
  runtime.tear_off_raise_under_alpha = 1.0f;
  handle->tear_off_raise_fade = 0.0f;
  if (handle->tear_off_raise_timer == nullptr) {
    handle->tear_off_raise_timer = WM_event_timer_add(
        CTX_wm_manager(C), CTX_wm_window(C), TIMER, TEAR_OFF_PIN_FADE_STEP);
  }
  ED_region_tag_redraw(handle->region);
}

bool tear_off_raise_fade_tick(const bContext *C, PopupBlockHandle *handle, const wmEvent *event)
{
  wmTimer *timer = handle->tear_off_raise_timer;
  if (timer == nullptr || event->customdata != timer) {
    return false;
  }
  handle->tear_off_raise_fade = std::min(
      handle->tear_off_raise_fade + float(timer->time_delta / TEAR_OFF_RAISE_TIME), 1.0f);
  const float fade = handle->tear_off_raise_fade;
  const auto ease = [](const float x) { return x * x * (3.0f - 2.0f * x); };
  const float under_start = TEAR_OFF_RAISE_UNDER_START;

  bke::ARegionRuntime &runtime = *handle->region->runtime;
  runtime.tear_off_raise_alpha = ease(std::min(fade / under_start, 1.0f));
  runtime.tear_off_raise_under_alpha = 1.0f -
                                       ease(std::max((fade - under_start) / (1.0f - under_start),
                                                     0.0f));
  if (fade == 1.0f) {
    runtime.tear_off_raise_next = nullptr;
    WM_event_timer_remove(CTX_wm_manager(C), CTX_wm_window(C), timer);
    handle->tear_off_raise_timer = nullptr;
  }
  ED_region_tag_redraw(handle->region);
  return true;
}

/* BFA - Tear-Off Menu/Panel: draw the collapsed pin widget for a hidden pinned tear-off. The
 * header's own buttons, so they look the same as when open, apart from the arrow. Controls of
 * the panel's header aren't drawn, because a collapsed pin can't use them, but the text of a
 * header checkbox can be the panel's title. */
static void tear_off_pin_widget_draw(const bContext *C, ARegion *region, Block *block)
{
  PopupBlockHandle *handle = block->handle;
  uiStyle style = *style_get_dpi();

  rctf rect;
  tear_off_pin_widget_rect(handle, &rect);
  rcti rect_px;
  BLI_rcti_rctf_copy_round(&rect_px, &rect);

  GPU_matrix_push_projection();
  GPU_matrix_push();
  GPU_matrix_identity_set();
  wmOrtho2_region_pixelspace(region);

  /* Eased, as a straight line starts and stops with a visible step. */
  const float fade = handle->tear_off_pin_fade;
  const float eased = fade * fade * (3.0f - 2.0f * fade);
  /* BFA - math::interpolate(origin, target, t), upstream 065ea123d7e replaced interpf(target, origin, t). */
  region->runtime->tear_off_alpha = math::interpolate(TEAR_OFF_PIN_REST_ALPHA, 1.0f, eased);
  draw_tear_off_pin_back(
      block, &rect_px, math::interpolate(TEAR_OFF_PIN_REST_BACK_ALPHA, 1.0f, eased), eased);

  BLF_batch_draw_begin();
  widgetbase_draw_cache_begin();
  for (Button &but : block->buttons()) {
    const bool is_close = but.icon == ICON_PANEL_CLOSE;
    const bool is_pin = but.icon == TEAR_OFF_COLLAPSE_ICON;
    /* Only shown, #7114: a collapsed pin takes clicks on its pin and close icons alone. */
    const bool is_mode = but_is_tear_off_mode_toggle(but);
    const bool is_checkbox_title = ELEM(but.type, ButtonType::Checkbox, ButtonType::CheckboxN) &&
                                   !but.drawstr.empty();
    if (!but.tear_off_header || (but.flag & UI_HIDDEN) ||
        !(but.type == ButtonType::Label || is_close || is_pin || is_mode || is_checkbox_title))
    {
      continue;
    }
    const rctf but_rect = tear_off_pin_but_rect(handle, block, but);
    rcti but_px;
    BLI_rcti_rctf_copy_round(&but_px, &but_rect);

    if (is_checkbox_title) {
      draw_tear_off_pin_checkbox_title(&style, &but, &but_px);
      continue;
    }

    /* Only for this draw. The hover state is the pin's own, and the press that collapsed it can
     * be left on the block. */
    const int icon = but.icon;
    const int flag = but.flag;
    but.flag &= ~(UI_HOVER | UI_SELECT);
    if ((is_pin && handle->tear_off_pin_hover_pin) || (is_close && handle->tear_off_pin_hover_x)) {
      but.flag |= UI_HOVER;
    }
    if (is_pin) {
      but.icon = TEAR_OFF_EXPAND_ICON;
    }
    draw_button(C, region, &style, &but, &but_px);
    but.icon = icon;
    but.flag = flag;
  }
  widgetbase_draw_cache_end();
  BLF_batch_draw_end();

  GPU_matrix_pop_projection();
  GPU_matrix_pop();
}

static void block_region_draw(const bContext *C, ARegion *region)
{
  /* BFA - Tear-Off Menu/Panel: only a pin at rest fades, see #tear_off_pin_widget_draw. */
  region->runtime->tear_off_alpha = 1.0f;
  for (Block &block : region->runtime->uiblocks) {
    /* BFA - Tear-Off Menu/Panel: hide pinned tear-offs whose editor domain, mode or workspace
     * no longer matches the current context. The handle stays alive so the panel can reappear. */
    if (block.handle && !tear_off_is_visible(C, block.handle)) {
      continue;
    }
    /* BFA - Tear-Off Menu/Panel: user-collapsed pinned panel draws as the pin widget. */
    if (block.handle && block.handle->is_tear_off && block.handle->tear_off_collapsed) {
      tear_off_pin_widget_draw(C, region, &block);
      continue;
    }
    block_draw(C, &block);
  }
}

/**
 * Use to refresh centered popups on screen resizing (for splash).
 */
static void block_region_popup_window_listener(const wmRegionListenerParams *params)
{
  ARegion *region = params->region;
  const wmNotifier *wmn = params->notifier;

  switch (wmn->category) {
    case NC_WINDOW: {
      switch (wmn->action) {
        case NA_EDITED: {
          /* window resize */
          ED_region_tag_refresh_ui(region);
          break;
        }
      }
      break;
    }
  }
}

/* BFA - Tear-Off Menu/Panel: notifiers after which a tear-off's buttons may be stale. */
static bool tear_off_notifier_invalidates_buttons(const wmNotifier *wmn)
{
  switch (wmn->category) {
    case NC_SCREEN:
    case NC_UI:
      return false;
    case NC_SPACE:
      /* BFA - Tear-Off Menu/Panel: these change what a panel's poll answers: the Properties tab,
       * the Image editor mode, the node tree type, the sequencer view, the Clip editor mode and
       * view, the Dope Sheet mode and the Graph editor mode. An allow-list, because
       * ND_SPACE_VIEW3D fires on every view change and ND_SPACE_INFO_REPORT on every report. */
      return ELEM(wmn->data,
                  ND_SPACE_PROPERTIES,
                  ND_SPACE_IMAGE,
                  ND_SPACE_NODE,
                  ND_SPACE_SEQUENCER,
                  ND_SPACE_CLIP,
                  ND_SPACE_DOPESHEET,
                  ND_SPACE_GRAPH);
    case NC_WM:
      return ELEM(wmn->data, ND_UNDO, ND_DATACHANGED);
    default:
      /* Includes plain NC_WINDOW, which undo sends (see ed_undo.cc). */
      return true;
  }
}

/* BFA - Tear-Off Menu/Panel: keep tear-off panels inside the window when it is resized.
 * Handles both collapsed (pin widget) and expanded (full panel) states. */
static void tear_off_region_window_listener(const wmRegionListenerParams *params)
{
  ARegion *region = params->region;
  const wmNotifier *wmn = params->notifier;

  if (wmn->category != NC_WINDOW || wmn->action != NA_EDITED) {
    /* BFA - Tear-Off Menu/Panel: a tear-off stays open across data changes, unlike a modal popup,
     * so its buttons must not keep pointers to deleted data until the next hover. */
    if (tear_off_notifier_invalidates_buttons(wmn)) {
      ED_region_tag_refresh_ui(region);
    }
    return;
  }

  for (Block &block : region->runtime->uiblocks) {
    PopupBlockHandle *handle = block.handle;
    if (!handle || !handle->is_tear_off) {
      continue;
    }

    if (handle->tear_off_collapsed) {
      /* Collapsed: clamp pin widget to the (new) window bounds and keep region covering
       * the whole window. Expanded-size nudge happens on expand (in popup_block_refresh). */
      tear_off_clamp_to_window(params->window, handle, &block, region);

      /* Keep the region covering the whole (new) window size. */
      const int2 win_size = WM_window_native_pixel_size(params->window);
      region->winrct.xmin = 0;
      region->winrct.ymin = 0;
      region->winrct.xmax = win_size[0];
      region->winrct.ymax = win_size[1];
      ED_region_update_rect(region);
    }
    else {
      /* Expanded: refresh the layout (repositions block at pin, clips to fit) so the
       * panel "pops" to a valid position when the window is enlarged. */
      ED_region_tag_refresh_ui(region);
    }

    ED_region_tag_redraw(region);
  }
}

/* BFA - Tear-Off Menu/Panel: a tool change only publishes on the message bus. Regions redraw from
 * that, but a tear-off bakes the active tool's highlight into its buttons, so it needs a rebuild.
 */
static void tear_off_msg_notify_refresh(bContext * /*C*/,
                                        wmMsgSubscribeKey * /*msg_key*/,
                                        wmMsgSubscribeValue *msg_val)
{
  ED_region_tag_refresh_ui(static_cast<ARegion *>(msg_val->owner));
}

/* BFA - Tear-Off Menu/Panel: see #tear_off_msg_notify_refresh. */
static void tear_off_region_message_subscribe(const wmRegionMessageSubscribeParams *params)
{
  wmMsgSubscribeValue msg_val{};
  msg_val.owner = params->region;
  msg_val.user_data = params->region;
  msg_val.notify = tear_off_msg_notify_refresh;
  WM_msg_subscribe_rna_prop(params->message_bus,
                            &params->workspace->id,
                            params->workspace,
                            WorkSpace,
                            tools,
                            &msg_val);
}

/* BFA - Tear-Off Menu/Panel: tear-offs need their own region type. The type in
 * popup_block_create is shared and reset by every new popup, which would drop this listener,
 * and it could also give tear-offs the centered-popup listener by accident. */
static ARegionType *tear_off_region_type_get()
{
  static ARegionType type;
  if (type.draw == nullptr) {
    memset(&type, 0, sizeof(ARegionType));
    type.draw = block_region_draw;
    type.layout = block_region_refresh;
    type.regionid = RGN_TYPE_TEMPORARY;
    type.listener = tear_off_region_window_listener;
    type.message_subscribe = tear_off_region_message_subscribe;
  }
  return &type;
}

static void popup_block_clip(wmWindow *window, Block *block)
{
  const float xmin_orig = block->rect.xmin;
  const int margin = UI_SCREEN_MARGIN;

  if (block->flag & BLOCK_NO_WIN_CLIP) {
    return;
  }

  const int2 win_size = WM_window_native_pixel_size(window);

  /* shift to left if outside of view */
  if (block->rect.xmax > win_size[0] - margin) {
    const float xofs = win_size[0] - margin - block->rect.xmax;
    block->rect.xmin += xofs;
    block->rect.xmax += xofs;
  }
  /* shift menus to right if outside of view */
  if (block->rect.xmin < margin) {
    const float xofs = (margin - block->rect.xmin);
    block->rect.xmin += xofs;
    block->rect.xmax += xofs;
  }

  block->rect.ymin = std::max<float>(block->rect.ymin, margin);
  block->rect.ymax = std::min<float>(block->rect.ymax, win_size[1] - UI_POPUP_MENU_TOP);

  /* ensure menu items draw inside left/right boundary */
  const float xofs = block->rect.xmin - xmin_orig;
  for (Button &bt : block->buttons()) {
    bt.rect.xmin += xofs;
    bt.rect.xmax += xofs;
  }
}

void popup_block_scrolltest(Block *block)
{
  block->flag &= ~(BLOCK_CLIPBOTTOM | BLOCK_CLIPTOP);

  for (Button &bt : block->buttons()) {
    bt.flag &= ~UI_SCROLLED;
  }

  if (block->buttons_ptrs.size() < 2) {
    return;
  }
  if (block->handle->scrolloffset != block->handle->scrollmin) {
    block->flag |= BLOCK_CLIPTOP;
  }
  if (block->handle->scrolloffset != block->handle->scrollmax) {
    block->flag |= BLOCK_CLIPBOTTOM;
  }

  /* BFA - Tear-Off Menu/Panel: content ends at the bottom of a sticky header, which never
   * hides. */
  const float scroll_top = block_scroll_top(block);
  for (Button &bt : block->buttons()) {
    if (bt.tear_off_header) {
      continue;
    }
    /* Tag buttons that are outside boundary */
    if (bt.rect.ymax < block->rect.ymin) {
      bt.flag |= UI_SCROLLED;
    }
    if (bt.rect.ymin > scroll_top) {
      bt.flag |= UI_SCROLLED;
    }
    /* Tag buttons overlapping arrows, if we have them */
    if (block->flag & BLOCK_CLIPBOTTOM) {
      if (bt.rect.ymax < block->rect.ymin + UI_MENU_SCROLL_MOUSE / block->aspect) {
        bt.flag |= UI_SCROLLED;
      }
    }
    if (block->flag & BLOCK_CLIPTOP) {
      if (bt.rect.ymin > scroll_top - UI_MENU_SCROLL_MOUSE / block->aspect) {
        bt.flag |= UI_SCROLLED;
      }
    }
  }
}

static void popup_block_remove(bContext *C, PopupBlockHandle *handle)
{
  wmWindow *ctx_win = CTX_wm_window(C);
  ScrArea *ctx_area = CTX_wm_area(C);
  ARegion *ctx_region = CTX_wm_region(C);

  wmWindowManager *wm = CTX_wm_manager(C);
  wmWindow *win = ctx_win;
  bScreen *screen = CTX_wm_screen(C);

  /* There may actually be a different window active than the one showing the popup, so lookup real
   * one. */
  if (BLI_findindex(&screen->regionbase, handle->region) == -1) {
    for (wmWindow &win_iter : wm->windows) {
      screen = WM_window_get_active_screen(&win_iter);
      if (BLI_findindex(&screen->regionbase, handle->region) != -1) {
        win = &win_iter;
        break;
      }
    }
  }

  BLI_assert(win && screen);

  CTX_wm_window_set(C, win);
  region_temp_remove(C, screen, handle->region);

  /* Reset context (area and region were null'ed when changing context window). */
  CTX_wm_window_set(C, ctx_win);
  CTX_wm_area_set(C, ctx_area);
  CTX_wm_region_set(C, ctx_region);

  /* reset to region cursor (only if there's not another menu open) */
  if (screen->regionbase.is_empty()) {
    win->tag_cursor_refresh = true;
  }

  if (handle->scrolltimer) {
    WM_event_timer_remove(wm, win, handle->scrolltimer);
  }
  /* BFA - Tear-Off Menu/Panel */
  if (handle->tear_off_pin_fade_timer) {
    WM_event_timer_remove(wm, win, handle->tear_off_pin_fade_timer);
    handle->tear_off_pin_fade_timer = nullptr;
  }
  if (handle->tear_off_raise_timer) {
    WM_event_timer_remove(wm, win, handle->tear_off_raise_timer);
    handle->tear_off_raise_timer = nullptr;
  }
  if (handle->tear_off_row_fade_timer) {
    WM_event_timer_remove(wm, win, handle->tear_off_row_fade_timer);
    handle->tear_off_row_fade_timer = nullptr;
  }
  if (handle->keep_open_timer) {
    WM_event_timer_remove(wm, win, handle->keep_open_timer);
  }
  if (handle->mmb_panning) {
    WM_cursor_set(win, WM_CURSOR_DEFAULT);
    WM_cursor_grab_disable(win, nullptr);
  }
  /* BFA - Tear-Off Menu/Panel: a free through Reload Scripts or the preference switch must not
   * leave the grip cursor. */
  if (handle->tear_off_hover_zone || handle->tear_off_drag_zone) {
    WM_cursor_set(win, WM_CURSOR_DEFAULT);
    win->tag_cursor_refresh = true;
  }
}

void layout_panel_popup_scroll_apply(Panel *panel, const float dy)
{
  if (!panel || dy == 0.0f) {
    return;
  }
  for (LayoutPanelBody &body : panel->runtime->layout_panels.bodies) {
    body.start_y += dy;
    body.end_y += dy;
  }
  for (LayoutPanelHeader &header : panel->runtime->layout_panels.headers) {
    header.start_y += dy;
    header.end_y += dy;
  }
}

/**
 * Persistent storage of open-close-state of layout panels in popups.
 *
 * Usually this state is stored in each region's panels, however since these regions are
 * temporally allocated this state is lost when the popup is closed and the region is freed.
 * See #152631.
 */
struct PopupLayoutPanelStates {
  /** #PanelType::idname or #OperatorType::idname. */
  std::string idname;
  ListBaseT<LayoutPanelState> states = {};

  PopupLayoutPanelStates(StringRef idname) : idname{idname} {}

  ~PopupLayoutPanelStates()
  {
    for (LayoutPanelState &state : states.items_mutable()) {
      BLI_remlink(&states, &state);
      MEM_delete(state.idname);
      MEM_delete(&state);
    }
  }
};

struct PopupLayoutPanelStatesIDNameGetter {
  StringRef operator()(const std::unique_ptr<PopupLayoutPanelStates> &value) const
  {
    return StringRef(value->idname);
  }
};

ListBaseT<LayoutPanelState> &popup_persistent_layout_panel_states(StringRef idname)
{
  static CustomIDVectorSet<std::unique_ptr<PopupLayoutPanelStates>,
                           PopupLayoutPanelStatesIDNameGetter>
      popup_states;
  if (!popup_states.contains_as(idname)) {
    popup_states.add_new(std::make_unique<PopupLayoutPanelStates>(idname));
  }
  return popup_states.lookup_key_as(idname)->states;
}

void popup_dummy_panel_set(ARegion *region, Block *block, StringRef idname)
{
  Panel *&panel = region->runtime->popup_block_panel;
  if (!panel) {
    /* Dummy popup panel type. */
    static PanelType panel_type = []() {
      PanelType type{};
      type.flag = PANEL_TYPE_NO_HEADER;
      return type;
    }();
    panel = BKE_panel_new(&panel_type);
  }
  panel->runtime->layout_panels.clear();
  panel->runtime->layout_panel_states_storage = &popup_persistent_layout_panel_states(idname);
  block->panel = panel;
  panel->runtime->block = block;
}

/* BFA - Tear-Off Menu/Panel: natural height, and the least that keeps the header and one whole row
 * usable. Before any scroll offset, so the top button is the top of the header. */
static float tear_off_height_min(const Block *block, float *r_natural)
{
  float header_ymin = FLT_MAX, ymin = FLT_MAX, ymax = -FLT_MAX;
  for (const Button &bt : block->buttons()) {
    ymin = std::min(ymin, bt.rect.ymin);
    ymax = std::max(ymax, bt.rect.ymax);
    if (bt.tear_off_header) {
      header_ymin = std::min(header_ymin, bt.rect.ymin);
    }
  }
  const float bounds = block->bounds / block->aspect;
  *r_natural = ymax - ymin + 2.0f * bounds;
  if (header_ymin == FLT_MAX) {
    return 0.0f;
  }
  return std::min(*r_natural,
                  ymax - header_ymin + bounds + UI_UNIT_Y + 2.0f * UI_MENU_SCROLL_MOUSE);
}

/* BFA - Tear-Off Menu/Panel: a menu's rows reach its edge, and the bar must not cover their arrows
 * and shortcuts. Panels have their margin. The room is always there, so a menu keeps its width
 * when it starts to overflow and the bar appears inside it: while it fits, the rows fill that
 * room. */
static void tear_off_menu_gutter_add(wmWindow *window, Block *block, const bool overflows)
{
  if (block->flag & BLOCK_POPOVER) {
    return;
  }
  const float gutter = V2D_SCROLL_WIDTH + 2.0f * UI_SCALE_FAC;
  float rows_xmax = -FLT_MAX;
  for (const Button &bt : block->buttons()) {
    if (!bt.tear_off_header) {
      rows_xmax = std::max(rows_xmax, bt.rect.xmax);
    }
  }
  block->rect.xmax += gutter;
  /* #block_tear_off_align_header already ran, so the icons and line must follow the edge. */
  for (Button &bt : block->buttons()) {
    if (bt.tear_off_header && bt.optype) {
      BLI_rctf_translate(&bt.rect, gutter, 0.0f);
    }
    else if (bt.tear_off_header && bt.type == ButtonType::SeprLine) {
      bt.rect.xmax += gutter;
    }
    /* Only the last column, in a menu with several. */
    else if (!bt.tear_off_header && !overflows && bt.rect.xmax >= rows_xmax - 1.0f) {
      bt.rect.xmax += gutter;
    }
  }
  popup_block_clip(window, block);
}

/* BFA - Tear-Off Menu/Panel: a pin can park 30 px above the window bottom, and the clip only
 * trims, so expanding there would leave a block shorter than its header. Grow upward instead. The
 * pin sync after this records the new position. */
static void tear_off_height_apply(wmWindow *window, const PopupBlockHandle *handle, Block *block)
{
  float natural;
  const float min_h = tear_off_height_min(block, &natural);
  const float lack = min_h - BLI_rctf_size_y(&block->rect);
  if (lack > 0.0f) {
    const float top_limit = WM_window_native_pixel_size(window)[1] - UI_POPUP_MENU_TOP;
    const float lift = std::min(lack, std::max(top_limit - block->rect.ymax, 0.0f));
    block_translate(block, 0.0f, lift);
    block->rect.ymin -= lift;
  }
  /* This only ever raises the bottom, so the top stays at the pin. Content shorter than the crop
   * doesn't reach it. */
  if (handle->tear_off_user_height > 0.0f) {
    const float crop = std::max(handle->tear_off_user_height * UI_SCALE_FAC, min_h);
    block->rect.ymin = std::max(block->rect.ymin, block->rect.ymax - crop);
  }
  /* Comparing heights also catches a block trimmed at the top, whose buttons only move down later,
   * in #tear_off_header_scroll_prepare. */
  tear_off_menu_gutter_add(window, block, natural > BLI_rctf_size_y(&block->rect) + 0.5f);
}

/* BFA - Tear-Off Menu/Panel: a panel torn off a region has the header of a region's panel: the row
 * centered in #PNL_HEADER, and the close icon as far from the edge as a panel's grip, see
 * #panel_draw_aligned_widgets. The block's margin would otherwise push the row in on all sides.
 * Only these buttons move, so the scroll range, which doesn't count them, stays the same. */
static void tear_off_panel_header_align(Block *block, const float bounds)
{
  if (!block_has_tear_off_panel_colors(block)) {
    return;
  }
  /* At some scales this is a tie, which the aspect's float noise would break differently from one
   * layout to the next, moving the row by a pixel. */
  const float up = std::round(bounds - (PNL_HEADER - UI_UNIT_Y) * 0.5f / block->aspect - 0.01f);
  const float right = std::round(bounds - 0.2f * UI_UNIT_X / block->aspect);
  /* The title is the last label. What's before it goes left with it, and the rest goes right. */
  int title_index = -1;
  int index = 0;
  for (const Button &bt : block->buttons()) {
    if (bt.tear_off_header && bt.type == ButtonType::Label) {
      title_index = index;
    }
    index++;
  }
  index = 0;
  for (Button &bt : block->buttons()) {
    if (bt.tear_off_header) {
      bt.rect.ymin += up;
      bt.rect.ymax += up;
      if (index == title_index) {
        /* Only its start, as the room freed on its right belongs to it. */
        bt.rect.xmin -= bounds;
      }
      else {
        BLI_rctf_translate(&bt.rect, index < title_index ? -bounds : right, 0.0f);
      }
    }
    index++;
  }
}

/* BFA - Tear-Off Menu/Panel: the header icons are square, which shows when a highlight lights
 * up. They're in an aligned row, and #widget_roundbox_set stitches a button to its left neighbor by
 * making it a pixel wider, which also takes the glyph off center. These have no shared edge to
 * hide, so no alignment. Whole pixels too, because layout leaves them on fractions, and rounding
 * each edge alone can do the same. */
static void tear_off_header_icons_snap(Block *block)
{
  for (Button &bt : block->buttons()) {
    if (bt.tear_off_header &&
        (ELEM(bt.icon, TEAR_OFF_COLLAPSE_ICON, ICON_PANEL_CLOSE) || but_is_tear_off_mode_toggle(bt)))
    {
      /* Centered too, as in a menu they'd line up with the icons of its rows, off center here. */
      bt.drawflag &= ~(BUT_ALIGN_ALL | BUT_ICON_LEFT);
      const float size = std::round(BLI_rctf_size_y(&bt.rect));
      bt.rect.xmin = std::round(bt.rect.xmin);
      bt.rect.ymin = std::round(bt.rect.ymin);
      bt.rect.xmax = bt.rect.xmin + size;
      bt.rect.ymax = bt.rect.ymin + size;
    }
  }
}

/* BFA - Tear-Off Menu/Panel: the header stays, so the content scrolls below it. If the window
 * trimmed the top of the block, move everything down, or the header would stay cut off. */
static void tear_off_header_scroll_prepare(Block *block, const float bounds)
{
  float ymin = FLT_MAX, ymax = -FLT_MAX;
  for (const Button &bt : block->buttons()) {
    if (bt.tear_off_header) {
      ymin = std::min(ymin, bt.rect.ymin);
      ymax = std::max(ymax, bt.rect.ymax);
    }
  }
  if (ymin == FLT_MAX) {
    return;
  }
  const float excess = std::max(ymax + bounds - block->rect.ymax, 0.0f);
  for (Button &bt : block->buttons()) {
    bt.rect.ymin -= excess;
    bt.rect.ymax -= excess;
  }
  /* Above 0 even in a window too small for the header, because 0 means there is none. */
  block->tear_off_header_ymin = std::max(ymin - excess, 1.0f);
  tear_off_panel_header_align(block, bounds);
  tear_off_header_icons_snap(block);
}

Block *popup_block_refresh(bContext *C, PopupBlockHandle *handle, ARegion *butregion, Button *but)
{
  const int margin = UI_POPUP_MARGIN;
  wmWindow *window = CTX_wm_window(C);
  ARegion *region = handle->region;

  const BlockCreateFunc create_func = handle->popup_create_vars.create_func;
  const BlockHandleCreateFunc handle_create_func = handle->popup_create_vars.handle_create_func;
  void *arg = handle->popup_create_vars.arg;

  Block *block_old = region->runtime->uiblocks.first();

  handle->refresh = (block_old != nullptr);

  BLI_assert(!handle->refresh || handle->can_refresh);

#ifndef NDEBUG
  wmEvent *event_back = window->runtime->eventstate;
  wmEvent *event_last_back = window->runtime->event_last_handled;
#endif

  /* create ui block */
  Block *block;
  if (create_func) {
    block = create_func(C, region, arg);
  }
  else {
    block = handle_create_func(C, handle, arg);
  }

  /* Don't create accelerator keys if the parent menu does not have them. */
  if (but && but->block->flag & BLOCK_NO_ACCELERATOR_KEYS) {
    block->flag |= BLOCK_NO_ACCELERATOR_KEYS;
  }
  /* BFA - Tear-Off Menu/Panel: propagate no-accelerator to sub-menus of tear-off menus. */
  if (but && but->block->handle && but->block->handle->is_tear_off) {
    block->flag |= BLOCK_NO_ACCELERATOR_KEYS;
  }
  /* BFA - Tear-Off Menu/Panel: preserve no-accelerator state across refreshes. */
  if (block_old && (block_old->flag & BLOCK_NO_ACCELERATOR_KEYS)) {
    block->flag |= BLOCK_NO_ACCELERATOR_KEYS;
  }

  /* callbacks _must_ leave this for us, otherwise we can't call block_update_from_old */
  BLI_assert(!block->endblock);

  /* Ensure we don't use mouse coords here.
   *
   * NOTE(@ideasman42): Important because failing to do will cause glitches refreshing the popup.
   *
   * - Many popups use #wmEvent::xy to position them.
   * - Refreshing a pop-up must only ever change it's contents. Consider that refreshing
   *   might be used to show a menu item as grayed out, or change a text label,
   *   we *never* want the popup to move based on the cursor location while refreshing.
   * - The location of the cursor at the time of creation is stored in:
   *   `handle->popup_create_vars.event_xy` which must be used instead.
   *
   * Since it's difficult to control logic which is called indirectly here,
   * clear the `eventstate` entirely to ensure it's never used when refreshing a popup. */
#ifndef NDEBUG
  window->runtime->eventstate = nullptr;
#endif

  if (block->handle) {
    memcpy(block->handle, handle, sizeof(PopupBlockHandle));
    MEM_delete(handle);
    handle = block->handle;
  }
  else {
    block->handle = handle;
  }

  region->regiondata = handle;

  /* set BLOCK_NUMSELECT before block_end() so we get alphanumeric keys assigned */
  if (but == nullptr) {
    block->flag |= BLOCK_POPUP;
  }

  block->flag |= BLOCK_LOOP;
  /* BFA - Tear-Off Menu/Panel: labels and checkboxes as in a panel, to go with its color. */
  block_theme_style_set(block,
                        block_is_tear_off_panel(block) ? BLOCK_THEME_STYLE_REGULAR :
                                                         BLOCK_THEME_STYLE_POPUP);

  /* defer this until blocks are translated (below) */
  block->oldblock = nullptr;

  if (!block->endblock) {
    block_end_ex(C,
                 CTX_data_main(C),
                 window,
                 CTX_data_scene(C),
                 region,
                 CTX_data_depsgraph_pointer(C),
                 block,
                 handle->popup_create_vars.event_xy,
                 handle->popup_create_vars.event_xy);
  }

  /* BFA - Tear-Off Menu/Panel: panel blocks get their view bounds from #panels_end, which
   * doesn't run for popup regions, leaving views without bounds so hit-tests for scrolling,
   * selection and drops can't find them. Compute them here for tear-offs. */
  if (handle->is_tear_off) {
    block_views_end(region, block);
  }

  /* if this is being created from a button */
  if (but) {
    block->aspect = but->block->aspect;
    popup_block_position(window, butregion, but, block);
    handle->direction = block->direction;
  }
  else {
    /* Keep a list of these, needed for pull-down menus. */
    SafetyRect *saferct = MEM_new<SafetyRect>(__func__);
    saferct->safety = block->safety;
    BLI_addhead(&block->saferct, saferct);
  }

  if (block->flag & BLOCK_PIE_MENU) {
    const int win_width = UI_SCREEN_MARGIN;

    const int2 win_size = WM_window_native_pixel_size(window);

    copy_v2_v2(block->pie_data->pie_center_init, block->pie_data->pie_center_spawned);

    /* only try translation if area is large enough */
    int x_offset = 0;
    if (BLI_rctf_size_x(&block->rect) < win_size[0] - (2.0f * win_width)) {
      if (block->rect.xmin < win_width) {
        x_offset += win_width - block->rect.xmin;
      }
      if (block->rect.xmax > win_size[0] - win_width) {
        x_offset += win_size[0] - win_width - block->rect.xmax;
      }
    }

    int y_offset = 0;
    if (BLI_rctf_size_y(&block->rect) < win_size[1] - (2.0f * win_width)) {
      if (block->rect.ymin < win_width) {
        y_offset += win_width - block->rect.ymin;
      }
      if (block->rect.ymax > win_size[1] - win_width) {
        y_offset += win_size[1] - win_width - block->rect.ymax;
      }
    }
    /* if we are offsetting set up initial data for timeout functionality */

    if ((x_offset != 0) || (y_offset != 0)) {
      block->pie_data->pie_center_spawned[0] += x_offset;
      block->pie_data->pie_center_spawned[1] += y_offset;

      block_translate(block, x_offset, y_offset);

      if (U.pie_initial_timeout > 0) {
        block->pie_data->flags |= PIE_INITIAL_DIRECTION;
      }
    }

    region->winrct.xmin = 0;
    region->winrct.xmax = win_size[0];
    region->winrct.ymin = 0;
    region->winrct.ymax = win_size[1];

    block_calc_pie_segment(block, block->pie_data->pie_center_init);

    /* lastly set the buttons at the center of the pie menu, ready for animation */
    if (U.pie_animation_timeout > 0) {
      for (Button &but_iter : block->buttons()) {
        if (but_iter.pie_dir != UI_RADIAL_NONE) {
          BLI_rctf_recenter(&but_iter.rect, UNPACK2(block->pie_data->pie_center_spawned));
        }
      }
    }
  }
  else {
    /* Add an offset to draw the popover arrow. */
    if ((block->flag & BLOCK_POPOVER) && ELEM(block->direction, UI_DIR_UP, UI_DIR_DOWN)) {
      /* Keep sync with 'ui_draw_popover_back_impl'. */
      const float unit_size = U.widget_unit / block->aspect;
      const float unit_half = unit_size * (block->direction == UI_DIR_DOWN ? 0.5 : -0.5);

      block_translate(block, 0, -unit_half);
    }

    /* BFA - Tear-Off Menu/Panel: close button is now added through the layout system
     * in menutype_draw / paneltype_draw_impl, which gives proper sizing. */

    /* clip block with window boundary */
    popup_block_clip(window, block);

    /* Avoid menu moving down and losing cursor focus by keeping it at the same height when the
     * popup is displaced down by at least one window unit. */
    /* BFA - Tear-Off Menu/Panel: the pin anchor below places a tear-off, and restoring the old
     * ymin would stop a crop ever growing again. */
    if (handle->refresh && !handle->is_tear_off &&
        (handle->prev_block_rect.ymax - block->rect.ymax) > 1.0f)
    {
      if (block->bounds_type != BLOCK_BOUNDS_POPUP_CENTER) {
        const float offset = handle->prev_block_rect.ymax - block->rect.ymax;
        block_translate(block, 0, offset);
        block->rect.ymin = handle->prev_block_rect.ymin;
      }
    }

    /* BFA - Tear-Off Menu/Panel: when expanding from collapsed (or refreshing an expanded
     * tear-off), reposition the block to where the pin widget was, instead of the original
     * source button. On initial creation the pin position is not yet set, so skip. */
    if (handle->is_tear_off && !handle->tear_off_collapsed && handle->refresh) {
      /* block->rect is in window coordinates. Translate so the panel's top-left corner
       * (block->rect.xmin, block->rect.ymax) aligns with the stored pin position. */
      const float dx = handle->tear_off_pin_xy[0] - block->rect.xmin;
      /* BFA - Tear-Off Menu/Panel: a pin can be above where #popup_block_clip stops the top, at
       * any UI scale above 1 or after the window shrinks. Moved there, the clip would trim a block
       * that fits, and the lost pixels would become a scroll range, arrows and a menu's gutter. */
      const float pin_y = std::min<float>(handle->tear_off_pin_xy[1],
                                          WM_window_native_pixel_size(window)[1] -
                                              UI_POPUP_MENU_TOP);
      const float dy = pin_y - block->rect.ymax;
      if (dx != 0.0f || dy != 0.0f) {
        block_translate(block, dx, dy);
        /* Re-clip after repositioning so the panel stays within window bounds.
         * This handles the case where the expanded panel is wider than the pin widget
         * and would extend past the right window edge — `popup_block_clip` nudges it left. */
        popup_block_clip(window, block);
      }
      tear_off_height_apply(window, handle, block);
      /* Sync pin position to the clipped block position so subsequent window resize
       * refreshes use the corrected position rather than the stale pre-clip pin. */
      handle->tear_off_pin_xy[0] = int(block->rect.xmin);
      handle->tear_off_pin_xy[1] = int(block->rect.ymax);
      handle->popup_create_vars.event_xy[0] = handle->tear_off_pin_xy[0];
      handle->popup_create_vars.event_xy[1] = handle->tear_off_pin_xy[1];
    }

    /* BFA - Tear-Off Menu/Panel: a collapsed pin is as wide as the open block. Its rows aren't
     * drawn, so whether they overflow doesn't matter. */
    if (handle->is_tear_off && handle->tear_off_collapsed) {
      tear_off_menu_gutter_add(window, block, false);
    }

    handle->prev_block_rect = block->rect;

    /* the block and buttons were positioned in window space as in 2.4x, now
     * these menu blocks are regions so we bring it back to region space.
     * additionally we add some padding for the menu shadow or rounded menus */
    region->winrct.xmin = block->rect.xmin - margin;
    region->winrct.xmax = block->rect.xmax + margin;
    region->winrct.ymin = block->rect.ymin - margin;
    region->winrct.ymax = block->rect.ymax + UI_POPUP_MENU_TOP;

    /* BFA - Tear-Off Menu/Panel: a collapsed tear-off draws a small pin widget that can be
     * dragged anywhere in the window. Cover the whole window so the region scissor never
     * clips it (same approach as pie menus). This also makes region-local coordinates equal
     * window coordinates, which `tear_off_pin_xy` relies on. */
    if (handle->is_tear_off && handle->tear_off_collapsed) {
      const int2 win_size = WM_window_native_pixel_size(window);
      region->winrct.xmin = 0;
      region->winrct.ymin = 0;
      region->winrct.xmax = win_size[0];
      region->winrct.ymax = win_size[1];
    }

    block_translate(block, -region->winrct.xmin, -region->winrct.ymin);
    if (handle->is_tear_off) {
      tear_off_header_scroll_prepare(block, block->bounds / block->aspect);
    }
    /* Popups can change size, fix scroll offset if a panel was closed. */
    float ymin = FLT_MAX;
    float ymax = -FLT_MAX;
    for (const Button &bt : block->buttons()) {
      /* BFA - Tear-Off Menu/Panel: the sticky header isn't part of what scrolls. */
      if (bt.tear_off_header) {
        continue;
      }
      ymin = min_ff(ymin, bt.rect.ymin);
      ymax = max_ff(ymax, bt.rect.ymax);
    }
    const float bounds = block->bounds / block->aspect;

    handle->scrollmin = std::round(std::min(block->rect.ymax - (ymax + bounds), 0.0f));
    handle->scrollmax = std::round(std::max(block->rect.ymin - (ymin - bounds), 0.0f));
    /* BFA - Tear-Off Menu/Panel: a collapsed block has no crop or pin position yet, so its range
     * says nothing about the scroll position it will return to. */
    if (!(handle->is_tear_off && handle->tear_off_collapsed)) {
      handle->scrolloffset = std::clamp(
          handle->scrolloffset, handle->scrollmin, handle->scrollmax);
    }

    /* apply scroll offset */
    if (handle->scrolloffset != 0.0f) {
      for (Button &bt : block->buttons()) {
        /* BFA - Tear-Off Menu/Panel: the sticky header stays put. */
        if (bt.tear_off_header) {
          continue;
        }
        bt.rect.ymin += handle->scrolloffset;
        bt.rect.ymax += handle->scrolloffset;
      }
    }
    /* Layout panels are relative to `block->rect.ymax`. Rather than a
     * scroll, this is a offset applied due to the overflow at the top. */
    layout_panel_popup_scroll_apply(block->panel, -handle->scrollmin - bounds);
  }
  /* Apply popup scroll offset to layout panels. */
  layout_panel_popup_scroll_apply(block->panel, handle->scrolloffset);

  if (block_old) {
    block->oldblock = block_old;
    block_update_from_old(C, block);
    /* BFA - Tear-Off Menu/Panel: preserve tear-off state across refreshes. */
    if (block_old->flag & BLOCK_KEEP_OPEN) {
      block->flag |= BLOCK_KEEP_OPEN;
    }
    if (block_old->flag & BLOCK_TEAR_OFF) {
      block->flag |= BLOCK_TEAR_OFF;
    }
    if (block_old->flag & BLOCK_NO_ACCELERATOR_KEYS) {
      block->flag |= BLOCK_NO_ACCELERATOR_KEYS;
    }
    blocklist_free_inactive(C, region);
  }

  /* BFA - Tear-Off Menu/Panel: a stored pin gets its width from this layout, and a pin's width
   * comes from the block. */
  if (handle->is_tear_off && handle->tear_off_collapsed) {
    tear_off_clamp_to_window(window, handle, block, region);
  }

  /* checks which buttons are visible, sets flags to prevent draw (do after region init) */
  popup_block_scrolltest(block);

  /* Adds sub-window. */
  ED_region_floating_init(region);

  /* Get `winmat` now that we actually have the sub-window. */
  wmGetProjectionMatrix(block->winmat, &region->winrct);

  /* notify change and redraw */
  ED_region_tag_redraw(region);

  ED_region_update_rect(region);

#ifndef NDEBUG
  window->runtime->eventstate = event_back;
  window->runtime->event_last_handled = event_last_back;
#endif

  return block;
}

PopupBlockHandle *popup_block_create(bContext *C,
                                     ARegion *butregion,
                                     Button *but,
                                     BlockCreateFunc create_func,
                                     BlockHandleCreateFunc handle_create_func,
                                     void *arg,
                                     FreeArgFunc arg_free,
                                     const bool can_refresh,
                                     const bool is_tear_off, // BFA - Tear-Off Menu/Panel
                                     /* BFA - Tear-Off Menu/Panel */
                                     const TearOffInit &tear_off_init)
{
  wmWindow *window = CTX_wm_window(C);

  /* Needed for the splash popup which may be called before the DPI is set, see #161001. */
  if (window->runtime && window->runtime->ghostwin) {
    WM_window_dpi_set_userdef(window);
  }

  Button *activebut = context_active_but_get(C);

  /* disable tooltips from buttons below */
  if (activebut) {
    button_tooltip_timer_remove(C, activebut);
  }
  /* standard cursor by default */
  WM_cursor_set(window, WM_CURSOR_DEFAULT);

  /* create handle */
  PopupBlockHandle *handle = MEM_new<PopupBlockHandle>(__func__);

  /* store context for operator */
  handle->ctx_area = CTX_wm_area(C);
  handle->ctx_region = CTX_wm_region(C);
  handle->ctx_region_popup = CTX_wm_region_popup(C);
  handle->can_refresh = can_refresh;
  /* BFA - Tear-Off Menu/Panel: known before the first layout, so it never draws the regular
   * row and the pin position comes from the real block. A tear-off outlives the popup it
   * came from, so it must not keep that popup as its context (#151170 is about short-lived
   * context menus): its X and pin would act on the parent. */
  handle->is_tear_off = is_tear_off;
  if (is_tear_off) {
    handle->ctx_region_popup = nullptr;
    handle->tear_off_ctx_region_type = handle->ctx_region ? handle->ctx_region->regiontype : -1;
    handle->tear_off_scale_fac = UI_SCALE_FAC;
    handle->tear_off_from_region = tear_off_init.from_region;
    handle->tear_off_properties_tab = tear_off_init.properties_tab;
    /* Known before the first layout, so the popup is placed with its real width and Python never
     * measures the source region. */
    handle->tear_off_width = tear_off_init.width;
    handle->tear_off_width_default = tear_off_init.width;
    handle->tear_off_width_chrome = tear_off_init.width_chrome;
  }

  /* store vars to refresh popup (RGN_REFRESH_UI) */
  handle->popup_create_vars.create_func = create_func;
  handle->popup_create_vars.handle_create_func = handle_create_func;
  handle->popup_create_vars.arg = arg;
  handle->popup_create_vars.arg_free = arg_free;
  handle->popup_create_vars.but = but;
  handle->popup_create_vars.butregion = but ? butregion : nullptr;
  copy_v2_v2_int(handle->popup_create_vars.event_xy, window->runtime->eventstate->xy);

  /* create area region */
  ARegion *region = region_temp_add(CTX_wm_screen(C));
  handle->region = region;

  static ARegionType type;
  memset(&type, 0, sizeof(ARegionType));
  type.draw = block_region_draw;
  type.layout = block_region_refresh;
  type.regionid = RGN_TYPE_TEMPORARY;
  region->runtime->type = &type;
  if (is_tear_off) { /* BFA - Tear-Off Menu/Panel */
    region->runtime->type = tear_off_region_type_get();
  }

  region_handlers_add(&region->runtime->handlers);
  if (is_tear_off) { /* BFA - Tear-Off Menu/Panel: for wm_dropbox_active (drag feedback). */
    WM_event_add_dropbox_handler(
        &region->runtime->handlers,
        WM_dropboxmap_find("User Interface", SPACE_EMPTY, RGN_TYPE_WINDOW));
  }

  /* Note that this will be set in the code-path that typically calls refreshing
   * (that loops over #Screen::regionbase and refreshes regions tagged with #RGN_REFRESH_UI).
   * Whereas this only runs on initial creation.
   * Set the region here so drawing logic can rely on it being set.
   * Note that restoring the previous value may not be needed, it just avoids potential
   * problems caused by popups manipulating the context which created them.
   *
   * The check for `can_refresh` exists because the context when refreshing sets the "region_popup"
   * so failing to do so here would cause callbacks draw function to have a different context
   * the first time it's called. Setting this in every context causes button context menus to
   * fail because setting the "region_popup" causes poll functions to reference the popup region
   * instead of the region where the button was created, see #121728.
   *
   * NOTE(@ideasman42): the logic for which popups run with their region set to
   * #bContext::wm::region_popup could be adjusted, making this context member depend on
   * the ability to refresh seems somewhat arbitrary although it does make *some* sense
   * because accessing the region later (to tag for refreshing for example)
   * only makes sense if that region supports refreshing. */
  ARegion *region_popup_prev = nullptr;
  if (can_refresh) {
    region_popup_prev = CTX_wm_region_popup(C);
    CTX_wm_region_popup_set(C, region);
  }

  Block *block;
  {
    /* BFA - Tear-Off Menu/Panel: a tear-off restored from a file can open while the Properties
     * editor is on another tab. */
    TearOffPropertiesTabScope tab_scope(C, handle);
    block = popup_block_refresh(C, handle, butregion, but);
  }
  handle = block->handle;

  /* Wait with tooltips until the mouse is moved, button handling will re-enable them on the first
   * actual mouse move. */
  block->tooltipdisabled = true;

  if (can_refresh) {
    CTX_wm_region_popup_set(C, region_popup_prev);
  }

  /* keep centered on window resizing */
  if (block->bounds_type == BLOCK_BOUNDS_POPUP_CENTER) {
    type.listener = block_region_popup_window_listener;
  }

  return handle;
}

/* BFA - Tear-Off Menu/Panel: a tear-off outlives the area and region it stored at creation, so
 * they can dangle after an area close, a maximize restore or a layout delete. */
void tear_off_context_ensure(bContext *C, PopupBlockHandle *handle)
{
  if (!handle->is_tear_off || handle->tear_off_spacetype == 0) {
    return;
  }
  const wmWindow *win = CTX_wm_window(C);
  const bScreen *screen = CTX_wm_screen(C);
  if (!win || !screen) {
    return;
  }
  /* A tear-off hidden on another workspace keeps its real area for when it returns. */
  if (handle->tear_off_workspace && CTX_wm_workspace(C) != handle->tear_off_workspace) {
    return;
  }

  ScrArea *area_valid = nullptr;
  ED_screen_areas_iter (win, screen, area) {
    if (area == handle->ctx_area && area->spacetype == handle->tear_off_spacetype) {
      area_valid = area;
      break;
    }
  }
  if (area_valid && handle->ctx_region &&
      BLI_findindex(&area_valid->regionbase, handle->ctx_region) != -1)
  {
    return;
  }
  if (!area_valid) {
    ED_screen_areas_iter (win, screen, area) {
      if (area->spacetype == handle->tear_off_spacetype) {
        area_valid = area;
        break;
      }
    }
  }
  handle->ctx_area = area_valid;
  handle->ctx_region = area_valid ?
                           BKE_area_find_region_type(area_valid,
                                                     handle->tear_off_ctx_region_type) :
                           nullptr;
}

TearOffPropertiesTabScope::TearOffPropertiesTabScope(bContext *C, PopupBlockHandle *handle)
{
  if (handle == nullptr || !handle->is_tear_off || handle->tear_off_properties_tab < 0 ||
      !tear_off_is_visible(C, handle))
  {
    return;
  }
  /* The area stored at creation may be gone. */
  tear_off_context_ensure(C, handle);
  ScrArea *area = handle->ctx_area;
  if (area == nullptr || area->spacetype != SPACE_PROPERTIES) {
    return;
  }
  SpaceProperties *sbuts = area->spacedata.first_as<SpaceProperties>();
  if (ED_buttons_tab_override_begin(C, sbuts, handle->tear_off_properties_tab, &tab_prev_)) {
    C_ = C;
    sbuts_ = sbuts;
    tab_ = handle->tear_off_properties_tab;
  }
}

TearOffPropertiesTabScope::~TearOffPropertiesTabScope()
{
  if (sbuts_) {
    ED_buttons_tab_override_end(C_, sbuts_, tab_, tab_prev_);
  }
}

bool tear_off_is_visible(const bContext *C, const PopupBlockHandle *handle)
{
  /* Only pinned tear-offs are subject to the domain/mode visibility rule. */
  if (!handle->is_tear_off || handle->tear_off_spacetype == 0) {
    return true;
  }

  /* BFA - Tear-Off Menu/Panel: pinned panels are scoped per workspace. Hide when
   * another workspace is active; the panel reappears when the user returns to the workspace it was
   * torn off in. */
  if (handle->tear_off_workspace && CTX_wm_workspace(C) != handle->tear_off_workspace) {
    return false;
  }

  /* Requirement 2: the originating editor domain must still exist in the active screen.
   * If another editor of the same domain exists, the panel stays visible. */
  const bScreen *screen = CTX_wm_screen(C);
  const wmWindow *win = CTX_wm_window(C);
  if (screen && win) {
    bool domain_found = false;
    /* BFA - Tear-Off Menu/Panel: include global areas. The top bar isn't in
     * `screen->areabase`, so its torn-off menus would hide immediately. */
    ED_screen_areas_iter (win, screen, area) {
      if (area->spacetype == handle->tear_off_spacetype) {
        domain_found = true;
        break;
      }
    }
    if (!domain_found) {
      return false;
    }
  }

  /* Requirement 1: the object mode must match the mode the panel was torn off in. */
  if (handle->tear_off_mode >= 0 && CTX_data_mode_enum(C) != handle->tear_off_mode) {
    return false;
  }

  return true;
}

/* BFA - Tear-Off Menu/Panel */
bool screen_has_blocking_popup(const bScreen *screen, const ARegion *ignore_region)
{
  for (const ARegion &region : screen->regionbase) {
    /* `ignore_region`: e.g. the tool-tip region, which takes no input. */
    if (region.regiontype != RGN_TYPE_TEMPORARY || &region == ignore_region) {
      continue;
    }
    bool is_tear_off = false;
    for (const Block &block : region.runtime->uiblocks) {
      is_tear_off = (block.flag & BLOCK_TEAR_OFF) != 0;
      break;
    }
    if (!is_tear_off) {
      return true;
    }
  }
  return false;
}

void popup_block_free(bContext *C, PopupBlockHandle *handle)
{
  bool is_submenu = false;

  /* If this popup is created from a popover which does NOT have keep-open flag set,
   * then close the popover too. We could extend this to other popup types too. */
  ARegion *region = handle->popup_create_vars.butregion;
  if (region != nullptr) {
    for (Block &block : region->runtime->uiblocks) {
      if (block.handle && (block.flag & BLOCK_POPOVER) && (block.flag & BLOCK_KEEP_OPEN) == 0) {
        PopupBlockHandle *menu = block.handle;
        menu->menuretval = RETURN_OK;
      }

      if (block_is_menu(&block)) {
        is_submenu = true;
      }
    }
  }

  /* Clear the status bar text that is set when opening a menu. */
  if (!is_submenu) {
    ED_workspace_status_text(C, nullptr);
  }

  if (handle->popup_create_vars.arg_free) {
    handle->popup_create_vars.arg_free(handle->popup_create_vars.arg);
  }

  if (handle->region->runtime->popup_block_panel) {
    BKE_panel_free(handle->region->runtime->popup_block_panel);
  }

  popup_block_remove(C, handle);

  MEM_delete(handle);

#ifdef WITH_INPUT_IME
  WM_window_IME_region_refresh(CTX_wm_window(C), CTX_wm_area(C), CTX_wm_region(C), false);
#endif
}

struct AlertData {
  AlertIcon icon;
  std::string title;
  std::string message;
  bool compact;
  bool okay_button;
  bool mouse_move_quit;
};

static void alert_ok_cb(bContext *C, void *arg1, void *arg2)
{
  AlertData *data = static_cast<AlertData *>(arg1);
  MEM_delete(data);
  Block *block = static_cast<Block *>(arg2);
  popup_menu_retval_set(block, RETURN_OK, true);
  wmWindow *win = CTX_wm_window(C);
  popup_block_close(C, win, block);
}

static void alert_ok(bContext * /*C*/, void *arg, int /*retval*/)
{
  AlertData *data = static_cast<AlertData *>(arg);
  MEM_delete(data);
}

static void alert_cancel(bContext * /*C*/, void *user_data)
{
  AlertData *data = static_cast<AlertData *>(user_data);
  MEM_delete(data);
}

static Block *alert_create(bContext *C, ARegion *region, void *user_data)
{
  AlertData *data = static_cast<AlertData *>(user_data);

  const uiStyle *style = style_get_dpi();
  const short icon_size = (data->compact ? 32 : 40) * UI_SCALE_FAC;
  const int max_width = int((data->compact ? 250.0f : 350.0f) * UI_SCALE_FAC);
  const int min_width = int(120.0f * UI_SCALE_FAC);

  Block *block = block_begin(C, region, __func__, EmbossType::Emboss);
  block_theme_style_set(block, BLOCK_THEME_STYLE_POPUP);
  block_flag_disable(block, BLOCK_LOOP);
  block_emboss_set(block, EmbossType::Emboss);
  popup_dummy_panel_set(region, block, data->title);

  block_flag_enable(block, BLOCK_KEEP_OPEN | BLOCK_NUMSELECT);
  if (data->mouse_move_quit) {
    block_flag_enable(block, BLOCK_MOVEMOUSE_QUIT);
  }

  const uiFontStyle *fstyle = UI_FSTYLE_WIDGET;

  const BLFStyle blf_style = fontstyle_blf(&style->widget);
  /* Width based on the text lengths. */
  int text_width = BLF_width(blf_style, data->title);

  Vector<StringRef> messages = BLF_string_wrap(
      fontstyle_blf(fstyle), data->message, max_width, BLFWrapMode::Typographical);

  for (auto &st_ref : messages) {
    const std::string &st = st_ref;
    text_width = std::max(text_width, int(BLF_width(blf_style, st)));
  }

  int dialog_width = std::max(text_width + int(style->columnspace * 2.5), min_width);

  Layout &layout = *uiItemsAlertBox(block, style, dialog_width + icon_size, data->icon, icon_size);

  Layout &content = layout.column(false);
  content.scale_y_set(0.75f);

  /* Title. */
  uiItemL_ex(&content, data->title, ICON_NONE, true, false);

  content.separator(1.0f);

  /* Message lines. */
  for (auto &st : messages) {
    content.label(st, ICON_NONE);
  }

  if (data->okay_button) {

    layout.separator(2.0f);

    /* Clear so the OK button is left alone. */
    block_func_set(block, nullptr, nullptr, nullptr);

    const float pad = std::max((1.0f - ((200.0f * UI_SCALE_FAC) / float(text_width))) / 2.0f,
                               0.01f);
    Layout &split = layout.split(pad, true);
    split.column(true);
    Layout &buttons = split.split(1.0f - (pad * 2.0f), true);
    buttons.scale_y_set(1.2f);

    Block *buttons_block = layout.block();
    Button *okay_but = uiDefBut(
        buttons_block, ButtonType::But, "OK", 0, 0, 0, UI_UNIT_Y, nullptr, 0, 0, "");
    button_func_set(okay_but, alert_ok_cb, user_data, block);
    button_flag_enable(okay_but, BUT_ACTIVE_DEFAULT);
  }

  const int padding = (data->compact ? 10 : 14) * UI_SCALE_FAC;

  if (data->mouse_move_quit) {
    const float button_center_x = -0.5f;
    const float button_center_y = data->okay_button ? 4.0f : 2.0f;
    const int bounds_offset[2] = {int(button_center_x * layout.width()),
                                  int(button_center_y * UI_UNIT_X)};
    block_bounds_set_popup(block, padding, bounds_offset);
  }
  else {
    block_bounds_set_centered(block, padding);
  }

  return block;
}

void alert(bContext *C,
           const StringRef title,
           const StringRef message,
           const AlertIcon icon,
           const bool compact)
{
  AlertData *data = MEM_new<AlertData>(__func__);
  data->title = title;
  data->message = message;
  data->icon = icon;
  data->compact = compact;
  data->okay_button = true;
  data->mouse_move_quit = compact;

  popup_block_ex(C, alert_create, alert_ok, alert_cancel, data, nullptr);
}

/** \} */

}  // namespace blender::ui
