"""Builds markdown tables from results/*.json (reporting helper, not part of the frozen test code)."""
import json, sys, numpy as np
R = "<work>/v1/results/"
t1 = json.load(open(R + "t1_t2_fit_shift_mesh.json"))
out = []
H = t1["height_m"] * 1000
out.append("### T1 fit shift (joints) and T2 mesh shift\n")
out.append("Height %.0f mm. Joint columns: max / median over the 27 puppet joints (mm); %% = max as share of height; angle = max over the 21 joints that have a rotation (deg).\n" % H)
out.append("| pose | size | limbs | joint max mm | joint median mm | joint max % | angle max deg | worst joint | cold updates | warm updates | ms/update | mesh puppet-vs-rig max / p95 mm | mesh floor max mm | seg. length ratio min..max |")
out.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in t1["rows"]:
    j = r["joints"]
    out.append("| %s | %.2f | %s | %.2f | %.2f | %.3f | %.1f | %s %.1f | %d%s | %d | %.2f | %.1f / %.1f | %.1f | %.3f..%.3f |" % (
        r["pose"], r["size"], r["mode"].upper(), j["dist_mm"]["max"], j["dist_mm"]["median"], j["dist_pct_height"]["max"], j["angle_deg"]["max"], j["worst_dist"][0][0], j["worst_dist"][0][1],
        r["fit_cold"]["updates_run"], "" if r["fit_cold"]["settled"] else "*", r["fit_after_drag_replay"]["updates_run"], r["fit_cold"]["ms_per_update_mean"],
        r["mesh"]["puppet_vs_rig"]["max"], r["mesh"]["puppet_vs_rig"]["p95"], r["mesh"]["bone_rigid_vs_rig"]["max"], r["limb_segment_ratio"]["min"], r["limb_segment_ratio"]["max"]))
# summaries by mode
for mode in ("fk", "ik"):
    rows = [r for r in t1["rows"] if r["mode"] == mode]
    jm = [r["joints"]["dist_mm"]["max"] for r in rows]; jp = [r["joints"]["dist_pct_height"]["max"] for r in rows]; ang = [r["joints"]["angle_deg"]["max"] for r in rows]
    med = [r["joints"]["dist_mm"]["median"] for r in rows]
    mpm = [r["mesh"]["puppet_vs_rig"]["max"] for r in rows]; mp95 = [r["mesh"]["puppet_vs_rig"]["p95"] for r in rows]; fl = [r["mesh"]["bone_rigid_vs_rig"]["max"] for r in rows]
    cold = [r["fit_cold"]["updates_run"] for r in rows]; warm = [r["fit_after_drag_replay"]["updates_run"] for r in rows]
    ms = [r["fit_cold"]["ms_per_update_mean"] for r in rows]
    snap = [r["mesh"]["snap_release_to_converged_mesh_mm"]["max"] for r in rows]; snapj = [r["mesh"]["snap_release_to_converged_joint_mm_max"] for r in rows]
    sol = [r["solver"]["median_ms"] for r in rows]
    out.append("\n%s over the 15 cases: joint max mm %.2f..%.2f; joint median mm max %.3f; joint max %% %.3f..%.3f; angle max %.1f..%.1f; mesh puppet-vs-rig max %.1f..%.1f (p95 %.1f..%.1f); floor max %.1f..%.1f; cold updates %d..%d; warm updates %d..%d; ms/update %.2f..%.2f; snap mesh max %.1f..%.1f; snap joint max %.2f..%.2f; solver ms median %.1f..%.1f" % (
        mode.upper(), min(jm), max(jm), max(med), min(jp), max(jp), min(ang), max(ang), min(mpm), max(mpm), min(mp95), max(mp95), min(fl), max(fl), min(cold), max(cold), min(warm), max(warm), min(ms), max(ms), min(snap), max(snap), min(snapj), max(snapj), min(sol), max(sol)))
open("<work>/tmp/tables_t1.md", "w").write("\n".join(out))
print("\n".join(out))

# ---- T3
t3 = json.load(open(R + "t3_roundtrip.json")); o = []
o.append("### T3 round trip (medium size drags, frame 1 = rest, frame 10 = pose, plain keys)\n")
o.append("| pose | limbs | keys | frame 1 vs rest mm | frame 10 vs fitted rig mm | read-back vs solved: joints mm / angle deg | after reload: rig vs fitted rig mm | after reload: read-back vs solved mm | zero drag, same joint: solver moves mm / deg | after write: rig moves mm | grab another joint: solver moves mm | same, posture prior off mm |")
o.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in t3["rows"]:
    t = r["touch_zero_drag"]
    o.append("| %s | %s | %d | %.4f | %.4f | %.4f / %.2f | %.4f | %.4f | %.2f / %.2f | %.2f | %.0f | %.1f |" % (r["pose"], r["mode"].upper(), r["keys"], r["frame1_vs_rest"]["dist_mm"]["max"], r["frame10_rig_vs_fitted_rig"]["dist_mm"]["max"],
        r["readback_vs_solved"]["dist_mm"]["max"], r["readback_vs_solved"]["angle_deg"]["max"], r["after_reload"]["rig_vs_fitted_rig"]["dist_mm"]["max"], r["after_reload"]["readback_vs_solved"]["dist_mm"]["max"],
        t["same_joint"]["solver_output_vs_measured_rig_mm"]["max"], t["same_joint"]["solver_angle_move_deg_max_vs_readback"], t["same_joint"]["rig_after_write_vs_rig_before"]["dist_mm"]["max"],
        t["other_joint"]["solver_output_vs_measured_rig_mm"]["max"], t["other_joint_no_posture_prior"]["solver_output_vs_measured_rig_mm"]["max"]))
# ---- T4
t4 = json.load(open(R + "t4_foot_hold.json"))
o.append("\n### T4 foot hold over time (feet pinned at the same place in pose A on frame 1 and pose B on frame 20; hips move %.0f mm between)\n" % t4["fk"]["hips_move_mm"])
o.append("| case | keys in file | slip max mm (position) | slip max deg (rotation) | at frame | slip at the key frames mm | keys added | solve ms per frame | updates per frame |")
o.append("|---|---|---|---|---|---|---|---|---|")
for m in ("fk", "ik"):
    r = t4[m]; s = r["slip"]
    pf = max(s["parts"].values(), key=lambda v: v["pos_mm_max"])
    o.append("| %s, keys only on A and B | %d | %.2f | %.2f | %d | %.3f / %.3f | 0 | - | - |" % (m.upper(), r["keys"], s["pos_mm_max"], s["rot_deg_max"], pf["pos_mm_at_frame"], r["at_keys_pos_mm"][0], r["at_keys_pos_mm"][1]))
f = t4["fk"]["fix"]; s = f["slip"]; pf = max(s["parts"].values(), key=lambda v: v["pos_mm_max"])
o.append("| FK + generated keys (legs solved to the held feet on frames 2..19, %d correction rounds) | %d | %.2f | %.2f | %d | %.3f / %.3f | %d (%d frames x %d controls x 10 channels) | %.1f | %.1f |" % (f["correction_rounds"], t4["fk"]["keys"] + f["keys_added"], s["pos_mm_max"], s["rot_deg_max"], pf["pos_mm_at_frame"], f["at_keys_pos_mm"][0], f["at_keys_pos_mm"][1], f["keys_added"], f["frames_fixed"], f["controls_keyed_per_frame"], f["solve_ms_per_frame_median"], f["updates_per_frame_mean"]))
o.append("\nFK slip per frame (mm, max over the four foot parts): " + str(t4["fk"]["slip"]["profile_pos_mm"]))
o.append("FK slip per frame after the fix: " + str(f["slip"]["profile_pos_mm"]))
o.append("IK slip per frame: " + str(t4["ik"]["slip"]["profile_pos_mm"]))
# ---- T5
o.append("\n### T5 repeat drag (50 drags out and 50 back, ends where it started; max joint distance from the start pose after the last cycle; trend at cycles 1 / 10 / 20 / 50)\n")
o.append("| limbs | start of each drag | dragged joint | default solver: drift mm / deg (cycle 1, 10, 20, 50) | posture prior off: drift mm / deg (cycle 1, 10, 20, 50) |")
o.append("|---|---|---|---|---|")
a = json.load(open(R + "t5_repeat_drag.json")); b = json.load(open(R + "t5_repeat_drag_no_posture_prior.json"))
def trend(d):
    by = {x["cycle"]: x for x in d["drift"]}
    return "%.1f, %.1f, %.1f, %.1f mm / %.2f deg" % (by[1]["rig_dist_mm_max"], by[10]["rig_dist_mm_max"], by[20]["rig_dist_mm_max"], by[50]["rig_dist_mm_max"], by[50]["rig_angle_deg_max"])
for k in a:
    if k == "info": continue
    mode, var, what = k.split("_")
    o.append("| %s | %s | %s | %s | %s |" % (mode.upper(), "puppet memory" if var == "memory" else "re-read from the rig", what, trend(a[k]), trend(b[k])))
open("<work>/tmp/tables_t345.md", "w").write("\n".join(o))
print("\n".join(o))
# ---- part 2
p = json.load(open(R + "part2_window.json")); q = []
q.append("### Part 2 per mouse move (60 simulated moves each; median / p95 / max ms)\n")
q.append("| run | solver | write controls | rig update | operator handler total | event to operator | event to redraw callback | event to end of redraw (total) | total without event delivery |")
q.append("|---|---|---|---|---|---|---|---|---|")
def f3(v): return "%.1f / %.1f / %.1f" % (v["median"], v["p95"], v["max"])
for k, name in (("a_fk", "(a) FK, controls written every move"), ("a_ik", "(a) IK, controls written every move"), ("a_fk_hips", "(a) FK, hips dragged"), ("a_fk_no_posture_prior", "(a) FK, posture prior off"), ("b_fk", "(b) nothing written, skeleton lines")):
    v = p[k]; q.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (name, f3(v["solve_ms"]), f3(v["write_ms"]), f3(v["update_ms"]), f3(v["handler_ms"]), f3(v["deliver_ms"]), f3(v["to_draw_start_ms"]), f3(v["total_ms"]), f3(v["total_minus_delivery_ms"])))
q.append("\nRedraw only (no change): %s ms" % f3(p["redraw_only_ms"]))
for k in ("a_fk", "b_fk", "a_ik", "a_fk_hips", "a_fk_no_posture_prior"):
    r = p[k]["release"]; q.append("Release %s: fit %.1f ms (%d updates, settled %s), keying %.1f ms, %d channels" % (k, r["fit_ms"], r["updates"], r["settled"], r["key_ms"], r["keyed_channels"]))
q.append("Undo: %s" % json.dumps(p["undo"])); q.append("Redo: %s" % json.dumps(p["redo"])); q.append("Second undo ms: %.1f" % p["undo_again_ms"])
q.append("Drag after undo: %s" % json.dumps(p["drag_after_undo"]))
q.append("a_fk first move vs before (mm): %.3f (%s)" % (p["a_fk"]["first_move_vs_before_mm_max"], p["a_fk"]["first_move_worst_joint"]))
open("<work>/tmp/tables_p2.md", "w").write("\n".join(q))
print("\n".join(q))
