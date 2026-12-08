/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * BFA - Tear-Off Menu/Panel: reordering the entries of a stack (modifiers, constraints, ...) in a
 * tear-off by dragging their headers. The entries are drawn by `instanced_stack_draw`, which
 * leaves a list of them on the popup's block. The region drags an entry with
 * #reorder_instanced_panel_list, and the callback it calls, #PanelType::reorder, is what this
 * calls too.
 *
 * A press on a header can't open or close the entry at once, as it does for other layout panels,
 * because it can still become a drag. So it starts a handler that waits for the release (a click)
 * or for the cursor to leave the drag threshold (a drag). While the entry is dragged the handler
 * keeps all events from the popup, but the wheel, which still scrolls it. Escape and the other
 * mouse buttons cancel.
 *
 * As in the editor, the held entry follows the cursor and the others slide out of its way. This is
 * only what is drawn: the places of the buttons and layout panels of each entry are shifted
 * before the block is drawn (#tear_off_stack_drag_offsets_apply), and the shift is made again for
 * a block that a refresh built new. The data is moved once, with a single call, when the entry
 * has settled in its place, so there is one undo step and one evaluation. A timer runs the
 * sliding and the scrolling of a popup when the cursor is held at the edge of its crop.
 *
 * The handler has no area or region of its own: the ones a popup runs in can be gone before the
 * drag ends, and the handler would go with them and leave its data behind. It keeps the popup's
 * region instead, and looks it up in the screen with every event.
 */

#include <cmath>
#include <memory>
#include <optional>
#include <string>

#include "DNA_ID.h"
#include "DNA_screen_types.h"
#include "DNA_userdef_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_context.hh"
#include "BKE_lib_id.hh"
#include "BKE_main.hh"
#include "BKE_screen.hh"

#include "BLF_api.hh"

#include "BLI_listbase.hh"
#include "BLI_math_base_c.hh"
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
#include "UI_interface_icons.hh"
#include "UI_resources.hh"
#include "UI_view2d.hh"

#include "interface_intern.hh"
#include "wm_event_system.hh"

namespace blender::ui {

/**
 * The data of an entry can be freed while its header is held, by a timer or a script that doesn't
 * refresh the tear-off. So the entry is held by what finds it again from its ID: the session UID
 * of the owner and the path to the entry. Some data has no path (F-curve modifiers), and then only
 * the owner can be checked, and #PanelType::reorder has to find the entry in its list itself.
 */
struct EntryRef {
  uint32_t owner_session_uid = 0;
  std::optional<std::string> path;
};

struct TearOffStackDrag {
  enum class Phase {
    /** Pressed, and not moved far enough to be a drag. */
    Waiting,
    Dragging,
    /** Released or cancelled: the entries slide to their places, and then it ends. */
    Settling,
  };

  /** The popup's region. Null once it has exited, see #tear_off_stack_drag_region_exit. */
  ARegion *region = nullptr;
  Phase phase = Phase::Waiting;
  /** The drag was cancelled: nothing moves in the end. */
  bool cancelled = false;
  int press_xy[2] = {0, 0};
  int drag_threshold = 0;
  /** The cursor, in window space. */
  int cursor_xy[2] = {0, 0};
  bool cursor_set = false;
  wmTimer *timer = nullptr;
  /** The held entry. */
  TearOffStackEntry entry;
  /** How to find the entry's data again, see #entry_ref_resolve. */
  EntryRef ref;
  /** Its header as it was at the press, for the click: what it opens and closes. */
  LayoutPanelHeader header;
  /** The index the entry would take now. */
  int target = 0;
  /** The distance of the cursor under the top of the held entry, in block space, as it was held.
   */
  float grab = 0.0f;
  /** How many entries the stack had when the target was last set, -1 before. */
  int entry_count = -1;
  /** For each entry, how far it is shifted on screen now, and how far it is going to be. */
  Vector<float> shown;
  Vector<float> wanted;
};

static bool entry_ref_make(const PointerRNA &ptr, EntryRef &r_ref)
{
  if (ptr.owner_id == nullptr) {
    return false;
  }
  r_ref.owner_session_uid = ptr.owner_id->session_uid;
  r_ref.path = RNA_path_from_ID_to_struct(&ptr);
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
  if (!ref.path) {
    r_ptr = old_ptr;
    return true;
  }
  const PointerRNA id_ptr = RNA_id_pointer_create(id);
  PointerRNA resolved;
  if (!RNA_path_resolve(&id_ptr, ref.path->c_str(), &resolved, nullptr) ||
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

static constexpr const char *OPEN_PROP_NAME = "is_open";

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
    if (header.open_prop_name == OPEN_PROP_NAME && header.open_owner_ptr.data == entry.state) {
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

int tear_off_stack_margin_x()
{
  return round_fl_to_int(UI_PANEL_MARGIN_X);
}

int tear_off_stack_layout_gap()
{
  return tear_off_stack_margin_x() > U.widget_unit / 2 ?
             0 :
             U.widget_unit / 2 - tear_off_stack_margin_x();
}

void tear_off_stack_header_pads(int *r_top, int *r_bottom, int *r_gap)
{
  /* The header of a region's panel and the gap between panels, and the row is as low in the header
   * as the editor has it: the same under it as the gap, and the rest over it. */
  const int header_height = int(floorf(PNL_HEADER + 0.001f));
  *r_gap = int(UI_PANEL_MARGIN_Y);
  *r_bottom = *r_gap;
  *r_top = std::max(header_height - UI_UNIT_Y - *r_bottom, 0);
}

/** The top of the entry's box, over the header row. */
static float entry_top(const LayoutPanelHeader &header)
{
  int top, bottom, gap;
  tear_off_stack_header_pads(&top, &bottom, &gap);
  return header.end_y + float(top);
}

/** The bottom of the entry's box: its root body, which is what is under its header, if it's open.
 */
static float entry_bottom(const Panel &panel,
                          const LayoutPanelHeader &header,
                          const TearOffStackShift *shift = nullptr)
{
  int top, pad_bottom, gap;
  tear_off_stack_header_pads(&top, &pad_bottom, &gap);
  float bottom = header.start_y - float(pad_bottom);
  /* The body of a panel inside the entry ends lower than a unit under the header. */
  const float tolerance = 0.5f * UI_UNIT_Y;
  /* While an entry is dragged, its header can be shifted to where a body of another ends, so the
   * owners found before the shift say which bodies are its own. */
  const int header_index = int(&header - panel.runtime->layout_panels.headers.data());
  const bool owned = shift && shift->mapped &&
                     shift->header_owner.index_range().contains(header_index);
  for (const int i : panel.runtime->layout_panels.bodies.index_range()) {
    const LayoutPanelBody &body = panel.runtime->layout_panels.bodies[i];
    if (owned && shift->body_owner.index_range().contains(i) &&
        shift->body_owner[i] != shift->header_owner[header_index])
    {
      continue;
    }
    if (std::abs(body.end_y - header.start_y) <= tolerance) {
      bottom = std::min(bottom, body.start_y);
    }
  }
  return bottom;
}

/* -------------------------------------------------------------------- */
/** \name Where the Entries Are
 *
 * All in block space relative to the top of the block, as the layout panels are, and as they were
 * laid out: what is shifted on screen is taken off again.
 * \{ */

struct StackGeometry {
  Vector<float> top;
  Vector<float> bottom;
  /** The middle of the header. */
  Vector<float> header_mid;
};

static float shift_applied(const Block &block, const int i)
{
  const TearOffStackShift &shift = block.tear_off_stack_shift;
  return shift.mapped ? shift.applied[i] : 0.0f;
}

static bool geometry_get(const Block &block, StackGeometry &r_geometry)
{
  const Panel &panel = *block.panel;
  const Vector<TearOffStackEntry> &stack = block.tear_off_stack;
  for (const int i : stack.index_range()) {
    const LayoutPanelHeader *header = entry_header_find(panel, stack[i]);
    if (header == nullptr) {
      return false;
    }
    const float applied = shift_applied(block, i);
    r_geometry.top.append(entry_top(*header) - applied);
    r_geometry.bottom.append(entry_bottom(panel, *header) - applied);
    r_geometry.header_mid.append(0.5f * (header->start_y + header->end_y) - applied);
  }
  return !stack.is_empty();
}

/**
 * Where each entry goes: the held one below the entries whose header is above the cursor, or at
 * \a forced_target when that isn't -1, and the others packed around it with the gap they have.
 * The index is the one #PanelType::reorder takes. \a r_wanted is how far each entry has to be
 * shifted. The held entry follows the cursor, unless there is a forced target.
 */
static void wanted_compute(const StackGeometry &g,
                           const int source,
                           const float cursor_y,
                           const float grab,
                           const int forced_target,
                           int &r_target,
                           Vector<float> &r_wanted)
{
  const int n = g.top.size();
  r_target = 0;
  if (forced_target != -1) {
    r_target = forced_target;
  }
  else {
    for (const int i : IndexRange(n)) {
      if (i != source && g.header_mid[i] > cursor_y) {
        r_target++;
      }
    }
  }

  /* The gap between entries is what the layout has, on average. */
  float gap = 0.0f;
  for (const int i : IndexRange(n - 1)) {
    gap += g.bottom[i] - g.top[i + 1];
  }
  gap = n > 1 ? std::max(gap / float(n - 1), 0.0f) : 0.0f;

  Vector<int> order;
  for (const int i : IndexRange(n)) {
    if (i != source) {
      order.append(i);
    }
  }
  r_target = std::clamp(r_target, 0, n - 1);
  order.insert(r_target, source);

  r_wanted.resize(n);
  float y = g.top[0];
  for (const int i : order) {
    r_wanted[i] = y - g.top[i];
    y -= (g.top[i] - g.bottom[i]) + gap;
  }

  if (forced_target == -1) {
    /* Not out of the stack. */
    const float height = g.top[source] - g.bottom[source];
    const float highest = g.top[0];
    const float lowest = std::min(y + gap + height, highest);
    const float held_top = std::clamp(cursor_y - grab, lowest, highest);
    r_wanted[source] = held_top - g.top[source];
  }
}

/** \} */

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

/* -------------------------------------------------------------------- */
/** \name Shifting What Is Drawn
 * \{ */

static void shift_map_make(Block &block, const TearOffStackDrag &drag)
{
  TearOffStackShift &shift = block.tear_off_stack_shift;
  Panel &panel = *block.panel;
  const int n = block.tear_off_stack.size();
  StackGeometry g;
  /* Nothing is shifted yet, so the places are the ones of the layout. */
  shift.mapped = false;
  shift.held = -1;
  if (!geometry_get(block, g)) {
    return;
  }
  shift.applied.clear();
  shift.applied.resize(n, 0.0f);

  const float tolerance = 0.5f * UI_UNIT_Y;
  /* The entry whose range has the place, -1 for none. */
  const auto owner_of = [&](const float low, const float high) {
    for (const int i : IndexRange(n)) {
      if (low >= g.bottom[i] - 1.0f && high <= g.top[i] + tolerance) {
        return i;
      }
    }
    return -1;
  };

  shift.header_owner.clear();
  for (const LayoutPanelHeader &header : panel.runtime->layout_panels.headers) {
    shift.header_owner.append(owner_of(header.start_y, header.end_y));
  }
  shift.body_owner.clear();
  for (const LayoutPanelBody &body : panel.runtime->layout_panels.bodies) {
    shift.body_owner.append(owner_of(body.start_y, body.end_y));
  }
  shift.button_owner.clear();
  for (const Button &but : block.buttons()) {
    const float low = but.rect.ymin - block.rect.ymax;
    const float high = but.rect.ymax - block.rect.ymax;
    shift.button_owner.append(but.tear_off_header ? -1 : owner_of(low, high));
  }

  /* The held entry is drawn over the others, which draw in the order the block has them. */
  const int held = entry_index_find(block, drag.entry.ptr);
  if (held != -1) {
    Vector<std::unique_ptr<Button>> first;
    Vector<int> first_owner;
    Vector<std::unique_ptr<Button>> last;
    Vector<int> last_owner;
    for (const int i : block.buttons_ptrs.index_range()) {
      const bool is_held = shift.button_owner[i] == held;
      (is_held ? last : first).append(std::move(block.buttons_ptrs[i]));
      (is_held ? last_owner : first_owner).append(shift.button_owner[i]);
    }
    for (const int i : last.index_range()) {
      first.append(std::move(last[i]));
      first_owner.append(last_owner[i]);
    }
    block.buttons_ptrs = std::move(first);
    shift.button_owner = std::move(first_owner);
  }
  shift.held = held;
  shift.mapped = true;
}

void tear_off_stack_drag_offsets_apply(Block *block)
{
  PopupBlockHandle *handle = block->handle;
  if (handle == nullptr || handle->tear_off_stack_drag == nullptr || block->panel == nullptr) {
    return;
  }
  const TearOffStackDrag &drag = *handle->tear_off_stack_drag;
  const int n = block->tear_off_stack.size();
  if (n == 0 || drag.shown.size() != n || drag.phase == TearOffStackDrag::Phase::Waiting) {
    return;
  }
  TearOffStackShift &shift = block->tear_off_stack_shift;
  if (!shift.mapped) {
    shift_map_make(*block, drag);
    if (!shift.mapped) {
      return;
    }
  }

  Panel &panel = *block->panel;
  bool changed = false;
  for (const int i : IndexRange(n)) {
    const float dy = drag.shown[i] - shift.applied[i];
    if (dy == 0.0f) {
      continue;
    }
    shift.applied[i] += dy;
    changed = true;
    for (const int j : block->buttons_ptrs.index_range()) {
      if (shift.button_owner[j] == i) {
        block->buttons_ptrs[j]->rect.ymin += dy;
        block->buttons_ptrs[j]->rect.ymax += dy;
      }
    }
    for (const int j : panel.runtime->layout_panels.headers.index_range()) {
      if (shift.header_owner[j] == i) {
        panel.runtime->layout_panels.headers[j].start_y += dy;
        panel.runtime->layout_panels.headers[j].end_y += dy;
      }
    }
    for (const int j : panel.runtime->layout_panels.bodies.index_range()) {
      if (shift.body_owner[j] == i) {
        panel.runtime->layout_panels.bodies[j].start_y += dy;
        panel.runtime->layout_panels.bodies[j].end_y += dy;
      }
    }
  }
  if (changed) {
    /* What is in view has changed. */
    popup_block_scrolltest(block);
  }
}

/** \} */

static int drag_handler(bContext *C, const wmEvent *event, void *userdata);

/** The popup's block must not keep the drag that goes, whichever way it goes. */
static void drag_unlink(bContext *C, TearOffStackDrag *drag)
{
  if (drag->region == nullptr || C == nullptr) {
    return;
  }
  /* The region can be in a screen that isn't the active one, but it can't be in none. */
  bool alive = false;
  for (const bScreen &screen : CTX_data_main(C)->screens) {
    if (BLI_findindex(&screen.regionbase, drag->region) != -1) {
      alive = true;
      break;
    }
  }
  if (!alive) {
    return;
  }
  for (Block &block : drag->region->runtime->uiblocks) {
    if (block.handle && block.handle->tear_off_stack_drag == drag) {
      block.handle->tear_off_stack_drag = nullptr;
    }
  }
}

static void drag_remove(bContext *C, void *userdata)
{
  TearOffStackDrag *drag = static_cast<TearOffStackDrag *>(userdata);
  drag_unlink(C, drag);
  if (drag->timer && C) {
    WM_event_timer_remove(CTX_wm_manager(C), CTX_wm_window(C), drag->timer);
  }
  MEM_delete(drag);
}

/** \a handle is null when the popup is gone. */
static void drag_end(bContext *C, TearOffStackDrag *drag, PopupBlockHandle *handle)
{
  wmWindow *win = CTX_wm_window(C);
  drag_unlink(C, drag);
  if (handle) {
    handle->tear_off_stack_drag = nullptr;
    /* Built new, it has no shift. */
    ED_region_tag_refresh_ui(drag->region);
  }
  if (drag->timer) {
    WM_event_timer_remove(CTX_wm_manager(C), win, drag->timer);
    drag->timer = nullptr;
  }
  if (drag->cursor_set) {
    WM_cursor_modal_restore(win);
  }
  /* Not postponed, as #panel_tear_off_gesture_end: nothing touches the handler afterwards. */
  WM_event_remove_ui_handler(&win->runtime->modalhandlers, drag_handler, drag_remove, drag, false);
  drag_remove(C, drag);
}

/** Scrolls the popup when the cursor is held at the edge of its crop. */
static bool drag_autoscroll(TearOffStackDrag &drag, TearOffStackView &view, const double dt)
{
  Block *block = view.block;
  int mx = drag.cursor_xy[0];
  int my = drag.cursor_xy[1];
  window_to_block(drag.region, block, &mx, &my);
  const float zone = UI_MENU_SCROLL_MOUSE / block->aspect;
  /* The speed at the edge of the popup. */
  const float speed = 500.0f * UI_SCALE_FAC * float(dt);
  float dy = 0.0f;
  const float top = block_scroll_top(block);
  if ((block->flag & BLOCK_CLIPTOP) && float(my) > top - zone) {
    dy = -std::min((float(my) - (top - zone)) / zone, 1.5f) * speed;
  }
  else if ((block->flag & BLOCK_CLIPBOTTOM) && float(my) < block->rect.ymin + zone) {
    dy = std::min((block->rect.ymin + zone - float(my)) / zone, 1.5f) * speed;
  }
  tear_off_scroll_by(drag.region, block, dy);
  return dy != 0.0f;
}

/**
 * Work out where the entries have to be, and how far they've come. \a dt is the time since the
 * last call, 0 for a cursor move. Returns whether all have arrived.
 */
static bool drag_frame(TearOffStackDrag &drag,
                       TearOffStackView &view,
                       const int source,
                       const double dt)
{
  const bool settle = drag.phase == TearOffStackDrag::Phase::Settling;
  /* A cursor move always draws, a tick only when something moved. */
  bool moved = dt == 0.0;
  if (dt > 0.0 && !settle) {
    moved |= drag_autoscroll(drag, view, dt);
  }

  Block &block = *view.block;
  int mx = drag.cursor_xy[0];
  int my = drag.cursor_xy[1];
  window_to_block(drag.region, &block, &mx, &my);
  const float cursor_y = float(my) - view.panel->runtime->block->rect.ymax;

  StackGeometry g;
  const int n = block.tear_off_stack.size();
  if (!geometry_get(block, g)) {
    return true;
  }
  /* A cancelled drag goes back where it was. */
  const int forced_target = !settle ? -1 : (drag.cancelled ? source : drag.target);
  /* The stack is another one when an entry was added or removed since the last frame, and the
   * target of the old one is no place in it. */
  if (drag.entry_count != n) {
    /* Deliberate: the target, and the move the user released, belong to the stack that was
     * there. Applied to another one they could put the entry where nobody chose, so it stays. */
    if (drag.entry_count != -1) {
      drag.target = source;
    }
    drag.entry_count = n;
  }
  int target;
  wanted_compute(g,
                 source,
                 cursor_y,
                 drag.grab,
                 forced_target == -1 ? -1 : std::clamp(forced_target, 0, n - 1),
                 target,
                 drag.wanted);
  if (!settle) {
    drag.target = target;
  }

  if (drag.shown.size() != n) {
    drag.shown.clear();
    for (const int i : IndexRange(n)) {
      drag.shown.append(shift_applied(block, i));
    }
  }
  bool arrived = true;
  const bool reduce_motion = (U.uiflag & USER_REDUCE_MOTION) != 0;
  for (const int i : IndexRange(n)) {
    const float before = drag.shown[i];
    if (i == source && !settle) {
      /* The held entry is where the cursor has it. */
      drag.shown[i] = drag.wanted[i];
    }
    else {
      const float diff = drag.wanted[i] - drag.shown[i];
      if (reduce_motion || std::abs(diff) < 0.5f) {
        drag.shown[i] = drag.wanted[i];
      }
      else {
        /* About a tenth of a second, as the panels of a region take. */
        drag.shown[i] += diff * float(1.0 - std::exp(-dt * 30.0));
        arrived = false;
      }
    }
    moved |= drag.shown[i] != before;
  }
  if (moved) {
    ED_region_tag_redraw(drag.region);
  }
  return arrived;
}

/**
 * The entries have arrived: the data moves now, or the drag just ends. \a source is the place of
 * the entry in the stack that is drawn now, -1 when it isn't known any more.
 */
static void drag_finish(bContext *C,
                        TearOffStackDrag *drag,
                        PopupBlockHandle *handle,
                        const int source,
                        const int entry_count)
{
  ARegion *region = drag->region;
  const bool move = !drag->cancelled;
  const int target = std::clamp(drag->target, 0, std::max(entry_count - 1, 0));
  TearOffStackEntry entry = drag->entry;
  const bool is_live = entry_ref_resolve(C, drag->ref, drag->entry.ptr, entry.ptr);
  drag_end(C, drag, handle);
  ED_region_tag_refresh_ui(region);
  if (move && is_live && (source == -1 || target != source)) {
    entry_reorder(C, handle, entry, target);
  }
}

/**
 * The drag ends where something else than the user took the popup or its entries away. A move the
 * user already released is done all the same.
 */
static void drag_abort(bContext *C,
                       TearOffStackDrag *drag,
                       const TearOffStackView *view,
                       const int source)
{
  const bool released = drag->phase == TearOffStackDrag::Phase::Settling && !drag->cancelled;
  if (released && view) {
    drag_finish(C, drag, view->handle, source, int(view->block->tear_off_stack.size()));
    return;
  }
  drag_end(C, drag, view ? view->handle : nullptr);
}

static int drag_handler(bContext *C, const wmEvent *event, void *userdata)
{
  TearOffStackDrag *drag = static_cast<TearOffStackDrag *>(userdata);

  if (event->type == WINDEACTIVATE) {
    TearOffStackView view;
    const bool has = view_get(C, *drag, view);
    drag_abort(
        C, drag, has ? &view : nullptr, has ? entry_index_find(*view.block, drag->entry.ptr) : -1);
    return WM_UI_HANDLER_CONTINUE;
  }

  /* A refresh or a closing popup can replace everything since the press, so the entry is found
   * again in the list of the block that is there now. That only compares the pointers it was drawn
   * with and never reads them, and what guards the data itself is #entry_ref_resolve before it is
   * moved. */
  TearOffStackView view;
  const bool has_view = view_get(C, *drag, view);
  const int source = has_view ? entry_index_find(*view.block, drag->entry.ptr) : -1;

  if (ISTIMER(event->type)) {
    /* Only the timer of this drag, timers belong to others. */
    if (drag->timer == nullptr || event->customdata != drag->timer) {
      return WM_UI_HANDLER_CONTINUE;
    }
    if (source == -1) {
      drag_abort(C, drag, has_view ? &view : nullptr, -1);
      return WM_UI_HANDLER_CONTINUE;
    }
    const bool arrived = drag_frame(*drag, view, source, drag->timer->time_delta);
    if (arrived && drag->phase == TearOffStackDrag::Phase::Settling) {
      drag_finish(C, drag, view.handle, source, int(view.block->tear_off_stack.size()));
    }
    return WM_UI_HANDLER_CONTINUE;
  }

  if (source == -1) {
    drag_abort(C, drag, has_view ? &view : nullptr, -1);
    return WM_UI_HANDLER_BREAK;
  }

  const bool settling = drag->phase == TearOffStackDrag::Phase::Settling;
  if (!settling &&
      ((event->type == EVT_ESCKEY && event->val == KM_PRESS) ||
       (ISMOUSE_BUTTON(event->type) && event->type != LEFTMOUSE && event->val == KM_PRESS)))
  {
    if (drag->phase == TearOffStackDrag::Phase::Waiting) {
      drag_end(C, drag, view.handle);
    }
    else {
      /* Everything slides back. */
      drag->phase = TearOffStackDrag::Phase::Settling;
      drag->cancelled = true;
    }
    return WM_UI_HANDLER_BREAK;
  }

  /* The popup scrolls, and its headers move with it. The tear-off's own handler gets it, it's the
   * one with #WM_HANDLER_KEEP_UI_WHEEL, as this one is. The cursor stays where it is, so a move is
   * queued to place the entries again under the scrolled popup. */
  if (ELEM(event->type, WHEELUPMOUSE, WHEELDOWNMOUSE, MOUSEPAN)) {
    WM_event_add_mousemove(CTX_wm_window(C));
    return WM_UI_HANDLER_CONTINUE;
  }

  if (event->type == MOUSEMOVE && !settling) {
    copy_v2_v2_int(drag->cursor_xy, event->xy);
    if (drag->phase == TearOffStackDrag::Phase::Waiting) {
      if (abs(event->xy[0] - drag->press_xy[0]) <= drag->drag_threshold &&
          abs(event->xy[1] - drag->press_xy[1]) <= drag->drag_threshold)
      {
        return WM_UI_HANDLER_BREAK;
      }
      drag->phase = TearOffStackDrag::Phase::Dragging;
      WM_cursor_modal_set(CTX_wm_window(C), WM_CURSOR_HAND_CLOSED);
      drag->cursor_set = true;
      view.handle->tear_off_stack_drag = drag;
      drag->timer = WM_event_timer_add(CTX_wm_manager(C), CTX_wm_window(C), TIMER, 1.0 / 60.0);
    }
    drag_frame(*drag, view, source, 0.0);
    return WM_UI_HANDLER_BREAK;
  }

  if (event->type == LEFTMOUSE && event->val == KM_RELEASE && !settling) {
    if (drag->phase == TearOffStackDrag::Phase::Dragging) {
      /* The entry settles in its place, and the data moves when it has. */
      drag->phase = TearOffStackDrag::Phase::Settling;
      return WM_UI_HANDLER_BREAK;
    }

    /* A click, as on any layout panel header in a popup. Copies, #drag_end frees the handler's
     * data. */
    ARegion *region = drag->region;
    LayoutPanelHeader header = drag->header;
    PointerRNA live;
    const bool is_live = entry_ref_resolve(C, drag->ref, drag->entry.ptr, live);
    drag_end(C, drag, view.handle);
    if (is_live) {
      WM_tooltip_clear(C, CTX_wm_window(C));
      ED_region_tag_redraw(region);
      ED_region_tag_refresh_ui(region);
      layout_panel_toggle_open(C, &header);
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
  int index = -1;
  for (const int i : block->tear_off_stack.index_range()) {
    if (block->tear_off_stack[i].state == header->open_owner_ptr.data) {
      index = i;
    }
  }
  /* An entry that can't move is a header like any other, so a click opens it on the press. */
  if (index == -1 || !block->tear_off_stack[index].can_reorder) {
    return false;
  }
  /* A press on the collapse arrow opens or closes the entry at once and starts the drag-collapse,
   * as in the editor, instead of waiting for a click or a drag. The arrow and its room are the
   * first unit of the box, see #stack_arrows_draw and #tear_off_stack_arrow_room. */
  {
    int mx = event->xy[0];
    int my = event->xy[1];
    window_to_block(menu->region, block, &mx, &my);
    const float box_xmin = block->rect.xmin + float(tear_off_stack_margin_x()) / block->aspect;
    if (float(mx) < box_xmin + float(UI_UNIT_X) / block->aspect) {
      return false;
    }
  }
  EntryRef ref;
  if (!entry_ref_make(block->tear_off_stack[index].ptr, ref)) {
    return false;
  }

  wmWindow *win = CTX_wm_window(C);
  TearOffStackDrag *drag = MEM_new<TearOffStackDrag>(__func__);
  drag->region = menu->region;
  copy_v2_v2_int(drag->press_xy, event->xy);
  copy_v2_v2_int(drag->cursor_xy, event->xy);
  /* As #panel_tear_off_gesture_begin, this is always the left button. */
  drag->drag_threshold = int(
      (WM_event_is_tablet(event) ? U.drag_threshold_tablet : U.drag_threshold_mouse) *
      UI_SCALE_FAC);
  drag->entry = block->tear_off_stack[index];
  drag->ref = ref;
  drag->header = *header;
  drag->target = index;
  {
    /* Where the cursor holds the entry: the layout has no shift yet. */
    int mx = event->xy[0];
    int my = event->xy[1];
    window_to_block(menu->region, block, &mx, &my);
    drag->grab = float(my) - panel->runtime->block->rect.ymax - entry_top(*header);
  }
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

/** The header a body is under, as #entry_bottom finds it for an entry. */
static const LayoutPanelHeader *body_header_find(const Panel &panel, const LayoutPanelBody &body)
{
  const LayoutPanelHeader *found = nullptr;
  float best = 0.5f * UI_UNIT_Y;
  for (const LayoutPanelHeader &header : panel.runtime->layout_panels.headers) {
    const float distance = std::abs(body.end_y - header.start_y);
    if (distance <= best) {
      best = distance;
      found = &header;
    }
  }
  return found;
}

/** Whether the body is of a header that #instanced_stack_draw made for an entry or a sub-panel
 * type of it, and not of a layout panel inside what an entry draws. */
static bool body_is_stack_panel(const Block *block, const LayoutPanelBody &body)
{
  const LayoutPanelHeader *header = block->panel ? body_header_find(*block->panel, body) : nullptr;
  if (header == nullptr) {
    return false;
  }
  for (const TearOffStackPanel &stack_panel : block->tear_off_stack_panels) {
    if (stack_panel.state == header->open_owner_ptr.data) {
      return true;
    }
  }
  return false;
}

void tear_off_stack_body_backdrop_trim(const Block *block, const LayoutPanelBody &body, rctf *rect)
{
  if (block == nullptr || block->tear_off_stack.is_empty() || !body_is_stack_panel(block, body)) {
    return;
  }
  /* The body starts at the bottom of the header row, and the box of the header goes below it. The
   * backdrop of a sub-panel is in from the box of its entry by a tenth of a unit on every side
   * but the top, see #panel_draw_aligned_backdrop. */
  int pad_top, pad_bottom, gap;
  tear_off_stack_header_pads(&pad_top, &pad_bottom, &gap);
  const float padding = U.widget_unit * 0.1f;
  rect->ymax -= float(pad_bottom) / block->aspect;
  rect->ymin += padding / block->aspect;
  rect->xmin = block->rect.xmin + (float(tear_off_stack_margin_x()) + padding) / block->aspect;
  rect->xmax = block->rect.xmax - (float(tear_off_stack_margin_x()) + padding) / block->aspect;
}

int tear_off_stack_held(const Block *block)
{
  const TearOffStackShift &shift = block->tear_off_stack_shift;
  return shift.mapped ? shift.held : -1;
}

bool tear_off_stack_body_in_pass(const Block *block, const int body_index, const TearOffPass pass)
{
  const int held = block ? tear_off_stack_held(block) : -1;
  if (pass == TearOffPass::All || held == -1) {
    return true;
  }
  const Vector<int> &owners = block->tear_off_stack_shift.body_owner;
  const bool is_held = owners.index_range().contains(body_index) && owners[body_index] == held;
  return (pass == TearOffPass::Held) == is_held;
}

int tear_off_stack_arrow_room(const bool nested)
{
  /* What a region has in front of the content of a header: a unit, and the sub-panel types of an
   * entry are further in. The box starts a margin out from the layout. */
  const int indent = nested ? int(0.7f * UI_UNIT_X) : 0;
  return UI_UNIT_X + indent - tear_off_stack_layout_gap();
}

bool tear_off_stack_body_is_entry(const Block *block, const LayoutPanelBody &body)
{
  if (block == nullptr || block->panel == nullptr || block->tear_off_stack.is_empty()) {
    return false;
  }
  for (const TearOffStackEntry &entry : block->tear_off_stack) {
    const LayoutPanelHeader *header = entry_header_find(*block->panel, entry);
    /* As #entry_bottom finds it: it starts where the header ends. */
    if (header && std::abs(body.end_y - header->start_y) <= 0.5f * UI_UNIT_Y &&
        body.start_y <= header->start_y)
    {
      return true;
    }
  }
  return false;
}

/** The box of an entry in block space: what a region's panel is, with a header and a body. */
static rctf entry_box(const Block *block, const LayoutPanelHeader &header)
{
  /* A region leaves a margin at the sides, and the content is in from the box by as much as the
   * popup has in from its edge. */
  const float inset_x = float(tear_off_stack_margin_x()) / block->aspect;
  rctf box = block->rect;
  box.xmin += inset_x;
  box.xmax -= inset_x;
  box.ymax = block->rect.ymax + entry_top(header);
  box.ymin = block->rect.ymax + entry_bottom(*block->panel, header, &block->tear_off_stack_shift);
  return box;
}

/** What is in view: not the sticky header, and as far as the arrows of a crop. */
static rctf content_visible_rect(const Block *block, const bool for_arrows)
{
  const float arrow = for_arrows ? UI_MENU_SCROLL_MOUSE / block->aspect : 0.0f;
  rctf visible = block->rect;
  visible.ymax = block_scroll_top(block) - ((block->flag & BLOCK_CLIPTOP) ? arrow : 0.0f);
  visible.ymin = block->rect.ymin + ((block->flag & BLOCK_CLIPBOTTOM) ? arrow : 0.0f);
  return visible;
}

static void scissor_to(const ARegion *region,
                       const Block *block,
                       const rctf &visible,
                       int r_prev[4])
{
  const rcti visible_px = rect_to_pixelrect(region, block, &visible);
  GPU_scissor_get(r_prev);
  GPU_scissor(visible_px.xmin,
              visible_px.ymin,
              std::max(BLI_rcti_size_x(&visible_px), 0),
              std::max(BLI_rcti_size_y(&visible_px), 0));
  GPU_scissor_test(true);
}

static void scissor_restore(const int prev[4])
{
  /* Only the rectangle: the region draws the whole block with the test on. */
  GPU_scissor(prev[0], prev[1], prev[2], prev[3]);
}

/**
 * The collapse arrows of an entry and of its sub-panel types, as #panel_draw_aligned_widgets draws
 * them: in from the header by a fifth of its height, dimmed, and with the color of the title.
 */
static void stack_arrows_draw(const ARegion *region,
                              const Block *block,
                              const int entry_index,
                              const LayoutPanelHeader &entry_header,
                              const rctf &box)
{
  const Panel &panel = *block->panel;
  int pad_top, pad_bottom, gap;
  tear_off_stack_header_pads(&pad_top, &pad_bottom, &gap);
  const float top = entry_top(entry_header);
  const float bottom = entry_bottom(panel, entry_header, &block->tear_off_stack_shift);
  const float header_height = floorf(PNL_HEADER + 0.001f) / block->aspect;
  const float scaled_unit = float(round_fl_to_int(UI_UNIT_X / block->aspect));
  uchar title_color[4];
  copy_v4_v4_uchar(title_color, theme::theme_get()->tui.panel_title);
  title_color[3] = 255;

  const TearOffStackShift &shift = block->tear_off_stack_shift;
  for (const int header_index : panel.runtime->layout_panels.headers.index_range()) {
    const LayoutPanelHeader &header = panel.runtime->layout_panels.headers[header_index];
    const TearOffStackPanel *stack_panel = nullptr;
    for (const TearOffStackPanel &candidate : block->tear_off_stack_panels) {
      if (candidate.state == header.open_owner_ptr.data) {
        stack_panel = &candidate;
        break;
      }
    }
    if (stack_panel == nullptr) {
      continue;
    }
    /* While an entry is dragged the headers are shifted, and the ones of the entry that is under
     * the held one are in its range, so the owners found before the shift say whose they are. */
    if (shift.mapped && shift.header_owner.index_range().contains(header_index)) {
      if (shift.header_owner[header_index] != entry_index) {
        continue;
      }
    }
    else if (header.end_y > top + 0.5f * UI_UNIT_Y || header.start_y < bottom - 1.0f) {
      continue;
    }
    /* The header of a region's panel: its row, and the space the layout leaves over and under it.
     */
    rctf header_rect = box;
    header_rect.ymax = block->rect.ymax + header.end_y + float(pad_top) / block->aspect;
    header_rect.ymin = header_rect.ymax - header_height;
    const rcti header_px = rect_to_pixelrect(region, block, &header_rect);
    const float size_y = float(BLI_rcti_size_y(&header_px));
    PointerRNA open_owner = header.open_owner_ptr;
    const bool is_open = RNA_boolean_get(&open_owner, header.open_prop_name.c_str());
    icon_draw_ex(float(header_px.xmin) + (stack_panel->nested ? scaled_unit * 0.7f : 0.0f) +
                     size_y * 0.2f,
                 float(header_px.ymin) + size_y * (is_open ? 0.14f : 0.17f),
                 is_open ? ICON_DISCLOSURE_TRI_DOWN : ICON_DISCLOSURE_TRI_RIGHT,
                 block->aspect * UI_INV_SCALE_FAC,
                 0.8f,
                 0.0f,
                 title_color,
                 false,
                 UI_NO_ICON_OVERLAY_TEXT);
  }
}

/** Whether the entry is drawn in the pass: with a held entry, the others come first. */
static bool entry_in_pass(const int index, const int held, const TearOffPass pass)
{
  if (pass == TearOffPass::All || held == -1) {
    return true;
  }
  return (pass == TearOffPass::Held) == (index == held);
}

void draw_tear_off_stack_backdrop(const ARegion *region,
                                  const Block *block,
                                  const TearOffPass pass)
{
  const PopupBlockHandle *handle = block->handle;
  if (handle == nullptr || block->panel == nullptr || block->tear_off_stack.is_empty() ||
      !block_has_tear_off_panel_colors(block))
  {
    return;
  }
  /* The colors of the editor it came from, as the whole panel has them, see
   * #tear_off_panel_colors_get. */
  float region_back[4], panel_back[4], panel_header[4];
  float radius;
  {
    theme::bThemeState theme_state;
    theme::theme_store(&theme_state);
    theme::theme_set(handle->tear_off_spacetype, handle->tear_off_ctx_region_type);
    theme::get_color_4fv(TH_BACK, region_back);
    theme::get_color_4fv(TH_PANEL_BACK, panel_back);
    theme::get_color_4fv(TH_PANEL_HEADER, panel_header);
    radius = theme::theme_get()->tui.panel_roundness * U.widget_unit * 0.5f / block->aspect;
    theme::theme_restore(&theme_state);
  }
  float body_color[4], header_color[4];
  interp_v3_v3v3(body_color, region_back, panel_back, panel_back[3]);
  interp_v3_v3v3(header_color, region_back, panel_header, panel_header[3]);
  body_color[3] = header_color[3] = 1.0f;

  int scissor_prev[4];
  scissor_to(region, block, content_visible_rect(block, false), scissor_prev);
  GPU_blend(GPU_BLEND_ALPHA);
  const Panel &panel = *block->panel;
  const float header_height = floorf(PNL_HEADER + 0.001f) / block->aspect;
  const int held = tear_off_stack_held(block);
  for (const int entry_index : block->tear_off_stack.index_range()) {
    const TearOffStackEntry &entry = block->tear_off_stack[entry_index];
    const LayoutPanelHeader *header = entry_header_find(panel, entry);
    if (header == nullptr || !entry_in_pass(entry_index, held, pass)) {
      continue;
    }
    const rctf box = entry_box(block, *header);
    const bool is_open = box.ymin < box.ymax - header_height - 0.5f;

    rctf header_rect = box;
    header_rect.ymin = std::max(box.ymax - header_height, box.ymin);
    rcti header_px = rect_to_pixelrect(region, block, &header_rect);
    rctf header_pxf;
    BLI_rctf_rcti_copy(&header_pxf, &header_px);
    draw_roundbox_corner_set(is_open ? CNR_TOP_LEFT | CNR_TOP_RIGHT : CNR_ALL);
    draw_roundbox_4fv(&header_pxf, true, radius, header_color);

    if (is_open) {
      rctf body_rect = box;
      body_rect.ymax = header_rect.ymin;
      const rcti body_px = rect_to_pixelrect(region, block, &body_rect);
      rctf body_pxf;
      BLI_rctf_rcti_copy(&body_pxf, &body_px);
      draw_roundbox_corner_set(CNR_BOTTOM_LEFT | CNR_BOTTOM_RIGHT);
      draw_roundbox_4fv(&body_pxf, true, radius, body_color);
    }
  }
  GPU_blend(GPU_BLEND_NONE);
  scissor_restore(scissor_prev);
}

void draw_tear_off_stack_marks(const ARegion *region, const Block *block, const TearOffPass pass)
{
  if (block->handle == nullptr || block->panel == nullptr || block->tear_off_stack.is_empty()) {
    return;
  }
  int scissor_prev[4];
  scissor_to(region, block, content_visible_rect(block, false), scissor_prev);
  GPU_blend(GPU_BLEND_ALPHA);
  const Panel &panel = *block->panel;
  const float header_height = floorf(PNL_HEADER + 0.001f) / block->aspect;
  const float scaled_unit = float(round_fl_to_int(UI_UNIT_X / block->aspect));
  uchar title_color[4];
  copy_v4_v4_uchar(title_color, theme::theme_get()->tui.panel_title);
  title_color[3] = 255;
  const int held = tear_off_stack_held(block);
  for (const int entry_index : block->tear_off_stack.index_range()) {
    const TearOffStackEntry &entry = block->tear_off_stack[entry_index];
    const LayoutPanelHeader *header = entry_header_find(panel, entry);
    if (header == nullptr || !entry_in_pass(entry_index, held, pass)) {
      continue;
    }
    const rctf box = entry_box(block, *header);
    /* The grip at the end of the header, as #panel_draw_aligned_widgets draws it. A layout label
     * draws it at full strength, and where the header row ends. */
    if (entry.can_reorder) {
      rctf header_rect = box;
      header_rect.ymin = std::max(box.ymax - header_height, box.ymin);
      const rcti header_px = rect_to_pixelrect(region, block, &header_rect);
      const float header_h = float(BLI_rcti_size_y(&header_px));
      icon_draw_ex(float(header_px.xmax) - scaled_unit * 1.15f,
                   float(header_px.ymin) + (header_h - header_h * 0.7f) * 0.5f,
                   ICON_GRIP,
                   block->aspect * UI_INV_SCALE_FAC,
                   0.5f,
                   0.0f,
                   title_color,
                   false,
                   UI_NO_ICON_OVERLAY_TEXT);
    }
    stack_arrows_draw(region, block, entry_index, *header, box);
  }
  GPU_blend(GPU_BLEND_NONE);
  scissor_restore(scissor_prev);
}

bool tear_off_stack_button_is_held(const Block *block, const int button_index)
{
  const TearOffStackShift &shift = block->tear_off_stack_shift;
  const int held = tear_off_stack_held(block);
  return held != -1 && shift.button_owner.index_range().contains(button_index) &&
         shift.button_owner[button_index] == held;
}

void tear_off_stack_draw_held_layer(const ARegion *region, const Block *block)
{
  /* What the held entry has under its buttons, over all of what the others drew: the content of
   * the others is flushed, then the outlines of the others, and then the held box, its sub-panel
   * backdrops, as #block_draw draws them for the others, and its arrows and grip. */
  widgetbase_draw_cache_end();
  BLF_batch_draw_end();
  draw_tear_off_stack_overlay(region, block, TearOffPass::Others);
  draw_tear_off_stack_backdrop(region, block, TearOffPass::Held);
  if (block->panel && ELEM(region->regiontype, RGN_TYPE_HUD, RGN_TYPE_TEMPORARY)) {
    float subpanel_backcolor[4]{0.2f, 0.3f, 0.33f, 0.05f};
    if (block_has_tear_off_panel_colors(block)) {
      theme::get_color_4fv(TH_PANEL_SUB_BACK, subpanel_backcolor);
    }
    const float radius = theme::theme_get()->tui.panel_roundness * U.widget_unit * 0.5f /
                         block->panel->runtime->block->aspect;
    int scissor_before[4];
    GPU_scissor_get(scissor_before);
    const bool sticky = block_scroll_top(block) < block->rect.ymax &&
                        (block->flag & (BLOCK_CLIPTOP | BLOCK_CLIPBOTTOM));
    if (sticky) {
      rctf content_block = block->rect;
      content_block.ymax = block_scroll_top(block);
      const rcti content_px = rect_to_pixelrect(region, block, &content_block);
      GPU_scissor(content_px.xmin,
                  content_px.ymin,
                  BLI_rcti_size_x(&content_px),
                  std::max(BLI_rcti_size_y(&content_px), 0));
    }
    draw_layout_panels_backdrop(
        region, block->panel, radius, subpanel_backcolor, 0.0f, TearOffPass::Held);
    GPU_scissor(scissor_before[0], scissor_before[1], scissor_before[2], scissor_before[3]);
  }
  draw_tear_off_stack_marks(region, block, TearOffPass::Held);
  GPU_blend(GPU_BLEND_ALPHA);
  BLF_batch_draw_begin();
  widgetbase_draw_cache_begin();
}

/** The outline the editor draws around the box of an entry, the active one in its own color. */
static void active_outline_draw(const ARegion *region, const Block *block, const TearOffPass pass)
{
  const Panel &panel = *block->panel;
  float color_active[4], color_normal[4];
  theme::get_color_4fv(TH_PANEL_ACTIVE, color_active);
  theme::get_color_4fv(TH_PANEL_OUTLINE, color_normal);
  if (color_active[3] == 0.0f && color_normal[3] == 0.0f) {
    return;
  }
  /* As #panel_draw_border. */
  const float radius = theme::theme_get()->tui.panel_roundness * U.widget_unit * 0.5f /
                       block->aspect;

  /* An entry taller than what is in view is cut at the top and the bottom, as the content is. The
   * scrollbar is narrower than the margin out from the boxes, so it is not drawn over. */
  const rctf visible = content_visible_rect(block, true);
  if (visible.ymin >= visible.ymax) {
    return;
  }
  int scissor_prev[4];
  scissor_to(region, block, visible, scissor_prev);

  const int held = tear_off_stack_held(block);
  for (const int entry_index : block->tear_off_stack.index_range()) {
    const TearOffStackEntry &entry = block->tear_off_stack[entry_index];
    const LayoutPanelHeader *header = entry_header_find(panel, entry);
    const float *color = entry.is_active ? color_active : color_normal;
    if (header == nullptr || color[3] == 0.0f || !entry_in_pass(entry_index, held, pass)) {
      continue;
    }
    const rctf box = entry_box(block, *header);
    const rcti box_px = rect_to_pixelrect(region, block, &box);
    rctf box_pxf;
    BLI_rctf_rcti_copy(&box_pxf, &box_px);
    draw_roundbox_corner_set(CNR_ALL);
    draw_roundbox_4fv(&box_pxf, false, radius, color);
  }
  scissor_restore(scissor_prev);
}

void draw_tear_off_stack_overlay(const ARegion *region, const Block *block, const TearOffPass pass)
{
  if (block->handle == nullptr || block->panel == nullptr || block->tear_off_stack.is_empty()) {
    return;
  }
  GPU_blend(GPU_BLEND_ALPHA);
  active_outline_draw(region, block, pass);
  GPU_blend(GPU_BLEND_NONE);
}

}  // namespace blender::ui
