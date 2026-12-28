# SPDX-License-Identifier: GPL-2.0-or-later
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__)); sys.argv.append("zzz")
exec(open(os.path.join(HERE_, "r2_rebend.py")).read())
def ws(o, i):
    n = {g.index: g.name for g in o.vertex_groups}; return {n[g.group]: round(g.weight, 2) for g in o.data.vertices[i].groups if g.weight > 0.01}
for ch in ("place", "side"):
  for again in (0, 1, 2):
    body, rig, V, lo, H = scene(); p = drop_leg(V, lo, H); LL = (p["pos"][p["joint_names"][0]] - p["pos"][p["joint_names"][2]]).length; A.select(p["uid"]); A.ADJ["replace_parents"] = True
    if again == 0: change(ch, p, LL)
    A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object
    if again == 1: to_edit(rig); p = next(x for x in A.parts() if x["kind"] == "built"); A.select(p["uid"]); change(ch, p, LL); A.apply(bpy.context)
    to_pose(rig); P = posed_mesh(rig, body); e = np.array([tuple(x.vertices) for x in body.data.edges]); q = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1) / np.maximum(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1), 1e-6)
    print("EDGE", ch, ["at once", "again", "unchanged"][again])
    for k in np.argsort(-q)[:4]: print("EDGE  ", round(q[k], 2), [round(float(x), 2) for x in V[e[k, 0]]], ws(body, int(e[k, 0])), [round(float(x), 2) for x in V[e[k, 1]]], ws(body, int(e[k, 1])))
