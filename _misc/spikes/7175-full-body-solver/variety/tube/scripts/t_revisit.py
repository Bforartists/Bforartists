"""Path independence and same mouse point on a many-bone chain (many poses reach the same tip position).
A. revisit inside one drag: A -> B, still, -> C -> B, still, release (pose at B: arrival 1 vs 2, polished 1 vs 2, release vs a straight A -> B drag)
B. six routes to the same B inside one drag (direct, left, right, over, through the base side, flick): spread of the final poses
C. between drags: the same B reached from six different start poses (each start made by an earlier drag and released): spread of the final shapes, bend profiles
usage: -- <subject> [tag=..]"""
import sys, json, math, zlib, itertools
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
G = tl.init(subj, solver_kw=eval(OPT.get("skw", "{}")), map_extra=eval(OPT.get("mx", "None"))); S = G["S"]; MM = G["MM"]; tag = OPT.get("tag", "base")
TIP = S.idx[OPT["tip"]] if "tip" in OPT else (S.idx["jaw_up"] if subj == "SN" else (S.idx["A3.tip"] if subj == "C4" else G["tips"][-1])); ROOT = 0
body = [i for i in range(S.N) if not S.is_end[i]]; chain = [i for i in body if i == ROOT or i == TIP or S.anc[TIP, i]]; MID = chain[len(chain) // 2]
tl.reset(); P = tl.pos(); ax0 = tl.unit(P[TIP] - P[ROOT]); Z = np.array([0, 0, 1.0])
up = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0]); side = np.cross(ax0, up)
Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != ROOT and (i == TIP or S.anc[TIP, i])))
rows = dict(revisit=[], routes=[], starts=[])
f = Lc / MM / 1000.0   # chain length in the unit used by tl.revisit (offsets in metres / mm*1000 -> it multiplies by MM*1000)


def rev(name, dj, pins, off, det):
    r = tl.revisit(dj, tl.pins_of(pins), off, det, name=name); rows["revisit"].append(r); print("REVISIT", json.dumps(r), flush=True)


off = (-0.35 * ax0 + 0.25 * up) * Lc; det = (0.20 * side + 0.10 * up) * Lc
# tl.revisit multiplies its offsets by MM*1000 = 1 for K=1 (offsets in metres)
rev("tip | root loc", TIP, [(ROOT, "loc")], off, det)
rev("tip | nothing", TIP, [], off, det)
rev("tip | root+mid loc", TIP, [(ROOT, "loc"), (MID, "loc")], off * 0.6, det)
rev("mid | root loc", MID, [(ROOT, "loc")], (-0.15 * ax0 + 0.2 * up) * Lc, 0.12 * side * Lc)
rev("mid | root+tip loc", MID, [(ROOT, "loc"), (TIP, "loc")], (0.0 * ax0 + 0.08 * up) * Lc, 0.05 * side * Lc)
rev("root | tip loc", ROOT, [(TIP, "loc")], (0.30 * ax0 + 0.1 * up) * Lc, 0.12 * side * Lc)
rev("root | nothing", ROOT, [], (0.30 * ax0 + 0.1 * up) * Lc, 0.12 * side * Lc)

# ---- B. six routes inside one drag (root pinned), same B
B_off = (-0.35 * ax0 + 0.25 * up) * Lc
routes = {"direct": [], "left": [0.35 * Lc * side], "right": [-0.35 * Lc * side], "over": [0.4 * Lc * up + 0.1 * Lc * ax0], "base_side": [-0.7 * Lc * ax0 + 0.2 * Lc * up], "flick": None}
finals = {}
for rn, via in routes.items():
    tl.reset(); P0 = tl.pos(); a = P0[TIP]; Bp = a + B_off
    way = [a + v for v in via] if via else []
    if rn == "flick": ev = [("mv", a + 0.0 * ax0, "main"), ("mv", Bp, "jump"), ("pause", 600)]
    else: ev = tl.evs(sum([tl.smooth(*pair, 40) for pair in zip([a] + way, way + [Bp])], []), 600)
    rec = tl.run_drag(TIP, ev, pins=tl.pins_of([(ROOT, "loc")]), exact=False)
    sm = tl.summarize(rec, [ROOT]); bend, tw, rv = tl.bend_twist()
    finals[rn] = (rec["P1"].copy(), bend.copy())
    rows["routes"].append(dict(route=rn, miss=sm["miss_release_mm"], pops=sm["pops"], pop_max_mm=sm["pop_max_mm"], bend_total=round(float(bend.sum()), 1), bend=np.round(bend[chain], 1).tolist()))
    print("ROUTE", json.dumps(rows["routes"][-1]), flush=True)
sp = max(tl.jmm(finals[a][0], finals[b][0]) for a, b in itertools.combinations(finals, 2))
bsp = max(float(np.abs(finals[a][1] - finals[b][1]).max()) for a, b in itertools.combinations(finals, 2))
rows["route_spread_mm"] = round(sp, 2); rows["route_bend_spread_deg"] = round(bsp, 2); print("ROUTE_SPREAD", sp, bsp)

# ---- C. same B from six different start poses (between drags)
starts = [("straight", []), ("curl left", [(-0.45 * ax0 + 0.3 * side) * Lc]), ("curl right", [(-0.45 * ax0 - 0.3 * side) * Lc]), ("up high", [(-0.1 * ax0 + 0.55 * up) * Lc]), ("down", [(-0.2 * ax0 - 0.5 * up) * Lc]), ("hook", [(-0.55 * ax0 + 0.1 * up) * Lc])]
fin = {}
for sn, via in starts:
    tl.reset(); P0 = tl.pos(); a = P0[TIP]
    if via:
        rec0 = tl.run_drag(TIP, tl.evs(tl.smooth(a, a + via[0], 40), 300), pins=tl.pins_of([(ROOT, "loc")]), exact=False)
    a1 = tl.pos()[TIP]; start_P = tl.pos().copy()
    Bp = P0[TIP] + B_off
    rec = tl.run_drag(TIP, tl.evs(tl.smooth(a1, Bp, 50), 500), pins=tl.pins_of([(ROOT, "loc")]), exact=False)
    sm = tl.summarize(rec, [ROOT]); bend, tw, rv = tl.bend_twist()
    fin[sn] = (rec["P1"].copy(), bend.copy())
    rows["starts"].append(dict(start=sn, miss=sm["miss_release_mm"], pops=sm["pops"], moved_from_start_max_mm=round(tl.jmm(rec["P1"], start_P), 1), bend=np.round(bend[chain], 1).tolist(), bend_total=round(float(bend.sum()), 1)))
    print("START", json.dumps(rows["starts"][-1]), flush=True)
sp = max(tl.jmm(fin[a][0], fin[b][0]) for a, b in itertools.combinations(fin, 2)); bsp = max(float(np.abs(fin[a][1] - fin[b][1]).max()) for a, b in itertools.combinations(fin, 2))
rows["start_spread_mm"] = round(sp, 2); rows["start_bend_spread_deg"] = round(bsp, 2); print("START_SPREAD", sp, bsp)
tl.jd(tl.V + "results/revisit_%s_%s.json" % (subj, tag), dict(subject=subj, **rows, solver_kw=G["solver_kw"]))
print("DONE")
