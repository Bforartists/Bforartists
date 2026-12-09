"""Review 1: is the investigator's rerun identical to the shared result, and do the scores reproduce with the ORIGINAL score.py (shared results dir)?
Also dumps the facts behind claim 2 (pelvis tree, hips qualifying list)."""
import json, sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score as S
SH = "D:/bfa_spikes_work/7171-measure/results/"
IV = "D:/bfa_spikes_work/7171-measure/per_rig/sky/results/"
a = json.load(open(SH + "devF_sky.json")); b = json.load(open(IV + "devF_sky.json"))
print("analysis equal:", a["analysis"] == b["analysis"])
ma = dict(a["meta"]); mb = dict(b["meta"])
diff = [k for k in set(ma) | set(mb) if ma.get(k) != mb.get(k)]
print("meta keys that differ:", diff)
za = np.load(SH + "devF_sky_resp.npz"); zb = np.load(IV + "devF_sky_resp.npz")
print("npz keys equal:", sorted(za.files) == sorted(zb.files), " arrays bit-identical:", all(np.array_equal(za[k], zb[k]) for k in za.files))
# score with shared score.py against the SHARED json (not the investigator's copy)
S.R = SH
for tag in ("devF", "devV2"):
    o = S.score_rig(tag, "sky", json.load(open(SH + "guess_sky.json")))
    print(tag, "A", o["A"], "inQ", o["A_in_qualifying"], "B", o["B"], "G", o["G"], "body", o["body_measured"], o["body_ok"], "mirror truth pairs", o["mirror_truth_pairs_recognised"], "/", o["mirror_denominator"])
    for r in o["rows"]:
        if not r["A"]: print("   miss", r["joint"], r["truth_ctrl"], r["measured_ctrl"], "rank", r.get("truth_ctrl_rank_in_qualifying"))
# truth file independent of measurement?
import truth as TR
t, body = TR.load("sky"); print("truth source:", TR.T + TR.FILES["sky"], "body", body)
print({j: (t[j]["bone"], t[j]["ctrl"]) for j in TR.JOINTS})
# pelvis region of the deform tree
M = a["meta"]; D = M["deform"]; names = [d["name"] for d in D]
roots = [d["name"] for d in D if d["parent"] < 0]
print("deform roots:", roots)
for n in roots:
    d = D[names.index(n)]; print("  ", n, "head", np.round(d["head"], 4), "tail", np.round(d["tail"], 4))
kids = {n: [D[i]["name"] for i in range(len(D)) if D[i]["parent"] == names.index(n)] for n in roots}
print("children of roots:", kids)
allb = {x["name"]: x for x in M["all_bones"]}
for n in ("hips", "torso", "torso_assistant", "hips_master", "master", "spine1"):
    x = allb.get(n); print("  bone", n, "parent", x and x["parent"], "deform", x and x["deform"], "shape", x and x["custom_shape"])
fk = a["analysis"]["fk"]
for bn in ("hips", "torso_assistant", "spine1"):
    f = fk.get(bn)
    if not f: print("no fk for", bn); continue
    print("fk", bn, "best", f["best"]["ctrl"], "state", f["best"]["state"])
    for q in f["qualifying"]: print("    q", q)
