"""plain python: for every joint of every Mixamo run (investigator's results, read only, and mine), which ranking key separates the winner from the runner-up, and by how much.
python margin.py  -> review/results/margins.json + printed summary"""
import sys, os, json, glob, collections
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_gen as SG, truth as TR
KEYS = ["ik", "carries_children", "pivot<=1%H", "-n_channels", "mixed", "nmoved", "n_all", "custom_shape", "-depth", "state", "pivot", "|ratio-1|"]
def keyf(s, meta, ana, bname):
    H = meta["height"]; ci = {c["name"]: c for c in meta["controls"]}; allb = {b["name"]: b for b in meta["all_bones"]}
    def depth(n):
        d = 0; p = allb[n]["parent"]
        while p: d += 1; p = allb[p]["parent"]
        return d
    ik_ctrl = {(i["ctrl"], i["state"]) for i in ana["ik_candidates"] if i["kind"] == "ik_end"}
    ikd = {}
    for i in ana["ik_candidates"]:
        if i["kind"] == "ik_end": ikd.setdefault(i["state"], set()).update([i["end"]] + i["chain"] + i["rotated"])
    return ((1 if (s["ctrl"], s["state"]) in ik_ctrl else 0) + (1 if bname in ikd.get(s["state"], ()) else 0), 0 if s["carries_children"] else 1, 0 if s["pivot"] <= 0.01 * H else 1, -len(s["channels"]), 1 if s["mixed"] else 0,
            s["nmoved"], s["n_all"], 0 if ci.get(s["ctrl"], {}).get("custom_shape") else 1, -depth(s["ctrl"]), s["state"], s["pivot"], abs(s["ratio"] - 1))
files = sorted(glob.glob("D:/bfa_spikes_work/7171-measure/per_rig/mixamo/results/*_mixamo.json")) + sorted(glob.glob(SG.R + "rv_*_mixamo.json"))
files = [f for f in files if not os.path.basename(f).startswith(("guess_", "score_", "label_", "mx"))]
dec = collections.Counter(); rows = []; thin = collections.Counter()
for f in files:
    d = json.load(open(f)); meta, ana = d["meta"], d["analysis"]; truth = SG.make_truth(meta)
    for j in TR.JOINTS:
        b = truth[j]["bone"]; fk = ana["fk"].get(b)
        if not fk or not fk["best"] or not fk["runners_up"]: rows.append((os.path.basename(f), j, "no runner-up")); dec["no runner-up"] += 1; continue
        k0 = keyf(fk["best"], meta, ana, b); k1 = keyf(fk["runners_up"][0], meta, ana, b)
        i = next((n for n in range(len(KEYS)) if k0[n] != k1[n]), None)
        kn = KEYS[i] if i is not None else "tie"
        dec[kn] += 1
        rows.append((os.path.basename(f).replace("_mixamo.json", ""), j, fk["best"]["ctrl"].split(":")[-1], fk["runners_up"][0]["ctrl"].split(":")[-1], kn, k0[i] if i is not None else None, k1[i] if i is not None else None))
        if kn == "nmoved" and abs(k1[i] - k0[i]) == 1: thin[os.path.basename(f)] += 1
print("files", len(files)); print("deciding key over all joints of all runs:", dict(dec))
print("joints decided by nmoved with a margin of exactly one bone, per run:", sorted(set(thin.values())), "runs:", len(thin))
for r in rows:
    if "xbot_base" in r[0] or r[0] == "rv_base": print("  ", r)
json.dump(dict(deciding=dict(dec), rows=rows, thin=dict(thin)), open(SG.R + "margins.json", "w"), indent=1)
