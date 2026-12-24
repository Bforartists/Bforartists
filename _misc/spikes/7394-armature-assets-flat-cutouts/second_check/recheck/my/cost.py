# SPDX-License-Identifier: GPL-2.0-or-later
"""ms per hover (second and later moves) of an arm and a spine drop.  RC_CHARS, RV_ADDON; run.sh - my/cost.py -- <case>"""
import os, sys
ME = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(ME)
exec(open(os.path.join(R, "holdout", "measure_rc.py")).read().split("\nrows = []\nfor case in CASES")[0].replace("TAG = ARGS[0]", "TAG=''").replace("ARGS[1]", "ARGS[0]"))
import statistics as S
for case in CASES:
    open_blend(os.path.join(CHARS, case + ".blend")); T = json.load(open(os.path.join(CHARS, case + ".json"))); Gi = Matrix(T["G"]).inverted()
    for limb in ("arm.L", "leg.L", "spine"):
        if limb == "spine": p = np.array(T["polys"][T["torso"]][0]).mean(0)
        else: v = [Gi @ Vector(x) for x in T["joints"][limb].values()]; q = v[1].lerp(v[2], .5); p = (q[0], q[2])
        d = defn(PART[limb[:3] if limb != "spine" else "spine"]); G = Matrix(T["G"]); n = Vector(T["normal"]); o = G @ Vector((p[0], 0, p[1])) + n * 20; t = []
        for _ in range(12):
            a = time.perf_counter(); st = state(d, limb[:3] if limb != "spine" else "spine", o, -n); t.append((time.perf_counter() - a) * 1000)
        print("RES", case, limb, st["kind"], "first %.0f later %.1f ms" % (t[0], S.median(t[1:])))
