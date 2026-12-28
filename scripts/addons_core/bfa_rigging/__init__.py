# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Rigging Kit: armature assets and, later, the tools that build rigs from them. Research code, off by default.

Modules: shelf (the asset library of the shipped assets, and keeping them out of the Object Mode shelf), contract (the
data of an armature asset: reading, writing, checking), limb (finds limbs and the trunk by measuring a mesh), tube (the
joints along a limb's centre line), proxy (a voxel remesh of a dense or messy mesh for the finder), guess (the joints
when the target is not one clean skin), placement (rays through the meshes of the scene).
parts.blend holds the shipped assets. Nothing runs at import: register() is the only entry point.
"""

bl_info = {
    "name": "Rigging Kit",
    "author": "Bforartists",
    "version": (0, 9, 0),
    "blender": (5, 0, 0),
    "location": "Asset Browser > Rig Kit Assets",
    "description": "Armature assets to build rigs from: an arm, a leg and a spine",
    "category": "Bforartists",
    "tracker_url": "https://github.com/Bforartists/Bforartists/issues",
}

from . import placement, tube, proxy, limb, guess, shelf


def register():
    shelf.register()


def unregister():
    shelf.unregister()
