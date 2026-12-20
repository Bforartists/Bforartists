"""K1 (an earlier work folder): prioritised (level based) solve for a dragged limb whose joint hits a stop. NEW FILE, loaded only when PUPPET_PRIORITY=1 (solve_puppet.PRIORITY).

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

RK1 (review of K1, an earlier work folder; every RK1 line says which finding it answers):
- The levels are NOT strict: hier() is exactly ONE weighted least squares (weights 1 / lam_k^2) plus the step cost |y|^2 in the metric. Pins were only 100 x the drag (finding 2), and the centre-out order lives in the
  step cost, i.e. in the ITERATIONS, not in the answer: run to convergence the whole body follows at once (finding 3, RK_MERIT tried). So the order is kept by spending a fixed number of iterations per mm of
  mouse (RK_RATE), and the hard parts are made hard around the stack: a projection back onto the pins after the steps (RK_PINFIX), the map's share rule as a level (RK_SHARE), a per call cap on the part below
  the dragged joint and a hand-over back to the limb-only pose only when it is close (finding 1), and a gate so that drags that never reach a stop run the old solver untouched (finding 6).
- C++: hier() can be replaced by one Cholesky of the normal equations  (sum_k J_k^T J_k / lam_k^2 + I) y = sum_k J_k^T e_k / lam_k^2  (the same numbers up to rounding); the pin projection is one small LDLT.
"""
import math
import numpy as np
import solve_puppet as SP
from skel_gen import log_b

# ---- L1 (an earlier work folder): the strength of the soft limits, one number, and the limb root (thigh / clavicle) as a dragged joint --------------------------------------------------------------------------------
import os as _os
def _env_strength():
    """L1 (item 3): PUPPET_SOFT_LIMITS read ONCE when this module loads (no PUPPET_TUNING needed: a window session sets it itself); default 0.5; anything that is not a number in [0, 1] = the default"""
    try: return min(max(float(_os.environ.get("PUPPET_SOFT_LIMITS", "0.5")), 0.0), 1.0)
    except ValueError: return 0.5
soft_limit_strength = _env_strength()     # L1 (item 3): 0 = the old whole-body solver (this module is never entered), 1 = the priority solver as in an earlier work folder (bit for bit), between: see level_solve (strength s scales the level spacing, the centre-out cost, the root cost, the iteration budget and the take-over distance)


def set_soft_limit_strength(x):
    """L1 (item 3): THE one entry point. x in [0, 1] (clamped), may be called at any time, also in the middle of a drag (the window: scroll wheel). Takes effect with the next solve call. Returns the value now in force."""
    global soft_limit_strength
    soft_limit_strength = min(max(float(x), 0.0), 1.0); return soft_limit_strength


def get_soft_limit_strength(): return soft_limit_strength


def enable(strength=None):
    """L1 (item 3): for a window that wants the soft limits without environment variables: switches the priority path on (solve_puppet.PRIORITY is read at every solve) and optionally sets the strength. enable() once at start, set_soft_limit_strength(x) any time"""
    SP.PRIORITY = True
    if strength is not None: set_soft_limit_strength(strength)
    return soft_limit_strength


def level_active(warm, n_mv):
    """L1 (item 3): the level solve ran for the move before in this drag (solve_puppet keeps its pose in warm['PF'] = (move number, pose))"""
    w_ = warm.get("PF"); return bool(w_ is not None and w_[0] == n_mv - 1)


def strength_on(): return soft_limit_strength > 0.0       # L1 (item 3): 0.0 = the level solve never runs: every number as in the unset case (the caller in solve_puppet.py skips it)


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


def hier_fast(levels, free, nd, iy=None, cap=None):
    """L1 (item 2): the same minimiser as hier() (sum_k |J_k y - e_k|^2 / lam_k^2 + |y|^2 on the free columns) from its normal equations: ONE dense solve of size (free columns) instead of one small solve and a rank update per level
    (about 12 levels per call). Differs from hier() by rounding only (1e-9 relative on the review's stacks, checked in the report). The identity level (posture prior) is added to the diagonal without forming it.
    C++/Eigen: Jw (rows x free) stacked, A = Jw^T Jw + D (selfadjointView rankUpdate), one LLT; this is the form the C++ port should use. Returns (y, None): the callers do not use the leftover projector."""
    idx = np.flatnonzero(free); nf = len(idx); A = np.eye(nf); b = np.zeros(nf); rows = []; rhs = []
    for J, e, lam in levels:
        if J.shape[0] == 0: continue
        w = 1.0 / lam
        if J.shape[0] == nd and J.shape[1] == nd and np.array_equal(J[:, idx], I_ND(nd)[:, idx]):
            A[np.diag_indices(nf)] += w * w; b += (w * w) * np.asarray(e, float)[idx]; continue
        rows.append(J[:, idx] * w); rhs.append(np.asarray(e, float) * w)
    if rows:
        Jw = np.vstack(rows); ew = np.concatenate(rhs); A += Jw.T @ Jw; b += Jw.T @ ew
    y = np.zeros(nd); y[idx] = np.linalg.solve(A, b); return y, None


_I_ND = {}


def I_ND(nd):
    if nd not in _I_ND: _I_ND[nd] = np.eye(nd)
    return _I_ND[nd]


# ---- RK1 (review of K1): switches and parameters of the review's changes (tuning env only with PUPPET_TUNING=1, like every K1 parameter) ----------------------------------------------------------------
RK_SHARE = T("PUPPET_RK_SHARE", "1") != "0"           # RK1 (finding 4): the map's share rule (Rigify spine1-3 bend alike) is a level right below the pins. K1 had dropped it: the spine bent unevenly, the Rigify torso controls could not take
                                                     # that pose, the fit spread it differently and the read-back press pose of the next drag was 7-12 deg past a spine stop (the "limit excess" of T02 / T06 / T07). The solver pose itself never was.
RK_LAM_SHARE = T("PUPPET_RK_LAM_SHARE", 0.0016, float)  # RK1 (finding 4): its damping: weight 1 / lam^2 = 10 x the drag level, the ratio the old inner solver has (share_w 300 against w_drag 30)
RK_PINFIX = T("PUPPET_RK_PINFIX", "1") != "0"         # RK1 (finding 2): pins are HARD: after every trial step (and once more at the end) the pose is projected back onto the pins (Gauss-Newton on the pin rows only, minimum change in the metric)
RK_LAM_FIX = T("PUPPET_RK_LAM_FIX", 1e-4, float)       # RK1 (finding 2): damping of that projection (in the scaled variables; the pin rows have singular values 0.05-0.3 there, so this is an almost exact projection that still cannot blow up)
RK_FIX_IT = T("PUPPET_RK_FIX_IT", 2, int)              # RK1 (finding 2): projection iterations after a trial step (3 at the end)
RK_MERIT = T("PUPPET_RK_MERIT", "0") == "1"           # RK1 (finding 3), TRIED, OFF: accept a step only when it lowers the WHOLE level objective (sum over levels |r_k|^2 / lam_k^2), else raise the damping of every level 4x
                                                     # (Levenberg-Marquardt on the stack). It converges, and that is the problem: at the fixed point the centre-out cost of moving a joint is gone (it is a cost per
                                                     # iteration, not a spring), so the whole body followed at once (pulls: head per-step maxima 5 better / 18 worse against OFF, first 8 steps 4 / 17), and a rejected
                                                     # call followed by a full one made a new 0 / 20 mm sawtooth. The rate budget below (RK_RATE) is the fix that keeps K1's character
RK_TRIALS = T("PUPPET_RK_TRIALS", 4, int)             # RK1 (finding 3): trials per iteration (damping x1, x4, x16, x64); none better = the pose is a minimum for this target: stop, nothing moves
RK_GAIN = T("PUPPET_RK_GAIN", 1e-7, float)            # RK1 (finding 3): an accepted step that lowers the objective by less than this fraction stops the solve (converged; a still mouse then gives a still body)
RK_RATE = T("PUPPET_RK_RATE", "1") != "0"             # RK1 (finding 3): the level solve gets PRI_ITERS iterations per RK_RATE_MM of mouse travel (a budget kept from call to call), not per call. The graceful order of K1 lives in the
                                                     # iterations themselves (the centre-out cost is a cost of MOVING a joint per iteration; at the fixed point only the levels count and the whole body follows): every extra
                                                     # call with the same mouse point (settle, polish, the tight solve, a call cut by the clock and repeated) walked the body further toward that fixed point. Their number
                                                     # changes from mouse step to mouse step, so the head moved 0 mm in one step and 20 mm in the next (the late sawtooth) and kept moving while the mouse was still.
                                                     # With the budget the body moves with the mouse and stops with it (the trailing body of the design), the same for any number of calls
RK_RATE_MM = T("PUPPET_RK_RATE_MM", 10.0, float)       # RK1 (finding 3): mouse travel (mm, 1.75 m character) that buys PRI_ITERS iterations
RK_BUD_MAX = T("PUPPET_RK_BUD_MAX", 2.0, float)        # RK1 (finding 3): the budget is capped at this many times PRI_ITERS (a fast flick is followed over the next calls, not in one)
RK_PRIOR_X = T("PUPPET_RK_PRIOR_X", 0.0, float)        # RK1 (finding 1): > 0: the posture prior's target is cut PER JOINT to this many rad (in the joint's own units) instead of cutting the whole scaled vector to PRI_E_PRIOR. K1's cut of the
                                                     # whole vector in the scaled variables let a stiff (frozen, a0 near 0) trunk joint come home at 1/1000 of a degree per iteration: when the limb could reach again the
                                                     # body stayed bent and the hand-over to the limb-only pose X jumped (plain elbow_back: 306 mm forearm flip). 0 = K1's cut
RK_EXIT_MM = T("PUPPET_RK_EXIT_MM", 1.0, float)        # RK1 (finding 1): when the limb alone can follow again the level solve keeps the drag until its pose is this close (mm, largest joint) to the limb-only pose X, then hands over
RK_CALL_MAX = T("PUPPET_RK_CALL_MAX", 2.0, float)      # RK1 (finding 5): most iterations one call may spend, in PRI_ITERS. 1 (12 per call) made 2-event calls (20 mm) short of iterations and the next calls caught up: pops 18/3 -> 11/7
                                                     # better / worse against OFF; with no cap at all a slow call merged more mouse events, got more iterations and became slower still
RK_JCAP_SUB = T("PUPPET_RK_JCAP_SUB", 0.06, float)     # RK1 (finding 1): > 0: per call cap (rad) of the joints BELOW the dragged joint (the shin and foot of a dragged knee). They hang on the weakest level; when the level solve takes over
                                                     # from the limb-only pose they swing to "hanging" in one call (Rigify thigh_out / thigh_fwd: knee +17 deg, toe 146-151 mm in one 10 mm step). 0.06 rad = 3.4 deg per call (the pop rule allows 4); 0 = PRI_JCAP for all
RK_GATE = T("PUPPET_RK_GATE", "1") != "0"             # RK1 (finding 6): the level solve only takes over when a joint of the dragged limb is in the comfort zone of a stop (a LIMIT is the reason the limb cannot follow) and the mouse is
                                                     # within the length of the limb (not a plain over-reach); once taken it stays for the rest of the drag while the trunk is needed (no switching back and forth). Ordinary drags run the old solver
RK_GATE_D = T("PUPPET_RK_GATE_D", 0.5, float)          # RK1 (finding 6): depth into the comfort zone (0 = its start, 1 = the stop) that counts as "at the limit"
RK_ENTRY_MM = T("PUPPET_RK_ENTRY_MM", 25.0, float)     # RK1 (finding 1): the level solve only takes over while the limb alone misses the mouse by less than this (mm, 1.75 m character): at the limit, not later
L1_FAST = T("PUPPET_L1_FAST", "0") == "1"            # L1 (item 2): 1 = hier_fast (normal equations); 0 = the level recursion of an earlier work folder (bit for bit)
L1_HOLD_A = T("PUPPET_L1_HOLD_A", 7.4, float)         # L1 (item 3): at strength s < 1 the damping of every body-stays-put level and of the posture prior is multiplied by exp(L1_HOLD_A * (1 - s)): weaker holds = the body gives more freely (the rubbery end). Measured: the head's movement per 10 mm of mouse grows with the logarithm of this factor (1 at s = 1 ... about 9, the old whole-body value, at the factor 1600 = exp(7.4), s -> 0)
L1_MT_LO = T("PUPPET_L1_MT_LO", 0.1, float)            # L1 (item 3): root translation cost (in tilts) at strength 0+: sliding the body as cheap as the hips tilt (the old whole-body answer); log-interpolated up to PRI_M_T at strength 1
L1_ENTRY_POW = T("PUPPET_L1_ENTRY_POW", 1.0, float)    # L1 (item 3): the take-over distance grows as 1 / s ** L1_ENTRY_POW (1 = 25 mm / s)
L1_HAND_J = T("PUPPET_L1_HAND_J", 0.03, float)        # L1 (item 3): per call cap (rad) of every joint in the call that takes over from the old solver or follows a change of the strength (strength < 1 only): no pop when the setting moves
L1_HAND_R = T("PUPPET_L1_HAND_R", 0.01, float)        # L1 (item 3): the same for the root slide (body heights)
L1_LOOSE = T("PUPPET_L1_LOOSE", 0.0, float)            # L1 (item 3): extra iterations at strength < 1: the budget per mouse travel is multiplied by 1 + L1_LOOSE * (1 - s). 0 = same cost at every strength (default: speed is the worry, see the report)
RK_REACH = T("PUPPET_RK_REACH", 0.995, float)          # RK1 (finding 6): the mouse farther from the limb root than this fraction of the limb length = an over-reach, not a limit


L1_ROOT = _os.environ.get("PUPPET_L1_ROOT", "1") != "0"   # L1 (item 1): 0 = the thigh / clavicle drag is NOT a limb drag (an earlier work folder behaviour, for the identity proofs)


def limb_root(stg, dj):
    """L1 (item 1): the first joint of the dragged limb. stg.attach(dj) is the first joint of the limb that is NOT dj itself, so it is -1 when dj IS the first joint (the hip joint of a leg, the clavicle of an arm, pulled by its bone / skin): the level solve then
    never ran (arm_or_leg False), the old whole-body solver did, and with a foot pinned it left the pull 500 mm behind (the animator: the thigh stopped at the limit and nothing else gave). Here that joint is its own limb root. C++: the same walk up the parents."""
    a = stg.attach(dj)
    if a >= 0 or not L1_ROOT: return a
    S = stg.S
    if dj is None or dj < 0 or dj in stg.st["trunk_set"] or dj in set(j for g in stg.groups for j in g): return -1
    p = int(S.parent[dj])
    return int(dj) if (p >= 0 and (p in stg.st["trunk_set"] or p in set(j for g in stg.groups for j in g))) else -1


def hops_of(stg, dj):
    """L1 (item 1): steps along the skeleton from the part the limb hangs from (parent of the limb root); stg._hops(dj) starts at dj itself when attach(dj) is -1, which for a limb root gives the hips one hop too many"""
    if stg.attach(dj) >= 0 or limb_root(stg, dj) < 0: return stg._hops(dj)
    c = stg.__dict__.setdefault("_gd_l1", {})
    if dj not in c:
        S = stg.S; start = int(S.parent[dj]); nb = {i: [] for i in range(S.N)}
        for k in range(S.N):
            if S.parent[k] >= 0: nb[int(S.parent[k])].append(k); nb[k].append(int(S.parent[k]))
        d = np.full(S.N, -1, int); d[start] = 0; q = [start]
        while q:
            x = q.pop(0)
            for y in nb[x]:
                if d[y] < 0: d[y] = d[x] + 1; q.append(y)
        d[d < 0] = int(d.max()) + 1; c[dj] = d
    return c[dj]


def in_limb_mask(stg, dj):
    """RK1: the joints of the dragged limb (the limb root attach(dj) and everything below it), as level_solve uses them"""
    S = stg.S; att = limb_root(stg, dj); m = np.zeros(S.N, bool)   # L1 (item 1): was stg.attach(dj)
    if att >= 0: m[att] = True; m |= S.anc[:, att]
    return m


def arm_or_leg(stg, dj):
    """RK1 (finding 6): True when the dragged joint belongs to an arm (its limb root is one of the shoulders, stg.arm_roots) or a leg (its limb root hangs from the hips group). A head on a rig whose neck is
    outside the trunk groups (Rigify) also counts as a 'limb' for attach(); K1 ran there: Rigify T12 head looks down, miss at release 6.5 -> 45.6 mm"""
    a = limb_root(stg, dj)   # L1 (item 1): was stg.attach(dj)
    if a < 0: return False
    return bool(a in set(int(x) for x in stg.arm_roots) or int(stg.S.parent[a]) in set(int(x) for x in stg.groups[2]))


def gate_open(stg, inner, X, ref, dj, tgt, x_miss=0.0):
    """RK1 (finding 6): True when the limb-only solve X has a joint of the dragged limb in the comfort zone of a stop, the target is not simply out of the limb's reach, and the limb alone has only just
    started to miss (x_miss = its miss, in rig units). A late take-over, with the old solver already far behind the mouse, pulled the body after the mouse in one go (Rigify shin_back: entry 34 steps after
    the limit with a 132 mm miss, spine 21 deg / 104 mm in one 10 mm step)"""
    if not RK_GATE: return True
    if x_miss > RK_ENTRY_MM / max(soft_limit_strength, 1e-6) ** L1_ENTRY_POW * stg.height / 1750.0: return False   # L1 (item 3): the looser the setting, the later the level solve may still take over (strength 1: 25 mm as before; 0.5: 50 mm); it starts from the shown pose and its per call caps keep the hand-over smooth
    msk = in_limb_mask(stg, dj); z = stop_depth(stg.S, inner, X.rv, ref.rv, PRI_ZONE)
    if not np.any(z[msk] >= RK_GATE_D): return False
    ch = stg.chain(dj)
    if ch is not None and float(np.linalg.norm(np.asarray(tgt, float) - X.P[ch[0]])) > RK_REACH * ch[3]: return False
    return True


def level_solve(stg, inner, start, pin_pts, drag, ref, pin_rot, pin_rot_w, locks, frozen_root, soft_pins, soft_rot, a0, dj, goff, deadline, final, ref_pose, state=None, entry=False):  # L1 (item 3): entry
    """K1: the level based solve of one dragged limb (see the module text). Returns a Pose like PuppetSolver.solve.
    RK1: state = the staged solver's warm dict of this drag (the LM damping is carried from call to call in it; None = start at 1)."""
    S = stg.S; nd = inner.ndof; N_ = S.N; fk = lambda r_, v_: SP.fk_fast(S, r_, v_)
    # L1 (item 3): the strength s in [0, 1] scales the four costs that make the body give in ORDER; s = 1: the constants of an earlier work folder (x ** 1.0 == x exactly), s -> 0: all trunk joints cost the same (no centre-out), sliding costs as much as a tilt,
    # the body-stays-put levels are no longer spaced (one level), the limb joint gets no extra cost in front of its stop. A change of s between two calls only changes the next step (no state is rescaled): no pop. C++: four pow() per call.
    s_ = soft_limit_strength; g_hop = PRI_G_HOP ** s_; m_t = (L1_MT_LO * (PRI_M_T / L1_MT_LO) ** s_) if s_ < 1.0 else PRI_M_T; lam_step = PRI_LAM_STEP ** s_; zone_k = PRI_ZONE_K * s_ if s_ < 1.0 else PRI_ZONE_K; it_f = 1.0 + L1_LOOSE * (1.0 - s_)
    hm_ = math.exp(L1_HOLD_A * (1.0 - s_)) if s_ < 1.0 else 1.0
    def lam_hold(rank):   # L1 (item 3): s = 1: the formula of an earlier work folder. s < 1: the spacing between the levels shrinks to lam_step = 1.3 ** s, but the MIDDLE level keeps its damping: with the spacing alone the near levels (the hips) got a smaller damping = a stronger hold than before and the pull stopped following (Mixamo pinned arm / leg pulls: miss 0 -> 100+ mm at s = 0.5)
        if s_ >= 1.0: return PRI_LAM_HOLD * lam_step ** (rank + 1)
        c_ = 0.5 * (len(lev_hop) + 1); return hm_ * PRI_LAM_HOLD * PRI_LAM_STEP ** c_ * lam_step ** (rank + 1 - c_)
    tgt = np.asarray(drag[1], float); grab = goff is not None
    hops = hops_of(stg, dj); pos_sp = inner.pos_spring   # L1 (item 1): was stg._hops(dj)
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
    hard_p = [k for k in range(len(pj)) if ps[k] >= 1.0]; hard_o = [i for i in range(len(oj)) if osc[i] >= 1.0]   # RK1 (finding 2): the pins that are projected (a fading pin stays a weighted row: it must be able to let go)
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
    use_share = bool(RK_SHARE and inner.use_rules and inner.use_share and inner.share_groups and not any(dj in g for g in inner.share_groups))  # RK1 (finding 4): same condition as the old inner solve for a limb drag
    # ---- metric: which joints are in the dragged limb (cheap), which are trunk (faded in with a0) -------------------------------------------------------------------------------------------------------
    in_limb = in_limb_mask(stg, dj)
    trunk = np.zeros(N_, bool)
    for g in stg.groups:
        for j in g: trunk[j] = True
    base = np.ones(N_)
    for j in range(N_):
        if not in_limb[j]: base[j] = g_hop ** max(int(hops[j]), 0)   # L1 (item 3): was PRI_G_HOP
    free = np.ones(nd, bool)
    if frozen_root: free[:3] = False
    for jf in locks:
        if int(jf) in inner.jcol: c0f, kkf = inner.jcol[int(jf)]; free[c0f:c0f + kkf] = False
    L0 = 0.35 * stg.height                                  # K1: root translation is scaled so that L0 of translation counts as 1 rad
    clampd = inner.drag_clamp
    # RK1: orientation Jacobian rows precomputed per joint list (the old helper looped over every dof joint for every row block in Python at every iteration)
    anc_cols = {}
    def ang_rows(js, W):
        R = np.zeros((3 * len(js), nd))
        for i, j in enumerate(js):
            if j not in anc_cols: anc_cols[j] = [(q, inner.jcol[q][0], bool(S.is_hinge[q])) for q in S.dof_joints if j == q or S.anc[j, q]]
            for q, c0, hq in anc_cols[j]:
                if hq: R[3 * i:3 * i + 3, c0] = inner._axis_w(W, q)
                else: R[3 * i:3 * i + 3, c0:c0 + 3] = I3
        return R
    def pin_pt(P_, k): return P_[pj[k]] if pc[k] is None else P_[pj[k]] + pc[k][1] * (P_[pc[k][0]] - P_[pj[k]])
    def dpt(P_, W_): return (P_[dj] + W_[dj] @ goff) if grab else P_[dj]
    # state
    root = start.root.copy(); rv = start.rv.copy(); P, W, L = fk(root, rv); it = 0; n_as = 0; deadline_hit = False; capped = True
    tol = stg.solve_tol_final if final else stg.solve_tol
    cum = np.zeros(nd)
    s_changed_ = bool(state is not None and state.get("PF_s", s_) != s_)   # RV66 (finding C1): the strength changed since the last call of this drag
    hand_ = bool((s_ < 1.0 and entry) or s_changed_)   # L1 (item 3): this call takes over from the old solver, or the strength changed since the last call. RV66 (finding C1): a change TO 1.0 is capped too (was s_ < 1.0 for both: the step 0.95 -> 1.0 was the one uncapped change; constant 1.0 never changes, so it stays bit-identical)
    jcap = np.full(N_, min(PRI_JCAP, L1_HAND_J) if hand_ else PRI_JCAP)                            # RK1 (finding 1): per joint cap of one call
    if RK_JCAP_SUB > 0 and not grab: jcap[S.anc[:, dj]] = min(PRI_JCAP, RK_JCAP_SUB); jcap[dj] = min(PRI_JCAP, RK_JCAP_SUB)   # RK1 (finding 1): the dragged joint's own turn (it swings the part below, not the dragged point) too
    mu = float(state.get("PF_mu", 1.0)) if (state is not None and RK_MERIT) else 1.0     # RK1 (finding 3): the LM factor of the last call of this drag (deterministic, no clock)
    fix_thr = 0.02 * stg.height / 1750.0                    # RK1 (finding 2): 0.02 mm on a 1.75 m character
    fix_step = 0.3 * stg.height / 1750.0                    # RK1 (findings 2, 5): inside the iterations only a pin off by more than 0.3 mm is projected back

    def pinfix(root_, rv_, P_, W_, iy_, fr_, n_it, thr_=None):
        """RK1 (finding 2): Gauss-Newton on the hard pin rows only, minimum change in the scaled variables, active set of the stops: brings every hard pin back after a step that a clamp, a trust region or
        the weighted levels bent off it. C++: the same small LDLT as one level of hier()."""
        if not (RK_PINFIX and (hard_p or hard_o)): return root_, rv_, P_, W_
        fr2 = fr_.copy()
        for _ in range(n_it):
            ep = [pt_[k] - pin_pt(P_, k) for k in hard_p]; eo = [log_b(oW[i] @ W_[oj[i]].T) for i in hard_o]
            worst = max([float(np.linalg.norm(x)) for x in ep] + [float(np.linalg.norm(x)) * stg.height * 0.1 for x in eo], default=0.0)
            if worst < (fix_thr if thr_ is None else thr_): break
            rows = []
            if hard_p:
                need = sorted(set(pj[k] for k in hard_p) | set(pc[k][0] for k in hard_p if pc[k] is not None)); pos = {j: q for q, j in enumerate(need)}
                Ja = inner._jac(P_, W_, np.array(need, int))
                for k in hard_p:
                    Jk = Ja[3 * pos[pj[k]]:3 * pos[pj[k]] + 3]
                    if pc[k] is not None: Jk = (1.0 - pc[k][1]) * Jk + pc[k][1] * Ja[3 * pos[pc[k][0]]:3 * pos[pc[k][0]] + 3]
                    rows.append(Jk)
            if hard_o: rows.append(ang_rows([oj[i] for i in hard_o], W_))
            Jp = np.vstack(rows) * (iy_ * fr2)[None, :]; e_ = np.concatenate(ep + eo)
            y_, _ = hier([(Jp, e_, RK_LAM_FIX)], fr2, nd); d_ = y_ * iy_
            mm_ = np.abs(d_[3:]).max() if nd > 3 else 0.0
            if mm_ > 0.1: d_ = d_ * (0.1 / mm_)                # RK1: an infeasible pin set (two pins farther apart than the body allows) cannot throw the pose
            _, raw_ = inner._apply(root_, rv_, W_, d_, clamp=False); cl_ = inner._clampw(raw_)
            hit_ = [int(j) for j in inner.dj[np.abs(cl_ - raw_).max(1)[inner.dj] > 1e-9]]
            for j in hit_: c0, kk = inner.jcol[j]; fr2[c0:c0 + kk] = False      # RK1: a joint the projection pushed into a stop is frozen for the next projection step
            root_, rv_ = inner._apply(root_, rv_, W_, d_, clamp=True); P_, W_, _L = fk(root_, rv_)
        return root_, rv_, P_, W_

    n_it = PRI_ITERS; bud = None
    if RK_RATE and state is not None:                       # RK1 (finding 3): iterations by mouse travel; the first call of a level solve in this drag gets one full share
        u_ = stg.height / 1750.0; tp_ = state.get("PF_tgt")
        trav_ = RK_RATE_MM if tp_ is None else float(np.linalg.norm(tgt - tp_)) / u_
        if s_changed_: trav_ = max(trav_, RK_RATE_MM)   # RV66 (finding C1): a wheel step with the mouse still bought 0 iterations, so the new strength showed only once the mouse moved on; one step buys the iterations of 10 mm of mouse (the hand-over caps keep it gradual). Constant strength: unchanged
        bud = min(float(state.get("PF_bud", 0.0)) + PRI_ITERS * it_f * trav_ / RK_RATE_MM, RK_BUD_MAX * PRI_ITERS * it_f); lag_ = float(np.linalg.norm(tgt - dpt(start.P, start.W))) > stg.tol   # L1 (item 3): it_f = 1 unless L1_LOOSE
        n_it = min(int(bud + 1e-9), int(RK_CALL_MAX * PRI_ITERS * it_f)) if (trav_ > 0.01 or lag_) else 0   # RK1 (findings 3, 5): while the mouse is still (settle, polish, the tight solve at release) the rest of the budget is spent only if the dragged point is not on the mouse yet: the body does not wander on still frames, and the release is not left behind; RK1 (finding 5): at most RK_CALL_MAX x PRI_ITERS per call, the rest waits for the next call
    for it in range(1, n_it + 1):
        if deadline is not None and it > 1 and SP.time.perf_counter() > deadline: deadline_hit = True; capped = False; it -= 1; break
        # -- Jacobians of everything at once: pin joints, pin children, the dragged joint, the spring joints
        need = sorted(set(pj) | set(c[0] for c in pc if c is not None) | set(int(x) for x in sidx) | {dj}); pos = {j: k for k, j in enumerate(need)}
        Jall = inner._jac(P, W, np.array(need, int)); Jj = lambda j: Jall[3 * pos[j]:3 * pos[j] + 3]
        rows0 = []; err0 = []
        for k, j in enumerate(pj):
            Jr = Jj(j) if pc[k] is None else (1.0 - pc[k][1]) * Jj(j) + pc[k][1] * Jj(pc[k][0])
            rows0.append(Jr * ps[k]); err0.append((pt_[k] - pin_pt(P, k)) * ps[k])
        if oj:
            Ro = ang_rows(oj, W)
            for i, j in enumerate(oj): Ro[3 * i:3 * i + 3] *= osc[i]
            rows0.append(Ro); err0.append(np.concatenate([log_b(oW[i] @ W[j].T) * osc[i] for i, j in enumerate(oj)]))
        pt_dj = dpt(P, W)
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
        mj = np.where(in_limb, 1.0 + zone_k * np.minimum(zone, 1.5) ** 2, base * (1.0 + (phi / PRI_PHI_C) ** 4))     # K1: the dragged limb has only its stop zone (its joints swing far from the press pose by design); the body joints have the centre-out base and the comfort range  # L1 (item 3): zone_k (was PRI_ZONE_K)
        mj_t = np.where(trunk, 1.0 / (a0 / np.maximum(mj, 1e-9) + (1.0 - a0) / PRI_M_HI), mj)                  # K1: compliance linear in a0, as the staged solver does for the trunk groups
        m = np.ones(nd); m[:3] = 1.0 / (a0 / (m_t * base[0]) + (1.0 - a0) / PRI_M_HI)   # L1 (item 3): was PRI_M_T
        for j in S.dof_joints:
            c0, kk = inner.jcol[j]; m[c0:c0 + kk] = mj_t[j]
        xs = np.ones(nd); xs[:3] = L0                           # K1: root translation in units of L0 (counts like a rad)
        iy = free / np.sqrt(m) * xs                             # x = iy * y, y = the variables in which every column costs the same
        # RK1 (finding 3): every level also gets a residual function (unclipped, at any pose) so that a trial pose can be judged on the whole objective with this iteration's weights
        levels = []; rfun = []
        if rows0:
            levels.append((np.vstack(rows0) * iy[None, :], np.concatenate(err0), PRI_LAM_PIN))
            rfun.append(lambda P_, W_, rv_, r_: np.concatenate([(pt_[k] - pin_pt(P_, k)) * ps[k] for k in range(len(pj))] + [log_b(oW[i] @ W_[j].T) * osc[i] for i, j in enumerate(oj)]))
        if use_share:                                           # RK1 (finding 4): the share rule as its own level right below the pins
            inner._sg = inner.share_groups; sh_ = inner._share_rows(W, rv, ref)
            if sh_ is not None:
                levels.append((sh_[0] * iy[None, :], sh_[1], RK_LAM_SHARE))
                rfun.append(lambda P_, W_, rv_, r_: inner._share_rows(W_, rv_, ref)[1])
        levels.append((J1 * iy[None, :], e1, PRI_LAM_DRAG)); rfun.append(lambda P_, W_, rv_, r_: tgt - dpt(P_, W_))
        if dj_hold:
            Rd = ang_rows([dj], W); levels.append((Rd * iy[None, :], _clip(log_b(ref.W[dj] @ W[dj].T), PRI_E_LVL), PRI_LAM_HOLD))
            rfun.append(lambda P_, W_, rv_, r_: log_b(ref.W[dj] @ W_[dj].T))
        dP = P[dj] - ref.P[dj]
        for rank, h in enumerate(lev_hop):
            Jr_ = []; er_ = []
            sel = [k for k in range(len(sidx)) if hop_sp[k] == h]
            wq = None
            if sel:
                Js = np.vstack([Jj(int(sidx[k])) - (car[k] * Jj(dj) if car[k] else 0.0) for k in sel])
                tg = np.array([ref.P[sidx[k]] + car[k] * dP for k in sel]); es = tg - P[sidx[sel]]
                wq = np.sqrt(sw[sel] / max(float(sw.mean()), 1e-9))
                Jr_.append(Js * np.repeat(wq, 3)[:, None]); er_.append((es * wq[:, None]).reshape(-1))
            hh = [(j, Wt) for j, Wt, hp in hold if hp == h]
            if hh:
                Rh = ang_rows([j for j, _ in hh], W); Jr_.append(Rh); er_.append(np.concatenate([log_b(Wt @ W[j].T) for j, Wt in hh]))
            if Jr_:
                levels.append((np.vstack(Jr_) * iy[None, :], _clip(np.concatenate(er_), PRI_E_LVL), lam_hold(rank)))   # L1 (item 3): was PRI_LAM_HOLD * PRI_LAM_STEP ** (rank + 1)
                def rf_(P_, W_, rv_, r_, sel=sel, wq=wq, hh=hh):
                    out_ = []
                    if sel:
                        dP_ = P_[dj] - ref.P[dj]; tg_ = np.array([ref.P[sidx[k]] + car[k] * dP_ for k in sel]); out_.append(((tg_ - P_[sidx[sel]]) * wq[:, None]).reshape(-1))
                    if hh: out_.append(np.concatenate([log_b(Wt @ W_[j].T) for j, Wt in hh]))
                    return np.concatenate(out_)
                rfun.append(rf_)
        # the last level: every joint back toward the press pose; in y space the target is y = ep / iy, so a stiff joint (small iy) is brought back harder than a cheap one
        ey = np.where(iy > 0, pr_full / np.where(iy > 0, iy, 1.0), 0.0)
        if RK_PRIOR_X > 0:                                     # RK1 (finding 1): cut per joint, in rad (root: in L0), then scaled
            eyx = pr_full.copy(); eyx[:3] = _clip(eyx[:3], RK_PRIOR_X * L0)
            for j in S.dof_joints:
                c0, kk = inner.jcol[j]; eyx[c0:c0 + kk] = _clip(eyx[c0:c0 + kk], RK_PRIOR_X)
            levels.append((np.eye(nd), np.where(iy > 0, eyx / np.where(iy > 0, iy, 1.0), 0.0), PRI_LAM_PRIOR))
        else: levels.append((np.eye(nd), _clip(ey, PRI_E_PRIOR), PRI_LAM_PRIOR * hm_))   # L1 (item 3): hm_ = 1 at strength 1
        iy_safe = np.where(iy > 0, iy, 1.0)
        rfun.append(lambda P_, W_, rv_, r_: np.where(iy > 0, np.concatenate([ref.P[0] - P_[0], inner._prior_vec(W_, rv_, ref)]) / iy_safe, 0.0))
        lams = [l_ for _, _, l_ in levels]
        def merit(P_, W_, rv_, r_): return float(sum(float(np.sum(f_(P_, W_, rv_, r_) ** 2)) / (l_ * l_) for f_, l_ in zip(rfun, lams)))
        m0_ = merit(P, W, rv, root) if RK_MERIT else 0.0
        accepted = False
        for trial in range(RK_TRIALS if RK_MERIT else 1):
            # ---- solve; active set for the stops (joints that the unclamped step would push beyond a stop are frozen and the stack is solved again)
            fr = free.copy(); d = np.zeros(nd); cl_ok = None  # L1 (item 2): cl_ok
            for attempt in range(3):
                lv = [(J_ * fr[None, :], e_, l_ * mu) for (J_, e_, l_) in levels]     # RK1 (finding 3): mu scales every level alike = Levenberg-Marquardt damping of the whole stack
                y, Nn = (hier_fast if L1_FAST else hier)(lv, fr, nd); d = y * iy      # L1 (item 2): L1_FAST = one normal-equation solve instead of the level recursion (same minimiser, not the same rounding)
                mm = np.abs(d[3:]).max() if nd > 3 else 0.0
                if mm > 0.35: d = d * (0.35 / mm)
                if attempt == 2: break                                                 # L1 (item 2): the last pass never looked at its own hits (it broke out below whatever they were): the apply + clamp that only produced them is skipped, the result is the same
                _, raw = inner._apply(root, rv, W, d, clamp=False); cl = inner._clampw(raw)
                dfc = np.abs(cl - raw).max(1); hit = [int(j) for j in inner.dj[dfc[inner.dj] > 1e-9] if fr[inner.jcol[int(j)][0]]]
                if not hit: cl_ok = (d.copy(), cl); break                              # L1 (item 2): remembered for the trial step below (same d = same clamped pose)
                for j in hit: c0, kk = inner.jcol[j]; fr[c0:c0 + kk] = False
                n_as += 1
            # K1: trust region per joint: one solve call may turn a joint by at most PRI_JCAP rad in total (and slide the root PRI_RCAP body heights)
            for j in S.dof_joints:
                c0, kk = inner.jcol[j]; tot_ = cum[c0:c0 + kk] + d[c0:c0 + kk]; nn_ = float(np.linalg.norm(tot_)); cap_ = jcap[j]
                if nn_ > cap_: d[c0:c0 + kk] = tot_ * (cap_ / nn_) - cum[c0:c0 + kk]
            tot_ = cum[:3] + d[:3]; nn_ = float(np.linalg.norm(tot_))
            rcap_ = min(PRI_RCAP, L1_HAND_R) if hand_ else PRI_RCAP   # L1 (item 3)
            if nn_ > rcap_ * stg.height: d[:3] = tot_ * (rcap_ * stg.height / nn_) - cum[:3]
            if not RK_MERIT:
                # K1 (builder): merit = pins + drag, halving up to 3 times, the last halving is taken in any case
                def merit_k1(P_, W_):
                    pe = [float(np.linalg.norm(pt_[k] - pin_pt(P_, k))) * ps[k] for k in range(len(pj))] + [float(np.linalg.norm(log_b(oW[i] @ W_[j].T))) * osc[i] for i, j in enumerate(oj)]
                    return PRI_MERIT_W * max(pe, default=0.0) + float(np.linalg.norm(tgt - dpt(P_, W_)))
                mk0 = merit_k1(P, W); sc_ = 1.0
                for bt in range(PRI_BACKTRACK + 1):
                    if bt == 0 and cl_ok is not None and inner.soft and (inner._stop_b or inner._stop_h) and np.array_equal(cl_ok[0], d): root2, rv2 = root + d[:3], cl_ok[1]   # L1 (item 2): the trust region left d alone: the clamped pose of the active set pass is the trial pose (the same numbers _apply(clamp=True) would compute again)
                    else: root2, rv2 = inner._apply(root, rv, W, d * sc_, clamp=True)
                    P2, W2, L2 = fk(root2, rv2)
                    if merit_k1(P2, W2) <= mk0 + 1e-9 or bt == PRI_BACKTRACK: break
                    sc_ *= 0.5
                root2, rv2, P2, W2 = pinfix(root2, rv2, P2, W2, iy, fr, RK_FIX_IT, fix_step)   # RK1 (finding 2): only when a pin is off by more than 0.3 mm (cost); the pose handed out is fixed to 0.02 mm below
                root, rv, P, W = root2, rv2, P2, W2; d = d * sc_; cum = cum + d; accepted = True
                break
            root2, rv2 = inner._apply(root, rv, W, d, clamp=True); P2, W2, L2 = fk(root2, rv2)
            root2, rv2, P2, W2 = pinfix(root2, rv2, P2, W2, iy, fr, RK_FIX_IT)
            m1_ = merit(P2, W2, rv2, root2)
            if m1_ < m0_:
                cum = cum + np.concatenate([root2 - root, d[3:]]); root, rv, P, W = root2, rv2, P2, W2; accepted = True; mu = max(1.0, mu * 0.5)   # RK1 (finding 3): success: less damping next time, never below the builder's
                break
            mu = mu * 4.0                                          # RK1 (finding 3): worse: more damping (a shorter step, more of a gradient step) and again
        if DBG: print('K1it', it, 'a0 %.2f' % a0, 'e1 %.4f' % n1, 'mu %.1f' % mu, 'acc', accepted, flush=True)
        if not accepted: capped = False; break                     # RK1 (finding 3): no trial lowers the objective: this pose is the answer (a still mouse = a still body)
        if RK_MERIT and (m0_ - m1_) < RK_GAIN * max(m0_, 1e-12) and it > 1: capped = False; break
        if np.abs(d).max() < tol and it > 1: capped = False; break
    if n_it == 0: it = 0; capped = False
    if state is not None: state["PF_s"] = s_     # L1 (item 3): the strength of this call, for the next call's 'did it change' test
    if bud is not None: state["PF_bud"] = max(bud - it, 0.0); state["PF_tgt"] = tgt.copy()     # RK1 (finding 3): what the clock or an early stop left over is spent by the next calls
    if it > 0: root, rv, P, W = pinfix(root, rv, P, W, iy, free, RK_FIX_IT + 1)   # RK1 (finding 2): the pose handed out holds every hard pin
    L = fk(root, rv)[2]
    if state is not None and RK_MERIT: state["PF_mu"] = min(mu, 1e3)
    out = start.copy(); out.root = root; out.rv = rv; out.P, out.W, out.L = P, W, L; out.iters = it
    if DBG: print('K1end iters', it, 'deadline', deadline_hit, 'final', final, flush=True)
    e_fin = float(np.linalg.norm(tgt - dpt(P, W)))
    out.info = {"capped": capped, "rejected": 0, "active_set_passes": n_as, "cost": e_fin * e_fin, "lam": 0.0, "deadline_hit": deadline_hit}
    return out
