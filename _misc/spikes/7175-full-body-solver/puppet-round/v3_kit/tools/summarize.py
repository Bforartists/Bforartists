"""Prints the comparison tables of PUPPET_REPORT_V3.md from the result files (plain Python). v2 frozen = the tester's v2 result files (v2 steps) or the v2 frozen code run through rig_tests.py (rig-level tests)."""
import json, os, glob
V = "<work>/v3_kit"; V2 = "<work>/v2"
J = lambda p: json.load(open(p))
f1 = lambda x: "-" if x is None else ("%.1f" % x)
f2 = lambda x: "-" if x is None else ("%.2f" % x)
CFG = [("v2 frozen, v2 map", V + "/results/v2frozen"), ("v3 code, v2 map", V + "/results/v3code_v2map"), ("v3 code, v3 map", V + "/results")]


def rj(d, name):
    p = os.path.join(d, name); return J(p) if os.path.exists(p) else None


print("## touch (rig-level, zero-length drag)\n")
print("| start group | n | " + " | ".join(c[0] + ": worst mesh mm" for c in CFG) + " |\n|---|---|---|---|---|")
T = [rj(d, "touch_rig_touch.json") for _, d in CFG]
for g in T[2]["groups"]:
    print("| %s | %d | " % (g, T[2]["groups"][g]["n"]) + " | ".join(f2(t["groups"][g]["worst_mesh_mm"]) if t and g in t["groups"] else "-" for t in T) + " |")
print("| all starts | %s | " % "/".join(str(t["n_starts"]) for t in T) + " | ".join(f2(t["worst_mesh_mm"]) for t in T) + " |")
print("\nworst rig mm, worst control move mm, worst control turn deg, starts where the old absolute write loses over 1 mm, worst old-write mesh loss mm:\n")
for (n, _), t in zip(CFG, T): print("- %s: %s, %s, %s, %d, %s" % (n, f2(t["worst_rig_mm"]), f2(t["worst_control_move_mm"]), f2(t["worst_control_turn_deg"]), t["starts_with_old_write_loss_over_1mm"], f1(t["absolute_rewrite_mesh_mm_max"])))
print("\nStarts above 0.05 mm in v3 (not the unwritten-control group):\n")
for r in T[2]["rows"]:
    if r["worst_mesh_mm"] > 0.05: print("- %s: mesh %.2f mm, control moved %s %.2f mm, clamp loss of the read pose %.1f deg" % (r["start"], r["worst_mesh_mm"], r.get("worst_move_control"), r["worst_control_move_mm"], r["limit_clamp_deg"]))
print("\nPole turned 30 deg: control turn change (deg):", [round(r["worst_control_turn_deg"], 1) for r in T[2]["rows"] if r["start"].startswith("pole_turn")][:6])

print("\n## pinned\n")
P = [rj(d, "pinned_rig_pinned.json") for _, d in CFG]
for role in ("hand", "hips"):
    for sub in ("_within_puppet_limits", "_beyond_puppet_limits", ""):
        print("%s%s: " % (role, sub or " (all)") + "; ".join("%s n=%d pinned first joint max %s mm, dragged miss median %s max %s" % (n.split(",")[0] + "/" + n.split(",")[1], p[role + sub]["n"], f2(p[role + sub]["pinned_first_joint_moved_mm_max"]), f2(p[role]["dragged_miss_mm_median"]) if not sub else "-", f2(p[role + sub]["dragged_miss_mm_max"])) for (n, _), p in zip(CFG, P)))
print("\nPinned and miss, by start group, v3 (max over hand and hips rows):\n")
byg = {}
for r in P[2]["rows"]: byg.setdefault(r["group"], []).append(r)
for g, rs in byg.items(): print("- %s: pinned first joint max %s mm, dragged miss max %s mm, median %s" % (g, f2(max(x["pinned_first_joint_moved_mm_max"] for x in rs)), f2(max(x["dragged_joint_miss_mm"] for x in rs)), f2(sorted(x["dragged_joint_miss_mm"] for x in rs)[len(rs) // 2])))
print("\nRows within limits where pinned moved more than 1 mm (v3):")
for r in P[2]["rows"]:
    if r["limit_clamp_deg"] <= 2.0 and (r["pinned_first_joint_moved_mm_max"] > 1 or r["dragged_joint_miss_mm"] > 5): print("- %s %s: pinned %.1f mm, miss %.1f mm" % (r["start"], r["role"], r["pinned_first_joint_moved_mm_max"], r["dragged_joint_miss_mm"]))

print("\n## memory\n")
M = [rj(d, "memory_rig_memory.json") for _, d in CFG]
labels = [r["edit"] for r in M[2]["rows"]]
print("| edit | " + " | ".join(c[0] + ": used / rig mm" for c in CFG) + " |\n|---|---|---|---|")
for lab in labels:
    cells = []
    for m in M:
        r = [x for x in m["rows"] if x["edit"] == lab]
        cells.append("%s / %s" % (("yes" if r[0]["remembered_pose_used"] else "no"), f2(r[0]["rig_moved_mm"])) if r else "-")
    print("| %s | %s |" % (lab, " | ".join(cells)))

print("\n## keep\n")
K = [rj(d, "keep_rig_keep.json") for _, d in CFG]
print("| case | config | written / changed | pinned limbs frame 11 | frame 5 | frame 16 | all joints 11 / 5 / 16 |\n|---|---|---|---|---|---|---|")
for case in K[2]["cases"]:
    for (n, _), k in zip(CFG, K):
        c = k["cases"].get(case)
        if c: print("| %s | %s | %d / %d | %s | %s | %s | %s / %s / %s |" % (case, n, c["controls_written"], c["controls_changed"], f1(c["frame11_pinned_limb_joints_mm"]), f1(c["frame5_pinned_limb_joints_mm"]), f1(c["frame16_pinned_limb_joints_mm"]), f1(c["frame11_all_joints_mm"]), f1(c["frame5_all_joints_mm"]), f1(c["frame16_all_joints_mm"])))

print("\n## stretch\n")
for (n, _) , d in zip(CFG, CFG):
    s = rj(d[1], "stretch_rig_stretch.json")
    if s and s.get("run"):
        for lab, a in s["animations"].items(): print("- %s, %s: joints max %s mm (frame %d), mesh max %s mm, frames over 1 mm %d of 30, restored diff %s mm" % (n, lab, f1(a["joints_mm_max"]), a["worst_frame"], f1(a["mesh_mm_max"]), a["frames_changed_over_1mm"], f2(a["restored_difference_mm"])))
    else: print("- %s: not run" % n)

print("\n## drift (puppet only, no magnet), mm after 200 cycles\n")
D = [rj(d, "drift_rig_drift.json")["rows"] for _, d in CFG]
print("| start | role | " + " | ".join(c[0] for c in CFG) + " |\n|---|---|---|---|---|")
for k in D[2]:
    print("| %s | %s | %s |" % (D[2][k]["start"], D[2][k]["role"], " | ".join(f1(d[k]["final_mm"]) for d in D)))

print("\n## magnet (v3 code, v3 map)\n")
G = rj(V + "/results", "magnet_rig_magnet.json")["rows"]
print("| start | role | drift with magnet | bit for bit the stored start | solver alone on that leg | back target miss with magnet max / alone |\n|---|---|---|---|---|---|")
for k, v in G.items():
    if k.startswith("exact"): print("| %s | %s | %s | %s | %s | %s / %s |" % (k.split("|")[1], k.split("|")[2], f2(v["drift_with_magnet_mm"]), v["bit_for_bit_the_stored_start"], f1(v["solver_alone_on_last_back_leg_mm"]), f2(v["back_target_miss_with_magnet_mm_max"]), f2(v["back_target_miss_solver_alone_mm"])))
print("\nOff-path returns (hand, 200 cycles) and trail eviction:\n")
for k, v in G.items():
    if k.startswith("offpath"): print("- %s: drift %s mm, target miss max %s mm, pins %s mm" % (k, f1(v["drift_mm"]), f2(v["back_target_miss_mm_max"]), f2(v["pins_mm_max"])))
    if k.startswith("tour"): print("- %s: after 100 returns %s mm, first return off the start %s" % (k, f2(v["after_100_returns_mm"]), v["first_return_off_the_start"]))
print("\nMagnet, v3 code with v2 map, exact returns, drift with magnet / solver alone:", {k.split('|', 1)[1]: (round(v["drift_with_magnet_mm"], 2), round(v["solver_alone_on_last_back_leg_mm"], 1)) for k, v in rj(CFG[1][1], "magnet_rig_magnet.json")["rows"].items() if k.startswith("exact")})

print("\n## drift through the rig (rig-level, crouch:0.4 start)\n")
for (n, _), (_, d) in zip(CFG, CFG):
    r = rj(d, "rigdrift_rig_rigdrift.json")
    if r: print("- %s: " % n + "; ".join("%s %s %.1f mm (re-reads %d)" % (k.split("|")[0], k.split("|")[1], v["drift_mm"], v["rereads"]) for k, v in r["rows"].items()))
