"""Carry modes rigid / hang / room on trunk-side drags of a chain (middle, root, a quarter joint) where the part beyond the dragged joint is free (nothing pinned) or the far end pinned.
usage: -- <subject> [tag=..]"""
import sys, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
G = tl.init(subj); S = G["S"]; MM = G["MM"]; tag = OPT.get("tag", "base")
body = [i for i in range(S.N) if not S.is_end[i]]
TIP = S.idx["jaw_up"] if subj == "SN" else (S.idx["A3.tip"] if subj == "C4" else G["tips"][-1]); ROOT = 0
chain = [i for i in body if i == ROOT or i == TIP or S.anc[TIP, i]]; MID = chain[len(chain) // 2]; Q1 = chain[len(chain) // 4]
tl.reset(); P_ = tl.pos(); ax0 = tl.unit(P_[TIP] - P_[0]); Z = np.array([0, 0, 1.0])
up = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0]); side = np.cross(ax0, up)
Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != 0 and (i == TIP or S.anc[TIP, i])))
extra = [S.idx["B3.tip"]] if subj == "C4" else []
cases = [("C1 mid dragged up, nothing pinned", MID, [], [0.25 * up]), ("C2 mid dragged sideways, root pinned", MID, [(ROOT, "loc")], [0.2 * side]),
         ("C3 quarter joint arc, root pinned", Q1, [(ROOT, "loc")], [0.12 * up + 0.05 * side, 0.12 * side, -0.12 * up + 0.05 * side]), ("C4 root dragged up, nothing pinned (arc)", ROOT, [], [0.2 * up, 0.2 * side + 0.1 * up, -0.1 * side]),
         ("C5 mid dragged, tip pinned", MID, [(TIP, "loc")], [0.15 * up + 0.1 * side])]
rows = []
for lab, dj, pins, offs in cases:
    res = {}
    for mode in ("rigid", "hang", "room"):
        tl.reset(); SOLV = G["SOLV"]; SOLV.carry_mode = mode; a = tl.pos()[dj]; pts = []; cur = a
        for o in offs: pts += tl.smooth(cur, a + o * Lc, 40); cur = a + o * Lc
        X0 = tl.mesh_world()
        rec = tl.run_drag(dj, tl.evs(pts, 400), pins=tl.pins_of(pins), exact=False); sm = tl.summarize(rec, [p[0] for p in pins])
        P1 = rec["P1"]; d = np.linalg.norm(P1 - rec["P0"], axis=1) / MM; b, tw, rv = tl.bend_twist()
        res[mode] = dict(tip_moved=round(float(d[TIP]), 1), tip_pos=(P1[TIP] / MM).round(1).tolist(), miss=sm["miss_release_mm"], pops=sm["pops"], pop_max_mm=sm["pop_max_mm"], slip=sm["slip_max_mm"], bend_total=round(float(b.sum()), 1),
                         bend_beyond=[round(float(b[j]), 1) for j in chain if j != ROOT and (j == dj or S.anc[j, dj])], P1=P1)
        if extra: res[mode]["other_limb_tip_moved"] = round(float(d[extra[0]]), 1)
    modes = list(res); diff = {f"{a_}_vs_{b_}": round(tl.jmm(res[a_]["P1"], res[b_]["P1"]), 1) for a_, b_ in (("rigid", "hang"), ("rigid", "room"), ("hang", "room"))}
    for m in res: res[m].pop("P1")
    rows.append(dict(case=lab, modes=res, pose_difference_mm=diff)); print("CARRY", json.dumps(rows[-1]), flush=True)
G["SOLV"].carry_mode = "rigid"
tl.jd(tl.V + "results/carry_%s_%s.json" % (subj, tag), dict(subject=subj, rows=rows)); print("DONE")
