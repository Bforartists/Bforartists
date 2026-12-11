"""REVIEW v6.1, check E: the flip guard on ORDINARY chest drags (not the pull back through the spine axis). -- <out> <kind>
Chest skin grabbed (kit grab point, the window's Drag), hips pinned or free; directions side / forward / up / forward-up / back 50 mm; mouse steps of 4 and 12 mm
(slow and fast hand). Per mouse step: lag = grabbed point vs mouse target (mm, no settle in between, what the eye sees while moving), the largest joint jump; at the end the miss after settling.
Guard on vs off (Drag._flip_guard)."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW, V57 = G["C"], G["R"], G["S"], G["PW"], G["V57"]
rv.autokey(False)
def jn(*names):
    for n in names:
        for s in S.names:
            if s.split(":")[-1] == n or s == n: return s
hips = jn("Hips", "hips", "torso"); chest = jn("Spine2", "spine3", "chest", "spine.003", "Spine1")
up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); MM = R.K * 1e-3
dirs = dict(side=lat, side_neg=-lat, forward=fwd, up=up, fwd_up=(fwd + up) / math.sqrt(2), back50=-fwd)
def case(dname, step_mm, pinned, guard):
    PW.FLIP_GUARD[0] = guard; C.pins = {}; C.restore_all(C.init_snap); C.mem = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate()
    if pinned: C.toggle(hips, "PIN_LOC")
    P = C.joint_positions(); J = S.idx[chest]; hit = P[J] + fwd * 0.06 * R.height_world / 1.75
    plan = V57.plan_surface(S, P, J, hit, "auto", grab_ok=True); surf = dict(J=J, hit=hit, view=np.array(-fwd), plan=plan, mode="auto")
    d = C.begin_drag(plan["dj"], surf=surf); off = R.to_world(d.offP[J]); L = 50.0 if dname == "back50" else 120.0; n = max(1, int(round(L / step_mm))); v = dirs[dname]
    prev = d.sess.pose.P.copy(); lags = []; big = 0.0; h0 = getattr(d, "guard_hits", 0)
    for k in range(1, n + 1):
        tgt = hit + v * step_mm * 1e-3 * k; d.surface_move(tgt + off, "auto")
        now = d.sess.pose.P.copy(); big = max(big, float(np.linalg.norm(now - prev, axis=1).max()) / MM); prev = now
        lags.append(float(np.linalg.norm(R.to_world(d.sess._pt(d.sess.pose)) - (tgt + off)) * 1e3))
    rv.rest(d); end = float(np.linalg.norm(R.to_world(d.sess._pt(d.sess.pose)) - (tgt + off)) * 1e3)
    hits = getattr(d, "guard_hits", 0) - h0; d.cancel(); C.end_drag(); C.pins = {}
    return dict(dir=dname, step=step_mm, pinned=pinned, guard=guard, lag_median=round(float(np.median(lags)), 1), lag_max=round(max(lags), 1), largest_step_mm=round(big, 1), end_miss_after_settle=round(end, 1), guard_hits=hits)
PW.GUARD_K = float(os.environ.get("RV_GK", PW.GUARD_K)); res0 = dict(GK=PW.GUARD_K)
def back(off_mm, theta, guard):
    th = math.radians(theta); v = math.cos(th) * (-fwd) + math.sin(th) * lat
    PW.FLIP_GUARD[0] = guard; C.pins = {}; C.restore_all(C.init_snap); C.mem = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.toggle(hips, "PIN_LOC")
    P = C.joint_positions(); J = S.idx[chest]; hit = P[J] + fwd * off_mm * 1e-3
    plan = V57.plan_surface(S, P, J, hit, "auto", grab_ok=True); d = C.begin_drag(plan["dj"], surf=dict(J=J, hit=hit, view=np.array(-fwd), plan=plan, mode="auto")); off = R.to_world(d.offP[J])
    prev = d.sess.pose.P.copy(); big = 0.0
    for k in range(1, 25):
        d.surface_move(hit + v * 5e-3 * k + off, "auto"); now = d.sess.pose.P.copy(); big = max(big, float(np.linalg.norm(now - prev, axis=1).max()) / MM); prev = now
    d.cancel(); C.end_drag(); C.pins = {}; return big
if os.environ.get("RV_BACK") == "1":
    bk = []
    for off_ in (0, 30, 60):
        for th_ in (0, 5, -5, 10, -10, 20, -20, 30, -30):
            bk.append((off_, th_, round(back(off_, th_, False), 1), round(back(off_, th_, True), 1)))
    res0["back_pull"] = dict(n=len(bk), over100_off=sum(x[2] > 100 for x in bk), over100_on=sum(x[3] > 100 for x in bk), worst_off=max(x[2] for x in bk), worst_on=max(x[3] for x in bk))
    rv.log("BACK", json.dumps(res0))
rows = []
for dname in dirs:
    for step in (4.0, 12.0):
        for pinned in (True, False):
            for g in (False, True): rows.append(case(dname, step, pinned, g)); rv.log("FL", rows[-1])
def agg(g, pinned=None):
    r = [x for x in rows if x["guard"] == g and (pinned is None or x["pinned"] == pinned)]
    return dict(n=len(r), fired_in=sum(x["guard_hits"] > 0 for x in r), hits=sum(x["guard_hits"] for x in r), lag_median=round(float(np.median([x["lag_median"] for x in r])), 1), lag_max=max(x["lag_max"] for x in r), worst_step=max(x["largest_step_mm"] for x in r), end_miss_max=max(x["end_miss_after_settle"] for x in r))
res = dict(res0, kind=KIND, off=agg(False), on=agg(True), on_pinned=agg(True, True), off_pinned=agg(False, True), rows=rows)
rv.log("FLIP61", json.dumps({k: res[k] for k in ("kind", "GK", "off", "on", "off_pinned", "on_pinned") })); rv.dumpj("flip61_%s.json" % KIND, res)
