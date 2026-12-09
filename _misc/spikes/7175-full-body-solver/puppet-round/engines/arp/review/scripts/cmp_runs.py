"""Compare the headline numbers of two kit result folders (the tester's and my re-run). Plain Python, no Blender."""
import json, sys, os
A, B = sys.argv[1], sys.argv[2]
def J(d, f):
    p = os.path.join(d, f)
    return json.load(open(p)) if os.path.exists(p) else None
rows = []
def add(label, fa, fb): rows.append((label, fa, fb))
for d, tag in ((A, "a"), (B, "b")): pass
def get(d):
    o = {}
    t = J(d, "touch_rig_touch.json")
    if t:
        o["touch worst mesh mm"] = t["worst_mesh_mm"]; o["touch worst rig mm"] = t["worst_rig_mm"]; o["touch control move mm"] = t["worst_control_move_mm"]; o["touch starts"] = t["n_starts"]
        o["touch old-write loss >1mm starts"] = t["starts_with_old_write_loss_over_1mm"]
        for g, v in t["groups"].items(): o["touch group %s mesh mm" % g] = v["worst_mesh_mm"]
    p = J(d, "pinned_rig_pinned.json")
    if p:
        for k in ("hand", "hips", "hand_within_puppet_limits", "hips_within_puppet_limits", "hand_beyond_puppet_limits", "hips_beyond_puppet_limits"):
            for kk, vv in p[k].items(): o["pinned %s %s" % (k, kk)] = vv
    m = J(d, "memory_rig_memory.json")
    if m:
        o["memory worst rig mm"] = m["worst_rig_mm"]; o["memory edits still used"] = len(m["edits_where_remembered_pose_was_still_used"])
    k = J(d, "keep_rig_keep.json")
    if k:
        for lab, r in k["cases"].items():
            o["keep %s written/changed" % lab[:30]] = "%d/%d" % (r["controls_written"], r["controls_changed"])
            o["keep %s pinned 11/5/16" % lab[:30]] = "%.2f/%.2f/%.2f" % (r["frame11_pinned_limb_joints_mm"], r["frame5_pinned_limb_joints_mm"], r["frame16_pinned_limb_joints_mm"])
    dr = J(d, "drift_rig_drift.json")
    if dr:
        for kk, v in dr["rows"].items(): o["drift %s" % kk] = v["final_mm"]
    mg = J(d, "magnet_rig_magnet.json")
    if mg:
        for kk, v in mg["rows"].items():
            if kk.startswith("exact|rest"): o["magnet %s alone" % kk] = v["solver_alone_on_last_back_leg_mm"]; o["magnet %s bitforbit" % kk] = v["bit_for_bit_the_stored_start"]
            if kk.startswith("offpath|rest"): o["magnet %s drift" % kk] = v["drift_mm"]
            if kk.startswith("tour"): o["magnet %s" % kk] = v["after_100_returns_mm"]
    rd = J(d, "rigdrift_rig_rigdrift.json")
    if rd:
        for kk, v in rd["rows"].items(): o["rigdrift %s" % kk] = v["drift_mm"]
    st = J(d, "stretch_rig_stretch.json")
    if st and st.get("animations"):
        for kk, v in st["animations"].items(): o["stretch %s joints mm" % kk[:8]] = v["joints_mm_max"]; o["stretch %s frames" % kk[:8]] = v["frames_changed_over_1mm"]
    f = J(d, "t1_t2_fit_shift_mesh.json")
    if f:
        for mode in f:
            if mode == "info": continue
            v = f[mode]
            def rowsof(x):
                if isinstance(x, dict) and "rows" in x: return x["rows"]
                if isinstance(x, dict):
                    out = []
                    for y in x.values(): out += rowsof(y)
                    return out
                return []
            rs = rowsof(v)
            if rs:
                o["fit %s joint max mm" % mode] = max(r["joints"]["dist_mm"]["max"] for r in rs)
                o["fit %s angle max deg" % mode] = max(r["joints"]["angle_deg"]["max"] for r in rs)
                o["fit %s mesh max mm" % mode] = max(r["mesh_skinned_puppet_vs_rig"]["max"] for r in rs)
                o["fit %s ratio min" % mode] = min(r["limb_segment_ratio"]["min"] for r in rs)
                o["fit %s knee miss max mm" % mode] = max([r["solver"]["drag_miss_mm"] for r in rs if r["pose"] == "knee"] or [0])
    h = J(d, "t4_foot_hold.json")
    if h:
        o["hold fk slip"] = h["fk"]["slip"]["pos_mm_max"]; o["hold fk+keys"] = h["fk"]["generated_keys"]["slip"]["pos_mm_max"]; o["hold fk+keys retimed"] = h["fk"]["generated_keys"]["retime_B_to_30"]["pos_mm_max"]
        o["hold ik found"] = h["ik"]["found"]["slip"]["pos_mm_max"]
    return o
a, b = get(A), get(B)
for k in sorted(set(a) | set(b)):
    va, vb = a.get(k), b.get(k)
    fmt = lambda v: ("%.4f" % v if isinstance(v, float) else str(v))
    flag = ""
    if isinstance(va, float) and isinstance(vb, float) and abs(va - vb) > max(0.01, 0.01 * abs(va)): flag = "  <-- differs"
    print("%-70s %14s %14s%s" % (k, fmt(va), fmt(vb), flag))
