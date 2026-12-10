"""REVIEW profile (own instrumentation + ablation), headless Bforartists. -- <out> <plain|rigify|tentacle> sp_inner=<x> sp_path=<x> [passes=2] [nmove=40]
Same scenes and gestures as the builder's step 1 (scn61 scenes, drag battery, quarter-frame contact holds), measured in modes, in one process:
  M0   plain wall time, NO wrappers at all (what the animator gets today)
  M1   exclusive buckets with the review's own wrappers (more categories than the builder: digest, restore, plan, Live refresh split out)
  REC  real solves, every PuppetSolver.solve and PuppetStaged.solve result stored by a hash of its inputs (and its own Python time)
  M2   PuppetSolver.solve answered from the store (inner solve costs ~0: the wall drop IS the inner solve cost)
  M3   as M2 + a busy wait of (this call's Python time / sp_inner) + 0.02 ms per call  = EMULATED native inner solve called from Python
  M4   PuppetStaged.solve answered from the store + busy wait of (its Python time incl. inner / sp_path) + 0.03 ms = EMULATED native staged+inner solve
  M5   PuppetStaged.solve from the store, no wait (everything but the solve path)
  M0b  plain wall again (drift check)
Calls whose inputs miss the store fall back to the real solve and are counted."""
import sys, os, json, math, time, hashlib, collections
sys.path.insert(0, os.environ["PUPPET_TESTS"])
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = A[1]; OPT = dict(a.split("=", 1) for a in A[2:])
PASSES = int(OPT.get("passes", "2")); NMOVE = int(OPT.get("nmove", "40")); SP_IN = float(OPT["sp_inner"]); SP_PATH = float(OPT["sp_path"])
import numpy as np, bpy, rv, scn61
G = scn61.open_scene({"plain": "blind_plain", "rigify": "blind_rigify", "tentacle": "tentacle"}[KIND], OUT)
C, R, S, E = G["C"], G["R"], G["S"], G["E"]; pp = G["pp"]
import solve_puppet as SP, puppet_v61_live as LIVE, puppet_window as PW
pc = time.perf_counter; sc = rv.sc(); RES = dict(kind=KIND, N=S.N, sp_inner=SP_IN, sp_path=SP_PATH, n_pose_bones=len(R.ob.pose.bones), n_constraints=sum(len(b.constraints) for b in R.ob.pose.bones))
def log(*a): print("RVPROF", *a, flush=True)
up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); H = R.height_world
if KIND == "tentacle":
    J = {"tip": "t12.tip", "t08": "t08", "t05": "t05"}; DRAGS = [("tip", fwd * 0.30 * H), ("tip", lat * 0.30 * H), ("t08", fwd * 0.2 * H), ("t05", (fwd + lat) * 0.1 * H)]; PINS = []
else:
    J = {k: scn61.jname(S, k) for k in ("lhand", "rhand", "head", "chest", "hips", "lfoot", "rfoot")}
    DRAGS = [("lhand", (fwd + up) * 0.25 * H), ("rhand", up * 0.4 * H), ("head", fwd * 0.12 * H), ("chest", lat * 0.10 * H), ("hips", -up * 0.12 * H), ("rfoot", lat * 0.12 * H)]; PINS = ["lfoot", "rfoot"]
LIVE.S["on"] = False; rv.autokey(False)
for r in PINS: C.toggle(J[r], "PIN_LOC")
def smooth(t): return t * t * (3 - 2 * t)

# ------------------------------------------------------------------ wrappers (installed / removed per mode)
ORIG = {}
def put(owner, name, fn): ORIG.setdefault((owner, name), getattr(owner, name)); setattr(owner, name, fn)
def clear():
    for (o, n), f in ORIG.items(): setattr(o, n, f)
ACC = collections.defaultdict(float); CNT = collections.defaultdict(int); STK = []
def excl(owner, name, cat):
    f = ORIG.get((owner, name), getattr(owner, name))
    def w(*a, **k):
        t = pc()
        if STK: ACC[STK[-1][0]] += t - STK[-1][1]
        STK.append([cat, t]); CNT[cat] += 1
        try: return f(*a, **k)
        finally:
            t2 = pc(); ACC[cat] += t2 - STK[-1][1]; STK.pop()
            if STK: STK[-1][1] = t2
    put(owner, name, w)
class VLP:
    def __init__(s, vl): s._vl = vl
    def update(s):
        t = pc()
        if STK: ACC[STK[-1][0]] += t - STK[-1][1]
        STK.append(["eval", t]); CNT["eval"] += 1
        try: return s._vl.update()
        finally:
            t2 = pc(); ACC["eval"] += t2 - STK[-1][1]; STK.pop()
            if STK: STK[-1][1] = t2
    def __getattr__(s, n): return getattr(s._vl, n)
def install_buckets():
    excl(SP.PuppetSolver, "solve", "inner"); excl(SP.PuppetStaged, "solve", "staged")
    for n in ("joint_world", "read_pose", "state_key", "channel_value", "translate_residual"): excl(pp.Rig, n, "read")
    excl(pp.Rig, "snapshot", "snapshot"); excl(pp.Rig, "digest", "digest"); excl(pp.Rig, "write", "write"); excl(pp.Rig, "restore", "restore"); excl(pp.Rig, "plan", "plan")
    excl(LIVE, "refresh", "live_refresh"); excl(LIVE, "clean", "live_clean")
    ob = pp.Rig.rebind
    def rb(self):
        ob(self)
        if not isinstance(self.vl, VLP): self.vl = VLP(self.vl)
    put(pp.Rig, "rebind", rb); R.vl = VLP(R.vl if not isinstance(R.vl, VLP) else R.vl._vl)
def remove_buckets():
    clear(); ORIG.clear()
    if isinstance(R.vl, VLP): R.vl = R.vl._vl

# ------------------------------------------------------------------ the store (hash of the inputs)
def canon(h, o):
    if isinstance(o, np.ndarray): h.update(str(o.dtype).encode()); h.update(str(o.shape).encode()); h.update(np.ascontiguousarray(o).tobytes())
    elif isinstance(o, (list, tuple)): h.update(b"(%d" % len(o)); [canon(h, x) for x in o]; h.update(b")")
    elif isinstance(o, dict):
        h.update(b"{")
        for k in sorted(o, key=lambda x: repr(x)): canon(h, k); canon(h, o[k])
        h.update(b"}")
    elif isinstance(o, (bool, int, float, str, type(None), np.integer, np.floating, np.bool_)): h.update(repr(o).encode())
    elif isinstance(o, SP.Reference): canon(h, (o.rv, o.W, o.P))
    elif hasattr(o, "rv") and hasattr(o, "root"): canon(h, (o.root, o.rv))
    else: h.update(type(o).__name__.encode())
def key_of(self, a, k, skip):
    h = hashlib.sha1(); h.update(str(id(self)).encode()); canon(h, a); canon(h, {x: y for x, y in k.items() if x not in skip}); return h.digest()
STORE = {"inner": {}, "staged": {}}; MISS = collections.Counter(); HIT = collections.Counter()
def busy(sec):
    t = pc() + sec
    while pc() < t: pass
def rec_wrap(owner, cat, skip):
    f = ORIG.get((owner, "solve"), getattr(owner, "solve"))
    def w(self, *a, **k):
        key = key_of(self, a, k, skip); t = pc(); o = f(self, *a, **k); dt = pc() - t
        STORE[cat][key] = (o.copy() if hasattr(o, "copy") else o, dt, getattr(self, "last", None), getattr(self, "complete", None), getattr(o, "iters", 0), getattr(o, "info", None)); return o
    put(owner, "solve", w)
def lookup_wrap(owner, cat, skip, sp, extra):
    f = ORIG.get((owner, "solve"), getattr(owner, "solve"))
    def w(self, *a, **k):
        key = key_of(self, a, k, skip); e = STORE[cat].get(key)
        if e is None: MISS[cat] += 1; return f(self, *a, **k)
        HIT[cat] += 1; o, dt, last, comp, its, info = e; o = o.copy(); o.iters = its; o.info = dict(info) if info is not None else {}
        if last is not None: self.last = last
        if comp is not None: self.complete = comp
        if sp: busy(dt / sp + extra)
        return o
    put(owner, "solve", w)

# ------------------------------------------------------------------ batteries
def drag_battery(passes, rows=None, buckets=False):
    for ps in range(passes):
        for (role, delta) in DRAGS:
            j = rv.jidx(J[role]); d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j])
            for k in range(1, NMOVE + 1):
                tgt = p0 + np.asarray(delta, float) * smooth(k / NMOVE) * (1.0 if ps % 2 == 0 else 0.7)
                ACC.clear(); CNT.clear(); t0 = pc(); d.move(tgt); dt = pc() - t0
                if rows is not None: rows.append(dict(ms=dt * 1e3, **({c + "_ms": v * 1e3 for c, v in ACC.items()} if buckets else {}), **({"n_" + c: v for c, v in CNT.items()} if buckets else {})))
            d.cancel(); C.end_drag(); R.rebind(); R.vl.update()
cons = E.holding(); allf = sorted({t for c in cons for t in [c["a"] + 0.25 * k for k in range(0, 4 * (c["e"] - c["a"]) + 1)]})
def fs(t): sc.frame_set(int(math.floor(t)), subframe=float(t - math.floor(t)))
def hold_battery(passes, rows=None, buckets=False):
    LIVE.S["on"] = True; LIVE.mark_dirty(); fs(allf[0])
    for ps in range(passes):
        for t in (allf if ps % 2 == 0 else allf[::-1]):
            if NOCACHE: LIVE.CACHE.clear()   # every visit is a first visit (the Live per-frame cache would answer a frame seen before in ~1.6 ms)
            n0 = LIVE.S["solved"]; h0 = LIVE.S.get("hits", 0); ACC.clear(); CNT.clear(); t0 = pc(); fs(t); dt = pc() - t0; solved = LIVE.S["solved"] - n0; hits = LIVE.S.get("hits", 0) - h0
            if rows is not None: rows.append(dict(t=t, solved=solved - hits, cache_hits=hits, ms=dt * 1e3, **({c + "_ms": v * 1e3 for c, v in ACC.items()} if buckets else {}), **({"n_" + c: v for c, v in CNT.items()} if buckets else {})))
    LIVE.S["on"] = False
def frame_baseline():
    LIVE.S["on"] = False; out = {}
    for t in allf:
        ts = []
        for _ in range(3):
            fs(t - 1.0 if t - 1.0 >= 1 else t + 1.0); t0 = pc(); fs(t); ts.append(pc() - t0)   # a real frame CHANGE each time (the builder timed repeats of the same frame)
        out[t] = float(np.median(ts)) * 1e3
    return out
def summ(rows, hold):
    rr = [r for r in rows if (r.get("solved", 1) > 0)] if hold else rows
    if not rr: return {}
    keys = sorted({k for r in rr for k in r if k.endswith("_ms")})
    return dict(n=len(rr), **{k.replace("_ms", "") + "_mean": float(np.mean([r.get(k, 0.0) for r in rr])) for k in keys}, ms_median=float(np.median([r["ms"] for r in rr])), ms_p95=float(np.percentile([r["ms"] for r in rr], 95)))

NOCACHE = True
drag_battery(1); hold_battery(1)   # warm up
NOCACHE = False; _hc = []; hold_battery(2, _hc)   # the cost of a frame the Live cache already holds (second visit)
RES["cache_hit_frames"] = dict(n=sum(1 for r in _hc if r["cache_hits"] > 0), ms_median=float(np.median([r["ms"] for r in _hc if r["cache_hits"] > 0])) if any(r["cache_hits"] > 0 for r in _hc) else None)
NOCACHE = True
MODES = {}
def mode(name, setup, buckets=False):
    remove_buckets(); MISS.clear(); HIT.clear()
    if setup: setup()
    dr = []; hr = []; t0 = pc(); drag_battery(PASSES, dr, buckets); hold_battery(PASSES, hr, buckets)
    MODES[name] = dict(drag=summ(dr, False), hold=summ(hr, True), miss=dict(MISS), hit=dict(HIT), secs=pc() - t0); remove_buckets()
    if name == "M1": RES["M1_hold_rows"] = hr[:400]
    log(name, json.dumps({k: (v if k in ("miss", "hit", "secs") else {kk: round(vv, 3) for kk, vv in v.items()}) for k, v in MODES[name].items()}))
mode("M0", None)
mode("M1", install_buckets, True)
SKIP_IN = {"deadline"}; SKIP_ST = {"deadline", "warm"}
def setup_rec(): rec_wrap(SP.PuppetStaged, "staged", SKIP_ST); rec_wrap(SP.PuppetSolver, "inner", SKIP_IN)
mode("REC", setup_rec)
mode("M2", lambda: lookup_wrap(SP.PuppetSolver, "inner", SKIP_IN, 0.0, 0.0))
mode("M3", lambda: lookup_wrap(SP.PuppetSolver, "inner", SKIP_IN, SP_IN, 2e-5))
mode("M4", lambda: lookup_wrap(SP.PuppetStaged, "staged", SKIP_ST, SP_PATH, 3e-5))
mode("M5", lambda: lookup_wrap(SP.PuppetStaged, "staged", SKIP_ST, 0.0, 0.0))
mode("M0b", None)
def micro(fn, n=200):
    fn(); t0 = pc()
    for _ in range(n): fn()
    return (pc() - t0) / n * 1e3
fs(allf[len(allf) // 2]); R.rebind(); _ctr = [it[0] for it in R.plan(C.mode)]
RES["micro_ms"] = dict(joint_world=micro(R.joint_world), snapshot=micro(lambda: R.snapshot(_ctr)), digest=micro(R.digest), vl_update_clean=micro(R.vl.update),
                       vl_update_after_tag=micro(lambda: (R.ob.pose.bones[0].location.__setitem__(0, R.ob.pose.bones[0].location[0]), R.vl.update())))
RES["frame_change_baseline_ms"] = frame_baseline(); RES["modes"] = MODES; RES["store_sizes"] = {k: len(v) for k, v in STORE.items()}
json.dump(RES, open(os.path.join(OUT, "rvprof_%s.json" % KIND), "w"), indent=1); log("DONE")
