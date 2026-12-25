# What it is: the bench's decision rule written again from the stored JSON files only (#7356 review); no code of the
#   prototype or of make_tables is used. Must never: write anything.
import json, glob, os, sys, statistics as st
R = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "bench_results")
def load(m): return {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(os.path.join(R, m, "*.json"))}
def dig(d, path):
    for k in path.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d
def pair(d, names):
    p = dig(d, "review.pairs") or dig(d, "review.wrong_pairs") or dig(d, "wrong_part.pairs") or {}
    v = [p[n]["mean"] for n in names if n in p]
    return max(v) if v else None
M = [("no weight", lambda d: dig(d, "static.points_without_weight_pct"), 1, .05, 1), ("dead joints", lambda d: dig(d, "review.dead_joints"), 1, .5, 1),
 ("unrelated", lambda d: dig(d, "review.wrong_unrelated_mean"), 1, .0005, 1), ("neighbour", lambda d: pair(d, ["neighbour_digit"]), 1, .0005, 1),
 ("other leg", lambda d: pair(d, ["other_leg.L", "other_leg.R"]), 1, .0005, 1), ("repaint", lambda d: dig(d, "review.points_to_repaint_pct"), 1, .5, 1),
 ("borders", lambda d: dig(d, "review.hard_border_pct"), 1, 1., 1), ("weakest joint", lambda d: dig(d, "review.joint_response_min"), -1, .02, 0),
 ("wrong segment", lambda d: dig(d, "review.wrong_segment_mean"), 1, .0005, 0), ("worst edge", lambda d: dig(d, "limbs.worst_stretch"), 1, .05, 0),
 ("volume", lambda d: dig(d, "pose_summary.segment_volume_change_pct_mean_abs"), 1, .3, 0), ("roughness", lambda d: dig(d, "review.roughness_p99"), 1, .01, 0)]
if __name__ == "__main__":
    dead = {"biped_light_tiny", "body_male_tiny", "biped_heavy_dense500k", "biped_light_far100"}
    for m in sys.argv[1].split(","):
        for ref in ("native_auto", "repaired_centre"):
            a, b = load(m), load(ref); use = [c for c in a if c in b and not (ref == "native_auto" and c in dead)]
            bad = {c: [] for c in use}; print("==", m, "against", ref, len(use))
            for name, f, sign, step, must in M:
                w = e = g = 0
                for c in use:
                    if c == "wing_bird" and name in ("repaint", "wrong segment"): continue
                    x, y = f(a[c]), f(b[c])
                    if x is None or y is None: continue
                    d = (x - y) * sign; w += d > step; g += d < -step; e += abs(d) <= step
                    if must and d > step: bad[c].append(name)
                print("  %-14s %d / %d / %d" % (name, w, e, g))
            ok = [c for c in use if not bad[c]]; print("  rule kept %d of %d" % (len(ok), len(use)))
            why = {}
            for v in bad.values():
                for n in v: why[n] = why.get(n, 0) + 1
            print("  broken by", why)
