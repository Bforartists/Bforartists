"""K1 (priority_limits): prioritised (level based) solve for a dragged limb whose joint hits a stop. NEW FILE, loaded only when PUPPET_PRIORITY=1 (solve_puppet.PRIORITY).

WHY (the animator, verbatim): "pulling the thigh to a limit ... pushes the whole torso, arms, head, everything, instead of gradually push hip out ..., then the spine, then the chest, then the arms".
The review (REVIEW.md item 2) showed that in the weighted sum of PuppetStaged / PuppetSolver the cheapest answer past a limit is sliding the whole body (pelvis orientation hold 300, room spring on the hip joint) and that
seven re-weightings of that sum could not change it. Here the problem is not one sum: it is a STACK OF LEVELS solved by null space projection (every level only uses what the levels above leave free):

    level 0   hard: position pins, orientation pins (LOCKs are frozen columns, joint stops are the active set)          (rows, strict)
    level 1   the drag target                                                                                           (3 rows, strict below level 0)
    level 2   orientation of the dragged joint (the foot keeps its turn while the ankle is dragged)
    level 3.. body stays put (position springs of the free parts, orientation hold of the pelvis), ONE LEVEL PER HOP along the skeleton counted from the part the dragged limb hangs from,
              the FAR hops first: head / hands hold best, chest next, spine, the hips give first. This is the order the animator asked for, it is not scheduled, it is the priority.
    last      posture prior (every joint back to the press pose), a damped least squares with the variable metric below

Variable metric M (the cost of using a joint, diagonal, state dependent): trunk joints cost more the farther they are along the skeleton (centre-out stiffness), the root translation costs M_T times a tilt of the nearest
trunk joint (tilt the hips, then bend the spine, before sliding), every joint costs more as it leaves its comfortable range (comfort zone of its deviation from the press pose) and every joint of the dragged limb costs
more in the last part of its range in front of a stop (smooth barrier: it slows down before the stop and the next joint up the chain takes over early and gradually). The trunk metric is faded in with the activation
a0 of the staged solver (a0 = ramp of the limb-only miss: 0 inside the reach of the limb = the limb-only solution stays as it is).

C++/Eigen port: everything is dense with fixed sizes per rig (nd <= ~160 columns, <= ~10 levels of <= 30 rows): the recursion below is  x += A^T (A A^T + lam^2 I)^-1 (e - J x),  N -= A^T (A A^T + lam^2 I)^-1 A  with
A = J N  (Eigen::LDLT of a small symmetric matrix per level), fixed iteration budget (PRI_ITERS), no Python-only tricks. fk / Jacobian / apply are the existing PuppetSolver methods (_jac, _apply, _clampw).
"""
import math
import numpy as np
import solve_puppet as SP
from skel_gen import log_b

I3 = np.eye(3)
T = SP._tune
PRI_ITERS = T("PUPPET_PRI_ITERS", 12, int)            # K1: fixed iteration budget of one solve
PRI_G_HOP = T("PUPPET_PRI_G_HOP", 2.5, float)         # K1: metric growth per hop along the skeleton (centre-out stiffness)
PRI_M_T = T("PUPPET_PRI_M_T", 40.0, float)            # K1: cost of the root translation, in tilts: sliding the body by 0.35 body heights costs as much as turning the hips 1 rad times this
PRI_PHI_C = T("PUPPET_PRI_PHI_C", 0.45, float)        # K1: comfortable deviation of a trunk joint from the press pose (rad); beyond it the cost of using it rises with the 4th power
PRI_ZONE = T("PUPPET_PRI_ZONE", 0.30, float)          # K1: comfort zone of the dragged limb: the last fraction of every range in front of a stop
PRI_ZONE_K = T("PUPPET_PRI_ZONE_K", 30.0, float)      # K1: how much a limb joint costs at the stop itself (times its normal cost), growing with the square of the depth into the zone
PRI_LAM_PIN = T("PUPPET_PRI_LAM_PIN", 0.0005, float)   # K1: damping of the pin level (weight 1 / lam^2: 100 x the drag level)
PRI_LAM_DRAG = T("PUPPET_PRI_LAM_DRAG", 0.005, float)  # K1: damping of the drag level
PRI_LAM_HOLD = T("PUPPET_PRI_LAM_HOLD", 0.03, float)  # K1: damping of the body-stays-put levels (a larger value = a softer hand over between levels)
import os
DBG = os.environ.get('PUPPET_PRI_DEBUG') == '1'
PRI_E_LVL = T("PUPPET_PRI_E_LVL", 0.15, float)       # K1: trust region: the error a body-stays-put level tries to remove in one iteration is cut to this length (damped projectors leak a little of every later level into the earlier ones: a small target leaks little)
PRI_E_PRIOR = T("PUPPET_PRI_E_PRIOR", 0.4, float)    # K1: the same for the posture prior level (in the scaled variables)
PRI_LAM_STEP = T("PUPPET_PRI_LAM_STEP", 1.3, float)    # K1: damping of the body-stays-put levels grows by this factor from level to level (far hops first): the weight of a level against the next one is its square, 2.6 x by default
PRI_LAM_PRIOR = T("PUPPET_PRI_LAM_PRIOR", 1.5, float) # K1: damping of the last level (posture prior)
PRI_MERIT_W = T("PUPPET_PRI_MERIT_W", 1000.0, float)  # K1: weight of the pin miss against the drag miss in the step acceptance test
PRI_BACKTRACK = T("PUPPET_PRI_BACKTRACK", 3, int)     # K1: how often a step that worsens the merit is halved
PRI_E_DRAG = T("PUPPET_PRI_E_DRAG", 0.0, float)       # K1: if > 0: the drag error of one iteration is cut to this length (0 = the solver's drag_clamp)
PRI_JCAP = T("PUPPET_PRI_JCAP", 0.3, float)           # K1: most a joint may turn in one solve call (rad, total over the iterations)
PRI_RCAP = T("PUPPET_PRI_RCAP", 0.25, float)          # K1: most the root may slide in one solve call (body heights)
PRI_MIN_GAIN = T("PUPPET_PRI_MIN_GAIN", -1.0, float)  # K1: smallest gain of the merit (length) that makes another iteration worth it (tried 2e-4 .. 3e-3 as a stop for unreachable targets: no better, worse pull scores; -1 = never stops early)
PRI_M_HI = 1e6                                        # K1: cost of a joint that must not move (the trunk while the limb alone is enough)


def stop_depth(S, inner, rv, ref_rv, zone):
    """K1: per joint, depth (0 outside the zone, 1 at the stop, > 1 pushed into it) into the comfort zone of the nearest stop. The zone is the last fraction `zone` of the range in front of a stop, but it never starts
    behind the press pose: a joint that is inside its zone at the press has depth 0 there and gets to 1 at the stop (otherwise the load would jump from the limb to the trunk at the first step of a drag; found in the first
    plain rig run: the whole body moved 6-10 mm in the first step that the limb alone missed by 1 mm). Ball joints: box on the rotation vector, hinges: the turn about the hinge axis; rule joints (ankle) by their box.
    C++: two clamps per joint, no branches that depend on the rig."""
    u = np.zeros(S.N)
    def depth(x, r0, lo_, hi_):
        rng = np.maximum(hi_ - lo_, 1e-6); wz = zone * rng; hi = np.maximum(hi_, r0); lo = np.minimum(lo_, r0)
        sh = np.maximum(hi_ - wz, r0); sl = np.minimum(lo_ + wz, r0)
        up = np.maximum(x - sh, 0.0) / np.maximum(hi - sh, 0.05 * rng); dn = np.maximum(sl - x, 0.0) / np.maximum(sl - lo, 0.05 * rng)
        return np.maximum(up, dn)
    b = inner.balls
    if len(b) and zone > 0: u[b] = depth(rv[b], ref_rv[b], S.lo[b], S.hi[b]).max(1)
    h = inner.hinges
    if len(h) and zone > 0:
        ax = S.hinge_axis_loc[h]; u[h] = depth(np.sum(rv[h] * ax, -1), np.sum(ref_rv[h] * ax, -1), S.hlo[h], S.hhi[h])
    return u


def _clip(e, m):
    n = float(np.linalg.norm(e)); return e if n <= m else e * (m / n)


def hier(levels, free, nd, iy=None, cap=None):
    """K1: levels solved one after the other, strongest first, as RECURSIVE LEAST SQUARES: y holds the solution so far, N (symmetric, 0 <= N <= I) what the levels above left free. For a level (J, e, lam):
        G = J N J^T + lam^2 I,   y += N J^T G^-1 (e - J y),   N -= N J^T G^-1 J N
    Every direction a level controls is taken away from N in proportion sigma^2 / (sigma^2 + lam^2): with a small lam the level holds (null space projection), near a singularity (sigma < lam) it lets go smoothly.
    Exact projectors (damping applied to J N N J^T, a hard rank cut) were tried first: they leak 10 - 30 % of the weak levels into the strong ones near singularities and amplify by up to 1 / (2 lam). In this
    form the result is exactly the minimiser of sum_k |J_k y - e_k|^2 / lam_k^2 + |y|^2 (lam_k growing level by level), so the hand over between levels is as smooth as that function.
    C++: one small Cholesky / LDLT per level, N updated by a rank-m downdate (Eigen: selfadjointView<Lower>().rankUpdate)."""
    N = np.diag(free.astype(float)); y = np.zeros(nd)
    for J, e, lam in levels:
        if J.shape[0] == 0: continue
        JN = J @ N; G = JN @ J.T; G[np.diag_indices_from(G)] += lam * lam
        k = np.linalg.solve(G, np.column_stack([e - J @ y, JN]))
        y = y + JN.T @ k[:, 0]; N = N - JN.T @ k[:, 1:]
    return y, N


def level_solve(stg, inner, start, pin_pts, drag, ref, pin_rot, pin_rot_w, locks, frozen_root, soft_pins, soft_rot, a0, dj, goff, deadline, final, ref_pose):
    """K1: the level based solve of one dragged limb (see the module text). Returns a Pose like PuppetSolver.solve."""
    S = stg.S; nd = inner.ndof; N_ = S.N; fk = lambda r_, v_: SP.fk_fast(S, r_, v_)
    tgt = np.asarray(drag[1], float); grab = goff is not None
    hops = stg._hops(dj); pos_sp = inner.pos_spring
    # ---- level 0 tasks: position pins (also fading ones), orientation pins ------------------------------------------------------------------------------------------------------------------------------
    pj = [int(j) for j, p, c in pin_pts]; pt_ = [np.asarray(p, float) for j, p, c in pin_pts]; pc = [(int(c[0]), float(c[1])) if c is not None else None for j, p, c in pin_pts]; ps = [1.0] * len(pj)
    for (j_, p_, c_, s_) in (soft_pins or ()): pj.append(int(j_)); pt_.append(np.asarray(p_, float)); pc.append((int(c_[0]), float(c_[1])) if c_ is not None else None); ps.append(math.sqrt(max(float(s_), 0.0)))
    soft_s = {}
    for (j_, p_, c_, s_) in (soft_pins or ()): soft_s[int(j_)] = max(soft_s.get(int(j_), 0.0), float(s_))
    oj = []; oW = []; osc = []
    for j in (pin_rot or ()):
        if int(j) not in oj: oj.append(int(j)); oW.append((pin_rot_w or {}).get(int(j), ref.W[int(j)])); osc.append(1.0)
    for j_, (W_, s_) in (soft_rot or {}).items():
        if int(j_) not in oj: oj.append(int(j_)); oW.append(W_); osc.append(math.sqrt(max(float(s_), 0.0))); soft_s[int(j_)] = max(soft_s.get(int(j_), 0.0), float(s_))
    pinned_j = set(pj)
    # ---- the body-stays-put levels: one level per hop, far hops first -----------------------------------------------------------------------------------------------------------------------------------
    sidx = [j for j in range(N_) if pos_sp[j] > 0 and j not in pinned_j and j != dj]
    sw = np.array([pos_sp[j] * (1.0 - min(soft_s.get(j, 0.0), 1.0)) for j in sidx]); sidx = np.array(sidx, int)
    car = np.array([1.0 if (stg.carry and S.anc[j, dj]) else 0.0 for j in sidx])
    hold = []                                              # (joint, target world rotation, hop)
    if inner.use_rules:
        for j in inner.hold_joints:
            if j in oj or (j == dj and not inner.hold_when_dragged): continue
            hold.append((int(j), ref.W[int(j)], int(hops[j])))
    dj_hold = bool(inner.hold_dragged and S.kind_ball[dj] and dj not in oj and not grab)
    hop_sp = np.array([(-1 if car[k] else int(hops[j])) for k, j in enumerate(sidx)], int)       # K1: the carried springs (the shin and foot of a dragged knee) are the weakest level: they only say how the limb hangs
    lev_hop = sorted(set(int(h) for h in hop_sp) | set(h for _, _, h in hold), reverse=True)
    # ---- metric: which joints are in the dragged limb (cheap), which are trunk (faded in with a0) -------------------------------------------------------------------------------------------------------
    att = stg.attach(dj); in_limb = np.zeros(N_, bool)
    for j in range(N_):
        if att >= 0 and (j == att or S.anc[j, att]): in_limb[j] = True
    trunk = np.zeros(N_, bool)
    for g in stg.groups:
        for j in g: trunk[j] = True
    base = np.ones(N_)
    for j in range(N_):
        if not in_limb[j]: base[j] = PRI_G_HOP ** max(int(hops[j]), 0)
        free = np.ones(nd, bool)
    if frozen_root: free[:3] = False
    for jf in locks:
        if int(jf) in inner.jcol: c0f, kkf = inner.jcol[int(jf)]; free[c0f:c0f + kkf] = False
    L0 = 0.35 * stg.height                                  # K1: root translation is scaled so that L0 of translation counts as 1 rad
    clampd = inner.drag_clamp
    # state
    root = start.root.copy(); rv = start.rv.copy(); P, W, L = fk(root, rv); it = 0; n_as = 0; deadline_hit = False; capped = True
    tol = stg.solve_tol_final if final else stg.solve_tol
    cum = np.zeros(nd)
    for it in range(1, PRI_ITERS + 1):
        if deadline is not None and it > 1 and SP.time.perf_counter() > deadline: deadline_hit = True; capped = False; it -= 1; break
        # -- Jacobians of everything at once: pin joints, pin children, the dragged joint, the spring joints
        need = sorted(set(pj) | set(c[0] for c in pc if c is not None) | set(int(x) for x in sidx) | {dj}); pos = {j: k for k, j in enumerate(need)}
        Jall = inner._jac(P, W, np.array(need, int)); Jj = lambda j: Jall[3 * pos[j]:3 * pos[j] + 3]
        rows0 = []; err0 = []
        for k, j in enumerate(pj):
            Jr = Jj(j) if pc[k] is None else (1.0 - pc[k][1]) * Jj(j) + pc[k][1] * Jj(pc[k][0])
            pnow = P[j] if pc[k] is None else P[j] + pc[k][1] * (P[pc[k][0]] - P[j])
            rows0.append(Jr * ps[k]); err0.append((pt_[k] - pnow) * ps[k])
        # orientation Jacobian rows (world angular increments): ball joints identity, hinges their axis; for the joint itself and its ancestors
        def ang_rows(js):
            R = np.zeros((3 * len(js), nd))
            for q in S.dof_joints:
                c0, kk = inner.jcol[q]
                for i, j in enumerate(js):
                    if j == q or S.anc[j, q]:
                        if S.is_hinge[q]: R[3 * i:3 * i + 3, c0] = inner._axis_w(W, q)
                        else: R[3 * i:3 * i + 3, c0:c0 + 3] = I3
            return R
        if oj:
            Ro = ang_rows(oj)
            for i, j in enumerate(oj): Ro[3 * i:3 * i + 3] *= osc[i]
            rows0.append(Ro); err0.append(np.concatenate([log_b(oW[i] @ W[j].T) * osc[i] for i, j in enumerate(oj)]))
        pt_dj = (P[dj] + W[dj] @ goff) if grab else P[dj]
        e1 = tgt - pt_dj; n1 = float(np.linalg.norm(e1))
        cl_ = PRI_E_DRAG if PRI_E_DRAG > 0 else clampd
        if cl_ and n1 > cl_: e1 = e1 * (cl_ / n1)
        J1 = inner._jac(P, W, np.array([dj], int), pts=pt_dj[None, :], self_incl=[True]) if grab else Jj(dj)
        # -- prior (last level) and the metric
        pr = inner._prior_vec(W, rv, ref); pr_full = np.concatenate([ref.P[0] - P[0], pr])
        phi = np.zeros(N_)
        for j in S.dof_joints:
            c0, kk = inner.jcol[j]; phi[j] = float(np.linalg.norm(pr[c0 - 3:c0 - 3 + kk]))
        zone = stop_depth(S, inner, rv, ref.rv, PRI_ZONE)
        mj = np.where(in_limb, 1.0 + PRI_ZONE_K * np.minimum(zone, 1.5) ** 2, base * (1.0 + (phi / PRI_PHI_C) ** 4))     # K1: the dragged limb has only its stop zone (its joints swing far from the press pose by design); the body joints have the centre-out base and the comfort range
        mj_t = np.where(trunk, 1.0 / (a0 / np.maximum(mj, 1e-9) + (1.0 - a0) / PRI_M_HI), mj)                  # K1: compliance linear in a0, as the staged solver does for the trunk groups
        m = np.ones(nd); m[:3] = 1.0 / (a0 / (PRI_M_T * base[0]) + (1.0 - a0) / PRI_M_HI)
        for j in S.dof_joints:
            c0, kk = inner.jcol[j]; m[c0:c0 + kk] = mj_t[j]
        xs = np.ones(nd); xs[:3] = L0                           # K1: root translation in units of L0 (counts like a rad)
        iy = free / np.sqrt(m) * xs                             # x = iy * y, y = the variables in which every column costs the same
        levels = [(np.vstack(rows0) * iy[None, :], np.concatenate(err0), PRI_LAM_PIN)] if rows0 else []
        levels.append((J1 * iy[None, :], e1, PRI_LAM_DRAG))
        if dj_hold:
            Rd = ang_rows([dj]); levels.append((Rd * iy[None, :], _clip(log_b(ref.W[dj] @ W[dj].T), PRI_E_LVL), PRI_LAM_HOLD))
        dP = P[dj] - ref.P[dj]
        for rank, h in enumerate(lev_hop):
            Jr_ = []; er_ = []
            sel = [k for k in range(len(sidx)) if hop_sp[k] == h]
            if sel:
                Js = np.vstack([Jj(int(sidx[k])) - (car[k] * Jj(dj) if car[k] else 0.0) for k in sel])
                tg = np.array([ref.P[sidx[k]] + car[k] * dP for k in sel]); es = tg - P[sidx[sel]]
                wq = np.sqrt(sw[sel] / max(float(sw.mean()), 1e-9))
                Jr_.append(Js * np.repeat(wq, 3)[:, None]); er_.append((es * wq[:, None]).reshape(-1))
            hh = [(j, Wt) for j, Wt, hp in hold if hp == h]
            if hh:
                Rh = ang_rows([j for j, _ in hh]); Jr_.append(Rh); er_.append(np.concatenate([log_b(Wt @ W[j].T) for j, Wt in hh]))
            if Jr_: levels.append((np.vstack(Jr_) * iy[None, :], _clip(np.concatenate(er_), PRI_E_LVL), PRI_LAM_HOLD * PRI_LAM_STEP ** (rank + 1)))
        # the last level: every joint back toward the press pose; in y space the target is y = ep / iy, so a stiff joint (small iy) is brought back harder than a cheap one
        ey = np.where(iy > 0, pr_full / np.where(iy > 0, iy, 1.0), 0.0)
        levels.append((np.eye(nd), _clip(ey, PRI_E_PRIOR), PRI_LAM_PRIOR))
        # ---- solve; active set for the stops (joints that the unclamped step would push beyond a stop are frozen and the stack is solved again)
        fr = free.copy(); d = np.zeros(nd)
        for attempt in range(3):
            lv = [(J_ * fr[None, :], e_, l_) for (J_, e_, l_) in levels]
            y, Nn = hier(lv, fr, nd); d = y * iy
            if DBG and it == 1 and attempt == 0 and not os.path.exists((__import__("os").environ.get("PUPPET_WORK", ".") + '/window/v6_5/priority_limits/tmp/dump.npz')): np.savez((__import__("os").environ.get("PUPPET_WORK", ".") + '/window/v6_5/priority_limits/tmp/dump.npz'), **{('J%d' % i): J_ for i, (J_, _, _) in enumerate(lv)}, **{('e%d' % i): e_ for i, (_, e_, _) in enumerate(lv)}, lam=np.array([l_ for _, _, l_ in lv]), fr=fr, iy=iy)
            if DBG and it <= 2 and attempt == 0: print('K1lev', it, [('%.4f>%.4f' % (np.linalg.norm(e_), np.linalg.norm(e_ - J_ @ y))) for J_, e_, l_ in lv], 'ymax %.3f droot %s' % (np.abs(y).max(), np.round(d[:3], 4)), 'phi', np.round(phi[phi > 0.01], 2), flush=True)
            mm = np.abs(d[3:]).max() if nd > 3 else 0.0
            if mm > 0.35: d = d * (0.35 / mm)
            _, raw = inner._apply(root, rv, W, d, clamp=False); cl = inner._clampw(raw)
            dfc = np.abs(cl - raw).max(1); hit = [int(j) for j in inner.dj[dfc[inner.dj] > 1e-9] if fr[inner.jcol[int(j)][0]]]
            if not hit or attempt == 2: break
            for j in hit: c0, kk = inner.jcol[j]; fr[c0:c0 + kk] = False
            n_as += 1
        # K1: trust region per joint: one solve call may turn a joint by at most PRI_JCAP rad in total (and slide the root PRI_RCAP body heights): a target that suddenly asks for a flip (an arm that is nearly straight can be on either side
        # of the line to the target) is then followed over the next calls instead of in one pop. C++: the same min() on the accumulated step.
        for j in S.dof_joints:
            c0, kk = inner.jcol[j]; tot_ = cum[c0:c0 + kk] + d[c0:c0 + kk]; nn_ = float(np.linalg.norm(tot_))
            if nn_ > PRI_JCAP: d[c0:c0 + kk] = tot_ * (PRI_JCAP / nn_) - cum[c0:c0 + kk]
        tot_ = cum[:3] + d[:3]; nn_ = float(np.linalg.norm(tot_))
        if nn_ > PRI_RCAP * stg.height: d[:3] = tot_ * (PRI_RCAP * stg.height / nn_) - cum[:3]
        # K1: merit = 100 x (worst level 0 miss) + the drag miss: the step is halved (up to 3 times) while it makes the merit worse, so a long step through a curved region cannot throw a pin or the drag off
        def merit(P_, W_):
            pe = [float(np.linalg.norm(pt_[k] - (P_[j] if pc[k] is None else P_[j] + pc[k][1] * (P_[pc[k][0]] - P_[j])))) * ps[k] for k, j in enumerate(pj)] + [float(np.linalg.norm(log_b(oW[i] @ W_[j].T))) * osc[i] for i, j in enumerate(oj)]
            return PRI_MERIT_W * max(pe, default=0.0) + float(np.linalg.norm(tgt - ((P_[dj] + W_[dj] @ goff) if grab else P_[dj])))
        m0_ = merit(P, W); sc_ = 1.0
        for bt in range(PRI_BACKTRACK + 1):
            root2, rv2 = inner._apply(root, rv, W, d * sc_, clamp=True); P2, W2, L2 = fk(root2, rv2)
            if merit(P2, W2) <= m0_ + 1e-9 or bt == PRI_BACKTRACK: break
            sc_ *= 0.5
        root, rv, P, W, L = root2, rv2, P2, W2, L2; d = d * sc_; cum = cum + d
        gain_ = m0_ - merit(P, W)
        if DBG: print('K1it', it, 'a0 %.2f' % a0, 'e1 %.4f' % n1, 'drot %.3f droot %.4f' % (np.abs(d[3:]).max(), np.abs(d[:3]).max()), 'as', n_as, 'levels', [(J_.shape[0]) for J_, _, _ in levels], flush=True)
        if gain_ < PRI_MIN_GAIN and it > 1: capped = False; break        # K1: the step buys less than this (an unreachable target keeps asking for the same impossible move; every extra iteration only wanders): stop with the best pose so far
        if np.abs(d).max() < tol and it > 1: capped = False; break
    out = start.copy(); out.root = root; out.rv = rv; out.P, out.W, out.L = P, W, L; out.iters = it
    if DBG: print('K1end iters', it, 'deadline', deadline_hit, 'final', final, flush=True)
    e_fin = float(np.linalg.norm(tgt - ((P[dj] + W[dj] @ goff) if grab else P[dj])))
    out.info = {"capped": capped, "rejected": 0, "active_set_passes": n_as, "cost": e_fin * e_fin, "lam": 0.0, "deadline_hit": deadline_hit}
    return out
