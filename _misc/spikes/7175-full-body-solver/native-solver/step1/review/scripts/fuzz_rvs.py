# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 fuzz aimed at the review's boundary findings. Each trial builds a random small skeleton and calls the module with randomly MUTATED inputs:
  * containers: numpy (any dtype incl. int8..uint64, float32, bool; strided, negative strides, broadcast, 0-d, wrong shapes), lists, tuples, generators, nested lists
  * evil numbers / indices: __float__ / __index__ that clear or shrink the containing list, delete dict entries, raise, return NaN / huge, or call solve / __init__ / set_geometry / stats on the SAME object (re-entrancy)
  * evil dicts (keys whose __index__ deletes entries), dict subclasses
  * topologies: all fixed / tips (no rotating joint), long chains (deep), hinges at the root, duplicates in every index list, out of range indices (-1, N, huge, float)
  * globals and settings: NaN, inf, 1e300, negative, non integer values for the integer switches
A trial may raise any Python exception (that is the contract); a crash, an abort (assert) or a hang is a finding. Children run with PYTHONMALLOC=debug (freed Python memory poisoned).
usage: python fuzz_rvs.py <build dir> <out.json> <trials> [chunk=4000] [seed0=1]     (parent)    |    python fuzz_rvs.py <build dir> --child <seed> <n>"""
import sys, os, json, subprocess, time, math
import numpy as np

BUILD = sys.argv[1]; sys.path.insert(0, BUILD)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def child(seed, n):
    import ctypes; ctypes.windll.kernel32.SetErrorMode(0x8003); u = ctypes.CDLL("ucrtbase"); u._set_error_mode(1); u._set_abort_behavior(0, 0x3)
    import puppet_native as PN
    from boundary_poc import skel_settings, pose
    rs = np.random.RandomState(seed); stats = {"ok": 0}
    holder = {}

    def mk_skel():
        N = int(rs.choice([1, 2, 3, 5, 8, 30, 120]))
        mode = rs.randint(6)
        if mode == 0: kinds = [2] * (N - 1) + [3] if N > 1 else [2]          # nothing rotates
        elif mode == 1: kinds = [1] * N                                       # hinges everywhere, root too
        else: kinds = [int(rs.choice([0, 0, 0, 1, 2, 3])) for _ in range(N)]
        sk, st, gl = skel_settings(N, kinds)
        if rs.rand() < 0.3: sk["parent"] = np.array([-1] + [int(rs.randint(0, i)) for i in range(1, N)], np.int64); P0 = sk["P0"]; anc = np.zeros((N, N))
        else: anc = None
        if anc is not None:
            for i in range(1, N):
                p = sk["parent"][i]
                while p >= 0: anc[i, p] = 1; p = sk["parent"][p]
            sk["anc"] = anc
        return N, sk, st, gl

    class EvilNum:
        def __init__(self, v, act): self.v = v; self.act = act
        def _do(self):
            a = self.act
            if a == "clear" and "L" in holder: holder["L"].clear()
            elif a == "shrink" and "L" in holder: del holder["L"][1:]
            elif a == "dictdel" and "D" in holder: holder["D"].clear()
            elif a == "raise": raise ValueError("evil")
            elif a == "reinit" and "sv" in holder:
                try: holder["sv"].__init__(*holder["spec"])
                except Exception: pass
            elif a == "resolve" and "sv" in holder:
                try: holder["sv"].solve(*holder["args"], tol=1e-4)
                except Exception: pass
            elif a == "geo" and "sv" in holder:
                try: holder["sv"].set_geometry(holder["spec"][0]["off"], holder["spec"][0]["rest_len"])
                except Exception: pass
            elif a == "stats" and "sv" in holder:
                try: holder["sv"].stats()
                except Exception: pass
        def __float__(self): self._do(); return float(self.v)
        def __index__(self): self._do(); return int(self.v) if np.isfinite(self.v) else 0
    ACTS = ["clear", "shrink", "dictdel", "raise", "reinit", "resolve", "geo", "stats", "none"]

    def mutate_arr(a):
        r = rs.randint(14)
        a = np.asarray(a)
        if r == 0: return a.astype(rs.choice([np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32, np.uint64, np.float32, np.bool_]))
        if r == 1 and a.ndim: return a[::-1]
        if r == 2 and a.size: return np.broadcast_to(a.reshape(-1)[:1], a.shape)
        if r == 3: return a.tolist()
        if r == 4: L = a.tolist() if a.ndim else [float(a)]; holder["L"] = L; return L
        if r == 5:
            L = list(a.reshape(-1).tolist()) if a.size else [0.0]
            L[rs.randint(len(L))] = EvilNum(L[0] if L else 0.0, ACTS[rs.randint(len(ACTS))]); holder["L"] = L
            return L if a.ndim <= 1 else L
        if r == 6: b = a.copy().astype(float); b.flat[0] = rs.choice([np.nan, np.inf, 1e300, -1e300]) if b.size else 0; return b
        if r == 7: return np.zeros((rs.randint(0, 4),) * rs.randint(0, 4))
        if r == 8: return tuple(a.tolist()) if a.ndim else a
        if r == 9 and a.ndim: return np.asfortranarray(a)
        if r == 10: return (x for x in (a.tolist() if a.ndim else [a.item()]))
        if r == 11 and a.ndim: return memoryview(np.ascontiguousarray(a))
        if r == 12: return "abc"
        return a

    def mutate_dict(d):
        d = dict(d)
        for _ in range(rs.randint(0, 4)):
            k = list(d)[rs.randint(len(d))]; v = d[k]
            r = rs.randint(6)
            if r == 0: d[k] = mutate_arr(v) if isinstance(v, np.ndarray) else EvilNum(float(v) if not isinstance(v, bool) else 1.0, ACTS[rs.randint(len(ACTS))])
            elif r == 1: d[k] = rs.choice([np.nan, np.inf, 1e300, -5.0, 2.5, 0])
            elif r == 2: del d[k]
            elif r == 3 and isinstance(v, np.ndarray): d[k] = mutate_arr(v)
            elif r == 4: d[k] = None
        return d

    TR = os.environ.get("RVS_FUZZ_TRACE") == "1"
    if TR: import faulthandler; faulthandler.enable()
    for t in range(n):
        if TR: sys.stderr.write("T%d\n" % t); sys.stderr.flush()
        try:
            N, sk, st, gl = mk_skel()
            if rs.rand() < 0.35: sk = mutate_dict(sk)
            if rs.rand() < 0.35: st = mutate_dict(st)
            if rs.rand() < 0.35: gl = mutate_dict(gl)
            holder.clear(); holder["spec"] = (sk, st, gl)
            sv = PN.NativePuppetSolver(sk, st, gl); holder["sv"] = sv
        except Exception: stats["init_err"] = stats.get("init_err", 0) + 1; continue
        root, rv, rrv, rW, rP = pose(N); holder["args"] = (root, rv, rrv, rW, rP, [(0, rP[0])], (N - 1, np.array([0.3, 0.1, 0.8])))
        args = [root, rv, rrv, rW, rP]
        for i in range(5):
            if rs.rand() < 0.15: args[i] = mutate_arr(args[i])
        # pins / drag
        pins = []
        for _ in range(rs.randint(0, 4)):
            j = int(rs.choice([0, N - 1, rs.randint(N), -1, N, 10 ** 12])) if rs.rand() < 0.2 else int(rs.randint(N))
            p = [j if rs.rand() > 0.2 else EvilNum(j, ACTS[rs.randint(len(ACTS))]), rP[rs.randint(N)].copy()]
            if rs.rand() < 0.3: p.append((int(rs.randint(-1, N + 1)), float(rs.rand())) if rs.rand() < 0.8 else None)
            if rs.rand() < 0.5: holder["L"] = p
            pins.append(p if rs.rand() < 0.5 else tuple(p))
        if rs.rand() < 0.1: pins = mutate_arr(np.zeros((2, 3))) if rs.rand() < 0.5 else 7
        drag = None
        if rs.rand() < 0.85:
            dj = int(rs.randint(N)) if rs.rand() > 0.1 else int(rs.choice([-1, N]))
            drag = [dj if rs.rand() > 0.2 else EvilNum(dj, ACTS[rs.randint(len(ACTS))]), np.array([0.3, 0.1, 0.8]) + rs.randn(3)]
            if rs.rand() < 0.3: drag.append(rs.randn(3) * 0.05 if rs.rand() < 0.8 else None)
            if rs.rand() < 0.5: holder["L"] = drag
        kw = dict(tol=float(rs.choice([1e-4, 1e-6, 0.0])))
        if rs.rand() < 0.3:
            D = {}
            for _ in range(rs.randint(1, 4)):
                k = int(rs.randint(-1, N + 1)) if rs.rand() < 0.8 else EvilNum(rs.randint(N), ACTS[rs.randint(len(ACTS))])
                D[k] = int(rs.randint(-1, N + 1)) if rs.rand() < 0.8 else EvilNum(rs.randint(N), ACTS[rs.randint(len(ACTS))])
            holder["D"] = D; kw["frame_carry"] = D
        if rs.rand() < 0.3:
            D = {}
            for _ in range(rs.randint(1, 3)):
                k = int(rs.randint(-1, N + 1)) if rs.rand() < 0.8 else EvilNum(rs.randint(N), ACTS[rs.randint(len(ACTS))])
                D[k] = [np.eye(3), float(rs.rand())] if rs.rand() < 0.8 else [EvilNum(1.0, ACTS[rs.randint(len(ACTS))])]
            holder["D"] = D; kw["soft_rot"] = D
        if rs.rand() < 0.3:
            D = {int(rs.randint(-1, N + 1)): (np.eye(3) if rs.rand() < 0.8 else mutate_arr(np.eye(3))) for _ in range(rs.randint(1, 3))}
            holder["D"] = D; kw["pin_rot_w"] = D; kw["pin_rot"] = list(D)
        if rs.rand() < 0.3: kw["soft_pins"] = [[int(rs.randint(-1, N + 1)), rP[0], None if rs.rand() < 0.7 else (int(rs.randint(-1, N + 1)), 0.5), float(rs.choice([1.0, 0.5, -1.0, np.nan]))] for _ in range(rs.randint(1, 3))]
        for name in ("frozen", "arm_roots"):
            if rs.rand() < 0.2: kw[name] = [int(rs.randint(-2, N + 2)) for _ in range(rs.randint(0, 5))]
        if rs.rand() < 0.2: kw["kscale"] = mutate_arr(np.ones(N))
        if rs.rand() < 0.2: kw["bend_k"] = mutate_arr(np.ones(N))
        if rs.rand() < 0.2: kw["budget"] = int(rs.choice([0, 1, 2, 5, -1, 10 ** 9]))
        if rs.rand() < 0.2: kw["max_iter"] = int(rs.choice([0, 1, 3, 50, -2]))
        if rs.rand() < 0.1: kw["lam0"] = float(rs.choice([0.0, -1.0, 1e300, 1e-30]))
        if rs.rand() < 0.1: kw["carry_mode"] = rs.choice(["rigid", "hang", "room", "x", 3])
        if rs.rand() < 0.1: kw["carry"] = True
        if TR:
            def sm(x): return (type(x).__name__ + str(getattr(x, "shape", "")) + str(getattr(x, "dtype", ""))) if not isinstance(x, (list, tuple, dict)) else type(x).__name__ + "[" + ",".join(sm(y) for y in (list(x.items()) if isinstance(x, dict) else x))[:300] + "]"
            sys.stderr.write("  N=%d kinds=%s par=%s args=%s pins=%s drag=%s kw=%s\n" % (N, list(sk.get("kind", [])) if isinstance(sk.get("kind"), np.ndarray) else "?", list(sk.get("parent", [])) if isinstance(sk.get("parent"), np.ndarray) and N < 10 else "", [sm(a) for a in args], sm(pins), sm(drag), {k: (v if isinstance(v, (int, float, str, bool)) else sm(v)) for k, v in kw.items()})); sys.stderr.flush()
        try:
            sv.solve(*args, pins, drag, **kw); stats["ok"] += 1
        except Exception as e: k = type(e).__name__; stats[k] = stats.get(k, 0) + 1
        if rs.rand() < 0.05:
            try: sv.set_geometry(mutate_arr(sk["off"]) if isinstance(sk.get("off"), np.ndarray) else np.zeros((N, 3)), np.ones(N)); sv.stats()
            except Exception: pass
    print("CHILD", json.dumps(stats), flush=True)


if __name__ == "__main__":
    if sys.argv[2] == "--child": child(int(sys.argv[3]), int(sys.argv[4])); sys.exit(0)
    OUT = sys.argv[2]; total = int(sys.argv[3]); chunk = int(sys.argv[4]) if len(sys.argv) > 4 else 4000; seed0 = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    res = dict(build=BUILD, trials=0, chunks=[], crashes=[], agg={}); t0 = time.time(); s = seed0
    while res["trials"] < total:
        n = min(chunk, total - res["trials"])
        env = dict(os.environ, PYTHONMALLOC="debug", PYTHONDONTWRITEBYTECODE="1")
        try:
            p = subprocess.run([sys.executable, os.path.abspath(__file__), BUILD, "--child", str(s), str(n)], capture_output=True, text=True, timeout=300, env=env); rc = p.returncode; txt = p.stdout + p.stderr
        except subprocess.TimeoutExpired: rc = "timeout"; txt = ""
        line = [l for l in txt.splitlines() if l.startswith("CHILD ")]
        if rc != 0 or not line: res["crashes"].append(dict(seed=s, n=n, exit=(hex(rc & 0xFFFFFFFF) if isinstance(rc, int) else rc), tail=txt[-400:]))
        else:
            for k, v in json.loads(line[0][6:]).items(): res["agg"][k] = res["agg"].get(k, 0) + v
        res["chunks"].append((s, n, rc if isinstance(rc, int) else -1)); res["trials"] += n; s += 1
        print("chunk seed", s - 1, "exit", rc, flush=True)
    res["secs"] = round(time.time() - t0, 1)
    json.dump(res, open(OUT, "w"), indent=1); print(json.dumps({k: v for k, v in res.items() if k != "chunks"})[:1500])
