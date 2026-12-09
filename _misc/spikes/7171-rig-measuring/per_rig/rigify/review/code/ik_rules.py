"""Claim 7, offline: label every measured IK-end candidate real/false from the rig's own IK constraints (scan_<rig>.json: the IK target bone and its
ancestors that are not also ancestors of the IK chain), then test generic filters. Also list the parent-space switch properties per rig."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
lines = []; tot = {}
for k in rv.KEYS:
    p = rv.REV + "results/scan_%s.json" % k
    if not os.path.exists(p): lines.append("%s: no scan" % k); continue
    sc = json.load(open(p)); par = sc["parents"]
    def anc(n):
        s = []
        while n in par and par[n]: n = par[n]; s.append(n)
        return s
    real = set(); poles = set()
    for c in sc["ik"]:
        if not c["target"] or c["target"] not in par: continue
        root = c["owner"]
        for _ in range(max(c["chain"], 1) - 1):
            if par.get(root): root = par[root]
        chain_anc = set(anc(root)) | {root}
        real |= ({c["target"]} | set(anc(c["target"]))) - chain_anc
        if c["pole"]: poles |= ({c["pole"]} | set(anc(c["pole"]))) - chain_anc
    d, arr = rv.load(k); meta = d["meta"]; ctrls = {x["name"] for x in meta["controls"]}
    real &= ctrls; poles &= ctrls
    R_ = meta["responses"]; ROT = arr["rot"]; DP = arr["dpos"]; names = [x["name"] for x in meta["deform"]]; ix = {n: i for i, n in enumerate(names)}
    cand = {}
    for c in d["analysis"]["ik_candidates"]:
        if c["kind"] != "ik_end": continue
        ri = [i for i, r in enumerate(R_) if r["ctrl"] == c["ctrl"] and r["state"] == c["state"] and r["kind"] == "loc" and r["axis"] == c["axis"]][0]
        delta = R_[ri]["step"] * meta["rig_scale"]
        disp = np.linalg.norm(DP[ri], axis=1) / delta; ang = np.linalg.norm(ROT[ri], axis=1)
        e = cand.setdefault(c["ctrl"], dict(er=0, rigid=0))
        e["er"] = max(e["er"], c["end_ratio"]); e["rigid"] = max(e["rigid"], int(((np.abs(disp - 1) < 0.1) & (ang < 1e-3)).sum()))
    rules = {"as measured": lambda e: True, "end ratio >= 0.8": lambda e: e["er"] >= 0.8, "end ratio >= 0.55": lambda e: e["er"] >= 0.55,
             "carries >= 1 bone rigidly": lambda e: e["rigid"] >= 1}
    lines.append("\n== %s  rig IK constraints %d  real IK-end controls (from constraints) %s  poles %s" % (k, len(sc["ik"]), sorted(real), sorted(poles)))
    for n, e in sorted(cand.items()): lines.append("   candidate %-22s end_ratio %.2f rigid %3d  -> %s" % (n, e["er"], e["rigid"], "REAL" if n in real else "false"))
    for rn, f in rules.items():
        kept = {n for n, e in cand.items() if f(e)}
        tp = len(kept & real); fp = len(kept - real); fn = len(real - kept)
        t = tot.setdefault(rn, [0, 0, 0]); t[0] += tp; t[1] += fp; t[2] += fn
        lines.append("   %-28s found real %d  false %d  real missed %d" % (rn, tp, fp, fn))
    # switches by kind
    sw = [(x["owner"], x["prop"], sorted(x["writes"])) for x in sc["props"]]
    tw = [s for s in sw if any("targets[n].weight" in w for w in s[2])]
    hd = [s for s in sw if any(w.endswith(".hide") for w in s[2])]
    lines.append("   drivers %d kinds %s" % (sc["n_drivers"], sc["kinds"]))
    lines.append("   props driving constraint TARGET WEIGHTS (parent-space switches): %s" % [(o, p, w) for o, p, w in tw])
    lines.append("   props driving bone.hide: %s" % [(o, p) for o, p, w in hd])
lines.append("\nTOTAL over scanned rigs (real found, false kept, real missed): " + "; ".join("%s %s" % (k, v) for k, v in tot.items()))
txt = "\n".join(lines); print(txt); open(rv.REV + "results/ik_rules.txt", "w").write(txt + "\n")
