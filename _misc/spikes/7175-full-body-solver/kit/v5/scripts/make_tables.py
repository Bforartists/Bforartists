"""Builds the markdown tables of PUPPET_REPORT_V5.md from the result files (no typed numbers). Writes results/_tables.json (name -> markdown) and prints a few facts.
Run after summ1.py, summ_cloud.py, summ_s2.py main, summ_e.py, summ_extra.py, cmp_kits.py v4_1 v5 / v3 v5 / final puppet / v5 final."""
import json, glob, os
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/"); R = W + "results/"
def J(p): return json.load(open(R + p))
S1 = J("SUMMARY_STAGE1.json"); CL = J("SUMMARY_CLOUDRIG_STAGE1.json"); S2 = J("SUMMARY_STAGE2_main.json"); SE = J("SUMMARY_E.json"); EX = J("SUMMARY_STAGE2_EXTRA.json")
def f(x, n=1):
    if x is None: return "n/a"
    if isinstance(x, str): return x
    if abs(x) < 10 ** (-n) and x != 0: return ("%." + str(n + 2) + "f") % x
    return ("%." + str(n) + "f") % x
def table(head, rows):
    s = "| " + " | ".join(head) + " |\n|" + "|".join(["---"] * len(head)) + "|\n"
    for r in rows: s += "| " + " | ".join(str(c) for c in r) + " |\n"
    return s
T = {}
order = ["S%d" % i for i in range(1, 9)] + ["N%d" % i for i in range(1, 11)]
for kind in ("rigify", "plain"):
    rows = []
    for sn in order:
        o, p = S2[kind][sn]["old"], S2[kind][sn]["puppet"]
        rows.append([sn, "%s / %s" % (f(o["miss_worst"]), f(p["miss_worst"])), "%s / %s" % (f(o["pin_worst"], 2), f(p["pin_worst"], 2)), "%s / %s" % (f(o["free_worst"], 0), f(p["free_worst"], 0)),
                     "%s / %s" % (f(o["free_median"], 0), f(p["free_median"], 0)), "%s / %s" % (f(o["head_worst"], 0), f(p["head_worst"], 0)),
                     "%s / %s" % (f(o["limit_max_fraction"], 2), f(p["limit_max_fraction"], 2)), "%d / %d" % (o["n_at_limit"], p["n_at_limit"]),
                     "%s / %s" % (f(o["ms_step_median"], 0), f(p["ms_step_median"], 0)), "%s / %s" % (f(o["ms_step_worst"], 0), f(p["ms_step_worst"], 0))])
    T["s2_" + kind] = table(["scenario", "target miss, worst (mm)", "pin moved, worst (mm)", "free parts moved, worst (mm)", "free parts, median (mm)", "head moved, worst (mm)", "limit used, max (0..1)", "joints at a limit (count)", "step median (ms)", "step worst (ms)"], rows)
    T["s2_timing_" + kind] = table(["solver", "drags", "step median of medians (ms)", "step worst (ms)", "solver alone, median of medians (ms)", "solver alone, worst (ms)"],
                                  [[s, S2[kind]["_timing"][s]["n_drags"], f(S2[kind]["_timing"][s]["step_median_of_medians"]), f(S2[kind]["_timing"][s]["step_worst"]), f(S2[kind]["_timing"][s]["solve_median_of_medians"]), f(S2[kind]["_timing"][s]["solve_worst"])] for s in ("old", "puppet")])
# lock cases
KINDS = ["none", "PIN_loc", "PIN_rot", "PIN_both", "LOCK_rot", "LOCK_stop", "LOCK_both"]
for kind in ("rigify", "plain"):
    rows = []
    for key, rr in SE[kind].items():
        if key == "along": continue
        cn, sol = key.split("|")
        rows.append([cn, "old" if sol == "old" else "puppet"] + ["%s / %s" % (f(rr[k]["vs_none_mm"], 0), f(rr[k]["vs_PIN_rot_mm"], 0)) for k in KINDS[1:]])
    T["e_" + kind] = table(["case", "solver"] + ["%s: vs none / vs PIN rot (mm)" % k for k in KINDS[1:]], rows)
    al = SE[kind]["along"]
    T["along_" + kind] = table(["solver", "miss, toe joint pinned (mm)", "miss, point on the ankle bone t=1 (mm)", "miss, point t=0.5 (mm)", "hips moved: toe pin / t=1 / t=0.5 (mm)"],
                              [[a["solver"], f(a["toe_joint_pin_miss"]), f(a["along_t1_miss"]), f(a["along_t05_miss"]), "%s / %s / %s" % tuple(f(x, 0) for x in a["hips_move"])] for a in al])
# stage 1
sd = S1["smalldrag_rigify"]
rows = []
for lab in ("touch_0mm", "0.001mm", "0.1mm", "1mm", "normal(>50mm)"):
    rows.append([lab] + ["%s (max %s) / %s (max %s)" % (f(sd[v][lab]["controls_changed_median"], 0), f(sd[v][lab]["controls_changed_max"], 0), f(sd[v][lab]["keys_median"], 0), f(sd[v][lab]["keys_max"], 0)) for v in ("v3", "v4_1", "v5")])
T["smalldrag"] = table(["drag size (hand, hips, foot; rest and posed start; 6 drags each)", "v3: controls changed / keys added, median", "4.1", "v5"], rows)
nc = S1["newcurve"]
T["newcurve"] = table(["interpolation", "v3 / 4.1 / v5: keys added", "frames at or beyond the neighbouring keys changed (mm)", "frames between (mm)"],
                     [[nc["v3"][i]["interp"], "%d / %d / %d" % (nc["v3"][i]["keys_added"], nc["v4_1"][i]["keys_added"], nc["v5"][i]["keys_added"]), "%s / %s / %s" % (f(nc["v3"][i]["mesh_change_at_or_beyond_neighbour_keys_mm"]), f(nc["v4_1"][i]["mesh_change_at_or_beyond_neighbour_keys_mm"]), f(nc["v5"][i]["mesh_change_at_or_beyond_neighbour_keys_mm"])),
                      "%s / %s / %s" % (f(nc["v3"][i]["mesh_change_between_mm"]), f(nc["v4_1"][i]["mesh_change_between_mm"]), f(nc["v5"][i]["mesh_change_between_mm"]))] for i in range(2)])
qk = S1["quatkeys"]; rows = []
for lab, keys in (("Rigify upper arm (arm control)", ("v3", "v4_1", "v5")), ("Rig Creator upper arm", ("rc_v3", "rc_v4_1", "rc_v5")), ("Rig Creator body control `Root_hip`", ("rcbody_v3", "rcbody_v4_1", "rcbody_v5"))):
    if not all(k in qk for k in keys): continue
    for D in ("180", "270", "300", "330", "360", "400", "420"):
        rows.append([lab, D, f(qk[keys[0]]["by_D_frame11"][D]["curve_len"], 3), "%s / %s / %s" % tuple(f(qk[k]["by_D_frame11"][D]["tool_key_len"], 3) for k in keys), "%s / %s / %s" % tuple(f(qk[k]["by_D_frame11"][D]["vs_hand_mm"], 3) for k in keys)])
T["quatkeys"] = table(["control", "keys 0 to D degrees", "curve length at frame 11", "key length the tool wrote: v3 / 4.1 / v5", "mesh off the careful hand key, all frames 1..21 (mm): v3 / 4.1 / v5"], rows)
tk = S1["touchkeys"]; rows = []
for rig in ("rigify", "rigcreator", "mixamo", "arp", "cloudrig"):
    rows.append([rig, tk[rig + "|v4_1 own test (frozen 4.1 rig_tests.py)"], "%s / %s / %s" % tuple("%s (%d of %d rows over 1 mm)" % (f(tk["%s|%s" % (rig, v)]["worst_mesh_mm"]), tk["%s|%s" % (rig, v)]["rows_over_1mm"], tk["%s|%s" % (rig, v)]["n_rows"]) for v in ("v3", "v4_1", "v5"))])
T["touchkeys"] = table(["rig", "the frozen 4.1 test script itself", "touchkeys with the V5 test script: worst mesh change over frames 1..37, v3 / 4.1 / v5"], rows)
rows = []
for m in ("T", "LIKOR"):
    c = CL[m]
    rows.append([m, "hand 0.06 H from rest, IK spine", "%s / %s / %s" % tuple(f(c["regress_" + v]["hand06H_ik_rest"], 2) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "hand 1 mm / 2 mm, IK spine", "%s, %s / %s, %s / %s, %s" % tuple(f(c["regress_" + v][k], 3) for v in ("v3", "v4_1", "v5") for k in ("hand1mm_ik_rest", "hand2mm_ik_rest"))])
    rows.append([m, "worst miss, 192 drags", "%s / %s / %s" % tuple(f(c["regress_" + v]["worst_miss"]) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "worst hand miss, IK-spine starts", "%s / %s / %s" % tuple(f(c["regress_" + v]["worst_hand_over_IK_spine_starts"]) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "drags with miss over 20 mm (of 192)", "%s / %s / %s" % tuple(f(c["regress_" + v]["n_miss_over_20"], 0) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "same drag in 1/2/5/10/20/40 moves (ik_rest, hand 0.06 H)", " ; ".join("%s" % "/".join(f(c["moves_ik_rest"][v][n], 2) for n in ("1", "2", "5", "10", "20", "40")) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "chest turn after the spine is switched to FK (5 starts, worst)", "%s / %s / %s deg" % tuple(f(max(c["hidden_chest_turn_deg"][v].values())) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "chest, neck, head, shoulder points after that switch (worst)", "%s / %s / %s" % tuple(f(max(c["hidden_points_mm"][v].values())) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "keyed animation (anim): worst miss; frames outside the neighbouring keys", " ; ".join("%s, %s" % (f(c["anim"][v]["worst_miss"]), f(c["anim"][v]["worst_outside_keys"])) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "keyed switch (switch): worst miss; frames outside the neighbouring keys", " ; ".join("%s, %s" % (f(c["switch"][v]["worst_miss"]), f(c["switch"][v]["worst_outside_keys"])) for v in ("v3", "v4_1", "v5"))])
    rows.append([m, "keys past 180 deg (k180): worst miss; largest turn between frames (deg)", " ; ".join("%s, %s" % (f(c["k180"][v]["worst_miss"]), f(c["k180"][v]["worst_step_after_deg"])) for v in ("v3", "v4_1", "v5"))])
T["cloud"] = table(["map", "case", "v3 / 4.1 / v5 (mm unless stated)"], rows)
# kit compare
def kc(K, a, b):
    rows = []
    for t, x in K.items():
        if isinstance(x, str): rows.append([t, x, "", ""]); continue
        rows.append([t, x["leaves"], x["differing"], "; ".join("%s %s to %s" % (k.split("/")[-2] + "/" + k.split("/")[-1] if "/" in k else k, u, v) for k, u, v in x["top"][:2])])
    return table(["test", "numbers compared", "numbers that differ", "largest differences"], rows)
T["kit_41_v5"] = kc(J("KIT_COMPARE_v4_1_v5.json"), "4.1", "v5")
if os.path.exists(R + "KIT_COMPARE_final_puppet.json"): T["kit_final_puppet"] = kc(J("KIT_COMPARE_final_puppet.json"), "final", "puppet")
if os.path.exists(R + "KIT_COMPARE_v5_final.json"): T["kit_s1_final"] = kc(J("KIT_COMPARE_v5_final.json"), "stage1", "final")
fr = S1["f_root"]
T["f_root"] = table(["variant", "start", "drag (mm)", "rig joints moved (mm)", "hand miss (mm)", "root rotation changed (deg)"],
                   [[k, r["start"], f(r["size_mm"], 0), f(r["rig_joints_moved_max_mm"]), f(r["hand_miss_mm"], 2), f(r["root_rot_change_deg"], 2)] for k in ("v3_A", "v4_1_A", "v4_1_B", "v5_C") for r in fr[k]])
sp = EX["rigify"]["spring_sensitivity"]; rows = []
for sn in ("S1", "S3", "S5", "S6", "N10"):
    for kind in ("rigify", "plain"):
        spk = EX[kind]["spring_sensitivity"][sn]
        rows.append([sn, kind] + ["miss %s, over 10 mm: %d, free %s, head %s" % (f(spk[t]["miss_worst"]), spk[t]["n_over10"], f(spk[t]["free_worst"], 0), f(spk[t]["head_worst"], 0)) for t in ("sp03", "main", "sp3")])
T["spring"] = table(["scenario", "rig", "spring 0.3", "spring 1 (default)", "spring 3"], rows)
rows = []
for kind in ("rigify", "plain"):
    for k in ("N10_hips_down_300", "S6_T1", "S6_T2", "N5_kick"):
        for sol in ("old", "puppet"):
            d = EX[kind][k + "_" + sol]; rows.append([kind, k.replace("_", " "), sol] + [f(d.get(x), 0) if d.get(x) is not None else "-" for x in ("hips", "chest", "head", "right_hand_tip", "foot_L", "foot_R", "body")] + [f(d["miss"])])
T["floating"] = table(["rig", "case", "solver", "hips (mm)", "chest (mm)", "head (mm)", "right hand tip (mm)", "left foot (mm)", "right foot (mm)", "body position (mm)", "target miss (mm)"], rows)
ck = S1["check"]; rows = []
for k, lab in (("cloudT_v4_1", "CloudRig map T, 4.1 check"), ("cloudT_v5", "CloudRig map T, stage 1 check (before the state-sweep dedupe)"), ("finalT", "CloudRig map T, final code check"), ("cloudLIKOR_v4_1", "CloudRig map LIKOR, 4.1 check"), ("cloudLIKOR_v5", "CloudRig map LIKOR, stage 1 check"), ("finalLIKOR", "CloudRig map LIKOR, final code check")):
    c = ck[k]; rows.append([lab, c["problems"], "; ".join(w.split(" is overridden")[0].replace("control ", "") for w in (c["warnings"] or [])) or "none", ", ".join(c["states_with_overrides"]) or "none (not tested)" if (k.endswith("v5") or k.startswith("final")) else "not tested", len(c["notes_shared"])])
T["check"] = table(["check run", "problems listed", "controls overridden in the stored state", "switch states with an overridden control", "shared-control notes instead of a problem"], rows)
json.dump(T, open(R + "_tables.json", "w"), indent=1)
for k in T: print("==", k, len(T[k]))
