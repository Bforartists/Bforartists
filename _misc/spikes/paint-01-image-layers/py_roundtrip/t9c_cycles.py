# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 15 in Cycles: run in a VANILLA Blender (it has Cycles, the Bforartists Lite build has not).
"""Opens ``tmp_ux/t9_cycles.blend`` (made by ``T9_STAGE=build t9_planes_options.py`` in the Bforartists build: a
painting with two paint layers, sent as Geometry Nodes planes) and checks, with Cycles:
- Flat: planes over the scene equal flat-over-render (opaque paint pixels, one pixel eroded, Cycles noise allowed),
- Lit: a stronger sun makes the painted pixels brighter, Flat does not change,
- Follow Camera off: world-space corners stay fixed when the camera moves.
The add-on needs no native layer operator for any of this (planes only read the layer stack).

    blender.exe -b --factory-startup --python t9c_cycles.py      (BLENDER_USER_RESOURCES under tmp_ux)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy                        # noqa: E402

bpy.ops.preferences.addon_enable(module="cycles")
bpy.ops.wm.open_mainfile(filepath=r"D:\bfa_wt\paint-spike\tmp_ux\t9_cycles.blend")
import rcommon                    # noqa: E402
from rcommon import *             # noqa: E402,F401,F403
if not spike.registered:
    spike.register()
rcommon.ROBUST = True
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.device = 'CPU'
s.cycles.samples = 48
s.cycles.use_denoising = False
s.render.filter_size = 0.01
flat = stack_min.all_stacks()[0]
mask = tl.flatten_array(flat)[..., 3] > 0.99
em = mask.copy()
for _ in range(3):         # erode by three pixels: the interior of the blocks only
    e = em.copy()
    e[1:-1, 1:-1] = em[1:-1, 1:-1] & em[:-2, 1:-1] & em[2:, 1:-1] & em[1:-1, :-2] & em[1:-1, 2:]
    em = e
sun = bpy.data.objects["Sun"].data


def mean_paint(name):
    return render_file_array(s, name)[..., :3][em].mean(axis=0)


check("Cycles: the file has planes", len(spike.find_planes(flat.name)) == 1)
err, mean, out, exp = render_both(s, flat, "cyc flat", tol=0.1)
check("Cycles Flat: planes over the scene equal flat-over-render", err < 0.1, "max err %.4f (opaque paint pixels)" % err)
sun.energy = 3.0
fa = mean_paint("cfa")
sun.energy = 9.0
fb = mean_paint("cfb")
check("Cycles Flat: a stronger sun changes nothing on the painting", np.abs(fa - fb).max() < 0.02, "%s -> %s" % (fa.round(3), fb.round(3)))
flat.bfa_paint_over.shading = 'LIT'
bpy.context.view_layer.update()
sun.energy = 3.0
la = mean_paint("cla")
sun.energy = 9.0
lb = mean_paint("clb")
check("Cycles Lit: a stronger sun makes the painting brighter", (lb > la * 1.4).any(), "%s -> %s" % (la.round(3), lb.round(3)))
flat.bfa_paint_over.shading = 'FLAT'
flat.bfa_paint_over.follow_camera = False
bpy.context.view_layer.update()
q0 = plane_quads(flat, s)
s.camera.location.x += 1.0
s.camera.rotation_euler.z += 0.2
bpy.context.view_layer.update()
q1 = plane_quads(flat, s)
dev = max((a - b).length for x, y in zip(q0, q1) for a, b in zip(x, y))
check("Cycles file: Follow Camera off keeps the corners fixed", dev < 1e-5, "max corner move %.2e" % dev)
finish("t9c")
