# What it is: one table per measure over the bench results of the wall variants (issue #7356). System Python.
# Must never: change any result file.
import json, os, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "..", "bench", "results")
ORDER = os.environ.get("ORDER", "native_auto,w_touch,w_centre,w_touchsurf,w_surf,w_skel,w_both").split(",")


def get(r, *path):
    for p in path:
        r = r.get(p) if isinstance(r, dict) else None
    return r


def pair(r, keys):
    v = [get(r, "wrong_part", "pairs", k, "mean") for k in keys]
    v = [x for x in v if x is not None]
    return 100 * max(v) if v else None


MEASURES = {
    "neighbour_digit_%": lambda r: 100 * get(r, "wrong_part", "pairs", "neighbour_digit", "mean") if get(r, "wrong_part", "pairs", "neighbour_digit") else None,
    "other_leg_%": lambda r: pair(r, ("other_leg.L", "other_leg.R")),
    "arm_takes_torso_%": lambda r: pair(r, ("arm_takes_torso",)),
    "torso_takes_arm_%": lambda r: pair(r, ("torso_takes_arm",)),
    "unrelated_%": lambda r: 100 * get(r, "review", "wrong_unrelated_mean") if get(r, "review", "wrong_unrelated_mean") is not None else None,
    "dead_joints": lambda r: get(r, "review", "dead_joints"),
    "weakest_joint": lambda r: get(r, "review", "joint_response_min"),
    "repaint_%": lambda r: get(r, "review", "points_to_repaint_pct") if get(r, "review", "points_to_repaint_pct") is not None else get(r, "review", "points_leaking_pct"),
    "hard_border_%": lambda r: get(r, "review", "hard_border_pct"),
    "stretch_p999": lambda r: get(r, "pose_summary", "stretch_p999"),
    "self_hits": lambda r: get(r, "pose_summary", "new_self_intersections_total"),
    "no_weight": lambda r: get(r, "static", "points_without_weight"),
    "nearest_cube": lambda r: get(r, "method_reply", "points_from_nearest_cube"),
    "seconds": lambda r: r.get("seconds"),
}


def main():
    methods = [m for m in ORDER if os.path.isdir(os.path.join(RES, m))]
    data = {m: {f[:-5]: json.load(open(os.path.join(RES, m, f))) for f in os.listdir(os.path.join(RES, m))
                if f.endswith(".json")} for m in methods}
    cases = sorted(set(data.get(os.environ.get("BASE", "w_both"), {})))
    out = {}
    for name, fn in MEASURES.items():
        print("\n###", name)
        print("| case | " + " | ".join(m.replace("w_", "").replace("native_", "today ") for m in methods) + " |")
        print("|---" * (len(methods) + 1) + "|")
        table = out[name] = {}
        for c in cases:
            vals = []
            for m in methods:
                r = data[m].get(c)
                vals.append(None if not r or r.get("status") != "measured" else fn(r))
            table[c] = dict(zip(methods, vals))
            if all(v is None for v in vals):
                continue
            print("| %s | " % c + " | ".join("-" if v is None else ("%.3g" % v if isinstance(v, float) else str(v)) for v in vals) + " |")
    json.dump(out, open(os.path.join(ROOT, "results", os.environ.get("OUT", "bench_summary_precore.json")), "w"), indent=1)


main()
