# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 recorder around the builder's gesture script (session.py): the gestures are his, every measurement here is mine.
Run inside headless Bforartists after native_shim was imported (run_with_shim.py -- rvs_session.py <out dir> <kind> [session.py options]).
Records:
  traj_<tag>.npz   every pose the window SHOWS: per Drag (press, each move, each settle / polish tick, the released pose), mouse targets, pending flags, sub-steps, flip guard hits, release flags
  ties_<tag>.json  (shadow) every call whose Python and native poses differ by > 0.01 mm and that the clock did not cut: both costs as the solvers report them, BOTH poses scored again by Python's own cost
                   function (a 0-iteration Python solve started at each pose), iterations, which joints differ and by how much, how far each moved from the start pose
  budget_<tag>.json (mode 1) every iteration budget the shim derived from the deadline, next to the iterations the solve used and the max_iter of the call
env: RVS_SESSION (path of the builder's session.py), RVS_TAG"""
import sys, os, json, atexit, runpy, hashlib, time
import numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; TAG = os.environ.get("RVS_TAG", "x"); os.makedirs(OUT, exist_ok=True)
import puppet_window as PW
import native_shim as NS

SEGS = []; TIES = []; BUD = []; NT = [0]


def _P(d): return np.array(d.pose.P, float).copy()


_oi = PW.Drag.__init__
def _init(self, core, jd, pose, *a, **k):
    _oi(self, core, jd, pose, *a, **k)
    src = sys._getframe(1).f_globals.get("__name__", "?")
    self._rvs = dict(src=src, jd=int(jd), K=float(core.R.K), kind=["press"], tgt=[np.full(3, np.nan)], P=[np.array(self.sess.pose.P, float).copy()], pend=[False], sub=[0], guard=[0], rel=None)
    SEGS.append(self._rvs)
PW.Drag.__init__ = _init


def _ev(self, kind, tgt=None):
    s = getattr(self, "_rvs", None)
    if s is None: return
    s["kind"].append(kind); s["tgt"].append(np.full(3, np.nan) if tgt is None else np.asarray(tgt, float).copy()); s["P"].append(_P(self)); s["pend"].append(bool(self.sess.pending))
    s["sub"].append(int(getattr(self, "last_substeps", 0)) if kind == "move" else 0); s["guard"].append(int(getattr(self, "guard_hits", 0)))


_om = PW.Drag.move
def _move(self, tw):
    r = _om(self, tw); _ev(self, "move", tw); return r
PW.Drag.move = _move
_os = PW.Drag.settle
def _settle(self):
    r = _os(self); _ev(self, "settle"); return r
PW.Drag.settle = _settle
_op = PW.Drag.polish
def _polish(self):
    r = _op(self); _ev(self, "polish"); return r
PW.Drag.polish = _polish
_of = PW.Drag.finish
def _finish(self, *a, **k):
    r = _of(self, *a, **k); _ev(self, "release")
    if getattr(self, "_rvs", None) is not None: self._rvs["rel"] = dict(r.get("release") or {}, fit_ms=r.get("fit_ms"))
    return r
PW.Drag.finish = _finish
_oc = PW.Drag.cancel
def _cancel(self, *a, **k):
    _ev(self, "cancel_before"); return _oc(self, *a, **k)
PW.Drag.cancel = _cancel


# ---------------------------------------------------------------------------------------------------------------- shim hooks
LAST = {}
_opc = NS._proxy_class
def _proxy_class(base, SP):
    new = base not in NS._PROXY
    cls = _opc(base, SP)
    if new:
        osolve = cls.solve; onc = cls._nat_call
        def solve(self, pose, pins, drag, ref=None, **kw):
            LAST["a"] = (self, pose, pins, drag, ref, dict(kw)); return osolve(self, pose, pins, drag, ref=ref, **kw)
        def _nat_call(self, pose, pins, drag, ref, kw, budget):
            o, dt = onc(self, pose, pins, drag, ref, kw, budget)
            if NS._ST["mode"] == 1:
                mi = kw.get("max_iter") if kw.get("max_iter") is not None else self.max_iter
                BUD.append((-1 if budget is None else int(budget), int(o.iters), bool(o.info["deadline_hit"]), int(mi), int(self.S.N), float(dt * 1e6)))
            return o, dt
        cls.solve = solve; cls._nat_call = _nat_call
    return cls
NS._proxy_class = _proxy_class

_ocmp = NS._compare
def _compare(sol, o_py, o_n, t_py, t_c, cut):
    _ocmp(sol, o_py, o_n, t_py, t_c, cut)
    K = sol.__dict__.get("_nat_K") or NS._ST["K"] or 1.0
    d = np.linalg.norm(o_py.P - o_n.P, axis=1) / K * 1e3
    if cut or d.max() <= 0.01 or len(TIES) >= 400: return
    self_, pose, pins, drag, ref, kw = LAST["a"]
    base = type(sol).__mro__[1]
    def pycost(start):   # Python's own cost of a pose: a Python solve with 0 iterations returns the start and its cost
        k2 = {a: b for a, b in kw.items() if a not in ("deadline", "max_iter")}
        o = base.solve(sol, start, pins, drag, ref=ref, max_iter=0, **k2); return float(o.info["cost"]), float(np.abs(o.P - start.P).max())
    try: cpy, sp = pycost(o_py); cn, sn = pycost(o_n); c0, _ = pycost(pose)
    except Exception as e: cpy = cn = c0 = None; sp = sn = repr(e)
    names = sol.S.names; top = np.argsort(-d)[:4]
    TIES.append(dict(n=NS._TOTAL["shadow"], N=int(sol.S.N), max_mm=float(d.max()), joints=[(names[i], round(float(d[i]), 3)) for i in top], n_joints_over_1mm=int((d > 1).sum()),
                     it_py=int(o_py.iters), it_nat=int(o_n.iters), rej_py=int(o_py.info.get("rejected", -1)), rej_nat=int(o_n.info.get("rejected", -1)),
                     cost_py_reported=float(o_py.info["cost"]), cost_nat_reported=float(o_n.info["cost"]), cost_start=c0, cost_py_by_python=cpy, cost_nat_by_python=cn, start_changed_by_0_iter=[sp, sn],
                     py_moved_from_start_mm=float(np.linalg.norm(o_py.P - pose.P, axis=1).max() / K * 1e3), nat_moved_from_start_mm=float(np.linalg.norm(o_n.P - pose.P, axis=1).max() / K * 1e3),
                     drag_joint=names[int(drag[0])] if drag is not None else None, grab=bool(drag is not None and len(drag) > 2 and drag[2] is not None), n_pins=len(pins), tol=kw.get("tol"), final_tol=kw.get("stop_rel") is not None))
NS._compare = _compare


# solves that do NOT go through the shim: a PuppetSolver that is not a proxy, and the old solver (solve_gen) - counted by the calling module
BYPASS = {}
try:
    import solve_puppet as _SPm, solve_gen as _SGm
    _ops = _SPm.PuppetSolver.solve
    def _ps(self, *a, **k):
        if not getattr(self, "_native_proxy", False):
            c = sys._getframe(1).f_globals.get("__name__", "?"); BYPASS["solve_puppet <- " + c] = BYPASS.get("solve_puppet <- " + c, 0) + 1
        return _ops(self, *a, **k)
    _SPm.PuppetSolver.solve = _ps
    _ogs = _SGm.PuppetSolver.solve
    def _gs(self, *a, **k):
        c = sys._getframe(1).f_globals.get("__name__", "?"); BYPASS["solve_gen <- " + c] = BYPASS.get("solve_gen <- " + c, 0) + 1
        return _ogs(self, *a, **k)
    _SGm.PuppetSolver.solve = _gs
except Exception as e: BYPASS["hook error"] = repr(e)


def _save():
    try:
        segs = []
        for s in SEGS:
            segs.append(dict(src=s["src"], jd=s["jd"], K=s["K"], kind=s["kind"], pend=s["pend"], sub=s["sub"], guard=s["guard"], rel=s["rel"]))
        np.savez_compressed(os.path.join(OUT, "traj_%s.npz" % TAG), meta=json.dumps(segs, default=str), **{"P%d" % i: np.array(s["P"]) for i, s in enumerate(SEGS)}, **{"T%d" % i: np.array(s["tgt"]) for i, s in enumerate(SEGS)})
        h = hashlib.sha1()
        for s in SEGS: h.update(np.ascontiguousarray(np.array(s["P"])).tobytes())
        json.dump(dict(segments=len(SEGS), events=sum(len(s["kind"]) for s in SEGS), pose_hash=h.hexdigest(), shim=NS.stats(), bypass=BYPASS),open(os.path.join(OUT, "traj_%s.summary.json" % TAG), "w"), indent=1, default=str)
        if NS._ST["mode"] == 2: json.dump(TIES, open(os.path.join(OUT, "ties_%s.json" % TAG), "w"), indent=1, default=str)
        if NS._ST["mode"] == 1: json.dump(BUD, open(os.path.join(OUT, "budget_%s.json" % TAG), "w"))
        print("RVS saved", len(SEGS), "segments", flush=True)
    except Exception:
        import traceback; traceback.print_exc()


atexit.register(_save)
sys.argv = [os.environ["RVS_SESSION"]] + sys.argv[1:]
try:
    runpy.run_path(os.environ["RVS_SESSION"], run_name="__main__")
finally:
    _save(); atexit.unregister(_save)
