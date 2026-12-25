# What it is: how much the wall results depend on the thresholds (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from shapes import *

rows = []
SKEL = VARIANTS["skel"]
for gap in (-0.5, 0.0, 1.0):
    for palm in (True, False):
        for hops in (1, 2, 3, 4):
            r = comb(gap, FINE, dict(SKEL, hops=hops), palm, 7)
            rows.append({"what": "skel hops", "value": hops, "palm": palm, "gap": gap,
                         "leak": r["leak"], "base": r["own_at_base"]})
    for reach in (1.0, 1.5, float("inf")):
        r = comb(gap, FINE, dict(SKEL, reach=reach), True, 7)
        rows.append({"what": "skel reach", "value": str(reach), "gap": gap, "leak": r["leak"], "base": r["own_at_base"],
                     "torso": arm_on_torso(gap, FINE, dict(SKEL, reach=reach), 7)["forearm_from_torso"]})
    for strength in (0.0, 0.01, 0.1, 0.5):
        r = comb(gap, FINE, dict(SKEL, wall_strength=strength), True, 7)
        rows.append({"what": "skel strength", "value": strength, "gap": gap, "leak": r["leak"], "base": r["own_at_base"]})
for eps in (0.0, 0.005, 0.02, 0.1, 0.25):
    for gap in (-0.25, 0.0, 0.1, 0.5):
        o = dict(VARIANTS["surf"], wall_eps=eps)
        rows.append({"what": "surf eps", "value": eps, "gap": gap,
                     "leak": pair(gap, FINE, o, 7)["leak"], "leak_aligned": pair(gap, FINE, o)["leak"]})
# cube centres exactly on a touching face: the same case with slightly other cube sizes
for name in ("surf", "surf+skel"):
    for across in (5.6, 6.0, 6.4):
        r = arm_on_torso(0.0, across, VARIANTS[name])
        rows.append({"what": "face contact " + name, "value": across, "gap": 0.0,
                     "torso_side": r["torso_side_from_arm"], "forearm": r["forearm_from_torso"]})
save_json("thresholds.json", rows)
for r in rows:
    print(json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}))
