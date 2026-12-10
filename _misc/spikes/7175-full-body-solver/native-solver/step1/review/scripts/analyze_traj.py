# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 continuity / determinism analysis of the recorded trajectories (traj_<tag>.npz from rvs_session.py).
Per run (every Drag: press, moves, settle / polish ticks, release):
  move frames:  dm = largest joint displacement since the frame before (mm), ts = mouse step (mm). excess = dm - ts ("not explained by the mouse").
                pop_guard = dm > max(60, 12 ts) (the window's own flip guard rule), pop10 = excess > 10 mm, pop25 = excess > 25 mm
  still frames: settle / polish ticks (mouse still): dm is all "not explained by the mouse" (catch-up of a pending pose or the polish)
  release:      largest joint jump from the last shown pose to the released pose (what gets written / keyed)
Pairs of runs: same pose hash? per aligned Drag: largest joint difference of the released pose and of the last moved pose.
usage: python analyze_traj.py <out.json> <runs dir> <tag> [<tag> ...]   then pairs as  a:b"""
import sys, os, json
import numpy as np

OUT = sys.argv[1]; RUNS = sys.argv[2]; ARGS = sys.argv[3:]
tags = [a for a in ARGS if ":" not in a]; pairs = [a.split(":") for a in ARGS if ":" in a]


def load(tag):
    z = np.load(os.path.join(RUNS, tag, "traj_%s.npz" % tag), allow_pickle=False); meta = json.loads(str(z["meta"]))
    for i, m in enumerate(meta): m["P"] = z["P%d" % i]; m["T"] = z["T%d" % i]
    return meta


def pct(a, p): return float(np.percentile(a, p)) if len(a) else None


def run_stats(meta):
    mv_ex = []; mv_dm = []; pops_g = 0; pop10 = 0; pop25 = 0; still = []; still_big = 0; rel = []; first = []; n_move = 0; worst = []
    by_src = {}
    for si, s in enumerate(meta):
        P = s["P"] / s["K"] * 1e3; T = s["T"] * 1e3; kind = s["kind"]; src = s["src"]
        b = by_src.setdefault(src, dict(drags=0, moves=0, pops_guard=0, pop10=0, still_frames=0, still_max=0.0, rel=[]))
        b["drags"] += 1
        lastT = None; last_shown = 0
        for k in range(1, len(kind)):
            dm = float(np.linalg.norm(P[k] - P[k - 1], axis=1).max())
            if kind[k] == "move":
                n_move += 1; b["moves"] += 1
                if lastT is None: first.append(dm)
                else:
                    ts = float(np.linalg.norm(T[k] - lastT)); ex = dm - ts; mv_ex.append(ex); mv_dm.append(dm)
                    g = dm > max(60.0, 12.0 * ts)
                    if g: pops_g += 1; b["pops_guard"] += 1
                    if ex > 10: pop10 += 1; b["pop10"] += 1; worst.append((round(ex, 1), round(dm, 1), round(ts, 1), si, k, src))
                    if ex > 25: pop25 += 1
                lastT = T[k]; last_shown = k
            elif kind[k] in ("settle", "polish"):
                still.append(dm); b["still_frames"] += 1; b["still_max"] = max(b["still_max"], dm); last_shown = k
                if dm > 5: still_big += 1
            elif kind[k] == "release":
                r = float(np.linalg.norm(P[k] - P[last_shown], axis=1).max()); rel.append(r); b["rel"].append(r)
    for b in by_src.values(): r = b.pop("rel"); b["release_max"] = max(r) if r else None; b["release_p95"] = pct(r, 95)
    worst.sort(reverse=True)
    return dict(drags=len(meta), moves=n_move, move_excess_p50=pct(mv_ex, 50), move_excess_p99=pct(mv_ex, 99), move_excess_max=max(mv_ex) if mv_ex else None, move_dm_max=max(mv_dm) if mv_dm else None,
                pops_guard_rule=pops_g, pops_excess_over_10mm=pop10, pops_excess_over_25mm=pop25, first_move_dm_p95=pct(first, 95), first_move_dm_max=max(first) if first else None,
                still_frames=len(still), still_dm_p95=pct(still, 95), still_dm_max=max(still) if still else None, still_frames_over_5mm=still_big,
                releases=len(rel), release_jump_p50=pct(rel, 50), release_jump_p95=pct(rel, 95), release_jump_max=max(rel) if rel else None, releases_over_1mm=int(sum(r > 1 for r in rel)), releases_over_5mm=int(sum(r > 5 for r in rel)),
                worst_pops=worst[:8], by_source=by_src)


def pair_stats(ma, mb):
    out = dict(drags_a=len(ma), drags_b=len(mb))
    same_struct = len(ma) == len(mb) and all(a["src"] == b["src"] and a["jd"] == b["jd"] for a, b in zip(ma, mb))
    out["same_drag_sequence"] = same_struct
    if not same_struct: return out
    bit = 0; rel_d = []; lastmove_d = []; ev_same = 0; first_diff = None
    for i, (a, b) in enumerate(zip(ma, mb)):
        if a["P"].shape == b["P"].shape and np.array_equal(a["P"], b["P"]): bit += 1
        elif first_diff is None: first_diff = (i, a["src"])
        if a["kind"] == b["kind"]: ev_same += 1
        Pa = a["P"] / a["K"] * 1e3; Pb = b["P"] / b["K"] * 1e3
        if "release" in a["kind"] and "release" in b["kind"]:
            rel_d.append(float(np.linalg.norm(Pa[a["kind"].index("release")] - Pb[b["kind"].index("release")], axis=1).max()))
        ma_ = [k for k, x in enumerate(a["kind"]) if x == "move"]; mb_ = [k for k, x in enumerate(b["kind"]) if x == "move"]
        if ma_ and mb_ and len(ma_) == len(mb_):
            lastmove_d.append(float(np.linalg.norm(Pa[ma_[-1]] - Pb[mb_[-1]], axis=1).max()))
    # per drag: worst jump not explained by the mouse (move frames after the first: dm - mouse step; settle / polish: dm) and the release jump, a vs b
    def worst_un(s):
        P = s["P"] / s["K"] * 1e3; T = s["T"] * 1e3; kind = s["kind"]; lastT = None; w = 0.0; wts = 0.0; last_shown = 0; rj = None
        for k in range(1, len(kind)):
            dm = float(np.linalg.norm(P[k] - P[k - 1], axis=1).max())
            if kind[k] == "move":
                if lastT is not None:
                    ts = float(np.linalg.norm(T[k] - lastT))
                    if dm - ts > w: w = dm - ts; wts = ts
                lastT = T[k]; last_shown = k
            elif kind[k] in ("settle", "polish"):
                if dm > w: w = dm; wts = 0.0
                last_shown = k
            elif kind[k] == "release": rj = float(np.linalg.norm(P[k] - P[last_shown], axis=1).max())
        return w, rj, wts
    a_worse = []; b_worse = []; rel_a_worse = []; rel_b_worse = []
    for i, (a, b) in enumerate(zip(ma, mb)):
        wa, ra, ta = worst_un(a); wb, rb, tb = worst_un(b)
        if wa - wb > 20: a_worse.append((i, a["src"], round(wa, 1), round(wb, 1), round(ta, 1)))
        if wb - wa > 20: b_worse.append((i, a["src"], round(wa, 1), round(wb, 1), round(tb, 1)))
        if ra is not None and rb is not None:
            if ra - rb > 5: rel_a_worse.append((i, round(ra, 1), round(rb, 1)))
            if rb - ra > 5: rel_b_worse.append((i, round(ra, 1), round(rb, 1)))
    out.update(b_worse_on_mouse_steps_under_50mm=[x for x in b_worse if x[4] < 50], a_worse_on_mouse_steps_under_50mm=[x for x in a_worse if x[4] < 50])
    out.update(drags_where_a_jumps_20mm_more=len(a_worse), drags_where_b_jumps_20mm_more=len(b_worse), examples_a_worse=sorted(a_worse, key=lambda x: x[3] - x[2])[:6], examples_b_worse=sorted(b_worse, key=lambda x: x[2] - x[3])[:6],
               releases_where_a_jumps_5mm_more=len(rel_a_worse), releases_where_b_jumps_5mm_more=len(rel_b_worse), rel_examples_a_worse=sorted(rel_a_worse, key=lambda x: x[2] - x[1])[:6], rel_examples_b_worse=sorted(rel_b_worse, key=lambda x: x[1] - x[2])[:6])
    out.update(drags_bit_identical=bit, drags_same_event_kinds=ev_same, first_non_identical=first_diff, released=len(rel_d), released_diff_p50=pct(rel_d, 50), released_diff_p95=pct(rel_d, 95), released_diff_max=max(rel_d) if rel_d else None,
               released_over_1mm=int(sum(x > 1 for x in rel_d)), released_over_10mm=int(sum(x > 10 for x in rel_d)), last_move_diff_p95=pct(lastmove_d, 95), last_move_diff_max=max(lastmove_d) if lastmove_d else None)
    return out


RES = dict(runs={}, pairs={}); cache = {}
for t in tags:
    try: cache[t] = load(t); RES["runs"][t] = run_stats(cache[t])
    except Exception as e: RES["runs"][t] = dict(error=repr(e))
    try: RES["runs"][t]["summary"] = json.load(open(os.path.join(RUNS, t, "traj_%s.summary.json" % t)))
    except Exception: pass
for a, b in pairs:
    for t in (a, b):
        if t not in cache: cache[t] = load(t)
    RES["pairs"]["%s : %s" % (a, b)] = pair_stats(cache[a], cache[b])
json.dump(RES, open(OUT, "w"), indent=1, default=str)
for t, r in RES["runs"].items():
    if "error" in r: print(t, r["error"]); continue
    s = r.get("summary", {}); sh = s.get("shim", {})
    print("%-22s drags %4d moves %5d | excess p99 %6.1f max %7.1f | pops guard %3d >10mm %3d >25mm %3d | still p95 %5.1f max %6.1f >5mm %4d | release p95 %5.2f max %6.1f >1mm %3d >5mm %3d | hash %s native %s fb %s bypass %s" % (
        t, r["drags"], r["moves"], r["move_excess_p99"] or 0, r["move_excess_max"] or 0, r["pops_guard_rule"], r["pops_excess_over_10mm"], r["pops_excess_over_25mm"], r["still_dm_p95"] or 0, r["still_dm_max"] or 0, r["still_frames_over_5mm"],
        r["release_jump_p95"] or 0, r["release_jump_max"] or 0, r["releases_over_1mm"], r["releases_over_5mm"], s.get("pose_hash", "?")[:8], sh.get("native_answered"), sh.get("fallbacks"), s.get("bypass")))
for k, v in RES["pairs"].items(): print(k, json.dumps(v))
