"""captures for pictures: (1) bend sheets: the same tip target with the default map, the share group (tentacle), the stage split (tail try), the stiffness table (tail try);
(2) the 'what went wrong' sheet: C1 pulled out at 90 deg (stops short), SN root dragged with the head pinned: the same mouse point reached by two routes (shapes 1 m apart), T12 both ends pinned and taut.
usage: -- <subject> pics|wrong"""
import sys, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; mode = A[1]
G0 = tl.init(subj); S = G0["S"]
body = [S.names[i] for i in range(S.N) if not S.is_end[i]]; ROOTN = S.names[0]
TIPN = "jaw_up" if subj == "SN" else (S.names[G0["tips"][-1]])
chain = ["s%02d" % k for k in range(1, 17)] if subj == "SN" else body
n = len(chain); third = max(1, n // 3)
stages_tail = dict(trunk=body, g2=chain[2 * third:] + (["head", "jaw_up", "jaw_low"] if subj == "SN" else []), g3=chain[third:2 * third], g4=chain[:third])
share_all = [chain[1:]] if subj == "SN" else [[j for j in body if j != ROOTN]]
ramp_tail = {j: float(8.0 - 7.0 * i / max(1, len(body) - 1)) for i, j in enumerate(body)}
CAPS = {}


def run_variant(key, v, r, th, pins=True):
    tl.init(subj, map_extra=v.get("map_extra"), solver_kw=v.get("solver_kw")); G = tl.G; S_ = G["S"]; MM = G["MM"]
    tipj = S_.idx[TIPN]; tl.reset(); P = tl.pos(); ax0 = tl.unit(P[tipj] - P[0]); Z = np.array([0, 0, 1.0])
    up = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0]); L = float(np.linalg.norm(P[tipj] - P[0]))
    X0 = tl.mesh_world(); P0 = P.copy(); a = P[tipj]; tgt = P[0] + r * L * (math.cos(math.radians(th)) * ax0 + math.sin(math.radians(th)) * up)
    rec = tl.run_drag(tipj, tl.evs(tl.smooth(a, tgt, 60), 400), pins=tl.pins_of([(0, "loc")]), exact=False)
    CAPS[key] = dict(X0=X0, X1=tl.mesh_world(), P1=tl.pos() / MM / 1000.0, target=tgt / MM / 1000.0, pins=np.array([P0[0]]) / MM / 1000.0)
    b, tw, rv = tl.bend_twist(); print("CAP", key, "miss", round(rec["miss_release_mm"], 1), "bend", np.round(b[[S_.idx[j] for j in chain]], 0).tolist(), flush=True)


if mode == "pics":
    for r, th in ((0.7, 60), (0.5, 90)):
        run_variant("default_%g_%d" % (r, th), {}, r, th)
        run_variant("share_%g_%d" % (r, th), dict(map_extra=dict(solver=dict(share_groups=share_all, share_w=300.0))), r, th)
        run_variant("stages_%g_%d" % (r, th), dict(map_extra=dict(solver=dict(stages=stages_tail))), r, th)
        run_variant("stiff_%g_%d" % (r, th), dict(map_extra=dict(solver=dict(stiffness=ramp_tail)), solver_kw=dict(stiff=True)), r, th)
elif mode == "wrong":
    G = tl.G; MM = G["MM"]; S_ = G["S"]; tl.init(subj); G = tl.G
    body_i = [i for i in range(S_.N) if not S_.is_end[i]]; tipj = S_.idx[TIPN]; tl.reset(); P = tl.pos(); ax0 = tl.unit(P[tipj] - P[0]); Z = np.array([0, 0, 1.0])
    up = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0]); side = np.cross(ax0, up)
    Lc = float(sum(G["SEG0"][i] for i in range(S_.N) if i != 0 and (i == tipj or S_.anc[tipj, i])))
    if subj == "C1":
        tl.reset(); X0 = tl.mesh_world(); P0 = tl.pos().copy(); tgt = P0[0] + 1.5 * Lc * up
        rec = tl.run_drag(tipj, tl.evs(tl.smooth(P0[tipj], P0[0] + 0.6 * Lc * up, 40), 200) + tl.evs(tl.smooth(P0[0] + 0.6 * Lc * up, tgt, 60), 500), pins=tl.pins_of([(0, "loc")]), exact=False)
        CAPS["C1_pull_90"] = dict(X0=X0, X1=tl.mesh_world(), P1=tl.pos() / MM / 1000.0, target=tgt / MM / 1000.0, pins=np.array([P0[0]]) / MM / 1000.0)
        print("CAP C1 reach r=%.3f L" % (np.linalg.norm(tl.pos()[tipj] - tl.pos()[0]) / Lc))
    if subj == "SN":
        # same mouse point B for the root (tail) with the head pinned: straight drag vs drag via C and back
        mid = S_.idx["s09"]
        # from the straight pose (as in t_revisit): the root is dragged toward the pinned head: the chain must buckle, up or sideways
        tl.reset()
        Pc = tl.pos().copy(); X0 = tl.mesh_world(); a = Pc[0]; Bp = a + (0.30 * ax0 + 0.1 * up) * Lc; Cp = Bp + 0.12 * side * Lc
        tl.run_drag(0, tl.evs(tl.smooth(a, Bp, 30), 400), pins=tl.pins_of([(tipj, "loc")]), exact=False)
        CAPS["SN_root_B_straight"] = dict(X0=X0, X1=tl.mesh_world(), P1=tl.pos() / MM / 1000.0, target=Bp / MM / 1000.0, pins=np.array([Pc[tipj]]) / MM / 1000.0); P_one = tl.pos().copy()
        # redo from the same curled pose: via C and back to B
        tl.reset()
        ev = tl.evs(tl.smooth(a, Bp, 30), 0) + [("pause", 400)] + tl.evs(tl.smooth(Bp, Cp, 20), 0) + tl.evs(tl.smooth(Cp, Bp, 20), 0) + [("pause", 400)]
        tl.run_drag(0, ev, pins=tl.pins_of([(tipj, "loc")]), exact=False)
        CAPS["SN_root_B_detour"] = dict(X0=X0, X1=tl.mesh_world(), P1=tl.pos() / MM / 1000.0, target=Bp / MM / 1000.0, pins=np.array([Pc[tipj]]) / MM / 1000.0)
        print("CAP SN differ mm", tl.jmm(tl.pos(), P_one))
    if subj == "T12":
        tl.reset(); X0 = tl.mesh_world(); P0 = tl.pos().copy(); mj = S_.idx["t07"]; tgt = P0[mj] + 0.2 * Lc * side
        tl.run_drag(mj, tl.evs(tl.smooth(P0[mj], tgt, 40), 500), pins=tl.pins_of([(0, "loc"), (tipj, "loc")]), exact=False)
        CAPS["T12_taut_mid"] = dict(X0=X0, X1=tl.mesh_world(), P1=tl.pos() / MM / 1000.0, target=tgt / MM / 1000.0, pins=np.array([P0[0], P0[tipj]]) / MM / 1000.0)
        print("CAP T12 taut mid moved mm", np.linalg.norm(tl.pos()[mj] - P0[mj]) / MM)
tl.save_caps(tl.V + "results/caps_%s_%s.npz" % (subj, mode), CAPS); print("DONE")
