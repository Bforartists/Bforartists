"""REVIEW v6: a long session. 30 drags in a row on one rig, no reset between them, random joints, random pins (feet stay pinned on a biped), a pin added or removed in the middle of
every third drag, every drag 15-25 mouse samples through step() + a release, as a window does. After every drag: read gap of the next press (rig vs the puppet FK of the read pose), slip of
the session-long pins since the start, keys written. At the end: control channels (largest euler angle, quaternions far from unit, scale changes), drift of the feet.
bforartists -b <copy.blend> --python sess30.py -- <kind: biped|chain> <out json> [map=<map>|map=auto|map=plain] [mode=fk|keep] [seed=1]"""
import sys, os, json, math
CODE = os.environ["PUPPET_CODE"].replace("\\", "/"); HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]; OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a)
MODE = OPT.get("mode", "fk"); TMP = os.environ.get("TEMP", "."); rng = np.random.default_rng(int(OPT.get("seed", "1")))
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)] or [o.name for o in bpy.data.objects if o.type == 'MESH']
if OPT.get("map") == "plain":
    import plain5; mj = plain5.auto_map(arm, meshes)
elif OPT.get("map") == "auto":
    import automap; mj = automap.auto_map(arm, meshes, "auto")
else: mj = json.load(open(OPT["map"]))
mp = os.path.join(TMP, "map_%d.json" % os.getpid()); json.dump(mj, open(mp, "w"))
R = pp.Rig(mp, TMP); S = R.S; K = R.K; MM = K * 1e-3; SOLV = R.make_solver("puppet")
items = R.plan(MODE); ctr = [it[0] for it in items]
def chans():
    out = {}
    for c in ctr:
        pb = R.pb[c]
        e = np.degrees(np.abs(np.array(pb.rotation_euler))).max() if pb.rotation_mode not in ("QUATERNION", "AXIS_ANGLE") else 0.0
        q = np.array(pb.rotation_quaternion); out[c] = dict(euler_max_deg=float(e), quat_norm=float(np.linalg.norm(q)), quat_w=float(q[0]), scale_dev=float(np.abs(np.array(pb.scale) - 1).max()), loc=float(np.linalg.norm(np.array(pb.location))), mode=pb.rotation_mode)
    return out
names = S.names; idx = S.idx
if KIND == "biped":
    def f(*c):
        for n in c:
            if n in idx: return n
    feet = [n for n in (f("foot_L", "mixamorig:LeftFoot"), f("foot_R", "mixamorig:RightFoot")) if n]
    drag_pool = [n for n in (f("hand_end_R", "mixamorig:RightHand.tip"), f("hand_end_L", "mixamorig:LeftHand.tip"), f("hips", "mixamorig:Hips"), f("head_end", "mixamorig:HeadTop_End.tip"), f("spine3", "spine2", "mixamorig:Spine2"),
                                 f("farm_R", "mixamorig:RightForeArm"), f("shin_L", "mixamorig:LeftLeg"), f("foot_L", "mixamorig:LeftFoot")) if n]
    pin_pool = [n for n in (f("hips", "mixamorig:Hips"), f("hand_L", "mixamorig:LeftHand"), f("hand_R", "mixamorig:RightHand"), f("head", "mixamorig:Head"), f("spine3", "spine2", "mixamorig:Spine2"), f("farm_L", "mixamorig:LeftForeArm")) if n]
else:
    feet = [names[0]]
    drag_pool = [n for n in names if S.is_end[idx[n]]] + [n for n in names[len(names) // 2:] if not S.is_end[idx[n]]]
    pin_pool = [n for n in names[1:] if not S.is_end[idx[n]]]
R.clear_animation(); R.reset_pose(MODE); R.vl.update()
P_start = R.joint_world()[0]; nk0 = R.count_keys(); c0 = chans(); rows = []
for k in range(30):
    pose = R.read_pose()[0]; Prig = R.joint_world()[0]; gap = float(np.linalg.norm(pose.P - Prig, axis=1).max() / MM)
    dn = str(rng.choice([n for n in drag_pool if n not in feet] or drag_pool)); dj = idx[dn]
    extra = [str(x) for x in rng.choice([n for n in pin_pool if n != dn], size=int(rng.integers(0, 3)), replace=False)] if len([n for n in pin_pool if n != dn]) >= 2 else []
    pins = [dict(joint=n, kind="both") for n in feet if n != dn] + [dict(joint=n, kind=str(rng.choice(["loc", "both"]))) for n in extra]
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pins, locks=[], authored=False)
    a = pose.P[dj].copy(); v = rng.normal(size=3); v /= np.linalg.norm(v); L = rng.uniform(0.05, 0.20) * 1000 * MM; n = int(rng.integers(15, 26)); toggled = None
    for s in range(1, n + 1):
        if k % 3 == 2 and s == n // 2:
            if extra and rng.random() < 0.5: sess.clear_pin(extra[0]); toggled = ("off", extra[0])
            else:
                cand = [x for x in pin_pool if x != dn and x not in extra]
                if cand: c_ = str(rng.choice(cand)); sess.set_pin(c_, "loc"); toggled = ("on", c_)
        sess.step(R.to_world(a + v * L * s / n))
    res = sess.release(); P1 = R.joint_world()[0]
    slip_feet = max([float(np.linalg.norm(P1[idx[n]] - P_start[idx[n]]) / MM) for n in feet if n != dn] or [0.0])
    rows.append(dict(k=k, dragged=dn, pins=[p["joint"] + ":" + p["kind"] for p in pins], toggled=toggled, press_read_gap_mm=round(gap, 3), miss_mm=round(float(np.linalg.norm(P1[dj] - (a + v * L)) / MM), 1),
                     feet_drift_since_start_mm=round(slip_feet, 2), unfollowed=len(res.get("unfollowed") or []) if isinstance(res, dict) else None, keys=R.count_keys() - nk0))
    print("DRAG", json.dumps(rows[-1]), flush=True)
c1 = chans()
wound = dict(euler_max_deg_start=max([c["euler_max_deg"] for c in c0.values()], default=0), euler_max_deg_end=max([c["euler_max_deg"] for c in c1.values()], default=0),
             quat_norm_dev_end=max([abs(c["quat_norm"] - 1) for c in c1.values() if c["mode"] == "QUATERNION"], default=0), quat_w_negative=[n for n, c in c1.items() if c["mode"] == "QUATERNION" and c["quat_w"] < 0],
             scale_dev_end=max([c["scale_dev"] for c in c1.values()], default=0))
fin = R.read_pose()[0]; gap_end = float(np.linalg.norm(fin.P - R.joint_world()[0], axis=1).max() / MM)
out = dict(kind=KIND, code=CODE, rows=rows, wound=wound, read_gap_end_mm=gap_end, read_gap_max_mm=max(r["press_read_gap_mm"] for r in rows), feet_drift_max_mm=max(r["feet_drift_since_start_mm"] for r in rows), keys=R.count_keys() - nk0)
json.dump(out, open(OUT, "w"), indent=1); print("SUMMARY", json.dumps({k: v for k, v in out.items() if k != "rows"})); print("DONE")
