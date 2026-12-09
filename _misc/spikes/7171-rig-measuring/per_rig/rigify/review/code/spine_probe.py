"""For the spine joints of the Rigify-type rigs: every control that rotates the joint bone, per channel: absolute ratio and pivot, parent ratio,
parent-relative ratio. Also which controls rotate the joint relative to its parent at all. Writes results/spine_probe_<rig>.txt"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
CTRLS = None
for key in sys.argv[1:] or ["rigify", "bm_jack", "bm_jill"]:
    d, arr = rv.load(key); meta = d["meta"]; H = meta["height"]
    out, par2 = rv.entries(key)
    names = [x["name"] for x in meta["deform"]]; ix = {n: i for i, n in enumerate(names)}
    ci = {c["name"]: c for c in meta["controls"]}
    lines = ["rig %s height %.3f m; per channel: abs ratio / pivot mm / axis_dot ; parent(twin-skipped)=%s" % (key, H, "")]
    t = rv.truth_orig(key)
    for j in ("hips", "spine1", "spine2", "spine3", "neck"):
        tb = rv.map_truth_bone(meta, t[j]["bone"]); b = ix[tb]
        p = par2[b]; p0 = meta["deform"][b]["parent"]
        lines.append("\n== %s  bone %s  truth ctrl %s  parent(test) %s  tracked parent %s  head z %.3f" % (j, tb, t[j]["ctrl"], names[p] if p >= 0 else None, names[p0] if p0 >= 0 else None, meta["deform"][b]["head"][2]))
        rows = []
        for (cn, st), es in out[b].items():
            if st > 1: continue
            c = ci.get(cn, {})
            s = []
            for e in es:
                a = e["abs"]; r = e["rel"]
                s.append("ch%d abs %s rel %s par %.2f" % (e["ch"], ("%.2f/%5.1f/%.2f" % (a["ratio"], 1000 * a["pivot"], a["axis_dot"])) if a else "-", ("%.2f/%5.1f" % (r["ratio"], 1000 * r["pivot"])) if r else "-", e["par_ratio"]))
            rows.append("  %-22s st%d shape=%d vis=%d unl=%d head_z=%.3f | %s" % (cn, st, c.get("custom_shape", 0), c.get("visible_collections", 0) and not c.get("hide"), sum(c.get("rot", [1, 1, 1])), c.get("head", [0, 0, 0])[2], " ; ".join(s)))
        lines += sorted(rows)
    txt = "\n".join(lines); print(txt)
    open(rv.REV + "results/spine_probe_%s.txt" % key, "w").write(txt + "\n")
