"""Claim 4: post-step 'of the states where the chosen control qualifies (same carries flag), take the one with the fewest flipped switches'.
Runs on review/tmp/rx_<label>_<key>.json (written by rev_offline.py), rewrites best.state, re-scores, and lists the switches each joint needs.
usage: python minstate.py <label> [rigs]"""
import json, sys, os, copy
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score as S
RV = "D:/bfa_spikes_work/7171-measure/per_rig/sky/review/tmp/"
S.R = RV
label = sys.argv[1]
rigs = sys.argv[2].split(",") if len(sys.argv) > 2 else ["sky", "rigify", "mixamo", "cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain"]
for k in rigs:
    p = RV + "rx_%s_%s.json" % (label, k)
    if not os.path.exists(p): print(k, "missing"); continue
    d = json.load(open(p)); M = d["meta"]; fk = d["analysis"]["fk"]
    sws = [s for s in M["switches"] if s["kind"] == "prop" and s.get("changes_influence")]
    flips = {0: frozenset(), 1: frozenset(range(len(sws)))}
    for i, s in enumerate(sws):
        if s.get("state_id"): flips[s["state_id"]] = frozenset([i])
    swname = lambda i: "%s[%s]=%s" % (sws[i]["owner"][1] if sws[i]["owner_kind"] == "bone" else sws[i]["owner"][0], sws[i]["name"], sws[i].get("alt"))
    before = S.score_rig("rx_" + label, k, None)
    d2 = copy.deepcopy(d); changed = []; need = {}
    for r in before["rows"]:
        if r["virtual"] or not r["measured_ctrl"]: continue
        f = d2["analysis"]["fk"][r["mapped_bone"]]; b = f["best"]
        alts = [q for q in f["qualifying"] if q["ctrl"] == b["ctrl"] and q["carries"] == b["carries_children"]]
        alts.sort(key=lambda q: (len(flips.get(q["state"], flips[1])), q["state"]))
        new = alts[0]["state"] if alts else b["state"]
        if new != b["state"]: changed.append((r["joint"], b["ctrl"], b["state"], new))
        b["state"] = new; need[r["joint"]] = (b["ctrl"], new, sorted(swname(i) for i in flips.get(new, flips[1])))
    json.dump(d2, open(RV + "rx_%s_min_%s.json" % (label, k), "w"))
    after = S.score_rig("rx_%s_min" % label, k, None)
    same = [a["measured_ctrl"] for a in before["rows"]] == [a["measured_ctrl"] for a in after["rows"]]
    n1 = sum(1 for j, v in need.items() if v[1] == 1)
    union = sorted({s for v in need.values() if v[1] != 1 for s in v[2]})
    print("%-8s flips-in-state1 %2d | A before %2d after %2d controls identical %s | joints moved to a cheaper state %2d | joints still needing state 1 (all flips): %s" % (k, len(sws), before["A"], after["A"], same, len(changed), [j for j, v in need.items() if v[1] == 1]))
    print("          per-joint union of single flips (joints not on state 1): %s" % union)
    for c in changed: print("          %-8s %-20s state %2d -> %2d" % c)
