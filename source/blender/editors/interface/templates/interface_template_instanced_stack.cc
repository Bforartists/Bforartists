/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * BFA - Tear-Off Menu/Panel: stacks of instanced panels (modifiers, constraints, ...) in a
 * tear-off. See the declarations in `interface_templates_intern.hh`.
 */

#include <optional>
#include <string>
#include <utility>

#include "BKE_context.hh"
#include "BKE_screen.hh"

#include "BLI_listbase.hh"

#include "BLT_translation.hh"

#include "DNA_ID.h"

#include "RNA_access.hh"
#include "RNA_path.hh"

#include "UI_interface.hh"
#include "UI_interface_layout.hh"

#include "interface_intern.hh"
#include "interface_templates_intern.hh"

namespace blender::ui {

bool instanced_stack_is_inline(const Layout *layout)
{
  const Block *block = layout->block();
  return block && block->handle && block->handle->is_tear_off;
}

static void holder_stamp_recursive(Panel &panel, const char *holder_idname)
{
  panel.runtime->tear_off_holder_idname = holder_idname;
  for (Panel &child : panel.children) {
    holder_stamp_recursive(child, holder_idname);
  }
}

void instanced_stack_holder_stamp(const Layout *layout, ARegion *region)
{
  const Panel *holder = layout->root_panel();
  /* A panel with no type isn't a place a tear-off can draw, the entries then can't tear off. */
  const char *holder_idname = (holder && holder->type) ? holder->type->idname : "";
  for (Panel &panel : region->panels) {
    if (panel.type && (panel.type->flag & PANEL_TYPE_INSTANCED)) {
      holder_stamp_recursive(panel, holder_idname);
    }
  }
}

/**
 * The layout panels of an entry keep their state apart from the ones of other entries, and the key
 * follows the entry, not its place in the stack. It's the path from the owner, so the same name on
 * another object or bone is another entry. A renamed entry starts over, and so does an entry after
 * an undo that gave it another name.
 */
static std::string entry_states_idname(PointerRNA &ptr)
{
  std::string key = "tear_off_stack|";
  if (ptr.owner_id) {
    key += ptr.owner_id->name;
  }
  if (const std::optional<std::string> path = RNA_path_from_ID_to_struct(&ptr)) {
    key += "|" + *path;
  }
  return key;
}

/**
 * Draw one panel of an entry as a layout panel, then its sub-panels in its body.
 *
 * A temporary #Panel gives the draw callbacks what they expect from the one of a region: the
 * layout to draw in, and the entry as custom data. The data isn't owned by it.
 *
 * This does for an entry what #paneltype_draw_impl does for a panel type in a popover (header,
 * label, body, child types, each with its poll), so keep the two in step when one changes.
 */
static void entry_panel_draw(bContext *C,
                             Layout &parent,
                             PanelType *pt,
                             PointerRNA *entry_ptr,
                             const bool is_entry_root,
                             const bool show_grip)
{
  Panel *panel = BKE_panel_new(pt);
  panel->flag = ePanel_Flag(0);
  panel->runtime->custom_data_ptr = entry_ptr;

  /* The open state of the entry is the one the editor shows, the same data, so one follows the
   * other. Sub-panels, and an entry with no such property, keep a state of the tear-off. */
  PanelLayout panel_layout;
  if (is_entry_root && RNA_struct_find_property(entry_ptr, "show_expanded")) {
    panel_layout = parent.panel_prop(C, entry_ptr, "show_expanded");
  }
  else {
    panel_layout = parent.panel(C, pt->idname, pt->flag & PANEL_TYPE_DEFAULT_CLOSED);
  }

  if (Layout *header = panel_layout.header) {
    header->emboss_set(EmbossType::Emboss);
    if (pt->draw_header) {
      panel->layout = header;
      pt->draw_header(C, panel);
      panel->layout = nullptr;
    }
    /* A draw_header with a checkbox adds the label itself, see #paneltype_draw_impl. */
    if (pt->label[0] != '\0' && !layout_has_panel_label(header, pt)) {
      header->label(CTX_IFACE_(pt->translation_context, pt->label), ICON_NONE);
    }
    /* What the editor has at the end of a header: dragging it moves the entry in the stack, see
     * `interface_region_tear_off_stack.cc`. A label isn't a button, so a press falls through to
     * the header. */
    if (show_grip) {
      header->label("", ICON_GRIP);
    }
  }

  if (Layout *body = panel_layout.body) {
    if (pt->draw) {
      /* As the panel of a region has its root, see #paneltype_draw_impl. */
      panel->layout = tear_off_body_layout_add(body);
      pt->draw(C, panel);
      panel->layout = nullptr;
    }
    for (LinkData &link : pt->children) {
      PanelType *child_pt = static_cast<PanelType *>(link.data);
      if (child_pt->poll == nullptr || child_pt->poll(C, child_pt)) {
        entry_panel_draw(C, *body, child_pt, entry_ptr, false, false);
      }
    }
  }

  /* #BKE_panel_free doesn't free the custom data, and the entry's owner has it. */
  panel->runtime->custom_data_ptr = nullptr;
  BKE_panel_free(panel);
}

void instanced_stack_draw(bContext *C,
                          Layout *layout,
                          Span<TearOffStackEntry> items,
                          FunctionRef<void(PanelType &)> type_setup)
{
  Panel *root_panel = layout->root_panel();
  Block *block = layout->block();
  if (root_panel == nullptr) {
    return;
  }
  block->tear_off_stack.clear();
  const ARegion *region = CTX_wm_region(C);
  if (region == nullptr || region->runtime->type == nullptr) {
    return;
  }

  /* The entries that will show, to know whether there is a second one to move past. */
  Vector<std::pair<PanelType *, const TearOffStackEntry *>> shown;
  for (const TearOffStackEntry &item : items) {
    PanelType *pt = static_cast<PanelType *>(BLI_findstring(&region->runtime->type->paneltypes,
                                                            item.panel_idname.c_str(),
                                                            offsetof(PanelType, idname)));
    if (pt == nullptr) {
      continue;
    }
    if (type_setup) {
      type_setup(*pt);
    }
    if (pt->poll == nullptr || pt->poll(C, pt)) {
      shown.append({pt, &item});
    }
  }

  /* All entries share the block, and the panels of an entry set a handler function and a lock on
   * it that the buttons after them would keep, as the ones before them left them. A region has a
   * block for each panel. */
  const ButtonHandleFunc block_func = block->func;
  void *const block_func_arg1 = block->func_arg1;
  void *const block_func_arg2 = block->func_arg2;
  const bool block_lock = block->lock;
  const char *const block_lockstr = block->lockstr;

  /* Layout panels in the popup keep their state in the storage of the popup panel. */
  ListBaseT<LayoutPanelState> *const holder_states =
      root_panel->runtime->layout_panel_states_storage;

  for (const auto &[pt, item] : shown) {
    /* A copy: the buttons and headers of the entry copy the #PointerRNA by value, so nothing
     * refers to this one after the entry is drawn. */
    PointerRNA entry_ptr = item->ptr;

    Vector<TearOffStackEntry> &stack = block->tear_off_stack;
    stack.append({item->panel_idname, entry_ptr});
    TearOffStackEntry &entry = stack.last();
    entry.can_reorder = pt->reorder != nullptr && shown.size() > 1;
    if (pt->active_property[0] != '\0' &&
        RNA_struct_find_property(&entry_ptr, pt->active_property))
    {
      entry.is_active = RNA_boolean_get(&entry_ptr, pt->active_property);
    }

    root_panel->runtime->layout_panel_states_storage = &popup_persistent_layout_panel_states(
        entry_states_idname(entry_ptr));
    entry_panel_draw(C, *layout, pt, &entry_ptr, true, entry.can_reorder);

    block->func = block_func;
    block->func_arg1 = block_func_arg1;
    block->func_arg2 = block_func_arg2;
    block->lock = block_lock;
    block->lockstr = block_lockstr;
  }

  root_panel->runtime->layout_panel_states_storage = holder_states;
}

}  // namespace blender::ui
