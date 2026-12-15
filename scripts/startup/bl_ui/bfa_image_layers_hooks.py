# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - paint layers: named draw slots in the Image Editor header and Image menu.
#
# Purpose: the layered image controls (layer dropdown in the header centre, "Layer" menu, New Layered, Import /
# Export OpenRaster, ...) must sit at exact places of the built-in layout (header centre, right before the Options
# dropdown, inside the Image menu). Python ``append`` cannot reach those places, so the built-in files call
# ``bfa_image_layers_hooks.draw("<slot>", layout, context)`` with ONE marked line at each place. While the paint
# layers code is an add-on (prototype) it fills the slots on register and empties them on unregister; when it is moved
# into the built-in modules the slot calls are replaced by the real drawing code and this file goes away.
#
# Invariants
# - Every slot is empty by default: with no add-on loaded the call draws nothing, so the built-in UI is exactly
#   Bforartists master / upstream Blender (tests assert ``is_empty()``).
# - A slot function never raises into the header: a failing function is reported once on the console and skipped,
#   so a bug in the add-on cannot break the editor header.
# - Image > Open is never replaced: it stays the upstream ``image.open`` entry (a slot there changed what three numbered
#   PNGs open as and lost the sidebar options).
#
# Slots (where the call sits, in ``bl_ui/space_image.py``)
#   editor_menus     end of IMAGE_MT_editor_menus.draw             the "Layer" menu next to Image / Brush
#   header_centre    IMAGE_HT_header.draw, before the spacer       layer dropdown, centred like the Grease Pencil one
#   header_overlay   IMAGE_HT_header.draw, after the overlay      Paint Over toggle + popover; Options stays far right
#   image_new        IMAGE_MT_image.draw, above "New"             New Layered
#   image_open_end   IMAGE_MT_image.draw, below "Open"            Import OpenRaster
#   image_save_end   IMAGE_MT_image.draw, below "Save a Copy"     Export OpenRaster
#   image_edit       IMAGE_MT_image.draw, after the transform     Convert to Layered Image, Flatten to Image
#   header_pulls     IMAGE_HT_header.draw, before header_overlay    the three Pull buttons + their settings arrow (round 14)
#   image_properties IMAGE_PT_image_properties.draw, first        readout + options of a layered image; a CLAIM (the
#                                                                 slot returns True) replaces template_image (round 14)

SLOTS = ("editor_menus", "header_centre", "header_pulls", "header_overlay", "image_new", "image_open_end",
         "image_save_end", "image_edit", "image_properties")

_slots = {name: [] for name in SLOTS}
_reported = set()


def add(slot, fn):
    """Register ``fn(layout, context)`` in a slot (an add-on's register)."""
    if fn not in _slots[slot]:
        _slots[slot].append(fn)


def remove(slot, fn):
    """Take ``fn`` out again (an add-on's unregister). Unknown functions are ignored."""
    if fn in _slots[slot]:
        _slots[slot].remove(fn)


def is_empty():
    """True when no slot has a function: the Image Editor looks exactly like without the feature."""
    return not any(_slots.values())


def draw(slot, layout, context):
    """Call the functions of a slot. Returns True when at least one of them returned a true value (a claim)."""
    claimed = False
    for fn in list(_slots[slot]):
        try:
            if fn(layout, context):
                claimed = True
        except Exception:
            if (slot, fn) not in _reported:
                _reported.add((slot, fn))
                import traceback
                traceback.print_exc()
    return claimed
