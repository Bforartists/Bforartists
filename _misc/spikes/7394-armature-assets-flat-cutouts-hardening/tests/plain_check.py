# SPDX-License-Identifier: GPL-2.0-or-later
"""Run in plain Blender, no add-on: the saved posed files must show the same points. EXEP=plain run_bfa.sh - tests/plain_check.py"""
import os, sys, json, glob
import bpy
import numpy as np
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = {}
for f in sorted(glob.glob(os.path.join(W, "results", "posed", "*.blend"))):
    bpy.ops.wm.open_mainfile(filepath=f)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    want = np.load(f[:-6] + ".npz")
    worst = 0.0
    for n in want.files:
        ev = bpy.data.objects[n].evaluated_get(dg)
        me = ev.to_mesh()
        P = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices])
        worst = max(worst, float(np.linalg.norm(P - want[n], axis=1).max()) if len(P) == len(want[n]) else 1e9)
        ev.to_mesh_clear()
    name = os.path.basename(f)[:-6]
    out[name] = worst * 1000
    print("RES plain %s %.5f mm (%d objects)" % (name, worst * 1000, len(want.files)), flush=True)
json.dump(dict(version=bpy.app.version_string, mm=out), open(os.path.join(W, "results", "plain_check.json"), "w"))
