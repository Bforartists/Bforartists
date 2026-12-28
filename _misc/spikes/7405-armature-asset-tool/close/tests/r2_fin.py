# SPDX-License-Identifier: GPL-2.0-or-later
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__)); sys.argv.append("zzz")
exec(open(os.path.join(HERE_, "r2_rebend.py")).read())
from bfa_rigging import build as B
o1, o2, o3 = B.finalize_weights, B._smooth_seams, B.bind_mesh
def at(m, tag):
    n = {g.index: g.name for g in m.vertex_groups}; i = IDX[0]; print("W", tag, {n[g.group]: round(g.weight, 3) for g in m.data.vertices[i].groups if g.weight > .004})
def f1(mesh, *a, **k):
    at(mesh, "before finalize"); r = o1(mesh, *a, **k); at(mesh, "after finalize"); print("FIN", a[2:], k, {x: r[x] for x in r if x != "ms"}); return r
def f3(mesh, *a, **k):
    r = o3(mesh, *a, **k); print("BIND", a[2:4], r); return r
B.finalize_weights = f1; B.bind_mesh = f3
body, rig, V, lo, H = scene(); IDX = [int(np.linalg.norm(V - np.array([0.09, 0.05, 0.12]), axis=1).argmin())]
p = drop_leg(V, lo, H); LL = 0.7; A.select(p["uid"]); A.ADJ["replace_parents"] = True; A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object
to_edit(rig); p = next(x for x in A.parts() if x["kind"] == "built"); A.select(p["uid"]); A.move_anchor(p["uid"], p["joint_names"][1], p["pos"][p["joint_names"][1]] + Vector((0.002, 0, 0))); A.apply(bpy.context)
