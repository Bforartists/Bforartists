/* SPDX-FileCopyrightText: 2024 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edinterface
 *
 * Template for building the panel layout for the active object's modifiers.
 */

#include "BKE_context.hh"
#include "BKE_modifier.hh"
#include "BKE_screen.hh"

#include "BLI_listbase.hh"

#include "ED_object.hh"

#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "UI_interface.hh"
#include "UI_interface_layout.hh"
#include "interface_templates_intern.hh" /* BFA - Tear-Off Menu/Panel: instanced stacks. */

namespace blender::ui {

static void modifier_panel_id(void *md_link, char *r_name)
{
  ModifierData *md = static_cast<ModifierData *>(md_link);
  BKE_modifier_type_panel_id(md->type, r_name);
}

void template_modifiers(Layout *layout, bContext *C)
{
  /* BFA - Tear-Off Menu/Panel: a tear-off draws the entries itself, the region's panels are the
   * editor's. */
  if (instanced_stack_is_inline(layout)) {
    Object *ob = ed::object::context_active_object(C);
    instanced_stack_draw_list<ModifierData>(
        C,
        layout,
        ob ? &ob->modifiers : nullptr,
        modifier_panel_id,
        [&](ModifierData &md) { return RNA_pointer_create_id_subdata(ob->id, RNA_Modifier, &md); },
        [](const ModifierData &md) {
          return BKE_modifier_get_info(md.type)->panel_register != nullptr;
        });
    return;
  }

  ARegion *region = CTX_wm_region(C);

  Object *ob = ed::object::context_active_object(C);
  ListBaseT<ModifierData> *modifiers = &ob->modifiers;

  const bool panels_match = panel_list_matches_data(region, modifiers, modifier_panel_id);

  if (!panels_match) {
    panels_free_instanced(C, region);
    for (ModifierData &md : *modifiers) {
      const ModifierTypeInfo *mti = BKE_modifier_get_info(md.type);
      if (mti->panel_register == nullptr) {
        continue;
      }

      char panel_idname[MAX_NAME];
      modifier_panel_id(&md, panel_idname);

      /* Create custom data RNA pointer. */
      PointerRNA *md_ptr = MEM_new<PointerRNA>(__func__);
      *md_ptr = RNA_pointer_create_id_subdata(ob->id, RNA_Modifier, &md);

      panel_add_instanced(C, region, &region->panels, panel_idname, md_ptr);
    }
  }
  else {
    /* Assuming there's only one group of instanced panels, update the custom data pointers. */
    Panel *panel = region->panels.first();
    for (ModifierData &md : *modifiers) {
      const ModifierTypeInfo *mti = BKE_modifier_get_info(md.type);
      if (mti->panel_register == nullptr) {
        continue;
      }

      /* Move to the next instanced panel corresponding to the next modifier. */
      while ((panel->type == nullptr) || !(panel->type->flag & PANEL_TYPE_INSTANCED)) {
        panel = panel->next;
        BLI_assert(panel !=
                   nullptr); /* There shouldn't be fewer panels than modifiers with UIs. */
      }

      PointerRNA *md_ptr = MEM_new<PointerRNA>(__func__);
      *md_ptr = RNA_pointer_create_id_subdata(ob->id, RNA_Modifier, &md);
      panel_custom_data_set(panel, md_ptr);

      panel = panel->next;
    }
  }
  /* BFA - Tear-Off Menu/Panel: an entry's header tears off the stack, which is this panel. */
  instanced_stack_holder_stamp(layout, region);
}

}  // namespace blender::ui
