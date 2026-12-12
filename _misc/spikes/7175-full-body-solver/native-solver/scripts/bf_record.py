"""Step 2: record every PuppetSolver.solve call (inputs and outputs, neutral arrays) of real kit runs: a drag battery and a contact-hold pass. -- <out> <plain|rigify|tentacle> [nmove=N] [sub=0.25]"""
import sys, os, json, math, time
sys.path.insert(0, os.environ["NS_SCRIPTS"]); sys.path.insert(0, os.environ["PUPPET_TESTS"])
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = A[1]; OPT = dict(a.split("=", 1) for a in A[2:])
SKIPDRAG = OPT.get("skipdrag") == "1"; SKIPHOLD = OPT.get("skiphold") == "1"; EXTRA = OPT.get("extra") == "1"; HTAG = OPT.get("tag", "hold"); NMOVE = int(OPT.get("nmove", "50")); SUB = float(OPT.get("sub", "0.25"))
import numpy as np, bpy, rv, scn61, nsd, nspack
G = scn61.open_scene({"plain": "blind_plain", "rigify": "blind_rigify", "tentacle": "tentacle"}[KIND], OUT)
C, R, S, E = G["C"], G["R"], G["S"], G["E"]; pp = G["pp"]
import solve_puppet as SP, puppet_v61_live as LIVE
sc = rv.sc(); up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); H = R.height_world
def jn_of(role):
    if KIND == "tentacle": return {"tip": "t12.tip", "t12": "t12", "t08": "t08", "t05": "t05", "t03": "t03"}[role]
    return scn61.jname(S, role)
if KIND == "tentacle":
    DRAGS = [("tip", fwd * 0.30 * H), ("tip", up * -0.25 * H), ("tip", lat * 0.30 * H), ("t12", (up + fwd) * 0.2 * H), ("t08", fwd * 0.2 * H), ("t08", lat * 0.2 * H), ("t05", (fwd + lat) * 0.1 * H), ("t03", lat * 0.08 * H)]; PINS = []
else:
    DRAGS = [("lhand", (fwd + up) * 0.25 * H), ("rhand", (lat + fwd * 0.5) * 0.30 * H), ("lhand", -up * 0.35 * H), ("rhand", up * 0.4 * H), ("head", fwd * 0.12 * H), ("chest", lat * 0.10 * H), ("hips", -up * 0.12 * H), ("hips", fwd * 0.15 * H),
             ("lfoot", (fwd + up) * 0.10 * H), ("rfoot", lat * 0.12 * H)]; PINS = ["lfoot", "rfoot"]
def log(*a): print("NS", *a, flush=True)
# ------------------------------------------------------------------ recorder
state = dict(f=None, sids={}, n=0, unsupported=0, errors=0)
orig = SP.PuppetSolver.solve
def rec_solve(self, pose, pins, drag, ref=None, **kw):
    t0 = time.perf_counter(); out = orig(self, pose, pins, drag, ref=ref, **kw); dt = time.perf_counter() - t0
    f = state["f"]
    if f is None: return out
    S_ = self.S
    if id(S_) not in state["sids"]:
        sid = len(state["sids"]); state["sids"][id(S_)] = sid; nsd.write_record(f, 1, nspack.pack_skeleton(S_, sid))
    d = nspack.pack_call(SP, self, state["sids"][id(S_)], pose, pins, drag, ref, kw, out, dt)
    if "unsupported" in d: state["unsupported"] += 1
    nsd.write_record(f, 2, d); state["n"] += 1
    return out
SP.PuppetSolver.solve = rec_solve
def start(name, tag=None):
    state["f"] = open(os.path.join(OUT, "%s_%s.nsd" % (KIND, tag or name)), "wb"); state["sids"] = {}; state["n"] = 0
    nsd.write_record(state["f"], 0, dict(kind_name={"drag": 0, "hold": 1}[name], N=S.N, ndof=int(S.total_dof), K=float(R.K), height=float(R.height), **nspack.pack_globals(SP)))
def stop(name):
    state["f"].close(); state["f"] = None; log("RECORDED", KIND, name, "calls", state["n"], "unsupported", state["unsupported"])
# ------------------------------------------------------------------ drag battery
LIVE.S["on"] = False; rv.autokey(False)
for r in PINS: C.toggle(jn_of(r), "PIN_LOC")
def smooth(t): return t * t * (3 - 2 * t)
if not SKIPDRAG: start("drag")
for ps in range(2 if not SKIPDRAG else 0):
    for (role, delta) in DRAGS:
        j = rv.jidx(jn_of(role)); d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j])
        for k in range(1, NMOVE + 1): d.move(p0 + np.asarray(delta, float) * smooth(k / NMOVE) * (1.0 if ps == 0 else 0.6))
        d.cancel(); C.end_drag(); R.rebind(); R.vl.update()
if not SKIPDRAG: stop("drag")
# ------------------------------------------------------------------ extra battery: branches the plain drags do not reach (pin rotation, fading pins, limb root twist ease, no_share, chest_free, hang / room carry, mid joints)
def fj(*cands):
    for c in cands:
        for n in S.names:
            if n.split(":")[-1].lower() == c.lower(): return n
    raise KeyError(cands)
if EXTRA:
    LIVE.S["on"] = False; start("drag", "extra")
    def run_scn(name, pins, dj, delta, events=(), mode=None, nm=45):
        for jn, what in pins: C.toggle(jn, what)
        if mode: C.solver.carry_mode = mode
        j = S.idx[dj]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j])
        for k in range(1, nm + 1):
            for (kk, jn, what) in events:
                if kk == k: d.apply(jn, what)
            d.move(p0 + np.asarray(delta, float) * smooth(k / nm))
        d.cancel(); C.end_drag(); R.rebind(); R.vl.update()
        if mode: C.solver.carry_mode = "rigid"
        C.toggle(S.names[0], "CLEAR_ALL")
        log("extra scenario", name)
    if KIND == "tentacle":
        tip = "t12.tip"
        run_scn("pin tip, drag t06", [(tip, "PIN_LOC")], "t06", lat * 0.12 * H)
        run_scn("pin rot tip, drag t06", [(tip, "PIN_LOC"), (tip, "PIN_ROT")], "t06", fwd * 0.12 * H)
        run_scn("fade pin", [("t01", "PIN_LOC")], "t12", fwd * 0.3 * H, events=[(15, "t01", "PIN_LOC"), (32, "t01", "PIN_LOC")])
        run_scn("pin mid, drag tip", [("t06", "PIN_LOC")], "t12", up * 0.25 * H)
    else:
        lf, rf = jn_of("lfoot"), jn_of("rfoot"); hips, chest = jn_of("hips"), jn_of("chest"); lh, rh = jn_of("lhand"), jn_of("rhand")
        larm = fj("LeftArm", "uarm_L"); lfa = fj("LeftForeArm", "farm_L"); lleg = fj("LeftLeg", "shin_L"); lup = fj("LeftUpLeg", "thigh_L")
        run_scn("pin rot foot", [(lf, "PIN_LOC"), (rf, "PIN_LOC"), (lf, "PIN_ROT")], rh, (fwd + up) * 0.25 * H)
        run_scn("fade pin", [(lf, "PIN_LOC"), (rf, "PIN_LOC")], lh, (fwd * 0.5 + up) * 0.3 * H, events=[(15, lf, "PIN_LOC"), (32, lf, "PIN_LOC")])
        run_scn("limb root twist", [(lf, "PIN_LOC"), (rf, "PIN_LOC")], larm, lat * 0.15 * H)
        run_scn("hips with chest pinned", [(lf, "PIN_LOC"), (rf, "PIN_LOC"), (chest, "PIN_LOC")], hips, fwd * 0.12 * H)
        run_scn("chest with hips pinned", [(lf, "PIN_LOC"), (rf, "PIN_LOC"), (hips, "PIN_LOC")], chest, lat * 0.12 * H)
        run_scn("hang hips", [(lf, "PIN_LOC"), (rf, "PIN_LOC")], hips, (lat + fwd) * 0.1 * H, mode="hang")
        run_scn("hang chest", [(lf, "PIN_LOC"), (rf, "PIN_LOC")], chest, lat * 0.12 * H, mode="hang")
        run_scn("room chest", [(lf, "PIN_LOC"), (rf, "PIN_LOC")], chest, lat * 0.12 * H, mode="room")
        run_scn("elbow", [(lf, "PIN_LOC"), (rf, "PIN_LOC")], lfa, (fwd + lat) * 0.15 * H)
        run_scn("knee", [(rf, "PIN_LOC")], lleg, fwd * 0.12 * H)
        run_scn("hip joint", [(lf, "PIN_LOC"), (rf, "PIN_LOC")], lup, lat * 0.08 * H)
    stop("drag")
    if SKIPHOLD: SKIPDRAG = True
# ------------------------------------------------------------------ contact holds
cons = E.holding()
def frames_of(c): return [c["a"] + SUB * k for k in range(0, int(round((c["e"] - c["a"]) / SUB)) + 1)]
allf = sorted({round(t, 6) for c in cons for t in frames_of(c)})
def fs(t): sc.frame_set(int(math.floor(t + 1e-9)), subframe=float(t - math.floor(t + 1e-9)))
if SKIPHOLD: log("DONE"); sys.exit(0)
LIVE.S["on"] = True; LIVE.mark_dirty(); fs(allf[0])
start("hold", HTAG); n0 = LIVE.S["solved"]
for t in allf: fs(t)
log("hold frames", len(allf), "solved frames", LIVE.S["solved"] - n0)
stop("hold")
json.dump(dict(kind=KIND, N=S.N, ndof=int(S.total_dof), hold_frames=len(allf), sub=SUB), open(os.path.join(OUT, "record_%s_%s.json" % (KIND, HTAG)), "w"))
log("DONE")
