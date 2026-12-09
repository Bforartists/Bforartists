"""R3 on the rig's own parent switches (not a synthetic constraint). For each setting of Rigify's IK_parent, pole_parent,
FK_limb_follow, neck_follow, head_follow, torso_parent: solve three drags on the puppet (default solver), fit the rig (cold),
measure my own joint positions against the solved pose, and the per-move error with one write + one update per move."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp

R = rvc.rig(); S = R.S; ob = R.ob
LIMB_BONES = ["upper_arm_parent.L", "upper_arm_parent.R", "thigh_parent.L", "thigh_parent.R"]


def joints_mine():
    out = np.zeros((S.N, 3)); Mw = np.array(ob.matrix_world)
    for i, n in enumerate(S.names):
        e = R.map["joints"][n]; pb = ob.pose.bones[e["bone"]]
        out[i] = (Mw[:3, :3] @ np.array(pb.head if e["end"] == "head" else pb.tail) + Mw[:3, 3]) * R.K
    return out


def enum_max(bone, prop):
    try: return int(ob.pose.bones[bone].id_properties_ui(prop).as_dict().get("max", 0))
    except Exception: return None


info = {b: {p: enum_max(b, p) for p in ("IK_parent", "pole_parent")} for b in LIMB_BONES}
info["torso"] = {"torso_parent": enum_max("torso", "torso_parent")}
print("ENUM", info)
found = {b: {k: ob.pose.bones[b][k] for k in ob.pose.bones[b].keys() if isinstance(ob.pose.bones[b][k], (int, float))} for b in LIMB_BONES + ["torso"]}

# target poses (puppet only, from rest)
slv = R.make_solver()
drags = []
for name in ("reach", "crouch", "step", "twist"):
    sc = R.scenario(name, 0.5, steps=24)
    pose, pins, ms, poses = pp.solve_drag(R, slv, sc, collect=True)
    drags.append((name, pose, poses))


def settings():
    yield "as_found", {}
    for v in range(0, 7):
        yield "IK_parent=%d" % v, {(b, "IK_parent"): v for b in LIMB_BONES}
    for v in range(0, 7):
        yield "pole_parent=%d" % v, {(b, "pole_parent"): v for b in LIMB_BONES}
    yield "FK_limb_follow=1", {(b, "FK_limb_follow"): 1.0 for b in LIMB_BONES}
    yield "neck_follow=1,head_follow=1", {("torso", "neck_follow"): 1.0, ("torso", "head_follow"): 1.0}
    yield "neck_follow=0", {("torso", "neck_follow"): 0.0}
    yield "torso_parent=0", {("torso", "torso_parent"): 0}


res = {}
for mode in ("ik", "fk"):
    tok = R.stretch_off() if mode == "ik" else None       # isolate the writer from the IK stretch error
    for lab, st in settings():
        R.clear_animation(); R.reset_pose(mode)
        for b in LIMB_BONES + ["torso"]:
            for k, v in found[b].items():
                if k not in ("IK_FK",): ob.pose.bones[b][k] = v
        for (b, p), v in st.items(): ob.pose.bones[b][p] = v
        R.reset_pose(mode)
        row = {}
        for name, pose, poses in drags:
            R.reset_pose(mode)
            fr = R.fit(pose, mode)
            err = float(np.linalg.norm(joints_mine() - pose.P, axis=1).max() * 1e3)
            # one write + one update per move, from rest (variant a): worst per-move error
            R.reset_pose(mode); corr = {}; items = R.plan(mode); worst = 0.0
            for p in poses:
                R.step(p, items, corr); worst = max(worst, float(np.linalg.norm(joints_mine() - p.P, axis=1).max() * 1e3))
            row[name] = dict(fit_mm=err, updates=fr["updates"], settled=fr["settled"], per_move_max_mm=worst)
        res["%s|%s" % (mode, lab)] = row
        print("WRITER %-3s %-28s " % (mode, lab) + " | ".join("%s fit %.2f mm (%d%s) per-move %.1f" % (k, v["fit_mm"], v["updates"], "" if v["settled"] else " NOT settled", v["per_move_max_mm"]) for k, v in row.items()), flush=True)
    if tok: R.stretch_restore(tok)
rvc.dump("writer_r3_real.json", dict(enum=info, found=found, rows=res))
