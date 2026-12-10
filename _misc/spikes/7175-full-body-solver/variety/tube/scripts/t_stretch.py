"""Past full length: the chains cannot stretch. The tip is dragged outward (root pinned: loc) from 0.6 L to 1.5 L along a ray at several angles to the axis, window call pattern.
Per shown frame: tip radius / L, angle between the tip direction and the mouse direction (seen from the root), per-frame jump. Also: one-event jumps from 0.8 L to 1.4 L, a path across the sphere, and a free chain (nothing pinned).
usage: -- <subject> [tag=..]"""
import sys, json, math, zlib
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
G = tl.init(subj, solver_kw=eval(OPT.get("skw", "{}")), map_extra=eval(OPT.get("mx", "None"))); S = G["S"]; MM = G["MM"]; tag = OPT.get("tag", "base")
body = [i for i in range(S.N) if not S.is_end[i]]
TIP = S.idx[OPT["tip"]] if "tip" in OPT else S.idx["jaw_up"] if subj == "SN" else (S.idx["A3.tip"] if subj == "C4" else G["tips"][-1])
ROOT = 0
tl.reset(); P = tl.pos(); ax0 = tl.unit(P[TIP] - P[ROOT]); L = float(np.linalg.norm(P[TIP] - P[ROOT])); Z = np.array([0, 0, 1.0])
up_dir = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0])
Lchain = float(sum(G["SEG0"][i] for i in range(S.N) if i != ROOT and (i == TIP or S.anc[TIP, i])))
print("L straight %.3f chain %.3f" % (L, Lchain))
rows = []


def sweep(lab, pins, angle_deg, r0, r1, step_mm=8.0, jump=False, free=False, from_pose=None):
    tl.reset(); P0 = tl.pos(); R0 = P0[ROOT]
    d = math.cos(math.radians(angle_deg)) * ax0 + math.sin(math.radians(angle_deg)) * up_dir
    a = P0[TIP]
    if jump: pts = [R0 + r0 * Lchain * d, R0 + r1 * Lchain * d]
    else:
        n = max(6, int((r1 - r0) * Lchain / MM / step_mm)); pts = [R0 + (r0 + (r1 - r0) * (k + 1) / n) * Lchain * d for k in range(n)]
    # first get to r0 (smooth), then the sweep
    ev = tl.evs(tl.smooth(a, R0 + r0 * Lchain * d, 30), 200) + tl.evs(pts, 400)
    rec = tl.run_drag(TIP, ev, pins=tl.pins_of(pins), exact=False)
    fr = rec["frames"]; tgt_dirs = []
    rad = []; ang = []; tipmv = []; Pprev = None
    for f in range(len(fr["kind"])):
        Pf = fr["Psol"][f]; k = fr["tk"][f]
        v = Pf[TIP] - Pf[ROOT]; rad.append(float(np.linalg.norm(v)) / Lchain)
        tgt = rec["tl"][k][2]; w = tgt - Pf[ROOT]
        ang.append(math.degrees(math.acos(float(np.clip((v @ w) / (np.linalg.norm(v) * np.linalg.norm(w) + 1e-12), -1, 1)))) if fr["kind"][f] == "step" else float("nan"))
    ang = np.array(ang); rad = np.array(rad)
    # frames in which the mouse (target of that frame) is beyond the reach
    beyond = [f for f in range(len(fr["kind"])) if fr["kind"][f] == "step" and np.linalg.norm(rec["tl"][fr["tk"][f]][2] - fr["Psol"][f][ROOT]) > Lchain * 1.0005 and (not pins or True)]
    sm = tl.summarize(rec, [p[0] for p in pins])
    b, tw, rv = tl.bend_twist()
    row = dict(case=lab, pins=[tl.jn(p[0]) + ":" + p[1] for p in pins], angle_deg=angle_deg, r0=r0, r1=r1, jump=jump, radius_max=round(float(rad.max()), 5), radius_final=round(float(rad[-1]), 5),
               frames_beyond=len(beyond), ang_err_beyond_med=round(float(np.nanmedian(ang[beyond])), 2) if beyond else None, ang_err_beyond_max=round(float(np.nanmax(ang[beyond])), 2) if beyond else None,
               tip_miss_final_mm=sm["miss_release_mm"], pops=sm["pops"], pops_in_reach=sm["pops_in_reach"], pops_out=sm["pops_out"], pop_max_mm=sm["pop_max_mm"], pop_max_deg=sm["pop_max_deg"], jump_max_mm=sm["jump_max_mm"],
               stretch_mm=sm["stretch_max_mm"], slip_mm=sm["slip_max_mm"], root_moved=sm["root_moved_mm"], bend_total_end=round(float(b.sum()), 2), bend_max_end=round(float(b.max()), 2),
               step_ms_med=sm["step_ms"]["median"], step_ms_max=sm["step_ms"]["max"], pending_frac=sm["pending_frac"], lag_ms_p95=sm["lag_ms"]["p95"], release_miss=sm["miss_release_mm"], release_ms=sm["release_ms"],
               pop_list=sm["pop_list"][:4])
    rows.append(row); print("STRETCH", json.dumps({k: v for k, v in row.items() if k != "pop_list"}), flush=True)
    return rec


root_pin = [(ROOT, "loc")]
for ang in (0.0, 0.05, 5.0, 30.0, 60.0, 90.0):
    sweep("root pinned, ray %g deg" % ang, root_pin, ang, 0.6, 1.5)
sweep("root pinned (both), ray 30", [(ROOT, "both")], 30.0, 0.6, 1.5)
sweep("root pinned, jump 0.8 -> 1.4 at 30 deg", root_pin, 30.0, 0.8, 1.4, jump=True)
sweep("root pinned, jump 0.5 -> 1.5 at 90 deg", root_pin, 90.0, 0.5, 1.5, jump=True)
sweep("nothing pinned, ray 30", [], 30.0, 0.6, 1.5)
sweep("nothing pinned, ray 0 (straight out)", [], 0.0, 0.6, 1.5)
# straight pull exactly along the axis, outward from the straight rest pose, and back: nothing should move / no pop
tl.reset(); P0 = tl.pos(); a = P0[TIP]
ev = tl.evs(tl.smooth(a, a + 0.3 * Lchain * ax0, 40), 300) + tl.evs(tl.smooth(a + 0.3 * Lchain * ax0, a, 40), 300)
rec = tl.run_drag(TIP, ev, pins=tl.pins_of(root_pin), exact=False); sm = tl.summarize(rec, [ROOT])
row = dict(case="exact on-axis out 0.3 L and back (root pinned)", tip_miss_final_mm=sm["miss_release_mm"], pops=sm["pops"], jump_max_mm=sm["jump_max_mm"], stretch_mm=sm["stretch_max_mm"], max_tip_travel_mm=round(float(np.max([np.linalg.norm(f[TIP] - a) for f in rec["frames"]["Psol"]]) / MM), 2))
rows.append(row); print("STRETCH", json.dumps(row))
# the old 'axis stall': inward on the exact axis from the straight pose (no hand noise)
tl.reset(); a = tl.pos()[TIP]
ev = tl.evs(tl.smooth(a, a - 0.3 * Lchain * ax0, 40), 400)
rec = tl.run_drag(TIP, ev, pins=tl.pins_of(root_pin), exact=False); sm = tl.summarize(rec, [ROOT])
row = dict(case="exact on-axis IN 0.3 L from straight (root pinned, no noise)", tip_miss_final_mm=sm["miss_release_mm"], pops=sm["pops"], jump_max_mm=sm["jump_max_mm"], tip_moved=sm["tip_moved_mm"])
rows.append(row); print("STRETCH", json.dumps(row))
tl.jd(tl.V + "results/stretch_%s_%s.json" % (subj, tag), dict(subject=subj, L=L, Lchain=Lchain, rows=rows, solver_kw=G["solver_kw"]))
print("DONE")
