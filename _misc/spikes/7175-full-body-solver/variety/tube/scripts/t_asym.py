"""C4 (Y): the automatic map picks limb A as 'trunk' and limb B as 'limb' (tie on subtree size). Same mirrored mouse moves on A and on B: root pinned / other tip pinned / nothing pinned."""
import sys, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
G = tl.init("C4"); S = G["S"]; MM = G["MM"]
r1 = np.array([0, 0, 1.25]); mirror = lambda p: np.array([-p[0], p[1], p[2]])
tgts = [("up+fwd", np.array([0.15, -0.30, 0.55])), ("across (toward the other limb)", np.array([-0.30, 0.0, 0.40])), ("out and down", np.array([0.55, 0.0, 0.05])), ("fwd low", np.array([0.20, -0.45, 0.20]))]
rows = []
for lab, off in tgts:
    for pinlab, pinspec in (("root loc", "root"), ("other tip loc", "other"), ("nothing", None)):
        for limb in ("A", "B"):
            tl.reset(); P0 = tl.pos(); tip = S.idx["%s3.tip" % limb]; oth = S.idx["%s3.tip" % ("B" if limb == "A" else "A")]
            o = off if limb == "A" else mirror(off); tgt = r1 + o
            pins = [(0, "loc")] if pinspec == "root" else ([(oth, "loc")] if pinspec == "other" else [])
            rng = np.random.default_rng(3)
            ev = tl.hand_events(P0[tip], [tgt], rng, jump_p=0.0)
            rec = tl.run_drag(tip, ev, pins=tl.pins_of(pins), exact=False); sm = tl.summarize(rec, [p[0] for p in pins])
            b, tw, rv = tl.bend_twist(); d = np.linalg.norm(rec["P1"] - rec["P0"], axis=1) / MM
            names = ["root1", "%s1" % limb, "%s2" % limb, "%s3" % limb]
            rows.append(dict(move=lab, pins=pinlab, limb=limb, role=("trunk" if limb == "A" else "limb"), miss=sm["miss_release_mm"], pops=sm["pops"], pop_max=sm["pop_max_mm"], slip=sm["slip_max_mm"],
                             bend=[round(float(b[S.idx[n]]), 1) for n in names], root_moved=round(float(d[0]), 1), other_tip_moved=round(float(d[oth]), 1), ms=sm["step_ms"]["median"]))
            print("ASYM", json.dumps(rows[-1]), flush=True)
tl.jd(tl.V + "results/asym_C4.json", rows); print("DONE")
