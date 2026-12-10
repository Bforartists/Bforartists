"""Roll / twist along a tube when the tip (or the middle) is dragged around: cones (circles around the axis), a figure eight, a loop behind the base, a spiral in. Per shown frame the local twist
(rotation vector component about the bone axis) and the roll against a parallel-transport frame are measured from the rig; reported: worst per-bone twist, worst tip roll, final values.
usage: -- <subject> [tag=..]"""
import sys, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
G = tl.init(subj, solver_kw=eval(OPT.get("skw", "{}")), map_extra=eval(OPT.get("mx", "None"))); S = G["S"]; MM = G["MM"]; tag = OPT.get("tag", "base")
TIP = S.idx[OPT["tip"]] if "tip" in OPT else S.idx["jaw_up"] if subj == "SN" else (S.idx["A3.tip"] if subj == "C4" else G["tips"][-1]); ROOT = 0
body = [i for i in range(S.N) if not S.is_end[i]]
body_chain = [i for i in body if i == ROOT or i == TIP or S.anc[TIP, i]]
tl.reset(); P = tl.pos(); ax0 = tl.unit(P[TIP] - P[ROOT]); Z = np.array([0, 0, 1.0])
e1 = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0]); e2 = np.cross(ax0, e1)
Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != ROOT and (i == TIP or S.anc[TIP, i])))
rows = []


def run(lab, pins, pts, dj=TIP, pause=400, sample_every=4):
    tl.reset(); P0 = tl.pos(); a = P0[dj]
    ev = tl.evs(tl.smooth(a, pts[0], 30), 200) + tl.evs(pts, pause)
    # step through with run_drag but also sample twist from the rig after every sample_every-th shown frame: do it with a hook on still_after? use frames' Psol only for joint positions; twist needs the rig:
    # so replay: run_drag first (writes the rig at every frame), twist is sampled from the rig at the END of each call through a wrapper on R.step_converged
    R = G["R"]; samples = []; orig = R.step_converged; cnt = [0]

    def wrap(*aa, **kk):
        out = orig(*aa, **kk); cnt[0] += 1
        if cnt[0] % sample_every == 0:
            b, tw, rv = tl.bend_twist(); P_, D_ = R.joint_world(); r = tl.roll_profile(D_) - tl.roll_profile(G["REST_D"]); r = (r + 180) % 360 - 180
            ne = G["NOT_END"]; per = np.diff(np.concatenate([[0.0], r[ne]]))
            samples.append(dict(tw_max=float(np.abs(tw[ne]).max()), roll_tip=float(r[TIP if not S.is_end[TIP] else S.parent[TIP]]), per_max=float(np.abs(per).max()), bend_max=float(b.max()), bend_total=float(b.sum())))
        return out
    R.step_converged = wrap
    try: rec = tl.run_drag(dj, ev, pins=tl.pins_of(pins), exact=False)
    finally: R.step_converged = orig
    b, tw, rv = tl.bend_twist(); sm = tl.summarize(rec, [p[0] for p in pins]); P1, D1 = R.joint_world(); tr = tl.twist_report(D1)
    tws = np.array([s["tw_max"] for s in samples]); rl = np.array([s["roll_tip"] for s in samples]); pm = np.array([s["per_max"] for s in samples])
    row = dict(case=lab, pins=[tl.jn(p[0]) + ":" + p[1] for p in pins], dragged=tl.jn(dj), samples=len(samples), twist_local_max_deg=round(float(tws.max()), 2), twist_local_median=round(float(np.median(tws)), 2),
               tip_roll_abs_max_deg=round(float(np.abs(rl).max()), 2), tip_roll_final=tr["tip_roll"], per_bone_twist_step_max=round(float(pm.max()), 2), bend_total_max=round(max(s["bend_total"] for s in samples), 1),
               final_twist_local=np.round(tw[body_chain], 1).tolist(), miss_mm=sm["miss_release_mm"], pops=sm["pops"], pop_max_mm=sm["pop_max_mm"], pop_max_deg=sm["pop_max_deg"], slip_mm=sm["slip_max_mm"],
               final_roll=tr["roll_deg"], step_ms_med=sm["step_ms"]["median"])
    rows.append(row); print("TWIST", json.dumps({k: v for k, v in row.items() if k not in ("final_twist_local", "final_roll")}), flush=True)
    return rec


def cone(r_frac, rad_frac, revs, n=240, phase=0.0):
    out = []
    for k in range(n):
        t = phase + 2 * math.pi * revs * (k + 1) / n
        out.append(P[ROOT] + r_frac * Lc * ax0 + rad_frac * Lc * (math.cos(t) * e1 + math.sin(t) * e2))
    return out


root_pin = [(ROOT, "loc")]
run("cone r=0.8L, radius 0.3L, 2 revolutions, root pinned loc", root_pin, cone(0.8, 0.3, 2.0))
run("cone r=0.8L, radius 0.3L, 2 revolutions, root pinned both", [(ROOT, "both")], cone(0.8, 0.3, 2.0))
run("cone r=0.6L, radius 0.45L, 2 revolutions, root pinned loc", root_pin, cone(0.6, 0.45, 2.0))
run("cone r=0.8L, radius 0.3L, 2 revolutions, nothing pinned", [], cone(0.8, 0.3, 2.0))
fig8 = [P[ROOT] + 0.7 * Lc * ax0 + 0.35 * Lc * (math.sin(2 * math.pi * (k + 1) / 200) * e1 + 0.5 * math.sin(4 * math.pi * (k + 1) / 200) * e2) for k in range(200)]
run("figure eight, root pinned loc", root_pin, fig8)
loop = [P[ROOT] + Lc * (0.9 * math.cos(math.pi * (k + 1) / 120) * ax0 + 0.5 * math.sin(math.pi * (k + 1) / 120) * e1) for k in range(120)]
run("sweep over an arc to behind the base (180 deg), root pinned loc", root_pin, loop)
spiral = [P[ROOT] + (0.9 - 0.5 * (k + 1) / 300) * Lc * ax0 + (0.05 + 0.3 * (k + 1) / 300) * Lc * (math.cos(2 * math.pi * 3 * (k + 1) / 300) * e1 + math.sin(2 * math.pi * 3 * (k + 1) / 300) * e2) for k in range(300)]
run("spiral (3 turns) tightening toward the base, root pinned loc", root_pin, spiral)
mid = [i for i in body_chain][len(body_chain) // 2]
midcone = [P[mid] + 0.2 * Lc * (math.cos(2 * math.pi * 2 * (k + 1) / 200) * e1 + math.sin(2 * math.pi * 2 * (k + 1) / 200) * e2) for k in range(200)]
run("middle joint circle radius 0.2L x2, root pinned loc", root_pin, midcone, dj=mid)
tl.jd(tl.V + "results/twist_%s_%s.json" % (subj, tag), dict(subject=subj, rows=rows, solver_kw=G["solver_kw"]))
print("DONE")
