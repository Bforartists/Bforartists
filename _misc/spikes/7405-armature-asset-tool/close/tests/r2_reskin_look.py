# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2: which vertices differ in weight between a leg built with a flipped bend and one flipped after the first Build"""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__)); sys.argv.append("zzz")
exec(open(os.path.join(HERE_, "r2_rebend.py")).read())
def weights(o):
    n = {g.index: g.name for g in o.vertex_groups}; return [{n[g.group]: round(g.weight, 3) for g in v.groups if g.weight > 0.004} for v in o.data.vertices]
def one(again, ch="flip"):
    body, rig, V, lo, H = scene(); p = drop_leg(V, lo, H); LL = (p["pos"][p["joint_names"][0]] - p["pos"][p["joint_names"][2]]).length; A.select(p["uid"]); A.ADJ["replace_parents"] = True
    if not again: change(ch, p, LL)
    A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object; to_pose(rig); w1 = weights(body)
    if again:
        to_edit(rig); p = next(x for x in A.parts() if x["kind"] == "built"); A.select(p["uid"]); change(ch, p, LL); A.apply(bpy.context); print("REP", A.ADJ.get("last_reports", [{}])[0].get("reskin")); to_pose(rig)
    return w1, weights(body), posed_mesh(rig, body), V, dict(rig.data.collections_all["Leg.L"]).keys() if "Leg.L" in rig.data.collections_all else None, [dict(c).get("bfa_rigging_envelope_radius") for c in rig.data.collections_all]
_x, wf, Pf, V, _k, r = one(False); w1, w2, P2, V, _k, r2 = one(True); print("RAD", r, r2)
d = np.linalg.norm(Pf - P2, axis=1); print("LOOK n>5mm", int((d > 0.005).sum()), "of", len(d), "weighted at once", sum(bool(w) for w in wf), "after first", sum(bool(w) for w in w1), "after second", sum(bool(w) for w in w2))
for i in np.argsort(-d)[:14]: print("LOOK", round(d[i] * 1000), [round(float(x), 2) for x in V[i]], "\n   at once", wf[i], "\n   first  ", w1[i], "\n   again  ", w2[i])
for x in ("bfa",):
    body, rig, V, lo, H = scene(); p = drop_leg(V, lo, H); A.select(p["uid"]); a = {n: v.copy() for n, v in p["pos"].items()}; bpy.ops.bfa_rig.adjust_flip_bend(); print("FLIPMOVE", {n: round((p["pos"][n] - a[n]).length * 1000, 1) for n in a}, "points", {n: tuple(round(x, 3) for x in v) for n, v in a.items()})
    from bfa_rigging import drop as D
    st = p["state"]; print("REGION", type(D.prepare_build(bpy.context, st).get("region")), p.get("moved"))
