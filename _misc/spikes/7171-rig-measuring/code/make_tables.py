"""Markdown tables from the score files. usage: python make_tables.py > ../results/TABLES.md   (needs score_<tag>_<rig>.json: run score.py first, and label_<tag>_<rig>.json for C)"""
import json, os
R = "D:/bfa_spikes_work/7171-measure/results/"
def load(tag, k):
    p = R + "score_%s_%s.json" % (tag, k); return json.load(open(p)) if os.path.exists(p) else None
def lab(tag, k):
    p = R + "label_%s_%s.json" % (tag, k); return json.load(open(p))["C"] if os.path.exists(p) else None
def cost(tag, k):
    p = R + "%s_%s.json" % (tag, k)
    if not os.path.exists(p): return None
    m = json.load(open(p))["meta"]; return m
def table(title, tag, rigs, note=""):
    print("### %s\n" % title)
    if note: print(note + "\n")
    print("| rig | A strict | A truth control in qualifying list | A or truth control found as a coupled (non 1:1) rotator | B strict | B in qualifying | guess.py only | body control (measured / truth) | mirror pairs (truth pairs found / 8) | C (optional, names-free labelling) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    tot = [0] * 6; n = 0
    for k in rigs:
        o = load(tag, k)
        if not o: print("| %s | not run ||||||||" % k); continue
        n += 1
        for i, key in enumerate(("A", "A_in_qualifying", "B", "B_in_qualifying", "G", "A_or_coupled")): tot[i] += o[key]
        c = lab(tag.replace("V2", "F"), k)
        print("| %s | %d/22 | %d/22 | %d/22 | %d/22 | %d/22 | %d/22 | %s / %s %s | %d/8 (%d) | %s |" % (k, o["A"], o["A_in_qualifying"], o["A_or_coupled"], o["B"], o["B_in_qualifying"], o["G"], o["body_measured"], o["body_truth"][0], "ok" if o["body_ok"] else "WRONG", o["mirror_truth_pairs_recognised"], o["mirror_measured_pairs_recognised"], ("%d/22" % c) if c is not None else "-"))
    print("| **sum (%d rigs)** | %d/%d | %d | %d | %d | %d | %d | | | |" % (n, tot[0], 22 * n, tot[1], tot[5], tot[2], tot[3], tot[4]))
    print()
def cost_table(title, tag, rigs):
    print("### %s\n" % title)
    print("| rig | pose bones | deform flagged | tracked deform | candidates | evaluations | wall seconds (collect) | eval ms each | nudge passes (states) | unchanged |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for k in rigs:
        m = cost(tag, k)
        if not m: print("| %s | not run |||||||||" % k); continue
        c = m["cost"]; ns = len({x["state"] for x in m["responses"]})
        print("| %s | %d | %d | %d | %d | %d | %.1f | %.2f | %d | %s |" % (k, m["n_pose_bones"], m["n_deform_flagged"], m["n_deform_weighted"], m["candidate_stats"]["candidates"], c["evaluations"], c["total_seconds"], c["per_eval_ms"], ns, m["unchanged"]))
    print()
DEV = ["sky", "rigify", "mixamo"]; HELD = ["cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain"]
table("Development rigs, frozen version v1", "devF", DEV)
table("Held-out rigs, frozen version v1 (hash in FREEZE.txt)", "heldF", HELD)
table("Development rigs, version v2", "devV2", DEV)
table("Held-out rigs, version v2 (NOT held-out for the changes it carries, see report)", "heldV2", HELD)
cost_table("Cost, development rigs (frozen)", "devF", DEV)
cost_table("Cost, held-out rigs (frozen)", "heldF", HELD)
