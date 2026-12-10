import json, os, glob
import numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/")
def L(sn, v):
    p = W + "results/%s_%s.json" % (sn, v)
    return (json.load(open(p)), np.load(W + "results/npz/%s_%s.npz" % (sn, v))) if os.path.exists(p) else (None, None)
out = {}; undo_j = 0; undo_m = 0; undo_c = 0; n_drags = 0; exc = 0
for p in glob.glob(W + "results/*_*.json"):
    b = os.path.basename(p)
    if b.startswith(("sweep", "picture", "summary")): continue
    d = json.load(open(p))
    if "records" not in d: continue
    for r in d["records"]:
        n_drags += 1; undo_j = max(undo_j, r["undo_joint_diff_mm"]); undo_m = max(undo_m, r["undo_mesh_diff_mm"]); undo_c = max(undo_c, r["undo_channel_diff"]); exc = max(exc, r["limit_excess_max_deg"])
print("drags with undo check: %d | worst joint diff %.3e mm | mesh %.3e mm | channel %.3e | worst limit excess %.3f deg" % (n_drags, undo_j, undo_m, undo_c, exc))
out["undo"] = dict(n=n_drags, joint_mm=undo_j, mesh_mm=undo_m, channel=undo_c, limit_excess_deg=exc)
print("\nS scenarios: per variant, worst over targets (median miss in brackets)")
S = {}
for sn in ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]:
    for v in ["D", "Bs", "B", "Bh", "X"]:
        d, a = L(sn, v)
        if d is None: continue
        R = d["records"]; g = lambda k: [r["named_move_mm"][k] for r in R]
        row = dict(n=len(R), miss_max=max(r["target_miss_mm"] for r in R), miss_med=float(np.median([r["target_miss_mm"] for r in R])), pin_max=max(r["pin_move_max_mm"] for r in R),
                   head_max=max(g("head")), chest_max=max(g("chest")), hips_max=max(g("hips")), handL_max=max(g("handL")), footL_max=max(g("footL")), footR_max=max(g("footR")),
                   head_med=float(np.median(g("head"))), exc=max(r["limit_excess_max_deg"] for r in R), n_over10=sum(1 for r in R if r["target_miss_mm"] > 10), n_over50=sum(1 for r in R if r["target_miss_mm"] > 50),
                   at_limit=sorted(set(j for r in R for j in r["at_limit"])), unsettled=sum(1 for r in R if not r["fit_settled"]))
        S[sn + "_" + v] = row
        print("%s %-3s miss max %6.1f (med %5.1f) n>10: %d n>50: %d | pins %5.2f | head max %4.0f (med %4.0f) chest %4.0f hips %4.0f handL %4.0f feet %4.0f/%4.0f | exc %.2f | at-limit %s" % (
            sn, v, row["miss_max"], row["miss_med"], row["n_over10"], row["n_over50"], row["pin_max"], row["head_max"], row["head_med"], row["chest_max"], row["hips_max"], row["handL_max"], row["footL_max"], row["footR_max"], row["exc"], [x.replace("mixamorig:", "") for x in row["at_limit"]]))
out["S"] = S
print("\nK scenarios")
K = {}
for sn in ["K1a", "K1b", "K1c", "K2", "K3", "K4", "K5", "K6", "K7"]:
    for v in ["pin", "Lw", "Ll", "Lk"]:
        d, a = L(sn, v)
        if d is None: continue
        R = d["records"]
        row = dict(miss_max=max(r["target_miss_mm"] for r in R), head_world_max=max(r["head_world_turn_deg"] for r in R), head_local_max=max(r["head_local_turn_deg"] for r in R),
                   frozen_world_max=max(r["frozen_world_turn_max_deg"] for r in R), frozen_local_max=max(r["frozen_local_turn_max_deg"] for r in R), head_move_max=max(r["named_move_mm"]["head"] for r in R),
                   hips_move_max=max(r["named_move_mm"]["hips"] for r in R), handL_max=max(r["named_move_mm"]["handL"] for r in R), feet_max=max(max(r["named_move_mm"]["footL"], r["named_move_mm"]["footR"]) for r in R),
                   free_turn_max=max(r["free_joint_turn_max_deg"] for r in R), pin_max=max(r["pin_move_max_mm"] for r in R))
        K[sn + "_" + v] = row
        print("%s %-4s miss max %6.1f | head turn world %5.1f local %5.1f | frozen part world %5.1f local %5.2f | head move %4.0f hips %4.0f handL %4.0f feet %4.0f | pin %.2f" % (
            sn, v, row["miss_max"], row["head_world_max"], row["head_local_max"], row["frozen_world_max"], row["frozen_local_max"], row["head_move_max"], row["hips_move_max"], row["handL_max"], row["feet_max"], row["pin_max"]))
out["K"] = K
print("\nV scenarios (per kind, worst/mean over targets)")
V = {}
kinds = ["none", "Ploc", "Prot", "Pboth", "Lloc", "Lrotl", "Lrotw", "Lboth", "Lloc_k", "Lrotl_k", "Lboth_k"]
for sn in ["V1", "V1b", "V2", "V3"]:
    base, ba = L(sn, "none")
    for k in kinds:
        d, a = L(sn, k)
        if d is None: continue
        R = d["records"]
        row = dict(miss_max=max(r["target_miss_mm"] for r in R), joint_moved_mean=float(np.mean([r["test_joint_move_mm"] for r in R])), joint_move_max=max(r["test_joint_move_mm"] for r in R),
                   world_turn_max=max(r["test_joint_world_turn_deg"] for r in R), local_turn_max=max(r["test_joint_local_turn_deg"] for r in R), parent_turn_max=max(r["parent_joint_local_turn_deg"] for r in R),
                   pin_max=max(r["pin_move_max_mm"] for r in R), head_max=max(r["named_move_mm"]["head"] for r in R), exc=max(r["limit_excess_max_deg"] for r in R),
                   frozen_local_max=max(r["frozen_local_turn_max_deg"] for r in R))
        row["max_joint_diff_vs_none_mm"] = float(np.linalg.norm(a["P1"] - ba["P1"], axis=2).max() * 1e3)
        pr, pa = L(sn, "Prot")
        row["max_joint_diff_vs_Prot_mm"] = float(np.linalg.norm(a["P1"] - pa["P1"], axis=2).max() * 1e3)
        kk, ka = (L(sn, k[:-2]) if k.endswith("_k") else (None, None))
        row["max_joint_diff_vs_exact_lock_mm"] = float(np.linalg.norm(a["P1"] - ka["P1"], axis=2).max() * 1e3) if ka is not None else None
        V[sn + "_" + k] = row
        print("%-4s %-8s miss max %6.1f | joint moved max %5.0f turn world %5.1f local %5.1f (parent %5.1f) | pins %.2f head %4.0f | diff vs none %.2f vs Prot %.2f vs exact %s mm | frozen local %.2f" % (
            sn, k, row["miss_max"], row["joint_move_max"], row["world_turn_max"], row["local_turn_max"], row["parent_turn_max"], row["pin_max"], row["head_max"], row["max_joint_diff_vs_none_mm"], row["max_joint_diff_vs_Prot_mm"],
            ("%.3f" % row["max_joint_diff_vs_exact_lock_mm"]) if row["max_joint_diff_vs_exact_lock_mm"] is not None else "-", row["frozen_local_max"]))
out["V"] = V
print("\nK: Lk vs Ll joint differences, Lw vs Ll")
for sn in ["K1b", "K1c", "K2", "K3", "K4", "K5", "K6", "K7"]:
    _, al = L(sn, "Ll"); _, ak = L(sn, "Lk"); _, aw = L(sn, "Lw"); _, ap = L(sn, "pin")
    print(sn, "Lk-Ll %.2f | Lw-Ll %.1f | pin-Ll %.1f | pin-Lw %.1f mm (max joint, all targets)" % tuple(float(np.linalg.norm(x - y, axis=2).max() * 1e3) for x, y in ((ak["P1"], al["P1"]), (aw["P1"], al["P1"]), (ap["P1"], al["P1"]), (ap["P1"], aw["P1"]))))
json.dump(out, open(W + "results/summary.json", "w"), indent=1)
