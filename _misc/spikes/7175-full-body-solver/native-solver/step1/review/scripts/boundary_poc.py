# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 boundary proofs for puppet_native (memory safety at the Python boundary). Each case runs in its own child process (a crash = an exit code, not a dead harness).
usage: python boundary_poc.py <build dir> <out.json>            (all cases, children get PYTHONMALLOC=debug so freed Python memory is poisoned)
       python boundary_poc.py <build dir> --case <name>         (one case, used by the parent)
Exit code 0xC0000005 (3221225477) = access violation, 3 = abort() (Eigen assert in the checked build), 0xC0000409 = fail fast."""
import sys, os, json, subprocess, threading, time
import numpy as np

BUILD = sys.argv[1]
sys.path.insert(0, BUILD)


def skel_settings(N=6, kinds=None):
    kinds = kinds or ([0] * (N - 1) + [3])
    parent = np.array([-1] + list(range(N - 1)), np.int64)
    P0 = np.array([[0, 0, 0.2 * i] for i in range(N)], float)
    anc = np.zeros((N, N)); off = np.zeros((N, 3)); rest = np.zeros(N)
    for i in range(1, N):
        p = parent[i]
        while p >= 0: anc[i, p] = 1; p = parent[p]
        off[i] = P0[i] - P0[parent[i]]; rest[i] = np.linalg.norm(off[i])
    sk = dict(N=N, parent=parent, P0=P0, Q=np.tile(np.eye(3), (N, 1, 1)), kind=np.array(kinds, np.int64), hinge_axis_loc=np.tile([1.0, 0, 0], (N, 1)), lo=-np.ones((N, 3)), hi=np.ones((N, 3)),
              hlo=-np.ones(N), hhi=np.ones(N), anc=anc, rules_j=np.zeros(0, np.int64), rules_A=np.zeros((0, 3, 3)), rules_lo=np.zeros((0, 3)), rules_hi=np.zeros((0, 3)), rules_act=np.zeros((0, 3)), off=off, rest_len=rest)
    ndof = 3 + sum(3 if k == 0 else 1 if k == 1 else 0 for k in kinds)
    st = dict(w_pin=100.0, w_drag=10.0, orient_w=1.0, mu=0.1, lam_min=1e-3, lam_max=1e6, max_iter=30.0, tol=1e-4, drag_clamp=0.0, hold_w=1.0, share_w=1.0, swivel_w=1.0, limit_w=1.0, limit_w_hinge=1.0, root_w=0.0,
              ori_w=0.0, hpos_w=0.0, dir_w=0.0, reach_margin=0.0, hinge_prior=True, use_rules=True, use_stiff=True, hold_dragged=False, hold_when_dragged=False, use_share=False, use_swivel=False, soft=True,
              prior_press=True, orient_ref_press=True, hold_when_pinned=False, swivel_constrained_only=False, lim_mode=1, has_pos_spring=False, pos_spring=np.zeros(N), k_all=np.ones(N), kcol=np.ones(ndof - 3),
              twist_k=np.ones(N), orient_joints=np.zeros(0, np.int64), hold_joints=np.zeros(0, np.int64), tw_joints=np.zeros(0, np.int64), share_groups_flat=np.zeros(0, np.int64), share_groups_off=np.array([0], np.int64),
              swivel_chains=np.zeros((0, 3), np.int64), cost_clamped=False)
    gl = dict(NPASS=2, STOP_KEEP=True, STOP_ABS=2e-8, EXPAND=False, STOP_ROW_W=1e4, HOLD_SKIP_SHARED=False, HOLD_DRAGGED_W=0.0, SHARED_DRAG=0, CHEST_HOLD_W=0.0, CHEST_SHARE=True, STOP_REL=1e-3, DCOST_TOL=1e-7, SW_SKIP_PINNED=1)
    return sk, st, gl


def pose(N):
    from_ = np.zeros((N, 3)); W = np.tile(np.eye(3), (N, 1, 1)); P = np.array([[0, 0, 0.2 * i] for i in range(N)], float)
    return np.zeros(3), from_, from_.copy(), W, P


def no_ui():   # never a dialog: no error boxes, CRT asserts / abort to stderr only
    import ctypes
    ctypes.windll.kernel32.SetErrorMode(0x8003)
    u = ctypes.CDLL("ucrtbase"); u._set_error_mode(1); u._set_abort_behavior(0, 0x3)


def case(name):
    no_ui()
    import puppet_native as PN
    sk, st, gl = skel_settings(); N = sk["N"]; sv = PN.NativePuppetSolver(sk, st, gl)
    root, rv, rrv, rW, rP = pose(N)
    tgt = np.array([0.3, 0.1, 0.8])
    if name == "control":
        r = sv.solve(root, rv, rrv, rW, rP, [(0, rP[0])], (N - 1, tgt), tol=1e-4); print("ok iters", r[1]); return
    if name == "flatten_list_cleared_by_float":      # a list input whose element's __float__ empties the list: flatten() keeps the stale length
        L = []
        class Evil:
            def __float__(self): L.clear(); return 0.0
        L.extend([Evil(), 0.0, 0.0])
        sv.solve(L, rv, rrv, rW, rP, [], (N - 1, tgt), tol=1e-4); print("returned (no crash)"); return
    if name == "pin_list_cleared_by_index":          # a pin given as a list whose joint's __index__ empties the pin: n was read before
        p = []
        class EvilI:
            def __index__(self): p.clear(); return 0
        p.extend([EvilI(), rP[0], None])
        sv.solve(root, rv, rrv, rW, rP, [p], (N - 1, tgt), tol=1e-4); print("returned (no crash)"); return
    if name == "drag_list_cleared_by_index":
        dr = []
        class EvilI:
            def __index__(self): dr.clear(); return N - 1
        dr.extend([EvilI(), tgt])
        sv.solve(root, rv, rrv, rW, rP, [], dr, tol=1e-4); print("returned (no crash)"); return
    if name == "frame_carry_dict_entry_deleted":       # PyDict_Next hands out borrowed key/value; the key's __index__ deletes the entry, the value is used after it was freed
        d = {}
        class EvilK:
            def __hash__(self): return 7
            def __eq__(self, o): return self is o
            def __index__(self): d.clear(); return 1
        class Val:
            def __index__(self): return 2
        d[EvilK()] = Val()
        sv.solve(root, rv, rrv, rW, rP, [], (N - 1, tgt), tol=1e-4, frame_carry=d); print("returned (no crash)"); return
    if name == "soft_rot_dict_entry_deleted":
        d = {}
        class EvilK:
            def __hash__(self): return 7
            def __eq__(self, o): return self is o
            def __index__(self): d.clear(); return 1
        d[EvilK()] = [np.eye(3), 1.0]
        sv.solve(root, rv, rrv, rW, rP, [], (N - 1, tgt), tol=1e-4, soft_rot=d); print("returned (no crash)"); return
    if name == "reinit_during_parse":                # __init__ on the same object while its solve() is parsing: impl deleted under the running call
        sk2, st2, gl2 = skel_settings(N=40)
        class EvilF:
            def __float__(self): sv.__init__(sk2, st2, gl2); return 0.0
        sv.solve([EvilF(), 0.0, 0.0], rv, rrv, rW, rP, [], (N - 1, tgt), tol=1e-4); print("returned (no crash)"); return
    if name == "reinit_from_other_thread":           # thread A solves with the GIL released; thread B calls __init__ on the same object
        skb, stb, glb = skel_settings(N=120); stb["max_iter"] = 100000.0; stb["lam_max"] = 1e300
        big = PN.NativePuppetSolver(skb, stb, glb); Nb = 120; rb, rvb, rrvb, rWb, rPb = pose(Nb)
        res = {}
        def A():
            try: res["a"] = big.solve(rb, rvb, rrvb, rWb, rPb, [(0, rPb[0])], (Nb - 1, np.array([5.0, 3.0, 1.0])), tol=0.0, dcost=-1.0, stop_rel=0.0, max_iter=100000)[1]
            except Exception as e: res["a"] = repr(e)
        ta = threading.Thread(target=A); ta.start(); time.sleep(0.3)
        n = 0
        while ta.is_alive() and n < 200:
            big.__init__(*skel_settings(N=5)); n += 1; time.sleep(0.002)
        ta.join(); print("returned (no crash)", res, "reinits", n); return
    if name == "no_rotating_joint":                  # N=1 (or every joint fixed/tip): nd_ = 3, d.tail(0).maxCoeff() on an empty vector
        sk1, st1, gl1 = skel_settings(N=1, kinds=[2]); s1 = PN.NativePuppetSolver(sk1, st1, gl1)
        r = s1.solve(np.zeros(3), np.zeros((1, 3)), np.zeros((1, 3)), np.eye(3)[None], np.zeros((1, 3)), [], (0, np.array([0.1, 0, 0])), tol=1e-4); print("returned", r[1:]); return
    if name == "globals_huge_int":                   # (int) of an out of range double: UB in C++; only NPASS is range checked (after the cast)
        g = dict(gl); g["SHARED_DRAG"] = 1e300; g["SW_SKIP_PINNED"] = -1e300
        s = PN.NativePuppetSolver(sk, st, g); print("accepted SHARED_DRAG=1e300, SW_SKIP_PINNED=-1e300 without an error"); return
    if name == "two_threads_one_object":
        skb, stb, glb = skel_settings(N=60); stb["max_iter"] = 3000.0
        big = PN.NativePuppetSolver(skb, stb, glb); Nb = 60; rb, rvb, rrvb, rWb, rPb = pose(Nb); out = []
        def A():
            try: out.append(big.solve(rb, rvb, rrvb, rWb, rPb, [(0, rPb[0])], (Nb - 1, np.array([5.0, 3.0, 1.0])), tol=0.0, dcost=-1.0, stop_rel=0.0)[1])
            except Exception as e: out.append(type(e).__name__ + ": " + str(e))
        ts = [threading.Thread(target=A) for _ in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]; print(out); return
    if name == "parallel_objects_equal_serial":
        skb, stb, glb = skel_settings(N=30)
        objs = [PN.NativePuppetSolver(skb, stb, glb) for _ in range(4)]; Nb = 30; rb, rvb, rrvb, rWb, rPb = pose(Nb)
        tg = [np.array([1.0 + 0.1 * k, 0.5, 2.0]) for k in range(4)]
        ser = [bytes(objs[k].solve(rb, rvb, rrvb, rWb, rPb, [(0, rPb[0])], (Nb - 1, tg[k]), tol=1e-6)[0]) for k in range(4)]
        par = [None] * 4
        def A(k):
            for _ in range(50): par[k] = bytes(objs[k].solve(rb, rvb, rrvb, rWb, rPb, [(0, rPb[0])], (Nb - 1, tg[k]), tol=1e-6)[0])
        ts = [threading.Thread(target=A, args=(k,)) for k in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]
        print("parallel == serial:", [ser[k] == par[k] for k in range(4)]); return
    if name == "input_mutated_by_other_thread":       # inputs are copied before the GIL is released: a writer thread must not change the result
        skb, stb, glb = skel_settings(N=60); big = PN.NativePuppetSolver(skb, stb, glb); Nb = 60; rb, rvb, rrvb, rWb, rPb = pose(Nb); tg = np.array([2.0, 1.0, 3.0])
        ref = bytes(big.solve(rb, rvb, rrvb, rWb, rPb, [(0, rPb[0].copy())], (Nb - 1, tg.copy()), tol=1e-6)[0]); stop = [False]
        def B():
            while not stop[0]: rvb[:] = np.random.rand(Nb, 3); tg[:] = np.random.rand(3)
        rv0 = rvb.copy(); tg0 = tg.copy(); same = 0
        for k in range(30):
            a = rv0.copy(); t_ = tg0.copy(); rvb_ = a
            th = threading.Thread(target=lambda: [setattr(np, "_x", 0)]); th.start(); th.join()
            r = bytes(big.solve(rb, a, rrvb, rWb, rPb, [(0, rPb[0].copy())], (Nb - 1, t_), tol=1e-6)[0]); same += r == ref
        # now with a live writer on the very arrays passed in
        a = rv0.copy(); t_ = tg0.copy(); res = []
        def W_():
            while not stop[0]: a[:] = 0.3; t_[:] = 9.0; a[:] = rv0; t_[:] = tg0
        w = threading.Thread(target=W_); w.start()
        for k in range(30): res.append(bytes(big.solve(rb, a, rrvb, rWb, rPb, [(0, rPb[0].copy())], (Nb - 1, t_), tol=1e-6)[0]))
        stop[0] = True; w.join()
        print("serial repeat equal", same, "/ 30; with writer: results are one of the two inputs' answers (no torn read inside the solve):", len(set(res)), "distinct"); return
    if name == "error_paths_no_leak":                  # refcounts of the inputs after 2000 failing calls of every kind
        objs = dict(pins=[(0, rP[0]), (99, rP[0])], drag=(N - 1, tgt, None), soft=[(1, rP[1], None, 1.0), (1, rP[1], (99, 0.5), 1.0)], sr={1: (np.eye(3), 1.0), 99: (np.eye(3), 1.0)}, fc={1: 2, 3: 99})
        rc0 = {k: sys.getrefcount(v) for k, v in objs.items()}; rcs = {k: [sys.getrefcount(x) for x in (v if isinstance(v, (list, tuple)) else v.values())] for k, v in objs.items()}
        n = 0
        for _ in range(2000):
            for kw in (dict(pins=objs["pins"]), dict(soft_pins=objs["soft"]), dict(soft_rot=objs["sr"]), dict(frame_carry=objs["fc"]), dict(prior_to=1), dict(deadline=1.0)):
                pins = kw.pop("pins", [])
                try: sv.solve(root, rv, rrv, rW, rP, pins, objs["drag"], tol=1e-4, **kw)
                except Exception: n += 1
        rc1 = {k: sys.getrefcount(v) for k, v in objs.items()}; rcs1 = {k: [sys.getrefcount(x) for x in (v if isinstance(v, (list, tuple)) else v.values())] for k, v in objs.items()}
        print("errors", n, "refcounts equal:", rc0 == rc1 and rcs == rcs1, rc0, rc1); return
    if name == "shutdown_with_live_solve":           # a daemon thread is inside a long solve when the interpreter exits
        skb, stb, glb = skel_settings(N=120); stb["max_iter"] = 100000.0; big = PN.NativePuppetSolver(skb, stb, glb); Nb = 120; rb, rvb, rrvb, rWb, rPb = pose(Nb)
        threading.Thread(target=lambda: big.solve(rb, rvb, rrvb, rWb, rPb, [(0, rPb[0])], (Nb - 1, np.array([5.0, 3.0, 1.0])), tol=0.0, dcost=-1.0, stop_rel=0.0, max_iter=100000), daemon=True).start()
        time.sleep(0.2); print("exiting with a live solve"); return
    raise SystemExit("unknown case " + name)


CASES = ["control", "flatten_list_cleared_by_float", "pin_list_cleared_by_index", "drag_list_cleared_by_index", "frame_carry_dict_entry_deleted", "soft_rot_dict_entry_deleted", "reinit_during_parse",
         "reinit_from_other_thread", "no_rotating_joint", "globals_huge_int", "two_threads_one_object", "parallel_objects_equal_serial", "input_mutated_by_other_thread", "error_paths_no_leak", "shutdown_with_live_solve"]

if __name__ == "__main__":
    if sys.argv[2] == "--case": case(sys.argv[3]); sys.exit(0)
    OUT = sys.argv[2]; res = {}
    for c in (sys.argv[3].split(",") if len(sys.argv) > 3 else CASES):
        env = dict(os.environ, PYTHONMALLOC="debug", PYTHONDONTWRITEBYTECODE="1")
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, os.path.abspath(__file__), BUILD, "--case", c], capture_output=True, text=True, timeout=120, env=env)
            rc, txt = p.returncode, (p.stdout + p.stderr)[-700:]
        except subprocess.TimeoutExpired: rc, txt = "timeout", ""
        res[c] = dict(exit=rc, exit_hex=(hex(rc & 0xFFFFFFFF) if isinstance(rc, int) else rc), out=txt.strip(), secs=round(time.time() - t0, 1))
        print(c, res[c]["exit_hex"], txt.strip()[-300:].replace("\n", " | "), flush=True)
    json.dump(res, open(OUT, "w"), indent=1)
