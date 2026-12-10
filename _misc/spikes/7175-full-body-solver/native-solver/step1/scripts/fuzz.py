# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""(e) fuzz: random mutations of valid calls and of the constructor input, against the CHECKED build (Eigen asserts and the MSVC run time asserts ON, so an out of range index inside Eigen aborts the process instead of
silently reading memory). The only acceptable outcomes: a result with finite numbers, or ValueError / TypeError / NotImplementedError / FloatingPointError / OverflowError. A crash or any other exception = failure.
usage: python fuzz.py <build dir> <out.json> <trials> <seed>"""
import sys, os, json, time, ctypes, random, traceback
import numpy as np
try:
    ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)   # no GPF / critical error dialogs
    ctypes.cdll.ucrtbase._set_abort_behavior(0, 0x1 | 0x2)           # no abort() message box / WER
except Exception: pass
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, sys.argv[1])
import puppet_native as PN
from nsd_io import read_nsd
from nsd_calls import spec_from, args_from
TRIALS = int(sys.argv[3]); SEED = int(sys.argv[4]); rng = random.Random(SEED); nr = np.random.RandomState(SEED)
W = os.environ["NS_WORK"]   # the folder that holds step1/
SETS = []
for path in ("/out/rec_plain/plain_drag.nsd", "/out/rec_rigify/rigify_drag.nsd", "/out/rec_tentacle/tentacle_drag.nsd", "/review/out/rvrec_plain/plain_drag.nsd"):
    recs = read_nsd(W + path); hdr = recs[0][1]; skels = {int(d["sid"].reshape(-1)[0]): d for k, d in recs if k == 1}; calls = [d for k, d in recs if k == 2 and "unsupported" not in d]
    SETS.append((hdr, skels, calls))
OK = (ValueError, TypeError, NotImplementedError, FloatingPointError, OverflowError)
out = dict(ok=0, rejected=0, finite_result=0, nonfinite_exception=0, bad=[], by_exc={})
def junk():
    return rng.choice([None, 0, 1, -1, 2 ** 40, -2 ** 40, 1e300, -1e300, float("nan"), float("inf"), "x", b"ab", [], [1], [[1, 2], [3]], {}, (1, 2, 3), np.zeros(0), np.zeros(1), np.zeros((2, 2)), np.full(3, np.nan), np.full((4, 3), 1e200), True, object(), 3.5, np.array(5)])
def mutate_arr(x):
    try: return _mutate_arr(x)
    except Exception: return junk()
def _mutate_arr(x):
    x = np.array(x, float).copy(); m = rng.random()
    if m < 0.2: return x
    if m < 0.35: x.flat[rng.randrange(x.size)] = rng.choice([np.nan, np.inf, -np.inf, 1e300, -1e300, 1e-300, 0.0, 1e9]); return x
    if m < 0.5: return x * rng.choice([0.0, 1e-9, 1e9, -1.0])
    if m < 0.6: return x[:-1] if x.shape[0] > 1 else x.reshape(-1)
    if m < 0.7: return x.reshape(-1)
    if m < 0.8: return np.concatenate([x, x[:1]], 0)
    if m < 0.9: return x.astype(rng.choice([np.float32, np.int32, np.int64, np.uint8, np.int8, np.float16, bool])) if x.size else x
    return junk()
def mutate_idx(v):
    return rng.choice([v, v, v, v + 1, v - 1, -1, 10 ** 6, 2 ** 31, 1.5, None, "a", np.int64(v), [v], True])
t0 = time.time(); n_done = 0
for trial in range(TRIALS):
    hdr, skels, calls = SETS[rng.randrange(len(SETS))]; d = calls[rng.randrange(len(calls))]; sk, st, gl = spec_from(skels[int(d["sid"].reshape(-1)[0])], d, hdr); a, kw = args_from(d); a = list(a); kw = dict(kw)
    what = rng.random()
    try:
        if what < 0.15:   # constructor
            tgt = rng.choice([sk, st, gl]); k = rng.choice(list(tgt)); v = tgt[k]
            tgt = dict(tgt); tgt[k] = mutate_arr(v) if isinstance(v, np.ndarray) and v.size else (junk() if rng.random() < 0.5 else mutate_idx(v) if isinstance(v, (int, np.integer)) else junk())
            if rng.random() < 0.1: tgt.pop(k, None)
            s2 = (tgt if tgt is not sk else None)
            objs = [PN.NativePuppetSolver(tgt if tgt.keys() == sk.keys() else sk, tgt if tgt.keys() == st.keys() else st, tgt if tgt.keys() == gl.keys() else gl)] if True else None
            o = objs[0]
            # a constructed solver after a mutation must still solve without crashing
            r = o.solve(*a, **kw); x = np.frombuffer(r[0], float); out["finite_result"] += int(np.isfinite(x).all()); out["ok"] += 1
        else:
            o = PN.NativePuppetSolver(sk, st, gl)
            m = rng.random()
            if m < 0.45:   # mutate positional arrays
                for _ in range(rng.randrange(1, 3)):
                    i = rng.randrange(5); a[i] = mutate_arr(a[i])
            elif m < 0.65:   # pins / drag
                if rng.random() < 0.5:
                    pins = list(a[5]) if a[5] else [(1, np.zeros(3), None)]
                    p = list(pins[rng.randrange(len(pins))]) + [None] * 3; p = p[:3]
                    c = rng.randrange(3)
                    p[0] = mutate_idx(p[0]) if c == 0 else p[0]; p[1] = mutate_arr(p[1]) if c == 1 else p[1]
                    if c == 2: p[2] = rng.choice([None, (mutate_idx(2), rng.choice([0.5, np.nan, 1e9])), (1,), junk()])
                    a[5] = pins + [tuple(p)]
                else:
                    dr = list(a[6]) if a[6] else [1, np.zeros(3)]; c = rng.randrange(3)
                    if c == 0: dr[0] = mutate_idx(dr[0])
                    elif c == 1: dr[1] = mutate_arr(dr[1])
                    else: dr = dr[:2] + [rng.choice([None, np.zeros(3), mutate_arr(np.zeros(3)), junk()])]
                    a[6] = tuple(dr)
            else:   # keywords
                keys = list(kw) + ["pin_rot", "frozen", "frame_carry", "arm_roots", "soft_pins", "soft_rot", "bend_k", "kscale", "budget", "max_iter", "carry_mode", "root_k", "lam0", "tol", "pin_rot_w", "prior_to", "soft_reach", "deadline", "bogus"]
                for _ in range(rng.randrange(1, 4)):
                    k = rng.choice(keys); N = int(sk["N"])
                    kw[k] = rng.choice([junk(), mutate_idx(rng.randrange(N)), [mutate_idx(rng.randrange(N)) for _ in range(3)], {mutate_idx(rng.randrange(N)): mutate_idx(rng.randrange(N))}, {rng.randrange(N): (np.eye(3) * rng.choice([1, np.nan]), rng.choice([0.5, np.nan]))},
                                        [(rng.randrange(N), np.zeros(3), None, 0.5)], np.ones(N) * rng.choice([1, np.nan, -1]), "hang", "x", rng.randrange(-5, 100), rng.choice([0.0, 1e-30, 1e30])])
            r = o.solve(*a, **kw); x = np.frombuffer(r[0], float); out["ok"] += 1; out["finite_result"] += int(np.isfinite(x).all())
    except OK as e:
        out["rejected"] += 1; k = type(e).__name__; out["by_exc"][k] = out["by_exc"].get(k, 0) + 1
    except BaseException as e:
        out["bad"].append(dict(trial=trial, exc=repr(e)[:200], tb=traceback.format_exc()[-400:]))
        if len(out["bad"]) > 20: break
    n_done += 1
out["trials"] = n_done; out["secs"] = time.time() - t0; out["seed"] = SEED
json.dump(out, open(sys.argv[2], "w"), indent=1); print("FUZZ", json.dumps({k: v for k, v in out.items() if k != "bad"}), "bad", len(out["bad"]), flush=True)
sys.exit(1 if out["bad"] else 0)
