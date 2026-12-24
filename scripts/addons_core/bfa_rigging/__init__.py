# SPDX-License-Identifier: GPL-2.0-or-later
"""Rigging Kit (prototype): drag an armature asset from the asset shelf onto a socket, a mesh or a group of objects; it is built on release, or the adjust mode opens (#7178 rounds 3 and 4, #7288).

Modules: entry (the way in: Add > Armature > Armature Assets, the Asset Edit Mode entry, menus, tool settings bar, display options), shelf (our asset shelf, Armature Edit Mode
only), drop (the modal drop operator, preview data and drawing), bias (which end of a guess is the root), guess (the guesses that are not one clean mesh: object tree, group,
shape, default), limb (view-independent limb and trunk finder), proxy (a voxel proxy of a dense or messy target mesh), tube (round 2 ray-walk finder, comparison only),
placement (ray helpers), attach (rigid parenting to bones, skin rules, envelopes), build (builds an asset from a recipe and moves it again in place), contract (what the drop,
the guesses and the adjust mode read), refit (the asset's own armature copied and refitted to the joints), tile (the tile picture), partedit and partedit_ui (Asset Edit Mode:
make an armature asset from an armature), wizard (the bend point wizard: the same asset by clicking where the rig bends), adjust (the adjust mode: session, handles, snapping, drawing, Build/Apply), adjust_ui (header block, operators, panels), ops (snap
and switch operators of #7179 and their panel), recipes/ (part recipes).
Nothing runs at import: register() is the only entry point.
"""
bl_info = {
    "name": "Rigging Kit (prototype)",
    "author": "Bforartists research",
    "version": (0, 7, 0),
    "blender": (5, 0, 0),
    "location": "Add > Armature > Armature Assets; Armature Edit Mode shelf; 3D View > Sidebar > Rig",
    "description": "Drag an armature asset from the shelf onto a socket, a limb or a group of objects; it builds on release or opens the adjust mode",
    "category": "Rigging",
}

import importlib
from . import flat, flat_chain, flat_attach, flat_ui          # BFA #7394 - flat rigs
from . import placement, tube, proxy, build, limb, guess, attach, contract, tile, refit, drop, ops, adjust, partedit, partedit_ui, adjust_ui, shelf, entry, bias, wizard

_modules = (flat, flat_chain, flat_attach, flat_ui, placement, tube, proxy, build, limb, guess, attach, contract, tile, refit, drop, ops, adjust, partedit, partedit_ui, adjust_ui, shelf, entry, bias, wizard)


def register():
    drop.register()
    ops.register()
    adjust_ui.register()
    partedit_ui.register()
    shelf.register()
    wizard.register()
    entry.register()          # BFA #7382: the way in, the mode entry, the places of the operators (after the classes it refers to)


def unregister():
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
