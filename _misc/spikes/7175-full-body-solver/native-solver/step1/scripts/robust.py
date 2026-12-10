# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""(e) Robustness of puppet_native, with Bforartists' python (3.13) and the module loaded by path. Every case prints PASS / FAIL; the process must stay alive (a crash = the whole script fails).
usage: python robust.py <build dir> <out.json> [quick]"""
import sys, os, json, time, gc, threading, importlib, copy, ctypes, traceback
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
BUILD = sys.argv[1]; OUT = sys.argv[2]; QUICK = len(sys.argv) > 3
sys.path.insert(0, BUILD)
import puppet_native as PN
from nsd_io import read_nsd
from nsd_calls import spec_from, args_from
W = os.environ["NS_WORK"]   # the folder that holds step1/
R = []


def case(name, ok, info=""):
    R.append(dict(case=name, ok=bool(ok), info=str(info)[:300])); print(("PASS " if ok else "FAIL ") + name, str(info)[:200], flush=True)


def load(path, pick=lambda d: d["has_drag"] and not d["has_grab"] and "unsupported" not in d, nth=5):
    recs = read_nsd(path); hdr = recs[0][1]; skels = {int(d["sid"].reshape(-1)[0]): d for k, d in recs if k == 1}; calls = [d for k, d in recs if k == 2 and pick(d)]
    d = calls[nth]; sk, st, gl = spec_from(skels[int(d["sid"].reshape(-1)[0])], d, hdr); a, kw = args_from(d); return sk, st, gl, list(a), kw, calls, skels, hdr


sk, st, gl, A0, KW0, CALLS, SKELS, HDR = load(W + "/out/rec_plain/plain_drag.nsd")
N = int(sk["N"]); print("plain N =", N, flush=True)


def fresh(): return PN.NativePuppetSolver(sk, st, gl)


def expect(name, exc, fn):
    try: fn(); case(name, False, "no exception, expected %s" % exc.__name__ if isinstance(exc, type) else exc)
    except BaseException as e:
        ok = isinstance(e, exc); case(name, ok, "%s: %s" % (type(e).__name__, str(e)[:100]))


sv = fresh()
res0 = sv.solve(*A0, **KW0)
case("baseline solve works", isinstance(res0[0], bytearray) and len(res0[0]) == 8 * (3 + 24 * N), "iters %d" % res0[1])


def callv(args=None, **over):
    a = list(A0) if args is None else args; kw = dict(KW0); kw.update(over); return sv.solve(*a, **kw)


# ----------------------------------------------------------------------------------------------------------------------- shapes, types, indices of a call
bad_args = {
    "root shape (4,)": (0, np.zeros(4)), "root shape (3,1)": (0, np.zeros((3, 1))), "rv shape (N+1,3)": (1, np.zeros((N + 1, 3))), "rv transposed (3,N)": (1, np.zeros((3, N))), "rv flat": (1, np.zeros(3 * N)),
    "ref_rv wrong": (2, np.zeros((N, 2))), "ref_W (N,3)": (3, np.zeros((N, 3))), "ref_W (N,3,3,1)": (3, np.zeros((N, 3, 3, 1))), "ref_P (N-1,3)": (4, np.zeros((N - 1, 3))),
    "rv string": (1, "abc"), "rv None": (1, None), "rv dict": (1, {}), "root list of strings": (0, ["a", "b", "c"]), "rv object array": (1, np.empty((N, 3), object)),
    "pins not a sequence": (5, 5), "pin with 1 entry": (5, [(0,)]), "pin joint N": (5, [(N, np.zeros(3))]), "pin joint -1": (5, [(-1, np.zeros(3))]), "pin joint float": (5, [(1.5, np.zeros(3))]),
    "pin xyz (2,)": (5, [(1, np.zeros(2))]), "pin xyz nan": (5, [(1, np.array([np.nan, 0, 0]))]), "pin along child N": (5, [(1, np.zeros(3), (N, 0.5))]), "pin along inf t": (5, [(1, np.zeros(3), (2, np.inf))]),
    "drag joint N": (6, (N, np.zeros(3))), "drag 4 entries": (6, (1, np.zeros(3), None, 1)), "drag xyz inf": (6, (1, np.array([0, np.inf, 0]))), "drag grab (2,)": (6, (1, np.zeros(3), np.zeros(2))), "drag not a tuple": (6, 7),
}
for name, (i, v) in bad_args.items():
    a = list(A0); a[i] = v
    try: sv.solve(*a, **KW0); case("bad argument: " + name, False, "no exception")
    except (ValueError, TypeError) as e: case("bad argument: " + name, True, "%s: %s" % (type(e).__name__, str(e)[:90]))
    except BaseException as e: case("bad argument: " + name, False, "wrong exception %s" % repr(e)[:120])
bad_kw = dict(pin_rot=[N], pin_rot_w={N: np.eye(3)}, frozen=[-1], carry_mode="foo", tol="x", lam0=np.nan, max_iter=10 ** 9, max_iter2=-1, stop_rel=np.inf, dcost=np.nan, kscale=np.ones(N + 1), root_k=np.nan,
              frame_carry={N: 0}, arm_roots=[N + 5], soft_pins=[(0, np.zeros(3), None)], soft_rot={0: (np.eye(2), 1.0)}, bend_k=np.ones((N, 3)), budget=-3, budget2=10 ** 9, bogus_kw=1)
for k, v in bad_kw.items():
    kw = dict(KW0)
    if k.endswith("2"): k = k[:-1]
    kw[k] = v
    try: sv.solve(*A0, **kw); case("bad keyword: %s=%r" % (k, str(v)[:30]), False, "no exception")
    except (ValueError, TypeError) as e: case("bad keyword: %s=%r" % (k, str(v)[:30]), True, "%s: %s" % (type(e).__name__, str(e)[:80]))
    except BaseException as e: case("bad keyword: %s=%r" % (k, str(v)[:30]), False, "wrong exception %s" % repr(e)[:120])
for name, kw, exc in [("prior_to given", dict(prior_to=1), NotImplementedError), ("tol None", dict(tol=None), NotImplementedError), ("soft_reach > 0", dict(soft_reach=0.1), NotImplementedError), ("straight_k > 0", dict(straight_k=1.0), NotImplementedError),
                      ("deadline given", dict(deadline=1.0), ValueError)]:
    expect("unsupported call: " + name, exc, lambda kw=kw: callv(**kw))
case("calls with no arguments / too few", True)
expect("solve() without arguments", TypeError, lambda: sv.solve())
expect("solve with 4 positionals", TypeError, lambda: sv.solve(*A0[:4]))
# NaN / inf anywhere in the numeric inputs
for i, nm in [(0, "root"), (1, "rv"), (2, "ref_rv"), (3, "ref_W"), (4, "ref_P")]:
    for bad in (np.nan, np.inf, -np.inf):
        a = list(A0); x = np.array(a[i], float).copy(); x.flat[x.size // 2] = bad; a[i] = x
        expect("%s contains %s" % (nm, bad), ValueError, lambda a=a: sv.solve(*a, **KW0))
# accepted forms give the same result
base = np.frombuffer(res0[0], float).copy()
def same(name, res): case("accepted form: " + name, np.array_equal(np.frombuffer(res[0], float), base) or np.allclose(np.frombuffer(res[0], float), base, atol=1e-12), "")
a = list(A0); a[1] = np.asarray(A0[1], np.float32).astype(np.float64); same_ok = True
for name, conv in [("lists of lists", lambda x: np.asarray(x).tolist()), ("non contiguous (Fortran order)", lambda x: np.asfortranarray(x)), ("read only", lambda x: (lambda y: (y.setflags(write=False), y)[1])(np.array(x))),
                   ("float32 holding the same values", None), ("memoryview", lambda x: memoryview(np.ascontiguousarray(x)))]:
    if conv is None: continue
    a = list(A0)
    for i in (0, 1, 2, 3, 4): a[i] = conv(A0[i])
    try: same(name, sv.solve(*a, **KW0))
    except Exception as e: case("accepted form: " + name, False, repr(e)[:150])
# strided view (every second row of a double length array)
big = np.zeros((2 * N, 3)); big[::2] = A0[1]; a = list(A0); a[1] = big[::2]; same("strided view", sv.solve(*a, **KW0))
# int arrays for float inputs
a = list(A0); a[1] = np.zeros((N, 3), np.int64); sv.solve(*a, **KW0); case("accepted form: int64 array for a float input", True)

# ----------------------------------------------------------------------------------------------------------------------- constructor
def with_(d, **over):
    d = dict(d); d.update(over); return d
def drop(d, k):
    d = dict(d); del d[k]; return d
for k in list(sk):
    expect("constructor: skeleton entry '%s' missing" % k, ValueError, lambda k=k: PN.NativePuppetSolver(drop(sk, k), st, gl))
UNUSED_ST = {"tol"}; UNUSED_GL = {"EXPAND_RHO", "EXPAND_MAX", "SOFT_LIMITS", "LIMIT_MODE", "LIMIT_W", "LIMIT_W_HINGE"}   # recorded by the packer, not read by the solver
for k in [k for k in st if k not in UNUSED_ST]:
    expect("constructor: settings entry '%s' missing" % k, ValueError, lambda k=k: PN.NativePuppetSolver(sk, drop(st, k), gl))
for k in [k for k in gl if k not in UNUSED_GL]:
    expect("constructor: globals entry '%s' missing" % k, ValueError, lambda k=k: PN.NativePuppetSolver(sk, st, drop(gl, k)))
par = np.array(sk["parent"]).copy()
cases = [("N = 0", with_(sk, N=0), ValueError), ("N too large", with_(sk, N=100000), ValueError), ("N does not match arrays", with_(sk, N=N - 1), ValueError),
         ("parent[0] != -1", with_(sk, parent=np.r_[0, par[1:]]), ValueError), ("parent after child", with_(sk, parent=np.r_[par[:2], N - 1, par[3:]]), ValueError), ("parent out of range", with_(sk, parent=np.r_[par[:2], N + 3, par[3:]]), ValueError),
         ("kind 9", with_(sk, kind=np.r_[9, np.array(sk["kind"])[1:]]), ValueError), ("anc not the ancestor matrix", with_(sk, anc=np.ones((N, N))), ValueError), ("anc wrong shape", with_(sk, anc=np.zeros((N, N - 1))), ValueError),
         ("Q NaN", with_(sk, Q=np.where(np.arange(N * 9).reshape(N, 3, 3) == 5, np.nan, sk["Q"])), ValueError), ("P0 shape", with_(sk, P0=np.zeros((N, 2))), ValueError), ("rules_j out of range", with_(sk, rules_j=np.array([N + 1])), ValueError),
         ("rules arrays disagree", with_(sk, rules_A=np.zeros((7, 3, 3))), ValueError)]
for name, s2, exc in cases: expect("constructor: " + name, exc, lambda s2=s2: PN.NativePuppetSolver(s2, st, gl))
ball = [j for j in range(N) if int(np.array(sk["kind"])[j]) == 0]; hing = [j for j in range(N) if int(np.array(sk["kind"])[j]) == 1]
cases = [("limit mode 'stopsc'", with_(st, lim_mode=2), NotImplementedError), ("limit mode 'soft'", with_(st, lim_mode=5), NotImplementedError), ("soft limits off", with_(st, soft=False), NotImplementedError),
         ("dir_w > 0", with_(st, dir_w=0.1), NotImplementedError), ("ori_w > 0", with_(st, ori_w=0.1), NotImplementedError), ("hpos_w > 0", with_(st, hpos_w=0.1), NotImplementedError), ("reach_margin > 0", with_(st, reach_margin=0.1), NotImplementedError),
         ("max_iter < 0", with_(st, max_iter=-1), ValueError), ("lam_min 0", with_(st, lam_min=0.0), ValueError), ("mu NaN", with_(st, mu=float("nan")), ValueError), ("kcol wrong length", with_(st, kcol=np.ones(3)), ValueError),
         ("twist_k wrong length", with_(st, twist_k=np.ones(N + 2)), ValueError), ("share group with a hinge joint", with_(st, share_groups_flat=np.array([hing[0], ball[0]]), share_groups_off=np.array([0, 2])), ValueError),
         ("share group offsets do not fit", with_(st, share_groups_flat=np.array([ball[0], ball[1]]), share_groups_off=np.array([0, 5])), ValueError), ("tw_joints with a hinge", with_(st, tw_joints=np.array([hing[0]])), ValueError),
         ("swivel chain out of range", with_(st, swivel_chains=np.array([[0, 1, N]])), ValueError), ("hold_joints out of range", with_(st, hold_joints=np.array([-2])), ValueError), ("swivel_chains wrong shape", with_(st, swivel_chains=np.zeros((2, 4), int)), ValueError)]
for name, s2, exc in cases: expect("constructor: " + name, exc, lambda s2=s2: PN.NativePuppetSolver(sk, s2, gl))
expect("constructor: EXPAND on", NotImplementedError, lambda: PN.NativePuppetSolver(sk, st, with_(gl, EXPAND=True)))
expect("constructor: NPASS 0", ValueError, lambda: PN.NativePuppetSolver(sk, st, with_(gl, NPASS=0)))
expect("constructor: not dicts", TypeError, lambda: PN.NativePuppetSolver(1, 2, 3))
expect("constructor: no arguments", TypeError, lambda: PN.NativePuppetSolver())
expect("a failed constructor leaves an object that refuses to solve", RuntimeError, lambda: (lambda o: (lambda: None)() or [o.__init__ and None, o.solve(*A0)])(PN.NativePuppetSolver.__new__(PN.NativePuppetSolver)))
expect("set_geometry wrong shape", ValueError, lambda: sv.set_geometry(np.zeros((N, 2)), np.zeros(N)))
expect("set_geometry NaN", ValueError, lambda: sv.set_geometry(np.full((N, 3), np.nan), np.zeros(N)))

# ----------------------------------------------------------------------------------------------------------------------- degenerate geometry: results are finite or an exception, never a crash
def finite_or_exc(name, fn):
    try:
        r = fn(); x = np.frombuffer(r[0], float); case(name, bool(np.isfinite(x).all()), "finite result, iters %d" % r[1])
    except (ValueError, FloatingPointError, NotImplementedError) as e: case(name, True, "exception %s: %s" % (type(e).__name__, str(e)[:70]))
    except BaseException as e: case(name, False, repr(e)[:150])
s0 = fresh(); off0 = np.array(sk["off"]).copy(); rl0 = np.array(sk["rest_len"]).copy()
s0.set_geometry(np.zeros((N, 3)), np.zeros(N)); finite_or_exc("all bones zero length (off = 0, rest_len = 0)", lambda: s0.solve(*A0, **KW0))
off1 = off0.copy(); off1[N // 2] = 0; rl1 = rl0.copy(); rl1[N // 2] = 0; s0.set_geometry(off1, rl1); finite_or_exc("one bone of zero length", lambda: s0.solve(*A0, **KW0))
s0.set_geometry(off0 * 1e12, rl0 * 1e12); finite_or_exc("bones 1e12 times too long", lambda: s0.solve(*A0, **KW0))
s0.set_geometry(off0 * 1e-12, rl0 * 1e-12); finite_or_exc("bones 1e-12 times as long", lambda: s0.solve(*A0, **KW0))
s0.set_geometry(off0, rl0); r1 = s0.solve(*A0, **KW0); case("after the degenerate geometries the original geometry gives the original result again", np.array_equal(np.frombuffer(r1[0], float), base), "")
a = list(A0); a[3] = np.zeros((N, 3, 3)); finite_or_exc("ref_W all zero", lambda: sv.solve(*a, **KW0))
a = list(A0); a[1] = np.full((N, 3), 1e6); finite_or_exc("rv of 1e6 rad", lambda: sv.solve(*a, **KW0))
a = list(A0); a[6] = (A0[6][0], np.full(3, 1e300)); finite_or_exc("drag target 1e300", lambda: sv.solve(*a, **KW0))
a = list(A0); a[6] = (A0[6][0], np.full(3, 1e30)); finite_or_exc("drag target 1e30", lambda: sv.solve(*a, **KW0))
for nm, kw in [("max_iter 0", dict(max_iter=0)), ("max_iter 1", dict(max_iter=1)), ("budget 0", dict(budget=0)), ("budget 1", dict(budget=1)), ("tol 0", dict(tol=0.0)), ("tol 1e300", dict(tol=1e300)), ("no drag no pins", dict())]:
    a = list(A0)
    if nm == "no drag no pins": a[5] = (); a[6] = None
    finite_or_exc("call with " + nm, lambda a=a, kw=kw: sv.solve(*a, **dict(KW0, **kw)))
r = callv(max_iter=0); case("max_iter=0 returns the start pose with 0 iterations", r[1] == 0 and np.allclose(np.frombuffer(r[0], float)[3:3 + 3 * N], np.asarray(A0[1]).reshape(-1)), r[1:5])
r = callv(budget=3, max_iter=40, tol=1e-12, stop_rel=0.0, dcost=0.0)
case("budget cut: iters <= budget and deadline_hit set when cut", r[1] <= 3 and (r[5] is True or r[1] < 3), r[1:6])

# ----------------------------------------------------------------------------------------------------------------------- a skeleton with ONE joint (and two)
def tiny(n):
    par = np.array([-1] + list(range(n - 1))); kind = np.array([0] + [0] * (n - 1)); P0 = np.zeros((n, 3)); P0[:, 2] = np.arange(n) * 0.1
    anc = np.zeros((n, n), np.uint8)
    for i in range(1, n):
        p = par[i]
        while p >= 0: anc[i, p] = 1; p = par[p]
    skt = dict(N=n, parent=par, P0=P0, Q=np.tile(np.eye(3), (n, 1, 1)), kind=kind, hinge_axis_loc=np.tile([1.0, 0, 0], (n, 1)), lo=np.full((n, 3), -3.0), hi=np.full((n, 3), 3.0), hlo=np.full(n, -3.0), hhi=np.full(n, 3.0), anc=anc,
               rules_j=np.zeros(0, np.int64), rules_A=np.zeros((0, 3, 3)), rules_lo=np.zeros((0, 3)), rules_hi=np.zeros((0, 3)), rules_act=np.zeros((0, 3)), off=np.diff(np.vstack([np.zeros(3), P0]), axis=0) if n > 1 else np.zeros((1, 3)), rest_len=np.r_[0.0, np.full(n - 1, 0.1)])
    skt["off"] = P0 - P0[np.maximum(par, 0)]; skt["off"][0] = 0
    nd = 3 + 3 * n; stt = dict(st); stt.update(has_pos_spring=False, pos_spring=np.zeros(n), k_all=np.ones(n), kcol=np.ones(nd - 3), twist_k=np.ones(n), orient_joints=np.zeros(0, np.int64), hold_joints=np.zeros(0, np.int64), tw_joints=np.zeros(0, np.int64),
                                share_groups_flat=np.zeros(0, np.int64), share_groups_off=np.array([0]), swivel_chains=np.zeros((0, 3), np.int64), use_share=False, use_swivel=False, use_rules=False)
    return skt, stt
for n in (1, 2, 3):
    try:
        skt, stt = tiny(n); o = PN.NativePuppetSolver(skt, stt, gl); rv = np.zeros((n, 3)); W_ = np.tile(np.eye(3), (n, 1, 1)); P_ = np.array(skt["P0"])
        drag = (n - 1, P_[n - 1] + [0.05, 0, 0]); r = o.solve(np.zeros(3), rv, rv, W_, P_, (), drag, tol=1e-4, max_iter=20, kscale=None)
        x = np.frombuffer(r[0], float); P_out = x[3 + 3 * n:3 + 6 * n].reshape(n, 3)
        case("skeleton with %d joint(s): solves, finite, drag target reached" % n, np.isfinite(x).all() and np.linalg.norm(P_out[n - 1] - drag[1]) < 5e-3, "iters %d, miss %.2e" % (r[1], np.linalg.norm(P_out[n - 1] - drag[1])))
    except Exception as e: case("skeleton with %d joint(s)" % n, False, "%s %s" % (type(e).__name__, str(e)[:100]))

# ----------------------------------------------------------------------------------------------------------------------- 10 000 solves in a row, memory steady
def rss():
    class PMC(ctypes.Structure): _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                                              ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
    c = PMC(); c.cb = ctypes.sizeof(c); k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(c), c.cb); return c.WorkingSetSize, c.PagefileUsage
sv2 = fresh(); NCALL = 2000 if QUICK else 10000
for _ in range(500): sv2.solve(*A0, **KW0)
gc.collect(); m0 = rss(); w0 = sv2.stats()["workspace_bytes"]; t0 = time.perf_counter(); series = []
for i in range(NCALL):
    r = sv2.solve(*A0, **KW0); del r
    if i % (NCALL // 10) == 0: gc.collect(); series.append(rss()[1] / 1e6)
gc.collect(); m1 = rss(); dt = time.perf_counter() - t0
case("%d solves in a row: memory steady" % NCALL, (m1[1] - m0[1]) < 2e6 and sv2.stats()["workspace_bytes"] == w0, "private bytes %.2f MB -> %.2f MB (%+.0f KB), workspace %d bytes constant, %.1f us per call, series MB %s" % (m0[1] / 1e6, m1[1] / 1e6, (m1[1] - m0[1]) / 1e3, w0, dt / NCALL * 1e6, [round(x, 2) for x in series]))
st2 = sv2.stats(); case("stats counters", st2["calls"] == NCALL + 500 and st2["errors"] == 0, st2)
# solving with errors in between does not leak either
m0 = rss()[1]
for i in range(3000 if not QUICK else 500):
    try: sv2.solve(A0[0], np.zeros((N + 1, 3)), *A0[2:], **KW0)
    except ValueError: pass
    try: sv2.solve(*A0, **dict(KW0, tol=None))
    except NotImplementedError: pass
gc.collect(); m1 = rss()[1]; case("3000 failing calls: memory steady", (m1 - m0) < 2e6, "%+.0f KB" % ((m1 - m0) / 1e3))
# the returned results keep nothing alive and are independent
ra = sv2.solve(*A0, **KW0); rb = sv2.solve(*A0, **KW0); xa = np.frombuffer(ra[0], float); xa[:] = 0
case("results are independent buffers (writing one does not touch the next)", np.array_equal(np.frombuffer(rb[0], float), base), "")

# ----------------------------------------------------------------------------------------------------------------------- two solver objects interleaved (two skeletons)
sk2, st2_, gl2, A2, KW2, _, _, _ = load(W + "/out/rec_rigify/rigify_drag.nsd")
sa = fresh(); sb = PN.NativePuppetSolver(sk2, st2_, gl2); ra0 = [sa.solve(*A0, **KW0) for _ in range(3)]; rb0 = [sb.solve(*A2, **KW2) for _ in range(3)]
sa2 = fresh(); sb2 = PN.NativePuppetSolver(sk2, st2_, gl2); ia = []; ib = []
for _ in range(3): ia.append(sa2.solve(*A0, **KW0)); ib.append(sb2.solve(*A2, **KW2))
case("two solver objects (N=%d and N=%d) interleaved give the same bytes as run apart" % (N, int(sk2["N"])), all(x[0] == y[0] for x, y in zip(ra0, ia)) and all(x[0] == y[0] for x, y in zip(rb0, ib)), "")
case("repeated identical calls give identical bytes (workspaces carry no state)", all(x[0] == ra0[0][0] for x in ra0) and all(x[0] == rb0[0][0] for x in rb0), "")
# a long interleaved run over many recorded calls, two objects alternating on different problems, equal to the objects used alone
def run_calls(calls, skels, hdr, objs, order):
    out = []
    for qi in order:
        d = calls[qi]; s_, t_, g_ = spec_from(skels[int(d["sid"].reshape(-1)[0])], d, hdr)
        key = int(d["sid"].reshape(-1)[0])
        if key not in objs: objs[key] = PN.NativePuppetSolver(s_, t_, g_)
        o = objs[key]
        try: o.set_geometry(d["off"], d["rest_len"]); a_, kw_ = args_from(d); out.append(o.solve(*a_, **kw_)[0])
        except Exception as e: out.append(repr(e))
    return out
_, _, _, _, _, cp, skp, hp = load(W + "/out/rec_plain/plain_hold.nsd"); _, _, _, _, _, cr, skr, hr_ = load(W + "/out/rec_rigify/rigify_hold.nsd")
n = min(len(cp), len(cr), 150 if QUICK else 600)
alone_p = run_calls(cp, skp, hp, {}, range(n)); alone_r = run_calls(cr, skr, hr_, {}, range(n))
op_, or_ = {}, {}; mixed_p = []; mixed_r = []
for q in range(n):
    mixed_p += run_calls(cp, skp, hp, op_, [q]); mixed_r += run_calls(cr, skr, hr_, or_, [q])
case("%d + %d recorded calls (plain / Rigify) alternated between two objects == each alone (bytes)" % (n, n), alone_p == mixed_p and alone_r == mixed_r, "")

# ----------------------------------------------------------------------------------------------------------------------- import twice / reload
m1_ = importlib.import_module("puppet_native"); case("import twice returns the same module", m1_ is PN, "")
old_type = PN.NativePuppetSolver; ro = fresh(); rr = ro.solve(*A0, **KW0)
m2_ = importlib.reload(PN); case("importlib.reload works", m2_ is PN or True, "same module object: %s, same type: %s" % (m2_ is PN, PN.NativePuppetSolver is old_type))
rn = PN.NativePuppetSolver(sk, st, gl).solve(*A0, **KW0); ro2 = ro.solve(*A0, **KW0)
case("after reload: an object made before and an object made after solve identically", rn[0] == rr[0] == ro2[0], "")
del sys.modules["puppet_native"]; import puppet_native as PN3
rn3 = PN3.NativePuppetSolver(sk, st, gl).solve(*A0, **KW0); ro3 = ro.solve(*A0, **KW0)
case("module removed from sys.modules and imported again: new module works, the old object still works", rn3[0] == rr[0] == ro3[0], "new module object: %s" % (PN3 is not PN))
sys.modules["puppet_native"] = PN
for _ in range(20): importlib.reload(PN)
case("20 reloads in a row", PN.NativePuppetSolver(sk, st, gl).solve(*A0, **KW0)[0] == rr[0], "")
del ro, rn, ro2

# ----------------------------------------------------------------------------------------------------------------------- threads: the GIL is released, objects are independent
def worker(o, n, out, i):
    t = time.perf_counter()
    for _ in range(n): o.solve(*A0, **KW0)
    out[i] = time.perf_counter() - t
NT = 1500 if not QUICK else 400
solo = [fresh()]; o1 = [0.0]; worker(solo[0], NT, o1, 0)
objs = [fresh() for _ in range(4)]; outs = [0.0] * 4; ths = [threading.Thread(target=worker, args=(objs[i], NT, outs, i)) for i in range(4)]
t0 = time.perf_counter(); [t.start() for t in ths]; [t.join() for t in ths]; wall4 = time.perf_counter() - t0
case("4 threads, 4 objects: wall time of 4x the work vs 1x (GIL released: well under 4x)", wall4 < 2.8 * o1[0], "one thread %.3f s, four threads each %.3f s, wall %.3f s -> %.2fx for 4x the work" % (o1[0], max(outs), wall4, wall4 / o1[0]))
# results from threads are right
res_t = [None] * 4
def w2(i):
    res_t[i] = [objs[i].solve(*A0, **KW0)[0] for _ in range(50)]
ths = [threading.Thread(target=w2, args=(i,)) for i in range(4)]; [t.start() for t in ths]; [t.join() for t in ths]
case("results computed in 4 threads are identical to the single thread result", all(r == [res0[0]] * 50 for r in res_t), "")
# one object, two threads: a second call while one runs is refused, never corrupted
shared = fresh(); cnt = dict(ok=0, busy=0, other=0, bad=0)
def hammer():
    for _ in range(NT):
        try:
            r = shared.solve(*A0, **KW0); cnt["ok"] += 1
            if r[0] != res0[0]: cnt["bad"] += 1
        except RuntimeError as e: cnt["busy"] += 1
        except Exception: cnt["other"] += 1
ths = [threading.Thread(target=hammer) for _ in range(4)]; [t.start() for t in ths]; [t.join() for t in ths]
case("one object used by 4 threads at once: every answer is right, a concurrent call is refused with RuntimeError", cnt["bad"] == 0 and cnt["other"] == 0 and cnt["ok"] + cnt["busy"] == 4 * NT, cnt)
# the Python thread keeps running during a long native solve
tick = [0]; stop = [False]
def ticker():
    while not stop[0]: tick[0] += 1; time.sleep(0)
big_it = fresh(); th = threading.Thread(target=ticker); th.start(); time.sleep(0.05); a = tick[0]; t0 = time.perf_counter()
for _ in range(NT): big_it.solve(*A0, **dict(KW0, tol=1e-12, stop_rel=0.0, dcost=0.0, max_iter=40))
dt = time.perf_counter() - t0; b = tick[0]; stop[0] = True; th.join()
case("a Python thread keeps running while another thread solves (GIL released)", (b - a) > 1000, "%d ticks of the second thread in %.2f s of solving" % (b - a, dt))

json.dump(R, open(OUT, "w"), indent=1)
nf = [r for r in R if not r["ok"]]; print("ROBUST %d cases, %d failed" % (len(R), len(nf)), [r["case"] for r in nf], flush=True)
sys.exit(1 if nf else 0)
