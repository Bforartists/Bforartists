# SPDX-License-Identifier: GPL-2.0-or-later
"""C: the flat finder on every character and awkward case: the guess the drop makes at each drop point, the joint error against the ground truth, the time.
Also the view independence (the same drop 2 cm to the side) and the cost. -> results/c_finder.json"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flatlib import *
from bfa_rigging import drop, flat
ensure_addon()

FILES = ["flat_image", "flat_image_bent", "flat_image_onepiece", "flat_image_margin", "flat_image_across", "flat_image_gap", "flat_mesh", "flat_mesh_bent", "flat_mesh_onepiece", "flat_gp", "flat_gp_bent", "flat_gp_onearm", "flat_gp_onepiece"]
rows = []
times = []
for fname in FILES:
    open_file(fname)
    flat.clear()
    truth = truth_of(fname)
    defs = {"arm": definition("Part Arm"), "leg": definition("Part Leg")}
    dg = bpy.context.evaluated_depsgraph_get()
    first = True
    for limbname in ("arm.L", "arm.R", "leg.L", "leg.R"):
        kind = limbname.split(".")[0]
        if limbname == "arm.R" and fname.split("_")[-1] in ("gp", "image", "mesh"):
            pass
        for dn, a, b, f in DROPS[kind]:
            for jitter in ((0, 0), (0.02, 0.0), (0.0, -0.02)):
                p = point_between(truth, limbname, a, b, f) + Vector((jitter[0], 0, jitter[1]))
                o, d = front_ray(p)
                t0 = time.perf_counter()
                st = drop.make_state(dg, bpy.context.scene, defs[kind], "arm" if kind == "arm" else "leg", o, d)
                ms = (time.perf_counter() - t0) * 1000
                t = st.get("tube") or {}
                joints = {n: list(q) for n, q, _s in t.get("joints", [])}
                e = joint_errors(joints, truth, limbname) if joints else {}
                g = st.get("guess") or {}
                rows.append(dict(file=fname, limb=limbname, drop=dn, jitter=jitter, kind=st.get("kind"), guess=g.get("kind"), reason=st.get("reason"), targets=st.get("targets"),
                                 errors=e, max_mm=max_err(e), ms=round(ms, 1), notes=g.get("notes"), scene_ms=round(flat.TIMES["scene_ms"], 1) if first else None,
                                 alpha_ms=round(flat.TIMES["alpha_ms"], 2) if first else None))
                first = False
save("c_finder.json", rows)
import collections
by = collections.OrderedDict()
for r in rows:
    by.setdefault((r["file"], r["limb"]), []).append(r)
for k, rs in by.items():
    ok = [r for r in rs if r["errors"]]
    worst = max((r["max_mm"] for r in ok), default=None)
    per = {}
    for r in ok:
        for n, v in r["errors"].items():
            per[n] = max(per.get(n, 0), v["mm"])
    fail = [(r["drop"], r["jitter"], r["reason"]) for r in rs if not r["errors"]]
    print("RES", k, "found %d/%d" % (len(ok), len(rs)), "worst mm", worst, per, "| fail:", fail[:3], "| pieces", (ok[0]["notes"] or {}).get("pieces") if ok else "")
print("first hover scene_ms", [r["scene_ms"] for r in rows if r["scene_ms"] is not None])
print("median state ms", sorted(r["ms"] for r in rows)[len(rows) // 2], "max", max(r["ms"] for r in rows))
