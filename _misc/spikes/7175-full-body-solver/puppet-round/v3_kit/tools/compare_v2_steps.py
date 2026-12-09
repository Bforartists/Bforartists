"""v2 steps: the tester's v2 results (v2 frozen) against the v3 kit run on the Rigify light biped (v3 code, v3 map)."""
import json, os
V = "<work>/v3_kit"; V2 = "<work>/v2"
J = lambda p: json.load(open(p))
def mx(it): it = list(it); return max(it) if it else None
def row(label, a, b, d=2):
    fm = lambda x: "-" if x is None else ("%." + str(d) + "f") % x
    print("| %s | %s | %s |" % (label, fm(a), fm(b)))
print("| item | v2 frozen (v2 results) | v3 (v3 code, v3 map) |\n|---|---|---|")
for name, path in (("FK fit", ["fk"]), ("IK fit as found", ["ik", "found"]), ("IK fit stretch off", ["ik", "off"])):
    out = []
    for base in (V2 + "/results", V + "/results"):
        d = J(base + "/t1_t2_fit_shift_mesh.json")
        for p in path: d = d[p]
        rows = d["rows"] if isinstance(d, dict) else d
        out.append(rows)
    for lab, fn in (("joint max mm", lambda r: r["joints"]["dist_mm"]["max"] if isinstance(r["joints"]["dist_mm"], dict) else r["joints"]["dist_mm"]),
                    ("skinned mesh puppet vs rig max mm", lambda r: r["mesh_skinned_puppet_vs_rig"]["max"]),
                    ("lag mesh max mm", lambda r: r["lag_during_drag"]["mesh_mm_max"]),
                    ("drag miss max mm", lambda r: r["solver"]["drag_miss_mm"]),
                    ("limb length ratio min", lambda r: r["limb_segment_ratio"]["min"])):
        try: row("%s: %s" % (name, lab), mx(fn(r) for r in out[0]), mx(fn(r) for r in out[1]), 2)
        except Exception as e: print("| %s: %s | n/a | n/a (%s) |" % (name, lab, type(e).__name__))
for key in ("fk", "ik_stretch_found", "ik_stretch_off"):
    for lab, fn in (("frame 1 vs rest mm", lambda r: r["frame1_vs_rest"]["dist_mm"]["max"]), ("read-back vs solved mm", lambda r: r["readback_vs_solved"]["dist_mm"]["max"]), ("after reload mm", lambda r: r["after_reload"]["rig_vs_fitted_rig"]["dist_mm"]["max"])):
        a = mx(fn(r) for r in J(V2 + "/results/t3_roundtrip.json")[key]["rows"]); b = mx(fn(r) for r in J(V + "/results/t3_roundtrip.json")[key]["rows"])
        row("round trip %s: %s" % (key, lab), a, b, 3)
for lab, path in (("hold FK slip mm", ["fk", "slip", "pos_mm_max"]), ("hold FK retimed mm", ["fk", "retime_B_to_30", "pos_mm_max"]), ("hold IK found mm", ["ik", "found", "slip", "pos_mm_max"]), ("hold IK off mm", ["ik", "off", "slip", "pos_mm_max"])):
    vals = []
    for base in (V2, V):
        d = J(base + "/results/t4_foot_hold.json")
        try:
            for p in path: d = d[p]
            vals.append(d)
        except Exception: vals.append(None)
    row(lab, vals[0], vals[1], 2)
for lab, key in (("touch FK (rig read back) default form worst skeleton move mm", "fk"),):
    a = J(V2 + "/results/solver/touch_fk.json")["rig_readback"]; b = J(V + "/results/touch_fk.json")["rig_readback"]
    for form in ("legacy", "press_e"): row("touch FK %s worst mm" % form, mx(r["forms"][form]["worst_move_mm"] for r in a), mx(r["forms"][form]["worst_move_mm"] for r in b))
a = J(V2 + "/results/solver/touch_ik.json"); b = J(V + "/results/touch_ik.json")
for sm in ("found", "off"):
    for form in ("legacy", "press_e"): row("touch IK stretch %s %s worst mm" % (sm, form), mx(r["forms"][form]["worst_move_mm"] for r in a[sm]["rig_readback"]), mx(r["forms"][form]["worst_move_mm"] for r in b[sm]["rig_readback"]))
a = J(V2 + "/results/solver/quality_all.json")["rows"]; b = J(V + "/results/quality_q.json")["rows"]
for lab, k in (("quality press_e drag miss max mm (knee excluded)", "drag_miss_mm"), ("quality press_e pin error max mm", "pin_err_mm_max")):
    row(lab, mx(r[k] for r in a if r["form"] == "press_e" and r["pose"] != "knee"), mx(r[k] for r in b if r["form"] == "press_e" and r["pose"] != "knee"), 3)
a = J(V2 + "/results/r3_writer.json")["rows"]; b = J(V + "/results/r3_writer.json")["rows"]
for var in sorted(set(r["variant"] for r in a)): row("writer %s joint max mm" % var, mx(r["joint_max_mm"] for r in a if r["variant"] == var), mx(r["joint_max_mm"] for r in b if r["variant"] == var), 2)
a = J(V2 + "/results/heavy_update_cost.json"); b = J(V + "/results/heavy_update_cost.json")
for k in ("light", "dense_L4", "dense_L5"): row("update ms median %s (%d verts; timing, other processes ran)" % (k, b[k]["verts"]), a[k]["update_ms_median"], b[k]["update_ms_median"], 1)
# drift (kit steps, press_e)
def drift_v2(role, start):
    st = start.replace(":", "_").replace("+", "_").replace(".", "_")
    p = V2 + "/results/solver/drift_%s_%s.json" % (role, st)
    d = J(p); k = [k for k in d if k != "info" and d[k].get("form") == "press_e" and d[k]["role"] == role]
    return d[k[0]]["rows"][-1]["mm"] if k else None
def drift_v3(role, tagname):
    d = J(V + "/results/drift_%s.json" % tagname); return d["press_e|%s" % role]["rows"][-1]["mm"]
for st, tg in (("rest", "drift_rest"), ("crouch:0.4", "drift_crouch")):
    for role in ("hand", "hips", "foot", "chest"):
        try: row("kit drift press_e %s %s, 200 cycles mm" % (st, role), drift_v2(role, st), drift_v3(role, tg), 1)
        except Exception as e: print("| kit drift %s %s | n/a | n/a (%s) |" % (st, role, type(e).__name__))
