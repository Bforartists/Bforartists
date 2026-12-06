import json, numpy as np, glob, sys
R = "D:/bfa_spikes_work/7175-settings/results/"
def load(prefix):
    D = {}
    for f in sorted(glob.glob(R + prefix + "_*.json")): D.update(json.load(open(f)))
    return D
out = []
# ---- limits
L = load("lab_limits")
rigs = list(L)
short = {"Rigify human (part 1)": "Rigify", "cartoon character": "cartoon", "Body Mechanics metarig": "BM metarig", "Body Mechanics Jack": "BM Jack", "Body Mechanics Jill": "BM Jill", "Mixamo X Bot": "Mixamo", "wooden doll": "doll", "MrBHead": "MrBHead", "Rain v2": "Rain", "sky": "sky"}
order = ["Rigify human (part 1)", "sky", "cartoon character", "Rain v2", "MrBHead", "Mixamo X Bot", "Body Mechanics metarig", "Body Mechanics Jack", "Body Mechanics Jill", "wooden doll"]
def table(cfgs, drag, field="mean", title=""):
    out.append("\n**%s** (hips target miss, mm, %s over 300 steps, joint level, solver only)\n" % (title, field))
    out.append("| setting | " + " | ".join(short[r] for r in order) + " |"); out.append("|---|" + "---|" * len(order))
    for c in cfgs:
        row = []
        for r in order:
            d = L[r].get(c, {}).get(drag)
            row.append("%.1f" % d["drag_err_mm"][field] if d else "-")
        out.append("| %s | %s |" % (c, " | ".join(row)))
sweep = ["rest46 (spike)", "rest40", "rest50", "rest55", "rest60", "rest69"]
anat = ["anat_ankle dorsi20", "anat_ankle dorsi30", "anat_ankle dorsi35", "anat_ankle dorsi40", "anat_ankle dorsi45", "anat_ankle dorsi50"]
table(sweep + anat, "D3", "mean", "D3 (hips down 35 cm of 0.925 m leg scale), ankle limit")
table(sweep + anat, "D3s", "mean", "D3s (hips down 22 cm), ankle limit")
out.append("\nAnkle at its limit, steps of 300 (D3):\n")
out.append("| setting | " + " | ".join(short[r] for r in order) + " |"); out.append("|---|" + "---|" * len(order))
for c in sweep + anat:
    out.append("| %s | %s |" % (c, " | ".join(str(L[r].get(c, {}).get("D3", {}).get("ankle_at_limit_steps", "-")) for r in order)))
out.append("\nRest-pose offset of the ankle used by the rule (dorsiflexion of the rest pose, degrees = anatomical limit minus rest-frame limit):\n")
row = []
for r in order:
    rg = L[r].get("anat_ankle dorsi45", {}).get("ankle_range_in_rest_frame_deg")
    row.append("%s: [%.0f, %.0f]" % (short[r], rg[0], rg[1]) if rg else "-")
out.append("; ".join(row))
out.append("\nOther joints under the rule (anat_lower = ankle + hips, anat_all = + spine, neck, head, knee/elbow maxima), dorsi 40:\n")
out.append("| setting / drag | " + " | ".join(short[r] for r in order) + " |"); out.append("|---|" + "---|" * len(order))
for c in ("rest46 (spike)", "anat_ankle dorsi40", "anat_lower dorsi40", "anat_all dorsi40"):
    for d in ("D1", "D5"):
        if d not in L[order[0]].get(c, {}): continue
        out.append("| %s %s | %s |" % (c, d, " | ".join("%.1f" % L[r][c][d]["drag_err_mm"]["mean"] for r in order)))
open(R + "tables_limits.md", "w").write("\n".join(out)); print("\n".join(out))

# ---- weights
out = []
W = load("lab_weights"); W2 = load("lab_weights2")
def agg(D, l):
    rs = [r for r in D if l in D[r]]
    g = lambda d, f: [D[r][l][d][f] for r in rs]
    row = {}
    for d in ("D1", "D3", "D5"):
        e = [D[r][l][d]["drag_err_mm"]["mean"] for r in rs]; row[d] = (np.mean(e), np.max(e))
    row["foot"] = max(D[r][l][d]["foot_slip_mm"]["max"] for r in rs for d in ("D1", "D3", "D5"))
    hs = [D[r][l]["D5"]["hand_slip_mm"]["mean"] for r in rs]; row["hand"] = (np.mean(hs), max(D[r][l]["D5"]["hand_slip_mm"]["max"] for r in rs))
    row["it"] = np.mean([D[r][l][d]["iters"]["mean"] for r in rs for d in ("D1", "D3", "D5")]); row["itmax"] = max(D[r][l][d]["iters"]["max"] for r in rs for d in ("D1", "D3", "D5"))
    row["rej"] = np.mean([D[r][l][d]["rejected_mean"] for r in rs for d in ("D1", "D3", "D5")]); row["cap"] = np.mean([D[r][l][d]["capped_pct"] for r in rs for d in ("D1", "D3", "D5")])
    row["jump"] = max(D[r][l][d]["joint_step_deg"]["max"] for r in rs for d in ("D1", "D3", "D5"))
    row["ms"] = np.mean([D[r][l][d]["ms_per_solve"]["median"] for r in rs for d in ("D1", "D3", "D5")])
    return row
out.append("Mean over the 10 rigs of the per-rig mean drag miss in mm, (worst rig) ; pin slip = max over steps and rigs; D5 hand slip = mean over rigs of the per-rig mean-over-steps, (worst rig max); ankle limit 69 deg so the crouch is not limit bound.\n")
out.append("| w_pin / w_drag | D1 drag | D3 drag | D5 drag | foot slip max mm | D5 hand slip mm | solver iters mean (max) | rejected steps/solve | capped % | max joint step deg | ms/solve |")
out.append("|---|---|---|---|---|---|---|---|---|---|---|")
rows = [("300 / %g" % w, W, "soft w_drag=%g" % w) for w in (1, 3, 10, 30, 100, 300, 1000, 3000)] + [("30 / 300", W, "soft w_pin=30 w_drag=300"), ("3 / 300 (drag first)", W, "soft w_pin=3 w_drag=300 (drag first)"),
        ("3000 / 30", W2, "w_pin=3000 w_drag=30"), ("3000 / 100", W2, "w_pin=3000 w_drag=100"), ("3000 / 300", W2, "w_pin=3000 w_drag=300"), ("30000 / 300", W2, "w_pin=30000 w_drag=300"), ("30000 / 1000", W2, "w_pin=30000 w_drag=1000"), ("300000 / 3000", W2, "w_pin=300000 w_drag=3000"),
        ("pins first (null space) 300 / 3", W, "prio pins>drag"), ("oracle: pins first, 100 iterations, small damping", W, "oracle (prio, 100 iter, mu 1e-4, lam 1e-3)")]
for name, D, l in rows:
    a = agg(D, l)
    out.append("| %s | %.2f (%.1f) | %.2f (%.1f) | %.1f (%.1f) | %.2f | %.2f (%.1f) | %.1f (%d) | %.1f | %.0f | %.1f | %.1f |" % (name, a["D1"][0], a["D1"][1], a["D3"][0], a["D3"][1], a["D5"][0], a["D5"][1], a["foot"], a["hand"][0], a["hand"][1], a["it"], a["itmax"], a["rej"], a["cap"], a["jump"], a["ms"]))
# D2 / D4 stability for the candidate weights
out.append("\nStability tests (all 10 rigs), candidate weights: D2 = hand target 4 arm lengths away (unreachable), D4 = 0.1 mm per step.\n")
out.append("| w_pin / w_drag | D2 max joint step deg | D2 foot slip max mm | D2 solver iters mean | D4 max joint step deg | D4 drag miss mean-of-rigs mm |")
out.append("|---|---|---|---|---|---|")
for name, l in (("300 / 3 (spike)", "w_pin=300 w_drag=3"), ("3000 / 30", "w_pin=3000 w_drag=30"), ("3000 / 100", "w_pin=3000 w_drag=100"), ("300 / 30", "w_pin=300 w_drag=30"), ("30000 / 300", "w_pin=30000 w_drag=300")):
    D = W2
    out.append("| %s | %.1f | %.2f | %.1f | %.3f | %.2f |" % (name, max(D[r][l]["D2"]["joint_step_deg"]["max"] for r in D), max(D[r][l]["D2"]["foot_slip_mm"]["max"] for r in D), np.mean([D[r][l]["D2"]["iters"]["mean"] for r in D]), max(D[r][l]["D4"]["joint_step_deg"]["max"] for r in D), np.mean([D[r][l]["D4"]["drag_err_mm"]["mean"] for r in D])))
# per rig for the two weight sets
out.append("\nPer rig, spike weights 300 / 3 against 3000 / 30 (drag miss mean mm D1 / D3 / D5, D5 hand slip mean mm):\n")
out.append("| rig | 300 / 3 | 3000 / 30 |"); out.append("|---|---|---|")
for r in order:
    f = lambda l: "%.2f / %.2f / %.1f, %.2f" % (W2[r][l]["D1"]["drag_err_mm"]["mean"], W2[r][l]["D3"]["drag_err_mm"]["mean"], W2[r][l]["D5"]["drag_err_mm"]["mean"], W2[r][l]["D5"]["hand_slip_mm"]["mean"])
    out.append("| %s | %s | %s |" % (short[r], f("w_pin=300 w_drag=3"), f("w_pin=3000 w_drag=30")))
open(R + "tables_weights.md", "w").write("\n".join(out)); print("\n".join(out))

# ---- reach
out = []
Rr = load("lab_reach"); F = json.load(open(R + "lab_flag.json"))
labels = list(next(iter(Rr.values())).keys())
out.append("D5 (four pins, hips dragged), weights 3000 / 30, ankle 69. Mean over rigs of per-rig mean; (worst rig).\n")
out.append("| scheme | D5 drag miss mm | hand slip mean mm (worst max) | foot slip max mm | D2 foot slip max mm | D2 max joint step deg |"); out.append("|---|---|---|---|---|---|")
for l in labels:
    dm = [Rr[r][l]["D5"]["drag_err_mm"]["mean"] for r in Rr]; hm = [Rr[r][l]["D5"]["hand_slip_mm"]["mean"] for r in Rr]; hx = [Rr[r][l]["D5"]["hand_slip_mm"]["max"] for r in Rr]
    out.append("| %s | %.1f (%.1f) | %.2f (%.1f) | %.2f | %.1f | %.1f |" % (l, np.mean(dm), np.max(dm), np.mean(hm), np.max(hx), max(Rr[r][l]["D5"]["foot_slip_mm"]["max"] for r in Rr), max(Rr[r][l]["D2"]["foot_slip_mm"]["max"] for r in Rr), max(Rr[r][l]["D2"]["joint_step_deg"]["max"] for r in Rr)))
out.append("\nPer rig D5 drag miss mean mm: baseline / relax x0.05 / converged pins-first oracle; rest-pose arm reach ratio (hand to shoulder distance over arm length); flagged steps of 300\n")
out.append("| rig | baseline | relax x0.05 | oracle | rest arm reach ratio | steps ratio>=0.98 | steps ratio>=0.995 and elbow within 2 deg of straight | steps drag miss > 5 mm | of those flagged by the second rule |"); out.append("|---|---|---|---|---|---|---|---|---|")
rest = json.load(open(R + "lab_baseline_check.json"))
for r in order:
    f2 = F[r]["ratio>=0.995 & elbow at extension limit"]; f1 = F[r]["ratio>=0.98"]
    out.append("| %s | %.1f | %.1f | %.1f | %.3f | %d | %d | %d | %d |" % (short[r], Rr[r]["baseline"]["D5"]["drag_err_mm"]["mean"], Rr[r]["relax pin w x0.05 within 3% of full"]["D5"]["drag_err_mm"]["mean"], Rr[r]["oracle (prio, 100 it, clav 40)"]["D5"]["drag_err_mm"]["mean"], rest[r]["rest_reach"]["hand_R"], f1["steps_flagged"], f2["steps_flagged"], f2["steps_drag_over_5mm"], f2["flagged_and_over"]))
open(R + "tables_reach.md", "w").write("\n".join(out)); print("\n".join(out))
