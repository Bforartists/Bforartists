"""A long session: 30 drags in a row without reset, different joints, 0 / 1 / 2 / 4 pins, pins switched on and off in the middle of drags, some erratic hand paths.
Per drag: miss, rig-vs-solver gap, read-back at the next press, pin slip. Over the session: drift of the feet that stay pinned, controls that end in odd values (Euler beyond 180 deg,
quaternion length off 1), stretch of the rig. Then KEYS: a pose keyed at frame 1 and another at frame 20 through the kit's key path (Rig.key_controls after release, as the window
does with auto key), mesh at 1 and 20 against the posed mesh, and frame 10 against the average.
bforartists -b <blend> --python long.py -- <map> <out.json> - [seed=7] [n=30]"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drg as G
import numpy as np
import bpy
R, S, IJ, MM, K = G.R, G.S, G.IJ, G.MM, G.K
rng = np.random.default_rng(int(G.OPT.get("seed", 7))); N = int(G.OPT.get("n", 30)); m = 1.0 * K
R.clear_animation(); R.reset_pose(None); R.vl.update()
JOINTS = ["hand_end_R", "hand_end_L", "head_end", "hips", "uarm_R", "uarm_L", "foot_L", "shin_R", "spine2", "farm_L"]
PINSETS = {0: [], 1: [("hips", "both")], 2: [("hips", "both"), ("hand_L", "both")], 4: [("hips", "both"), ("hand_L", "both"), ("hand_R", "both"), ("head", "both")]}
feet0 = R.joint_world()[0][[IJ["foot_L"], IJ["foot_R"]]].copy()
rows = []
for k in range(N):
    jn = JOINTS[int(rng.integers(len(JOINTS)))]; npin = [0, 1, 2, 4][int(rng.integers(4))]
    pins = [p for p in PINSETS[npin] if not (p[0] == jn or (p[0] == "hand_L" and jn in ("hand_end_L", "farm_L", "uarm_L")) or (p[0] == "hand_R" and jn in ("hand_end_R", "uarm_R")) or (p[0] == "head" and jn == "head_end"))]
    feet_on = rng.random() < 0.8
    pinned = None if feet_on else []
    a = G.pt(jn); off = rng.normal(size=3); off = off / np.linalg.norm(off) * rng.uniform(0.06, 0.22) * m
    erratic = rng.random() < 0.3
    ev = G.hand_events(a, [a + off * 0.5 + rng.normal(size=3) * 0.03 * m, a + off], rng, bulge=float(rng.uniform(-0.3, 0.3)), erratic=erratic)
    mid = None
    if rng.random() < 0.4:
        mvk = [i for i, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[int(0.5 * len(mvk))]
        if pins and rng.random() < 0.5: pj = pins[0][0]; mid = {kk: (lambda s, pj=pj: s.clear_pin(pj))}; what = "unpin " + pj
        else:
            pj = [x for x in ("hips", "knee_L", "shin_L", "farm_R", "hand_L") if x in IJ and x != jn and x not in [p[0] for p in pins]][0]; mid = {kk: (lambda s, pj=pj: s.set_pin(pj, "loc"))}; what = "pin " + pj
    else: what = None
    r, sess = G.run_drag(jn, ev, pins=pins, mid=mid, pinned=pinned)
    feet = R.joint_world()[0][[IJ["foot_L"], IJ["foot_R"]]]
    r.update(k=k, npins=npin, feet_default=feet_on, erratic=erratic, mid=what, feet_drift_mm=[round(float(x) / MM, 1) for x in np.linalg.norm(feet - feet0, axis=1)])
    if not feet_on or jn in ("foot_L", "shin_R"): feet0 = feet.copy()      # the feet were free or dragged in this drag: their new place is the reference
    rows.append(r); print("LONG", k, jn, npin, "feet" if feet_on else "nofeet", "erratic" if erratic else "", what, json.dumps({q: r[q] for q in ("miss_mm", "solver_miss_mm", "gap_max_mm", "readback_mm", "next_press_vs_solver_mm", "slip_max_mm", "jump_max_mm", "stretch_max_mm", "feet_drift_mm", "unfollowed")}), flush=True)
odd = []
for it in R.plan("keep"):
    pb = R.pb[it[0]]
    if pb.rotation_mode == 'QUATERNION':
        L = pb.rotation_quaternion.magnitude
        if abs(L - 1) > 1e-3: odd.append((pb.name, "quat length %.4f" % L))
    elif pb.rotation_mode != 'AXIS_ANGLE':
        e = [math.degrees(x) for x in pb.rotation_euler]
        if max(abs(x) for x in e) > 180: odd.append((pb.name, "euler %s" % [round(x, 1) for x in e]))
    if any(abs(s - 1) > 1e-4 for s in pb.scale): odd.append((pb.name, "scale %s" % list(pb.scale)))
out = dict(rows=rows, odd_controls=odd, readback_max=max(r["readback_mm"] for r in rows), gap_max=max(r["gap_max_mm"] for r in rows))
print("ODD", odd, flush=True)
# ---- KEYS: pose A keyed at frame 1, pose B keyed at frame 20 through the kit's key path
sc = bpy.context.scene; R.clear_animation(); R.reset_pose(None); R.vl.update(); sc.frame_set(1)
def key_after(jn, off, pins, frame):
    a = G.pt(jn); ev = G.hand_events(a, [a + off * m], np.random.default_rng(frame)); r, sess = G.run_drag(jn, ev, pins=pins)
    n = R.key_controls(sess.controls, frame, switch_props='changed', changed_switches=[]); return G.mesh_world(), n, r
XA, nA, rA = key_after("hand_end_R", 0.25 * G.FWD + 0.25 * G.UP, [("hips", "both")], 1)
sc.frame_set(20); R.vl.update()
XB, nB, rB = key_after("head_end", 0.10 * G.FWD - 0.12 * G.UP + 0.06 * G.RIGHT, [("hips", "both")], 20)
res = {}
for f in (1, 10, 20, 30):
    sc.frame_set(f); R.vl.update(); X = G.mesh_world()
    res[f] = dict(vs_A_mm=round(float(np.linalg.norm(X - XA, axis=1).max() * 1e3), 3), vs_B_mm=round(float(np.linalg.norm(X - XB, axis=1).max() * 1e3), 3),
                  vs_mid_mm=round(float(np.linalg.norm(X - 0.5 * (XA + XB), axis=1).max() * 1e3), 1))
out["keys"] = dict(keys_A=nA, keys_B=nB, frames=res, fcurves=len(R._fcurves()))
print("KEYS", json.dumps(out["keys"]), flush=True)
json.dump(out, open(G.OUT, "w"), indent=1, default=str)
