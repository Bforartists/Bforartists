"""Builds RESULTS.md from results.json (every number in the report comes from there). Run: python report_gen.py"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results.json")))
try: ST = json.load(open(os.path.join(HERE, "run_status.json"), encoding="utf-8-sig"))
except Exception: ST = {}
M, A, Aup, Amesh, B, C = R["machine"], R["A_rig"], R["A_rig_update_ms_no_mesh"], R["A_rig_update_ms_with_mesh"], R["B_solvers"], R["C_writeback"]
def f(x, n=2): return ("%." + str(n) + "f") % x
def tab(head, rows):
    s = "| " + " | ".join(head) + " |\n|" + "|".join("---" for _ in head) + "|\n"
    for r in rows: s += "| " + " | ".join(str(c) for c in r) + " |\n"
    return s + "\n"
DR = {"D1": "D1 hand arc, in reach", "D2": "D2 hand pulled far beyond reach (4x arm length) and back", "D3": "D3 hips down and sideways", "D4": "D4 0.1 mm hand steps",
      "D5": "D5 four pins (both feet, both hands), hips dragged", "D6": "D6 hysteresis from a non-rest pose (arc to a pose, excursion away and back)"}
MAIN = ["M1_PBD_loop", "M1_PBD_vec", "M2_DLS_loop", "M2_DLS_vec"]
VARS = ["M2_vec_fixed_lam1e-3", "M2_vec_fixed_lam0.1", "M2_vec_LM_lam1e-3", "M2_DLS_vec"]
def isM2(m): return m.startswith("M2")
def cr(method, mode, drag, mesh=False):
    for r in C["runs"]:
        if r["method"] == method and r["mode"] == mode and r["drag"] == drag and r["mesh"] == mesh: return r
out = []; w = out.append

upd = {k: v for k, v in Aup.items() if k != "no_change"}
upd_med = sorted(v["median"] for v in upd.values())
fk1 = {d: cr("M2", "fk1", d) for d in ("D1", "D2", "D3", "D4", "D5", "D6")}
fk1m = {d: cr("M2", "fk1", d, True) for d in ("D1", "D3", "D5")}
hc = {d: cr("M2", "hipschest2", d) for d in ("D1", "D5")}
m2 = B["M2_DLS_vec"]; m1 = B["M1_PBD_loop"]
def fixed_cost(r): return r["ms"]["update2"]["median"] + r["ms"]["write1"]["median"] + r["ms"]["write2"]["median"]
fixed1 = fixed_cost(fk1m["D1"]); fixed_nomesh = fixed_cost(fk1["D1"])
NOT_D2 = ("D1", "D3", "D4", "D5", "D6")
pfmax = max(v["max"] for d in fk1.values() for v in d["predicted_vs_evaluated_frame_deg"].values())

w("# Spike 7175: full body posing with pins, feasibility numbers\n")
w("Throwaway research spike. Every number below is produced by the scripts in this folder (`run_all.ps1`, which also writes this file). Headless, no drawing, no GPU. Exit codes of the run that made this report: `%s`.\n" % json.dumps(ST))
w("## Headline numbers\n")
w(tab(["what", "value"], [
    ["rig update, no mesh (%d bones, %d constraints, %d drivers)" % (A["bones_total"], A["constraints"], A["drivers"]), "median %s ms (medians over the tested controls: %s to %s); p95 %s to %s ms (range of the per-control p95s; the largest is %s)" % (f(upd_med[len(upd_med)//2]), f(upd_med[0]), f(upd_med[-1]), f(min(v["p95"] for v in upd.values())), f(max(v["p95"] for v in upd.values())), f(max(v["p95"] for v in upd.values())))],
    ["rig update with 100k / 500k vertex stand-in mesh", "%s / %s ms median" % (f(Amesh["100000"]["17_controls_FK_mode"]["median"]), f(Amesh["500000"]["17_controls_FK_mode"]["median"]))],
    ["solver M2 (damped least squares, Levenberg-Marquardt, numpy)", "median %s ms (small moves) to %s ms (D2/D5); p95 up to %s ms; with python loops instead of numpy about %sx slower" % (f(min(m2[d]["solve_ms"]["median"] for d in DR), 1), f(max(m2[d]["solve_ms"]["median"] for d in DR), 1), f(max(m2[d]["solve_ms"]["p95"] for d in DR), 1), f(B["M2_DLS_loop"]["D1"]["solve_ms"]["median"] / B["M2_DLS_vec"]["D1"]["solve_ms"]["median"], 1))],
    ["full step, one rig update, no mesh (D1 / D3 / D5)", "median %s / %s / %s ms = %s / %s / %s steps/s" % tuple([f(fk1[d]["ms"]["total"]["median"], 1) for d in ("D1", "D3", "D5")] + [f(fk1[d]["steps_per_second_median"], 0) for d in ("D1", "D3", "D5")])],
    ["full step, one rig update, 100k mesh (D1 / D3 / D5)", "median %s / %s / %s ms = %s / %s / %s steps/s; p95 %s / %s / %s ms" % tuple([f(fk1m[d]["ms"]["total"]["median"], 1) for d in ("D1", "D3", "D5")] + [f(fk1m[d]["steps_per_second_median"], 0) for d in ("D1", "D3", "D5")] + [f(fk1m[d]["ms"]["total"]["p95"], 1) for d in ("D1", "D3", "D5")])],
    ["fixed headless cost per step with one update (rig + 100k mesh evaluation + writing 21 controls)", "%s ms (without mesh %s ms)" % (f(fixed1, 1), f(fixed_nomesh, 1))],
    ["pinned feet after write-back (DEF- bones), D1 / D3 / D5", "mean %s / %s / %s mm, max %s / %s / %s mm" % tuple([f(fk1[d]["err_mm"]["pin_vs_pin"]["mean"], 3) for d in ("D1", "D3", "D5")] + [f(fk1[d]["err_mm"]["pin_vs_pin"]["max"], 3) for d in ("D1", "D3", "D5")])],
    ["dragged hand D1 after write-back vs target", "mean %s mm, max %s mm" % (f(fk1["D1"]["err_mm"]["drag_vs_target"]["mean"], 2), f(fk1["D1"]["err_mm"]["drag_vs_target"]["max"], 2))],
    ["pinned hands D5 after write-back", "mean %s mm, max %s mm" % (f(fk1["D5"]["err_mm"]["hand_pin_vs_pin"]["mean"], 4), f(fk1["D5"]["err_mm"]["hand_pin_vs_pin"]["max"], 4))],
    ["worst ORG joint vs the solver result (all 20 joints, all steps, D1 D3 D4 D5 D6)", "max %s mm" % f(max(fk1[d]["err_mm"]["worst_org_joint_vs_solver"]["max"] for d in NOT_D2), 4)],
    ["predicted vs evaluated parent frames (spine, spine3, neck, head), all fk1 runs", "max %s degrees" % ("%.5f" % pfmax)],
]))
w("Short verdict: in these headless tests the approach works. Pins plus a drag solve in a few ms, the result lands on the Rigify controls within hundredths of a millimetre (feet) to a few tenths (dragged hand) with one rig update per step, and nothing is added to the rig. It is not shown to be feasible in a real viewport session (see \"What was not measured\"). Targets far beyond whole-body reach (D2) still degrade the solver (see the damping table).\n")

w("## Machine and build\n")
w(tab(["item", "value"], [["CPU (from the OS)", M["cpu"]], ["logical CPUs (as reported by python `os.cpu_count()`)", M["logical_cpus"]], ["OS", M["os"]], ["build used", M["binary"]], ["version", M["blender"] + " (hash " + M["build_hash"] + ")"],
                           ["python / numpy in the build", M["python"] + " / " + M["numpy"]], ["Rigify", A["rigify_how"]], ["Lite build needed?", "No, the Release build started fine."]]))
w("## Phase A. The rig itself (the ceiling)\n")
w("Meta-rig `armature_human_metarig_add`, then `bpy.ops.pose.rigify_generate()` (took %s s). Saved as `rig.blend`. `default_set=False` in `addon_utils.enable` fails (the add-on reads its own preferences entry on register); `default_set=True` works in a `--factory-startup` session (nothing is saved).\n" % f(A["generate_seconds"], 1))
w(tab(["count", "value"], [["bones total", A["bones_total"]], ["deform bones (DEF-)", A["bones_deform"]], ["control bones (not deform, not ORG/MCH/DEF)", A["bones_control"]], ["ORG bones", A["bones_org_prefix"]], ["MCH bones", A["bones_mch_prefix"]], ["bone constraints", A["constraints"]], ["drivers (object + armature data)", A["drivers"]], ["bone collections", A["bones_in_rig_ui_layers"]]]))
w("### Cost of one pose update (`view_layer.update()`, 300 repetitions, no mesh)\n")
w(tab(["what changes", "median ms", "mean ms", "p95 ms", "max ms"], [[k, f(v["median"]), f(v["mean"]), f(v["p95"]), f(v["max"])] for k, v in Aup.items()]))
w("The cost is the same whatever control changes, even a single FK bone: the whole rig is re-evaluated, so this is a fixed price per update. The p95s differ per control; the headline gives their range.\n")
w("### With a skinned stand-in mesh (Armature modifier, 3 influences per vertex, 160 vertex groups)\n")
w("Per step: change the controls, then `evaluated_depsgraph_get()` and touch `obj.evaluated_get(dg).data`. The last column also copies all evaluated vertex positions into numpy with `foreach_get`.\n")
w(tab(["vertices", "torso move: median ms", "p95 ms", "17 FK controls: median ms", "p95 ms", "17 controls + foreach_get co: median ms", "check: max vertex shift (m) after a test rotation"],
      [[v["verts"], f(v["torso_move"]["median"]), f(v["torso_move"]["p95"]), f(v["17_controls_FK_mode"]["median"]), f(v["17_controls_FK_mode"]["p95"]), f(v["17_controls_FK_mode_plus_foreach_get_co"]["median"]), f(v["deform_check_max_vertex_shift_m"], 3)] for v in Amesh.values()]))
w("Headless numbers exclude drawing (viewport, GPU upload, overlays, redraw). The rig and mesh work is multi-threaded, so a weaker machine will be slower. The stand-in mesh is 8-sided tubes around the 160 DEF bones, not a real character.\n")

sk = B["skeleton"]
w("## Phase B. The solver on a reduced skeleton\n")
w("Reduced skeleton: %d nodes (%d with rotation; hands are locked to the forearm), %d degrees of freedom for the least-squares method. Positions come from the generated rig's ORG- bones in rest pose. This table is the guessed rig description (`MAPPING` in `b0_skeleton.py`):\n" % (sk["joints"], sk["rotational_joints"], sk["dof"]))
w(tab(["node", "rest position from", "control named in the mapping"], [[k, v[0], v[1] or "-"] for k, v in sk["mapping"].items()]))
w("In phase C the four spine nodes (hips, spine1, spine2, spine3) are written to `spine_fk`, `spine_fk.001`, `spine_fk.002`, `spine_fk.003` plus `torso` location. The hips/chest entries in the table are the first route of this spike, kept only as a comparison row.\n")
w("Methods:\n\n- **M1_PBD**: position based, Gauss-Seidel distance constraints (bone lengths, rigid pelvis and chest, spine and limb chord limits), pins are particles with zero inverse mass, the dragged joint is set to the target each iteration, a half-space rule keeps knees and elbows on their preferred side, rotations are extracted from positions afterwards. All M1 metrics below are taken on the forward kinematics of the extracted rotations (what would be written to a rig), not on the particles; particle numbers are shown where they differ. `loop` = python loops; `vec` = Jacobi version with numpy batches (needs about 3 times the iterations).\n- **M2_DLS** (chosen setting): damped least squares on joint rotations, analytic Jacobian, pin weight 300, drag weight 3, weak pull to neutral pose 3e-3, joint limits by clamping the rotation vector in each joint's rest frame (elbow/knee hinge 0 to 150 degrees of bend), drag error clamped to 0.10 m per iteration, **Levenberg-Marquardt damping**: lambda starts at 0.01; a step that raises the cost is rejected and lambda multiplied by 4 (max 10); an accepted step divides it by 3 (min 0.01). At most 15 iterations (rejected steps count), convergence at a step below 1e-4. Warm start from the previous pose. `loop` = python loops per joint; `vec` = numpy batches (same arithmetic).\n- Both: both feet are pinned as ankle plus toe position (so the foot direction is held). A third method was not built.\n")
w("Joint limits are generic guesses, not anatomy. 300 steps per drag. Times are python/numpy in Blender's bundled Python, one thread.\n")
NA = "n/a: true by construction (hinge clamp)"
for dn in DR:
    w("### %s\n" % DR[dn])
    rows = []
    for m in MAIN:
        x = B[m][dn]; s = x["solve_ms"]
        te = f(x["target_err_mm_in_reach_mean"], 2) + " / " + f(x["target_err_mm_in_reach_max"], 2) if "target_err_mm_in_reach_mean" in x else "-"
        tout = f(x["target_err_mm_out_of_reach_max"], 1) if "target_err_mm_out_of_reach_max" in x else "-"
        ln = f(x["bone_len_err_pct_max"], 3) + ((" (particles %s)" % f(x["particles_bone_len_err_pct_max"], 2)) if "particles_bone_len_err_pct_max" in x else "")
        pe = f(x["pin_err_mm_max"], 3) + ((" (particles %s)" % f(x["particles_pin_err_mm_max"], 3)) if "particles_pin_err_mm_max" in x else "")
        rows.append([m, f(s["mean"]), f(s["median"]), f(s["p95"]), f(s["max"]), f(x["iters"]["mean"], 1), f(x["capped_steps_pct"], 0) + "%", pe, ln, te + " (%d steps)" % x["in_reach_steps"], tout, f(x["smooth_ratio_max"], 1), x["jump_steps"],
                     NA if isM2(m) else x["hinge_backwards_steps"], NA if isM2(m) else x["hinge_sign_changes"], f(x["joint_angle_step_deg"]["max"], 2), f(x["joint_angle_step_deg"]["p99"], 2), x["joint_angle_jumps_over_30deg"]])
    w(tab(["method", "mean ms", "median ms", "p95 ms", "max ms", "mean iters", "steps ending on the iteration cap", "pin err max mm", "bone length err max %", "target err in reach: mean / max mm", "target err out of reach: max mm",
           "smoothness: max joint move / input move", "jump steps", "steps with backwards bend", "bend sign changes", "max joint angle change deg/step", "p99 of per-step max angle change deg", "angle jumps >30 deg"], rows))
w("Smoothness: largest single-joint position change in a step divided by the input step (input steps below 1 mm count as 1 mm, 0.1 mm for D4). A jump is a ratio over 10 with more than 5 mm of motion. \"In reach\" for D1/D2/D4/D6 = target within the arm length of the rest shoulder; D3/D5 = within leg reach of both pinned ankles. \"Steps ending on the iteration cap\" = the solver stopped at its cap (15 for M2, 30 for M1) instead of meeting its convergence test; M1's loop rarely meets its test because the head and posture pulls always move something. For M2 the backwards-bend and bend-sign detectors cannot fire (the hinge is clamped to 0 to 150 degrees of bend), so they are not a measured pass; the per-step angle statistics are the real smoothness evidence. M1's angle numbers come from its extracted rotations.\n")
w("### Hysteresis (same target twice)\n")
w("D2: first and last step have the same target and start/end at rest. D6: the pose reached at step %d (a non-rest pose) is compared with the pose after an excursion away and back, at the same target (step 299).\n" % B["M2_DLS_vec"]["D6"]["hysteresis"]["pair"][0])
rows = []
for dn in ("D2", "D6"):
    for m in MAIN + VARS[:3]:
        h = B[m][dn]["hysteresis"]; rows.append([dn, m, f(h["max_joint_mm"], 1), f(h["hand_or_drag_mm"], 3), f(h["max_joint_angle_deg"], 1)])
w(tab(["drag", "method", "largest joint position difference (mm)", "dragged hand difference (mm)", "largest joint angle difference (deg)"], rows))
w("### D4 sensitivity (0.1 mm input steps, hand output change per input change; 1.0 is ideal)\n")
w(tab(["method", "hand out/in median", "min", "max", "dead steps (<0.1)", "jump steps (>10)", "any joint out/in max", "total hand move for 30 mm input (mm)"],
      [[m, f(B[m]["D4"]["d4_hand_out_per_in"]["median"], 3), f(B[m]["D4"]["d4_hand_out_per_in"]["min"], 3), f(B[m]["D4"]["d4_hand_out_per_in"]["max"], 3), B[m]["D4"]["d4_hand_out_per_in"]["dead_steps"],
        B[m]["D4"]["d4_hand_out_per_in"]["jump_steps"], f(B[m]["D4"]["d4_any_joint_out_per_in"]["max"], 3), f(B[m]["D4"]["d4_total_hand_move_mm"], 2)] for m in MAIN]))
w("### M2 damping: the over-reach remedy and its trade-off (all drags, numpy variants, same code)\n")
w("The first version of M2 used a fixed lambda of 1e-3 and failed in D2 (a 2-cycle: pins give way, joints jump). Fixed lambda 0.1 holds the pins but settles slowly and shows more history (D6). The chosen Levenberg-Marquardt setting rejects steps that raise the cost. The 0.10 m target clamp is on in all rows.\n")
rows = []
for m in VARS:
    for dn in DR:
        x = B[m][dn]
        rows.append([m, dn, f(x["solve_ms"]["median"], 1), f(x["solve_ms"]["p95"], 1), f(x["iters"]["mean"], 1), f(x["capped_steps_pct"], 0) + "%", f(x["rejected_steps_mean"], 1), f(x["pin_err_mm_max"], 2),
                     f(x["target_err_mm_in_reach_mean"], 2) if "target_err_mm_in_reach_mean" in x else "-", x["jump_steps"], f(x["joint_angle_step_deg"]["max"], 1), (f(x["hysteresis"]["max_joint_mm"], 1) if "hysteresis" in x else "-")])
w(tab(["variant", "drag", "median ms", "p95 ms", "mean iters", "steps on iteration cap", "mean rejected steps", "pin err max mm", "target err in reach mean mm", "jump steps", "max deg/step", "hysteresis max joint mm"], rows))
w("### Python overhead\n")
mx2 = max(B["loop_vs_vec_max_joint_diff_mm"][d]["M2"] for d in DR)
w(tab(["measurement", "value"], [["M2 median ms, D1: loops / numpy batches", f(B["M2_DLS_loop"]["D1"]["solve_ms"]["median"], 1) + " / " + f(B["M2_DLS_vec"]["D1"]["solve_ms"]["median"], 1)],
                                 ["M2 median ms, D4 (few iterations): loops / numpy", f(B["M2_DLS_loop"]["D4"]["solve_ms"]["median"], 1) + " / " + f(B["M2_DLS_vec"]["D4"]["solve_ms"]["median"], 1)],
                                 ["M1 median ms, D1: loops / numpy (Jacobi)", f(B["M1_PBD_loop"]["D1"]["solve_ms"]["median"], 1) + " / " + f(B["M1_PBD_vec"]["D1"]["solve_ms"]["median"], 1)],
                                 ["forward kinematics 27 nodes: loops / level batches (ms)", f(B["fk_loop_ms_median"], 3) + " / " + f(B["fk_vec_ms_median"], 3)],
                                 ["M1 loop: constraint core / rotation extraction (median ms, D1)", f(B["M1_core_vs_extract_ms_D1_first100"]["core_median"], 2) + " / " + f(B["M1_core_vs_extract_ms_D1_first100"]["extract_median"], 2)],
                                 ["loop vs numpy result difference, M2 (largest joint position difference, mm)", "max %.1e (per drag: %s)" % (mx2, ", ".join("%s %.1e" % (d, B["loop_vs_vec_max_joint_diff_mm"][d]["M2"]) for d in DR))],
                                 ["loop vs numpy result difference, M1 (mm; different algorithm, Gauss-Seidel vs Jacobi)", f(max(B["loop_vs_vec_max_joint_diff_mm"][d]["M1"] for d in DR), 0)]]))
w("The M2 loop and numpy versions do the same arithmetic in a different order, so they differ by floating point noise; an accept/reject decision in the LM loop can amplify that, hence the per-drag numbers instead of one bound. Numpy batching sped up M2 about %sx. It did not help M1 (Jacobi needs about 3x the iterations; small-array numpy calls cost more than a short loop).\n" % f(B["M2_DLS_loop"]["D1"]["solve_ms"]["median"] / B["M2_DLS_vec"]["D1"]["solve_ms"]["median"], 1))
w("### Estimate of a native C++ solver (ESTIMATE from operation counts, not measured)\n")
w("M2 per iteration: forward kinematics of 27 nodes (about 3k flops), Jacobian for up to 5 tasks over 20 joints (about 1.5k), J^T J for 51 columns and 15 rows (about 40k), a 51x51 solve (about 45k), update and clamping (about 3k), plus one more forward kinematics for the LM cost check (about 3k): roughly 95k flops. At up to 15 iterations about 1.4 Mflop. A scalar fixed-size C++ implementation at 2 to 5 Gflop/s effective takes about 0.3 to 0.7 ms; allow 2x for cache and branching: **estimate 0.3 to 1.5 ms per step** for M2. M1: about 60 constraints x 30 flops x 30 iterations, **estimate 0.05 to 0.2 ms**. Both are far below the measured numpy times. Real numbers need a prototype.\n")

w("## Phase C. Writing back to the real rig\n")
w("**Main route (`fk1`, one rig update per step).** The generated rig has a four-segment FK spine (`spine_fk.001`, `spine_fk`, `spine_fk.002`, `spine_fk.003`) that pivots at the torso pivot; with `hips` and `chest` left at rest it is a plain FK chain that matches the reduced skeleton. Per step the script writes `torso` location (so the torso pivot lands on the solver's spine2), the four `spine_fk` rotations, `neck`, `head`, `shoulder.L/R`, and the FK arm and leg chains (21 bones; plain quaternions, or Euler for the YXZ shoulder controls). Local values come from rest matrices (`B = Rb_rest^T Rp_rest Rp_pose^T R_target`), so there is no update between parent and child.\n")
w("The parent frames that are not plain parent chains are **predicted, not read**: `ORG-spine` and `ORG-spine.003` follow `spine_fk` and `spine_fk.003` through helper bones that only copy scale; `MCH-ROT-neck` is the parent frame blended with the torso rotation at the influence of its Copy Rotation constraint (here %s, driven by `neck_follow` = %s); `MCH-ROT-head` the same at influence %s (`head_follow` = %s). The torso is only translated, so its rotation is the rest rotation. The influences are read once from the rig. After each update the prediction is compared with the evaluated frames (table below).\n" % (f(C["follow_constraints"]["infl_neck"], 2), f(C["follow_constraints"]["neck_follow"], 2), f(C["follow_constraints"]["infl_head"], 2), f(C["follow_constraints"]["head_follow"], 2)))
w("**State change:** the write sets the four limbs to FK (`IK_FK` = 1.0 on `upper_arm_parent.L/R` and `thigh_parent.L/R`). That is a change an animator would see; switching a posed limb from IK to FK without snapping would pop, and this was only done at the rest pose. `reset_pose` in the script leaves `IK_FK` at FK; `c_writeback.py` restores the original values and the rest pose at its end, and the 'nothing added' check is made after that.\n")
w("**Comparison routes:** `fk2` = the same targets, but with an update after the spine write and the parent frames read from the evaluated rig (the two-update form). `hipschest2` = the first route of this spike (hips and chest controls, two updates); it left the upper body about %s mm off on average in D1, a write-back problem, not a Rigify limitation.\n" % f(hc["D1"]["err_mm"]["worst_org_joint_vs_solver"]["mean"], 0))
w("Errors are read from DEF- bone heads (feet, wrists, pelvis) and ORG- bone heads (all joints) after the final update. At rest the DEF- heads agree with the reduced skeleton within %s mm.\n" % f(max(fk1["D1"]["rest_baseline_def_vs_joint_mm"].values()), 4))
rows = []
order = [("M2", "fk1", False), ("M2", "fk1", True), ("M2", "fk2", False), ("M2", "fk2", True), ("M2", "hipschest2", False), ("M1", "fk1", False)]
label = {"fk1": "fk1 (main, 1 update)", "fk2": "fk2 (comparison, 2 updates)", "hipschest2": "hips+chest (first route, comparison, 2 updates)"}
for method, mode, mesh in order:
    for r in [x for x in C["runs"] if x["method"] == method and x["mode"] == mode and x["mesh"] == mesh]:
        ms = r["ms"]; e = r["err_mm"]; wr = ms["write1"]["median"] + ms["write2"]["median"]
        rows.append([method, label[mode], r["drag"], "100k mesh" if mesh else "no mesh", f(ms["total"]["median"], 2), f(ms["total"]["p95"], 2), f(r["steps_per_second_median"], 0), f(ms["solve"]["median"], 2),
                     f(ms["update1"]["median"], 2), f(ms["update2"]["median"], 2), f(wr, 2), f(e["pin_vs_pin"]["mean"], 3) + " / " + f(e["pin_vs_pin"]["max"], 3),
                     (f(e["drag_vs_target"]["mean"], 2) + " / " + f(e["drag_vs_target"]["max"], 2)) if "drag_vs_target" in e else "-",
                     (f(e["hand_pin_vs_pin"]["mean"], 4) + " / " + f(e["hand_pin_vs_pin"]["max"], 4)) if "hand_pin_vs_pin" in e else "-",
                     f(e["worst_org_joint_vs_solver"]["mean"], 3) + " / " + f(e["worst_org_joint_vs_solver"]["max"], 3)])
w(tab(["solver", "route", "drag", "mesh", "step total median ms", "p95 ms", "steps/s (median)", "solve ms", "update 1 ms", "final update ms", "write ms (both stages)", "feet err mean / max mm", "dragged joint err vs target mean / max mm", "pinned hands err mean / max mm (D5)", "worst ORG joint vs solver mean / max mm"], rows))
w("Step total = solve + write + updates (+ mesh evaluation where present), measured with `perf_counter` around the step, without the read-back used for the error numbers. With a mesh present every update evaluates the mesh. In D2 the target is out of whole-body reach, so its dragged-joint and feet errors are the solver's, not the write-back's (the worst ORG joint error shows the write-back still reproduces the solver exactly). The solver is M2 unless labelled M1.\n")
w("### Predicted vs evaluated parent frames (route fk1; angle between the predicted and the evaluated rotation, degrees)\n")
rows = []
for dn in fk1:
    p = fk1[dn]["predicted_vs_evaluated_frame_deg"]
    rows.append([dn] + ["%.5f / %.5f" % (p[k]["mean"], p[k]["max"]) for k in ("spine", "spine3", "rneck", "rhead")])
w(tab(["drag", "ORG-spine mean / max", "ORG-spine.003 mean / max", "MCH-ROT-neck mean / max", "MCH-ROT-head mean / max"], rows))
w("Tested only with `neck_follow` = %s and `head_follow` = %s (defaults); other follow settings change the influences, which are read from the rig once, but this was not tested.\n" % (f(C["follow_constraints"]["neck_follow"], 2), f(C["follow_constraints"]["head_follow"], 2)))
n = C["nothing_added"]
w("### Nothing added\n")
w("Before: %d bones, %d constraints, %d drivers. After: %d bones, %d constraints, %d drivers. Bone names, custom property key sets on every pose bone, object and armature custom properties, bone collections: identical (`%s`). Only values changed during the run. `IK_FK` before %s, after restore %s. Nothing saved.\n" % (n["before"]["bones"], n["before"]["constraints"], n["before"]["drivers"], n["after"]["bones"], n["after"]["constraints"], n["after"]["drivers"], str(all(n["identical"].values())), json.dumps(n["ikfk_before"]), json.dumps(n["ikfk_after"])))

d2 = B["M2_DLS_vec"]["D2"]; d2old = B["M2_vec_fixed_lam1e-3"]["D2"]; d2l = B["M2_vec_fixed_lam0.1"]["D2"]; d6 = B["M2_DLS_vec"]["D6"]; d6old = B["M2_vec_fixed_lam1e-3"]["D6"]; d6l = B["M2_vec_fixed_lam0.1"]["D6"]
d3s = B["M2_DLS_vec"]["D3"]; d3old = B["M2_vec_fixed_lam1e-3"]["D3"]; d3l = B["M2_vec_fixed_lam0.1"]["D3"]
w("## Conclusions\n")
w("### What worked\n")
w("- Rigify is a classic add-on in this build; it enables and generates headless. The generated rig is driven by plain rotations and a torso location on its own FK controls. Nothing is added to it.\n")
w("- Writing the four-joint spine to the rig's own `spine_fk` chain: all 20 ORG joints land within %s mm of the solver result in every drag except D2, the feet within %s mm, the D1 dragged hand %s mm mean / %s mm max, the D5 pinned hands %s mm mean. The first route (hips + chest) had the upper body %s mm off on average in D1, so the trunk is not the wall.\n" % (
    f(max(fk1[d]["err_mm"]["worst_org_joint_vs_solver"]["max"] for d in NOT_D2), 4), f(max(fk1[d]["err_mm"]["pin_vs_pin"]["max"] for d in NOT_D2), 3), f(fk1["D1"]["err_mm"]["drag_vs_target"]["mean"], 2), f(fk1["D1"]["err_mm"]["drag_vs_target"]["max"], 2), f(fk1["D5"]["err_mm"]["hand_pin_vs_pin"]["mean"], 4), f(hc["D1"]["err_mm"]["worst_org_joint_vs_solver"]["mean"], 0)))
w("- One rig update per step is enough: the spine, neck and head parent frames are predictable from rest matrices and the two copy-rotation constraints to %s degrees (max over all runs). The two-update form gives the same errors and costs one more update.\n" % ("%.5f" % pfmax))
w("- M2 is proportional for 0.1 mm input (hand out/in %s median, no dead or jumping steps) and keeps bone lengths exact by construction.\n" % f(B["M2_DLS_vec"]["D4"]["d4_hand_out_per_in"]["median"], 3))
w("### What failed or is weak\n")
w("- **Over-reach (D2) with M2.** With a fixed lambda of 1e-3 the pins gave way up to %s mm and %d steps jumped (up to %s degrees per step). Fixed lambda 0.1 holds the pins (%s mm) but D3 slows from %s to %s ms and D6 history is %s mm. The chosen Levenberg-Marquardt setting: D2 pins %s mm, %d jump steps, up to %s degrees per step; D3 %s ms; D6 history %s mm (fixed 1e-3: %s mm, fixed 0.1: %s mm). Cost of the LM setting: the D3 hips-drag error rises from %s to %s mm mean and D5 has %d jump step(s) (largest %s degrees per step). The solver stops on the iteration cap in %s%% / %s%% of the steps of D1 / D2 (fixed 1e-3: %s%% / %s%%): it is a fixed-budget solver, not always a converged one.\n" % (
    f(d2old["pin_err_mm_max"], 0), d2old["jump_steps"], f(d2old["joint_angle_step_deg"]["max"], 0), f(d2l["pin_err_mm_max"], 1), f(d3old["solve_ms"]["median"], 1), f(d3l["solve_ms"]["median"], 1), f(d6l["hysteresis"]["max_joint_mm"], 0),
    f(d2["pin_err_mm_max"], 1), d2["jump_steps"], f(d2["joint_angle_step_deg"]["max"], 1), f(d3s["solve_ms"]["median"], 1), f(d6["hysteresis"]["max_joint_mm"], 0), f(d6old["hysteresis"]["max_joint_mm"], 0), f(d6l["hysteresis"]["max_joint_mm"], 0),
    f(d3old["target_err_mm_in_reach_mean"], 1), f(d3s["target_err_mm_in_reach_mean"], 1), B["M2_DLS_vec"]["D5"]["jump_steps"], f(B["M2_DLS_vec"]["D5"]["joint_angle_step_deg"]["max"], 1), f(B["M2_DLS_vec"]["D1"]["capped_steps_pct"], 0), f(d2["capped_steps_pct"], 0), f(B["M2_vec_fixed_lam1e-3"]["D1"]["capped_steps_pct"], 0), f(d2old["capped_steps_pct"], 0)))
w("- **History of the LM setting.** In D6 (non-rest) it ends %s mm from where it was at the same target earlier, against %s mm for fixed lambda 1e-3, but fixed 1e-3 lets the pins give way by %s mm in that drag; LM is better on pins and worse on history there.\n" % (f(d6["hysteresis"]["max_joint_mm"], 0), f(d6old["hysteresis"]["max_joint_mm"], 1), f(d6old["pin_err_mm_max"], 0)))
w("- **M1 (position based).** Measured on its extracted rotations (what would be written), M1 in D2 changes up to %s degrees per step with %d joint jumps over 30 degrees; D2 hysteresis %s degrees / %s mm, D6 (non-rest) %s mm. It has %d steps with a backwards bend in D2 and a bone length error on its particles up to %s %%. Its extracted rotations differ from its particles by up to %s mm over all drags. M1 is the weaker method and was not tuned.\n" % (
    f(m1["D2"]["joint_angle_step_deg"]["max"], 0), m1["D2"]["joint_angle_jumps_over_30deg"], f(m1["D2"]["hysteresis"]["max_joint_angle_deg"], 0), f(m1["D2"]["hysteresis"]["max_joint_mm"], 0), f(m1["D6"]["hysteresis"]["max_joint_mm"], 0), m1["D2"]["hinge_backwards_steps"], f(m1["D2"]["particles_bone_len_err_pct_max"], 1), f(max(m1[d]["fk_vs_particles_mm_max"] for d in DR), 0)))
w("- M2 trades target accuracy for posture in D3 (a few mm, set by the weak neutral-pose pull). Joint limits and weights are hand-tuned guesses on these six drags and may be overfitted.\n")
w("- The first version of this report called the trunk the wall; that was a fault of the first write-back (hips + chest controls), now shown only as a comparison row.\n")
w("### What binds, and a proposed speed target (PROPOSAL, derived from the numbers)\n")
w("With one update per step the fixed headless cost (rig + 100k mesh evaluation + writing 21 controls) is **%s ms** (%s ms without the mesh). That, not the solver, is the floor: at 60 steps/s (16.7 ms) it leaves %s ms for everything else, at 30 steps/s (33.3 ms) %s ms. The numpy M2 takes %s to %s ms median (p95 up to %s ms), so it already fits both budgets headless; measured full steps with the mesh are %s to %s ms median.\n" % (
    f(fixed1, 1), f(fixed_nomesh, 1), f(16.7 - fixed1, 1), f(33.3 - fixed1, 1), f(min(m2[d]["solve_ms"]["median"] for d in DR), 1), f(max(m2[d]["solve_ms"]["median"] for d in DR), 1), f(max(m2[d]["solve_ms"]["p95"] for d in DR), 1),
    f(min(fk1m[d]["ms"]["total"]["median"] for d in fk1m), 1), f(max(fk1m[d]["ms"]["total"]["median"] for d in fk1m), 1)))
w("Proposal for a native solver: **at most 1 ms median and 2 ms p95 on this machine** (estimated 0.3 to 1.5 ms for M2 in C++, see above). That keeps the solver at or under a quarter of the fixed cost, so the budget at 60 steps/s goes to what is not measured here (drawing, undo, events). A native solver is not needed to reach 30 steps/s headless; it is needed to leave room at 60 steps/s, on slower machines and on heavier rigs.\n")
w("### Could the best method take a collision later?\n")
w("Yes, as one more constraint, with different effort per method. The best method here is M2 (damped least squares). A floor plane or a sphere/capsule against the body becomes one more task row that is only active while there is penetration: the row is the contact point's distance along the contact normal and its Jacobian uses the same formula already used for pins (axis cross (point minus joint) for the joints above the contact point), so the solver code stays the same and only the task list changes. The usual problems apply: the active set changes from step to step and can make the pose chatter at the activation boundary (a small margin and the damping help; the LM cost check has to include the contact rows), and capsule-capsule needs the closest points and their derivative each iteration. M1 takes a collision more naturally (project the particle out of the plane or capsule, one line in the constraint loop) but is the weaker method. Neither was built.\n")
w("### What was not measured and could overturn \"feasible\"\n")
w("- **Drawing and the real application loop:** viewport drawing, GPU upload and skinning, overlays, redraw, event handling, undo pushes, depsgraph notifiers. No real modal drag in a viewport was run. The numbers are a headless floor.\n- **IK-mode limbs:** the limbs were switched to FK at the rest pose. Posed limbs in IK mode (snapping on switch, IK targets, poles) were not tried; the write changes the IK/FK state, which an animator sees.\n- **Rigs with existing animation:** no keyed controls, NLA, drivers on the written controls, or other constraints on controls (all would fight the written values).\n- **Other rigs and other follow settings:** one rig, generated once, one machine. `neck_follow`/`head_follow` only at their defaults. A rig with a different spine, or without FK spine controls, needs different write-back code.\n- **Real characters:** the stand-in mesh is tubes with 3 influences; no corrective shapes, modifiers or heavy weights. Errors are read from bones, not skinned vertices.\n- **Not built:** a third solver, hand/head orientation pins, root rotation pins, collisions. The plan notes in `_misc/` were not read.\n- **Timing noise:** one clean run of 300 steps per drag; runs differed by roughly 5 to 10 percent during development.\n")
w("### Main remaining risk\n")
w("The bone mapping (`MAPPING` in `b0_skeleton.py`) and the write-back (`c_writeback.py`) are written by hand for this exact Rigify rig: which ORG bones give the skeleton, which controls take which rotations (the `spine_fk` chain, `torso` translation, the YXZ shoulder controls, the FK arm and leg chains), which helper bones only copy scale, and which constraints matter (the two Copy Rotation constraints on `MCH-ROT-neck` and `MCH-ROT-head` and their follow properties). That knowledge is exactly what a guessed rig description would have to supply for other rigs, and it is the part this spike cannot show to be guessable. The solver, the speed and the accuracy look comfortable by comparison.\n")
w("## Files\n")
w("`run_all.ps1` runs everything from a clean start (about 5 minutes) and writes this report and `run_status.json`. `a1_make_rig.py` (rig, counts), `a2_rig_cost.py` (update cost), `b0_skeleton.py` (reduced skeleton and mapping table), `b_run.py` (solvers and drags), `c_writeback.py` (write-back), `skel.py`, `solvers.py`, `drags.py`, `meshgen.py`, `common.py` (shared), `report_gen.py` (this report), `results.json` (raw numbers), `rig.blend`, `skeleton.json`. `review/` holds the reviewer's scripts and was left untouched.\n")
open(os.path.join(HERE, "RESULTS.md"), "w").write("\n".join(out))
print("wrote RESULTS.md")
