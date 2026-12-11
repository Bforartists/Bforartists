# SPDX-License-Identifier: GPL-2.0-or-later
"""Rigging Kit (prototype): drag a rig part from the asset shelf onto a socket or a mesh and build it on release (#7178 rounds 3 and 4).

Modules: shelf (our asset shelf, the kit switch, the wrap of the built-in shelves), drop (the modal drop operator, preview data and
drawing), limb (view-independent limb and trunk finder), proxy (a voxel proxy of a dense or messy target mesh), tube (round 2 ray-walk finder, comparison only), placement (ray helpers),
build (builds a part from a recipe), ops (snap and switch operators of #7179 and their panel), recipes/ (part recipes).
"""
bl_info = {
    "name": "Rigging Kit (prototype)",
    "author": "Bforartists research",
    "version": (0, 4, 0),
    "blender": (5, 0, 0),
    "location": "3D View > Sidebar > Rig, and the header toggle",
    "description": "Drag a rig part from the shelf onto a socket or a limb mesh; it builds on release",
    "category": "Rigging",
}

import importlib
from . import placement, tube, proxy, build, limb, drop, ops, shelf

_modules = (placement, tube, proxy, build, limb, drop, ops, shelf)


def register():
    drop.register()
    ops.register()
    shelf.register()


def unregister():
    shelf.unregister()
    ops.unregister()
    drop.unregister()


def reload_all():
    for m in _modules:
        importlib.reload(m)
