# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: the blend mode warning of the Paint Over popover (planes and depth composite ignore blend modes).
# Run: bforartists -b --factory-startup --python r8_blend_warning.py
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *      # noqa: E402,F401,F403

reset()
s = make_scene()
flat = make_stack(s, 3)                       # Render (reference) + Layer, P1, P2
n = stack_min.layer_count(flat)
names = [stack_min.layer(flat, i)["name"] for i in range(n)]
check("no warning while every layer is Normal", spike.sync.blend_ignored(flat) == [])
bpy.ops.image.bfa_layer_set(image=flat.name, index=2, blend=3)              # P1: Multiply
bpy.ops.image.bfa_layer_set(image=flat.name, index=3, blend=1, visible=False)   # P2: Add, but hidden
check("a Multiply layer is named", spike.sync.blend_ignored(flat) == ["P1"], str(spike.sync.blend_ignored(flat)))
bpy.ops.image.bfa_layer_set(image=flat.name, index=3, visible=True)
check("two layers named, top first order of the stack", spike.sync.blend_ignored(flat) == ["P2", "P1"], str(spike.sync.blend_ignored(flat)))
bpy.ops.image.bfa_layer_set(image=flat.name, index=0, blend=3)               # the reference layer: never part of planes
check("the reference layer is not named", "Render" not in spike.sync.blend_ignored(flat))
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0)
check("popover state: planes on, warning applies", spike.ui.target_state(flat, s, 'PLANES') and len(spike.sync.blend_ignored(flat)) == 2)
bpy.ops.image.bfa_layer_set(image=flat.name, index=2, blend=0)
bpy.ops.image.bfa_layer_set(image=flat.name, index=3, blend=0)
check("warning gone when the modes are Normal again", spike.sync.blend_ignored(flat) == [])
finish("r8")
