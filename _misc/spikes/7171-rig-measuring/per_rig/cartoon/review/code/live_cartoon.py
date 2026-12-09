"""Reviewer live tests on the cartoon (read only: never saved, every change restored). Output results/live_cartoon.json
1. per switch: flip ONE of the 14 switch props alone; is each of the 12 FK limb controls live (rotates its joint >= 0.2 rad at a 0.3 rad nudge)?
   also: default, the 4 ikfk_switch together, and all 14 together (= the measurer's state 1); rest pose shift of each flip.
2. truth audit: truth control and the V0 / V2 / RC / RD picks, in default and in 'FK' (4 ikfk_switch = 0): max joint angle over open axes, deform bones moved, pivot.
3. head vs torso at the measurer's 0.05 step: joint angle, head shift, apparent pivot, and what DEF-neck does.
4. IK controls: translate hand_ik / foot_ik and the poles, default and FK."""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Matrix, Quaternion, Vector, Euler
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload
R = "D:/bfa_spikes_work/7171-measure/per_rig/cartoon/review/results/"
inp = json.load(open(R + "live_input_cartoon.json"))
rigload.open_rig("cartoon"); rig = rigload.find_armature(None); pb = rig.pose.bones
deform = [p.name for p in pb if p.bone.use_deform]
def evalM():
    bpy.context.view_layer.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {n: np.array(ev.pose.bones[n].matrix) for n in pb.keys()}
W = np.array(rig.matrix_world)
def ang(Ma, Mb):
    Ra = Ma[:3, :3] / np.linalg.norm(Ma[:3, :3], axis=0); Rb = Mb[:3, :3] / np.linalg.norm(Mb[:3, :3], axis=0)
    c = (np.trace(Ra @ Rb.T) - 1) / 2; return float(np.arccos(np.clip(c, -1, 1)))
def head(M): return (W[:3, :3] @ M[:3, 3]) + W[:3, 3]
def save(p): return (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle))
def restore(p, s): p.location = s[0]; p.rotation_quaternion = s[1]; p.rotation_euler = s[2]; p.rotation_axis_angle = s[3]
def rot(p, axis, a):
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ Quaternion(Vector([1.0 if j == axis else 0 for j in range(3)]), a)
    elif p.rotation_mode == 'AXIS_ANGLE': raise RuntimeError("axis angle not handled")
    else:
        e0 = p.rotation_euler; p.rotation_euler = (e0.to_matrix() @ Matrix.Rotation(a, 3, 'XYZ'[axis])).to_euler(e0.order, e0)
SW = inp["switches"]
def set_props(items):
    for s, v in items: pb[s["owner"]][s["name"]] = v
    rig.update_tag()
def defaults(): set_props([(s, s["value"]) for s in SW])
def test_rot(ctrl, bone, a=0.3):
    p = pb[ctrl]; M0 = evalM(); out = []
    for ax in [i for i in range(3) if not p.lock_rotation[i]]:
        s = save(p); rot(p, ax, a); M1 = evalM(); restore(p, s)
        an = ang(M1[bone], M0[bone]); d = float(np.linalg.norm(head(M1[bone]) - head(M0[bone])))
        mv = [n for n in deform if np.abs(M1[n] - M0[n]).max() > 1e-5]
        out.append(dict(axis=ax, angle=round(an, 4), head_shift=round(d, 4), pivot=round(d / max(2 * math.sin(an / 2), 1e-9), 4) if an > 1e-4 else None, n_moved=len(mv)))
    evalM(); return out
res = {}
# ---- 1. per switch
FK = {}
for r in inp["rows"]:
    if r["joint"][:-2] in ("uarm", "farm", "hand", "thigh", "shin", "foot"): FK[r["truth"]] = r["bone"]
ikfk = [s for s in SW if s["name"] == "ikfk_switch"]
states = [("default", [])] + [("%s[%s] alone" % (s["owner"], s["name"]), [(s, s["alt"])]) for s in SW] + [("4 ikfk_switch", [(s, s["alt"]) for s in ikfk]), ("all 14 (measurer state 1)", [(s, s["alt"]) for s in SW])]
defaults(); Mdef = evalM()
per = []
for nm, items in states:
    defaults(); set_props(items); Ms = evalM()
    rest_shift = max(float(np.linalg.norm(head(Ms[n]) - head(Mdef[n]))) for n in deform)
    live = {c: max([x["angle"] for x in test_rot(c, b)] or [0]) for c, b in FK.items()}
    per.append(dict(state=nm, rest_max_shift=round(rest_shift, 4), live=[c for c, v in live.items() if v >= 0.2], angles=live))
    print("%-36s rest shift %.3f  live FK: %s" % (nm, rest_shift, [c for c, v in live.items() if v >= 0.2]), flush=True)
defaults(); res["per_switch"] = per
# ---- 2. truth audit
aud = []
for r in inp["rows"]:
    cs = []
    for tag in ("truth", "V0", "V2", "RC", "RD"):
        c = r[tag]
        if c and c not in [x[1] for x in cs]: cs.append((tag, c))
        elif c: cs = [((x[0] + "+" + tag) if x[1] == c else x[0], x[1]) for x in cs]
    e = dict(joint=r["joint"], bone=r["bone"], tests=[])
    for tag, c in cs:
        p = pb[c]; b = p.bone
        info = dict(role=tag, ctrl=c, shape=p.custom_shape is not None, colls=[x.name for x in b.collections], visible=any(x.is_visible for x in b.collections), deform=b.use_deform)
        for mode, items in (("default", []), ("fk", [(s, s["alt"]) for s in ikfk])):
            defaults(); set_props(items); info[mode] = test_rot(c, r["bone"])
        defaults(); e["tests"].append(info)
    aud.append(e)
    print("audit", r["joint"], [(t["role"], t["ctrl"], max([x["angle"] for x in t["default"]] or [0]), max([x["angle"] for x in t["fk"]] or [0])) for t in e["tests"]], flush=True)
res["audit"] = aud
# ---- 3. head vs torso at the measurer's step, plus DEF-neck
hv = []
for c in ("head", "torso", "neck", "MCH-head.001"):
    for st, items in (("default", []), ("all14", [(s, s["alt"]) for s in SW])):
        defaults(); set_props(items); M0 = evalM(); p = pb[c]
        for ax in [i for i in range(3) if not p.lock_rotation[i]]:
            s = save(p); rot(p, ax, 0.05); M1 = evalM(); restore(p, s)
            an = ang(M1["DEF-head"], M0["DEF-head"]); d = float(np.linalg.norm(head(M1["DEF-head"]) - head(M0["DEF-head"])))
            ctrl_head_to_def = float(np.linalg.norm(head(M0[c]) - head(M0["DEF-head"])))
            hv.append(dict(ctrl=c, state=st, axis=ax, head_angle=round(an, 4), head_shift_mm=round(1000 * d, 2), pivot_mm=round(1000 * d / max(2 * math.sin(an / 2), 1e-9), 1) if an > 1e-4 else None,
                           neck_angle=round(ang(M1["DEF-neck"], M0["DEF-neck"]), 4), ctrl_head_dist_to_DEFhead_mm=round(1000 * ctrl_head_to_def, 1)))
defaults(); res["head"] = hv
for x in hv: print("head-test", x, flush=True)
# ---- 4. IK controls and poles
ik = []
for c, end in (("hand_ik.L", "DEF-hand.L"), ("hand_ik.R", "DEF-hand.R"), ("foot_ik.L", "DEF-foot.L"), ("foot_ik.R", "DEF-foot.R"), ("upper_arm_pole.L", "DEF-forearm.L.01"), ("thigh_pole.L", "DEF-shin.L.01")):
    for mode, items in (("default", []), ("fk", [(s, s["alt"]) for s in ikfk])):
        defaults(); set_props(items); M0 = evalM(); p = pb[c]; l0 = Vector(p.location)
        p.location = l0 + Vector((0.0, 0.0, 0.05)); M1 = evalM(); p.location = l0
        mv = [n for n in deform if np.abs(M1[n] - M0[n]).max() > 1e-5]
        ik.append(dict(ctrl=c, mode=mode, n_moved=len(mv), end_shift=round(float(np.linalg.norm(head(M1[end]) - head(M0[end]))), 4), end_rot=round(ang(M1[end], M0[end]), 4)))
defaults(); evalM(); res["ik"] = ik
for x in ik: print("ik-test", x, flush=True)
json.dump(res, open(R + "live_cartoon.json", "w"), indent=1)
print("LIVE DONE")
