# SPDX-License-Identifier: GPL-2.0-or-later
"""regression result files of the final code (w/<set>/<tag>) against the earlier rounds'"""
import json, glob, os, sys
TAG = sys.argv[1] if len(sys.argv) > 1 else "fin"
J = "../../7405b_join/"
def strip(x):
    if isinstance(x, dict): return {k: strip(v) for k, v in x.items() if not any(t in k.lower() for t in ('ms', 'time', 'seconds', 'path', 'file', '_s'))}
    if isinstance(x, list): return [strip(v) for v in x]
    return round(x, 4) if isinstance(x, float) else x
for kind, refs in (("regress", (J + "regress/final2", J + "second_check/w/regress/rev", J + "second_check/wp/regress/rev")), ("flatreg", (J + "flatreg/final2", J + "second_check/w/flatreg/rev", J + "second_check/wp/flatreg/rev"))):
    mine = sorted(glob.glob("p/%s/%s/results/*.json" % (kind, TAG)))
    for a in refs:
        s, d, m = 0, [], []
        for f in mine:
            g = a + "/results/" + os.path.basename(f)
            if not os.path.exists(g): m.append(os.path.basename(f)); continue
            if strip(json.load(open(f))) == strip(json.load(open(g))): s += 1
            else: d.append(os.path.basename(f))
        gone = [os.path.basename(g) for g in glob.glob(a + "/results/*.json") if not os.path.exists("p/%s/%s/results/%s" % (kind, TAG, os.path.basename(g)))]
        print(kind, a, "mine", len(mine), "same", s, "differ", d, "no partner", m, "missing here", gone)
