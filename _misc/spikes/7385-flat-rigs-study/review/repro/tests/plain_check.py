# SPDX-License-Identifier: GPL-2.0-or-later
"""Reopens results/posed_*.blend (saved in the FK pose) in plain Blender, without the add-on, and compares the evaluated points with the ones stored at save time."""
import sys, os, json, glob
import bpy
from mathutils import Vector
sys.dont_write_bytecode = True
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = dict(program=bpy.app.version_string, cases={})
for f in sorted(glob.glob(os.path.join(W, "results", "posed_*.blend"))):
    label = os.path.basename(f)[6:-6]
    bpy.ops.wm.open_mainfile(filepath=f)
    bpy.context.view_layer.update()
    want = json.load(open(f[:-6] + ".json"))
    dg = bpy.context.evaluated_depsgraph_get()
    got = {}
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.name in want:
            ev = ob.evaluated_get(dg); me = ev.to_mesh()
            got[ob.name] = [ev.matrix_world @ v.co for v in me.vertices]
            ev.to_mesh_clear()
        elif ob.type == 'GREASEPENCIL':
            ev = ob.evaluated_get(dg)
            for layer in ev.data.layers:
                M = ev.matrix_world @ layer.matrix_local
                if layer.parent is not None and layer.parent_bone:
                    r = layer.parent.evaluated_get(dg)
                    M = r.matrix_world @ r.pose.bones[layer.parent_bone].matrix @ layer.matrix_parent_inverse @ layer.matrix_local
                got[layer.name] = [M @ Vector(p.position) for s in layer.frames[0].drawing.strokes for p in s.points]
    worst = max(((a - Vector(b)).length for k in want for a, b in zip(got[k], want[k])), default=None)
    out["cases"][label] = dict(worst_mm=round(worst * 1000, 4), counts_equal=all(len(got[k]) == len(want[k]) for k in want),
                               layer_parents=sum(1 for o in bpy.data.objects if o.type == 'GREASEPENCIL' for l in o.data.layers if l.parent),
                               modifiers=sorted({m.type for o in bpy.data.objects for m in o.modifiers}))
    print("RES", label, out["cases"][label])
json.dump(out, open(os.path.join(W, "results", "plain_check.json"), "w"), indent=1)
