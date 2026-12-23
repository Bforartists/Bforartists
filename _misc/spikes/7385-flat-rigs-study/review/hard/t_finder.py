# SPDX-License-Identifier: GPL-2.0-or-later
"""The drop's guess on every hard character: 9 drop points per limb (30, 50, 70 % of each segment), seen square to the character's plane; joint error in the plane
against the pivots, scaled to a 1.7 m character. Points where another part of the body covers the limb are left out. -> results/hard_finder.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
register()
cases = ARGS or MH.IMAGE + MH.GP
rows, summary = [], []
for case in cases:
    T = open_case(case)
    D = dict(arm=defn("Part Arm"), leg=defn("Part Leg"))
    S, _J = MH.build_shapes(case)
    views = [("plane", T["normal"])] + ([("world front", (0, -1, 0))] if case.startswith("tilt") else [])
    for vn, n in views:
        for limb in ("arm.L", "arm.R", "leg.L", "leg.R"):
            kind, sd = limb.split(".")
            J = list(T["joints"][limb].items())
            for (a, pa), (b, pb), seg in zip(J, J[1:], NAMES[kind]):
                for f in (0.3, 0.5, 0.7):
                    p = Vector(pa).lerp(Vector(pb), f)
                    if not case.startswith("gp") and T["size"] == 1.0 and T["normal"][1] < -0.99:
                        x, z = np.array([p.x]), np.array([p.z])
                        on = [q for q, s in S.items() if s.sd(x, z)[0] < -0.004 and q != "bg"]
                        top = min(on, key=lambda q: MH.depth_of(q, case)) if on else None
                        if top is None or not (top.endswith("." + sd) and top.split(".")[0] in NAMES[kind] + (("sleeve", "cuff") if kind == "arm" else ())):
                            continue                      # nothing drawn there, or something else is in front: the artist would not drop here
                    o, d = ray(p, n, T)
                    t0 = time.perf_counter()
                    r = dict(case=case, view=vn, limb=limb, seg=seg, f=f)
                    try:
                        st = state(D[kind], kind, o, d)
                        g = st.get("guess") or {}
                        e, L = errors(st, T, limb)
                        r.update(kind=st["kind"], guess=g.get("kind"), reason=st.get("reason"), err={k: round(v, 1) for k, v in e.items()}, limb_mm=round(L),
                                 worst=round(max(e.values()), 1) if e else None, pieces=(g.get("notes") or {}).get("pieces"), text=g.get("text"))
                    except Exception as ex:
                        r.update(kind="exception", reason=repr(ex), trace=traceback.format_exc(), worst=None)
                    r["ms"] = round((time.perf_counter() - t0) * 1000, 1)
                    rows.append(r)
        for kind in ("arm", "leg"):
            q = [r for r in rows if r["case"] == case and r["view"] == vn and r["limb"].startswith(kind)]
            if not q:
                continue
            ok = [r for r in q if r.get("guess") == "flat"]
            w = sorted(r["worst"] for r in ok)
            L = q[0].get("limb_mm") or 1
            good = sum(1 for r in ok if r["worst"] <= 0.05 * L)
            jm = {}
            for r in ok:
                for k, v in r["err"].items():
                    jm.setdefault(k, []).append(v)
            s = dict(case=case, view=vn, limb=kind, drops=len(q), flat=len(ok), within5pct=good, median=float(np.median(w)) if w else None, worst=w[-1] if w else None,
                     median_pct=round(100 * float(np.median(w)) / L, 1) if w else None, worst_pct=round(100 * w[-1] / L, 1) if w else None,
                     joints_median={k: round(float(np.median(v)), 1) for k, v in jm.items()},
                     other=sorted({"%s/%s: %s" % (r.get("kind"), r.get("guess"), (r.get("reason") or "")[:70]) for r in q if r.get("guess") != "flat"}), max_ms=max(r["ms"] for r in q))
            summary.append(s)
            print("RES %-17s %-11s %-3s flat %2d/%2d good %2d  median %7s mm %5s%%  worst %7s mm %5s%%  %s %s" % (case, vn, kind, s["flat"], s["drops"], good, s["median"], s["median_pct"], s["worst"],
                  s["worst_pct"], s["joints_median"], s["other"]), flush=True)
dump("hard_finder.json" if not ARGS else "hard_finder_part.json", dict(summary=summary, rows=rows))
