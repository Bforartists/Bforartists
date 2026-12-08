"""Unreachable targets. The knee drag at 0.5 and a hand drag far beyond reach, 200 mouse moves out. Largest step of the skeleton
between two moves, where it happens, target miss. Candidate rules: (o) the default; (r0) pelvis position free (root_w 0);
(r03) pelvis position soft (root_w 0.3); (pc) target clamped, before the solve, onto the dragged joint's reach sphere around its chain
root as it was at press (done here, outside the frozen code)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
R = rvc.rig(); S = R.S; H = R.height; res = {}


def chain_root_len(j):
    """the dragged joint's chain root (2 joints up) and the reach (sum of the two segment lengths), or 1 segment for a mid joint"""
    p = S.parent[j]; pp_ = S.parent[p]
    for lm in R.limbs.values():
        js = [S.idx[n] for n in lm["joints"][:3]]
        if j == js[2]: return js[0], S.rest_len[(js[0], js[1])] + S.rest_len[(js[1], js[2])]
        if j == js[1]: return js[0], S.rest_len[(js[0], js[1])]
    return None, None


def run(sc, variant, start):
    over = {}
    if variant == "r0": over = dict(root_w=0.0)
    if variant == "r03": over = dict(root_w=0.3)
    slv = R.make_solver(**{}) if not over else pp.PuppetSolver(R.S, preset="press_e", **{**dict(w_pin=3000.0, w_drag=30.0, orient_w=3000.0, mu=0.003, max_iter=15, drag_clamp=0.10 * R.scale,
                                                                                               orient_joints=[S.idx[j] for j in R.map["pins"]["orient"]],
                                                                                               hold_joints=[S.idx[j] for j in R.map["solver"]["hold_orientation"]], hold_w=300.0,
                                                                                               share_groups=[[S.idx[j] for j in g] for g in R.map["solver"]["share_groups"]], share_w=300.0), **over})
    j = sc["drag_joint"]; sess = pp.DragSession(R, slv, "fk", pinned=sc["pinned"]).press(start.copy(), j)
    cr, L = chain_root_len(j); c0 = start.P[cr].copy() if cr is not None else None
    prev = start.P.copy(); steps = []; miss = []; reach_frac = []
    for t in sc["targets"]:
        tt = t
        if variant == "pc" and cr is not None:
            v = t - c0; n = np.linalg.norm(v)
            if n > 0.999 * L: tt = c0 + v * (0.999 * L / n)
        p = sess.move(tt)
        steps.append(float(np.linalg.norm(p.P - prev, axis=1).max() * 1e3)); prev = p.P.copy()
        miss.append(float(np.linalg.norm(p.P[j] - t) * 1e3))
        reach_frac.append(float(np.linalg.norm(t - c0) / L) if cr is not None else 0.0)
    st = np.array(steps); k = int(st.argmax())
    pins = max(float(np.linalg.norm(p.P[a] - b) * 1e3) for a, b in sess.pins)
    return dict(step_median=float(np.median(st)), step_max=float(st.max()), at_move=k, target_over_reach_at_jump=reach_frac[k], miss_end=miss[-1], pins_mm=pins,
                pelvis_moved_mm=float(np.linalg.norm(p.P[0] - start.P[0]) * 1e3))


cases = [("knee 0.5", R.scenario("knee", 0.5, steps=200)), ("knee 1.0", R.scenario("knee", 1.0, steps=200)),
         ("hand forward 0.5 H", dict(R.scenario("reach", 1.0, steps=200), targets=None))]
hj = S.idx["hand_R"]; P0 = R.rest_pose().P
t = np.linspace(0, 1, 200); cases[2][1]["targets"] = P0[hj] + (t * t * (3 - 2 * t))[:, None] * (R.fwd * 0.5 * H)[None, :]
cases[2][1]["drag_joint"] = hj
for lab, sc in cases:
    for v in ("o", "r0", "r03", "pc"):
        r = run(sc, v, R.rest_pose()); res["%s|%s" % (lab, v)] = r
        print("REACH %-18s %-3s step median %.2f max %.1f mm (move %d, target at %.2f of reach) | miss at end %.1f mm | pins %.3f mm | pelvis moved %.0f mm" % (
            lab, v, r["step_median"], r["step_max"], r["at_move"], r["target_over_reach_at_jump"], r["miss_end"], r["pins_mm"], r["pelvis_moved_mm"]), flush=True)
rvc.dump("reach.json", res)
