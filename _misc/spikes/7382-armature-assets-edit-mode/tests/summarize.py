# SPDX-License-Identifier: GPL-2.0-or-later
"""Prints the tables of round 4 from results/*.json (plain Python, no Blender). Usage: python summarize.py"""
import json, os, glob
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda n: json.load(open(os.path.join(W, "results", n)))
def have(n): return os.path.exists(os.path.join(W, "results", n))

print("== M1 arm finder (cursor on the limb: found / drops, wrong; shoulder/elbow/wrist median mm; search ms med/max; cache ms)")
for mode, suf in (("final (auto)", ""), ("round 3 (never)", "_never"), ("proxy on every mesh (always)", "_always")):
    for pm in ("persp", "ortho"):
        for s in ("light", "heavy", "female", "male"):
            f = "m1_%s_%s%s.json" % (s, pm, suf)
            if not have(f): continue
            d = R(f); a = d["summary_all"]; o = d["summary_cursor_on_limb"]
            print("%-28s %-5s %-6s all %3d/%3d wrong %2d | on limb %3d/%3d wrong %2d | %5s/%5s/%5s | %5s/%5s ms | cache %6s | proxy %s" % (mode, pm, s, a["found"], a["n"], a["wrong_limb"], o["found"], o["n"], o["wrong_limb"],
                  o["shoulder_med"], o["elbow_med"], o["wrist_med"], o["ms_med"], o["ms_max"], d["cache_ms"], d.get("is_proxy")))
print("\n== M1 sculpt")
for f in ("m1_sculpt_never_r20.json", "m1_sculpt_never.json", "m1_sculpt.json"):
    if not have(f): continue
    d = R(f)
    for k, v in d.items():
        print("%-26s %-40s proxy %-5s cache %6.1f ms found %2d/12 search med %6.1f max %6.1f ms %s" % (f, k[:40], v["is_proxy"], v["cache_ms"], v["found"], v["ms_med"], v["ms_max"], v["proxy_info"] and {a: round(b, 1) for a, b in v["proxy_info"].items() if a in ("verts", "ms", "ms_remesh", "ms_snap")}))
print("\n== M1 leg")
for pm in ("persp", "ortho"):
    for s in ("light", "heavy", "female", "male"):
        f = "m1_leg_%s_%s.json" % (s, pm)
        if not have(f): continue
        d = R(f); o = d["cursor_on_limb"]
        print("%-5s %-6s on limb %3d found %3d wrong %2d | hip/knee/ankle/toe med %5s/%5s/%5s/%5s mm | %s ms | refusals %s" % (pm, s, o["n"], o["found"], o["wrong"], o["hip"], o["knee"], o["ankle"], o["toe"], o["ms"], list(d["refusals_on_limb"].items())[:3]))
print("\n== M1 spine")
for pm in ("persp", "ortho"):
    for s in ("light", "heavy", "female", "male"):
        f = "m1_spine_%s_%s.json" % (s, pm)
        if not have(f): continue
        d = R(f)
        print("%-5s %-6s found %2d/%2d | median error mm %s | est %s | %s ms | %s" % (pm, s, d["found"], d["n"], d["median_err_mm"], d["estimated_counts"], d["ms_med"], d["refusals"]))
print("\n== M2 / M4 / M5")
for f in sorted(glob.glob(os.path.join(W, "results", "m4_flow_*.json"))):
    d = json.load(open(f)); print(os.path.basename(f), "armatures", d["armatures"], "parts", d["validate"]["parts"], "errors", d["validate"]["errors"], "texts", d["text_blocks"],
                                   "steps", [(s["label"], s["kind"], s.get("built"), s.get("build_ms"), s.get("socket_seed_reason") and "reseed-failed") for s in d["steps"]])
    for p in d.get("pose", []): print("    pose", p["label"], "near", p["near_vertices"], "followed", p["near_moved_over_5mm"], "far", p["far_vertices"], "far moved", p["far_moved_over_1mm"], "legs moved", p.get("legs_moved_over_1mm"))
for f in sorted(glob.glob(os.path.join(W, "results", "m5_second_*.json"))):
    d = json.load(open(f)); print(os.path.basename(f), d["armatures"], d["parts"], d["errors"], d["first_arm_weight_change_outside_0.30m"], d["pose_L"], d["pose_R"])
if have("m5_bind_compare.json"):
    for k, v in R("m5_bind_compare.json").items(): print("bind compare", k, v)
print("\n== live")
for f in sorted(glob.glob(os.path.join(W, "results", "live", "*.json"))):
    d = json.load(open(f)); print("%-34s all_ok=%s checks %d/%d %s" % (os.path.basename(f), d.get("all_ok"), sum(1 for c in d["checks"] if c["ok"]), len(d["checks"]), d.get("error", "")[:80]))
print("\n== M6 tearing (edges over 2x outside the joint / over 4x anywhere / largest stretch), weights")
for s in ("light", "heavy", "female", "male"):
    for o in ("flow", "arms_spine", "leg_spine"):
        f = "m6_tears_%s_%s_final.json" % (s, o)
        if have(f):
            d = R(f); print("%-7s %-11s %3d / %3d / %5.1fx | unweighted %d, sum %s..%s | follow %s" % (s, o, d["worst"]["over_2x_outside_joint"], d["worst"]["over_4x"], d["worst"]["max_stretch"], d["weights"]["no_weight"], d["weights"]["sum_min"], d["weights"]["sum_max"], d.get("follow")))
for s in ("light", "heavy", "female", "male"):
    f = "m6_tears_%s_flow_before.json" % s
    if have(f):
        d = R(f); print("BEFORE %-7s flow %3d / %3d / %5.1fx | unweighted %d" % (s, d["worst"]["over_2x_outside_joint"], d["worst"]["over_4x"], d["worst"]["max_stretch"], d["weights"]["no_weight"]))
