"""Rig facts for the review: written controls (mode, free channels), body control axes, the `hips` control's gain, and every visible control the map does not
write that moves a puppet joint (moved 0.05 H along each free location axis direction 'up', turned 20 deg about each free axis)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvc import *

zero()
res = dict(n_bones=len(PB), n_vertices=int(mesh().shape[0]), height_m=HR, written=[])
for c in WRITTEN:
    p = PB[c]
    res["written"].append(dict(c=c, mode=p.rotation_mode, free_loc=[i for i in range(3) if not p.lock_location[i]], free_rot=[i for i in range(3) if not p.lock_rotation[i]],
                               free_scale=[i for i in range(3) if not p.lock_scale[i]], cons=[k.type for k in p.constraints], parent=ob.data.bones[c].parent.name if ob.data.bones[c].parent else None))
M = wmat(TR); res["body_axes_world"] = dict(X=list(np.round(M[:3, 0], 3)), Y=list(np.round(M[:3, 1], 3)), Z=list(np.round(M[:3, 2], 3)))
# which written controls really move joints with location (30 mm up)
J0 = joints(); D0 = defpts(); res["loc_effect_mm"] = {}
for c in WRITTEN:
    s = snap(); fr = move(c, UP * 0.03)
    if fr: res["loc_effect_mm"][c] = round(md(J0, joints()), 2)
    restore(s)
# scale effect
res["scale_effect_mm"] = {}
for c in WRITTEN:
    s = snap(); scale(c, 1.15); res["scale_effect_mm"][c] = round(md(D0, defpts()), 2); restore(s)
# gain of `hips` on def_spine.001 and def_spine.002
for g in ("hips", "rot_spine_DOWN.002", "rot_spine_DOWN.001", "Root_hip"):
    if g not in PB: continue
    out = {}
    for ax in "XYZ":
        s = snap(); q0 = {b: (np.array(ob.matrix_world) @ np.array(PB[b].matrix))[:3, :3] for b in ("def_spine.001", "def_spine.002", "def_spine.003")}
        turn(g, ax, 20.0)
        for b in q0:
            M1 = (np.array(ob.matrix_world) @ np.array(PB[b].matrix))[:3, :3]; A = q0[b] / np.linalg.norm(q0[b], axis=0); B = M1 / np.linalg.norm(M1, axis=0)
            out["%s %s" % (ax, b)] = round(math.degrees(math.acos(max(-1, min(1, (np.trace(A.T @ B) - 1) / 2)))), 3)
        restore(s)
    res["turn20_" + g] = out
# unwritten visible controls that move joints
found = []
wset = set(WRITTEN)
for b in ob.data.bones:
    n = b.name
    if b.use_deform or b.hide or n in wset: continue
    cols = list(b.collections)
    if cols and not any(cc.is_visible for cc in cols): continue
    p = PB[n]; kinds = {}; dk = {}
    if any(not p.lock_location[i] for i in range(3)):
        for dn, dv in (("up", UP), ("fwd", FWD), ("lat", LAT)):
            s = snap(); move(n, dv * 0.05 * HR); v = md(J0, joints()); vd = md(D0, defpts()); restore(s)
            if v > 1.0: kinds["move_" + dn] = round(v, 1)
            if vd > 1.0: dk["move_" + dn] = round(vd, 1)
    fr = [i for i in range(3) if not p.lock_rotation[i]] if p.rotation_mode != "AXIS_ANGLE" else [0, 1, 2]
    for a in fr:
        s = snap(); turn(n, "XYZ"[a], 20.0); v = md(J0, joints()); vd = md(D0, defpts()); restore(s)
        if v > 1.0: kinds["turn_%s" % "XYZ"[a]] = round(v, 1)
        if vd > 1.0: dk["turn_%s" % "XYZ"[a]] = round(vd, 1)
    if dk and not kinds: kinds["deform_only"] = dk
    if kinds: found.append(dict(c=n, mode=p.rotation_mode, kinds=kinds, cols=[cc.name for cc in cols], parent=b.parent.name if b.parent else None))
res["unwritten_moving"] = found
log("written %d, unwritten moving %d" % (len(WRITTEN), len(found)))
for f in found: log("UNW", f["c"], f["kinds"], f["cols"])
log(json.dumps({k: v for k, v in res.items() if k not in ("unwritten_moving", "written")}, indent=0, default=float))
for w in res["written"]: log("W", w)
dump("probe.json", res)
