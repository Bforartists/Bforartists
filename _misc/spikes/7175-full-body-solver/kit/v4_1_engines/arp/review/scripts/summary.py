"""summary of the review runs (system python): static drags (v3, v41, v41a, v41n), keyed drags (v3, v41). Writes out/SUMMARY.json and prints the tables used in REVIEW.md"""
import json, os, glob
import numpy as np
OUT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1_engines/arp/review/out")
GR = ["clean", "loc", "body", "animator", "flip", "tiny"]
CASES = ["euler_fk", "euler_fk_lin", "euler_fk_const", "euler_ik", "quat", "quat_lin", "axis", "axis_lin", "partial", "combo", "nla"]
LEGP = {"hand": None}


def load(fn):
    return json.load(open(fn))["rows"] if os.path.exists(fn) else []


S = {}
for g in GR:
    for v in ("v3", "v41", "v41a", "v41n"):
        for r in load(os.path.join(OUT, "drag_%s_%s_%s.json" % (g, v, g))):
            S.setdefault((g, r.get("start"), r.get("drag"), r.get("size_mm")), {})[v] = r
K = {}
for c in CASES:
    for v in ("v3", "v41"):
        for r in load(os.path.join(OUT, "keyed_k_%s_%s.json" % (v, c))):
            K.setdefault((c, r.get("drag"), r.get("size_mm"), r.get("frame")), {})[v] = r


def other_poles(r):
    """largest world move of the poles of limbs that are not dragged (a hand drag moves its own arm pole on purpose)"""
    d = r.get("drag"); pm = r.get("poles_world_move_mm") or {}
    own = {"hand": ["c_arms_pole.r"], "foot": ["c_leg_pole.l"], "hips": list(pm), "chest": list(pm), "touch": []}.get(d, [])
    vals = [v for k, v in pm.items() if k not in own]
    return max(vals) if vals else 0.0


rows = []; worse = []; clean_dj = []
for k, V in S.items():
    a = V.get("v3", {}); b = V.get("v41", {}); n = V.get("v41n", {}); aa = V.get("v41a", {})
    if "error" in a or "error" in b or not b: continue
    dj = float(np.linalg.norm(np.array(a["final_P"]) - np.array(b["final_P"]), axis=1).max() * 1e3) if a.get("final_P") and b.get("final_P") else None
    dja = float(np.linalg.norm(np.array(aa["final_P"]) - np.array(b["final_P"]), axis=1).max() * 1e3) if aa.get("final_P") and b.get("final_P") else None
    row = dict(group=k[0], start=k[1], drag=k[2], size_mm=k[3],
               miss=(a.get("miss_mm"), b.get("miss_mm")), pinned=(a.get("pinned_moved_mm"), b.get("pinned_moved_mm")), mesh=(a.get("mesh_mm"), b.get("mesh_mm")),
               puppet_miss=b.get("puppet_miss_mm"), loc_lost=(max((a.get("written_loc_change_mm") or {}).values() or [0]), max((b.get("written_loc_change_mm") or {}).values() or [0])),
               body_turn_lost=(a.get("body_turn_change_deg"), b.get("body_turn_change_deg")), other_poles=(other_poles(a), other_poles(b)),
               unwritten_changed=(len(a.get("unwritten_changed", [])), len(b.get("unwritten_changed", []))), clamp=b.get("clamp_deg"), clamp_joint=b.get("clamp_joint"),
               reach_gap_max=max((b.get("reach_gap_mm_at_press") or {"x": 0}).values()), reach_gaps=b.get("reach_gap_mm_at_press"),
               nolimits=(n.get("miss_mm"), n.get("pinned_moved_mm")), final_joints_v3_vs_v41_mm=dj, final_joints_asbone_vs_read_mm=dja)
    rows.append(row)
    if k[0] in ("clean",) and dj is not None: clean_dj.append((dj, k))
    for what, i in (("miss", "miss_mm"), ("pinned", "pinned_moved_mm")):
        if a.get(i) is not None and b.get(i) is not None and b[i] > a[i] + 0.5: worse.append(dict(kind="static", key=k, what=what, v3=a[i], v41=b[i]))
krows = []
for k, V in K.items():
    a = V.get("v3", {}); b = V.get("v41", {})
    if "error" in a or "error" in b or not b: continue
    krows.append(dict(case=k[0], drag=k[1], size_mm=k[2], frame=k[3], tool_vs_ref=(a.get("tool_vs_ref_mm"), b.get("tool_vs_ref_mm")), keyonly=b.get("keyonly_vs_before_mm"),
                      step_mesh_before=b["step_before"]["mesh_mm"], step_mesh_after=(a["step_after"]["mesh_mm"], b["step_after"]["mesh_mm"]),
                      step_turn_before=b["step_before"]["turn_deg"], step_turn_after=(a["step_after"]["turn_deg"], b["step_after"]["turn_deg"]),
                      keyed_controls=(a.get("n_keyed_controls"), b.get("n_keyed_controls")), keys=(a.get("keys_before"), a.get("keys_after"), b.get("keys_after")),
                      miss=(a.get("miss_mm"), b.get("miss_mm")), pinned=(a.get("pinned_moved_mm"), b.get("pinned_moved_mm")), clamp=b.get("clamp_deg"), mesh_at_frame=(a.get("mesh_mm"), b.get("mesh_mm")),
                      rep_jumps=(len(a.get("rep_jumps", [])), len(b.get("rep_jumps", [])))))
    for what, i in (("miss", "miss_mm"), ("pinned", "pinned_moved_mm")):
        if a.get(i) is not None and b.get(i) is not None and b[i] > a[i] + 0.5: worse.append(dict(kind="keyed", key=k, what=what, v3=a[i], v41=b[i]))
json.dump(dict(static=rows, keyed=krows, worse=worse, clean_max_joint_diff_mm=max(clean_dj)[0] if clean_dj else None), open(os.path.join(OUT, "SUMMARY.json"), "w"), indent=1, default=str)

f2 = lambda x: "-" if x is None else ("%.2f" % x)
print("clean starts: largest final joint difference v3 vs v4.1: %.3f mm (%s)" % max(clean_dj))
print("asbone vs read map (v4.1): largest final joint difference %.4f mm" % max(r["final_joints_asbone_vs_read_mm"] or 0 for r in rows))
print("\nWORSE by > 0.5 mm in v4.1:")
for w in worse: print("  ", w)
print("\nSTATIC")
for r in rows:
    print("%-9s %-22s %-5s %5s | miss %7s %7s pup %7s nolim %7s | pin %6s %6s nolim %6s | loc lost %6s %6s | body lost %6s %6s | other poles %6s %6s | unw %s | clamp %5s %-8s gap %6s" % (
        r["group"], r["start"], r["drag"], "" if r["size_mm"] is None else r["size_mm"], f2(r["miss"][0]), f2(r["miss"][1]), f2(r["puppet_miss"]), f2(r["nolimits"][0]), f2(r["pinned"][0]), f2(r["pinned"][1]),
        f2(r["nolimits"][1]), f2(r["loc_lost"][0]), f2(r["loc_lost"][1]), f2(r["body_turn_lost"][0]), f2(r["body_turn_lost"][1]), f2(r["other_poles"][0]), f2(r["other_poles"][1]),
        r["unwritten_changed"], f2(r["clamp"]), r["clamp_joint"], f2(r["reach_gap_max"])))
print("\nKEYED")
for r in krows:
    print("%-14s %-5s %5s f%2d | tool-ref %9s %7s | keyonly %6s | step mesh %6.1f -> %7s %7s | step turn %5.1f -> %6s %6s | keyed ctl %s keys %s | miss %6s %6s pin %6s %6s clamp %5s" % (
        r["case"], r["drag"], "-" if r["size_mm"] is None else r["size_mm"], r["frame"], f2(r["tool_vs_ref"][0]), f2(r["tool_vs_ref"][1]), f2(r["keyonly"]), r["step_mesh_before"],
        f2(r["step_mesh_after"][0]), f2(r["step_mesh_after"][1]), r["step_turn_before"], f2(r["step_turn_after"][0]), f2(r["step_turn_after"][1]), r["keyed_controls"], r["keys"],
        f2(r["miss"][0]), f2(r["miss"][1]), f2(r["pinned"][0]), f2(r["pinned"][1]), f2(r["clamp"])))
