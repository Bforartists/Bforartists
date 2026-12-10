# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 replay: every recorded solver call (.nsd) through the REVIEW build of puppet_native, own reader, own argument builder, own comparison.
Inputs only are handed to the module; the recorded Python outputs (o.*) are read only for the comparison afterwards (o.iters is used as the budget of a deadline-cut call, as Python's loop stopped there).
Checks per call: per joint Euclidean world position difference (mm), per joint world rotation angle (deg), rotation vectors, root; iteration counts; cut flags.
Extra: (1) pass 2 = the same calls again on the same objects -> bit identical? (2) every 5th call also on a FRESH object -> bit identical to the reused object (no workspace state leaks)?
usage: python replay_rvs.py <build dir> <out.json> <nsd> ...
"""
import sys, os, json, struct, time
import numpy as np

BUILD, OUT, FILES = sys.argv[1], sys.argv[2], sys.argv[3:]
sys.path.insert(0, BUILD)
import puppet_native as PN

DT = {0: np.float64, 1: np.int64, 2: np.uint8}


def read(path):
    b = open(path, "rb").read(); p = 0; recs = []
    while p < len(b):
        kind, n = struct.unpack_from("<II", b, p); p += 8; d = {}
        for _ in range(n):
            (ln,) = struct.unpack_from("<I", b, p); p += 4; nm = b[p:p + ln].decode(); p += ln
            code, nd = struct.unpack_from("<II", b, p); p += 8
            sh = struct.unpack_from("<%dQ" % nd, b, p) if nd else (); p += 8 * nd
            cnt = int(np.prod(sh)) if nd else 1; dt = np.dtype(DT[code])
            d[nm] = np.frombuffer(b, dt, cnt, p).reshape(sh).copy(); p += cnt * dt.itemsize
        recs.append((kind, d))
    return recs


def sc(a): return a.reshape(-1)[0].item()


def build_args(sk, d, hdr):
    skel = {k: sk[k] for k in ("parent", "P0", "Q", "kind", "hinge_axis_loc", "lo", "hi", "hlo", "hhi", "anc", "rules_j", "rules_A", "rules_lo", "rules_hi", "rules_act")}
    skel["N"] = int(sc(sk["N"])); skel["off"] = d["off"]; skel["rest_len"] = d["rest_len"]
    sett = {}
    for k, v in d.items():
        if not k.startswith("s."): continue
        k = k[2:]
        sett[k] = v if k in ("pos_spring", "k_all", "kcol", "twist_k", "orient_joints", "hold_joints", "tw_joints", "share_groups_flat", "share_groups_off", "swivel_chains") else sc(v)
    sett["swivel_chains"] = np.asarray(d["s.swivel_chains"]).reshape(-1, 3)
    glob = {k[2:]: sc(v) for k, v in hdr.items() if k.startswith("g.")}
    pins = [(int(d["pins_j"][i]), d["pins_xyz"][i], (int(d["pins_c"][i][0]), float(d["pins_c"][i][1])) if d["pins_hasc"][i] else None) for i in range(int(sc(d["n_pins"])))]
    drag = None
    if sc(d["has_drag"]):
        drag = (int(sc(d["drag_j"])), d["drag_xyz"], d["drag_grab"] if sc(d["has_grab"]) else None)
    kw = {}
    kw["pin_rot"] = [int(x) for x in d["pin_rot"]]
    if len(d["prw_j"]): kw["pin_rot_w"] = {int(j): d["prw_W"][i] for i, j in enumerate(d["prw_j"])}
    kw["frozen"] = [int(x) for x in d["frozen"]]; kw["frozen_root"] = bool(sc(d["frozen_root"])); kw["carry"] = bool(sc(d["carry"]))
    for f in ("tol", "lam0", "stop_rel", "dcost"):
        if sc(d["has_" + f]): kw[f] = float(sc(d[f]))
    if sc(d["has_max_iter"]): kw["max_iter"] = int(sc(d["max_iter_arg"]))
    if sc(d["has_kscale"]): kw["kscale"] = d["kscale"]
    if sc(d["has_bend_k"]): kw["bend_k"] = d["bend_k"]
    kw["root_k"] = float(sc(d["root_k"]))
    if len(d["fc_j"]): kw["frame_carry"] = {int(j): int(d["fc_c"][i]) for i, j in enumerate(d["fc_j"])}
    kw["carry_mode"] = ("rigid", "hang", "room")[int(sc(d["carry_mode"]))]
    kw["arm_roots"] = [int(x) for x in d["arm_roots"]]
    kw["soft_pins"] = [(int(j), d["sp_pt"][i], (int(d["sp_c"][i][0]), float(d["sp_c"][i][1])) if d["sp_hasc"][i] else None, float(d["sp_s"][i])) for i, j in enumerate(d["sp_j"])]
    if len(d["sr_j"]): kw["soft_rot"] = {int(j): (d["sr_W"][i], float(d["sr_s"][i])) for i, j in enumerate(d["sr_j"])}
    kw["no_share"] = bool(sc(d["no_share"])); kw["chest_free"] = bool(sc(d["chest_free"]))
    if sc(d["deadline_given"]) and sc(d["o.deadline_hit"]): kw["budget"] = int(sc(d["o.iters"]))
    return skel, sett, glob, (d["root"], d["rv"], d["ref_rv"], d["ref_W"], d["ref_P"], pins, drag), kw


def ang(Wa, Wb):
    R = np.einsum("nji,njk->nik", Wa, Wb)
    w = np.stack([R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]], -1)
    return np.degrees(np.arctan2(0.5 * np.linalg.norm(w, axis=1), 0.5 * (R[:, 0, 0] + R[:, 1, 1] + R[:, 2, 2] - 1.0)))


def key_of(sid, sett):
    parts = [str(sid)]
    for k in sorted(sett):
        v = sett[k]; parts.append(k + ":" + (np.ascontiguousarray(v).tobytes().hex() if isinstance(v, np.ndarray) else repr(v)))
    return "|".join(parts)


import hashlib
HALL = hashlib.sha1()
RES = {}; ALL = []
for path in FILES:
    recs = read(path); hdr = recs[0][1]; K = float(sc(hdr["K"]))
    skels = {int(sc(d["sid"])): d for k, d in recs if k == 1}; calls = [d for k, d in recs if k == 2]
    pool = {}; geo = {}; rows = []; errs = {}; bufs = []; nbit2 = 0; nfresh = 0; nfresh_bad = 0; t = []
    for qi, d in enumerate(calls):
        if "unsupported" in d: errs["recorded unsupported"] = errs.get("recorded unsupported", 0) + 1; bufs.append(None); continue
        sid = int(sc(d["sid"])); skel, sett, glob, a, kw = build_args(skels[sid], d, hdr)
        key = key_of(sid, sett)
        try:
            if key not in pool: pool[key] = PN.NativePuppetSolver(skel, sett, glob); geo[key] = (d["off"].copy(), d["rest_len"].copy())
            sv = pool[key]
            if not (np.array_equal(geo[key][0], d["off"]) and np.array_equal(geo[key][1], d["rest_len"])): sv.set_geometry(d["off"], d["rest_len"]); geo[key] = (d["off"].copy(), d["rest_len"].copy())
            t0 = time.perf_counter(); r = sv.solve(*a, **kw); t.append(time.perf_counter() - t0)
        except Exception as e:
            m = type(e).__name__ + ": " + str(e)[:100]; errs[m] = errs.get(m, 0) + 1; bufs.append(None); continue
        buf, it, rej, nas, capped, dl, cost, lam = r; bufs.append((key, bytes(buf))); HALL.update(bytes(buf)); HALL.update(repr((it, rej, nas, capped, dl, cost, lam)).encode())
        if qi % 5 == 0:   # fresh object: same bits?
            nfresh += 1
            fr = PN.NativePuppetSolver(skel, sett, glob).solve(*a, **kw)
            if bytes(fr[0]) != bytes(buf) or fr[1] != it: nfresh_bad += 1
        N = d["rv"].shape[0]; x = np.frombuffer(buf, np.float64)
        root = x[:3]; rv = x[3:3 + 3 * N].reshape(N, 3); P = x[3 + 3 * N:3 + 6 * N].reshape(N, 3); W = x[3 + 6 * N:3 + 15 * N].reshape(N, 3, 3)
        dp = np.linalg.norm(P - d["o.P"], axis=1) / K * 1e3; da = ang(W, d["o.W"])
        row = dict(i=qi, pos_mm=float(dp.max()), rot_deg=float(da.max()), rv=float(np.abs(rv - d["o.rv"]).max()), root_mm=float(np.linalg.norm(root - d["o.root"]) / K * 1e3),
                   it_py=int(sc(d["o.iters"])), it_nat=int(it), cut_py=bool(sc(d["o.deadline_hit"])), cut_nat=bool(dl), cost_py=float(sc(d["o.cost"])) if "o.cost" in d else None, cost_nat=float(cost),
                   moved_mm=float(np.linalg.norm(d["o.P"] - d["ref_P"], axis=1).max() / K * 1e3), N=N)
        rows.append(row)
    # pass 2: same objects, same calls, bit identical?
    for qi, d in enumerate(calls):
        if bufs[qi] is None: continue
        sid = int(sc(d["sid"])); skel, sett, glob, a, kw = build_args(skels[sid], d, hdr); key = bufs[qi][0]; sv = pool[key]
        if not (np.array_equal(geo[key][0], d["off"]) and np.array_equal(geo[key][1], d["rest_len"])): sv.set_geometry(d["off"], d["rest_len"]); geo[key] = (d["off"].copy(), d["rest_len"].copy())
        if bytes(sv.solve(*a, **kw)[0]) != bufs[qi][1]: nbit2 += 1
    P_ = np.array([r["pos_mm"] for r in rows]); A_ = np.array([r["rot_deg"] for r in rows])
    itd = [r for r in rows if r["it_py"] != r["it_nat"]]
    name = os.path.relpath(path, os.environ["NS_WORK"]).replace("\\", "/")
    RES[name] = dict(calls=len(calls), compared=len(rows), errors=errs, max_pos_mm=float(P_.max()), p99_pos_mm=float(np.percentile(P_, 99)), max_rot_deg=float(A_.max()), max_rv=max(r["rv"] for r in rows), max_root_mm=max(r["root_mm"] for r in rows),
                     over_0p01=int(np.sum((P_ > 0.01) | (A_ > 0.01))), iter_differs=len(itd), iter_differs_max_pos_mm=max([r["pos_mm"] for r in itd], default=0.0),
                     iter_pattern=sorted({(r["it_py"], r["it_nat"]) for r in itd})[:12], cut_replayed=int(sum(r["cut_py"] for r in rows)), cut_flag_mismatch=int(sum(r["cut_py"] != r["cut_nat"] for r in rows)),
                     pass2_not_bit_identical=nbit2, fresh_checked=nfresh, fresh_not_bit_identical=nfresh_bad, objects=len(pool), median_call_us=float(np.median(t) * 1e6))
    print(name, json.dumps(RES[name]), flush=True)
    ALL += rows
P_ = np.array([r["pos_mm"] for r in ALL]); A_ = np.array([r["rot_deg"] for r in ALL])
tot = dict(compared=len(ALL), calls=sum(v["calls"] for v in RES.values()), errors=sum(sum(v["errors"].values()) for v in RES.values()), max_pos_mm=float(P_.max()), max_rot_deg=float(A_.max()), over_0p01=int(np.sum((P_ > 0.01) | (A_ > 0.01))),
           iter_differs=sum(v["iter_differs"] for v in RES.values()), pass2_not_bit_identical=sum(v["pass2_not_bit_identical"] for v in RES.values()), fresh_not_bit_identical=sum(v["fresh_not_bit_identical"] for v in RES.values()),
           fresh_checked=sum(v["fresh_checked"] for v in RES.values()), cut_replayed=sum(v["cut_replayed"] for v in RES.values()), cut_flag_mismatch=sum(v["cut_flag_mismatch"] for v in RES.values()), build=PN.BUILD, all_results_sha1=HALL.hexdigest())
print("TOTAL", json.dumps(tot), flush=True)
json.dump(dict(files=RES, total=tot), open(OUT, "w"), indent=1)
