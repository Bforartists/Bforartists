# SPDX-License-Identifier: GPL-2.0-or-later
"""Good drops on the second check's characters: every limb, 30 / 50 / 70 % of each segment, on the pivot line and 2 cm to one side; only where the limb's own piece is the front one (decided
from the outlines the character was drawn with, not from the add-on's reading). Then at most 2 clicks of an ideal user.   -> results/drop.json, sheets/<case>.png
good = every joint within 5 % of the limb length, nothing asked. silent wrong = not good and nothing asked: building at once would have built it."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
import gen
SHEETS = os.path.join(HERE, "sheets")
os.makedirs(SHEETS, exist_ok=True)


def inside(poly, p):
    q = np.roll(poly, -1, axis=0)
    c = (poly[:, 1] <= p[1]) != (q[:, 1] <= p[1])
    if not c.any():
        return False
    xs = poly[c, 0] + (p[1] - poly[c, 1]) / (q[c, 1] - poly[c, 1]) * (q[c, 0] - poly[c, 0])
    return int((xs > p[0]).sum()) % 2 == 1


def shown(c, opt):
    """the visible polygon of every piece (without alpha: its rectangle)"""
    out = {}
    for n, (poly, y, col, piv) in c.p.items():
        if opt["mode"] == "noalpha":
            a, b = poly.min(0), poly.max(0)
            poly = np.array([a, (b[0], a[1]), b, (a[0], b[1])])
        out[n] = (poly, y, col)
    return out


def score(m, T, limb):
    if not m["joints"] or not m["chosen"]:
        return (99, 9.9)
    e = errors(FU.world_joints(m), T, limb)
    return (sum(v > .05 for v in e.values()) + len(m["ask"]), max(e.values()))


def do(m, op):
    if op[0] == "place":
        FC.click_joint(m, op[1], op[2])
    elif op[0] == "flip":
        m["flip"] = not m["flip"]; m["clicked"] = {}; FC.recompute(m)
    else:
        dict(toggle=FC.toggle, shift=FC.shift)[op[0]](m, op[1])


def ideal(m, T, limb):
    used = []
    for _ in range(2):
        now = score(m, T, limb)
        if now[0] == 0:
            break
        keep = FC.copy_of(m)
        ops = [("place", m["ask"][0], m["F"].q_of(list(T["joints"][limb].values())[m["ask"][0]]))] if m["ask"] else []
        ops += [("toggle", i) for i in m["comp"]] + [("shift", i) for i in m["chosen"]] + [("flip",)]
        best = None
        for op in ops:
            do(m, op)
            s = score(m, T, limb)
            if s < (best[0] if best else now):
                best = (s, op)
            FC.set_from(m, keep)
        if best is None:
            break
        do(m, best[1])
        used.append(str(best[1][:2]))
    return used


def sheet(case, c, opt, found):
    """picture of the character with the true pivots (white squares) and the first proposals of the middle drops (yellow crosses)"""
    S = shown(c, opt)
    allp = np.concatenate([p for p, _y, _c in S.values()])
    lo, hi = allp.min(0) - .05, allp.max(0) + .05
    ppm = 330 / max(hi - lo)
    w, h = [int(math.ceil(x)) for x in (hi - lo) * ppm]
    im = np.full((h, w, 3), .35, np.float32)
    for n, (poly, y, col) in sorted(S.items(), key=lambda x: -x[1][1]):
        a = gen.raster(poly, lo, w, h, ppm)
        edge = (a > .5) & (gen.blur(a, 2) < .93)
        im = im * (1 - a[..., None]) + np.array(col, np.float32) * a[..., None]
        im[edge] = .05

    def mark(p, col, cross):
        x, y = [int(v) for v in (np.array(p) - lo) * ppm]
        for k in range(-4, 5):
            for dx, dy in (((k, k), (k, -k)) if cross else ((k, -2), (k, 2), (-2, k), (2, k))):
                if (cross or abs(k) <= 2) and 0 <= x + dx < w and 0 <= y + dy < h:
                    im[y + dy, x + dx] = col
    for j in c.J.values():
        for p in j.values():
            mark(p, (1, 1, 1), False)
    for pts in found:
        for p in pts:
            mark(p, (1, 1, 0), True)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = im
    img = bpy.data.images.new("sheet", w, h)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(SHEETS, case + ".png")
    img.file_format = 'PNG'
    img.save()


rows = []
for case in (gen.HOLD if ARGS == ["hold"] else ARGS or gen.CASES):
    T = open_case(case)
    c, opt = gen.make(case)
    S = shown(c, opt)
    Gi = opt["G"].inverted()
    found = []
    back = {v: k for k, v in T["names"].items()}
    for limb, j in c.J.items():
        kind = "arm" if "arm" in limb else "leg"
        P = [np.array(p, float) for p in j.values()]
        for si, (a, b) in enumerate(zip(P, P[1:])):
            d = (b - a) / np.hypot(*(b - a))
            for f in (.3, .5, .7):
                for aside in (0, 1):
                    p = a + (b - a) * f + np.array((-d[1], d[0])) * .02 * aside * T.get("scale2", 1.0)
                    hit = [n for n, (poly, y, _c) in sorted(S.items(), key=lambda x: x[1][1]) if inside(poly, p)]
                    if not hit or hit[0] not in c.own[limb]:
                        continue
                    r = dict(case=case, limb=limb, kind=kind, seg=si, f=f, aside=aside, on=hit[0])
                    rows.append(r)
                    try:
                        t0 = time.perf_counter()
                        st = state(kind, *ray(opt["G"] @ Vector((p[0], 0, p[1])), T))
                        r["ms"] = round((time.perf_counter() - t0) * 1000, 1)
                        m = st.get("flat")
                        if m is None:
                            r.update(result="refused" if st.get("flat_refused") else "3d", reason=st.get("flat_refused") or st.get("reason"))
                            continue
                        e = errors(FU.world_joints(m), T, limb)
                        got = {back[i.split("#")[0]] for i in m["chosen"]}
                        r.update(result="ask" if m["ask"] else "ok", err={k: round(v * 100, 1) for k, v in e.items()}, good=not m["ask"] and max(e.values()) <= .05, extra=sorted(got - set(c.own[limb])),
                                 missing=sorted(set(c.own[limb]) - got), slots=[[back[i.split("#")[0]] for i in s] for s in m["slots"]], worst=round(max(e.values()) * 100, 1))
                        if f == .5 and not aside:
                            found.append([[(Gi @ Vector(q))[0], (Gi @ Vector(q))[2]] for q in FU.world_joints(m)])
                        r["clicks"] = ideal(m, T, limb)
                        e2 = errors(FU.world_joints(m), T, limb) if m["joints"] else dict(x=9)
                        r.update(good2=not m["ask"] and max(e2.values()) <= .05, worst2=round(max(e2.values()) * 100, 1), err2={k: round(v * 100, 1) for k, v in e2.items()})
                    except Exception as ex:
                        r.update(result="exception", reason=repr(ex), trace=traceback.format_exc())
                        print(r["trace"])
    sheet(case, c, opt, found)
    for kind in ("arm", "leg"):
        q = [r for r in rows if r["case"] == case and r["kind"] == kind]
        reasons = {}
        for r in q:
            if r["result"] in ("refused", "3d", "exception"):
                k = r["result"] + ": " + str(r["reason"])[:70]
                reasons[k] = reasons.get(k, 0) + 1
        ex = sorted({x for r in q for x in r.get("extra", ())})
        mi = sorted({x for r in q for x in r.get("missing", ())})
        say("%-10s %s n %2d good %2d after2 %2d ask %2d refused %2d silent-wrong %2d worst %s%% -> %s%% extra %s missing %s %s" % (case, kind, len(q), sum(bool(r.get("good")) for r in q),
            sum(bool(r.get("good2")) for r in q), sum(r["result"] == "ask" for r in q), sum(r["result"] in ("refused", "3d") for r in q), sum(r["result"] == "ok" and not r["good"] for r in q),
            max((r["worst"] for r in q if "worst" in r), default=None), max((r["worst2"] for r in q if "worst2" in r), default=None), ex, mi, reasons or ""))
for kind in ("arm", "leg"):
    q = [r for r in rows if r["kind"] == kind]
    say("TOTAL", kind, "n", len(q), "good", sum(bool(r.get("good")) for r in q), "after2", sum(bool(r.get("good2")) for r in q), "ask", sum(r["result"] == "ask" for r in q), "refused",
        sum(r["result"] in ("refused", "3d") for r in q), "silent wrong", sum(r["result"] == "ok" and not r["good"] for r in q))
dump("drop%s.json" % ("_hold" if ARGS == ["hold"] else "_part" if ARGS else ""), rows)
