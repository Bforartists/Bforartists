"""Summarises results/r1_tube_*.json (plain Python): per subject, side, aim group and view: drops with a tube, on the right limb,
root end correct, median joint errors (mm) over the drops that found a tube on the right limb and over all found drops."""
import json, os, sys, statistics
RV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(RV, "results")
def md(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs)) if xs else None
out = {}
for f in sorted(os.listdir(R)):
    if not (f.startswith("r1_tube_") and f.endswith(".json")):
        continue
    d = json.load(open(os.path.join(R, f)))
    key = f[8:-5]
    rows = d["rows"]
    S = dict(vertex_diff_mm=d["vertex_diff_mm"], drops=len(rows))
    ms = sorted(r["ms"] for r in rows)
    S["ms"] = dict(median=round(statistics.median(ms), 1), p95=round(ms[int(0.95 * len(ms))], 1), max=round(ms[-1], 1), over20=sum(1 for x in ms if x > 20), casts_median=statistics.median(r["casts"] for r in rows))
    for side in "LR":
        for grp, aims in (("shoulder_aim", ["shoulder"]), ("arm_aim", ["upper_mid", "elbow", "forearm_mid"]), ("wrist_aim", ["wrist"])):
            for view in sorted(set(r["view"] for r in rows), key=lambda v: [x["view"] for x in rows].index(v)):
                rr = [r for r in rows if r["side"] == side and r["view"] == view and r["aim"] in aims]
                ok = [r for r in rr if r["ok"]]
                good = [r for r in ok if r["right_limb"]]
                S["%s|%s|%s" % (side, grp, view)] = dict(n=len(rr), found=len(ok), right_limb=len(good), root_ok=sum(1 for r in good if r["root_ok"]),
                    all_found=[md([r["e_sh"] for r in ok]), md([r["e_el"] for r in ok]), md([r["e_wr"] for r in ok])],
                    right=[md([r["e_sh"] for r in good]), md([r["e_el"] for r in good]), md([r["e_wr"] for r in good])])
    out[key] = S
json.dump(out, open(os.path.join(R, "s1_summary.json"), "w"), indent=1)
for key, S in out.items():
    print("==", key, "vertex diff", S["vertex_diff_mm"], "drops", S["drops"], "ms", S["ms"])
    for k, v in S.items():
        if "|" in k:
            print("  %-34s found %3d/%3d right %3d root %3d  all sh/el/wr %-18s right-limb %s" % (k, v["found"], v["n"], v["right_limb"], v["root_ok"], v["all_found"], v["right"]))
