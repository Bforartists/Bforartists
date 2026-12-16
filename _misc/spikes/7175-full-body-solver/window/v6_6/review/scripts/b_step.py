"""RV66 reviewer (item B): what ONE drag step costs (Drag.move: solve + write to the rig + update, the window's own call per mouse move), headless, wall clock.
Two pulls (left knee out and up past the hip limit, right foot pinned; right hand forward-up past reach, both feet pinned), 50 mouse steps of 10 mm, 3 reps each,
interleaved over the settings: strength 0 (= the old solver), 0.5, 1.0, each with the exact and the fast level solve. Per setting: mean, p95, max of all steps.
bforartists -b <rig> --python b_step.py -- <plain|rigify> <out json>    env: PUPPET_CODE, PUPPET_TUNING=1, PUPPET_PRIORITY=1"""
import sys, os, json, time
K = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/review/kit")
sys.path.insert(0, K + "/tests/p60")
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUTF = A[0], A[1]
import numpy as np, bpy, h60
G = h60.init(KIND, os.path.dirname(OUTF)); PW = G["PW"]; C = G["C"]; R = G["R"]; S = G["S"]; P = bpy.context.window_manager.puppet_w5
import solve_priority as SPm
if KIND == "plain": N = dict(knee="mixamorig:LeftLeg", footR="mixamorig:RightFoot", footL="mixamorig:LeftFoot", hand="mixamorig:RightHand")
else: N = dict(knee="shin_L", footR="foot_R", footL="foot_L", hand="hand_R")
init = C.snap_all()
def reset():
    C.restore_all(init); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
def pull(which):
    reset()
    if which == "knee": C.toggle(N["footR"], "PIN_LOC"); jn = N["knee"]; dv = np.asarray(R.lat) + 0.6 * np.asarray(R.up)
    else: C.toggle(N["footR"], "PIN_LOC"); C.toggle(N["footL"], "PIN_LOC"); jn = N["hand"]; dv = np.asarray(R.fwd) + 0.8 * np.asarray(R.up)
    dv = dv / np.linalg.norm(dv); j = S.idx[jn]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]).copy(); ms = []
    for k in range(1, 51): ms.append(d.move(p0 + dv * 0.010 * k))
    d.cancel(); C.end_drag(); return ms
SET = [(0.0, False), (0.5, False), (0.5, True), (1.0, False), (1.0, True)]
res = {}
for rep in range(3):
    for s, fast in SET:
        P.soft_limits = s; SPm.L1_FAST = fast
        for w in ("knee", "hand"): res.setdefault("%s s=%.1f %s" % (w, s, "fast" if fast else "exact"), []).extend(pull(w))
out = {k: dict(n=len(v), mean=round(float(np.mean(v)), 1), p95=round(float(np.percentile(v, 95)), 1), max=round(float(np.max(v)), 1)) for k, v in res.items()}
json.dump(dict(kind=KIND, steps=out), open(OUTF, "w"), indent=1)
for k, v in out.items(): print("RV66B", KIND, k, v)
