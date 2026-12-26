# SPDX-License-Identifier: GPL-2.0-or-later
"""Hover cost on the 49-piece figure: state() + the preview's areas, as one mouse move does.  run_bfa.sh - tests/prof.py"""
import sys, os, cProfile, pstats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
open_blend(os.path.join(W, "hold_script", "blend", "h10_busy.blend"))
T = json.load(open(os.path.join(W, "hold_script", "blend", "h10_busy.json")))
n = Vector(T["normal"])
pts = []
for limb, j in T["joints"].items():
    v = [Vector(p) for p in j.values()]
    for a, b in zip(v, v[1:]):
        for f in (.3, .5, .7):
            pts.append(("arm" if limb.startswith("arm") else "leg", a.lerp(b, f)))
def move(kind, p):
    st = state(defn("Part " + kind.title()), kind, p + n * 20 * max(1, T["size"]), -n)
    if st.get("flat") is not None:
        FU.fills(st["flat"])
    return st
move(*pts[0])
d = {k: defn("Part " + k.title()) for k in ("arm", "leg")}
def one(kind, p):
    st = state(d[kind], kind, p + n * 20 * max(1, T["size"]), -n)
    if st.get("flat") is not None:
        FU.fills(st["flat"])
times = {}
for kind, p in pts:
    t = time.perf_counter(); one(kind, p); times.setdefault(kind, []).append((time.perf_counter() - t) * 1000)
for k, v in times.items():
    print("RES", k, "median %.1f max %.1f ms" % (sorted(v)[len(v) // 2], max(v)))
pr = cProfile.Profile(); pr.enable()
for kind, p in pts:
    one(kind, p)
pr.disable()
pstats.Stats(pr).sort_stats("tottime").print_stats(8)
