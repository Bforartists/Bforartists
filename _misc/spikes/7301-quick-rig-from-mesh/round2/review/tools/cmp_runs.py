"""cmp_runs.py - point 8 of the review: the builder's result files against the review's re-run, per mesh and per number (exact equality and largest difference)."""
import os, sys, json, glob
import numpy as np
B = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/7301_round2/results'
R = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/7301_round2/review/rr/results'
pairs = [('pose_final_AUTO', 'pose_final_AUTO'), ('pose_f_CENTRE_AUTO', 'pose_f_CENTRE_AUTO'), ('pose_f_CONNECTOR_AUTO', 'pose_f_CONNECTOR_AUTO'),
         ('pose_r1_AUTO', 'pose_r1_AUTO'), ('pose_r1b_AUTO', 'pose_r1_AUTO'), ('piece_r2_RIGID', 'piece_r2_RIGID'), ('piece_r1_RIGID', 'piece_r1_RIGID')]
keys = ('follow_median', 'follow_min', 'stay_median', 'stretch_max', 'stretch_p999', 'chains_found', 'matched')
for bt, rt in pairs:
    fb = {os.path.basename(f): f for f in glob.glob(os.path.join(B, bt, '*.pose.json'))}
    fr = {os.path.basename(f): f for f in glob.glob(os.path.join(R, rt, '*.pose.json'))}
    common = sorted(set(fb) & set(fr))
    if not common:
        print(bt, 'vs', rt, ': nothing in common'); continue
    same, worst = 0, {}
    diffs = []
    for f in common:
        a, b = json.load(open(fb[f])), json.load(open(fr[f]))
        eq = True
        for k in keys:
            x, y = a.get(k), b.get(k)
            if x is None or y is None:
                eq = eq and x == y; continue
            d = abs(x - y)
            if d > 1e-9:
                eq = False
                worst[k] = max(worst.get(k, 0), d)
                diffs.append((f[:-10], k, round(x, 4), round(y, 4)))
        same += eq
    print('%-22s vs %-22s meshes %2d, identical on all numbers: %2d; largest differences %s' % (bt, rt, len(common), same, {k: round(v, 4) for k, v in worst.items()}))
    for d in diffs[:12]:
        print('    ', d)
