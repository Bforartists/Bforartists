import json, sys, numpy as np
R = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results/cloudrig/")
def L(t, v, m): return json.load(open(R + "%s_%s_%sb.json" % (t, v, m)))["rows"]
def Lm(v, m): return json.load(open(R + "moves_%s_%sb.json" % (v, m)))["rows"]
out = {}
for m in ("T", "LIKOR"):
    o = out[m] = {}
    for t in ("regress",):
        rows = {v: L(t, v, m) for v in ("v3", "v4_1", "v5")}
        key = lambda r: (r["start"], r["role"], r["size"])
        for v in rows: rows[v] = {key(r): r for r in rows[v] if "error" not in r}
        ks = set(rows["v3"]) & set(rows["v4_1"]) & set(rows["v5"])
        for v in rows:
            mm = [rows[v][k]["miss_mm"] for k in ks]; pm = [rows[v][k]["pinned_moved_mm"] for k in ks]
            o["regress_%s" % v] = dict(rows=len(ks), worst_miss=max(mm), worst_pinned=max(pm), worst_mesh=max(rows[v][k]["mesh_max_mm"] for k in ks), n_miss_over_20=sum(1 for x in mm if x > 20),
                                   hand06H_ik_rest=rows[v][("ik_rest", "hand", "0.06H")]["miss_mm"], hand2mm_ik_rest=rows[v][("ik_rest", "hand", "2mm")]["miss_mm"], hand1mm_ik_rest=rows[v][("ik_rest", "hand", "1mm")]["miss_mm"],
                                   hand01mm_ik_rest=rows[v][("ik_rest", "hand", "0.1mm")]["miss_mm"], worst_hand_over_IK_spine_starts=max(rows[v][k]["miss_mm"] for k in ks if k[0].startswith(("ik_", "both_ik", "mid", "many_ik", "mixed_ik", "turn40_tilt12_ik")) and k[1] in ("hand", "handL")))
        for a_, b_ in (("v3", "v5"), ("v4_1", "v5")):
            w = [(k, rows[b_][k]["miss_mm"] - rows[a_][k]["miss_mm"]) for k in ks]
            o["rows_v5_worse_than_%s_by_over_0.5mm" % a_] = sum(1 for k, d in w if d > 0.5); o["rows_v5_better_than_%s_by_over_0.5mm" % a_] = sum(1 for k, d in w if d < -0.5)
            o["worst_increase_v5_vs_%s" % a_] = max(w, key=lambda t: t[1]) if w else None
    mv = {v: Lm(v, m) for v in ("v3", "v4_1", "v5")}
    o["moves_ik_rest"] = {v: {r["n"]: round(r["miss_mm"], 2) for r in mv[v] if r["start"] == "ik_rest"} for v in mv}
    o["moves_ik_rest_fk_spine_basis_after_deg"] = None
    hid = {v: L("hidden", v, m) for v in ("v3", "v4_1", "v5")}
    o["hidden_chest_turn_deg"] = {v: {r["start"]: round(r["fk_state_chest_turn_deg"], 1) for r in hid[v]} for v in hid}
    o["hidden_points_mm"] = {v: {r["start"]: round(r["fk_state_chest_points_change_mm"], 1) for r in hid[v]} for v in hid}
    for t in ("anim", "switch"):
        rr = {v: [r for r in L(t, v, m) if "error" not in r] for v in ("v3", "v4_1", "v5")}
        o[t] = {v: dict(worst_miss=max(r["miss_mm"] for r in rr[v]), worst_miss_after_key=max(r["miss_after_key_mm"] for r in rr[v]), worst_outside_keys=max(r["mesh_outside_neighbour_keys_mm"] for r in rr[v]), rows=len(rr[v])) for v in rr}
    kk = {v: [r for r in L("k180", v, m) if "error" not in r] for v in ("v3", "v4_1", "v5")}
    o["k180"] = {v: dict(worst_miss=max(r["miss_mm"] for r in kk[v]), worst_step_after_deg=max(r["step_after_deg"] for r in kk[v]), worst_outside=max(r["outside_mm"] for r in kk[v]), by_kind={k: round(max(r["step_after_deg"] for r in kk[v] if r["kind"] == k), 1) for k in ("euler", "quat", "axis")}) for v in kk}
json.dump(out, open((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results/SUMMARY_CLOUDRIG_STAGE1.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
