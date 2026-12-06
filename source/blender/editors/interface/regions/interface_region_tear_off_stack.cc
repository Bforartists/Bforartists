/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * BFA - Tear-Off Menu/Panel: reordering the entries of a stack (modifiers, constraints, ...) in a
 * tear-off by dragging their headers. The entries are drawn by `instanced_stack_draw`, which
 * leaves a list of them on the popup's panel. The region drags an entry with
 * #reorder_instanced_panel_list, and the callback it calls, #PanelType::reorder, is what this
 * calls too.
 *
 * A press on a header can't open or close the entry at once, as it does for other layout panels,
 * because it can still become a drag. So it starts a handler that waits for the release (a click)
 * or for the cursor to leave the drag threshold (a drag). While the entry is dragged the handler
 * keeps all events from the popup, but the wheel, which still scrolls it. Escape and the other
 * mouse buttons cancel.
 *
 * The handler has no area or region of its own: the ones a popup runs in can be gone before the
 * drag ends, and the handler would go with them and leave its data behind. It keeps the popup's
 * region instead, and looks it up in the screen with every event.
 */

#include <cmath>
#include <optional>
#include <string>

#include "DNA_ID.h"
#include "DNA_screen_types.h"
#include "DNA_userdef_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_context.hh"
#include "BKE_lib_id.hh"
#include "BKE_screen.hh"

#include "BLI_listbase.hh"
#include "BLI_math_color_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_rect.hh"
#include "BLI_vector.hh"

#include "ED_screen.hh"

#include "GPU_state.hh"

#include "RNA_access.hh"
#include "RNA_path.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "UI_interface_c.hh"
#include "UI_resources.hh"

#include "interface_intern.hh"
#include "wm_event_system.hh"

namespace blender::ui {

/**
 * The data of an entry can be freed while its header is held, by a timer or a script that doesn't
 * refresh the tear-off. So the entry is held by what finds it again from its ID: the session UID
 * of the owner and the path to the entry.
 */
struct EntryRef {
  uint32_t owner_session_uid = 0;
  std::string path;
};

struct TearOffStackDrag {
  /** The popup's region. Null once it has exited, see #tear_off_stack_drag_region_exit. */
  ARegion *region = nullptr;
  int press_xy[2] = {0, 0};
  int drag_threshold = 0;
  /** Past the threshold: the press is a drag, not a click. */
  bool is_dragging = false;
  bool cursor_set = false;
  /** The held entry. */
  TearOffStackEntry entry;
  /** How to find the entry's data again, see #entry_ref_resolve. */
  EntryRef ref;
  /** Its header as it was at the press, for the click: what it opens and closes. */
  LayoutPanelHeader header;
  /** The index the entry would take now. */
  int target = 0;
};

static bool entry_ref_make(const PointerRNA &ptr, EntryRef &r_ref)
{
  if (ptr.owner_id == nullptr) {
    return false;
  }
  const std::optional<std::string> path = RNA_path_from_ID_to_struct(&ptr);
  if (!path) {
    return false;
  }
  r_ref.owner_session_uid = ptr.owner_id->session_uid;
  r_ref.path = *path;
  return true;
}

/** The entry as it is now. False when its owner or it is gone. */
static bool entry_ref_resolve(bContext *C,
                              const EntryRef &ref,
                              const PointerRNA &old_ptr,
                              PointerRNA &r_ptr)
{
  ID *id = BKE_libblock_find_session_uid(CTX_data_main(C), ref.owner_session_uid);
  if (id == nullptr) {
    return false;
  }
  const PointerRNA id_ptr = RNA_id_pointer_create(id);
  PointerRNA resolved;
  if (!RNA_path_resolve(&id_ptr, ref.path.c_str(), &resolved, nullptr) ||
      resolved.data == nullptr || resolved.type != old_ptr.type)
  {
    return false;
  }
  r_ptr = resolved;
  return true;
}

/** What the handler needs from the popup, found again with every event. */
struct TearOffStackView {
  Block *block;
  Panel *panel;
  PopupBlockHandle *handle;
};

static constexpr const char *OPEN_PROP_NAME = "show_expanded";

static bool pointers_match(const PointerRNA &a, const PointerRNA &b)
{
  return a.data == b.data && a.type == b.type;
}

static int entry_index_find(const Block &block, const PointerRNA &ptr)
{
  const Vector<TearOffStackEntry> &stack = block.tear_off_stack;
  for (const int i : stack.index_range()) {
    if (pointers_match(stack[i].ptr, ptr)) {
      return i;
    }
  }
  return -1;
}

/** The header the entry was drawn with: the one whose open state is the entry's. */
static const LayoutPanelHeader *entry_header_find(const Panel &panel,
                                                  const TearOffStackEntry &entry)
{
  for (const LayoutPanelHeader &header : panel.runtime->layout_panels.headers) {
    if (header.open_prop_name == OPEN_PROP_NAME &&
        pointers_match(header.open_owner_ptr, entry.ptr))
    {
      return &header;
    }
  }
  return nullptr;
}

static bool view_get(const bContext *C, const TearOffStackDrag &drag, TearOffStackView &r_view)
{
  const wmWindow *win = CTX_wm_window(C);
  const bScreen *screen = win ? WM_window_get_active_screen(win) : nullptr;
  if (drag.region == nullptr || screen == nullptr ||
      BLI_findindex(&screen->regionbase, drag.region) == -1)
  {
    return false;
  }
  Block *block = drag.region->runtime->uiblocks.first();
  if (block == nullptr || block->panel == nullptr || block->handle == nullptr ||
      !block->handle->is_tear_off)
  {
    return false;
  }
  r_view = {block, block->panel, block->handle};
  return true;
}

/** The bottom of the entry: its root body, which is what is under its header, if it's open. */
static float entry_bottom(const Panel &panel, const LayoutPanelHeader &header)
{
  float bottom = header.start_y;
  /* The body of a panel inside the entry ends lower than a unit under the header. */
  const float tolerance = 0.5f * UI_UNIT_Y;
  for (const LayoutPanelBody &body : panel.runtime->layout_panels.bodies) {
    if (std::abs(body.end_y - header.start_y) <= tolerance) {
      bottom = std::min(bottom, body.start_y);
    }
  }
  return bottom;
}

/**
 * Where the held entry would land with the cursor at \a cursor_y (block space, relative to the top
 * of the block). Goes below the entries whose header is above the cursor. The index is the one
 * #PanelType::reorder takes. \a r_drop_y is where an insertion line goes.
 */
static bool drop_compute(const Block &block,
                         const int source,
                         const float cursor_y,
                         int &r_target,
                         float &r_drop_y,
                         float r_held_y[2])
{
  const Panel &panel = *block.panel;
  const Vector<TearOffStackEntry> &stack = block.tear_off_stack;
  const LayoutPanelHeader *held = entry_header_find(panel, stack[source]);
  if (held == nullptr) {
    return false;
  }
  r_held_y[0] = held->start_y;
  r_held_y[1] = held->end_y;

  /* The other entries, from the top. */
  Vector<const LayoutPanelHeader *> others;
  for (const int i : stack.index_range()) {
    const LayoutPanelHeader *header = (i == source) ? nullptr : entry_header_find(panel, stack[i]);
    if (header) {
      others.append(header);
    }
  }
  if (others.is_empty()) {
    return false;
  }

  r_target = 0;
  for (const LayoutPanelHeader *header : others) {
    if (0.5f * (header->start_y + header->end_y) > cursor_y) {
      r_target++;
    }
  }

  if (r_target < others.size()) {
    r_drop_y = others[r_target]->end_y;
  }
  else {
    /* Below the last entry. Something else can follow the stack, such as the panel of an add-on
     * that is a child of the holder, so this is the end of the entry and not of the popup. */
    r_drop_y = entry_bottom(panel, *others.last());
  }
  return true;
}

/**
 * Moves the entry with the callback the editor uses, in the context the popup runs its buttons in.
 */
static void entry_reorder(bContext *C,
                          PopupBlockHandle *handle,
                          TearOffStackEntry &entry,
                          const int target)
{
  tear_off_context_ensure(C, handle);
  const ARegion *source_region = handle->ctx_region;
  if (handle->ctx_area == nullptr || source_region == nullptr ||
      source_region->runtime->type == nullptr)
  {
    return;
  }
  PanelType *pt = static_cast<PanelType *>(
      BLI_findstring(&source_region->runtime->type->paneltypes,
                     entry.panel_idname.c_str(),
                     offsetof(PanelType, idname)));
  /* An entry whose type can't be moved stays where it is. */
  if (pt == nullptr || pt->reorder == nullptr) {
    return;
  }

  ScrArea *area_prev = CTX_wm_area(C);
  ARegion *region_prev = CTX_wm_region(C);
  CTX_wm_area_set(C, handle->ctx_area);
  CTX_wm_region_set(C, handle->ctx_region);
  {
    TearOffPropertiesTabScope tab_scope(C, handle);
    /* The callback wants a panel with the entry as custom data, which it doesn't own. */
    Panel *panel = BKE_panel_new(pt);
    panel->runtime->custom_data_ptr = &entry.ptr;
    pt->reorder(C, panel, target);
    panel->runtime->custom_data_ptr = nullptr;
    BKE_panel_free(panel);
  }
  CTX_wm_area_set(C, area_prev);
  CTX_wm_region_set(C, region_prev);
}

static int drag_handler(bContext *C, const wmEvent *event, void *userdata);

static void drag_remove(bContext * /*C*/, void *userdata)
{
  MEM_delete(static_cast<TearOffStackDrag *>(userdata));
}

/** \a handle is null when the popup is gone. */
static void drag_end(bContext *C, TearOffStackDrag *drag, PopupBlockHandle *handle)
{
  wmWindow *win = CTX_wm_window(C);
  if (handle) {
    handle->tear_off_stack_drop = false;
    ED_region_tag_redraw(drag->region);
  }
  if (drag->cursor_set) {
    WM_cursor_modal_restore(win);
  }
  /* Not postponed, as #panel_tear_off_gesture_end: nothing touches the handler afterwards. */
  WM_event_remove_ui_handler(&win->runtime->modalhandlers, drag_handler, drag_remove, drag, false);
  drag_remove(C, drag);
}

static void drag_update(bContext *C,
                        TearOffStackDrag &drag,
                        const TearOffStackView &view,
                        const wmEvent *event,
                        const int source)
{
  if (!drag.is_dragging) {
    if (abs(event->xy[0] - drag.press_xy[0]) <= drag.drag_threshold &&
        abs(event->xy[1] - drag.press_xy[1]) <= drag.drag_threshold)
    {
      return;
    }
    drag.is_dragging = true;
    WM_cursor_modal_set(CTX_wm_window(C), WM_CURSOR_HAND_CLOSED);
    drag.cursor_set = true;
  }

  int mx = event->xy[0];
  int my = event->xy[1];
  window_to_block(drag.region, view.block, &mx, &my);
  const float cursor_y = float(my) - view.panel->runtime->block->rect.ymax;

  int target;
  float drop_y;
  float held_y[2];
  if (!drop_compute(*view.block, source, cursor_y, target, drop_y, held_y)) {
    /* No place to show, so none to move to. */
    drag.target = source;
    view.handle->tear_off_stack_drop = false;
    return;
  }
  drag.target = target;
  /* The line is only for a place the entry isn't in already. */
  view.handle->tear_off_stack_drop = (target != source);
  view.handle->tear_off_stack_drop_y = drop_y;
  copy_v2_v2(view.handle->tear_off_stack_held_y, held_y);
  ED_region_tag_redraw(drag.region);
}

static int drag_handler(bContext *C, const wmEvent *event, void *userdata)
{
  TearOffStackDrag *drag = static_cast<TearOffStackDrag *>(userdata);

  /* Timers belong to others, and losing focus can lose the release, so don't wait for it. */
  if (ISTIMER(event->type)) {
    return WM_UI_HANDLER_CONTINUE;
  }
  if (event->type == WINDEACTIVATE) {
    TearOffStackView view;
    drag_end(C, drag, view_get(C, *drag, view) ? view.handle : nullptr);
    return WM_UI_HANDLER_CONTINUE;
  }

  /* A refresh or a closing popup can replace everything since the press, so the entry is found
   * again in the list of the block that is there now. That only compares the pointers it was drawn
   * with and never reads them, and what guards the data itself is #entry_ref_resolve on release.
   */
  TearOffStackView view;
  const bool has_view = view_get(C, *drag, view);
  const int source = has_view ? entry_index_find(*view.block, drag->entry.ptr) : -1;
  if (source == -1) {
    drag_end(C, drag, has_view ? view.handle : nullptr);
    return WM_UI_HANDLER_BREAK;
  }

  if ((event->type == EVT_ESCKEY && event->val == KM_PRESS) ||
      (ISMOUSE_BUTTON(event->type) && event->type != LEFTMOUSE && event->val == KM_PRESS))
  {
    drag_end(C, drag, view.handle);
    return WM_UI_HANDLER_BREAK;
  }

  /* The popup scrolls, and its headers move with it. The tear-off's own handler gets it, it's the
   * one with #WM_HANDLER_KEEP_UI_WHEEL, as this one is. The cursor stays where it is, so a move is
   * queued to place the line again under the scrolled popup. */
  if (ELEM(event->type, WHEELUPMOUSE, WHEELDOWNMOUSE, MOUSEPAN)) {
    WM_event_add_mousemove(CTX_wm_window(C));
    return WM_UI_HANDLER_CONTINUE;
  }

  if (event->type == MOUSEMOVE) {
    drag_update(C, *drag, view, event, source);
    return WM_UI_HANDLER_BREAK;
  }

  if (event->type == LEFTMOUSE && event->val == KM_RELEASE) {
    /* Copies, #drag_end frees the handler's data. The entry as it is now, and nothing is done
     * with it if it has gone since the tear-off was drawn. */
    PopupBlockHandle *handle = view.handle;
    ARegion *region = drag->region;
    const bool is_drag = drag->is_dragging;
    const int target = drag->target;
    TearOffStackEntry entry = drag->entry;
    LayoutPanelHeader header = drag->header;
    const bool is_live = entry_ref_resolve(C, drag->ref, drag->entry.ptr, entry.ptr);
    header.open_owner_ptr = entry.ptr;
    drag_end(C, drag, handle);
    if (!is_live) {
      ED_region_tag_refresh_ui(region);
      return WM_UI_HANDLER_BREAK;
    }

    if (!is_drag) {
      /* A click, as on any layout panel header in a popup. */
      WM_tooltip_clear(C, CTX_wm_window(C));
      ED_region_tag_redraw(region);
      ED_region_tag_refresh_ui(region);
      layout_panel_toggle_open(C, &header);
    }
    else if (target != source) {
      ED_region_tag_refresh_ui(region);
      entry_reorder(C, handle, entry, target);
    }
    return WM_UI_HANDLER_BREAK;
  }

  /* Same as a panel drag: nothing else acts while the button is held. */
  return WM_UI_HANDLER_BREAK;
}

bool tear_off_stack_header_press(bContext *C,
                                 PopupBlockHandle *menu,
                                 const Block *block,
                                 const LayoutPanelHeader *header,
                                 const wmEvent *event)
{
  const Panel *panel = block->panel;
  if (panel == nullptr || header->open_prop_name != OPEN_PROP_NAME) {
    return false;
  }
  const int index = entry_index_find(*block, header->open_owner_ptr);
  /* An entry that can't move is a header like any other, so a click opens it on the press. */
  if (index == -1 || !block->tear_off_stack[index].can_reorder) {
    return false;
  }
  EntryRef ref;
  if (!entry_ref_make(header->open_owner_ptr, ref)) {
    return false;
  }

  wmWindow *win = CTX_wm_window(C);
  TearOffStackDrag *drag = MEM_new<TearOffStackDrag>(__func__);
  drag->region = menu->region;
  copy_v2_v2_int(drag->press_xy, event->xy);
  /* As #panel_tear_off_gesture_begin, this is always the left button. */
  drag->drag_threshold = int(
      (WM_event_is_tablet(event) ? U.drag_threshold_tablet : U.drag_threshold_mouse) *
      UI_SCALE_FAC);
  drag->entry = block->tear_off_stack[index];
  drag->ref = ref;
  drag->header = *header;
  drag->target = index;
  WM_tooltip_clear(C, win);
  wmEventHandler_UI *handler = WM_event_add_ui_handler(
      C,
      &win->runtime->modalhandlers,
      drag_handler,
      drag_remove,
      drag,
      /* The tear-off isn't modal: a wheel this handler lets through must still reach it, and not
       * turn the wheel off for the handlers after it. */
      WM_HANDLER_KEEP_UI_WHEEL);
  /* See the file comment. The popup region stays: it's what makes #wm_handler_ui_call treat the
   * release as the popup's, and #ED_region_exit takes it out when the popup goes. */
  handler->context.area = nullptr;
  handler->context.region = nullptr;
  return true;
}

void tear_off_stack_drag_region_exit(wmWindow *win, const ARegion *region)
{
  for (wmEventHandler &handler_base : win->runtime->modalhandlers) {
    if (handler_base.type != WM_HANDLER_TYPE_UI || bool(handler_base.flag & WM_HANDLER_DO_FREE)) {
      continue;
    }
    wmEventHandler_UI *handler = reinterpret_cast<wmEventHandler_UI *>(&handler_base);
    if (handler->handle_fn != drag_handler) {
      continue;
    }
    TearOffStackDrag *drag = static_cast<TearOffStackDrag *>(handler->user_data);
    if (drag->region == region) {
      /* The next event ends the drag. */
      drag->region = nullptr;
    }
  }
}

/** The outline the editor draws around the active entry. */
static void active_outline_draw(const ARegion *region,
                                const Block *block,
                                const float visible_min,
                                const float visible_max)
{
  const Panel &panel = *block->panel;
  float color[4];
  theme::get_color_4fv(TH_PANEL_ACTIVE, color);
  if (color[3] == 0.0f) {
    return;
  }
  /* As #panel_draw_border. */
  const float radius = theme::theme_get()->tui.panel_roundness * U.widget_unit * 0.5f /
                       block->aspect;

  /* An entry taller than the popup shows is cut at its edges, as the content is. */
  rctf visible = block->rect;
  visible.ymin = visible_min;
  visible.ymax = visible_max;
  const rcti visible_px = rect_to_pixelrect(region, block, &visible);
  int scissor_prev[4];
  GPU_scissor_get(scissor_prev);
  GPU_scissor(visible_px.xmin,
              visible_px.ymin,
              std::max(BLI_rcti_size_x(&visible_px), 0),
              std::max(BLI_rcti_size_y(&visible_px), 0));
  GPU_scissor_test(true);

  for (const TearOffStackEntry &entry : block->tear_off_stack) {
    const LayoutPanelHeader *header = entry.is_active ? entry_header_find(panel, entry) : nullptr;
    if (header == nullptr) {
      continue;
    }
    rctf outline = block->rect;
    outline.ymax = block->rect.ymax + header->end_y;
    outline.ymin = block->rect.ymax + entry_bottom(panel, *header);
    const rcti outline_px = rect_to_pixelrect(region, block, &outline);
    rctf outline_pxf;
    BLI_rctf_rcti_copy(&outline_pxf, &outline_px);
    BLI_rctf_pad(&outline_pxf, -U.pixelsize, -U.pixelsize);
    draw_roundbox_corner_set(CNR_ALL);
    draw_roundbox_4fv(&outline_pxf, false, radius, color);
  }

  GPU_scissor_test(false);
  GPU_scissor(scissor_prev[0], scissor_prev[1], scissor_prev[2], scissor_prev[3]);
}

void draw_tear_off_stack_overlay(const ARegion *region, const Block *block)
{
  const PopupBlockHandle *handle = block->handle;
  if (handle == nullptr || block->panel == nullptr || block->tear_off_stack.is_empty()) {
    return;
  }
  const float top = block->rect.ymax;
  /* Not over the sticky header, or past the edge of a crop. */
  const float visible_min = block->rect.ymin;
  const float visible_max = block_scroll_top(block);

  GPU_blend(GPU_BLEND_ALPHA);
  active_outline_draw(region, block, visible_min, visible_max);
  if (!handle->tear_off_stack_drop) {
    GPU_blend(GPU_BLEND_NONE);
    return;
  }

  float color[4];
  rgba_uchar_to_float(color, theme::theme_get()->tui.wcol_menu_item.inner_sel);
  draw_roundbox_corner_set(CNR_ALL);
  /* The held header, dimmed. */
  rctf held = block->rect;
  held.ymin = std::max(top + handle->tear_off_stack_held_y[0], visible_min);
  held.ymax = std::min(top + handle->tear_off_stack_held_y[1], visible_max);
  if (held.ymin < held.ymax) {
    const rcti held_px = rect_to_pixelrect(region, block, &held);
    rctf held_pxf;
    BLI_rctf_rcti_copy(&held_pxf, &held_px);
    const float held_color[4] = {color[0], color[1], color[2], 0.25f};
    draw_roundbox_4fv(&held_pxf, true, 3.0f * U.pixelsize, held_color);
  }

  /* The place it would go. */
  const float line_y = top + handle->tear_off_stack_drop_y;
  if (line_y >= visible_min && line_y <= visible_max) {
    rctf line = block->rect;
    line.ymin = line_y;
    line.ymax = line_y;
    const rcti line_px = rect_to_pixelrect(region, block, &line);
    const float thickness = 3.0f * UI_SCALE_FAC;
    const float inset = 4.0f * UI_SCALE_FAC;
    rctf line_pxf;
    line_pxf.xmin = float(line_px.xmin) + inset;
    line_pxf.xmax = float(line_px.xmax) - inset;
    line_pxf.ymin = float(line_px.ymin) - 0.5f * thickness;
    line_pxf.ymax = float(line_px.ymin) + 0.5f * thickness;
    const float line_color[4] = {color[0], color[1], color[2], 1.0f};
    draw_roundbox_4fv(&line_pxf, true, 0.5f * thickness, line_color);
  }
  GPU_blend(GPU_BLEND_NONE);
}

}  // namespace blender::ui
