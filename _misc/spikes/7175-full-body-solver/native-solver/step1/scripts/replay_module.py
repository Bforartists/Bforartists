# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""(a) Replay recorded solver instances (.nsd) through the BUILT MODULE puppet_native (not the standalone C++ exe): the arguments are rebuilt from the recorded INPUT arrays only, the recorded Python outputs
(o.*) are used only for the comparison afterwards. One NativePuppetSolver object per (skeleton, settings) is reused over the calls (workspaces kept, set_geometry when the rig's offsets change), as the window would.
A solve that the Python wall clock cut (deadline_hit recorded) is replayed with budget = the iterations Python did.
usage: python replay_module.py <build dir> <out.json> <nsd> [<nsd> ...]  (run with Bforartists' python)"""
import sys, os, json, time, hashlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nsd_io import read_nsd, rot_deg

BUILD = sys.argv[1]; OUT = sys.argv[2]; FILES = sys.argv[3:]
sys.path.insert(0, BUILD)
import puppet_native as PN

from nsd_calls import spec_from, args_from, item, SKEL_KEYS, ARR_SET

RES = {}
for path in FILES:
    recs = read_nsd(path); hdr = recs[0][1]; K = float(hdr["K"].reshape(-1)[0]); skels = {int(d["sid"].reshape(-1)[0]): d for k, d in recs if k == 1}; calls = [d for k, d in recs if k == 2]
    pool = {}; geo = {}; rows = []; nunsup = 0; nerr = 0; errs = {}; tcall = []
    for qi, d in enumerate(calls):
        if "unsupported" in d: nunsup += 1; continue
        sid = int(d["sid"].reshape(-1)[0]); sk, st, gl = spec_from(skels[sid], d, hdr)
        if os.environ.get("TIE_EPS"): gl["TIE_EPS"] = float(os.environ["TIE_EPS"])
        h = hashlib.sha1(); h.update(bytes(str(sid), "ascii"))
        for k in sorted(st): h.update(np.ascontiguousarray(st[k]).tobytes() if isinstance(st[k], np.ndarray) else repr(st[k]).encode())
        key = h.digest()
        try:
            if key not in pool: pool[key] = PN.NativePuppetSolver(sk, st, gl); geo[key] = (d["off"].copy(), d["rest_len"].copy())
            sv = pool[key]
            if not (np.array_equal(geo[key][0], d["off"]) and np.array_equal(geo[key][1], d["rest_len"])): sv.set_geometry(d["off"], d["rest_len"]); geo[key] = (d["off"].copy(), d["rest_len"].copy())
            a, kw = args_from(d)
            t0 = time.perf_counter(); buf, it, rej, nas, capped, dl, cost, lam = sv.solve(*a, **kw); tcall.append(time.perf_counter() - t0)
        except Exception as e:
            nerr += 1; errs[type(e).__name__ + ": " + str(e)[:80]] = errs.get(type(e).__name__ + ": " + str(e)[:80], 0) + 1; continue
        N = d["rv"].shape[0]; x = np.frombuffer(buf, np.float64); root = x[:3]; rv = x[3:3 + 3 * N].reshape(N, 3); P = x[3 + 3 * N:3 + 6 * N].reshape(N, 3); W = x[3 + 6 * N:3 + 15 * N].reshape(N, 3, 3); L = x[3 + 15 * N:].reshape(N, 3, 3)
        dp = np.linalg.norm(P - d["o.P"], axis=1) / K * 1e3; da = rot_deg(W, d["o.W"]); drv = float(np.abs(rv - d["o.rv"]).max()); droot = float(np.linalg.norm(root - d["o.root"]) / K * 1e3)
        rows.append(dict(i=qi, pos_mm=float(dp.max()), rot_deg=float(da.max()), rv=drv, root_mm=droot, it_py=int(d["o.iters"]), it_nat=int(it), rej_py=int(d["o.rejected"]), rej_nat=int(rej), cut_py=bool(d["o.deadline_hit"]), cut_nat=bool(dl),
                         cap_py=bool(d["o.capped"]), cap_nat=bool(capped), cost_py=float(d["o.cost"]), cost_nat=float(cost), grab=bool(d["has_grab"]), moved_mm=float(np.linalg.norm(d["o.P"] - d["ref_P"], axis=1).max() / K * 1e3)))
    P_ = np.array([r["pos_mm"] for r in rows]); A_ = np.array([r["rot_deg"] for r in rows]); itd = [r for r in rows if r["it_py"] != r["it_nat"]]
    cutmis = [r for r in rows if r["cut_py"] != r["cut_nat"]]
    name = os.path.relpath(path, os.environ["NS_WORK"]).replace("\\", "/")
    RES[name] = dict(calls=len(calls), compared=len(rows), unsupported_recorded=nunsup, errors=nerr, error_kinds=errs, max_pos_mm=float(P_.max()) if len(P_) else None, p99_pos_mm=float(np.percentile(P_, 99)) if len(P_) else None, median_pos_mm=float(np.median(P_)) if len(P_) else None,
                     max_rot_deg=float(A_.max()) if len(A_) else None, max_rv=max([r["rv"] for r in rows], default=None), max_root_mm=max([r["root_mm"] for r in rows], default=None), over_001_mm_or_deg=int(np.sum((P_ > 0.01) | (A_ > 0.01))),
                     iter_differs=len(itd), iter_differs_max_pos_mm=max([r["pos_mm"] for r in itd], default=0.0), iter_differs_max_rot_deg=max([r["rot_deg"] for r in itd], default=0.0),
                     deadline_cut_replayed=int(sum(r["cut_py"] for r in rows)), cut_flag_mismatch=len(cutmis), grab_calls=int(sum(r["grab"] for r in rows)), solvers_built=len(pool),
                     median_call_us=float(np.median(tcall) * 1e6) if tcall else None)
    print(name, json.dumps({k: v for k, v in RES[name].items() if k != "error_kinds"}), RES[name]["error_kinds"], flush=True)
    RES[name]["rows"] = rows
json.dump(RES, open(OUT, "w"))
tot = sum(v["compared"] for v in RES.values()); print("TOTAL compared", tot, "max_pos_mm", max(v["max_pos_mm"] or 0 for v in RES.values()), "max_rot_deg", max(v["max_rot_deg"] or 0 for v in RES.values()), "over0.01", sum(v["over_001_mm_or_deg"] for v in RES.values()),
      "iter_differs", sum(v["iter_differs"] for v in RES.values()), "errors", sum(v["errors"] for v in RES.values()), "unsupported", sum(v["unsupported_recorded"] for v in RES.values()))
