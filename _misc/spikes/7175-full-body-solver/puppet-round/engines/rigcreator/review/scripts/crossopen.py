"""A shot animated in one add-on state, opened in the other.
  make_ik  (add-on on): IK as stored. Keys at 1, 11, 21 made with the rig's IK controls and the body control, plus a puppet hand drag at 11
           through the review wrapper's IK map (keep mode). Left arm switch keyed IK (1) -> FK (21) through the property group. Saves a copy.
  make_fk  (add-on off): FK as stored. Keys made with the FK controls, plus a puppet hand drag at 11 with the tester's FK map. Saves a copy.
  read     (either state): open a saved copy, sample frames 1..21, compare with the samples written by the make step.
usage: crossopen.py <make_ik|make_fk|read> <name>"""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
import os
step, name = sys.argv[sys.argv.index("--") + 1:][:2]
if step == "make_ik": os.environ["RV_MAP"] = "<work>/engines/rigcreator/review/rig/map_ik.json"
from rv import *

SAMPLES = RV + "/out/cross_%s_samples.json" % name
COPY = RV + "/tmp/cross_%s.blend" % name


def sample():
    o = []
    for f in range(1, 22):
        sc.frame_set(f); R.vl.update(); o.append(rt.mesh_points(R).tolist())
    return o


def key(names, f):
    for c in names: R.key_controls([c], f, switch_props=False)


if step == "make_ik":
    zero(); g = grp(); log("group as stored", group_vals())
    ctl = ["ik_leg_L", "ik_leg_R", "ik_arm_L.003", "ik_arm_R.003", "polearm_L", "polearm_R", "Root_hip"]
    poses = {1: [("ik_arm_R.003", FWD * 0.15 + UP * 0.10), ("ik_leg_L", FWD * 0.10), ("Root_hip", -UP * 0.05)],
             21: [("ik_arm_R.003", FWD * 0.25 + UP * 0.25), ("ik_arm_L.003", -FWD * 0.10), ("ik_leg_R", FWD * 0.15 + UP * 0.05), ("Root_hip", -UP * 0.08 + FWD * 0.05)]}
    for f, ops in poses.items():
        R.reset_pose(None); sc.frame_set(f)
        for c, v in ops: mov(c, v)
        key(ctl, f)
    # switch keyed on the left arm: IK at 1, FK at 21 (FK controls keyed at rest)
    for f, v in ((1, 1.0), (21, 0.0)):
        sc.frame_set(f); g.arm_ik_fk_L = v; ob.keyframe_insert('RGC_Armature_GrupsProps[0].arm_ik_fk_L', frame=f)
    sc.frame_set(11); R.vl.update()
    # puppet hand drag at 11 with the IK map (the switch read through the property group)
    from rcswitch import RigG
    Rg = RigG(MAP, RV + "/tmp"); slv = Rg.make_solver()
    log("limb modes found through the group:", {ln: Rg.limb_mode_found(ln) for ln in Rg.limbs})
    pose = Rg.read_pose()[0]; j = Rg.role("hand"); disp = FWD * 0.06 * H
    sess = pp.DragSession(Rg, slv, "keep").press(pose.copy(), j); t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release(); key(sess.controls, 11)
    log("drag at 11 wrote", sess.controls)
    s = sample(); json.dump(s, open(SAMPLES, "w"))
    bpy.ops.wm.save_as_mainfile(filepath=COPY, copy=True)
    log("saved", COPY)
elif step == "make_fk":
    zero()
    ops = {1: [("rot", "fk_arm_R.001", "Z", 40.0), ("rot", "fk_leg_L.001", "X", -20.0), ("mov", "Root_hip", -UP * 0.03)],
           21: [("rot", "fk_arm_R.001", "Z", 70.0), ("rot", "fk_arm_R.002", "X", 40.0), ("rot", "fk_leg_R.001", "X", -25.0), ("rot", "fk_leg_R.002", "X", 30.0), ("mov", "Root_hip", FWD * 0.04)]}
    written = rt.written_controls(R)
    for f, o in ops.items():
        R.reset_pose(None); sc.frame_set(f)
        for op in o:
            if op[0] == "rot": rot(op[1], op[2], op[3])
            else: mov(op[1], op[2])
        key(written, f)
    sc.frame_set(11); R.vl.update()
    d = drag("hand", n=10, keep_state=True); key(written, 11)
    log("drag at 11: miss %.2f mm" % d["miss_mm"])
    s = sample(); json.dump(s, open(SAMPLES, "w"))
    bpy.ops.wm.save_as_mainfile(filepath=COPY, copy=True)
    log("saved", COPY)
else:
    ref = json.load(open(SAMPLES)); s = sample()
    per = [rt.maxd(np.array(a), np.array(b)) for a, b in zip(ref, s)]
    bad = []
    for fc in R._fcurves():
        try: ob.path_resolve(fc.data_path)
        except Exception: bad.append(fc.data_path)
    out = dict(addon=ADDON, group=group_vals(), per_frame_mesh_mm=per, max_mm=max(per), frames_over_1mm=sum(1 for p in per if p > 1.0), fcurves_not_resolving=bad)
    log("READ %s addon=%s: mesh vs the state it was made in, max %.1f mm, frames over 1 mm %d of 21; per frame %s; fcurves that do not resolve: %s" % (name, ADDON, max(per), out["frames_over_1mm"], [round(p, 1) for p in per], bad))
    dump("cross_%s_read_%s.json" % (name, "on" if ADDON else "off"), out)
