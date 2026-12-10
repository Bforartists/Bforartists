"""V51: before / after tables from the rvp json files. usage: summ.py <before dir> <after dir> [what]"""
import json, sys, os
B, A = sys.argv[1], sys.argv[2]; what = sys.argv[3].split(",") if len(sys.argv) > 3 else ["harm", "smooth", "split", "pins", "keyed"]
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1/out/")
def ld(t, r, n):
    try: return json.load(open(O + f"{t}/rvp_{r}_{n}.json"))
    except Exception: return None
if "harm" in what:
    print("### F1 out-and-back before release (mm), puppet / old")
    for rig in ("plain", "rigify"):
        for tag in (B, A):
            d = ld(tag, rig, "harm")
            if not d: continue
            for r in d["harm"]["putback"]:
                if r["solver"] == "puppet": print(" %-6s %-7s %s %-12s %-18s outback %7.2f | 20mm-near-vs-direct %7.2f | cancel %.3f" % (rig, tag, r["start"], r["dragged"], r["parts"], r["out_back_before_release_mm"], r["out_near_vs_direct_mm"], r["cancel_mesh_mm"]))
            for r in d["harm"]["touch"]:
                if r["solver"] == "puppet" and (r["mesh_during_mm"] > 0.0005 or r["mesh_after_mm"] > 0.0005): print("   TOUCH nonzero", rig, tag, r)
            for r in d["harm"]["repeat"]:
                if r["solver"] == "puppet": print("   repeat", rig, tag, r["start"], "%.4f %.4f" % (r["rep2_vs_1_mm"], r["rep3_vs_1_mm"]))
if "smooth" in what:
    print("### F1/F3/F8 smooth paths, puppet")
    for rig in ("plain", "rigify"):
        for tag in (B, A):
            d = ld(tag, rig, "smooth")
            if not d: continue
            for r in d["smooth"]:
                if r["solver"] != "puppet": continue
                print(" %-6s %-7s %-12s %-10s step %.2f drift %7.2f jump %6.1f mm (%4.1fx) %5.1f deg ratio-max %6.1f ms %.1f/%.1f/%.1f pinerr %.2f" % (rig, tag, r["pins"], r["path"], r["mouse_step_mm"], r["return_drift_joints_mm"], r["max_jump_mm"], r["max_jump_mm"] / max(r["mouse_step_mm"], 1e-9), r["max_jump_deg"], r["jump_ratio_max"], r["ms_median"], r["ms_p95"], r["ms_max"], r["max_pin_err_during_mm"]))
if "split" in what:
    print("### split worst pair (mm)")
    for rig in ("plain", "rigify"):
        for tag in (B, A):
            d = ld(tag, rig, "split")
            if not d: continue
            print(" %-6s %-7s %s" % (rig, tag, [(r["case"].split()[0], round(r["worst_pair_mm"], 2)) for r in d["split"] if r["solver"] == "puppet"]))
if "keyed" in what:
    print("### F5 keyed: frames changed (mm)")
    for rig in ("plain", "rigify"):
        for tag in (B, A):
            d = ld(tag, rig, "keyed")
            if not d: continue
            for r in d["keyed"]:
                if r["solver"] == "puppet" and r["variant"] == "rotonly": print(" %-6s %-7s %s %s f%d key frames 1/11/21/31 = %s %s %s %s  frames1-10 %.3f 22-40 %.3f 32-40 %.3f" % (rig, tag, r["variant"], r["dragged"], r["frame"], r["at_frame_1"], r["at_frame_11"], r["at_frame_21"], r["at_frame_31"], r["max_frames_1_10"], r["max_frames_22_40"], r["max_frames_32_40"]))
