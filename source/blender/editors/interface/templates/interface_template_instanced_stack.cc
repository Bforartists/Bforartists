/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * BFA - Tear-Off Menu/Panel: stacks of instanced panels (modifiers, constraints, ...) in a
 * tear-off. See the declarations in `interface_templates_intern.hh` and `UI_interface_c.hh`.
 */

#include <algorithm>
#include <optional>
#include <string>
#include <utility>

#include "BKE_context.hh"
#include "BKE_screen.hh"

#include "BLI_listbase.hh"
#include "BLI_math_base_c.hh"

#include "BLT_translation.hh"

#include "DNA_ID.h"
#include "DNA_anim_types.h"

#include "RNA_access.hh"
#include "RNA_path.hh"
#include "RNA_prototypes.hh"

#include "UI_interface.hh"
#include "UI_interface_layout.hh"

#include "interface_intern.hh"
#include "interface_templates_intern.hh"

namespace blender::ui {

/* BFA - Tear-Off Menu/Panel: a space of an exact height in pixels, which #Layout::separator can't
 * give, for the paddings of the entries of a stack to be the ones of a region's panels. */
void tear_off_space_add(Layout *layout, const int height)
{
  if (height <= 0) {
    return;
  }
  Layout *const layout_prev = layout->block()->curlayout;
  block_layout_set_current(layout->block(), layout);
  uiDefBut(layout->block(), ButtonType::Sepr, "", 0, 0, height, height, nullptr, 0.0, 0.0, "");
  block_layout_set_current(layout->block(), layout_prev);
}

/* BFA - Tear-Off Menu/Panel: the same for a space of an exact width in a row, for the room of the
 * arrow and the grip in the header of an entry. */
void tear_off_space_x_add(Layout *layout, const int width)
{
  if (width <= 0) {
    return;
  }
  Layout *const layout_prev = layout->block()->curlayout;
  block_layout_set_current(layout->block(), layout);
  uiDefBut(layout->block(), ButtonType::Sepr, "", 0, 0, width, 0, nullptr, 0.0, 0.0, "");
  block_layout_set_current(layout->block(), layout_prev);
}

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
    /* A linked and a local ID can have the same name. */
    if (ptr.owner_id->lib) {
      key += "|lib:" + std::to_string(uintptr_t(ptr.owner_id->lib));
    }
  }
  if (const std::optional<std::string> path = RNA_path_from_ID_to_struct(&ptr)) {
    key += "|" + *path;
  }
  else if (ptr.data) {
    /* No path, as for the modifiers of an F-curve: the owner has many, so the data is the key. It
     * starts over when the data is made new, as by an undo. */
    key += "|data:" + std::to_string(uintptr_t(ptr.data));
  }
  return key;
}

/** How many panels the type has with its children, the bits it takes in an expand flag. */
static int panel_type_count(const PanelType *pt)
{
  int count = 1;
  for (const LinkData &link : pt->children) {
    count += panel_type_count(static_cast<const PanelType *>(link.data));
  }
  return count;
}

/**
 * Draw one panel of an entry as a layout panel, then its sub-panels in its body.
 *
 * A temporary #Panel gives the draw callbacks what they expect from the one of a region: the
 * layout to draw in, and the entry as custom data. The data isn't owned by it.
 *
 * This does for an entry what #paneltype_draw_impl does for a panel type in a popover (header,
 * label, body, child types, each with its poll), so keep the two in step when one changes.
 *
 * The sizes are the ones of the panels of a region (see #ed_panel_draw): a header that is
 * #PNL_HEADER high with the row in it, #uiStyle::panelspace above and below what the panel draws,
 * and the sub-panels one under the other with no gap. \a parent has no space between its items,
 * as the spaces are made here.
 */
static void entry_panel_draw(bContext *C,
                             Layout &parent,
                             PanelType *pt,
                             PointerRNA *entry_ptr,
                             TearOffStackEntry *entry_root,
                             int &bit_index,
                             const bool is_first,
                             std::optional<short> &expand_flag)
{
  Panel *panel = BKE_panel_new(pt);
  panel->flag = ePanel_Flag(0);
  panel->runtime->custom_data_ptr = entry_ptr;

  /* The tear-off keeps its own open state for each panel, so the editor can have an entry closed
   * while the floating stack has it open. Where it has none yet, it starts from the editor's: the
   * bit of this panel in the expand flag of the entry, in depth first order. */
  const int bit = bit_index++;
  ListBaseT<LayoutPanelState> *states = parent.root_panel()->runtime->layout_panel_states_storage;
  const auto state_find = [&]() -> LayoutPanelState * {
    for (LayoutPanelState &state : *states) {
      if (STREQ(state.idname, pt->idname)) {
        return &state;
      }
    }
    return nullptr;
  };
  bool default_closed = pt->flag & PANEL_TYPE_DEFAULT_CLOSED;
  /* The entry has the flag for all of its panels, and only its type reads it. */
  if (entry_root && pt->get_list_data_expand_flag) {
    expand_flag = pt->get_list_data_expand_flag(C, panel);
  }
  if (state_find() == nullptr && expand_flag && bit < 16) {
    default_closed = !(*expand_flag & (1 << bit));
  }

  const uiStyle *style = style_get_dpi();
  int pad_top, pad_bottom, gap;
  tear_off_stack_header_pads(&pad_top, &pad_bottom, &gap);
  if (entry_root && !is_first) {
    tear_off_space_add(&parent, gap);
  }
  tear_off_space_add(&parent, pad_top);
  /* Only the headers made here get the arrow of a region's panel, see #Layout::panel_prop. */
  Block *block = parent.block();
  block->tear_off_stack_panel_next = true;
  PanelLayout panel_layout = parent.panel(C, pt->idname, default_closed);
  block->tear_off_stack_panel_next = false;
  block->tear_off_stack_panels.append({state_find(), entry_root == nullptr});
  if (entry_root) {
    entry_root->state = state_find();
  }

  if (Layout *header = panel_layout.header) {
    header->emboss_set(EmbossType::Emboss);
    if (pt->draw_header) {
      /* A region lays out the header of a type that expands in a row that spaces its items. */
      panel->layout = (entry_root && (pt->flag & PANEL_TYPE_HEADER_EXPAND)) ? &header->row(false) :
                                                                              header;
      pt->draw_header(C, panel);
      panel->layout = nullptr;
    }
    /* A draw_header with a checkbox adds the label itself, see #paneltype_draw_impl. */
    if (pt->label[0] != '\0' && !layout_has_panel_label(header, pt)) {
      /* A region draws the title of a sub-panel a pixel in from where a label starts. */
      if (!entry_root) {
        tear_off_space_x_add(header, std::max(round_fl_to_int(0.05f * UI_UNIT_X), 1));
      }
      header->label(CTX_IFACE_(pt->translation_context, pt->label), ICON_NONE);
    }
    /* The room a region leaves at the end of the header, for the grip that drags the entry in the
     * stack. It is drawn with the box of the entry, see #draw_tear_off_stack_backdrop, and a press
     * on it goes to the header. The box is out from the layout of the popup by a margin. */
    if (entry_root) {
      tear_off_space_x_add(header, 2 * style->panelspace - tear_off_stack_layout_gap());
    }
  }

  /* The sub-panels that show. */
  Vector<PanelType *> children;
  for (LinkData &link : pt->children) {
    PanelType *child_pt = static_cast<PanelType *>(link.data);
    if (panel_layout.body == nullptr || child_pt->poll == nullptr || child_pt->poll(C, child_pt)) {
      children.append(child_pt);
    }
  }

  Layout *body = panel_layout.body;
  if (body == nullptr) {
    /* What is under the row in the header. */
    tear_off_space_add(&parent, pad_bottom);
    /* The editor has the bits of the panels of a closed panel too. */
    for (PanelType *child_pt : children) {
      bit_index += panel_type_count(child_pt);
    }
  }
  else {
    /* What is under the header row, and the top margin of the body, less the space that is
     * between the items of the body anyway. */
    tear_off_space_add(body, pad_bottom + style->panelspace - style->templatespace);

    bool draw_ends_with_header = false;
    if (pt->draw) {
      /* As the panel of a region has its root, see #paneltype_draw_impl. */
      Layout *draw_layout = tear_off_body_layout_add(tear_off_stack_indent_add(body));
      panel->layout = draw_layout;
      pt->draw(C, panel);
      panel->layout = nullptr;
      draw_ends_with_header = uiLayoutEndsWithPanelHeader(*draw_layout);
    }
    /* The bottom margin, as a region leaves it unless a header ends what the panel draws. It is
     * the top of the sub-panels where there are any. */
    const int bottom_margin = draw_ends_with_header ? 0 : style->panelspace - style->templatespace;
    if (children.is_empty()) {
      tear_off_space_add(body, bottom_margin);
    }
    else {
      Layout &children_layout = *tear_off_stack_column_add(body);
      tear_off_space_add(&children_layout, bottom_margin);
      for (PanelType *child_pt : children) {
        if (child_pt->poll == nullptr || child_pt->poll(C, child_pt)) {
          entry_panel_draw(
              C, children_layout, child_pt, entry_ptr, nullptr, bit_index, false, expand_flag);
        }
        else {
          bit_index += panel_type_count(child_pt);
        }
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
  block->tear_off_stack_panels.clear();
  /* The layout the caller goes on with after the stack. */
  Layout *const layout_prev = block->curlayout;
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

  /* The spaces between the rows of a region's panel are made by hand, so there are none between
   * the items of the stack. */
  Layout &stack_layout = *tear_off_stack_column_add(layout);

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
    int bit_index = 0;
    std::optional<short> expand_flag;
    entry_panel_draw(
        C, stack_layout, pt, &entry_ptr, &entry, bit_index, stack.size() == 1, expand_flag);

    block->func = block_func;
    block->func_arg1 = block_func_arg1;
    block->func_arg2 = block_func_arg2;
    block->lock = block_lock;
    block->lockstr = block_lockstr;
  }

  root_panel->runtime->layout_panel_states_storage = holder_states;
  block_layout_set_current(block, layout_prev);
}

void instanced_stack_draw_fmodifiers(bContext *C,
                                     Layout *layout,
                                     ID *owner_id,
                                     ListBaseT<FModifier> *fmodifiers,
                                     ListPanelIDFromDataFunc panel_id_func)
{
  instanced_stack_draw_list<FModifier>(C, layout, fmodifiers, panel_id_func, [&](FModifier &fcm) {
    return RNA_pointer_create_discrete(owner_id, RNA_FModifier, &fcm);
  });
}

}  // namespace blender::ui
