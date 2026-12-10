"""Plain python (not Bforartists). Collects the numbers of the whole kits and the extra runs into results/SUMMARY.json and prints them.
usage: python summarize.py"""
import json, glob, os, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def L(p):
    try: return json.load(open(p))
    except Exception: return None
def r3(x): return round(x, 3) if isinstance(x, float) else x
out = {}
# ---- whole kits
for kit in sorted(os.listdir(W + "/kits")) if os.path.isdir(W + "/kits") else []:
    R = W + "/kits/%s/results/" % kit; k = {}
    c = L(R + "check_map.json")
    if c:
        k["check"] = dict(problems=c.get("problems"), rest_vs_deform_max_mm=c["rest_vs_deform_mm"].get("max") if isinstance(c.get("rest_vs_deform_mm"), dict) else c.get("rest_vs_deform_mm"),
                          hinge_axes={n: r3(v.get("axis_angle_deg")) for n, v in (c.get("hinge_axes") or {}).items()} if isinstance(c.get("hinge_axes"), dict) else c.get("hinge_axes"),
                          fixed_with_control=c.get("fixed_joints_with_control"), fit_fk=[(f["pose"], r3(f["joint_max_mm"]), r3(f["angle_max"])) for f in c.get("fit_fk", [])],
                          fk_single_worst=c.get("fk_single_joint") if not isinstance(c.get("fk_single_joint"), (list, dict)) else None)
    t = L(R + "touch_rig_touch.json")
    if t: k["touch"] = dict(n_starts=t["n_starts"], worst_mesh_mm=r3(t["worst_mesh_mm"]), worst_rig_mm=r3(t["worst_rig_mm"]), worst_control_move_mm=r3(t["worst_control_move_mm"]), worst_control_turn_deg=r3(t["worst_control_turn_deg"]),
                            old_write_over_1mm=t["starts_with_old_write_loss_over_1mm"], absolute_rewrite_mesh_mm_max=r3(t["absolute_rewrite_mesh_mm_max"]),
                            groups={g: dict(n=s["n"], mesh=r3(s["worst_mesh_mm"]), move=r3(s["worst_control_move_mm"]), turn=r3(s["worst_control_turn_deg"])) for g, s in t["groups"].items()})
    p = L(R + "pinned_rig_pinned.json")
    if p: k["pinned"] = {n: {a: r3(b) for a, b in p[n].items()} for n in ("hand_within_puppet_limits", "hand_beyond_puppet_limits", "hips_within_puppet_limits", "hips_beyond_puppet_limits", "hand", "hips")}
    m = L(R + "memory_rig_memory.json")
    if m: k["memory"] = dict(n_edits=m["n_edits"], used=m["edits_where_remembered_pose_was_still_used"], worst_rig_mm=r3(m["worst_rig_mm"]), worst_mesh_mm=r3(m["worst_mesh_mm"]))
    kp = L(R + "keep_rig_keep.json")
    if kp: k["keep"] = kp["cases"]
    f = L(R + "t1_t2_fit_shift_mesh.json")
    if f:
        rows = f["fk"]["rows"]
        w = max(rows, key=lambda r: r["joints"]["angle_deg"]["max"])
        k["fit_fk"] = dict(joint_max_mm=r3(max(r["joints"]["dist_mm"]["max"] for r in rows)), angle_max_deg=r3(max(r["joints"]["angle_deg"]["max"] for r in rows)), worst_angle=w["joints"]["worst_angle"][:1],
                           twist_swing=w["angles"][:1], skin_mesh_max_mm=r3(max(r["mesh_skinned_puppet_vs_rig"]["max"] for r in rows)), skin_mesh_p95_mm=r3(max(r["mesh_skinned_puppet_vs_rig"]["p95"] for r in rows)),
                           lag_mesh_max_mm=r3(max(r["lag_during_drag"]["mesh_mm_max"] for r in rows)), snap_release_mesh_max_mm=r3(max(r["snap_release_mesh_mm"]["max"] for r in rows)),
                           drag_move_ms_median=r3(sorted(r["drag_move_ms_median"] for r in rows)[len(rows) // 2]), solver_ms_median=r3(sorted(r["solver"]["median_ms"] for r in rows)[len(rows) // 2]),
                           fit_warm_ms_per_update=r3(sorted(r["fit_warm"]["ms_per_update_median"] for r in rows)[len(rows) // 2]), unlisted_weight_share=f.get("skin_unlisted_weight_share"))
    h = L(R + "t4_foot_hold.json")
    if h: k["foot_hold"] = {md: {a: r3(b) for a, b in (h[md].get("slip", {}) if False else {}).items()} for md in ()}; k["foot_hold_raw"] = {md: {pn: r3(v["pos_mm_max"]) for pn, v in h[md]["slip"]["parts"].items()} for md in ("fk",) if "slip" in h[md]}
    q = L(R + "quality_q.json")
    if q:
        rs = [r for r in q["rows"] if r.get("form") == "press_e"]
        k["quality_press_e"] = dict(n=len(rs), drag_miss_mm_median=r3(sorted(r["drag_miss_mm"] for r in rs)[len(rs) // 2]), drag_miss_mm_max=r3(max(r["drag_miss_mm"] for r in rs)), pin_err_mm_max=r3(max(r["pin_err_mm_max"] for r in rs)),
                                   ms_keys=[a for a in rs[0] if "ms" in a], ms={a: r3(sorted(r[a] for r in rs if isinstance(r.get(a), (int, float)))[len(rs) // 2]) for a in rs[0] if "ms" in a and isinstance(rs[0][a], (int, float))})
    hv = L(R + "heavy_update_cost.json")
    if hv: k["heavy"] = {n: {a: r3(b) for a, b in v.items() if "ms" in a or a == "verts"} for n, v in hv.items() if isinstance(v, dict) and n in ("light", "dense_L4", "dense_L5")}
    for nm, fn in (("drift_rest", "drift_drift_rest.json"), ("drift_crouch", "drift_drift_crouch.json"), ("rigdrift", "rigdrift_rig_rigdrift.json")):
        d = L(R + fn)
        if d: k[nm] = {a: (r3(v.get("final_mm", v.get("drift_mm"))) if isinstance(v, dict) else None) for a, v in (d.get("rows") or {}).items()} if "rows" in d else "see file"
    out[kit] = k
# ---- extra runs
def glob1(tag, pat="*.json"):
    f = glob.glob(W + "/results/%s/%s" % (tag, pat)); return L(f[0]) if f else None
ex = {}
for tag in sorted(os.listdir(W + "/results")):
    if tag.startswith("rt_") and "touch" in tag and "keys" not in tag:
        d = glob1(tag, "touch_rig_touch.json")
        if d: ex[tag] = dict(n=d["n_starts"], worst_mesh_mm=r3(d["worst_mesh_mm"]), worst_rig_mm=r3(d["worst_rig_mm"]), worst_control_move_mm=r3(d["worst_control_move_mm"]), worst_control_turn_deg=r3(d["worst_control_turn_deg"]),
                             groups={g: dict(n=s["n"], mesh=r3(s["worst_mesh_mm"]), move=r3(s["worst_control_move_mm"]), turn=r3(s["worst_control_turn_deg"])) for g, s in d["groups"].items()})
    if tag.startswith("rt_") and "pinned" in tag:
        d = glob1(tag, "pinned_rig_pinned.json")
        if d: ex[tag] = {n: {a: r3(b) for a, b in d[n].items()} for n in ("hand_within_puppet_limits", "hand_beyond_puppet_limits", "hips_within_puppet_limits", "hips_beyond_puppet_limits", "hand", "hips")}
out["extra"] = ex
json.dump(out, open(W + "/results/SUMMARY.json", "w"), indent=1)
print(json.dumps(out, indent=1)[:200000])
