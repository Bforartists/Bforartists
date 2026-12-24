# SPDX-License-Identifier: GPL-2.0-or-later
"""Error of each joint in % of the limb length, for one drop per limb.  run.sh - holdout/perjoint.py -- <case,...>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "measure_rc.py")).read().split("\nrows = []\nfor case in CASES")[0].replace("TAG = ARGS[0]", "TAG=''").replace("ARGS[1]", "ARGS[0]"))
for case in CASES:
    open_blend(os.path.join(CHARS, case + ".blend"))
    T = json.load(open(os.path.join(CHARS, case + ".json"))); Gi = Matrix(T["G"]).inverted()
    for limb, j in T["joints"].items():
        P = [Gi @ Vector(v) for v in j.values()]
        for s in (0, 1):
            p = P[s].lerp(P[s + 1], .5)
            m = drop_at("arm" if limb.startswith("arm") else "leg", (p[0], p[2]), T).get("flat")
            print("RES", case, limb, s, [round(e * 100, 1) for e in errs(FU.world_joints(m), T, limb)] if m and m["joints"] else None, m and m["ask"], m and m["chosen"])
