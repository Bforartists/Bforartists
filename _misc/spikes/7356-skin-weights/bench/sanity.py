"""Does a deliberately bad method lose to today's weights on the measures that may be used? (issue #7356, bench version 2)

    python sanity.py --results results --bad cheat_dead_joints,rigid_nearest,drop_hard [--ref native_auto]

Counts, per bad method and measure, the cases where it is worse, equal or better than the reference. A better
count is an open defect of the scoreboard unless the reference really is at fault there. Writes <results>/sanity.md.
"""
import argparse
import os
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import make_tables as T
import run_cases

# (name, mark, key in the result, smaller is better, smallest difference that counts)
MEASURES = (
    ("points without weight (%)", "USE", "static.points_without_weight_pct", True, 0.05),
    ("dead joints", "USE", "review.dead_joints", True, 0.5),
    ("unrelated part weight (share)", "USE", "review.wrong_unrelated_mean", True, 0.0005),
    ("neighbour finger or toe (share)", "USE", "neighbour", True, 0.0005),
    ("other leg (share)", "USE", "legs", True, 0.0005),
    ("points to repaint (%)", "CARE", "review.points_to_repaint_pct", True, 0.5),
    ("all or nothing borders (%)", "CARE", "review.hard_border_pct", True, 1.0),
    ("weakest joint", "CARE", "review.joint_response_min", False, 0.02),
    ("wrong segment (share)", "CARE", "review.wrong_segment_mean", True, 0.0005),
    ("worst stretched edge, limb turns", "CARE", "limbs.worst_stretch", True, 0.05),
    ("volume change, mean (%)", "CARE", "pose_summary.segment_volume_change_pct_mean_abs", True, 0.3),
    ("roughness, 99th percentile", "CARE", "review.roughness_p99", True, 0.01),
)


def value(r, key):
    if key == "neighbour":
        return T.pair(r, ["neighbour_digit"], "mean")
    if key == "legs":
        return T.pair(r, ["other_leg.L", "other_leg.R"], "mean")
    return T.get(r, key)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(os.environ.get("SKIN_WORK") or os.path.join(tempfile.gettempdir(), "skin_weights_7356"), "results"))
    ap.add_argument("--bad", required=True)
    ap.add_argument("--ref", default="native_auto")
    a = ap.parse_args()
    out = ["# Bad methods against %s" % a.ref, "", "Cases where the bad method is **worse / equal / better**. Only cases "
           "both ran and the reference solved. A case the bad method failed is counted apart."]
    for bad in a.bad.split(","):
        cases = [c for c in run_cases.all_cases() if T.load(a.results, bad, c) and T.load(a.results, a.ref, c)
                 and not T.failed(T.load(a.results, a.ref, c))]
        lost = [c for c in cases if T.failed(T.load(a.results, bad, c))]
        out += ["", "## %s" % bad, "", "%d cases compared; **%d marked ❌** (no quality numbers); %d left to compare by "
                "measure." % (len(cases), len(lost), len(cases) - len(lost)), "",
                "| measure | mark | worse | equal | better | median bad | median %s | better on |" % a.ref,
                "|---|---|---|---|---|---|---|---|"]
        for name, mark, key, small, step in MEASURES:
            rows = []
            for c in cases:
                if c in lost or (key.startswith("review.") and T.invalid(c, key[7:])):
                    continue
                x, y = value(T.load(a.results, bad, c), key), value(T.load(a.results, a.ref, c), key)
                if x is not None and y is not None:
                    rows.append((c, x, y, (x - y) if small else (y - x)))
            if not rows:
                continue
            better = [r[0] for r in rows if r[3] < -step]
            out.append("| %s | %s | %d | %d | %d | %.4g | %.4g | %s |" % (
                name, mark, sum(r[3] > step for r in rows), sum(abs(r[3]) <= step for r in rows), len(better),
                np.median([r[1] for r in rows]), np.median([r[2] for r in rows]),
                ", ".join(better[:6]) + (" …" if len(better) > 6 else "")))
    with open(os.path.join(a.results, "sanity.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
