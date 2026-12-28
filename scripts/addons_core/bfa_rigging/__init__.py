# SPDX-License-Identifier: GPL-2.0-or-later
"""Rigging Kit (prototype): drag an armature asset from the asset shelf onto a socket, a mesh or a group of objects; it is built on release, or the adjust mode opens (#7178 rounds 3 and 4, #7288).

Modules: entry (the way in: Add > Armature > Rig from Assets, the header button, menu, display options), tool (the two tools, Build Rig from Assets and Make Armature Asset, and the life
of the session), editor (the handles: drag, select, snap, keys), overlay (what the tools draw, the guide and its buttons), hint (the words of the guide), prefs_aa (anti-aliasing as the
preferences say), heard (what the operators of the guide's buttons report), adjust (the session and Build/Apply), adjust_ui (operators and the panel family), keep (what waits for Build is stored in the file), mirror (X-Axis Mirror for assets,
removing an asset), picture (the asset's picture), shelf (our asset shelf, Armature Edit Mode only), drop (the modal drop operator),
bias, guess, limb, proxy, tube, placement, attach, restore (a failed or removed build leaves the scene as it was), build, contract, refit, tile, partedit and partedit_ui (the asset's details), wizard (the bend point wizard),
ops (snap and switch operators of #7179 and their panel), states (which bones are an asset, saved or not), testdrop (Test Drop and the way back), flat*, recipes/ (part recipes).
Nothing runs at import: register() is the only entry point.
"""
bl_info = {
    "name": "Rigging Kit (prototype)",
    "author": "Bforartists research",
    "version": (0, 9, 0),
    "blender": (5, 0, 0),
    "location": "Add > Armature > Rig from Assets; Armature Edit Mode shelf; 3D View > Sidebar > Rig",
    "description": "Build a rig from armature assets dragged onto a model, or make an armature asset of your own",
    "category": "Rigging",
}

import importlib
from . import flat, flat_chain, flat_attach, flat_ui          # BFA #7394 - flat rigs
from . import restore, placement, tube, proxy, build, limb, guess, attach, contract, tile, refit, drop, ops, adjust, partedit, partedit_ui, adjust_ui, shelf, entry, bias, wizard
from . import prefs_aa, heard, keep, mirror, hint, overlay, editor, tool, picture, states, testdrop          # BFA #7405

_modules = (flat, flat_chain, flat_attach, flat_ui, restore, placement, tube, proxy, build, limb, guess, attach, contract, tile, refit, drop, ops, adjust, partedit, partedit_ui, adjust_ui, shelf, entry, bias, wizard, prefs_aa, heard, keep, mirror, hint, overlay, editor, tool, picture, states, testdrop)


def register():
    drop.register()
    ops.register()
    adjust_ui.register()
    partedit_ui.register()
    shelf.register()
    wizard.register()
    entry.register()          # BFA #7382: the way in, the places of the operators (after the classes it refers to)
    picture.register()
    states.register()
    testdrop.register()
    editor.register()
    overlay.register()          # BFA #7405: the guide's buttons
    tool.register()          # BFA #7405: after the operators its keymap names


def unregister():
    tool.unregister()
    overlay.unregister()
    editor.unregister()
    testdrop.unregister()
    states.unregister()
    picture.unregister()
    entry.unregister()
    wizard.unregister()
    shelf.unregister()
    partedit_ui.unregister()
    adjust_ui.unregister()
    ops.unregister()
    drop.unregister()


def reload_all():
    for m in _modules:
        importlib.reload(m)
