# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""native_shim: switchable drop-in of the C++ puppet solver (module puppet_native) for the prototype window. NO edits of the kit or window files: importing this module (after the kit is on sys.path,
before the window registers) patches the solver factory from outside.

    import native_shim            # one line in the launcher

Environment:
    PUPPET_NATIVE      0 (default, the shim does nothing) | 1 (the native solver answers, Python only for what it does not support) | shadow (both run on every call, the PYTHON result is returned,
                       the differences and both timings are logged)
    PUPPET_NATIVE_DIR  folder that holds puppet_native.pyd (default: ..\\build\\default next to this file; a plain build / avx2 build / lu build live in ..\\build\\<variant>)
    PUPPET_NATIVE_LOG  shadow log file (default: <temp>/puppet_native_shadow.log); a summary (count, max, p99, calls over 0.01 mm, fallbacks, median times) is appended at exit and written to <log>.summary.json
    PUPPET_NATIVE_TIE_EPS  tie rule of the first solver iteration (0 = literal port; 1e-12 = Python's rounding ties are reproduced, see REPORT)
    PUPPET_NATIVE_LOG_CALLS  1 (default) one log line per call in shadow mode, 0 = summary only
    PUPPET_NATIVE_BUDGET  none (default: the deadline is ignored, every native call runs to its max_iter, the result depends on its inputs only) | clock (iteration budget from the remaining time)   # RVS1 (finding 6)

What is patched: solve_puppet.PuppetStaged.__init__ (its make_inner factory: every inner PuppetSolver it makes is switched to a subclass whose solve() calls the native module) and puppet.Rig._make_v5_solver
(the "press_e+" preset returns a bare PuppetSolver: switched as well). A call the native side does not support (NotImplementedError: tol=None, prior_to, soft reach, ... ; or a ValueError / FloatingPointError for
degenerate input) is answered by the unchanged Python solve and counted by reason. The wall clock deadline of the Python loop is not used by the native code: the shim turns it into an iteration budget
(remaining time / measured native seconds per iteration, at least 1 iteration) and passes that budget; in shadow mode a call that the clock cut in Python is replayed with Python's own iteration count (to prove
the port) and once more with the mode 1 budget (to measure what mode 1 would have returned).
Public: set_mode(m), mode(), stats(), summary_text(), write_summary(), attach(solver, K=None)."""
import os, sys, time, json, atexit, threading, collections, tempfile, math
import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_LOCK = threading.Lock()
_ST = dict(mode=0, patched=False, native=None, native_err=None, K=None, log=None, log_path=None, log_calls=True)
_TOTAL = collections.Counter(); _FALLBACK = collections.Counter(); _FIRST_ERR = {}
_REC = dict(itdiff_pos=[], itdiff_rot=[], pos=[], rot=[], t_py=[], t_nat=[], it_diff=0, cut=0, cut_replay_pos=[], cut_free_pos=[], cut_free_rot=[], cut_free_it=[], n_log=0)
_PROXY = {}; _ITER_S = {}; _T = dict(wall=0.0, c=0.0)
_GLOBALS = ["NPASS", "STOP_KEEP", "STOP_ABS", "EXPAND", "EXPAND_RHO", "EXPAND_MAX", "SOFT_LIMITS", "STOP_ROW_W", "HOLD_SKIP_SHARED", "HOLD_DRAGGED_W", "SHARED_DRAG", "CHEST_HOLD_W", "CHEST_SHARE", "STOP_REL", "DCOST_TOL", "SW_SKIP_PINNED",
            "LIMIT_MODE", "LIMIT_W", "LIMIT_W_HINGE"]
_KIND = {"ball": 0, "hinge": 1, "fixed": 2, "tip": 3}
_LIM = {"v53": 0, "stops": 1, "stopsc": 2, "stopsr": 3, "hinge": 4, "soft": 5}
_SHARED = {"noshare": 0, "nohold": 1, "off": 2}
_SCALARS = ("w_pin", "w_drag", "orient_w", "mu", "lam_min", "lam_max", "max_iter", "tol", "drag_clamp", "hold_w", "share_w", "swivel_w", "limit_w", "limit_w_hinge", "root_w", "ori_w", "hpos_w", "dir_w", "reach_margin")
_FLAGS = ("hinge_prior", "use_rules", "use_stiff", "hold_dragged", "hold_when_dragged", "use_share", "use_swivel", "soft")


# --------------------------------------------------------------------------------------------------------------------------------------- native module
def _load_native():
    if _ST["native"] is not None or _ST["native_err"] is not None: return _ST["native"]
    d = os.environ.get("PUPPET_NATIVE_DIR") or os.path.join(os.path.dirname(_HERE), "build", "default")
    try:
        if d not in sys.path: sys.path.insert(0, d)
        import puppet_native
        _ST["native"] = puppet_native
    except Exception as e:  # never break the window
        _ST["native_err"] = "%s: %s (looked in %s)" % (type(e).__name__, e, d); print("native_shim: puppet_native not available:", _ST["native_err"], flush=True)
    return _ST["native"]


# --------------------------------------------------------------------------------------------------------------------------------------- spec of a PuppetSolver for the native constructor
def _skeleton(S):
    rj = [j for j in S.rules]
    return dict(N=int(S.N), parent=np.asarray(S.parent, np.int64), P0=np.ascontiguousarray(S.P0, float), Q=np.ascontiguousarray(S.Q, float), kind=np.array([_KIND[k] for k in S.kind], np.int64),
                hinge_axis_loc=np.ascontiguousarray(S.hinge_axis_loc, float), lo=np.ascontiguousarray(S.lo, float), hi=np.ascontiguousarray(S.hi, float), hlo=np.ascontiguousarray(S.hlo, float), hhi=np.ascontiguousarray(S.hhi, float),
                anc=np.ascontiguousarray(S.anc), rules_j=np.array(rj, np.int64), rules_A=np.array([S.rules[j][0] for j in rj], float).reshape(-1, 3, 3), rules_lo=np.array([S.rules[j][1] for j in rj], float).reshape(-1, 3),
                rules_hi=np.array([S.rules[j][2] for j in rj], float).reshape(-1, 3), rules_act=np.array([S.rules[j][3] for j in rj], float).reshape(-1, 3), **_geometry(S))


def _geometry(S):
    return dict(off=np.ascontiguousarray(S.off, float), rest_len=np.array([0.0] + [S.rest_len[(int(S.parent[j]), j)] for j in range(1, S.N)]))


def _settings(sol):
    S = sol.S; d = {a: float(getattr(sol, a)) for a in _SCALARS}
    d.update({a: bool(getattr(sol, a)) for a in _FLAGS})
    d["prior_press"] = sol.prior == "press"; d["orient_ref_press"] = sol.orient_ref == "press"; d["hold_when_pinned"] = bool(getattr(sol, "hold_when_pinned", False)); d["swivel_constrained_only"] = bool(getattr(sol, "swivel_constrained_only", False))
    d["lim_mode"] = _LIM[sol.lim_mode]; d["has_pos_spring"] = sol.pos_spring is not None; d["pos_spring"] = np.asarray(sol.pos_spring if sol.pos_spring is not None else np.zeros(S.N), float)
    d["k_all"] = np.asarray(sol.k_all, float); d["kcol"] = np.asarray(sol.kcol, float); d["twist_k"] = np.asarray(sol.twist_k, float)
    d["orient_joints"] = np.array(sorted(sol.orient_joints), np.int64); d["hold_joints"] = np.array(sol.hold_joints, np.int64); d["tw_joints"] = np.array(sol._tw_joints, np.int64)
    flat = [x for g in sol.share_groups for x in g]; off = [0]
    for g in sol.share_groups: off.append(off[-1] + len(g))
    d["share_groups_flat"] = np.array(flat, np.int64); d["share_groups_off"] = np.array(off, np.int64); d["swivel_chains"] = np.array(sol.swivel_chains, np.int64).reshape(-1, 3)
    d["cost_clamped"] = bool(sol.cfg["cost_clamped"])
    return d


def _globals(SP):
    d = {}
    for g in _GLOBALS:
        v = getattr(SP, g)
        if isinstance(v, str): v = {"SHARED_DRAG": _SHARED, "LIMIT_MODE": _LIM}[g][v]
        d[g] = v
    te = os.environ.get("PUPPET_NATIVE_TIE_EPS")   # tie rule of the first iteration (see Globals::TIE_EPS in puppet_solver.hpp); unset = the module's default (the literal port, 0)
    if te: d["TIE_EPS"] = float(te)
    return d


def _sig(sol, SP):
    """what the native object was built from; if it changes (the staged solver sets twist_k / _tw_joints / hold_when_pinned after make_inner returned; the tuning switches are module globals) the native object is rebuilt"""
    return (tuple(getattr(sol, a) for a in _SCALARS), tuple(getattr(sol, a) for a in _FLAGS), sol.prior, sol.orient_ref, bool(getattr(sol, "hold_when_pinned", False)), bool(getattr(sol, "swivel_constrained_only", False)), sol.lim_mode,
            sol.twist_k.tobytes(), tuple(sol._tw_joints), tuple(sol.swivel_chains), sol.k_all.tobytes(), sol.kcol.tobytes(), None if sol.pos_spring is None else np.asarray(sol.pos_spring).tobytes(), tuple(sorted(sol.orient_joints)),
            tuple(sol.hold_joints), tuple(map(tuple, sol.share_groups)), bool(sol.cfg["cost_clamped"]), tuple(getattr(SP, g) for g in _GLOBALS))


# --------------------------------------------------------------------------------------------------------------------------------------- the proxy class
def _proxy_class(base, SP):
    if base in _PROXY: return _PROXY[base]
    class NativePuppetSolverProxy(base):
        """a PuppetSolver whose solve() calls the native module (modes 1 and shadow). Same interface and attributes as the solver it replaces (it IS that object, class switched)."""
        _native_proxy = True

        def _nat_get(self):
            sig = _sig(self, SP)
            if self.__dict__.get("_nat_sig") != sig:
                self._nat = None; self._nat_why = None
                try:
                    self._nat = _ST["native"].NativePuppetSolver(_skeleton(self.S), _settings(self), _globals(SP))
                    self._nat_geo = self.S.off.copy()
                except NotImplementedError as e: self._nat_why = "settings: %s" % e
                except Exception as e: self._nat_why = "construct %s: %s" % (type(e).__name__, e)
                self._nat_sig = sig
            if self._nat is not None:
                off = self.S.off
                if not np.array_equal(off, self._nat_geo):   # the rig re-measured its bones (Rig stretch, puppet.py: S.off and S.rest_len are set together): hand both to the native object
                    g = _geometry(self.S); self._nat.set_geometry(g["off"], g["rest_len"]); self._nat_geo = off.copy()
            return self._nat

        def _nat_call(self, pose, pins, drag, ref, kw, budget):
            """one native solve with the arguments of PuppetSolver.solve. Returns (pose-like result, seconds of the C call) or raises"""
            nat = self._nat
            if ref is None: rv_, W_, P_ = pose.rv, pose.W, pose.P
            else: rv_, W_, P_ = ref.rv, ref.W, ref.P
            kw2 = {k: v for k, v in kw.items() if k != "deadline"}
            t0 = time.perf_counter()
            buf, it, rej, nas, capped, dl, cost, lam = nat.solve(pose.root, pose.rv, rv_, W_, P_, pins, drag, budget=budget, **kw2)
            dt = time.perf_counter() - t0
            N = pose.rv.shape[0]; x = np.frombuffer(buf, np.float64)
            out = type(pose).__new__(type(pose))
            out.root = x[:3]; out.rv = x[3:3 + 3 * N].reshape(N, 3); out.P = x[3 + 3 * N:3 + 6 * N].reshape(N, 3); out.W = x[3 + 6 * N:3 + 15 * N].reshape(N, 3, 3); out.L = x[3 + 15 * N:].reshape(N, 3, 3)
            out.iters = it; out.info = {"capped": capped, "rejected": rej, "active_set_passes": nas, "cost": cost, "lam": lam, "deadline_hit": dl}
            if it > 0:   # measured native seconds per iteration (smoothed, shared by every solver of a skeleton size): turns a deadline into an iteration budget
                per = dt / it; prev = _ITER_S.get(N); _ITER_S[N] = per if prev is None else 0.7 * prev + 0.3 * per
            return out, dt

        def solve(self, pose, pins, drag, ref=None, **kw):
            mode = _ST["mode"]
            if mode == 0: return base.solve(self, pose, pins, drag, ref=ref, **kw)
            _TOTAL["calls"] += 1
            try:
                nat = self._nat_get()
            except Exception as e:
                nat = None; self._nat_why = "sync %s: %s" % (type(e).__name__, e)
            if nat is None:
                _fallback(self._nat_why or "no native solver"); return base.solve(self, pose, pins, drag, ref=ref, **kw)
            deadline = kw.get("deadline")
            if mode == 2:   # shadow: Python first (it owns the clock), then the native one
                bud0 = _budget(self, deadline)   # the budget mode 1 would have been given at this moment (before Python spends the time)
                t0 = time.perf_counter(); o_py = base.solve(self, pose, pins, drag, ref=ref, **kw); t_py = time.perf_counter() - t0
                cut = bool(o_py.info.get("deadline_hit"))
                try:
                    o_n, t_c = self._nat_call(pose, pins, drag, ref, kw, o_py.iters if cut else None)   # a clock cut Python call: replayed with Python's own iteration count
                except Exception as e:
                    _fallback("%s: %s" % (type(e).__name__, str(e)[:90])); return o_py
                _compare(self, o_py, o_n, t_py, t_c, cut)
                if cut:   # what mode 1 would have returned (budget from the same deadline): free run
                    try:
                        o_f, _ = self._nat_call(pose, pins, drag, ref, kw, bud0)
                        _compare_cut(self, o_py, o_f)
                    except Exception as e: _fallback("cut-free %s: %s" % (type(e).__name__, str(e)[:90]))
                return o_py
            tw0 = time.perf_counter()
            try:
                o_n, t_c = self._nat_call(pose, pins, drag, ref, kw, _budget(self, deadline))
            except NotImplementedError as e: _fallback("unsupported: %s" % e); return base.solve(self, pose, pins, drag, ref=ref, **kw)
            except Exception as e: _fallback("%s: %s" % (type(e).__name__, str(e)[:90])); return base.solve(self, pose, pins, drag, ref=ref, **kw)
            _TOTAL["native"] += 1; _T["wall"] += time.perf_counter() - tw0; _T["c"] += t_c
            if o_n.info["deadline_hit"]: _TOTAL["budget_cut"] += 1
            return o_n

    NativePuppetSolverProxy.__name__ = "Native" + base.__name__; NativePuppetSolverProxy.__qualname__ = NativePuppetSolverProxy.__name__
    _PROXY[base] = NativePuppetSolverProxy
    return NativePuppetSolverProxy


def _budget(sol, deadline):
    """the wall clock deadline of the Python loop turned into an iteration budget (the native code never reads the clock): remaining seconds / measured native seconds per iteration, at least 1 (Python also always does one iteration)
    RVS1 (finding 6): with PUPPET_NATIVE_BUDGET=none (the default) the deadline is ignored and the call runs to its own max_iter (40 in the staged solver: at most about 2 ms native). A budget taken from the clock
    made the native result depend on machine load again (a call that starts late gets 1 iteration); the staged solver is bounded by max_iter anyway. PUPPET_NATIVE_BUDGET=clock = the builder's rule."""
    if deadline is None or _ST.get("budget_mode", "none") != "clock": return None   # RVS1 (finding 6)
    rem = deadline - time.perf_counter(); per = _ITER_S.get(sol.S.N, 1e-4)
    return max(1, int(rem / per)) if rem > 0 else 1


def _fallback(reason):
    _TOTAL["fallback"] += 1; _FALLBACK[reason] += 1
    if reason not in _FIRST_ERR:
        _FIRST_ERR[reason] = _TOTAL["calls"]
        print("native_shim: Python answers a solve (first time for this reason, counted from now on): %s" % reason, flush=True)   # RVS1 (finding 7): a silent fallback (e.g. a new keyword in the window: EVERY call in Python) was only in the exit summary


# --------------------------------------------------------------------------------------------------------------------------------------- shadow bookkeeping
def _rot_deg(Wa, Wb):
    R = np.einsum("nji,njk->nik", Wa, Wb); w = np.stack([R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]], -1)
    return np.degrees(np.arctan2(0.5 * np.linalg.norm(w, axis=1), 0.5 * (R[:, 0, 0] + R[:, 1, 1] + R[:, 2, 2] - 1.0))).max()


def _diff(o_py, o_n, K):
    pos = float(np.linalg.norm(o_py.P - o_n.P, axis=1).max() / K * 1e3); rot = float(_rot_deg(o_py.W, o_n.W)); return pos, rot


def _compare(sol, o_py, o_n, t_py, t_c, cut):
    K = sol.__dict__.get("_nat_K") or _ST["K"] or 1.0
    pos, rot = _diff(o_py, o_n, K)
    with _LOCK:
        _TOTAL["shadow"] += 1; _REC["pos"].append(pos); _REC["rot"].append(rot); _REC["t_py"].append(t_py); _REC["t_nat"].append(t_c)
        if o_py.iters != o_n.iters: _REC["it_diff"] += 1; _REC["itdiff_pos"].append(pos); _REC["itdiff_rot"].append(rot)
        if cut: _REC["cut"] += 1; _REC["cut_replay_pos"].append(pos)
        n = _TOTAL["shadow"]
        if _ST["log"] is not None and _ST["log_calls"]:
            _ST["log"].write("%d pos_mm=%.3e rot_deg=%.3e it_py=%d it_nat=%d cut=%d t_py_ms=%.3f t_nat_ms=%.3f\n" % (n, pos, rot, o_py.iters, o_n.iters, cut, t_py * 1e3, t_c * 1e3))
            if n % 200 == 0: _ST["log"].flush()


def _compare_cut(sol, o_py, o_f):
    K = sol.__dict__.get("_nat_K") or _ST["K"] or 1.0
    pos, rot = _diff(o_py, o_f, K)
    with _LOCK:
        _REC["cut_free_pos"].append(pos); _REC["cut_free_rot"].append(rot); _REC["cut_free_it"].append((o_py.iters, o_f.iters))


def _pct(a, p): return float(np.percentile(a, p)) if len(a) else None


def stats():
    pos = _REC["pos"]; rot = _REC["rot"]
    d = dict(mode={0: "0", 1: "1", 2: "shadow"}[_ST["mode"]], solve_calls_seen=_TOTAL["calls"], native_answered=_TOTAL["native"], shadow_compared=_TOTAL["shadow"], fallbacks=_TOTAL["fallback"], fallback_reasons=dict(_FALLBACK),
             native_build=(getattr(_ST["native"], "BUILD", None), getattr(_ST["native"], "LINEAR_SOLVE", None)) if _ST["native"] else None)
    if _TOTAL["shadow"]:
        d.update(max_pos_mm=max(pos), p99_pos_mm=_pct(pos, 99), median_pos_mm=_pct(pos, 50), max_rot_deg=max(rot), p99_rot_deg=_pct(rot, 99), over_0p01_mm=int(sum(1 for x in pos if x > 0.01)), over_0p01_deg=int(sum(1 for x in rot if x > 0.01)),
                 iteration_count_differs=_REC["it_diff"], itdiff_max_pos_mm=max(_REC["itdiff_pos"], default=None), itdiff_max_rot_deg=max(_REC["itdiff_rot"], default=None), itdiff_over_0p01_mm=int(sum(1 for x in _REC["itdiff_pos"] if x > 0.01)), median_python_ms=_pct(_REC["t_py"], 50) * 1e3, median_native_ms=_pct(_REC["t_nat"], 50) * 1e3, clock_cut_calls=_REC["cut"],
                 cut_replay_max_pos_mm=max(_REC["cut_replay_pos"], default=None), cut_free_max_pos_mm=max(_REC["cut_free_pos"], default=None), cut_free_max_rot_deg=max(_REC["cut_free_rot"], default=None),
                 cut_free_n=len(_REC["cut_free_pos"]), cut_free_median_pos_mm=_pct(_REC["cut_free_pos"], 50), cut_free_p95_pos_mm=_pct(_REC["cut_free_pos"], 95), cut_free_over_1mm=int(sum(1 for x in _REC["cut_free_pos"] if x > 1.0)), K=_ST["K"])
    if _TOTAL["native"]: d.update(native_budget_cuts=_TOTAL["budget_cut"], mean_shim_wall_us_per_native_call=_T["wall"] / _TOTAL["native"] * 1e6, mean_c_call_us=_T["c"] / _TOTAL["native"] * 1e6)
    return d


def summary_text():
    s = stats(); return "puppet native shim summary: " + json.dumps(s, indent=1, default=str)


def write_summary():
    s = stats()
    if _ST["log"] is not None:
        try: _ST["log"].write(summary_text() + "\n"); _ST["log"].flush()
        except Exception: pass
    if _ST["log_path"] and s["mode"] != "0":
        try: json.dump(s, open(_ST["log_path"] + ".summary.json", "w"), indent=1, default=str)
        except Exception: pass
    return s


# --------------------------------------------------------------------------------------------------------------------------------------- patching
def attach(solver, K=None):
    """switch an existing PuppetSolver (or every inner solver of an existing PuppetStaged) to the native proxy"""
    SP = sys.modules["solve_puppet"]
    if hasattr(solver, "inner") and hasattr(solver, "cache"):
        for inn in solver.cache.values(): attach(inn, K)
        _wrap_make_inner(solver, SP, K); return solver
    if getattr(solver, "_native_proxy", False): return solver
    solver.__class__ = _proxy_class(type(solver), SP); solver._nat = None; solver._nat_sig = None; solver._nat_why = None; solver._nat_K = K if K is not None else _ST["K"]
    return solver


def _wrap_make_inner(staged, SP, K):
    mk = staged.make_inner
    if getattr(mk, "_native_wrapped", False): return
    def make_inner(sp):
        return attach(mk(sp), K if K is not None else _ST["K"])
    make_inner._native_wrapped = True; staged.make_inner = make_inner


def _patch():
    if _ST["patched"]: return
    import puppet, solve_puppet as SP
    _orig_init = SP.PuppetStaged.__init__
    def init(self, *a, **k):
        _orig_init(self, *a, **k); _wrap_make_inner(self, SP, _ST["K"])
    init._native_wrapped = True
    orig_make = puppet.Rig._make_v5_solver
    def make_v5(self, preset, *a, **k):
        _ST["K"] = float(getattr(self, "K", 1.0) or 1.0)       # puppet units per scene unit (metre): the shadow log reports millimetres
        out = orig_make(self, preset, *a, **k)
        if isinstance(out, SP.PuppetSolver): attach(out, _ST["K"])
        return out
    SP.PuppetStaged.__init__ = init; puppet.Rig._make_v5_solver = make_v5
    _ST["patched"] = True; _ST["orig"] = (SP.PuppetStaged, _orig_init, puppet.Rig, orig_make)


def _open_log():
    if _ST["log"] is None:
        p = os.environ.get("PUPPET_NATIVE_LOG") or os.path.join(tempfile.gettempdir(), "puppet_native_shadow.log")
        try: _ST["log"] = open(p, "a", buffering=1); _ST["log_path"] = p; _ST["log"].write("# shadow log %s (native build %s)\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), getattr(_ST["native"], "BUILD", "?")))
        except Exception as e: print("native_shim: cannot open the log:", e)


def set_mode(m):
    """'0' | '1' | 'shadow' (or 0, 1, 2)"""
    m = {"0": 0, "off": 0, "1": 1, "on": 1, "shadow": 2, "2": 2, 0: 0, 1: 1, 2: 2}[str(m).lower() if isinstance(m, str) else m]
    if m and _load_native() is None: m = 0
    if m: _patch()
    if m == 2: _open_log(); _ST["log_calls"] = os.environ.get("PUPPET_NATIVE_LOG_CALLS", "1") != "0"
    if m == 1 and not _ST["log_path"]: _ST["log_path"] = os.environ.get("PUPPET_NATIVE_LOG")   # mode 1: only the summary json (counts, fallbacks), no per call log
    _ST["mode"] = m
    return m


def mode(): return _ST["mode"]


def _init():
    v = os.environ.get("PUPPET_NATIVE", "0").strip().lower()
    if v not in ("0", "1", "shadow", "", "off", "on"): print("native_shim: unknown PUPPET_NATIVE=%r (use 0, 1 or shadow), staying at 0" % v); v = "0"
    bm = os.environ.get("PUPPET_NATIVE_BUDGET", "none").strip().lower()   # RVS1 (finding 6)
    if bm not in ("none", "clock"): print("native_shim: unknown PUPPET_NATIVE_BUDGET=%r (use none or clock), using none" % bm); bm = "none"
    _ST["budget_mode"] = bm
    m = set_mode(v or "0")
    if m: print("native_shim: mode %s (native %s %s, budget %s)" % ({1: "1", 2: "shadow"}[m], getattr(_ST["native"], "BUILD", "?"), getattr(_ST["native"], "__version__", "?"), bm), flush=True)   # RVS1 (finding 6)
    atexit.register(lambda: (write_summary() if _ST["mode"] else None))


_init()
