"""Review harness: re-analyse the SHARED saved responses (results/<tag>_<key>.json + _resp.npz) with the review copy of measure_x and score with the review copy of score.py.
usage: python rev_offline.py <label> <order> [rigs=a,b] [kw=val ...]   (kw: bool flags as 0/1, pole_ang float, keyed=auto -> per-rig keyed set from signals_<key>.json)
writes review/tmp/rx_<label>_<key>.json (analysis only) and prints one line."""
import sys, json, os, types, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import score as S, measure_x as MX
SH = "D:/bfa_spikes_work/7171-measure/results/"
RV = "D:/bfa_spikes_work/7171-measure/per_rig/sky/review/"
RIGS = [("sky", "devF"), ("rigify", "devF"), ("mixamo", "devF"), ("cartoon", "heldF"), ("bm_jack", "heldF"), ("bm_jill", "heldF"), ("mrb", "heldF"), ("doll", "heldF"), ("rain", "heldF")]
def keyed_set(key, mode):
    p = RV + "results/signals_%s.json" % key
    if not os.path.exists(p): return None
    s = json.load(open(p)); out = set()
    if mode in ("auto", "act", "both"):
        for a in s["actions"]: out |= set(a["bones"])
    if mode in ("auto", "sel", "both"):
        for x in s["selection_sets"]:
            if isinstance(x, dict): out |= set(x["bones"])
    return out if out else None
def run(label, order, rigs=RIGS, **kw):
    res = {}
    for k, tag in rigs:
        d = json.load(open(SH + "%s_%s.json" % (tag, k))); arr = dict(np.load(SH + "%s_%s_resp.npz" % (tag, k)))
        kw2 = dict(kw)
        if "keyed" in kw2: kw2["keyed"] = keyed_set(k, kw2["keyed"])
        an = MX.analyse(d["meta"], arr, order=order, list_cap=1000, **kw2)
        fn = "rx_%s_%s" % (label, k)
        json.dump(dict(meta=d["meta"], analysis=an), open(RV + "tmp/%s.json" % fn, "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
        S.R = RV + "tmp/"
        o = S.score_rig("rx_" + label, k, None)
        res[k] = o
        print("   %-8s A %2d inQ %2d body %s%s mirror %d/8" % (k, o["A"], o["A_in_qualifying"], o["body_measured"], "" if o["body_ok"] else "!", o["mirror_truth_pairs_recognised"]), flush=True)
    return res
if __name__ == "__main__":
    label, order = sys.argv[1], sys.argv[2]; kw = {}; rigs = RIGS
    for a in sys.argv[3:]:
        k, v = a.split("=")
        if k == "rigs": rigs = [r for r in RIGS if r[0] in v.split(",")]
        elif k == "pole_ang": kw[k] = float(v)
        elif k == "keyed": kw[k] = v
        else: kw[k] = bool(int(v))
    res = run(label, order, rigs, **kw)
    print("%-28s " % label + " ".join("%s %d%s" % (k, res[k]["A"], "" if res[k]["body_ok"] else "!") for k in res) + "  | total %d body %d/%d" % (sum(r["A"] for r in res.values()), sum(r["body_ok"] for r in res.values()), len(res)), flush=True)
