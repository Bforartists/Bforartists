# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Rigging Kit: armature assets and the tool that builds rigs from them. Research code, off by default.

Modules: shelf (the asset library of the shipped assets, and keeping them out of the Object Mode shelf), contract (the
data of an armature asset: reading, writing, checking), limb (finds limbs and the trunk by measuring a mesh), tube (the
joints along a limb's centre line), proxy (a voxel remesh of a dense or messy mesh for the finder), guess (the joints
when the target is not one clean skin), placement (rays through the meshes of the scene), build (bones, controls and
constraints from the recipes in recipes/), refit (an asset's own armature, copied and fitted to joints), drop (from a
target to a built rig), bias (which end of a limb is the root), attach (which meshes may be skinned, rigid pieces,
envelopes), restore (a build that fails leaves the scene as it was), entry (the way in: the armature a build starts
from, the menus and the way back into Edit Mode), prefs_aa (anti-aliasing of the kit's lines), session (the session of
waiting assets and Build), ops (IK/FK switch and snap of a built rig, with their tool shelf panel and Pose menu
entries), keep (what waits is part of the file), tool_ui (the operators, panels and tool settings),
tool (the tool of Armature Edit Mode, its handlers and timer), mirror (X-Axis Mirror for assets, Mirror to Other Side,
removing a built asset), hint (words), heard, editor (the handles: hover, press, drag, move, keys, snapping), overlay
(what the tools draw in the viewport), asset_details (the details of an asset being made, and saving), asset_details_ui
(their operators, the preferences), states (which bones are an asset, saved or changed), tile (the diagram picture
of an asset),
guided_steps (the guided steps), picture (a picture of the artist's own), testdrop (Test Drop and the way back).
flat (which targets are flat cutouts, and their pieces), flat_chain (from the pieces of a cutout to a limb),
flat_attach (the pieces of a cutout follow the built bones), flat_ui (the drop on a cutout, the clicks that correct it,
the area fills and their words).
parts.blend holds the shipped assets. Nothing runs at import: register() is the only entry point.
"""

bl_info = {
    "name": "Rigging Kit",
    "author": "Bforartists",
    "version": (0, 9, 0),
    "blender": (5, 0, 0),
    "location": "3D View > Armature Edit Mode and Pose Mode > Tool Shelf > Rig",
    "description": "Armature assets to build rigs from: an arm, a leg and a spine",
    "category": "Bforartists",
    "tracker_url": "https://github.com/Bforartists/Bforartists/issues",
}

from . import flat, flat_chain, flat_attach, flat_ui
from . import restore, placement, tube, proxy, build, limb, guess, attach, refit, drop, session, asset_details
from . import ops, tool_ui, asset_details_ui, shelf, entry, bias, guided_steps, prefs_aa, heard, keep, mirror, hint
from . import overlay
from . import editor, tool, tile, picture
from . import states, testdrop

# register() runs in this order, unregister() backwards. tool is last: its keys name operators of the others
# (flat only adds the handlers that keep its reading fresh)
_REGISTER = (flat, drop, ops, tool_ui, asset_details_ui, shelf, guided_steps, entry, picture, states, testdrop, editor,
             overlay, tool)


def register():
    for m in _REGISTER:
        m.register()


def unregister():
    for m in reversed(_REGISTER):
        m.unregister()
