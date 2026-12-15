/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * BFA - paint layers (research prototype): the layer tree of a layered image, drawn like the
 * Grease Pencil layer tree (interface_template_grease_pencil_layer_tree.cc, which this file
 * follows on purpose: when that one changes in a merge, look here too).
 *
 * `template_bfa_image_layer_tree(image)` draws one row per layer or group, top of the stack first:
 *   - name (double click renames), a group has the expand arrow and the group icon,
 *   - on the right: reference, visible, locked toggles (properties of #BfaPaintLayer, so a click
 * is one normal property undo step),
 *   - click activates, drag and drop reorders and moves into groups (one undo step per drop, done
 *     by #ed::image_layers::move_node_action), the context menu is the Python menu
 *     BFAPL_MT_layer_context_menu of the Layers add-on.
 * #delete_item answers X / Delete over a row, but no key is bound to `ui.view_item_delete` in the
 * Bforartists keymap yet (the Grease Pencil tree has the same unused handler); the Delete entry of
 * the context menu is the way. Kept so the tree stays close to the Grease Pencil one.
 * The data is the stack of FORMAT.md, read through #ed::image_layers::stack_read, so groups,
 * nesting and the inherited hidden/locked state match what the flatten and the GPU drawing use.
 * The tree is rebuilt at every redraw; the items keep an index into the stack and an edit re-reads
 * the stack.
 *
 * Merge note: registered by one declaration in UI_interface_c.hh, one CMake entry and one function
 * in rna_ui_api.cc. If those are lost the Python panel fails with "no
 * template_bfa_image_layer_tree".
 */

#include "BKE_context.hh"

#include "BLT_translation.hh"

#include "DEG_depsgraph.hh"

#include "DNA_image_types.h"
#include "DNA_windowmanager_types.h"

#include "UI_interface.hh"
#include "UI_interface_layout.hh"
#include "UI_tree_view.hh"

#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "ED_image_bfa_layers.hh"
#include "ED_undo.hh"

#include "interface_intern.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include <fmt/format.h>

namespace blender::ui {
namespace bfa_image_layers {

namespace il = blender::ed::image_layers;

/** What an item needs to know about the stack at build time; edits re-read the stack. */
struct EntryInfo {
  Image *image = nullptr;
  /** The layer's own image, null for a group: what identifies a layer across redraws. */
  Image *layer_image = nullptr;
  int index = 0;
  std::string name;
  bool is_group = false;
  /** Effective state of the group the entry is in (what the entry inherits). */
  il::EffectiveParams inherited;
  /** The entry's own effective state, to dim a hidden or locked name. */
  il::EffectiveParams effective;
  bool has_parent = false;
};

static PointerRNA layer_pointer(Image &image, const int index)
{
  return RNA_pointer_create_discrete(
      &image.id, RNA_BfaPaintLayer, il::layer_group_at(&image, index));
}

class LayerTreeView : public AbstractTreeView {
 public:
  explicit LayerTreeView(Image &image) : image_(image) {}

  void build_tree() override;

  Image &image_;
};

class LayerNodeDropTarget : public TreeViewItemDropTarget {
  Image &image_;
  const int index_;
  const std::string name_;
  const bool target_is_group_;

 public:
  LayerNodeDropTarget(AbstractTreeViewItem &item, const EntryInfo &info, DropBehavior behavior)
      : TreeViewItemDropTarget(item, behavior),
        image_(*info.image),
        index_(info.index),
        name_(info.name),
        target_is_group_(info.is_group)
  {
  }

  bool can_drop(const wmDrag &drag, const char ** /*r_disabled_hint*/) const override
  {
    if (drag.type != WM_DRAG_BFA_IMAGE_LAYER) {
      return false;
    }
    const wmDragBfaImageLayer *data = static_cast<const wmDragBfaImageLayer *>(drag.poin);
    if (data->image != &image_) {
      return false;
    }
    /* Dry run on a copy: refuses the node itself and anything inside it (a group into its child).
     */
    il::Stack stack;
    return il::stack_read(&image_, stack) &&
           il::node_move(stack, data->index, index_, il::NodeDrop::Above);
  }

  std::string drop_tooltip(const DragInfo &drag_info) const override
  {
    const wmDragBfaImageLayer *data = static_cast<const wmDragBfaImageLayer *>(
        drag_info.drag_data.poin);
    il::Stack stack;
    std::string drag_name = "layer";
    const char *node_type = "layer";
    if (il::stack_read(&image_, stack) && data->index >= 0 &&
        data->index < int(stack.layers.size()))
    {
      drag_name = stack.layers[data->index].name;
      node_type = stack.layers[data->index].is_group ? "group" : "layer";
    }
    switch (drag_info.drop_location) {
      case DropLocation::Into:
        return fmt::format(fmt::runtime(TIP_("Move {} {} into {}")), node_type, drag_name, name_);
      case DropLocation::Before:
        return fmt::format(fmt::runtime(TIP_("Move {} {} above {}")), node_type, drag_name, name_);
      case DropLocation::After:
        return fmt::format(fmt::runtime(TIP_("Move {} {} below {}")), node_type, drag_name, name_);
      default:
        break;
    }
    return "";
  }

  bool on_drop(bContext *C, const DragInfo &drag_info) const override
  {
    const wmDragBfaImageLayer *data = static_cast<const wmDragBfaImageLayer *>(
        drag_info.drag_data.poin);
    il::NodeDrop where;
    switch (drag_info.drop_location) {
      case DropLocation::Into:
        where = il::NodeDrop::Into;
        break;
      case DropLocation::Before:
        /* The list shows the top of the stack first: dropping above means later in the stack. */
        where = il::NodeDrop::Above;
        break;
      case DropLocation::After:
        where = il::NodeDrop::Below;
        break;
      default:
        return false;
    }
    return il::move_node_action(C, &image_, data->index, index_, where, nullptr);
  }
};

class LayerViewItemDragController : public AbstractViewItemDragController {
  Image &image_;
  const int index_;

 public:
  LayerViewItemDragController(LayerTreeView &tree_view, Image &image, const int index)
      : AbstractViewItemDragController(tree_view), image_(image), index_(index)
  {
  }

  std::optional<eWM_DragDataType> get_drag_type() const override
  {
    return WM_DRAG_BFA_IMAGE_LAYER;
  }

  void *create_drag_data() const override
  {
    wmDragBfaImageLayer *drag_data = MEM_new_zeroed<wmDragBfaImageLayer>(__func__);
    drag_data->image = &image_;
    drag_data->index = index_;
    return drag_data;
  }

  /* No activation here: the move makes the dragged node active as part of its own undo step
   * (move_node_action), so one Ctrl+Z undoes the whole drag and nothing is written when a drag
   * starts and is then cancelled. */
};

/** Common part of the layer row and the group row. */
class EntryViewItem : public AbstractTreeViewItem {
 public:
  EntryViewItem(const EntryInfo &info) : info_(info)
  {
    this->label_ = info.name;
    /* BFA - paint layers (round 9): Ctrl+click toggles, Shift+click selects a range, like the node interface and shape key
     * trees (UI_OT_view_item_select, `allow_multiselect_items`). Lost: one layer can be selected at a time. */
    this->select_on_click_set();
  }

  /** The selection of the list is the optional layer key `selected` (no undo step, no stale flat); the active layer
   * counts as selected. */
  std::optional<bool> should_be_selected() const override
  {
    PointerRNA ptr = layer_pointer(*info_.image, info_.index);
    return RNA_boolean_get(&ptr, "select") || this->is_active();
  }

  void set_selected(const bContext &C, const bool select) override
  {
    /* BFA - paint layers (fix round 8, range select): a Shift+click range visits every row of the tree, also the rows of a
     * COLLAPSED group, which the user cannot see. Selecting those would make "Merge Selected" (and every other action on
     * the selection) take hidden rows one by one. A collapsed group inside a range counts as the group: the group row is
     * selected (it is visible) and acts once, with all its layers (#selection_roots lets a selected group cover its
     * children). So a row with a collapsed ancestor is never SELECTED by the range or by a click; clearing still reaches it.
     * Lost if reverted: Merge Selected after a range over a collapsed group merges the hidden layers too. */
    if (select) {
      for (AbstractTreeViewItem *p = const_cast<EntryViewItem *>(this)->get_parent(); p != nullptr; p = p->get_parent()) {
        if (p->is_collapsed()) {
          return;
        }
      }
    }
    /* BFA - end */
    AbstractViewItem::set_selected(C, select);
    PointerRNA ptr = layer_pointer(*info_.image, info_.index);
    if (RNA_boolean_get(&ptr, "select") != select) {
      RNA_boolean_set(&ptr, "select", select);
    }
  }

  std::optional<bool> should_be_active() const override
  {
    il::Stack stack;
    if (!il::stack_read(info_.image, stack)) {
      return {};
    }
    return stack.active == info_.index;
  }

  void on_activate(bContext &C) override
  {
    PointerRNA layers_ptr = RNA_pointer_create_discrete(
        &info_.image->id, RNA_BfaPaintLayers, info_.image);
    PropertyRNA *prop = RNA_struct_find_property(&layers_ptr, "active_index");
    RNA_property_int_set(&layers_ptr, prop, info_.index);
    RNA_property_update(&C, &layers_ptr, prop);
    il::note_row_activation(); /* BFA - a drag that follows takes this step back, see move_node_action */
    ED_undo_push(&C, "Active Paint Layer");
  }

  /* Items are matched across redraws by what they are, not by their label: the layer image (a
   * group has none, it is matched by its position) survives a rename, and two layers may share a
   * name. This keeps the open/closed and rename state of a row. */
  bool matches_single(const AbstractTreeViewItem &other) const override
  {
    const EntryViewItem *o = dynamic_cast<const EntryViewItem *>(&other);
    if (o == nullptr || o->info_.image != info_.image || o->info_.is_group != info_.is_group) {
      return false;
    }
    return info_.is_group ? o->info_.index == info_.index :
                            o->info_.layer_image == info_.layer_image;
  }

  bool supports_renaming() const override
  {
    return !ID_IS_LINKED(&info_.image->id);
  }

  bool rename(const bContext &C, StringRefNull new_name) override
  {
    PointerRNA ptr = layer_pointer(*info_.image, info_.index);
    PropertyRNA *prop = RNA_struct_find_property(&ptr, "name");
    RNA_property_string_set(&ptr, prop, new_name.c_str());
    RNA_property_update(&const_cast<bContext &>(C), &ptr, prop);
    ED_undo_push(&const_cast<bContext &>(C), "Rename Paint Layer");
    return true;
  }

  StringRef get_rename_string() const override
  {
    return info_.name;
  }

  void build_context_menu(bContext &C, Layout &layout) const override
  {
    /* The menu acts on the active layer (like the Grease Pencil one). A right click on another
     * row has already activated it (#on_activate, one "Active Paint Layer" undo step); nothing is
     * written here, this runs on every redraw of the menu. */
    MenuType *mt = WM_menutype_find("BFAPL_MT_layer_context_menu", true);
    if (!mt) {
      return;
    }
    menutype_draw(&C, mt, &layout);
  }

  void delete_item(bContext *C) override
  {
    PointerRNA props = WM_operator_properties_create("IMAGE_OT_bfa_layer_delete");
    RNA_string_set(&props, "image", info_.image->id.name + 2);
    /* BFA - paint layers (round 10): Delete over a selected row deletes the whole selection (index -1), over another row
     * that row only. Lost: the key deletes the row under the mouse only. */
    RNA_int_set(&props, "index", this->should_be_selected().value_or(false) ? -1 : info_.index);
    /* BFA - end */
    WM_operator_name_call(
        C, "IMAGE_OT_bfa_layer_delete", wm::OpCallContext::ExecDefault, &props, nullptr);
    WM_operator_properties_free(&props);
  }

  std::unique_ptr<AbstractViewItemDragController> create_drag_controller() const override
  {
    return std::make_unique<LayerViewItemDragController>(
        static_cast<LayerTreeView &>(get_tree_view()), *info_.image, info_.index);
  }

 protected:
  EntryInfo info_;

  /** The name, dimmed when the entry is locked or hidden (itself or through a group). */
  void build_name(Layout &row, const int icon)
  {
    Button *but = uiItemL_ex(&row, info_.name.c_str(), icon, false, false);
    if (ID_IS_LINKED(&info_.image->id)) {
      button_flag_enable(but, BUT_DISABLED);
    }
    else if (info_.effective.locked || !info_.effective.visible) {
      button_disable(but,
                     info_.is_group ? "Group is locked or not visible" :
                                      "Layer is locked or not visible");
    }
  }

  /** reference, visible, locked: one property button each, icon only. */
  void build_toggles(Layout &row)
  {
    PointerRNA ptr = layer_pointer(*info_.image, info_.index);

    Layout *sub = &row.row(true);
    /* BFA - paint layers (round 14): a clear two state toggle like the eye and the lock. Two icons: the reference icon when the
     * layer is a reference (shown, left out of the picture, not paintable), the layered-paint icon when it is a normal paint
     * layer. Fix round 9 item 10: a click changes THAT layer only, also on a selected row (eye and lock still share the selection);
     * turning Reference OFF also unlocks that one layer (a pulled layer is a LOCKED reference layer: off must leave a paintable
     * layer), see #selection_share_reference. One undo step (the button's own). Lost if reverted: one dimmed icon that users did not read as a toggle. */
    const bool is_reference = RNA_boolean_get(&ptr, "reference");
    sub->prop(&ptr, "reference", ITEM_R_ICON_ONLY, std::nullopt, is_reference ? ICON_IMAGE_REFERENCE : ICON_IMAGE_LAYERED_PAINT);
    {
      Button *rbut = sub->block()->last_but();
      Image *image = info_.image;
      const int index = info_.index;
      if (rbut != nullptr) {
        button_func_set(rbut, [image, index](bContext &C) { il::selection_share_reference(&C, image, index); });
      }
    }
    /* BFA - end */

    sub = &row.row(true);
    sub->active_set(info_.inherited.visible);
    sub->prop(&ptr, "visible", ITEM_R_ICON_ONLY, std::nullopt, ICON_NONE);
    this->share_with_selection(*sub, false);

    sub = &row.row(true);
    sub->active_set(!info_.inherited.locked);
    sub->prop(&ptr, "locked", ITEM_R_ICON_ONLY, std::nullopt, ICON_NONE);
    this->share_with_selection(*sub, true);
  }

  /* BFA - paint layers (round 10): the eye or the lock of a SELECTED row sets the same state on every selected row, in the
   * undo step of the click (the function runs after the property was set and before the button's undo push). A click on a
   * row that is not selected changes that row only. Lost: the toggles change one row, whatever is selected. */
  void share_with_selection(Layout &sub, const bool lock)
  {
    Button *but = sub.block()->last_but();
    if (but == nullptr) {
      return;
    }
    Image *image = info_.image;
    const int index = info_.index;
    button_func_set(but, [image, index, lock](bContext &C) {
      il::selection_share_toggle(&C, image, index, lock);
    });
  }
  /* BFA - end */
};

class LayerViewItem : public EntryViewItem {
 public:
  using EntryViewItem::EntryViewItem;

  void build_row(Layout &row) override
  {
    build_name(row, ICON_IMAGE_DATA);
    Layout &sub = row.row(true);
    sub.use_property_decorate_set(false);
    build_toggles(sub);
  }

  bool supports_collapsing() const override
  {
    return false;
  }

  std::unique_ptr<TreeViewItemDropTarget> create_drop_target() override
  {
    return std::make_unique<LayerNodeDropTarget>(*this, info_, DropBehavior::Reorder);
  }
};

class LayerGroupViewItem : public EntryViewItem {
 public:
  using EntryViewItem::EntryViewItem;

  void build_row(Layout &row) override
  {
    build_name(row, ICON_GROUP);
    Layout &sub = row.row(true);
    sub.use_property_decorate_set(false);
    build_toggles(sub);
  }

  std::optional<bool> should_be_collapsed() const override
  {
    PointerRNA ptr = layer_pointer(*info_.image, info_.index);
    return !RNA_boolean_get(&ptr, "expanded");
  }

  bool set_collapsed(const bool collapsed) override
  {
    if (!AbstractTreeViewItem::set_collapsed(collapsed)) {
      return false;
    }
    PointerRNA ptr = layer_pointer(*info_.image, info_.index);
    RNA_boolean_set(&ptr, "expanded", !collapsed);
    return true;
  }

  void on_collapse_change(bContext &C, const bool /*is_collapsed*/) override
  {
    /* The property update sends the notifiers; no undo step, like the Grease Pencil groups. */
    PointerRNA ptr = layer_pointer(*info_.image, info_.index);
    RNA_property_update(&C, &ptr, RNA_struct_find_property(&ptr, "expanded"));
  }

  std::unique_ptr<TreeViewItemDropTarget> create_drop_target() override
  {
    return std::make_unique<LayerNodeDropTarget>(*this, info_, DropBehavior::ReorderAndInsert);
  }
};

void LayerTreeView::build_tree()
{
  il::Stack stack;
  if (!il::stack_read(&image_, stack)) {
    return;
  }
  const Vector<il::EffectiveParams> eff = stack.effective_params();
  /* Open groups while walking the storage backwards: a group follows its children there, so it is
   * met first and its children belong to it until a node of the same or a lower level shows up. */
  struct Open {
    int level;
    TreeViewItemContainer *container;
  };
  Vector<Open> open;
  for (int i = int(stack.layers.size()) - 1; i >= 0; i--) {
    const il::Layer &l = stack.layers[i];
    while (!open.is_empty() && open.last().level >= l.level) {
      open.remove_last();
    }
    TreeViewItemContainer &parent = open.is_empty() ? static_cast<TreeViewItemContainer &>(*this) :
                                                      *open.last().container;
    EntryInfo info;
    info.image = &image_;
    info.index = i;
    info.layer_image = l.image;
    info.name = l.name;
    info.is_group = l.is_group;
    info.effective = eff[i];
    const int parent_index = stack.parent_of(i);
    info.has_parent = parent_index >= 0;
    if (info.has_parent) {
      info.inherited = eff[parent_index];
    }
    if (l.is_group) {
      LayerGroupViewItem &item = parent.add_tree_item<LayerGroupViewItem>(info);
      open.append({l.level, &item});
    }
    else {
      parent.add_tree_item<LayerViewItem>(info);
    }
  }
}

}  // namespace bfa_image_layers

void template_bfa_image_layer_tree(Layout *layout, bContext *C, PointerRNA *image_ptr)
{
  Image *image = static_cast<Image *>(image_ptr->data);
  if (image == nullptr || !ed::image_layers::is_layered(image)) {
    return;
  }

  Block *block = layout->block();

  AbstractTreeView *tree_view = block_add_view(
      *block, "Paint Layer Tree View", std::make_unique<bfa_image_layers::LayerTreeView>(*image));
  tree_view->set_context_menu_title("Paint Layer");
  tree_view->allow_multiselect_items(); /* BFA - paint layers (round 9) */
  /* BFA - paint layers (round 8): two rows more than before (was 6), so the side button column (add, group, duplicate,
   * delete, merge, move up / down) fits without clipping at UI scale 1.0 and 1.5. Lost: the buttons are cut off. */
  tree_view->set_default_rows(8);
  /* BFA - end */

  TreeViewBuilder::build_tree_view(*C, *tree_view, *layout);
}

}  // namespace blender::ui
