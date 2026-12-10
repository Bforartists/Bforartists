"""Own script: reads the result files and writes results/CASE_TABLE.json (one entry per case of the report: v3 value, v4.1 value, files). Run from the work folder."""
import json
def L(p): return json.load(open(p))
T = {}
def put(case, mp, v3, v41, files, note=""): T[case + " | " + mp] = dict(v3=v3, v4_1=v41, files=files, note=note)
def dd(v, m): return {(r["start"], r["role"]): r for r in L("results/dd_%s_%s/d_drags_%s_%s.json" % (v, m, v, m))["drag"]}
def mi(v, m): return L("results/mi_%s_%s/micro_%s_%s.json" % (v, m, v, m))
def e2(v, m, mode): return L("results/e2%s_%s_%s/e2_eval_%s_%s.json" % (mode, v, m, v, m))
def e3(v, m): return L("results/e3_%s_%s/e3_misc_%s_%s.json" % (v, m, v, m))
S = L("results/SUMMARY.json")
for m in ("T", "LIKOR"):
    for mode, lab in (("fk", "FK state"), ("ik", "arms/legs IK, spine FK")):
        a = e2("v3", m, mode)["fit"]; b = e2("v4_1", m, mode)["fit"]
        for sc, sz in (("reach", 0.25), ("reach", 0.5), ("reach", 1.0), ("twist", 0.5)):
            x = [r for r in a if r["scenario"] == sc and r["size"] == sz][0]; y = [r for r in b if r["scenario"] == sc and r["size"] == sz][0]
            put("tool-path fit, joint max mm, %s %.2f, %s" % (sc, sz, lab), m, round(x["tool_joint_max_mm"], 2), round(y["tool_joint_max_mm"], 2), "results/e2%s_v3_%s, results/e2%s_v4_1_%s" % (mode, m, mode, m))
for m in ("T", "LIKOR"):
    x = [r for r in L("results/check_v3_%s/check_map.json" % m)["fit_fk"] if r["pose"] == "reach"][0]; y = [r for r in L("results/check_v4_1_%s/check_map.json" % m)["fit_fk"] if r["pose"] == "reach"][0]
    put("check: FK fit reach, joint max mm", m, round(x["joint_max_mm"], 2), round(y["joint_max_mm"], 2), "results/check_v3_%s, results/check_v4_1_%s" % (m, m))
    x = [r for r in L("results/check_v3_%s/check_map.json" % m)["fit_ik_found"] if r["pose"] == "reach"][0]; y = [r for r in L("results/check_v4_1_%s/check_map.json" % m)["fit_ik_found"] if r["pose"] == "reach"][0]
    put("check: IK fit as found reach, joint max mm", m, round(x["joint_max_mm"], 2), round(y["joint_max_mm"], 2), "same")
# touches and 2 mm drags
for m in ("T", "LIKOR"):
    a = e2("v3", m, "fk")["touch"]; b = e2("v4_1", m, "fk")["touch"]
    put("touch (22 starts of this run), worst mesh mm", m, round(max(r["mesh_mm"] for r in a), 2), round(max(r["mesh_mm"] for r in b), 2), "results/e2fk_v3_%s, e2fk_v4_1_%s" % (m, m), "v4.1 writes nothing for a touch, so 0 by construction")
    A = mi("v3", m)["micro"]; B = mi("v4_1", m)["micro"]
    fkst = [i for i, r in enumerate(A) if "IK spine" not in r["start"] and "stored" not in r["start"]]
    ikst = [i for i, r in enumerate(A) if "IK spine" in r["start"] or "stored" in r["start"]]
    put("2 mm drag from every joint, worst mesh mm, starts with the spine in FK (%d starts)" % len(fkst), m, round(max(A[i]["worst_mesh_mm"] for i in fkst), 2), round(max(B[i]["worst_mesh_mm"] for i in fkst), 2), "results/mi_v3_%s, mi_v4_1_%s" % (m, m), "a clean 2 mm drag moves the mesh about 4 to 7 mm (shoulder lever)")
    put("2 mm drag from every joint, worst mesh mm, starts with the spine in stored IK state (%d starts)" % len(ikst), m, round(max(A[i]["worst_mesh_mm"] for i in ikst), 2), round(max(B[i]["worst_mesh_mm"] for i in ikst), 2), "same")
    for i, r in enumerate(A):
        if r["start"].startswith("TORSO") or "moved" in r["start"] or r["start"].startswith("rest, stored"):
            put("2 mm drag, worst mesh mm: " + r["start"], m, round(r["worst_mesh_mm"], 2), round(B[i]["worst_mesh_mm"], 2), "same")
# gain: real drags
for m in ("T", "LIKOR"):
    a = dd("v3", m); b = dd("v4_1", m)
    for st in ("rest, FK state", "rest, stored state (all IK, Spine_ik 1)", "FK-Spine Z 30", "FK-Chest Y 30", "HipsLower-Spine X 30", "CHST-Spine Y 30 (IK spine)", "HIP-Spine X 20 (IK spine)", "combined FK spine", "combined IK spine (stored)",
               "TORSO-Spine Z 30 (turn)", "TORSO-Spine Z 90 (turn)", "FK-UpperArm.R moved 40 mm up", "FK-Thigh.L moved 40 mm fwd", "IK-Foot.L down 0.08 H (beyond reach)"):
        for role in ("hand", "hips", "chest", "foot"):
            x = a[(st, role)]; y = b[(st, role)]
            put("real drag %s from [%s]: target miss mm / pinned parts moved mm" % (role, st), m, "%.2f / %.2f" % (x["rig_miss_mm"], x["pinned_all_joints_moved_mm"]), "%.2f / %.2f" % (y["rig_miss_mm"], y["pinned_all_joints_moved_mm"]), "results/dd_v3_%s, dd_v4_1_%s" % (m, m))
# torso touch (e3)
for m in ("T", "LIKOR"):
    a = e3("v3", m)["torso_turn"]; b = e3("v4_1", m)["torso_turn"]
    for k in a:
        put("body control turned, touch: mesh mm, control angle after the touch (deg)", m + " " + k, "%.2f / %s" % (a[k]["mesh_mm"], a[k]["torso_euler_after"]), "%.2f / %s" % (b[k]["mesh_mm"], b[k]["torso_euler_after"]), "results/e3_v3_%s, e3_v4_1_%s" % (m, m))
    a = e3("v3", m)["euler"]; b = e3("v4_1", m)["euler"]
    for k in a:
        put("Euler key, touch at frame 11 then key: worst mesh mm over frames 3..19, value at frame 11 after", m + " " + k, "%.1f / %s" % (max(v["mesh_mm"] for v in a[k]["moved_after_key"].values()), a[k]["euler_frame11_after_zero_drag"]), "%.1f / %s" % (max(v["mesh_mm"] for v in b[k]["moved_after_key"].values()), b[k]["euler_frame11_after_zero_drag"]), "results/e3_v3_%s, e3_v4_1_%s" % (m, m))
    a = e3("v3", m)["reach"]; b = e3("v4_1", m)["reach"]
    for k in a:
        put("hips drag 0.05 H, IK foot target beyond reach: pinned foot moved mm (rig alone: %.1f)" % a[k]["foot_moved_by_rig_alone_mm"], m + " " + k, round(a[k]["foot_moved_by_puppet_hips_drag_mm"], 2), round(b[k]["foot_moved_by_puppet_hips_drag_mm"], 2), "results/e3_v3_%s, e3_v4_1_%s" % (m, m))
    a = e3("v3", m)["memory"]; b = e3("v4_1", m)["memory"]
    put("memory: worst zero-length drag rig mm over 5 edits", m, round(max(r["zero_drag_rig_mm"] for r in a), 2), round(max(r["zero_drag_rig_mm"] for r in b), 2), "results/e3_*")
# keys past 180 kit tests
for m in ("T", "LIKOR"):
    ta = L("results/rt_v3_%s_touchkeys_cr/touchkeys_touchkeys.json" % m); tb = L("results/rt_v4_1_%s_touchkeys_cr/touchkeys_touchkeys.json" % m)
    for kind in ("euler", "quat", "axis"):
        for where in ("at key", "between keys"):
            f = lambda t: round(max(x["mesh_mm_max_over_frames"] for x in t["rows"] if x["kind"] == kind and x["at_key"] == (where == "at key")), 2)
            put("touchkeys %s, %s: worst mesh mm over frames 1..37 (12 grabs-cases)" % (kind, where), m, f(ta), f(tb), "results/rt_v3_%s_touchkeys_cr, rt_v4_1_%s_touchkeys_cr" % (m, m))
    da = L("results/rt_v3_%s_dragkeys_cr/dragkeys_dragkeys.json" % m); db = L("results/rt_v4_1_%s_dragkeys_cr/dragkeys_dragkeys.json" % m)
    for kind in ("euler", "quat", "axis"):
        f = lambda d: "%.1f -> %.1f deg" % (max(x["step_deg_before"] for x in d["rows"] if x["kind"] == kind), max(x["step_deg_after"] for x in d["rows"] if x["kind"] == kind))
        put("dragkeys %s: largest turn between neighbouring frames before -> after a real hand drag" % kind, m, f(da), f(db), "results/rt_*_dragkeys_cr")
    ra = L("results/rt_v3_%s_repeat_cr/repeat_repeat.json" % m); rb = L("results/rt_v4_1_%s_repeat_cr/repeat_repeat.json" % m)
    put("repeat: 50 touches through the remembered pose, worst mesh mm over frames (euler/quat/axis/quat linear/static)", m, [round(x["after"]["50"]["mesh_mm_max_over_frames"], 2) for x in ra["rows"]], [round(x["after"]["50"]["mesh_mm_max_over_frames"], 2) for x in rb["rows"]], "results/rt_*_repeat_cr")
# kit levels
for m, v3k, v41k, v3p in (("T", "v3_T", "v4_1_T", "T"), ("LIKO", "v3_LIKO", "v4_1_LIKO", "LIKO"), ("LIKOR", None, "v4_1_LIKOR", "LIKOR")):
    a = S.get("v3puppet_4.1starts_" + v3p); b = S[v41k]
    for g in ("fk_loc", "body_turn", "keyed_past180", "fk_turn", "unwritten_control", "combined", "scale_length"):
        put("kit touch group %s (same 275-277 starts): worst mesh mm; worst control move mm / turn deg" % g, m, "%.2f; %.1f / %.1f" % (a["touch"]["groups"][g]["worst_mesh_mm"], a["touch"]["groups"][g]["control_move_mm"], a["touch"]["groups"][g]["control_turn_deg"]),
            "%.2f; %.1f / %.1f" % (b["touch"]["groups"][g]["worst_mesh_mm"], b["touch"]["groups"][g]["control_move_mm"], b["touch"]["groups"][g]["control_turn_deg"]), "results/rt_v3_%s_touch, %s/results/touch_rig_touch.json" % (m, "kit_" + v41k))
    put("kit touch all starts: worst mesh mm; starts over 1 mm", m, "%.2f; %d of %d" % (a["touch"]["worst_mesh_mm"], a["touch"]["starts_over_1mm"], a["touch"]["n_starts"]), "%.2f; %d of %d" % (b["touch"]["worst_mesh_mm"], b["touch"]["starts_over_1mm"], b["touch"]["n_starts"]), "same")
    for role in ("hand", "hips"):
        put("kit pinned %s drags (same starts): pinned moved max mm; rows pinned over 1 mm; miss median / max mm" % role, m, "%.2f; %d; %.2f / %.1f" % (a["pinned"][role]["pinned_moved_max_mm"], a["pinned"][role]["rows_pinned_over_1mm"], a["pinned"][role]["miss_median_mm"], a["pinned"][role]["miss_max_mm"]),
            "%.2f; %d; %.2f / %.1f" % (b["pinned"][role]["pinned_moved_max_mm"], b["pinned"][role]["rows_pinned_over_1mm"], b["pinned"][role]["miss_median_mm"], b["pinned"][role]["miss_max_mm"]), "results/rt_v3_%s_pinned, kit_%s" % (m, v41k))
    for g in ("fk_loc", "body_turn"):
        put("kit pinned group %s: pinned moved max mm / dragged miss max mm" % g, m, "%.1f / %.1f" % (a["pinned"]["groups"][g]["pinned_moved_max_mm"], a["pinned"]["groups"][g]["miss_max_mm"]), "%.1f / %.1f" % (b["pinned"]["groups"][g]["pinned_moved_max_mm"], b["pinned"]["groups"][g]["miss_max_mm"]), "same")
for m, v3k, v41k in (("T", "v3_T", "v4_1_T"), ("LIKO", "v3_LIKO", "v4_1_LIKO")):
    a = S[v3k]; b = S[v41k]
    put("drift through the rig (200 cycles), mm: remembered hand / foot", m, "%.1f / %.1f" % (a["rigdrift_mm"]["remembered|hand"], a["rigdrift_mm"]["remembered|foot"]), "%.1f / %.1f" % (b["rigdrift_mm"]["remembered|hand"], b["rigdrift_mm"]["remembered|foot"]), "kit_%s, kit_%s rigdrift_rig_rigdrift.json" % (v3k, v41k))
    put("drift through the rig (200 cycles), mm: re-read hand / foot", m, "%.1f / %.1f" % (a["rigdrift_mm"]["re-read|hand"], a["rigdrift_mm"]["re-read|foot"]), "%.1f / %.1f" % (b["rigdrift_mm"]["re-read|hand"], b["rigdrift_mm"]["re-read|foot"]), "same")
    put("foot hold slip mm: FK / FK retimed / FK keys by puppet / IK as found", m, [round(a["foot_hold"][k], 3) for k in ("fk_slip_mm", "fk_retimed_mm", "fk_puppet_keys_mm", "ik_found_mm")], [round(b["foot_hold"][k], 3) for k in ("fk_slip_mm", "fk_retimed_mm", "fk_puppet_keys_mm", "ik_found_mm")], "t4_foot_hold.json of both kits")
    put("memory (kit): worst rig mm; edits that still used the remembered pose", m, "%.2f; %d of %d" % (a["memory"]["worst_rig_mm"], len(a["memory"]["used"]), a["memory"]["n_edits"]), "%.2f; %d of %d" % (b["memory"]["worst_rig_mm"], len(b["memory"]["used"]), b["memory"]["n_edits"]), "memory_rig_memory.json")
    fk = "Euler FK keys (kit keep): all joints at frame 11 / 5 / 16 mm; pinned limb joints 11 / 5 / 16"
    kk = lambda s: "%.1f / %.1f / %.1f; %.2f / %.2f / %.2f" % tuple([s["keep"]["keys made with the rig's own controls (FK)"][k] for k in ("frame11_all_joints_mm", "frame5_all_joints_mm", "frame16_all_joints_mm", "frame11_pinned_limb_joints_mm", "frame5_pinned_limb_joints_mm", "frame16_pinned_limb_joints_mm")])
    put(fk, m, kk(a), kk(b), "keep_rig_keep.json")
    ff = lambda s, key: [round(s[key][k]["joint_max_mm"], 3) for k in ("reach 0.25", "reach 0.50", "reach 1.00", "crouch 0.50", "twist 0.50")]
    put("kit f1 FK fit joint max mm (reach .25/.5/1, crouch .5, twist .5)", m, ff(a, "fit_fk"), ff(b, "fit_fk"), "t1_t2_fit_shift_mesh.json")
    put("kit f1 IK fit as found joint max mm (same poses)", m, ff(a, "fit_ik_found"), ff(b, "fit_ik_found"), "same")
json.dump(T, open("results/CASE_TABLE.json", "w"), indent=1)
for k, v in T.items(): print(k, "|", v["v3"], "->", v["v4_1"])
