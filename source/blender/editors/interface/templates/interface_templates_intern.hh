/* SPDX-FileCopyrightText: 2023 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * Share between `interface/templates/` files.
 */

#pragma once

#include <string>

#include "BLI_function_ref.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "BKE_screen.hh"

#include "MEM_guardedalloc.h"

#include "RNA_access.hh"
#include "RNA_types.hh"

#include "UI_interface_c.hh"
#include "UI_interface_layout.hh"

#include "interface_intern.hh"

namespace blender {

struct bContext;

namespace ui {

#define CURVE_ZOOM_MAX (1.0f / 25.0f)
#define ERROR_LIBDATA_MESSAGE N_("Cannot edit external library data")

/* Defines for templateID/TemplateSearch. */
#define TEMPLATE_SEARCH_TEXTBUT_MIN_WIDTH (UI_UNIT_X * 4)
#define TEMPLATE_SEARCH_TEXTBUT_HEIGHT UI_UNIT_Y

struct RNAUpdateCb {
  PointerRNA ptr = {};
  PropertyRNA *prop;
};

static inline void rna_update_cb(bContext &C, const RNAUpdateCb &cb)
{
  /* we call update here on the pointer property, this way the
   * owner of the curve mapping can still define its own update
   * and notifier, even if the CurveMapping struct is shared. */
  RNA_property_update(&C, &const_cast<PointerRNA &>(cb.ptr), cb.prop);
}

static inline void rna_update_cb(bContext *C, void *arg_cb, void * /*arg*/)
{
  RNAUpdateCb *cb = static_cast<RNAUpdateCb *>(arg_cb);
  rna_update_cb(*C, *cb);
}

/* `interface_template.cc` */
int template_search_textbut_width(PointerRNA *ptr, PropertyRNA *name_prop);
int template_search_textbut_height();
/**
 * Add a block button for the search menu for templateID and templateSearch.
 */
void template_add_button_search_menu(const bContext *C,
                                     Layout &layout,
                                     Block *block,
                                     PointerRNA *ptr,
                                     PropertyRNA *prop,
                                     BlockCreateFunc block_func,
                                     void *block_argN,
                                     std::optional<StringRef> tip,
                                     const bool use_previews,
                                     const bool editable,
                                     const bool live_icon,
                                     ButtonArgNFree func_argN_free_fn,
                                     ButtonArgNCopy func_argN_copy_fn);
/** Variant that frees and copies \a block_argN based on its type, see #but_func_argN_free. */
template<typename T>
void template_add_button_search_menu(const bContext *C,
                                     Layout &layout,
                                     Block *block,
                                     PointerRNA *ptr,
                                     PropertyRNA *prop,
                                     BlockCreateFunc block_func,
                                     T *block_argN,
                                     std::optional<StringRef> tip,
                                     const bool use_previews,
                                     const bool editable,
                                     const bool live_icon)
{
  template_add_button_search_menu(C,
                                  layout,
                                  block,
                                  ptr,
                                  prop,
                                  block_func,
                                  block_argN,
                                  tip,
                                  use_previews,
                                  editable,
                                  live_icon,
                                  but_func_argN_free<T>,
                                  but_func_argN_copy<T>);
}

Block *template_common_search_menu(const bContext *C,
                                   ARegion *region,
                                   ButtonSearchUpdateFn search_update_fn,
                                   void *search_arg,
                                   ButtonHandleFunc search_exec_fn,
                                   void *active_item,
                                   ButtonSearchTooltipFn item_tooltip_fn,
                                   const int preview_rows,
                                   const int preview_cols,
                                   float scale);

/* -------------------------------------------------------------------- */
/** \name BFA - Tear-Off Menu/Panel: Stacks of Instanced Panels
 *
 * Modifiers, constraints, effects and the like have no panel of their own to tear off: their
 * templates add one instanced panel per entry to the region they're drawn in. The panel that calls
 * the template (the holder) is torn off instead, and in a tear-off the templates draw their
 * entries straight into the layout, through #instanced_stack_draw. See
 * `interface_template_instanced_stack.cc`.
 * \{ */

/** Whether the template must draw into \a layout itself, because it belongs to a tear-off. */
bool instanced_stack_is_inline(const Layout *layout);

/**
 * Remember which panel drew the template on the instanced panels of \a region, so a header of one
 * can tear off the holder. To be called after the template made or updated its panels.
 */
void instanced_stack_holder_stamp(const Layout *layout, ARegion *region);

/**
 * Draw the entries one after the other, each as a collapsible layout panel with its type's header
 * and body, then the sub-panel types. This doesn't touch the panels of the region. Only
 * `panel_idname` and `ptr` of the entries are read. \a type_setup runs on the panel type of each
 * entry, before anything reads it.
 */
void instanced_stack_draw(bContext *C,
                          Layout *layout,
                          Span<TearOffStackEntry> items,
                          FunctionRef<void(PanelType &)> type_setup = {});

/**
 * For the templates: #instanced_stack_draw for the entries of \a list. \a panel_id_func names the
 * panel type of one and \a ptr_make makes its pointer, both as the template does for the panels of
 * the region, so the draw functions get the same either way. \a include leaves out entries that
 * have no panel.
 */
template<typename T>
void instanced_stack_draw_list(bContext *C,
                               Layout *layout,
                               ListBaseT<T> *list,
                               ListPanelIDFromDataFunc panel_id_func,
                               FunctionRef<PointerRNA(T &)> ptr_make,
                               FunctionRef<bool(const T &)> include = {},
                               FunctionRef<void(PanelType &)> type_setup = {})
{
  Vector<TearOffStackEntry> items;
  if (list) {
    for (T &item : *list) {
      if (include && !include(item)) {
        continue;
      }
      /* The id function doesn't write the name for a type it doesn't know. */
      char panel_idname[MAX_NAME] = "";
      panel_id_func(&item, panel_idname);
      if (panel_idname[0] != '\0') {
        items.append({panel_idname, ptr_make(item)});
      }
    }
  }
  instanced_stack_draw(C, layout, items, type_setup);
}

/** \} */

}  // namespace ui
}  // namespace blender
