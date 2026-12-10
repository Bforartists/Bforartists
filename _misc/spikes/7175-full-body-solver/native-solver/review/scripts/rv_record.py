"""REVIEW recorder: fresh instances of PuppetSolver.solve from the window's own drag path (puppet_window Drag -> DragSession.step / settle / polish / release),
with the review's own gestures: several pins on feet and hands, rotation pins, LOCK stop / rotation / joint, chest and hips drags, pins switched on and off
mid-drag, flicks, settle + release (the tight solves), GRAB-POINT drags (a point of the bone off its axis, the window's skin drag), and contact holds with
three overlapping contacts. Recording uses the builder's nspack.pack_call (the format the C++ reads).  -- <out> <plain|rigify|tentacle> [holds=1]"""
import sys, os, json, math, time
sys.path.insert(0, os.environ["NS_WORK"] + "/scripts"); sys.path.insert(0, os.environ["PUPPET_TESTS"])
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = A[1]; OPT = dict(a.split("=", 1) for a in A[2:]); HOLDS = OPT.get("holds", "1") == "1"
import numpy as np, bpy, rv, scn61, nsd, nspack
G = rv.init({"plain": "plain", "rigify": "rigify", "tentacle": "tentacle"}[KIND], OUT)
C, R, S, E = G["C"], G["R"], G["S"], G["E"]
import solve_puppet as SP, puppet_v61_live as LIVE
sc = rv.sc(); up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); H = R.height_world
def log(*a): print("RVREC", *a, flush=True)
state = dict(f=None, sids={}, n=0, unsupported=0, grab=0, scen_i=-1)
orig = SP.PuppetSolver.solve
def rec_solve(self, pose, pins, drag, ref=None, **kw):
    t0 = time.perf_counter(); out = orig(self, pose, pins, drag, ref=ref, **kw); dt = time.perf_counter() - t0
    f = state["f"]
    if f is None: return out
    if id(self.S) not in state["sids"]:
        sid = len(state["sids"]); state["sids"][id(self.S)] = sid; nsd.write_record(f, 1, nspack.pack_skeleton(self.S, sid))
    d = nspack.pack_call(SP, self, state["sids"][id(self.S)], pose, pins, drag, ref, kw, out, dt)
    d["rv_scenario"] = np.array([state["scen_i"]], np.int64)
    if "unsupported" in d: state["unsupported"] += 1
    if d.get("has_grab"): state["grab"] += 1
    nsd.write_record(f, 2, d); state["n"] += 1
    return out
SP.PuppetSolver.solve = rec_solve
def start(tag):
    state["f"] = open(os.path.join(OUT, "%s_%s.nsd" % (KIND, tag)), "wb"); state["sids"] = {}; state["n"] = 0; state["grab"] = 0; state["unsupported"] = 0
    nsd.write_record(state["f"], 0, dict(kind_name=0, N=S.N, ndof=int(S.total_dof), K=float(R.K), height=float(R.height), **nspack.pack_globals(SP)))
def stop(tag):
    state["f"].close(); state["f"] = None; log("RECORDED", KIND, tag, "calls", state["n"], "grab", state["grab"], "unsupported", state["unsupported"])
def fj(*cands):
    for c in cands:
        for n in S.names:
            if n.split(":")[-1].lower() == c.lower(): return n
    raise KeyError(cands)
def smooth(t): return t * t * (3 - 2 * t)
SCEN = []
def run(name, pins=(), dj=None, delta=None, events=(), nm=40, settle=False, grab=None, flick=False):
    """pins: [(joint, what)] switched before the press; events: [(k, joint, what)] mid-drag; grab: (along fraction to the child, lateral offset world vector) -> the dragged point is that point of dj's bone"""
    state["scen_i"] = len(SCEN); SCEN.append(name); snap = C.snap_all()
    for jn, what in pins: C.toggle(jn, what)
    j = S.idx[dj]; d = C.begin_drag(j); sess = d.sess
    if grab is not None:
        kids = [c for c in range(S.N) if S.parent[c] == j]; c = kids[0] if kids else j; P0 = sess.pose0.P
        pw = R.to_world(P0[j] + grab[0] * (P0[c] - P0[j])) + np.asarray(grab[1], float)
        sess.grab = np.asarray(R.grab_from_world(sess.pose0, j, pw), float).copy()
    p0 = np.asarray(R.to_world(sess._pt(sess.pose0)), float)
    ks = [nm // 3, 2 * nm // 3, nm] if flick else range(1, nm + 1)
    for k in ks:
        for (kk, jn, what) in events:
            if kk == k: d.apply(jn, what)
        d.move(p0 + np.asarray(delta, float) * smooth(k / nm))
    if settle: rv.rest(d); d.finish(False, sc.frame_current)
    else: d.cancel()
    C.end_drag(); C.restore_all(snap); C.toggle(S.names[0], "CLEAR_ALL"); R.rebind(); R.vl.update()
    log("scenario", name)
LIVE.S["on"] = False; rv.autokey(False)
start("drag")
if KIND == "tentacle":
    tip = "t12.tip"
    run("pins t03 + tip, drag t08", [("t03", "PIN_LOC"), (tip, "PIN_LOC")], "t08", lat * 0.15 * H, settle=True)
    run("lock stop t05, drag tip", [("t05", "LOCK_STOP")], tip, (fwd + up) * 0.2 * H, settle=True)
    run("lock rot t08, drag tip side", [("t08", "LOCK_ROT")], tip, lat * 0.25 * H)
    run("pin loc+rot tip, drag t10", [(tip, "PIN_LOC"), (tip, "PIN_ROT")], "t10", fwd * 0.1 * H, settle=True)
    run("lock joint t06, drag t09", [("t06", "LOCK_JOINT")], "t09", lat * 0.12 * H)
    run("mid-drag pin t04 on/off", [], tip, -up * 0.25 * H, events=[(12, "t04", "PIN_LOC"), (28, "t04", "PIN_LOC")])
    run("flick tip", [], tip, (lat - up) * 0.3 * H, flick=True, settle=True)
    run("grab t06 off axis, pull side", [], "t06", lat * 0.12 * H, grab=(0.5, fwd * 0.03 * H), settle=True)
    run("grab t10 off axis, pull up", [("t03", "PIN_LOC")], "t10", up * 0.15 * H, grab=(0.5, lat * 0.02 * H))
else:
    lf, rf, lh, rh = (scn61.jname(S, k) for k in ("lfoot", "rfoot", "lhand", "rhand")); hips, chest, head = (scn61.jname(S, k) for k in ("hips", "chest", "head"))
    larm = fj("LeftArm", "uarm_L"); lfa = fj("LeftForeArm", "farm_L"); lleg = fj("LeftLeg", "shin_L"); lup = fj("LeftUpLeg", "thigh_L")
    FEET = [(lf, "PIN_LOC"), (rf, "PIN_LOC")]; FOUR = FEET + [(lh, "PIN_LOC"), (rh, "PIN_LOC")]
    run("four pins, hips down", FOUR, hips, -up * 0.10 * H, settle=True)
    run("four pins, hips fwd", FOUR, hips, fwd * 0.08 * H)
    run("feet + right hand loc+rot, chest side", FEET + [(rh, "PIN_LOC"), (rh, "PIN_ROT")], chest, lat * 0.12 * H, settle=True)
    run("feet + lock joint elbow, drag left hand", FEET + [(lfa, "LOCK_JOINT")], lh, (fwd + up) * 0.25 * H)
    run("feet + lock stop chest, drag head", FEET + [(chest, "LOCK_STOP")], head, (fwd + lat) * 0.08 * H, settle=True)
    run("right foot pinned + lock rot knee, drag left foot", [(rf, "PIN_LOC"), (lleg, "LOCK_ROT")], lf, (fwd + up) * 0.10 * H)
    run("four pins, drag head back", FOUR, head, -fwd * 0.10 * H)
    run("feet + hips pinned, chest fwd", FEET + [(hips, "PIN_LOC")], chest, fwd * 0.12 * H, settle=True)
    run("feet + chest pinned, hips side", FEET + [(chest, "PIN_LOC")], hips, lat * 0.10 * H)
    run("feet, drag rh, pin lh on/off, lock chest mid-drag", FEET, rh, (fwd + up) * 0.3 * H, events=[(10, lh, "PIN_LOC"), (25, lh, "PIN_LOC"), (30, chest, "LOCK_STOP")], settle=True)
    run("feet, flick left hand", FEET, lh, (lat + up) * 0.4 * H, flick=True, settle=True)
    run("feet, drag left foot rot-pinned", FEET + [(lf, "PIN_ROT")], lf, fwd * 0.08 * H)
    run("grab chest off axis, pull side (feet + hips pinned)", FEET + [(hips, "PIN_LOC")], chest, lat * 0.12 * H, grab=(0.5, fwd * 0.08 * H), settle=True)
    run("grab chest off axis, pull side (feet pinned)", FEET, chest, -lat * 0.10 * H, grab=(0.3, fwd * 0.08 * H))
    run("grab upper arm mid-bone, pull fwd", FEET, larm, fwd * 0.15 * H, grab=(0.5, up * 0.02 * H), settle=True)
    run("grab thigh, pull fwd", [(rf, "PIN_LOC")], lup, fwd * 0.12 * H, grab=(0.5, fwd * 0.04 * H))
    run("grab head off axis, pull side", FEET, head, lat * 0.08 * H, grab=(0.5, fwd * 0.06 * H), settle=True)
    run("grab hips off axis, pull fwd", FEET, hips, fwd * 0.08 * H, grab=(0.0, lat * 0.08 * H))
stop("drag")
json.dump(dict(kind=KIND, scenarios=SCEN), open(os.path.join(OUT, "scenarios_%s.json" % KIND), "w"), indent=1)
if not HOLDS or KIND == "tentacle": log("DONE"); sys.exit(0)
# ------------------------------------------------------------------ contact holds: three overlapping contacts (both feet and a hand), built as an animator does (PIN with Auto key, then poses)
state["scen_i"] = 1000
rv.autokey(True); sc.frame_start = 1; sc.frame_end = 40
for f in (1, 40): rv.at(f); rv.key_all(f)
def sw(f, jn): rv.at(f); rv.toggle(jn, "PIN_LOC")
def pose(f, jn, dl): rv.at(f); rv.drag(jn, dl)
sw(2, lf); pose(4, hips, -up * 0.04 * H); sw(6, rf); sw(9, lh); pose(12, chest, lat * 0.03 * H); pose(16, hips, fwd * 0.04 * H); pose(19, head, fwd * 0.03 * H); sw(22, lf); sw(26, lh); pose(28, rh, up * 0.05 * H); sw(30, rf)
rv.autokey(False); rv.at(1)
cons = E.holding(); log("contacts", [(c["jn"], c["a"], c["e"]) for c in cons])
allf = sorted({round(c["a"] + 0.25 * k, 6) for c in cons for k in range(0, int(round((c["e"] - c["a"]) / 0.25)) + 1)})
def fs(t): sc.frame_set(int(math.floor(t + 1e-9)), subframe=float(t - math.floor(t + 1e-9)))
LIVE.S["on"] = True; LIVE.mark_dirty(); fs(allf[0]); start("hold3"); n0 = LIVE.S["solved"]
for t in allf: fs(t)
log("hold frames", len(allf), "solved", LIVE.S["solved"] - n0); stop("hold3"); log("DONE")
