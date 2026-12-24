# SPDX-License-Identifier: GPL-2.0-or-later
"""Drops on the ten hold-out characters, with the add-on in RV_ADDON (else the work folder's).  run_bfa.sh - fix/holdout/measure.py -- <tag>
Arm and leg drops: 30 / 50 / 70 % of each segment, on the pivot line and 2 cm to one side, only where the limb's own piece is the front one (from the outlines the character
was drawn with). Right = every joint within 5 % of the limb length and nothing left to answer. Then at most 2 corrections of an ideal user, chosen greedily: a click (a piece
in or out, a piece one segment on, flip, place the asked joint) or one handle drag (that joint is then exact).
Spine drops: torso box x 35 / 50 %, height 30 / 50 / 70 %, where the torso is the front piece. Right = this torso, the whole head taken, no limb piece and no other piece that
is not on the body; spine from hips to neck towards the head. A correction is one click on one piece."""
import sys, os, json, traceback, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tests"))
from flib import *

register()
TAG = ARGS[0]
CASES = ["h01_dwarf", "h02_marionette", "h03_winter", "h04_witch", "h05_tailcat", "h06_runner", "h07_horse", "h08_sixpiece", "h09_tilted", "h10_busy"]
PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")
BODY = ("belt", "scarf", "skirt", "button", "pocket", "collar")          # on the body: fine to take with the spine, not required


def inside(poly, p):
    q = np.roll(poly, -1, axis=0)
    c = (poly[:, 1] <= p[1]) != (q[:, 1] <= p[1])
    if not c.any():
        return False
    xs = poly[c, 0] + (p[1] - poly[c, 1]) / (q[c, 1] - poly[c, 1]) * (q[c, 0] - poly[c, 0])
    return int((xs > p[0]).sum()) % 2 == 1


def front_piece(polys, p):
    hit = [(d, n) for n, (poly, d) in polys.items() if inside(poly, p)]
    return min(hit)[1] if hit else None


def norm(i, T):
    return i if i in T["polys"] else i.split("#")[0]


def errs(points, T, limb):
    n = Vector(T["normal"])
    L = limb_len(T, limb)
    out = []
    for t, p in zip(T["joints"][limb].values(), points):
        d = Vector(p) - Vector(t)
        out.append((d - n * d.dot(n)).length / L)
    return out


def current(m, drags, T, limb):
    """joints as the handles stand, and the questions still open"""
    pts = list(FU.world_joints(m))
    tr = list(T["joints"][limb].values())
    for k in drags:
        if k < len(pts):
            pts[k] = Vector(tr[k])
    return pts, [k for k in m["ask"] if k not in drags]


def score(m, drags, T, limb):
    if not m["joints"] or not m["chosen"]:
        return (99, 9.9)
    pts, ask = current(m, drags, T, limb)
    e = errs(pts, T, limb)
    return (sum(v > .05 for v in e) + len(ask), max(e))


def do(m, drags, op, T, limb):
    if op[0] == "drag":
        drags.add(op[1])
    elif op[0] == "place":
        FC.click_joint(m, op[1], m["F"].q_of(Vector(list(T["joints"][limb].values())[op[1]])))
    elif op[0] == "flip":
        m["flip"] = not m["flip"]
        m["clicked"] = {}
        drags.clear()
        FC.recompute(m)
    else:
        dict(toggle=FC.toggle, shift=FC.shift)[op[0]](m, op[1])


def ideal(m, T, limb):
    used, drags = [], set()
    for _ in range(2):
        now = score(m, drags, T, limb)
        if now[0] == 0:
            break
        keep, kd = FC.copy_of(m), set(drags)
        ask = current(m, drags, T, limb)[1] if m["joints"] else []
        ops = [("place", ask[0])] if ask else []
        ops += [("toggle", i) for i in m["comp"]] + [("shift", i) for i in m["chosen"]] + [("flip",)]
        if m["joints"] and not any(u[0] == "drag" for u in used):          # one handle drag at most
            ops += [("drag", k) for k in range(len(m["names"]))]
        best = None
        for op in ops:
            do(m, drags, op, T, limb)
            s = score(m, drags, T, limb)
            if s < (best[0] if best else now):
                best = (s, op)
            FC.set_from(m, keep)
            drags.clear(); drags.update(kd)
        if best is None:
            break
        do(m, drags, best[1], T, limb)
        used.append(best[1])
    good = bool(m["joints"]) and score(m, drags, T, limb)[0] == 0
    return used, good


def drop_at(kind, p, T):
    G = Matrix(T["G"])
    n = Vector(T["normal"])
    o = G @ Vector((p[0], 0, p[1])) + n * 20.0 * max(1.0, T["size"])
    return state(defn(PART[kind]), kind, o, -n)


def limb_rows(case, T, polys):
    rows = []
    Gi = Matrix(T["G"]).inverted()
    for limb, joints in T["joints"].items():
        kind = "arm" if limb.startswith("arm") else "leg"
        P = [np.array(((Gi @ Vector(v))[0], (Gi @ Vector(v))[2])) for v in joints.values()]
        own = set(T["own"][limb])
        for si, (a, b) in enumerate(zip(P, P[1:])):
            d = (b - a) / np.hypot(*(b - a))
            for f in (.3, .5, .7):
                for aside in (0, 1):
                    p = a + (b - a) * f + np.array((-d[1], d[0])) * .02 * aside
                    if front_piece(polys, p) not in own:
                        continue
                    r = dict(case=case, limb=limb, kind=kind, seg=si, f=f, aside=aside)
                    rows.append(r)
                    try:
                        st = drop_at(kind, p, T)
                        m = st.get("flat")
                        if m is None:
                            r.update(result="refused", reason=str(st.get("flat_refused") or st.get("reason")), good=False, good2=False)
                            continue
                        got = {norm(i, T) for i in m["chosen"]}
                        e = errs(FU.world_joints(m), T, limb) if m["joints"] else [9]
                        ask = bool(m["ask"])
                        r.update(result="ask" if ask else "ok", good=not ask and max(e) <= .05, worst=round(max(e) * 100, 1), extra=sorted(got - own), missing=sorted(own - got))
                        used, good2 = ideal(m, T, limb)
                        got2 = {norm(i, T) for i in m["chosen"]}
                        r.update(good2=good2, used=[str(u[0]) for u in used], extra2=sorted(got2 - own), missing2=sorted(own - got2))
                    except Exception as ex:
                        r.update(result="exception", reason=repr(ex), good=False, good2=False)
                        traceback.print_exc()
    return rows


def spine_rows(case, T, polys):
    rows = []
    torso = T["torso"]
    q = polys[torso][0]
    lo, hi = q.min(0), q.max(0)
    head = set(T["head"])
    limbs = {n for v in T["own"].values() for n in v}
    for fx in (.35, .5):
        for fz in (.3, .5, .7):
            p = lo + (hi - lo) * np.array((fx, fz))
            if front_piece(polys, p) != torso:
                continue
            r = dict(case=case, kind="spine", fx=fx, fz=fz)
            rows.append(r)
            try:
                st = drop_at("spine", p, T)
                m = st.get("flat")
                if m is None:
                    r.update(result="refused", reason=str(st.get("flat_refused") or st.get("reason")), good=False, good2=False)
                    continue
                taken = {norm(i, T) for i in m["chosen"]} - {torso}
                right_torso = norm(m.get("torso", ""), T) == torso
                missing = head - taken
                wrong = {n for n in taken - head if n in limbs or not any(b in n for b in BODY) and "#" not in n and n != torso}
                if T["pieces"] and any("#" in n for n in polys):          # one mesh: ids carry no names, everything that is not head or limb is body or tail
                    wrong = taken & limbs
                Gi = Matrix(T["G"]).inverted()
                J = [np.array(((Gi @ Vector(v))[0], (Gi @ Vector(v))[2])) for v in FU.world_joints(m)]
                hc = np.mean([polys[n][0].mean(0) for n in head], axis=0)
                pad = 0.05 * (hi - lo)
                axis_ok = (np.linalg.norm(J[-1] - hc) < np.linalg.norm(J[0] - hc)) and all((j >= lo - pad).all() and (j <= hi + pad).all() for j in J[:5])
                n_fix = len(missing) + len(wrong)
                good = right_torso and axis_ok and n_fix == 0
                r.update(result="ok", good=good, good2=right_torso and axis_ok and n_fix <= 2, missing=sorted(missing), extra=sorted(wrong), axis=bool(axis_ok), torso_ok=bool(right_torso))
            except Exception as ex:
                r.update(result="exception", reason=repr(ex), good=False, good2=False)
                traceback.print_exc()
    return rows


rows = []
for case in CASES:
    open_blend(os.path.join(HERE, "blend", case + ".blend"))
    T = json.load(open(os.path.join(HERE, "blend", case + ".json")))
    polys = {n: (np.array(p, float), d) for n, (p, d) in T["polys"].items()}
    t0 = time.perf_counter()
    q = limb_rows(case, T, polys) + spine_rows(case, T, polys)
    rows += q
    for kind in ("arm", "leg", "spine"):
        k = [r for r in q if r["kind"] == kind]
        why = sorted({r["reason"][:60] for r in k if "reason" in r})
        print("RES %-14s %-5s n %3d good %3d after2 %3d ask %3d refused %3d silent %3d extra %s missing %s %s" % (case, kind, len(k), sum(r["good"] for r in k), sum(r["good2"] for r in k),
              sum(r["result"] == "ask" for r in k), sum(r["result"] in ("refused", "exception") for r in k), sum(r["result"] == "ok" and not r["good"] for r in k),
              sorted({x for r in k for x in r.get("extra", ())})[:8], sorted({x for r in k for x in r.get("missing", ())})[:8], why or ""), flush=True)
os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
json.dump(rows, open(os.path.join(HERE, "results", TAG + ".json"), "w"), indent=1, default=str)
for kind in ("arm", "leg", "spine"):
    k = [r for r in rows if r["kind"] == kind]
    print("RES TOTAL", TAG, kind, "n", len(k), "good", sum(r["good"] for r in k), "after2", sum(r["good2"] for r in k), "ask", sum(r["result"] == "ask" for r in k),
          "refused", sum(r["result"] == "refused" for r in k), "exception", sum(r["result"] == "exception" for r in k), "silent", sum(r["result"] == "ok" and not r["good"] for r in k),
          "pieces_exact_and_good", sum(r["good"] and not r.get("extra") and not r.get("missing") for r in k))
