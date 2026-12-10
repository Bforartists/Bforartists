"""V51: markdown tables for FIX_REPORT_V5_1.md from the result files. usage: tables.py <before dir> <after dir> [speed before dir] [speed after dir]"""
import json, sys, os, numpy as np
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1/out/")
B, A = sys.argv[1], sys.argv[2]
SB = sys.argv[3] if len(sys.argv) > 3 else B; SA = sys.argv[4] if len(sys.argv) > 4 else A
def ld(t, r, n):
    try: return json.load(open(O + f"{t}/rvp_{r}_{n}.json"))
    except Exception: return None
def row(*c): print("| " + " | ".join(str(x) for x in c) + " |")
def hdr(*c): row(*c); row(*["---"] * len(c))
print("### F1 out-and-back, mouse back at the press point, before release: mesh off the press pose (mm), puppet | old")
hdr("case", "plain v5", "plain v5.1", "Rigify v5", "Rigify v5.1", "old plain v5 / v5.1", "old Rigify v5 / v5.1")
H = {(t, r): ld(t, r, "harm") for t in (B, A) for r in ("plain", "rigify")}
if all(H.values()):
    n = len(H[(B, "plain")]["harm"]["putback"])
    for i in range(n):
        g = lambda t, r: H[(t, r)]["harm"]["putback"][i]
        r0 = g(B, "plain"); 
        if r0["solver"] != "puppet": continue
        o = lambda t, r: H[(t, r)]["harm"]["putback"][i + 3]
        row("%s start, %s, pinned %s" % (r0["start"], r0["dragged"], r0["parts"] or "nothing"), "%.2f" % g(B, "plain")["out_back_before_release_mm"], "%.2f" % g(A, "plain")["out_back_before_release_mm"], "%.2f" % g(B, "rigify")["out_back_before_release_mm"], "%.2f" % g(A, "rigify")["out_back_before_release_mm"],
            "%.2f / %.2f" % (o(B, "plain")["out_back_before_release_mm"], o(A, "plain")["out_back_before_release_mm"]), "%.2f / %.2f" % (o(B, "rigify")["out_back_before_release_mm"], o(A, "rigify")["out_back_before_release_mm"]))
print("\n### F1 released 20 mm from the start: pose against the same 20 mm drag done directly (mm)")
hdr("case", "plain v5", "plain v5.1", "Rigify v5", "Rigify v5.1")
if all(H.values()):
    for i in range(len(H[(B, "plain")]["harm"]["putback"])):
        r0 = H[(B, "plain")]["harm"]["putback"][i]
        if r0["solver"] != "puppet": continue
        row("%s start, %s, pinned %s" % (r0["start"], r0["dragged"], r0["parts"] or "nothing"), *["%.2f" % H[(t, r)]["harm"]["putback"][i]["out_near_vs_direct_mm"] for r in ("plain", "rigify") for t in (B, A)])
print("\n### F1 slow paths: joints off at the start point after the path (mm); 480 / 720 / 400 moves")
hdr("rig", "pins", "path", "v5 puppet", "v5.1 puppet", "v5 old", "v5.1 old")
for rig in ("plain", "rigify"):
    b = ld(B, rig, "smooth"); a = ld(A, rig, "smooth")
    if not (a and b): continue
    for rb, ra in zip(b["smooth"], a["smooth"]):
        if rb["solver"] != "puppet": continue
        ob = [x for x in b["smooth"] if x["solver"] == "old" and x["pins"] == rb["pins"] and x["path"] == rb["path"]][0]; oa = [x for x in a["smooth"] if x["solver"] == "old" and x["pins"] == rb["pins"] and x["path"] == rb["path"]][0]
        row(rig, rb["pins"], rb["path"], "%.2f" % rb["return_drift_joints_mm"], "%.2f" % ra["return_drift_joints_mm"], "%.2f" % ob["return_drift_joints_mm"], "%.2f" % oa["return_drift_joints_mm"])
print("\n### F1 one drag split into 1/2/5/10/20/40/100/200 moves: worst difference between any two splits, mesh mm (puppet)")
hdr("case", "plain v5", "plain v5.1", "Rigify v5", "Rigify v5.1")
S = {(t, r): ld(t, r, "split") for t in (B, A) for r in ("plain", "rigify")}
if all(S.values()):
    for i, r0 in enumerate(S[(B, "plain")]["split"]):
        if r0["solver"] != "puppet": continue
        row(r0["case"], *["%.2f" % S[(t, r)]["split"][i]["worst_pair_mm"] for r in ("plain", "rigify") for t in (B, A)])
for nm, tag in (("slow paths of the review (480 / 720 / 400 moves)", "smooth"), ("the same paths with twice the moves (smaller steps; the past reach path then has 2.4 mm steps)", "smooth2")):
    print("\n### F3 pops, puppet, %s; mouse step in mm; largest one-move change of any joint that is not dragged (mm, x mouse step) and largest joint turn in one move (deg)" % nm)
    hdr("rig", "pins", "path", "mouse step", "v5 jump", "v5.1 jump", "v5 deg", "v5.1 deg")
    for rig in ("plain", "rigify"):
        b = ld(B, rig, tag); a = ld(A, rig, tag)
        if not (a and b): continue
        for rb, ra in zip(b["smooth"], a["smooth"]):
            if rb["solver"] != "puppet": continue
            row(rig, rb["pins"], rb["path"], "%.2f" % ra["mouse_step_mm"], "%.1f mm (%.1fx)" % (rb["max_jump_mm"], rb["max_jump_mm"] / rb["mouse_step_mm"]), "%.1f mm (%.1fx)" % (ra["max_jump_mm"], ra["max_jump_mm"] / ra["mouse_step_mm"]), "%.1f" % rb["max_jump_deg"], "%.1f" % ra["max_jump_deg"])
print("\n### F2 during the drag (every move), Rigify: rig after the move's write against the same move settled; joint gap rig vs solver; pins off their place (mm)")
hdr("case", "solver", "v5 mesh lag max", "v5.1 mesh lag max", "v5 joint gap max", "v5.1 joint gap max", "v5 pin err max", "v5.1 pin err max", "v5.1 rounds median/max")
b = ld(B, "rigify", "lag"); a = ld(A, "rigify", "lag")
if a and b:
    for rb, ra in zip(b["lag"], a["lag"]): row(rb["case"], rb["solver"], rb["mesh_lag_mm"]["max"], ra["mesh_lag_mm"]["max"], rb["rig_vs_solver_mm"]["max"], ra["rig_vs_solver_mm"]["max"], rb["pin_err_rig_mm"]["max"], ra["pin_err_rig_mm"]["max"], "%s / %s" % (ra["rounds"]["median"], ra["rounds"]["max"]))
print("\n### F2 plain biped during the drag: rig vs solver joint gap max (mm) v5 / v5.1")
b = ld(B, "plain", "lag"); a = ld(A, "plain", "lag")
if a and b: print(", ".join("%s %s: %s / %s" % (rb["solver"], rb["case"][:12], rb["rig_vs_solver_mm"]["max"], ra["rig_vs_solver_mm"]["max"]) for rb, ra in zip(b["lag"], a["lag"])))
print("\n### F4 pins switched in the middle of a drag (puppet | old), jump at the switch (mm; the mouse moved 15.9 mm) and how far the pinned joint moves afterwards")
hdr("rig", "test", "solver", "v5 jump", "v5.1 jump", "v5 hips move after", "v5.1 hips move after")
for rig in ("plain", "rigify"):
    b = ld(B, rig, "pinpose"); a = ld(A, rig, "pinpose")
    if not (a and b): continue
    for rb, ra in zip(b["pinpose"], a["pinpose"]):
        if rb["test"].startswith("a"): row(rig, rb["test"], rb["solver"], "hips moved %.2f mm, turned %.2f deg" % (rb["hips_moved_mm"], rb["hips_turned_deg"]), "hips moved %.2f mm, turned %.2f deg" % (ra["hips_moved_mm"], ra["hips_turned_deg"]), "", "")
        else: row(rig, rb["test"], rb["solver"], rb["jump_at_switch_mm"], ra["jump_at_switch_mm"], rb["hips_move_after_switch_max_mm"], ra["hips_move_after_switch_max_mm"])
print("\n### F5 rotation-only keys, drag keyed at frame 16 (mm changed at frames 1/11/21/31 and 32..40)")
hdr("rig", "drag", "v5 puppet", "v5.1 puppet", "v5 old", "v5.1 old")
for rig in ("plain", "rigify"):
    b = ld(B, rig, "keyed"); a = ld(A, rig, "keyed")
    if not (a and b): continue
    for rb, ra in zip(b["keyed"], a["keyed"]):
        if rb["variant"] != "rotonly" or rb["solver"] != "puppet" or rb["frame"] != 16: continue
        ob = [x for x in b["keyed"] if x["variant"] == "rotonly" and x["solver"] == "old" and x["dragged"] == rb["dragged"] and x["frame"] == 16][0]; oa = [x for x in a["keyed"] if x["variant"] == "rotonly" and x["solver"] == "old" and x["dragged"] == rb["dragged"] and x["frame"] == 16][0]
        f = lambda r: "%.3f / %.3f / %.3f / %.3f ; %.3f" % (r["at_frame_1"], r["at_frame_11"], r["at_frame_21"], r["at_frame_31"], r["max_frames_32_40"])
        row(rig, rb["dragged"], f(rb), f(ra), f(ob), f(oa))
print("\n### F8 step time per mouse move (move + write + updates), ms median / p95 / worst, run alone (no other process): puppet | old")
hdr("rig", "pins", "path", "v5 puppet", "v5.1 puppet", "v5 old", "v5.1 old")
for rig in ("plain", "rigify"):
    b = ld(SB, rig, "smooth_speed"); a = ld(SA, rig, "smooth_speed")
    if not (a and b): continue
    for rb, ra in zip(b["smooth"], a["smooth"]):
        if rb["solver"] != "puppet": continue
        ob = [x for x in b["smooth"] if x["solver"] == "old" and x["pins"] == rb["pins"] and x["path"] == rb["path"]][0]; oa = [x for x in a["smooth"] if x["solver"] == "old" and x["pins"] == rb["pins"] and x["path"] == rb["path"]][0]
        f = lambda r: "%.1f / %.1f / %.1f" % (r["ms_median"], r["ms_p95"], r["ms_max"])
        row(rig, rb["pins"], rb["path"], f(rb), f(ra), f(ob), f(oa))
print("\n### F9 N10 and friends (nothing pinned): where the free parts go, mm moved after release (dragged joint moved / hand tips / feet / head top)")
hdr("rig", "case", "solver", "v5", "v5.1")
for rig in ("plain", "rigify"):
    b = ld(B, rig, "n10"); a = ld(A, rig, "n10")
    if not (a and b): continue
    for rb, ra in zip(b["n10"], a["n10"]):
        f = lambda r: "drag %.0f miss %.1f | hands %.0f / %.0f | feet %.0f / %.0f | head %.0f" % (r["dragged_moved_mm"], r["miss_mm"], r["moved_mm"]["RightHandTip"], r["moved_mm"]["LeftHandTip"], r["moved_mm"]["RightFoot"], r["moved_mm"]["LeftFoot"], r["moved_mm"]["HeadTop"])
        row(rig, rb["case"], rb["solver"], f(rb), f(ra))
print("\n### F11 units: drag through the scene-unit API, final miss against the target as a share of the character height (and in mm of a 1.75 m character)")
hdr("object scale", "K", "dragged", "solver", "v5 miss", "v5.1 miss", "v5.1 joint positions vs bones (share of height)")
for s in ("0.01", "1", "100"):
    b = ld(B, "plain", "units_" + s); a = ld(A, "plain", "units_" + s)
    if not (a and b): continue
    for rb, ra in zip(b["units"], a["units"]):
        row(s, "%.3g" % ra["K"], ra["dragged"], ra["solver"], "%.4f (%.1f mm)" % (rb["miss_world_rel_height"], rb["miss_mm_at_1p75_height"]), "%.5f (%.2f mm)" % (ra["miss_world_rel_height"], ra["miss_mm_at_1p75_height"]), "%.2g" % ra["joint_world_agree_rel_height"])
print("\n### F13 touch rule and small press at object scale 0.01 / 1 / 100 (puppet, hand): drag of 1e-6 .. 1e-3 of the height: controls kept (1 = written)")
hdr("scale", "fraction of height", "v5 kept", "v5.1 kept", "v5 touch", "v5.1 touch")
for s in ("0.01", "1", "100"):
    b = ld(B, "plain", "scale_" + s); a = ld(A, "plain", "scale_" + s)
    if not (a and b): continue
    for rb, ra in zip(b["scale"], a["scale"]):
        if rb["solver"] != "puppet" or rb["dragged"] != "RightHandTip": continue
        row(s, rb["frac_of_height"], rb["kept"], ra["kept"], rb["touch"], ra["touch"])
