# SPDX-License-Identifier: GPL-2.0-or-later
"""Rigging Kit (prototype): drag a rig part from the asset shelf onto a socket, a mesh or a group of objects; it is built on release, or the adjust mode opens (#7178 rounds 3 and 4, #7288).

Modules (#7324 added contract, refit, tile, partedit, partedit_ui): contract (the part contract: what the drop, the guesses and the adjust mode read), refit (builder (a): a part's own armature copied and refitted to the joints), tile (the tile picture), partedit and partedit_ui (Part Edit mode: make a part from an armature); shelf (our asset shelf, the kit switch, the wrap of the built-in shelves), drop (the modal drop operator, preview data and
drawing), guess (the guesses that are not one clean mesh: object tree, group, shape, default), limb (view-independent limb and trunk finder), proxy (a voxel proxy of a dense or
messy target mesh), tube (round 2 ray-walk finder, comparison only), placement (ray helpers), attach (rigid parenting to bones, skin rules, envelopes), build (builds a part
from a recipe and moves it again in place), adjust (the adjust mode: session, handles, snapping, drawing, Build/Apply), adjust_ui (header block, operators, panels, menus), ops
(snap and switch operators of #7179 and their panel), recipes/ (part recipes).
Nothing runs at import: register() is the only entry point.
"""
bl_info = {
    "name": "Rigging Kit (prototype)",
    "author": "Bforartists research",
    "version": (0, 6, 0),
    "blender": (5, 0, 0),
    "location": "3D View > Sidebar > Rig, and the header toggle",
    "description": "Drag a rig part from the shelf onto a socket, a limb or a group of objects; it builds on release or opens the adjust mode",
    "category": "Rigging",
}

import importlib
from . import placement, tube, proxy, build, limb, guess, attach, contract, tile, refit, drop, ops, adjust, partedit, partedit_ui, adjust_ui, shelf

_modules = (placement, tube, proxy, build, limb, guess, attach, contract, tile, refit, drop, ops, adjust, partedit, partedit_ui, adjust_ui, shelf)


def register():
    drop.register()
    ops.register()
    adjust_ui.register()
    partedit_ui.register()
    shelf.register()


def unregister():
    shelf.unregister()
    partedit_ui.unregister()
    adjust_ui.unregister()
    ops.unregister()
    drop.unregister()


def reload_all():
    for m in _modules:
        importlib.reload(m)
