# What it is: per case numbers from stored bench results, any system Python (issue #7356). Must never: change results.
import json, sys, os, glob, statistics as st
R = sys.argv[1]; ms = sys.argv[2].split(","); extra = sys.argv[3].split(",") if len(sys.argv) > 3 else None
base = os.path.join(R)
def get(m, c):
    for root in (R, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bench", "results"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "bench", "results")):
        p = os.path.join(root, m, c + ".json")
        if os.path.exists(p): return json.load(open(p))
def row(d):
    if not d or "review" not in d: return None
    v, p = d["review"], d["wrong_part"]["pairs"]
    f = lambda x, k=1, n=2: "-" if x is None else ("%%.%df" % n) % (x * k)
    dig = p.get("neighbour_digit", {}).get("mean")
    leg = max([p[k]["mean"] for k in p if k.startswith("other_leg")] or [0]); arm = p.get("torso_takes_arm", {}).get("mean")
    return [v["dead_joints"], f(v["wrong_unrelated_mean"], 100, 3), f(dig, 100), f(leg, 100), f(arm, 100), f(v["points_to_repaint_pct"]), f(v["hard_border_pct"]), f(v["joint_response_min"]), f(d["limbs"]["worst_stretch"]), f(d["pose_summary"]["stretch_max"], 1, 1), f(d["pose_summary"]["stretch_p999"]), f(v["roughness_p99"]), f(d["pose_summary"]["segment_volume_change_pct_mean_abs"])]
if __name__ == "__main__":
    print("dead unrel% digit% leg% torso<arm% repaint% hard% weakest limbStretch maxStretch p999 rough vol%")
    cases = extra or sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(R, ms[-1], "*.json")))
    for c in cases:
        for m in ms: print("%-26s %-16s" % (c if m == ms[0] else "", m), row(get(m, c)))
