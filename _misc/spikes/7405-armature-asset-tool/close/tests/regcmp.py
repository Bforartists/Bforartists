# SPDX-License-Identifier: GPL-2.0-or-later
"""earlier rounds' result files against this round's. regcmp.py <tag>"""
import json, glob, os, sys
TAG = sys.argv[1]; J = "../../7405b_join/"; F="../../7405c_finish/review/"
def strip(x):
    if isinstance(x, dict): return {k: strip(v) for k, v in x.items() if not any(t in k.lower() for t in ('ms', 'time', 'seconds', 'path', 'file', '_s'))}
    if isinstance(x, list): return [strip(v) for v in x]
    return round(x, 4) if isinstance(x, float) else x
for kind in ("regress", "flatreg"):
    mine = sorted(glob.glob("%s/%s/results/*.json" % (kind, TAG)))
    for a in (J + kind + "/final2", F + "w/%s/fin" % kind):
        s, d, m = 0, [], []
        for f in mine:
            g = a + "/results/" + os.path.basename(f)
            if not os.path.exists(g): m.append(os.path.basename(f)); continue
            if strip(json.load(open(f))) == strip(json.load(open(g))): s += 1
            else: d.append(os.path.basename(f))
        gone = [os.path.basename(g) for g in glob.glob(a + "/results/*.json") if not os.path.exists("%s/%s/results/%s" % (kind, TAG, os.path.basename(g)))]
        print(kind, a, "mine", len(mine), "same", s, "differ", d, "no partner", m, "missing here", gone)
