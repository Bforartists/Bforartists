"""V5 copy of solve_gen.py (the v3 solver, which stays the default and stays byte for byte as it was). With no extra argument it gives the same numbers as solve_gen.
Added in V5 (every changed line marked V5): per solve call the four switches (pin_rot: world orientation held with or without a position pin; frozen / frozen_root: LOCK rotation and
LOCK stop), pins at a point along a bone, soft world position springs (pos_spring, by body mass), and PuppetStaged (preset "puppet": limbs first, trunk only for what the limb cannot reach). V5
Puppet solver v2: damped least squares (Levenberg-Marquardt) on joint rotations with an analytic Jacobian and a one-pass V5
active set for joint limits. Numerical core (the Jacobian, the rotation update, the damping rule, the active set) is the 7175
solver (solvers.M2DLS / solver2.M2DLS2 / solver_as.M2DLS2AS) written once and generalised. What is new:

  reference   : what "unchanged" means. A Reference holds the rotation vectors and world rotations of the pose at press (R1, R2) or of
                the rest pose (the v1 behaviour, kept selectable as prior="rest" / orient_ref="rest").
  orient pins : a pinned part listed in orient_joints is held at the reference orientation (press orientation by default).
  stiffness   : per joint weight of the posture prior relative to mu (heavier for pelvis and spine than for limbs).
  hold        : joints that keep the reference orientation as a soft task (the pelvis), with their own weight.
  share       : groups of joints (the spine) that share the change of bend evenly (each joint's change from the reference is pulled
                toward the mean change of the group).
  start       : "previous" (warm start from the previous move) or "press" (every move starts from the pose at press, so the result
                depends only on the cursor, not on the path).
No joint names live here. Everything comes from SkelGen and from the arguments.
"""
import math, os, time  # V51, V52
import numpy as np
from skel_gen import exp_b as _exp_b_slow, log_b, I3, skew_b, Pose  # V51


def _skew_fast(v):  # V51
    """V51: skew matrices without np.stack (the step time profile showed 87 000 stack calls per 40 moves). Same numbers as skel_gen.skew_b."""  # V51
    s = np.zeros(v.shape[:-1] + (3, 3)); x = v[..., 0]; y = v[..., 1]; z = v[..., 2]  # V51
    s[..., 0, 1] = -z; s[..., 0, 2] = y; s[..., 1, 0] = z; s[..., 1, 2] = -x; s[..., 2, 0] = -y; s[..., 2, 1] = x  # V51
    return s  # V51


def exp_b(v):  # V51
    """V51: Rodrigues in the closed form cos(t) I + a [v]x + b v v^T (a = sin t / t, b = (1 - cos t) / t^2, series below t = 1e-4). Same rotation as skel_gen.exp_b to 1e-16."""  # V51
    t2 = np.einsum('...i,...i->...', v, v); th = np.sqrt(t2); small = th < 1e-4; ths = np.where(small, 1.0, th)  # V51
    a = np.where(small, 1.0 - t2 / 6.0, np.sin(ths) / ths); b = np.where(small, 0.5 - t2 / 24.0, (1.0 - np.cos(ths)) / (ths * ths))  # V51
    R = b[..., None, None] * (v[..., :, None] * v[..., None, :]) + a[..., None, None] * _skew_fast(v)  # V51
    c = 1.0 - b * t2; R[..., 0, 0] += c; R[..., 1, 1] += c; R[..., 2, 2] += c  # V51
    return R  # V51


def _tune(name, default, cast=None):  # V52: environment overrides only for tuning runs (PUPPET_TUNING=1), so a window session never depends on the user's environment
    v = os.environ.get(name) if os.environ.get("PUPPET_TUNING") == "1" else None  # V52
    if v is None: v = default  # V52
    if v is None: return None  # V52
    return cast(v) if cast else v  # V52


DEBUG_LOG = None  # V52: set to a list to collect one dict per staged solve (shortfalls, shares, iterations, damping)
_TRACE = None  # debugging: set to a list to collect (iteration, cost before, cost after, lam, max step, gain ratio) of every step  # V51
WARM_STAGES = _tune("PUPPET_WARM_STAGES", "1") != "0"  # V51, V52
NPASS = _tune("PUPPET_NPASS", 2, int)  # V51, V52
STOP_KEEP = _tune("PUPPET_STOP_KEEP", "1") != "0"  # V52: a first step that buys less than STOP_ABS leaves the start pose untouched (still mouse: 0.0 mm change)
STOP_ABS = _tune("PUPPET_STOP_ABS", 2e-8, float)  # V52
EXPAND = _tune("PUPPET_EXPAND", 0, int)  # V53: switch, OFF (it landed plain scenario E4b hips down150 PIN_both in another minimum: miss 12.5 -> 26.9 mm, and its gain in pops was within the noise): step expansion (line search by doubling) after an accepted step whose actual gain was more than EXPAND_RHO times the model's: the model's curvature along a flat valley is too high (pin residuals bend it the other way), the plain Gauss-Newton step is then too short and the valley is walked in 10 to 20 small steps
EXPAND_RHO = _tune("PUPPET_EXPAND_RHO", 1.15, float)  # V53
EXPAND_MAX = _tune("PUPPET_EXPAND_MAX", 16.0, float)  # V53: longest multiple of the Gauss-Newton step tried
SOFT_LIMITS = _tune("PUPPET_V6_SOFT_LIMITS", "1") != "0"  # V6 (item 1): joint limits are a soft cost (no clamp, no active set); PUPPET_SOFT_LIMITS=0 gives the V5.3 hard clamp back  # L1 (item 3): the env name was PUPPET_SOFT_LIMITS, which is now the strength of the priority solver's soft limits (solve_priority.py): 0 would have switched this V6 flag off. Renamed, same default (a launcher never set it)
STOP_ROW_W = _tune("PUPPET_STOP_ROW_W", 1e4, float)  # REVIEW PATCH (mode stopsc): weight of a row that holds a ball joint component at its stop
LIMIT_MODE = _tune("PUPPET_LIMIT_MODE", "stops")  # REVIEW PATCH (item 1): with SOFT_LIMITS on, how a limit acts. "stops" = hard end stops (the V5.3 clamp and active set) whose bounds are widened to the press pose: a joint that starts inside its range stops at the range as in V5.3, a coordinate that starts outside may stay or move back but not further out; the read is exact, nothing snaps, a touch writes nothing. "hinge" = hard widened stops on hinges, the soft cost on ball joints and rules. "soft" = V6 (one sided quadratic cost, weight 30: its kink at the bound and its weakness gave 1.5 to 2.4 times the in-reach pops of V5.3). map: solver.limit_mode
LIMIT_W_HINGE = _tune("PUPPET_LIMIT_W_HINGE", 30.0, float)  # V6 (item 1): the same for the range of a hinge (elbow, knee: straight / folded) and an anatomical rule (ankle)
LIMIT_W = _tune("PUPPET_LIMIT_W", 30.0, float)  # V6 (item 1): weight (per rad^2) of the soft limit cost; map: solver.limit_w
SHARED_DRAG = _tune("PUPPET_SHARED_DRAG", "noshare")  # V6 (item 2): what a drag of a joint that is in a share group (the chest) does about the hold and the share rule that together allow only "no bend" (chest pulled 100 mm with the hips pinned moved 1.5 mm): "noshare" = the share rule is off while that joint is dragged, the dragged joint keeps its world orientation (an S curve: the lower spine bends forward, the chest back, the head follows the chest without being thrown); "nohold" = the CloudRig reviewer's patch: no orientation hold, the share rule stays (all joints bend alike, the chest tilts 40 deg, the head is thrown 400 mm); "off" = V5.3
HOLD_SKIP_SHARED = SHARED_DRAG == "nohold"  # V6 (item 2): the CloudRig review's fix (finding 4): a dragged joint of a share group keeps no world orientation hold
PIN_SCALE = {}; ROT_SCALE = {}  # RV63 (finding 11): weight multipliers by joint index for the HELPER targets of a Ctrl / Alt skin drag (the lever child's position pin, the dragged joint's moving rotation target). Empty = nothing changes. A rotation about the view axis that a hinge or a locked parent cannot make must give way to the animator's own pins, not drag the pinned hips 80 mm (v6.3 regression; both helpers had the full pin weight 3000)
HOLD_DRAGGED_W = _tune("PUPPET_HOLD_DRAGGED_W", 0.0, float)  # V6 (item 2): weight of the orientation hold of a dragged trunk (share group) joint instead of none; 0 = none
DJ_EXEMPT = _tune("PUPPET_DJ_EXEMPT", "1") != "0"  # V6 (items 2, 3): the dragged joint itself keeps the posture prior it has in the limb-only solve (V5.3 multiplied it with its group's stiffness: with a small trunk share the dragged chest joint became 1800 times stiffer than in the solve it came from, the continuation broke)
TWIST_K = _tune("PUPPET_TWIST_K", 0.05, float)  # V6 (item 3): weight of the twist (turn about the bone axis) in the posture prior of the spine joints, relative to the bend (1 = isotropic as in V5.3). A point on the chest pulled sideways is reached with a few degrees of lean (lever 0.6 m from the hips) far sooner than with a twist (lever 0.12 m); a torso twists easier than it leans
TWIST_K_NECK = _tune("PUPPET_TWIST_K_NECK", 0.15, float)  # V6 (item 3): the same for the neck and the head
GRAB_BEND_K = _tune("PUPPET_GRAB_BEND_K", 100.0, float)  # V61 (item 2): while (only on a spine with a share group) a point off the spine axis of a spine joint is pulled along its tangent (sideways pull of the chest skin), the BEND part of the posture prior of the spine joints is multiplied by this (the twist part keeps TWIST_K): the target of a straight pull lies outside the circle the point can swing on (192 mm from the axis against 120 mm), twist alone cannot reach it and lean can, so the objective itself chose lean (hips pinned: 60 deg of lean, twist 2 deg). With the bend stiff the torso twists and the point stays short of the mouse (the dot slides, the skin turns)
GRAB_TAN_LO = _tune("PUPPET_GRAB_TAN_LO", 0.70, float)  # V61 (item 2): cosine of the angle between the pull and the tangent of the swing circle where the bend stiffening starts (45 deg) ...
GRAB_TAN_HI = _tune("PUPPET_GRAB_TAN_HI", 0.90, float)  # V61 (item 2): ... and where it is complete (25 deg)
GRAB_R0 = _tune("PUPPET_GRAB_R0", 0.03, float)  # V61 (item 2): offset of the grab point from the spine axis (in body heights) below which there is no swing circle (the stiffening is faded in between GRAB_R0 and 2 x GRAB_R0)
HIPS_NOSHARE = _tune("PUPPET_HIPS_NOSHARE", "1") != "0"  # V61 (item 3): the share rule (every spine joint bends alike) is off while the hips (or a joint of the hips group) are dragged AND a spine joint is pinned (hips and hands pinned, CloudRig: the hands slipped 10 mm with the rule off): with the chest pinned the spine has to bend between the hips and the chest (an S curve, the two bends cancel at the chest), equal bends allow only "no bend": hips pulled 100 mm moved 2 mm
CHEST_HOLD_W = _tune("PUPPET_CHEST_HOLD_W", 0.0, float)  # V61 (item 4): weight of the orientation hold of a dragged share group joint (the chest); -1 = the pelvis hold weight (V6: 300: the chest keeps its orientation, so the lower spine bends one way and the chest joint back, an S curve: +17.6 / +6 / -23.6 deg; any weight from 0.003 up brings the counter bend back: 0.003 -> 11.8 deg, 0.03 -> 21.5, 300 -> 23.6). 0 = no hold: the lower spine joints bend alike, the chest joint adds nothing, the head rides in the chest frame (it travels with the tilt)
CHEST_SHARE = _tune("PUPPET_CHEST_SHARE", "1") != "0"  # V61 (item 4): the joints below a dragged share group joint keep the share rule among themselves (they bend alike) while it is dragged, only the dragged joint itself is free
LIMB_DEPTH = _tune("PUPPET_LIMB_DEPTH", "1") != "0"  # V61 (item 9): see derive_stages
CHEST_ALWAYS = _tune("PUPPET_CHEST_ALWAYS", "0") == "1"  # V61 (item 4): 1 = the chest rule (no hold, the joints below bend alike) also when the hips are not pinned (feet pinned only: Rigify / Mixamo / ARP / Rig Creator T11 chest back, side, forward: 1 more in-reach pop of 0 to 3 mm on ARP and Rig Creator, so off by default)
MID_CARRY = _tune("PUPPET_MID_CARRY", "1") != "0"  # V6 (item 4): a dragged knee / elbow keeps the springs of the joints below it, carried with it (Mixamo review finding 5)
STOP_REL = _tune("PUPPET_STOP_REL", 1e-3, float)  # V52: relative part of the stop rule (V51: 1e-5)  # V53
DCOST_TOL = _tune("PUPPET_DCOST", 1e-7, float)  # V51: a step that lowers the cost by less than this is worth under 0.06 mm at the drag weight (30 x error^2)  # V52
# RV63 (finding 1): keep GRACEFUL off. The review tried 5 more designs on 15 pulls x 2 rigs (body position released late, wider trunk ramp, far parts held by steps along the skeleton, pelvis hold eased); none was better on every pull: the pelvis orientation hold (hold_w 300, 10x the drag) leaves only the body position to give, and schedules on the limb-only miss pop when that solve changes basin (review/REVIEW.md, item 2)
ELASTIC = [0.0]   # V611 (A4): minimum share of the trunk in a limb drag, 0..1 (set by the window's puppet_body_elastic; 0 = as before)
ELASTIC_SRC = [None]   # V611 (R-S5): a callable that returns the Elastic slider value now (v611a_props sets it); ELASTIC[0] is re-read from it at every solve, so a file reload (WindowManager props back to their defaults) cannot leave a stale number here
ELASTIC_SOFT = _tune("PUPPET_ELASTIC_SOFT", 8.0, float)   # V611 (I3): how much softer the trunk stiffnesses (m_lo) get at Elastic 1: m_lo / (1 + ELASTIC_SOFT * elastic). 0 = the stiffnesses of v6.10 (then Elastic 1 moved the chest only a few mm for a 300 mm pull: the arm joints took the whole pull); the "full doll" the user asked for needs the trunk about as cheap to bend as the arm
PIN_HARD = _tune("PUPPET_PIN_HARD", 100.0, float)   # V611 (R-S3): with Elastic > 0 the trunk is free in the F problem, so the pins of the other limbs are no longer exact by construction (the frozen trunk used to hold them). Their weight is multiplied by this in the F problem, so they hold like hard constraints (about 0.1 mm); 1 = off


# V611 (R2-N5): PROVISIONAL: this curve was tuned on body_male only, with one 300 mm hand pull; the other rigs have not been used to fit it
ELASTIC_CURVE = ((0.0, 0.0), (0.2, 0.057), (0.4, 0.12), (0.6, 0.197), (0.8, 0.37), (1.0, 1.0))   # V611 (G4): slider value -> the value the solver works with. Measured on body_male (300 mm hand pull straight up) the chest travel was 2.7 mm at 0, 16 at 0.1, 26 at 0.2, 35 at 0.4, 41 at 1: the upper half of the slider did almost nothing. The knots are the inverse of that measurement for a straight line from 2.7 mm (0) to 41 mm (1), so the response is roughly even along the slider
def _elastic_shape(e):
    """V611 (G4): the solver's Elastic from the slider value (piecewise linear through ELASTIC_CURVE); 0 stays 0 and 1 stays 1 (today's strongest value)"""
    return float(np.interp(e, [k[0] for k in ELASTIC_CURVE], [k[1] for k in ELASTIC_CURVE]))
ELASTIC_SRC_FAILED = [False]   # V611 (R2-N4)
def _elastic_now():
    """V611 (R-S5): the Elastic value for this solve, read from the slider (one source of truth) with the last known value as the fallback"""
    f = ELASTIC_SRC[0]
    if f is None and not ELASTIC_SRC_FAILED[0]:   # V611 (R2-N4): a failed import is remembered (a headless run retried it on every solve)
        try: import v611a_props; f = ELASTIC_SRC[0] = v611a_props.elastic_value   # V611 (R-S5): the window's slider (not available in a headless solver run: the global stays as set)
        except ImportError: f = None; ELASTIC_SRC_FAILED[0] = True   # V611 (R2-N4): only a missing module (no bpy: a headless run) is remembered; any other error still retries
        except Exception: f = None
    if f is not None:
        try: ELASTIC[0] = min(max(float(f()), 0.0), 1.0)
        except Exception: pass
    return ELASTIC[0]
PRIORITY = (_tune("PUPPET_PRIORITY", "0") == "1") or (os.environ.get("PUPPET_SOFT_LIMITS") is not None)  # L1 (item 3): also on when the soft limit strength comes from the environment (a window session needs no PUPPET_TUNING for it); both unset = off as before. Was: _tune("PUPPET_PRIORITY", "0") == "1"  # K1 (an earlier work folder): prioritised (level based) solve of a dragged limb past its reach, see solve_priority.py. OFF = every number as before (this file is unchanged on every path when it is 0)
GRACEFUL = _tune("PUPPET_GRACEFUL", "0") == "1"  # V63 (item 2): "graceful limits": when a limb cannot follow the mouse any more (a bone stops at its limit) the body parts nearest to it give way first and the ones farther along the skeleton give way later and later; a soft zone before every ball joint stop. OFF = the V6.2 numbers, bit for bit
GRACE_HOLD = _tune("PUPPET_GRACE_HOLD", 20.0, float)  # V63 (item 2): how much stronger than normal the room spring of a part is at the start of the pull, per step along the skeleton away from the limited limb (a part 3 steps away: 1 + 3 x this); 0 = no ordering
GRACE_ON = _tune("PUPPET_GRACE_ON", 12.0, float)  # V63 (item 2): per step along the skeleton away from the limited limb: the pull (mm, for a 1.75 m character) at which that part starts to be let go
GRACE_FULL = _tune("PUPPET_GRACE_FULL", 45.0, float)  # V63 (item 2): per step along the skeleton: the extra pull (mm) over which it is let go completely
GRACE_SHARE = _tune("PUPPET_GRACE_SHARE", "1") != "0"  # V63 (item 2): the trunk groups join one after the other (by steps along the skeleton from the limited limb) instead of all at once
GRACE_ZONE = _tune("PUPPET_GRACE_ZONE", 0.15, float)  # V63 (item 2): the soft zone: the last part (0.15 = 15 percent) of every ball joint range in front of a stop, where a rising resistance starts. The stop itself stays a hard stop
GRACE_ZONE_W = _tune("PUPPET_GRACE_ZONE_W", 3.0, float)  # V63 (item 2): weight (per rad^2) of that resistance (V6 soft limits used 30 and had no hard stop behind it)


def fk_fast(S, root, rv):  # V51
    """V51: forward kinematics of skel_gen.SkelGen.fk_vec with the fast exp"""  # V51
    N = S.N; L = S.Q @ exp_b(rv) @ np.swapaxes(S.Q, 1, 2)  # V51
    P = np.zeros((N, 3)); W = np.zeros((N, 3, 3)); W[0] = L[0]; P[0] = root  # V51
    for lv in S.levels[1:]:  # V51
        pa = S.parent[lv]; Wp = W[pa]; W[lv] = Wp @ L[lv]; P[lv] = P[pa] + (Wp @ S.off[lv][..., None])[..., 0]  # V51
    return P, W, L  # V51


class Reference:
    """rv (N,3): rotation vectors of the reference pose, W (N,3,3): its world rotations, P (N,3): its joint positions"""
    def __init__(self, rv, W, P):
        self.rv = rv; self.W = W; self.P = P
    @staticmethod
    def from_pose(pose): return Reference(pose.rv.copy(), pose.W.copy(), pose.P.copy())
    @staticmethod
    def rest(S):
        P, W, L = S.fk_vec(S.P0[0], np.zeros((S.N, 3)))
        return Reference(np.zeros((S.N, 3)), W, P)


def _p(**kw):
    d = dict(prior="press", orient_ref="press", hinge_prior=True, rules=False, stiff=False, start="previous", dir_w=0.0, hold_dragged=False, share=True, swivel=False,
             root_w=0.0, ori_w=0.0, hpos_w=0.0, reach=0.0)
    d.update(kw); return d

# Presets. The letters follow the three ideas of the task: (a) every move starts from the pose at press, (b) explicit rules for redundant joints,
# (c) per joint stiffness. The others were found in the drift study: (d) bone direction prior, (e) rules extended (the dragged joint keeps its
# orientation, the pelvis keeps it also when dragged, the pelvis keeps its position unless dragged). press_e is the default.
PRESETS = {
    # v1 behaviour, for comparison: prior toward the rest pose, orientation pins at the rest orientation, no rules
    "legacy":    dict(prior="rest", orient_ref="rest", hinge_prior=False, rules=False, stiff=False, start="previous", cost_clamped=True, dir_w=0.0, hold_dragged=False, share=True, swivel=False,
                      root_w=0.0, ori_w=0.0, hpos_w=0.0, reach=0.0),
    # R1 + R2 only: prior and orientation pins toward the pose at press
    "press":     _p(),
    # (a) every move starts from the pose at press
    "press_a":   _p(start="press"),
    # (b) as asked: the pelvis keeps its press orientation unless it is the dragged part; the spine shares the change of bend evenly
    "press_b":   _p(rules=True),
    # (c) per joint stiffness (table in the map)
    "press_c":   _p(stiff=True),
    "press_bc":  _p(rules=True, stiff=True),
    "press_abc": _p(rules=True, stiff=True, start="press"),
    # (d) bone direction prior: every bone keeps its world direction (as at press) unless a task needs it to move; heavy joints are protected by the
    #     geometry (a pelvis tilt turns every bone above it), no table of weights
    "press_d":   _p(dir_w=0.1),
    # (e) rules extended: the dragged ball joint keeps its world orientation, the pelvis keeps its orientation also when dragged, the pelvis keeps its position unless dragged
    "press_e":   _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0),
    # (d) + (e)
    "press_de":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0, dir_w=0.1),
    # tried and dropped (kept selectable): limb swivel hold, world orientation prior, soft world pins on the joints the drag does not carry, reach limit
    "press_es":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0, swivel=True),
    "press_o":   _p(ori_w=0.02),
    "press_eh":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0, hpos_w=3.0),
    "press_er":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=10.0, reach=0.01),
}


class PuppetSolver:
    name = "puppet_v2"

    def __init__(self, S, preset="press_abc", w_pin=3000.0, w_drag=30.0, orient_w=3000.0, mu=0.003, lam_min=1e-2, lam_max=10.0,
                 max_iter=15, tol=1e-4, drag_clamp=0.10, orient_joints=(), stiffness=None, hold_joints=(), hold_w=300.0,
                 hold_when_dragged=False, share_groups=(), share_w=300.0, swivel_chains=(), swivel_w=100.0, reach_chains=(), pos_spring=None, **over):  # V5
        self.S = S; self.preset = preset
        self.pos_spring = None if pos_spring is None else np.asarray(pos_spring, float)       # V5: per joint weight of a soft world position spring to the press pose (0 = none)
        self.supports_locks = True                                                              # V5
        cfg = dict(cost_clamped=False); cfg.update(PRESETS[preset]); cfg.update(over)
        self.cfg = cfg
        self.prior = cfg["prior"]; self.orient_ref = cfg["orient_ref"]; self.hinge_prior = cfg["hinge_prior"]
        self.use_rules = cfg["rules"]; self.use_stiff = cfg["stiff"]; self.start = cfg["start"]; self.dir_w = cfg["dir_w"]; self.hold_dragged = cfg["hold_dragged"]; self.root_w = cfg.get("root_w", 0.0); self.ori_w = cfg.get("ori_w", 0.0); self.hpos_w = cfg.get("hpos_w", 0.0); self.reach_margin = cfg.get("reach", 0.0)
        self.hold_when_dragged = cfg.get("hold_when_dragged", hold_when_dragged)
        self.use_share = cfg["share"]; self.use_swivel = cfg["swivel"]
        self.swivel_chains = [tuple(int(j) for j in c) for c in swivel_chains]; self.swivel_w = swivel_w
        self.reach = {}          # end joint -> (root joint, max reach): a dragged limb end cannot pull the body (reach rule)
        for (r_, m_, e_) in self.swivel_chains: self.reach[e_] = (r_, S.rest_len[(int(S.parent[m_]), int(m_))] + S.rest_len[(int(S.parent[e_]), int(e_))])
        self.w_pin, self.w_drag, self.orient_w, self.mu = w_pin, w_drag, orient_w, mu
        self.lam_min, self.lam_max, self.max_iter, self.tol, self.drag_clamp = lam_min, lam_max, max_iter, tol, drag_clamp
        self.orient_joints = set(int(j) for j in orient_joints)
        self.hold_joints = [int(j) for j in hold_joints]; self.hold_w = hold_w
        self.share_groups = [[int(j) for j in g] for g in share_groups]; self.share_w = share_w
        k = np.ones(S.N)
        if stiffness is not None: k = 1.0 + (np.array(stiffness, float) - 1.0) * cfg.get("stiff_scale", 1.0)
        self.k_all = k
        # columns
        cols = [("root", 0, 3)]; c = 3
        for j in S.dof_joints:
            kk = 1 if S.is_hinge[j] else 3
            cols.append(("j", j, kk)); c += kk
        self.ndof = c
        self.jcol = {}; c = 3
        for _, j, kk in cols[1:]: self.jcol[j] = (c, kk); c += kk
        self.dj = np.array(S.dof_joints)
        sel = []
        for jj, j in enumerate(S.dof_joints):
            for a in range(1 if S.is_hinge[j] else 3): sel.append(jj * 3 + a)
        self.sel = np.array(sel)
        self.balls = np.array([j for j in S.dof_joints if not S.is_hinge[j]], int)
        self.hinges = np.array([j for j in S.dof_joints if S.is_hinge[j]], int)
        self.bcols = np.array([self.jcol[j][0] - 3 for j in self.balls], int)
        self.hcols = np.array([self.jcol[j][0] - 3 for j in self.hinges], int)
        self.bpar = S.parent[self.balls]
        self.kcol = np.ones(self.ndof - 3)         # stiffness per column (used when stiffness is on)
        for j in S.dof_joints:
            c0, kk = self.jcol[j]; self.kcol[c0 - 3:c0 - 3 + kk] = k[j]
        self.last_cost_terms = None
        self._tw_joints = []; self._bk = None; self._sg = self.share_groups  # V61 (item 2): per joint multiplier of the bend part of the prior (a grab pull along the swing tangent), set per solve
        self.soft = bool(cfg.get("soft_limits", SOFT_LIMITS)); self.limit_w = float(over.get("limit_w", LIMIT_W)); self.limit_w_hinge = float(over.get("limit_w_hinge", LIMIT_W_HINGE)); self._lim_ok = False  # V6 (item 1)
        self.twist_k = np.ones(S.N)  # V6 (item 3): per joint weight of the twist part of the posture prior (set by the staged solver for the spine joints)
        self.grace_zone = 0.0; self.grace_zone_w = GRACE_ZONE_W; self.lim_mode = str(over.get("limit_mode", LIMIT_MODE)) if self.soft else "v53"  # REVIEW PATCH (item 1): see LIMIT_MODE
        self._stop_b = self.lim_mode in ("stops", "stopsc", "stopsr"); self._stop_h = self.lim_mode in ("stops", "stopsc", "stopsr", "hinge")  # V61 (item 8): "stopsr" = the stops, but a ball joint under an anatomical rule (the ankle) is held per component; self._wref = None  # REVIEW PATCH: hard widened stops on ball boxes and rules / on hinges; _wref = the press rv the bounds are widened to

    def _clampw(self, rv):  # REVIEW PATCH (item 1)
        """the V5.3 clamp with every bound widened to the press pose (self._wref): a coordinate inside its range at press stops at the range, one outside may stay or come back, never go further out.
        Unlike S.clamp, a hinge keeps the part of its rotation that is off its axis (a hand made pose), only the turn about the axis is clamped."""
        S = self.S; rv = rv.copy(); r0 = self._wref if self._wref is not None else rv
        if self._stop_b and len(self.balls):
            b = self.balls; rv[b] = np.clip(rv[b], np.minimum(S.lo[b], r0[b]), np.maximum(S.hi[b], r0[b]))
        if self._stop_h and len(self.hinges):
            h = self.hinges; ax = S.hinge_axis_loc[h]; a = np.sum(rv[h] * ax, -1); a0 = np.sum(r0[h] * ax, -1)
            ac = np.clip(a, np.minimum(S.hlo[h], a0), np.maximum(S.hhi[h], a0)); rv[h] = rv[h] + (ac - a)[:, None] * ax
        if self._stop_b:
            for j, (A, lo, hi, act, _) in S.rules.items():
                if j not in S.dof_joints or S.is_hinge[j]: continue
                rw = S.Q[j] @ rv[j]; comp = A @ rw; c0 = A @ (S.Q[j] @ r0[j]); c2 = np.clip(comp, np.minimum(lo, c0), np.maximum(hi, c0))
                rv[j] = S.Q[j].T @ (rw + A.T @ ((c2 - comp) * act))
        rv[~S.dof_mask] = 0
        return rv

    # ---- V6 (item 1): soft joint limits --------------------------------------------------------------------------------------------------------------------------------
    def _lim_setup(self):  # V6 (item 1)
        S = self.S; self._lim_ok = True
        self._lb = self.balls; self._lb_lo = S.lo[self.balls]; self._lb_hi = S.hi[self.balls]; self._lb_par = S.parent[self.balls]; self._lb_Q = S.Q[self.balls]
        self._lb_col = np.array([self.jcol[j][0] for j in self.balls], int)
        self._lh = self.hinges; self._lh_lo = S.hlo[self.hinges]; self._lh_hi = S.hhi[self.hinges]; self._lh_ax = S.hinge_axis_loc[self.hinges]; self._lh_par = S.parent[self.hinges]
        self._lh_col = np.array([self.jcol[j][0] for j in self.hinges], int)
        lr = [j for j in S.rules if j in S.dof_joints and not S.is_hinge[j]]; self._lr = np.array(lr, int)
        self._lr_A0 = np.array([S.rules[j][0][0] for j in lr]).reshape(-1, 3); self._lr_lo = np.array([S.rules[j][1][0] for j in lr]); self._lr_hi = np.array([S.rules[j][2][0] for j in lr])
        self._lr_Q = S.Q[self._lr]; self._lr_par = S.parent[self._lr]; self._lr_col = np.array([self.jcol[j][0] for j in lr], int)

    def _lim_viol(self, rv, ref):  # V6 (item 1)
        """signed excess over the limits of every limited coordinate: ball joints (nb, 3) box on the rotation vector, hinges (nh,) the angle about the hinge axis, rule joints (nr,) the anatomical component. The bounds
        are widened to the reference pose (a coordinate that is outside its range at press may stay where it is or move back, it is only charged for going further out)."""
        if not self._lim_ok: self._lim_setup()
        S = self.S; vb = vh = vr = None
        if len(self._lb):
            x = rv[self._lb]; r = ref.rv[self._lb]; lo = np.minimum(self._lb_lo, r); hi = np.maximum(self._lb_hi, r)
            vb = np.where(x > hi, x - hi, np.where(x < lo, x - lo, 0.0))
        if len(self._lh):
            x = np.sum(rv[self._lh] * self._lh_ax, -1); r = np.sum(ref.rv[self._lh] * self._lh_ax, -1); lo = np.minimum(self._lh_lo, r); hi = np.maximum(self._lh_hi, r)
            vh = np.where(x > hi, x - hi, np.where(x < lo, x - lo, 0.0))
        if len(self._lr):
            x = np.einsum("ij,ij->i", self._lr_A0, np.einsum("iab,ib->ia", self._lr_Q, rv[self._lr])); r = np.einsum("ij,ij->i", self._lr_A0, np.einsum("iab,ib->ia", self._lr_Q, ref.rv[self._lr]))
            lo = np.minimum(self._lr_lo, r); hi = np.maximum(self._lr_hi, r); vr = np.where(x > hi, x - hi, np.where(x < lo, x - lo, 0.0))
        zb = None  # V63 (item 2): the soft zone in front of a hard ball joint stop: bounds pulled in by the fraction grace_zone of the range, widened to the reference like the stops, rising resistance only inside the zone
        if self._stop_b and self.grace_zone > 0 and len(self._lb):  # V63 (item 2)
            x = rv[self._lb]; r = ref.rv[self._lb]; wz = self.grace_zone * (self._lb_hi - self._lb_lo)
            lo = np.minimum(np.minimum(self._lb_lo + wz, self._lb_hi), r); hi = np.maximum(np.maximum(self._lb_hi - wz, self._lb_lo), r); zb = np.where(x > hi, x - hi, np.where(x < lo, x - lo, 0.0))  # V63 (item 2): lo / hi stay inside the stops
        if self._stop_b: vb = zb; vr = None  # REVIEW PATCH: these are hard stops (_clampw), no soft cost; V63 (item 2): only the soft zone in front of the ball joint stops when graceful limits are on
        if self._stop_h: vh = None  # REVIEW PATCH
        return vb, vh, vr

    def _lim_cost(self, rv, ref):  # V6 (item 1)
        vb, vh, vr = self._lim_viol(rv, ref)
        return (self.grace_zone_w if self._stop_b else self.limit_w) * (float(np.sum(vb ** 2)) if vb is not None else 0.0) + self.limit_w_hinge * sum(float(np.sum(v ** 2)) for v in (vh, vr) if v is not None)

    def _lim_rows(self, W, rv, ref):  # V6 (item 1)
        """Gauss-Newton rows of the soft limit cost: one row per coordinate that is over its limit (a one sided spring back to the limit), unweighted. None when nothing is over."""
        vb, vh, vr = self._lim_viol(rv, ref); rows = []; res = []; wts = []; nd = self.ndof
        if vb is not None and np.any(vb != 0):
            for a, k in zip(*np.nonzero(vb)):
                p = self._lb_par[a]; Wp = W[p] if p >= 0 else I3; r_ = np.zeros(nd); c0 = self._lb_col[a]; r_[c0:c0 + 3] = Wp @ self._lb_Q[a][:, k]; rows.append(r_); res.append(-vb[a, k]); wts.append(self.grace_zone_w if self._stop_b else self.limit_w)  # V63 (item 2): zone weight with hard stops
        if vh is not None and np.any(vh != 0):
            for a in np.nonzero(vh)[0]:
                r_ = np.zeros(nd); r_[self._lh_col[a]] = 1.0; rows.append(r_); res.append(-vh[a]); wts.append(self.limit_w_hinge)
        if vr is not None and np.any(vr != 0):
            for a in np.nonzero(vr)[0]:
                p = self._lr_par[a]; Wp = W[p] if p >= 0 else I3; r_ = np.zeros(nd); c0 = self._lr_col[a]; r_[c0:c0 + 3] = Wp @ self._lr_A0[a]; rows.append(r_); res.append(-vr[a]); wts.append(self.limit_w_hinge)
        if not rows: return None, None, None
        return np.array(rows), np.array(res), np.sqrt(np.array(wts))

    def settings(self):
        return dict(preset=self.preset, **self.cfg, w_pin=self.w_pin, w_drag=self.w_drag, orient_w=self.orient_w, mu=self.mu, max_iter=self.max_iter,
                    hold_w=self.hold_w, hold_when_dragged=self.hold_when_dragged, share_w=self.share_w,
                    hold_joints=[self.S.names[j] for j in self.hold_joints], share_groups=[[self.S.names[j] for j in g] for g in self.share_groups],
                    stiffness={self.S.names[j]: float(self.k_all[j]) for j in range(self.S.N) if self.k_all[j] != 1.0})

    # ---- numerical core (7175) ---------------------------------------------------------------
    def _axis_w(self, W, j):
        S = self.S; p = S.parent[j]
        Wp = W[p] if p >= 0 else I3
        return Wp @ S.Q[j] @ S.hinge_axis_loc[j]

    def _jac(self, P, W, Tj, pts=None, self_incl=None):  # V6 (grab point): pts = the world points whose Jacobian is wanted (default: the joints themselves), self_incl = per row: the rotation of the joint itself moves the point (a point attached to the bone)
        S = self.S; T = len(Tj); J = np.zeros((3 * T, self.ndof))
        for t in range(T): J[3 * t:3 * t + 3, 0:3] = I3
        dj = self.dj
        D = (P[Tj] if pts is None else pts)[:, None, :] - P[dj][None, :, :]
        Sk = -_skew_fast(D)  # V51
        mask = S.anc[Tj][:, dj]
        if self_incl is not None: mask = mask | ((np.asarray(Tj)[:, None] == dj[None, :]) & np.asarray(self_incl, bool)[:, None])  # V6 (grab point)
        par = S.parent[dj]
        Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3)
        ax = (Wp @ (S.Q[dj] @ S.hinge_axis_loc[dj][..., None]))[..., 0]
        hv = S.is_hinge[dj]
        hcol = (Sk @ ax[None, :, :, None])[..., 0]
        hfull = np.stack([hcol, np.zeros_like(hcol), np.zeros_like(hcol)], -1)
        full = np.where(hv[None, :, None, None], hfull, Sk)
        full = full * mask[:, :, None, None]
        Jm = np.transpose(full, (0, 2, 1, 3)).reshape(T * 3, len(dj) * 3)
        J[:, 3:] = Jm[:, self.sel]
        return J

    def _apply(self, root, rv, W, d, clamp=True):
        S = self.S; root = root + d[:3]; rv = rv.copy()
        dj = self.dj; hv = S.is_hinge[dj]
        c0 = np.array([self.jcol[j][0] for j in S.dof_joints])
        w = np.stack([d[c0], d[np.minimum(c0 + 1, self.ndof - 1)], d[np.minimum(c0 + 2, self.ndof - 1)]], 1)
        par = S.parent[dj]
        Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3)
        Q = S.Q[dj]
        Lj = Q @ exp_b(rv[dj]) @ np.swapaxes(Q, 1, 2)
        wl = (np.swapaxes(Wp, 1, 2) @ w[..., None])[..., 0]
        Ln = exp_b(wl) @ Lj
        new = log_b(np.swapaxes(Q, 1, 2) @ Ln @ Q)
        ax = S.hinge_axis_loc[dj]
        if self.soft and hv.any(): new[hv] = log_b(exp_b(d[c0][hv][:, None] * ax[hv]) @ exp_b(rv[dj][hv]))  # V6 (item 1): a hinge keeps the part of its rotation that is out of the hinge plane (a pose made by hand): the turn about the hinge axis is composed with it, as the Jacobian assumes
        else: new[hv] = rv[dj][hv] + d[c0][hv][:, None] * ax[hv]
        rv[dj] = new
        if clamp and self.soft and (self._stop_b or self._stop_h): return root, self._clampw(rv)  # REVIEW PATCH (item 1): hard stops widened to the press pose
        return root, (S.clamp(rv) if (clamp and not self.soft) else rv)  # V6 (item 1): soft limits: no clamp

    # ---- posture prior toward the reference (R2) ----------------------------------------------
    def _prior_vec(self, W, rv, ref):
        S = self.S; out = np.zeros(self.ndof - 3); b = self.balls
        if len(b):
            r = log_b(exp_b(ref.rv[b]) @ np.swapaxes(exp_b(rv[b]), 1, 2))
            Wp = np.where((self.bpar >= 0)[:, None, None], W[np.maximum(self.bpar, 0)], I3)
            v = (Wp @ (S.Q[b] @ r[..., None]))[..., 0]
            for k in range(3): out[self.bcols + k] = v[:, k]
        if self.hinge_prior and len(self.hinges):
            h = self.hinges; ax = S.hinge_axis_loc[h]
            out[self.hcols] = np.sum(ref.rv[h] * ax, -1) - np.sum(rv[h] * ax, -1)
        return out

    def _prior_cost(self, rv, ref, ks=None):  # V52 (ks: per joint multiplier of the continuation)
        S = self.S; c = 0.0; kk = self.k_all if self.use_stiff else np.ones(S.N)
        if ks is not None: kk = kk * ks  # V52
        b = self.balls
        if len(b):
            d = log_b(np.swapaxes(exp_b(ref.rv[b]), 1, 2) @ exp_b(rv[b]))
            tk_ = self.twist_k[b]; bk_ = 1.0 if self._bk is None else self._bk[b]; c += float(np.sum(kk[b] * (bk_ * d[:, 0] ** 2 + tk_ * d[:, 1] ** 2 + bk_ * d[:, 2] ** 2)))  # V61 (item 2): bk_ = the bend stiffening of a grab pull  # V6 (item 3): the twist (bone axis y) part weighs twist_k
        if len(self.hinges):
            h = self.hinges; c += float(np.sum(kk[h] * np.sum((rv[h] - ref.rv[h]) ** 2, -1)))
        return self.mu * c

    # ---- share rule ---------------------------------------------------------------------------
    def _share_rows(self, W, rv, ref):
        """rows and residual of the share rule: the change from the reference (in rest aligned axes) of every joint of a group is
        pulled toward the group mean. returns (J (3k_total, ndof), e (3k_total)) or None"""
        S = self.S; Js = []; es = []
        for g in self._sg:  # V61 (item 4): the groups of this solve
            k = len(g)
            s = np.stack([S.Q[j] @ (rv[j] - ref.rv[j]) for j in g])             # (k,3)
            mean = s.mean(0)
            B = np.zeros((3 * k, self.ndof))
            for a, j in enumerate(g):
                p = S.parent[j]; Wp = W[p] if p >= 0 else I3
                c0 = self.jcol[j][0]
                for bb in range(k):
                    coef = (1.0 if a == bb else 0.0) - 1.0 / k
                    jb = g[bb]; pb = S.parent[jb]; Wpb = W[pb] if pb >= 0 else I3; cb = self.jcol[jb][0]
                    B[3 * a:3 * a + 3, cb:cb + 3] += coef * Wpb.T
            Js.append(B); es.append((mean[None, :] - s).reshape(-1))
        if not Js: return None
        return np.vstack(Js), np.concatenate(es)

    def _share_cost(self, rv, ref):
        S = self.S; c = 0.0
        for g in self._sg:  # V61 (item 4)
            s = np.stack([S.Q[j] @ (rv[j] - ref.rv[j]) for j in g]); c += float(np.sum((s - s.mean(0)) ** 2))
        return self.share_w * c

    # ---- bone direction prior (d) ----------------------------------------------------------------
    def _dir_setup(self):
        S = self.S
        if getattr(self, "_dir_ok", False): return
        self._dir_j = np.arange(1, S.N); self._dir_p = S.parent[1:]
        self._dir_len = np.array([max(S.rest_len[(int(S.parent[j]), int(j))], 1e-6) for j in self._dir_j])
        self._dir_ok = True

    def _dir_rows(self, P, W, ref):
        """rows of the bone direction prior: for every bone (parent -> joint) the world vector change divided by the rest length"""
        self._dir_setup(); S = self.S; N = S.N
        Jall = self._jac(P, W, np.arange(N))
        j, p = self._dir_j, self._dir_p
        v = P[j] - P[p]; v0 = ref.P[j] - ref.P[p]
        e = ((v0 - v) / self._dir_len[:, None]).reshape(-1)
        rows = np.zeros((3 * len(j), self.ndof))
        for a in range(3):
            rows[a::3] = (Jall[3 * j + a] - Jall[3 * p + a]) / self._dir_len[:, None]
        rows[:, :3] = 0.0
        return rows, e

    def _dir_cost(self, P, ref):
        self._dir_setup(); j, p = self._dir_j, self._dir_p
        d = ((ref.P[j] - ref.P[p]) - (P[j] - P[p])) / self._dir_len[:, None]
        return self.dir_w * float(np.sum(d ** 2))

    # ---- world orientation prior (o) ---------------------------------------------------------------
    def _ori_setup(self):
        if getattr(self, "_ori_ok", False): return
        S = self.S
        self._ori_j = np.array([j for j in S.dof_joints], int)
        self._ori_mask = (S.anc | np.eye(S.N, dtype=bool))[self._ori_j][:, self.dj]        # (n, ndof_joints): joint dj[k] moves the orientation of ori_j[i]
        self._ori_ok = True

    def _ori_rows(self, W, ref):
        """rows of the world orientation prior: every dof joint keeps the world rotation it had in the reference. Turning a joint turns
        every joint below it, so heavy joints (pelvis, spine) are protected by the geometry alone."""
        self._ori_setup(); S = self.S; oj = self._ori_j; n = len(oj)
        rows = np.zeros((n, 3, self.ndof))
        par = S.parent[self.dj]; Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3)
        ax = (Wp @ (S.Q[self.dj] @ S.hinge_axis_loc[self.dj][..., None]))[..., 0]
        for kk, j in enumerate(self.dj):
            c0, k = self.jcol[j]; m = self._ori_mask[:, kk]
            if S.is_hinge[j]: rows[m, :, c0] = ax[kk]
            else:
                for a in range(3): rows[m, a, c0 + a] = 1.0
        e = log_b(ref.W[oj] @ np.swapaxes(W[oj], 1, 2)).reshape(-1)
        return rows.reshape(3 * n, self.ndof), e

    def _ori_cost(self, W, ref):
        self._ori_setup(); oj = self._ori_j
        return self.ori_w * float(np.sum(log_b(ref.W[oj] @ np.swapaxes(W[oj], 1, 2)) ** 2))

    # ---- the solve ----------------------------------------------------------------------------
    def solve(self, pose, pins, drag, ref=None, pin_rot=(), frozen=(), frozen_root=False, pin_rot_w=None, carry=False, tol=None, lam0=None, max_iter=None, prior_to=None, prior_w=None, kscale=None, root_k=0.0, frame_carry=None, deadline=None, soft_reach=0.0, reach_k=0.0, reach_chain=None, straight_chains=None, straight_k=0.0, straight_e0=0.01, stop_rel=None, dcost=None, carry_mode="rigid", arm_roots=(), soft_pins=(), soft_rot=None, bend_k=None, no_share=False, chest_free=False, spring_k=None, pin_mult=1.0):  # V5, V51, V52, V53, V61 (item 2: bend_k), V63 (item 2: spring_k), V611 (R-S3: pin_mult)
        """V53: carry_mode = "hang" and arm_roots: a free arm hangs from the carried shoulder (the shoulder rides in the chest's frame, the rest of the arm keeps its direction in the room).
        V53: soft_pins = [(joint, point, along or None, scale)] and soft_rot = {joint: (world orientation, scale)}: a pin that is being switched off fades out: its weight is the pin weight times scale and the position spring of the joint
        comes in with weight (1 - scale), so a released joint leaves its place over several solves, not in one.
        V52 extra arguments (all default to "off", the old solver's numbers do not change): kscale = (N,) multiplier of the posture prior of each joint (the trunk groups of the continuation: finite stiffness
        instead of frozen), root_k = extra weight pulling the body position to the reference (same), frame_carry = {spring joint: carrier joint}: the spring of that joint holds its place in the frame of the carrier
        (translation and rotation of the carrier since the reference), soft_reach / reach_k = fraction and weight of the soft reach limit of the dragged limb (a one sided spring that keeps its root-end distance below
        straight_chains = [(root, mid, end, length)] with straight_k / straight_e0: the posture prior of the middle joint of a limb is multiplied by 1 + straight_k / (1 + (e / e0)^2), e = 1 - |end - root| / length: the closer a limb is to straight the harder it is to
        move its middle joint (an elbow near straight moves ~ sqrt of the reach, up to 10 mm per mm), (1 - soft_reach) x the full length, never below what the reference pose has: an arm never quite straightens, so the elbow does not swing 10 mm per mm of reach), deadline = perf_counter() time after which the iteration stops with the best pose so far (info["deadline_hit"]).
        V51 extra arguments: carry = the springs of the joints below the dragged joint hold their place relative to the dragged joint (they ride with it), tol = convergence tolerance of the step (given: Nielsen
        damping, stop on a step that buys nothing; not given: the v3 rules, so press_e+ keeps its numbers), lam0 = the damping to start from, max_iter = iteration cap of this call, prior_to / prior_w = a Reference the posture prior pulls toward instead of the press pose, with this weight instead of mu (stages 2 to 4 of the staged solver).
        pose: start pose. pins [(joint, xyz)] or [(joint, xyz, (child, t))] (V5: the pinned point is joint + t * (child - joint), a point along a bone). drag (joint, xyz) or None.
        ref: Reference (the pose at press); None = taken from `pose`. V5: pin_rot = joints whose world orientation is held (PIN rotation, no position pin needed); frozen = joints whose
        rotation is not solved (LOCK rotation, and the joints a LOCK stop cuts off); frozen_root = the body position is not solved (LOCK stop reaching the root)."""  # V5
        S = self.S
        self._bk = bend_k  # V61 (item 2)
        if ref is None: ref = Reference.from_pose(pose)
        self._wref = ref.rv  # REVIEW PATCH (item 1): the stops are widened to the press pose (the reference of the drag)
        prior_ref = ref if self.prior == "press" else Reference.rest(S)
        pk = 1.0  # V51
        if prior_to is not None: prior_ref = prior_to; pk = float(prior_w) / self.mu  # V51: the polish after a blend: stay near the blend (prior weight prior_w), but hold the pins
        or_ref = ref if self.orient_ref == "press" else Reference.rest(S)
        pin_c = [(int(pn[2][0]), float(pn[2][1])) if len(pn) > 2 and pn[2] is not None else None for pn in pins]       # V5: along-bone pins
        pins = [(pn[0], np.asarray(pn[1], float)) for pn in pins]  # V5
        tasks = [(j, p, self.w_pin * pin_mult * PIN_SCALE.get(int(j), 1.0)) for j, p in pins]  # RV63 (finding 11): helper pin weight  # V611 (R-S3): pin_mult makes the pins hard while the trunk is free
        soft_s = {}; soft_pins = list(soft_pins or ())  # V53
        for (j_, p_, c_, s_) in soft_pins:  # V53: pins that are fading out (before the drag task, which must stay last)
            tasks.append((int(j_), np.asarray(p_, float), self.w_pin * float(s_))); pin_c.append((int(c_[0]), float(c_[1])) if c_ is not None else None); soft_s[int(j_)] = max(soft_s.get(int(j_), 0.0), float(s_))  # V53
        if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float), self.w_drag)); pin_c.append(None)  # V5
        has_drag = drag is not None; dj_drag = drag[0] if has_drag else -1
        grab = bool(has_drag and len(drag) > 2 and drag[2] is not None); goff = (S.Q[dj_drag] @ np.asarray(drag[2], float)) if grab else None  # V6 (grab point): the dragged point is joint + W_joint Q_joint offset (offset in the bone's own frame)
        root = pose.root.copy(); rv = pose.rv.copy(); fk = lambda r_, v_: fk_fast(S, r_, v_)  # V51
        Tj = np.array([t[0] for t in tasks], int); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
        # V5: pin points along a bone: task point = P[j] + t (P[c] - P[j]); Jacobian rows (1 - t) J_j + t J_c. Tc / Tf are the child joint and the fraction (0 = the joint itself).
        Tc = np.array([c_[0] if c_ is not None else tasks[i][0] for i, c_ in enumerate(pin_c)], int); Tf = np.array([c_[1] if c_ is not None else 0.0 for c_ in pin_c])  # V5
        along = bool(np.any(Tf != 0.0))  # V5
        pt_base = (lambda P_: P_[Tj] + Tf[:, None] * (P_[Tc] - P_[Tj])) if along else (lambda P_: P_[Tj])  # V5
        def pt_now(P_, W_):  # V6 (grab point): the last task point may sit off the joint, attached to its bone
            b_ = pt_base(P_)
            if grab: b_ = b_.copy(); b_[-1] = b_[-1] + W_[dj_drag] @ goff
            return b_
        # orientation tasks: pinned parts that hold their orientation, plus the held joints (pelvis)
        otasks = []
        pinned_j = set(j for j, _ in pins)
        if self.orient_w is not None:
            for j in pinned_j:
                if j in self.orient_joints: otasks.append((j, or_ref.W[j], self.orient_w))
        for j in pin_rot:                      # V5: PIN rotation: the joint keeps its press world orientation at the pin weight; no position pin needed
            if not any(o[0] == int(j) for o in otasks): otasks.append((int(j), (pin_rot_w or {}).get(int(j), ref.W[int(j)]), self.orient_w * ROT_SCALE.get(int(j), 1.0)))  # V5, V53; RV63 (finding 11): helper rotation weight: the orientation of a pin switched on in the middle of the drag
        for j_, (W_, s_) in (soft_rot or {}).items():  # V53: a rotation pin that is fading out
            if not any(o[0] == int(j_) for o in otasks): otasks.append((int(j_), W_, self.orient_w * float(s_))); soft_s[int(j_)] = max(soft_s.get(int(j_), 0.0), float(s_))  # V53
        if self.use_rules:
            for j in self.hold_joints:
                if (j in pinned_j and not getattr(self, "hold_when_pinned", False)) or any(o[0] == j for o in otasks): continue  # V53: hold_when_pinned (staged solver): a position pin without rotation does not switch off the soft orientation hold of the pelvis (Rigify: a hips location pin switched on let the pelvis turn and swing the legs 18.9 mm)
                if j == dj_drag and not self.hold_when_dragged: continue
                otasks.append((j, ref.W[j], self.hold_w))
        if self.hold_dragged and has_drag:
            if S.kind_ball[dj_drag] and not any(o[0] == dj_drag for o in otasks):
                if grab: pass  # V6 (grab point): a grabbed point on a bone turns the bone: its orientation is what the drag changes, no hold
                elif HOLD_SKIP_SHARED and any(dj_drag in g for g in self.share_groups):  # V6 (item 2): a dragged joint of a share group: the hold (its whole parent chain turns, so its own bend must cancel it) and the share rule (every joint bends alike) allow only "no bend": chest pulled 100 mm with the hips pinned moved 1.5 mm
                    if HOLD_DRAGGED_W > 0: otasks.append((dj_drag, ref.W[dj_drag], HOLD_DRAGGED_W))
                else:  # V61 (item 4)
                    w_h = CHEST_HOLD_W if (chest_free and CHEST_HOLD_W >= 0) else self.hold_w  # V61 (item 4)
                    if w_h > 0: otasks.append((dj_drag, ref.W[dj_drag], w_h))  # V61 (item 4)
        oj = [o[0] for o in otasks]; oW = [o[1] for o in otasks]; ow = np.sqrt([o[2] for o in otasks]) if otasks else np.zeros(0)
        use_share = self.use_rules and self.use_share and bool(self.share_groups); cfg_clamped = self.cfg["cost_clamped"]
        self._sg = self.share_groups  # V61 (item 4)
        if use_share and no_share: use_share = False  # V61 (item 3)
        if use_share and SHARED_DRAG == "noshare" and has_drag and not grab and any(dj_drag in g for g in self.share_groups):  # V6 (item 2): see SHARED_DRAG
            use_share = False
            if CHEST_SHARE and chest_free:  # V61 (item 4)
                self._sg = [[j for j in g if S.anc[dj_drag, j]] for g in self.share_groups if dj_drag in g]; self._sg = [g for g in self._sg if len(g) >= 2]; use_share = bool(self._sg)
        # (a grab point keeps the rule: the twist is shared over the spine joints)
        kvec = self.kcol if self.use_stiff else np.ones(self.ndof - 3)
        sc_on = bool(straight_chains) and straight_k > 0  # V52
        if sc_on:  # V52
            sc_r = np.array([c_[0] for c_ in straight_chains], int); sc_m = np.array([c_[1] for c_ in straight_chains], int); sc_e = np.array([c_[2] for c_ in straight_chains], int); sc_L = np.array([c_[3] for c_ in straight_chains], float)  # V52
            def ks_state(P):  # per joint multiplier at the pose P  # V52
                sl = 1.0 - np.linalg.norm(P[sc_e] - P[sc_r], axis=1) / sc_L; sl = np.maximum(sl, 0.0)  # V52
                ks_ = np.ones(S.N) if kscale is None else np.array(kscale, float); ks_[sc_m] = ks_[sc_m] * (1.0 + straight_k / (1.0 + (sl / straight_e0) ** 2)); return ks_  # V52
        else:  # V52
            ks_state = None  # V52
        kvec_base = kvec  # V52
        if kscale is not None and not sc_on:  # V52: the column vector of the per joint prior multipliers
            kvec = kvec.copy()  # V52
            for j_ in S.dof_joints: c0_, kk_ = self.jcol[j_]; kvec[c0_ - 3:c0_ - 3 + kk_] *= float(kscale[j_])  # V52

        # limb swivel (s): press direction of the middle joint around the root-end axis, in the root's parent frame
        swc = []
        if self.use_swivel and self.swivel_chains:
            rest_ref = None
            for (r, m, e_) in self.swivel_chains:
                if m == dj_drag: continue
                if SW_SKIP_PINNED and (m in pinned_j or m in soft_s): continue  # V53: the middle joint (elbow, knee) is pinned: its place is given, the swivel term only fights the pin (hand placed around a pinned elbow moved the chest 42 to 47 mm and the head 70 to 96 mm; with the term off the hand reaches as in V5.1 with 0 mm trunk movement)
                if getattr(self, "swivel_constrained_only", False) and not (e_ in pinned_j or e_ in soft_s or any(S.anc[q, e_] for q in (pinned_j | set(soft_s))) or (has_drag and (dj_drag == e_ or S.anc[dj_drag, e_]))): continue  # V52: only the limbs whose end is pinned or dragged (a free limb has its springs)  # V53
                par = S.parent[r]
                a0 = ref.P[e_] - ref.P[r]; v0 = ref.P[m] - ref.P[r]; a0 = a0 / max(np.linalg.norm(a0), 1e-9); pp_ = v0 - (v0 @ a0) * a0
                Wp0 = ref.W[par] if par >= 0 else I3; src = ref
                if np.linalg.norm(pp_) < 0.01 * max(np.linalg.norm(v0), 1e-9):       # straight at press: use the rest pose's direction
                    if rest_ref is None: rest_ref = Reference.rest(S)
                    src = rest_ref; a0 = src.P[e_] - src.P[r]; a0 = a0 / np.linalg.norm(a0); v0 = src.P[m] - src.P[r]; pp_ = v0 - (v0 @ a0) * a0
                    Wp0 = src.W[par] if par >= 0 else I3
                l1 = S.rest_len[(int(S.parent[m]), int(m))]; l2 = S.rest_len[(int(S.parent[e_]), int(e_))]
                swc.append((r, m, e_, Wp0.T @ (pp_ / np.linalg.norm(pp_)), l1, l2))
        swm = np.array([c[1] for c in swc], int)

        def sw_fn(Pr, Pe, Pm, Wp, ul, l1, l2):
            """residual (3,) of one chain: where the middle joint should be on its circle minus where it is, times sqrt(fade)"""
            ax = Pe - Pr; L_ = np.linalg.norm(ax)
            if L_ < 1e-6: return np.zeros(3)
            a = ax / L_; x = (L_ * L_ + l1 * l1 - l2 * l2) / (2 * L_); rho2 = l1 * l1 - x * x
            if rho2 <= 1e-10: return np.zeros(3)
            u = Wp @ ul; u = u - (u @ a) * a; nu = np.linalg.norm(u)
            if nu < 1e-4: return np.zeros(3)
            f = min(nu / 0.3, 1.0) ** 2
            return math.sqrt(f) * (Pr + x * a + math.sqrt(rho2) * u / nu - Pm)

        def sw_eval(P, W_):
            res = np.zeros((len(swc), 3))
            for k, (r, m, e_, ul, l1, l2) in enumerate(swc):
                par = S.parent[r]; Wp = W_[par] if par >= 0 else I3
                res[k] = sw_fn(P[r], P[e_], P[m], Wp, ul, l1, l2)
            return res, None

        def sw_rows(P, W_):
            """residual and its Jacobian (finite differences on the 12 inputs P_root, P_end, P_mid, parent rotation, chained with the analytic
            position and orientation Jacobians)"""
            K_ = len(swc); res = np.zeros((K_, 3)); Jout = np.zeros((3 * K_, nd))
            Jall = self._jac(P, W_, np.concatenate([[c[0], c[2], c[1]] for c in swc]).astype(int))
            eps = 1e-6
            for k, (r, m, e_, ul, l1, l2) in enumerate(swc):
                par = S.parent[r]; Wp = W_[par] if par >= 0 else I3
                base = sw_fn(P[r], P[e_], P[m], Wp, ul, l1, l2); res[k] = base
                if not base.any(): continue
                Jr_, Je_, Jm_ = Jall[9 * k:9 * k + 3], Jall[9 * k + 3:9 * k + 6], Jall[9 * k + 6:9 * k + 9]
                # orientation Jacobian of the parent frame (world increments)
                Jw_ = np.zeros((3, nd))
                if par >= 0:
                    for j_ in S.dof_joints:
                        if j_ == par or S.anc[par, j_]:
                            c0_, kk = self.jcol[j_]
                            if S.is_hinge[j_]: Jw_[:, c0_] = self._axis_w(W_, j_)
                            else: Jw_[:, c0_:c0_ + 3] = np.eye(3)
                for a_ in range(3):
                    d = np.zeros(3); d[a_] = eps
                    dr = (sw_fn(P[r] + d, P[e_], P[m], Wp, ul, l1, l2) - base) / eps
                    de = (sw_fn(P[r], P[e_] + d, P[m], Wp, ul, l1, l2) - base) / eps
                    dm = (sw_fn(P[r], P[e_], P[m] + d, Wp, ul, l1, l2) - base) / eps
                    dw = (sw_fn(P[r], P[e_], P[m], exp_b(d) @ Wp, ul, l1, l2) - base) / eps
                    Jout[3 * k:3 * k + 3] += np.outer(dr, Jr_[a_]) + np.outer(de, Je_[a_]) + np.outer(dm, Jm_[a_]) + np.outer(dw, Jw_[a_])
            # the residual is (target - mid): the step solves J d = res, with J the Jacobian of (mid - target)... sign: res decreases when J d = res
            return res, -Jout

        sr_e = -1  # V52: the limb chain (root, end, length) of the dragged joint; the hand tip hangs below the wrist. reach_chain comes from the staged solver (derived from the skeleton: plain maps have no limbs)
        if soft_reach > 0 and reach_k > 0 and has_drag and reach_chain is not None: sr_e = int(reach_chain[1])  # V52
        soft_on = sr_e >= 0  # V52: the soft reach limit of the dragged limb
        if soft_on:  # V52
            sr_r, sr_L = int(reach_chain[0]), float(reach_chain[2]); sr_len = max(sr_L * (1.0 - soft_reach), float(np.linalg.norm(ref.P[sr_e] - ref.P[sr_r])))  # V52
        reach_on = self.reach_margin > 0 and has_drag and dj_drag in self.reach
        if reach_on: r_root, r_len = self.reach[dj_drag]; r_len = r_len * (1.0 - self.reach_margin)

        def tgt_now(P):
            """the task targets; the dragged limb end is pulled back onto the sphere of its full reach around the chain root (reach rule)"""
            if not reach_on: return Tt
            T2 = Tt.copy(); v = Tt[-1] - P[r_root]; n = np.linalg.norm(v)
            if n > r_len: T2[-1] = P[r_root] + v * (r_len / n)
            return T2

        def task_err(P, W_):  # V6: W_ for the grab point
            e = tgt_now(P) - pt_now(P, W_)  # V5
            if has_drag and self.drag_clamp:
                n_ = np.linalg.norm(e[-1])
                if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
            return e

        def rot_err(W_):
            return np.concatenate([log_b(oW[k] @ W_[j].T) * ow[k] for k, j in enumerate(oj)]) if oj else np.zeros(0)

        def cost(P, rv_, W_):
            e = task_err(P, W_) if cfg_clamped else (tgt_now(P) - pt_now(P, W_))        # v1 compared the clamped drag error; v2 compares the true error (the clamp only limits the step)  # V5
            c = float(np.sum((e * Tw[:, None]) ** 2)) + pk * self._prior_cost(rv_, prior_ref, ks_state(P) if sc_on else kscale)  # V5, V51 (pk), V52 (kscale)
            if oj: c += float(np.sum(rot_err(W_) ** 2))
            if use_share: c += self._share_cost(rv_, ref)
            if use_dir: c += self._dir_cost(P, ref)
            if use_ori: c += self._ori_cost(W_, ref)
            if held.size: c += self.hpos_w * float(np.sum((P[held] - ref.P[held]) ** 2))
            if use_root: c += self.root_w * float(np.sum((P[0] - ref.P[0]) ** 2))
            if root_k > 0 and dj_drag != 0: c += root_k * float(np.sum((P[0] - ref.P[0]) ** 2))  # V52: finite stiffness of the body position (continuation)
            if sidx.size and fc_pos: c += float(np.sum(swv * np.sum((spring_tgt(P, W_) - P[sidx]) ** 2, 1)))  # V52
            elif sidx.size: c += float(np.sum(swv * np.sum((P[sidx] - ref.P[sidx] - car[:, None] * (P[dj_drag] - ref.P[dj_drag])) ** 2, 1)))        # V5: position springs; V51: carried joints move with the dragged joint; V52: spring_tgt (carried in the frame of the chest)
            if swc: c += self.swivel_w * float(np.sum(sw_eval(P, W_)[0] ** 2))
            if self.soft: c += self._lim_cost(rv_, ref)  # V6 (item 1): soft limits
            if soft_on: c += reach_k * max(0.0, float(np.linalg.norm(P[sr_e] - P[sr_r])) - sr_len) ** 2  # V52
            return c

        sidx = np.zeros(0, int); swv = np.zeros(0)                                              # V5: springs on every joint with weight > 0 except pinned and the dragged joint
        if self.pos_spring is not None:  # V5
            sidx = np.array([j for j in range(S.N) if self.pos_spring[j] > 0 and j not in pinned_j and j != dj_drag], int); swv = self.pos_spring[sidx]  # V5
            if spring_k is not None: swv = swv * np.asarray(spring_k, float)[sidx]  # V63 (item 2): graceful limits: the far parts are held harder at the start of a pull (per joint multiplier of the room spring)
        if soft_s and sidx.size: swv = swv.copy(); swv *= np.array([1.0 - min(soft_s.get(int(j_), 0.0), 1.0) for j_ in sidx])  # V53: the spring of a joint whose pin is fading in comes in as the pin goes out
        car = np.zeros(sidx.size)  # V51: 1 for a spring joint below the dragged joint (it holds its place relative to the dragged joint instead of in the room)
        if carry and has_drag and sidx.size: car = np.array([1.0 if S.anc[j, dj_drag] else 0.0 for j in sidx])  # V51
        # V52: springs held in the frame of a carrier joint (the chest): target = P[c] + (W[c] Wref[c]^T) (ref.P[j] - ref.P[c]); those joints are not translation carried
        fc_pos = {}                                                                                  # V52: carrier joint -> positions in sidx
        if frame_carry and sidx.size:  # V52
            for k_, j_ in enumerate(sidx):  # V52
                c_ = frame_carry.get(int(j_))  # V52
                if c_ is not None and c_ != int(j_): fc_pos.setdefault(int(c_), []).append(k_); car[k_] = 0.0  # V52
            fc_pos = {c_: np.array(v_, int) for c_, v_ in fc_pos.items()}  # V52
        fc_v = {c_: ref.P[sidx[p_]] - ref.P[c_] for c_, p_ in fc_pos.items()}                        # V52
        fc_b = {}                                                                                    # V53: carry_mode "hang": a free arm hangs from the carried shoulder: the offset of an arm joint from its shoulder is not turned with the chest (it keeps its direction in the room), only the shoulder is carried in the chest's frame
        if carry_mode == "hang" and arm_roots:  # V53
            for c_, p_ in fc_pos.items():  # V53
                a_ = fc_v[c_].copy(); b_ = np.zeros_like(a_)  # V53
                for q_, k_ in enumerate(p_):  # V53
                    j_ = int(sidx[k_])  # V53
                    for r_ in arm_roots:  # V53
                        if j_ == r_ or S.anc[j_, r_]: v_ = ref.P[j_] - ref.P[r_]; a_[q_] = ref.P[r_] - ref.P[c_]; b_[q_] = v_; break  # V53
                fc_v[c_] = a_; fc_b[c_] = b_  # V53

        def spring_tgt(P, W_):  # V52: the target place of every spring joint
            T_ = ref.P[sidx].copy()  # V52
            if car.any(): T_ = T_ + car[:, None] * (P[dj_drag] - ref.P[dj_drag])  # V52
            for c_, p_ in fc_pos.items(): T_[p_] = P[c_] + fc_v[c_] @ (W_[c_] @ ref.W[c_].T).T + (fc_b[c_] if c_ in fc_b else 0.0)  # V52, V53 (+ fc_b: the hanging arm)
            return T_  # V52
        use_dir = self.dir_w > 0
        use_root = self.root_w > 0 and dj_drag != 0
        use_ori = self.ori_w > 0
        held = np.zeros(0, int)
        if self.hpos_w > 0 and has_drag:
            # (h) every joint that is not carried by the dragged joint (its subtree), is not its parent and has no task of its own stays where it was (soft world pin)
            sub = set([dj_drag]) | set(int(i) for i in range(S.N) if S.anc[i, dj_drag]); sub.add(int(S.parent[dj_drag])); sub |= pinned_j; sub.add(0)
            held = np.array([j for j in range(S.N) if j not in sub], int)
        tol_ = self.tol if tol is None else tol; nu_ = 2.0  # V51
        dj_arr = np.array([dj_drag], int) if has_drag else np.zeros(0, int)  # V51
        if oj:  # V51: the orientation rows of the pinned and held joints: the ball joint blocks do not change between iterations, only the hinge columns do (they follow the parent's frame)
            oj_arr = np.array(oj, int); Jr_c = np.zeros((len(oj), 3, self.ndof)); hing = []  # V51
            for j_ in S.dof_joints:  # V51
                msk = (oj_arr == j_) | S.anc[oj_arr, j_]  # V51
                if not msk.any(): continue  # V51
                c0_, kk_ = self.jcol[j_]  # V51
                if S.is_hinge[j_]: hing.append((j_, c0_, msk))  # V51
                else:  # V51
                    for a_ in range(3): Jr_c[msk, a_, c0_ + a_] = 1.0  # V51
        lam = self.lam_min if lam0 is None else min(max(float(lam0), self.lam_min), self.lam_max)  # V51: the damping the last solve of this stage ended with
        P, W, L = fk(root, rv); c0 = cost(P, rv, W)
        it = 0; capped = True; rejected = 0; nd = self.ndof; n_as = 0
        deadline_hit = False; lam0_force = False  # V52
        for it in range(1, (self.max_iter if max_iter is None else max_iter) + 1):  # V51 (max_iter)
            if deadline is not None and it > 1 and time.perf_counter() > deadline: deadline_hit = True; capped = False; it -= 1; break  # V52: out of time: the best pose so far (every accepted step lowered the cost)
            e = task_err(P, W)
            J = self._jac(P, W, Tj)
            if along: J = J + (self._jac(P, W, Tc) - J) * np.repeat(Tf, 3)[:, None]              # V5: (1 - t) J_j + t J_c
            if grab: J[-3:] = self._jac(P, W, np.array([dj_drag], int), pts=(P[dj_drag] + W[dj_drag] @ goff)[None, :], self_incl=[True])  # V6 (grab point)
            pr = self._prior_vec(W, rv, prior_ref)
            if sc_on:  # V52: the multipliers follow the pose
                kvec = kvec_base.copy(); ksn = ks_state(P)  # V52
                for j_ in S.dof_joints: c0_, kk_ = self.jcol[j_]; kvec[c0_ - 3:c0_ - 3 + kk_] *= float(ksn[j_])  # V52
            Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
            if oj:
                Jr3 = Jr_c.copy()  # V51 (same rows as the loop over oj x dof joints it replaces)
                for j_, c0_, msk in hing: Jr3[msk, :, c0_] = self._axis_w(W, j_)  # V51
                Jr = Jr3.reshape(3 * len(oj), nd) * np.repeat(ow, 3)[:, None]  # V51
                Jw = np.vstack([Jw, Jr]); ew = np.concatenate([ew, rot_err(W)])
            if use_share:
                sh = self._share_rows(W, rv, ref)
                if sh is not None:
                    sw = math.sqrt(self.share_w)
                    Jw = np.vstack([Jw, sh[0] * sw]); ew = np.concatenate([ew, sh[1] * sw])
            if held.size:
                Jh = self._jac(P, W, held); sh_ = math.sqrt(self.hpos_w)
                Jw = np.vstack([Jw, Jh * sh_]); ew = np.concatenate([ew, (ref.P[held] - P[held]).reshape(-1) * sh_])
            if use_ori:
                Jo, eo = self._ori_rows(W, ref); so = math.sqrt(self.ori_w)
                Jw = np.vstack([Jw, Jo * so]); ew = np.concatenate([ew, eo * so])
            if sidx.size and fc_pos:     # V52: spring rows with joints held in the frame of a carrier (translation and rotation): row = d(P_j - target_j), target_j = P_c + (W_c Wref_c^T)(ref.P_j - ref.P_c)
                sq = np.sqrt(swv); Js = self._jac(P, W, sidx)  # V52
                if car.any(): Js = Js - np.repeat(car, 3)[:, None] * np.tile(self._jac(P, W, dj_arr), (len(sidx), 1))  # V52
                for c_, p_ in fc_pos.items():  # V52
                    Jc = self._jac(P, W, np.array([c_], int)); Jwc = np.zeros((3, nd))  # V52
                    for j_ in S.dof_joints:  # V52
                        if j_ == c_ or S.anc[c_, j_]:  # V52
                            c0_, kk_ = self.jcol[j_]  # V52
                            if S.is_hinge[j_]: Jwc[:, c0_] = self._axis_w(W, j_)  # V52
                            else: Jwc[:, c0_:c0_ + 3] = np.eye(3)  # V52
                    U = fc_v[c_] @ (W[c_] @ ref.W[c_].T).T                                          # (n,3): the carried offsets now  # V52
                    for q_, k_ in enumerate(p_):  # V52
                        Js[3 * k_:3 * k_ + 3] += -Jc + _skew_fast(U[q_]) @ Jwc  # V52
                Jw = np.vstack([Jw, Js * np.repeat(sq, 3)[:, None]]); ew = np.concatenate([ew, ((spring_tgt(P, W) - P[sidx]) * sq[:, None]).reshape(-1)])  # V52
            elif sidx.size:     # V5: spring rows  # V52
                sq = np.sqrt(swv)  # V5
                Js = self._jac(P, W, sidx)  # V51: carried springs: the target of the joint is its press place plus the move of the dragged joint
                if car.any(): Js = Js - np.repeat(car, 3)[:, None] * np.tile(self._jac(P, W, dj_arr), (len(sidx), 1))  # V51
                Jw = np.vstack([Jw, Js * np.repeat(sq, 3)[:, None]]); ew = np.concatenate([ew, ((ref.P[sidx] - P[sidx] + car[:, None] * (P[dj_drag] - ref.P[dj_drag])) * sq[:, None]).reshape(-1)])  # V5, V51
            if use_root:
                Jroot = np.zeros((3, nd)); Jroot[:, :3] = np.eye(3); sr = math.sqrt(self.root_w)
                Jw = np.vstack([Jw, Jroot * sr]); ew = np.concatenate([ew, (ref.P[0] - P[0]) * sr])  # V52
            if soft_on:  # V52: one row: the limb's root-end distance against its soft limit, only while it is over
                Dv = P[sr_e] - P[sr_r]; Dn = float(np.linalg.norm(Dv)); Jr_ = np.zeros((1, nd)); er_ = np.zeros(1)  # V52
                if Dn > sr_len and Dn > 1e-9:  # V52
                    Jt = self._jac(P, W, np.array([sr_e, sr_r], int)); Jr_[0] = (Dv / Dn) @ (Jt[0:3] - Jt[3:6]); er_[0] = sr_len - Dn  # V52
                Jw = np.vstack([Jw, Jr_ * math.sqrt(reach_k)]); ew = np.concatenate([ew, er_ * math.sqrt(reach_k)])  # V52
            if root_k > 0 and dj_drag != 0:  # V52: finite stiffness of the body position (continuation)
                Jroot = np.zeros((3, nd)); Jroot[:, :3] = np.eye(3); sr = math.sqrt(root_k)  # V52
                Jw = np.vstack([Jw, Jroot * sr]); ew = np.concatenate([ew, (ref.P[0] - P[0]) * sr])
            if swc:
                res, Jsw = sw_rows(P, W)
                ssw = math.sqrt(self.swivel_w)
                Jw = np.vstack([Jw, Jsw * ssw]); ew = np.concatenate([ew, res.reshape(-1) * ssw])
            if use_dir:
                Jd, ed = self._dir_rows(P, W, ref)
                sd = math.sqrt(self.dir_w); Jw = np.vstack([Jw, Jd * sd]); ew = np.concatenate([ew, ed * sd])
            if self.soft:  # V6 (item 1): soft limits: one sided springs on the coordinates that are over their limit
                Jl, el, sl_ = self._lim_rows(W, rv, ref)
                if Jl is not None: Jw = np.vstack([Jw, Jl * sl_[:, None]]); ew = np.concatenate([ew, el * sl_])
            free = np.ones(nd, bool)
            if frozen_root: free[:3] = False                       # V5: LOCK stop reaching the body: the body position is not solved
            for jf in frozen:                                       # V5: LOCK rotation / LOCK stop: the rotation columns of these joints are not solved
                if int(jf) in self.jcol: c0f, kkf = self.jcol[int(jf)]; free[c0f:c0f + kkf] = False  # V5
            pre = None  # V51
            n_pass = 1 if (self.soft and not (self._stop_b or self._stop_h)) else (NPASS if tol is not None else 2)  # V6 (item 1): soft limits have no active set; REVIEW PATCH: the widened stops have the V5.3 active set
            xrows = []  # REVIEW PATCH (mode stopsc): stiff rows of the ball joint components held at their stop
            if self.lim_mode in ("stopsc", "stopsr") and n_pass < 4: n_pass = 4  # REVIEW PATCH: a component found at its stop needs a pass to be held
            for attempt in range(n_pass):  # V51 (NPASS: active set passes of the staged solver)
                Jf = Jw * free[None, :]
                A = Jf.T @ Jf + lam * np.eye(nd); b = Jf.T @ ew
                ar = np.arange(3, nd)
                A[ar, ar] += self.mu * pk * kvec; b[3:] += self.mu * pk * kvec * pr * free[3:]  # V51 (pk) (kvec carries the V52 kscale)
                for j_ in self._tw_joints:  # V6 (item 3): the twist part of the prior of these joints weighs twist_k: the block M = Wp Q diag(1, tk, 1) Q^T Wp^T replaces the identity of the isotropic prior
                    if free[self.jcol[j_][0]]:
                        bkj_ = 1.0 if self._bk is None else float(self._bk[j_]); c0_ = self.jcol[j_][0]; p_ = S.parent[j_]; Wp_ = W[p_] if p_ >= 0 else I3; Qj_ = S.Q[j_];  # V61 (item 2)
                        Mb_ = (Wp_ @ Qj_) @ np.diag([bkj_, self.twist_k[j_], bkj_]) @ (Wp_ @ Qj_).T - I3
                        kj_ = self.mu * pk * kvec[c0_ - 3]; A[c0_:c0_ + 3, c0_:c0_ + 3] += kj_ * Mb_; b[c0_:c0_ + 3] += kj_ * (Mb_ @ pr[c0_ - 3:c0_])
                for r_, e_ in xrows: A += STOP_ROW_W * np.outer(r_, r_); b += STOP_ROW_W * r_ * e_  # REVIEW PATCH (mode stopsc)
                d = np.linalg.solve(A, b) * free
                if attempt == n_pass - 1: break  # V51
                mm_ = np.abs(d[3:]).max(); dd_ = d * (0.35 / mm_ if mm_ > 0.35 else 1.0)
                _, raw = self._apply(root, rv, W, dd_, clamp=False); cl = self._clampw(raw) if self.soft else S.clamp(raw.copy())  # REVIEW PATCH: the widened stops
                dfc = np.abs(cl - raw).max(1); hit = [int(j) for j in self.dj[dfc[self.dj] > 1e-9]]  # V51 (vectorised)
                if not hit:  # V51
                    if mm_ <= 0.35: pre = (root + d[:3], cl)  # V51: this is the step that is applied below; not computed twice
                    break  # V51
                for j in hit:
                    c0_, kk_ = self.jcol[j]
                    if (self.lim_mode == "stopsc" or (self.lim_mode == "stopsr" and j in S.rules)) and not S.is_hinge[j]:  # REVIEW PATCH (mode stopsc); V61 (item 8): stopsr: a ball joint is held only in the components that hit their stop (a stiff row puts each at its bound); its other components stay free (V5.3 froze the whole joint: a wrist at one stop could not turn the other way either)
                        p_ = S.parent[j]; Wp_ = W[p_] if p_ >= 0 else I3
                        for k_ in np.nonzero(np.abs(cl[j] - raw[j]) > 1e-9)[0]:
                            r_ = np.zeros(nd); r_[c0_:c0_ + 3] = Wp_ @ S.Q[j][:, k_]; xrows.append((r_, float(cl[j, k_] - rv[j, k_])))
                    else: free[c0_:c0_ + kk_] = False
                n_as += 1
            m = np.abs(d[3:]).max()
            if m > 0.35: d *= 0.35 / m
            if pre is not None and m <= 0.35: root2, rv2 = pre  # V51
            else: root2, rv2 = self._apply(root, rv, W, d)  # V51
            P2, W2, L2 = fk(root2, rv2)
            c2 = cost(P2, rv2, W2)
            if tol is not None:  # V51: Nielsen's damping update from the gain ratio (actual / predicted reduction of the model the step solves). The fixed x4 / 1/3 rule above rejected every second step near a stretched limb.
                pred = 2.0 * float(d @ b) - float(d @ (A @ d)) + lam * float(d @ d)  # V51
                rho = (c0 - c2) / pred if pred > 1e-30 else (1.0 if c2 <= c0 else -1.0)  # V51
                if _TRACE is not None: _TRACE.append((it, float(c0), float(c2), float(lam), float(np.abs(d).max()), float(rho), float(np.abs(P2 - P).max()), float(np.linalg.norm(pt_now(P2, W2)[-1] - Tt[-1])) if has_drag else 0.0))  # V51, V53 (joint move, drag error)
                if not (c2 <= c0 and rho > 0):  # V51
                    rejected += 1; lam = min(lam * nu_, self.lam_max); nu_ *= 2.0  # V51
                    if lam >= self.lam_max and rejected > 3: capped = False; break  # V51
                    continue  # V51
                if EXPAND and rho > EXPAND_RHO and m <= 0.35 and it > 1:  # V53: the actual gain beat the model's: try 2, 4, 8 ... times the step from the same start, keep the best
                    alpha = 2.0  # V53
                    while alpha <= EXPAND_MAX and m * alpha <= 0.5:  # V53
                        root3, rv3 = self._apply(root, rv, W, d * alpha); P3, W3, L3 = fk(root3, rv3); c3 = cost(P3, rv3, W3)  # V53
                        if c3 < c2: root2, rv2, P2, W2, L2, c2 = root3, rv3, P3, W3, L3, c3; alpha *= 2.0  # V53
                        else: break  # V53
                lam = max(lam * max(1.0 / 3.0, 1.0 - (2.0 * rho - 1.0) ** 3), self.lam_min); nu_ = 2.0; dc_ = c0 - c2  # V51  # V52
                if it == 1 and STOP_KEEP and dc_ < STOP_ABS and not lam0_force:  # V52: the first step buys nothing (a still mouse, a flat valley): the start pose stays exactly as it is
                    capped = False; break  # V52
                c0 = c2; root, rv, P, W, L = root2, rv2, P2, W2, L2  # V51  # V52
                if (np.abs(d).max() < tol_ or dc_ < (DCOST_TOL if dcost is None else dcost) + (STOP_REL if stop_rel is None else stop_rel) * c0) and it > 1 and lam <= 1.0: capped = False; break  # V51: the step is small, or no longer buys anything (see DCOST_TOL); V52: STOP_REL
                continue  # V51
            if c2 > c0:
                rejected += 1; lam = min(lam * 4.0, self.lam_max)
                if lam >= self.lam_max and rejected > 3: capped = False; break
                continue
            lam = max(lam / 3.0, self.lam_min); c0 = c2
            root, rv, P, W, L = root2, rv2, P2, W2, L2
            if np.abs(d).max() < tol_ and it > 1 and lam <= 10 * self.lam_min: capped = False; break  # V51 (tol_)
        out = pose.copy(); out.root = root; out.rv = rv
        out.P, out.W, out.L = P, W, L; out.iters = it
        out.info = {"capped": capped, "rejected": rejected, "active_set_passes": n_as, "cost": c0, "lam": lam, "deadline_hit": deadline_hit}  # V51 (lam), V52
        return out


# ============================================================================================== V5
# V5: preset "puppet" = hierarchy order + mass springs (the pins review's recommendation, "HFx1")
# ============================================================================================== V5
def derive_stages(S, up=None, spec=None):  # V5
    """V5: the staged groups, from the skeleton alone (or from a map table `spec`: dict(trunk=[names], neck=[names], g2=[...], g3=[...], g4=[...])).
    trunk path = from the root along the child with the biggest subtree, until a joint (not the root) with two or more non-tip children (the chest). g4 = the root, g3 = the other V5
    trunk joints, g2 = the dof children of the chest (neck, clavicles). `trunk_set` (for the free limb) = trunk path plus the neck (the chest child whose subtree reaches highest)."""  # V5
    N = S.N; kids = {i: [k for k in range(N) if S.parent[k] == i] for i in range(N)}  # V5
    size = {i: 1 + sum(1 for k in range(N) if S.anc[k, i]) for i in range(N)}  # V5
    if spec:  # V5
        ix = S.idx  # V5
        g2 = [ix[n] for n in spec["g2"]]; g3 = [ix[n] for n in spec["g3"]]; g4 = [ix[n] for n in spec["g4"]]; trunk = set(ix[n] for n in spec["trunk"])  # V5
        return dict(g2=g2, g3=g3, g4=g4, trunk_set=trunk, top=g3[-1] if g3 else 0, up=(np.array([0, 0, 1.0]) if up is None else np.asarray(up, float)), neck=None)  # V5, V6 (up: for the twist ease only on a vertical spine)
    path = [0]; cur = 0  # V5
    while True:  # V5
        nk = [k for k in kids[cur] if not S.is_end[k]]  # V5
        if not nk: break  # V5
        if cur != 0 and len(nk) >= 2: break  # V5
        if cur == 0 and len(nk) >= 2:  # V6 (item 5): equal branches at the root (a star, a Y, a spider): the root alone is the trunk, the branches are limbs (V5.3 took one of them as the trunk by the order of the list)
            sz = sorted([size[k] for k in nk], reverse=True)
            if sz[0] == sz[1] and not DERIVE_TIE_OFF: break
        cur = max(nk, key=lambda k: size[k]); path.append(cur)  # V5
    top = path[-1]  # V5
    g2 = [k for k in kids[top] if not S.is_end[k] and k in S.dof_joints]  # V5
    if top == 0: g2 = []  # V6 (item 5): equal branches at the root: no neck / clavicle group, the branches are limbs (the root is the only trunk joint)
    upv = np.array([0, 0, 1.0]) if up is None else np.asarray(up, float)  # V5
    def reach(k): return max(float(S.P0[m] @ upv) for m in [k] + [m for m in range(N) if S.anc[m, k]])  # V5
    neck = max(g2, key=reach) if g2 else None  # V5
    trunk = set(path) | ({neck} if neck is not None else set())  # V5
    g3 = [j for j in path[1:] if j in S.dof_joints]; g4 = [0] if 0 in S.dof_joints else []  # V5
    # V6 (item 5): a chain without limbs (no joint of the path has two non-tip children): there is no body for the root to be heavier than, the root joins the normal group (V5.3: group 4, 10x stiffer than the rest: a tentacle pulled to a wide angle stopped at 0.95 L, an arm chain at 0.81 L, 23 deg off)
    dep = {}  # V61 (item 9): the depth of a branch in dof joints (a limb has a root, a middle and an end: 3)
    def depth_(k):
        if k not in dep: dep[k] = 1 + max([depth_(c) for c in kids[k] if not S.is_end[c]] or [0])
        return dep[k]
    lk_ = (lambda q: not S.is_end[q] and depth_(q) >= (3 if LIMB_DEPTH else 1))  # V61 (item 9): a branch counts as a limb only when it is at least 3 joints deep: the two jaws of a snake's head (1 bone each) made the whole snake a body (root 10 times stiffer, no chain springs: bend miss 22.8 mm against 3.9 mm on the tentacle, 38 pops on the wide pull)
    has_limbs = any(len([k for k in kids[j] if lk_(k)]) >= 2 for j in path if j != 0) or (len([k for k in kids[0] if lk_(k)]) >= 2)  # V6 (item 5), V61 (item 9)
    if not has_limbs and CHAIN_ROOT_IN_G3 and g4 and g3: g3 = g4 + g3; g4 = []  # V6 (item 5)
    return dict(g2=g2, g3=g3, g4=g4, trunk_set=trunk, top=top, has_limbs=has_limbs, neck=neck, up=upv)  # V5, V6


FRAME_CARRY_LIMB_ROOT = _tune("PUPPET_FRAME_CARRY_LIMB_ROOT", "1") != "0"  # V6 (item 3)
DERIVE_TIE_OFF = _tune("PUPPET_DERIVE_TIE_OFF", "0") == "1"  # V6 (item 5)
CHAIN_ROOT_IN_G3 = _tune("PUPPET_CHAIN_ROOT_IN_G3", "1") != "0"  # V6 (item 5)
def S_dof_ball(S): return set(int(j) for j in S.dof_joints if not S.is_hinge[j])  # V6 (item 3)
SW_SKIP_PINNED = _tune("PUPPET_SW_SKIP_PINNED", 1, int)  # V53
LEG_SOFT = _tune("PUPPET_LEG_SOFT", 0, int)  # V53
LIMB_PIN = _tune("PUPPET_LIMB_PIN", 0, int)  # V53: switch, OFF: a pin between the dragged joint and the trunk keeps the trunk out. Tried: with the swivel fix the limb alone reaches anyway (plain T09 free parts 1.5 -> 0.0 mm), and where it does not (Rigify S4 elbow-back, the arm is at its limit) the trunk is needed (hand 8 mm -> 245 mm short)
LIMB_PIN_OK = _tune("PUPPET_LIMB_PIN_OK", 3.0, float)  # V53: ... as long as the limb alone holds all pins within this many pin tolerances


class PuppetStaged:  # V5, V51, V52
    """V5 preset "puppet". Free body parts are held softly in place in the room (a world position spring on every joint by its share of the body mass, strength = `spring` times one thirtieth of
    the drag weight); the dragged limb carries no spring. Pins and locks work as in PuppetSolver (kwargs). The trunk (clavicles + neck = group 1, spine = group 2, hips + body position = group 3)
    helps the limbs only for what the limbs cannot reach.

    V52 (one continuation in the PROBLEM; the pose returned is always the minimiser of one problem, never a blend of solutions):
    * Reference. Everything that resists a move is measured from the reference pose (the pose at press; a pin or lock is captured where it was switched on), never from the previous move. The previous
      move's results (`warm`) only start the iterations. Nothing is rebased when a pin or lock changes.
    * One scalar. X0 = the minimiser with the whole trunk frozen at the reference (the limbs and the head alone). s0 = max(drag miss / tol, pin miss / pin_tol) of X0 depends only on the target (and the
      reference, pins, locks), not on the path, and is continuous in it. a = ramp(s0): a smoothstep, 0 at ramp[0] = 0.5 tolerances, 1 at ramp[1] = 3 tolerances. a <= 0.003: the answer is X0.
    * Otherwise the answer is the minimiser of the same problem with the trunk groups FREE but with a finite stiffness: the posture prior of each group is multiplied by m = 1 / (a / m_lo + (1 - a) / m_hi)
      (the compliance, 1 / m, is linear in a), m_lo = (3, 30, 300) for the clavicles + neck, the spine, the hips, and the body position is held with weight mu x 300 (m_hi = 1e6, practically frozen).
      With a linear compliance the share of the trunk grows about linearly with a, so the trunk arrives smoothly; V51 blended two solutions (a blend misses more than either, the next share jumped 0.09 -> 0.72
      in one move). The price of a finite stiffness: past the reach limit the hand stays 1 to 3 % of the gap short (about 3 mm per 100 mm).
    * Springs of the limbs and the head hang in the FRAME OF THE CHEST when the trunk side is dragged (hips, spine, chest, neck, head): they keep their pose relative to the chest (translation and rotation),
      so a free arm and the head follow when the chest tilts instead of staying level in the room. A limb drag holds them in the room (as before).
    * A weak spring (att_w) on the first joint of the dragged limb (the shoulder, the hip joint) charges the trunk for the work it does on it: a clavicle that turns far to close a few mm along a stretched arm.
    * Uniqueness: the middle joint of every ball-jointed limb whose end is pinned or dragged keeps the swivel direction of the reference (swivel_w); a first step that buys nothing leaves the start pose as it
      is (a still mouse changes nothing); the solve at the target itself runs to tight tolerances (`final`), the sub-steps on the way to it to loose ones.
    * `deadline`: the iteration stops with the best pose so far when the time is up (every accepted step lowered the cost).
    Switches kept for the study (environment, only with PUPPET_TUNING=1): PUPPET_CONT=0 = the cascade of stage solutions with a share per group (solved to X_k, finite stiffness F), PUPPET_FIXED_K = fixed
    stiffness without a ramp, PUPPET_STRAIGHT_K, PUPPET_HINGE_K, PUPPET_SOFT_REACH, PUPPET_GUARD: tried and left off, see FIX_REPORT_V5_2.md."""  # V52
    name = "puppet_v52"; supports_locks = True; start = "previous"; uses_warm = True  # V5, V51, V52

    def __init__(self, S, make_inner, mass, stages, spring=1.0, tol=0.0011, pin_tol=0.00054, height=1.0, ramp=_tune("PUPPET_RAMP", "0.5,3", lambda v: tuple(float(x) for x in v.split(","))), pin_ramp_hi=3.0, solve_tol=_tune("PUPPET_SOLVE_TOL", 3e-4, float), carry=True, carry_mode="rigid", max_iter=40, mmax=_tune("PUPPET_MMAX", 1e6, float), guard=_tune("PUPPET_GUARD", 0, int), guard_margin=_tune("PUPPET_GUARD_MARGIN", 1e-3, float), m_lo=None, **_ignored):  # V5, V51, V52  # V53, V6 (item 2: m_lo from the map)
        self.S = S; self.make_inner = make_inner; self.mass = np.asarray(mass, float); self.st = stages; self.spring = float(spring)  # V5
        self.tol = tol * height; self.pin_tol = pin_tol * height; self.cache = {}; self.stage_used = []; self.groups = [stages["g2"], stages["g3"], stages["g4"]]; self.chain_like = not stages.get("has_limbs", True)  # V5, V6 (item 5)
        self.ramp = tuple(ramp); self.pin_ramp_hi = pin_ramp_hi; self.solve_tol = solve_tol; self.carry = bool(carry); self._carry_mode = "rigid"; self.last = {}; self.height = height; self.max_iter = max_iter; self.carry_mode = carry_mode  # V51  # V52  # V53
        self.straight_k = float(_tune("PUPPET_STRAIGHT_K", 0.0, float)); self.straight_e0 = float(_tune("PUPPET_STRAIGHT_E0", 0.01, float)); self._lc = None  # V52
        self.solve_tol_final = float(_tune("PUPPET_SOLVE_TOL_FINAL", 1e-4, float)); self.stop_rel_final = float(_tune("PUPPET_STOP_REL_FINAL", 1e-8, float)); self.dcost_final = float(_tune("PUPPET_DCOST_FINAL", 1e-10, float)); self.sw_w = float(_tune("PUPPET_SWIVEL_W", 3.0, float)); self.cont = int(_tune("PUPPET_CONT", 1, int)); self.m_lo = _tune("PUPPET_M_LO", "3,30,300,300", lambda v: tuple(float(x) for x in v.split(","))); self.m_hi = float(_tune("PUPPET_M_HI", 1e6, float)); self.m_lo_leg = _tune("PUPPET_M_LO_LEG", "3,10,10,10", lambda v: tuple(float(x) for x in v.split(",")))  # V52, V53
        if m_lo is not None: self.m_lo = tuple(float(x) for x in m_lo)  # V6 (item 2): group stiffness from the map (solver.group_stiffness)
        self.mmax = float(mmax); self.m0 = float(_tune("PUPPET_M0", 900.0, float)); self.mfull = float(_tune("PUPPET_MFULL", 1.0, float)); self.att_w = float(_tune("PUPPET_ATT_W", 0.1, float)); self.hinge_k = float(_tune("PUPPET_HINGE_K", 1.0, float)); self.soft_reach = float(_tune("PUPPET_SOFT_REACH", 0.0, float)); self.reach_k = float(_tune("PUPPET_REACH_K", 300.0, float)); self.fixed_k = _tune("PUPPET_FIXED_K", None, lambda v: tuple(float(x) for x in v.split(","))); self.rescue = int(_tune("PUPPET_RESCUE", 1, int)); self.rescue_s = float(_tune("PUPPET_RESCUE_S", 15.0, float)); self.rescue_mm = float(_tune("PUPPET_RESCUE_MM", 10.0, float)); self.n_rescue = 0  # V52
        self.graceful = bool(GRACEFUL); self.g_hold = GRACE_HOLD; self.g_on = GRACE_ON; self.g_full = GRACE_FULL; self.g_zone = GRACE_ZONE; self.g_share = GRACE_SHARE; self._gd = {}  # V63 (item 2): graceful limits (switch and tunables; the window can flip `graceful` at any time)
        self.guard = bool(guard); self.guard_rad = float(_tune("PUPPET_GUARD_RAD", 0.15, float)); self.n_guard = 0; self._ref_rv = None; self.guard_margin = float(guard_margin); self._fc = {}; self._ch = {}  # V52

    CARRY_MODES = ("rigid", "hang", "room")  # V53

    @property  # V53
    def carry_mode(self):  # V53
        """V53: what a free arm does while the trunk side is dragged (hips, spine, chest, neck, head). The head and the neck always ride in the chest's frame.
        "rigid" (the V5.2 default): the arm keeps its pose relative to the chest (a T-pose arm points up when the chest tilts 57 deg: what FK does when a parent is turned).
        "hang": the shoulder rides with the chest, the rest of the arm keeps its direction in the room (the free arm hangs from the carried shoulder: it rises 106 mm instead of 529 mm in the hips-sideways case).
        "room": the arm is held in the room as in V5.1 (level), the head still follows the chest (V5.1 bent the neck into an S)."""  # V53
        return self._carry_mode  # V53

    @carry_mode.setter  # V53
    def carry_mode(self, v):  # V53
        if v not in self.CARRY_MODES: raise ValueError("carry_mode must be one of %s" % (self.CARRY_MODES,))  # V53
        self._carry_mode = v; self._fc = {}  # V53: the carriers per dragged joint depend on the mode

    @property  # V53
    def arm_roots(self):  # V53: the first joint of every limb that hangs below the chest (the shoulder joints of the arms)
        if getattr(self, "_ar", None) is None:  # V53
            top = self.st["top"]; self._ar = tuple(int(r) for r, m, e, L in self.limb_chains if top > 0 and self.S.anc[r, top])  # V53
        return self._ar  # V53

    def _mask(self, dj):  # V5
        S = self.S; m = np.ones(S.N); trunk = self.st["trunk_set"]  # V5
        if dj is None or dj < 0: return m  # V5
        if dj in trunk: m[dj] = 0; return m  # V5
        mid_carry = MID_CARRY and any(dj == m_ for r_, m_, e_, L_ in self.limb_chains)  # V6 (item 4): a knee or elbow is dragged: the joints below it keep their springs (carried with it: the shin hangs), so the knee folds instead of the whole straight leg swinging (Mixamo review finding 5)
        for k in range(S.N):  # V5
            if k == dj or (S.anc[k, dj] and not mid_carry): m[k] = 0  # V5, V6
        p = int(S.parent[dj])  # V5
        while p >= 0 and p not in trunk: m[p] = 0; p = int(S.parent[p])  # V5
        return m  # V5

    def attach(self, dj):  # V52: the first joint of the dragged limb proper (not the trunk, not a trunk group): the shoulder of an arm, the hip joint of a leg. Only the trunk moves it.
        S = self.S; trunk = self.st["trunk_set"]; grp = set(j for g in self.groups for j in g)  # V52
        if dj is None or dj < 0 or dj in trunk: return -1  # V52
        chain = []; p = int(S.parent[dj])  # V52
        while p >= 0 and p not in trunk: chain.append(p); p = int(S.parent[p])  # V52
        for c in reversed(chain):  # V52: from the trunk outward
            if c not in grp and c != dj: return int(c)  # V52
        return -1  # V52

    @property  # V52
    def limb_chains(self):  # V52: (root, mid, end, length) of every limb: the first joints outside the trunk groups that hang from the trunk, then the heaviest child twice
        if self._lc is None:  # V52
            S = self.S; grp = set(j for g in self.groups for j in g); trunk = self.st["trunk_set"]; out = []  # V52
            for r in range(S.N):  # V52
                p = int(S.parent[r])  # V52
                if r in grp or r in trunk or r == 0 or p < 0 or not (p in grp or p in trunk): continue  # V52
                kids = lambda x: [k for k in range(S.N) if S.parent[k] == x and not S.is_end[k]] or [k for k in range(S.N) if S.parent[k] == x]  # V52
                path = [r]  # V52
                for _ in range(2):  # V52
                    ks_ = kids(path[-1])  # V52
                    if not ks_: break  # V52
                    path.append(max(ks_, key=lambda k: 1 + sum(1 for q in range(S.N) if S.anc[q, k])))  # V52
                if len(path) == 3 and not S.is_end[path[1]] and not S.is_end[path[2]]: out.append((r, path[1], path[2], float(S.rest_len[(r, path[1])] + S.rest_len[(path[1], path[2])])))  # V52
            self._lc = out  # V52
        return self._lc  # V52

    def chain(self, dj):  # V52: (root, mid, end, length) of the dragged limb: root = attach(dj), then the next two joints toward dj; None when dj is not the wrist or below it (an elbow drag has no reach)
        if dj in self._ch: return self._ch[dj]  # V52
        S = self.S; r = self.attach(dj); out = None  # V52
        if r >= 0:  # V52
            path = [dj]; p = int(S.parent[dj])  # V52
            while p >= 0 and p != r: path.append(p); p = int(S.parent[p])  # V52
            path.append(r); path = path[::-1]                                  # root ... dj  # V52
            if len(path) >= 3:  # V52
                m, e = path[1], path[2]  # V52
                out = (r, m, e, float(S.rest_len[(int(S.parent[m]), int(m))] + S.rest_len[(int(S.parent[e]), int(e))]))  # V52
        self._ch[dj] = out; return out  # V52

    def inner(self, dj, tw=False):  # V5, V6 (item 3): tw = the twist of the spine joints is cheap (a grab point or a shoulder is dragged)
        if (dj, tw) not in self.cache:  # V5  # V52
            w = self.spring * self.mass * self._mask(dj)  # V5  # V52
            c = self.attach(dj)  # V52: the trunk helps a limb only where it is efficient: a spring on the limb's root joint charges the trunk for the work it does on it (V51 charged nothing: a clavicle turned 25 deg to close 4 mm)
            if c >= 0 and self.att_w > 0: w = w.copy(); w[c] = max(w[c], self.att_w)  # V52
            inn = self.make_inner(w)  # V5, V52
            inn.hold_when_pinned = True  # V53: see the orientation hold rule in PuppetSolver.solve
            if tw and TWIST_K != 1.0 and not self.chain_like:  # V6 (item 3): the spine joints twist easier than they bend, while a grab point or a shoulder is dragged (the aim is a twist). With the ease on for every drag the head-down task T12 got 163 mm pops (lean and twist trade places) and T09 / T17 more pops, so it is off otherwise
                up_ = np.asarray(self.st.get("up", [0, 0, 1.0]), float); vert_ = lambda q: abs(float(self.S.Q[q][:, 1] @ up_)) > 0.82  # V6 (item 3): the twist ease is for a bone that stands upright (a human spine, neck, head): its twist is a turn about the vertical. On a horizontal spine (a quadruped) the twist is a roll and must stay as stiff as a bend (quadruped Q05 head pulled aside: pops 0 -> 5, 285 mm with the ease)
                for j_ in self.groups[1]:
                    if j_ in S_dof_ball(self.S) and vert_(j_): inn.twist_k[j_] = TWIST_K; inn._tw_joints.append(j_)
                nk_ = self.st.get("neck")  # V6 (item 3): the neck and the head (the first dof joints above the neck) turn easier than they nod, a nose pulled sideways turns the head
                if nk_ is not None and TWIST_K_NECK != 1.0:
                    q_ = int(nk_); k_ = 0
                    while q_ >= 0 and k_ < 2:
                        if q_ in S_dof_ball(self.S):
                            if vert_(q_): inn.twist_k[q_] = TWIST_K_NECK; inn._tw_joints.append(q_)
                            k_ += 1
                        ch_ = [c for c in range(self.S.N) if self.S.parent[c] == q_ and c in S_dof_ball(self.S)]
                        q_ = ch_[0] if len(ch_) == 1 else -1
            if self.sw_w > 0:  # V52: uniqueness: the middle joint of every limb (elbow, knee) keeps the swivel direction of the reference, weakly: no flat valley around the limb axis for the iteration to wander in
                inn.use_swivel = True; inn.swivel_constrained_only = True; inn.swivel_chains = [(r_, m_, e_) for r_, m_, e_, L_ in self.limb_chains if not self.S.is_hinge[m_]]; inn.swivel_w = self.sw_w      # a hinge knee / elbow has its swivel fixed by the hinge axis (the pinned foot orientation): the term only fights there  # V52
            self.cache[(dj, tw)] = inn  # V5, V52
        return self.cache[(dj, tw)]  # V5

    @property  # V5
    def cfg(self): return self.inner(-1).cfg  # V5
    def settings(self): return dict(preset="puppet", spring=self.spring, tol=self.tol, pin_tol=self.pin_tol, ramp=self.ramp, carry=self.carry, mmax=self.mmax, guard=self.guard, inner=self.inner(-1).settings())  # V5, V51, V52

    def _c(self, r):  # V51
        lo, hi = self.ramp; x = min(max((r - lo) / (hi - lo), 0.0), 1.0); return x * x * (3.0 - 2.0 * x)  # V51

    def _m(self, a):  # V52: stiffness multiplier of a group that takes part with share a (a <= 0.003: frozen, handled by the caller)
        return self.mfull if a >= 0.997 else self.mfull + self.m0 * (1.0 - a) / a  # V52: share of the trunk about a (a gap closing trunk takes 1 / (1 + m / m0) of what it could): a linear in a, not exponential

    def _far_from_ref(self, o, dj):  # V52: the guard only runs when the pose is far from the reference (near it there is one basin, and a touch costs nothing extra)
        return float(np.abs(o.rv - self._ref_rv).max()) > self.guard_rad if self._ref_rv is not None else True  # V52

    def _pose_at(self, like, root, rv):  # V51
        out = like.copy(); out.root = np.array(root, float); out.rv = np.array(rv, float); out.P, out.W, out.L = fk_fast(self.S, out.root, out.rv); return out  # V51

    def has_limbs_k1(self): return bool(self.st.get("has_limbs", True))  # K1

    def _hops(self, dj):  # V63 (item 2)
        """steps along the skeleton from the limited limb to every joint (0 = the part the limb hangs from: the hips for a leg, the clavicle for an arm; the dragged joint itself for a trunk drag), through the tree in both directions"""
        if dj in self._gd: return self._gd[dj]
        S = self.S; a = self.attach(dj); start = int(S.parent[a]) if a >= 0 else int(dj)
        nb = {i: [] for i in range(S.N)}
        for k in range(S.N):
            if S.parent[k] >= 0: nb[int(S.parent[k])].append(k); nb[k].append(int(S.parent[k]))
        d = np.full(S.N, -1, int); d[start] = 0; q = [start]
        while q:
            x = q.pop(0)
            for y in nb[x]:
                if d[y] < 0: d[y] = d[x] + 1; q.append(y)
        d[d < 0] = int(d.max()) + 1; self._gd[dj] = d; return d

    def _grace_share(self, dj, s0):  # V63 (item 2)
        """share (0..1) of every trunk group in the continuation: 1 for the group at the limited limb (0 steps away), else a smoothstep of the pull that starts at g_on * h and is complete at (g_on + g_full) * h mm (h = steps along the skeleton from the limb to the nearest joint of the group)"""
        d = self._hops(dj); u = self.height / 1750.0; pull = float(s0) * self.tol / u; out = []
        for g in self.groups:
            h = int(min(d[j] for j in g)) if len(g) else 0
            if h <= 0: out.append(1.0); continue
            x = min(max((pull - self.g_on * h) / (self.g_full * h), 0.0), 1.0); out.append(x * x * (3.0 - 2.0 * x))
        return out

    def _grace_spring_k(self, dj, s0):  # V63 (item 2)
        """per joint multiplier of the room spring while the limb cannot follow (s0 = how far the limb alone misses the mouse, in tolerances). A part h steps along the skeleton from the limb is held (1 + g_hold * h)-fold harder at the start of the pull and let go
        completely when the pull is g_on * h + g_full * h mm: the hips give first, then the spine, then the chest, then the neck, the arms and the head. A smoothstep: no step in the rate"""
        d = self._hops(dj); u = self.height / 1750.0; pull = float(s0) * self.tol / u; k = np.ones(self.S.N)
        for j in range(self.S.N):
            h = int(d[j])
            if h <= 0: continue
            x = min(max((pull - self.g_on * h) / (self.g_full * h), 0.0), 1.0); e = x * x * (3.0 - 2.0 * x)
            k[j] = 1.0 + self.g_hold * h * (1.0 - e)
        return k

    def frame_carry(self, dj):  # V52: {spring joint: carrier joint}. Trunk side drag (dj and all its ancestors in the trunk set): every joint below the chest is held in the chest's frame
        if dj in self._fc: return self._fc[dj]  # V52
        S = self.S; trunk = self.st["trunk_set"]; top = self.st["top"]; out = {}; ok = bool(self.carry) and top > 0  # V52
        p = int(S.parent[dj]) if dj > 0 else -1  # V52
        while ok and p >= 0:  # V52
            if p not in trunk: ok = False  # V52
            p = int(S.parent[p]) if p > 0 else -1  # V52
        if (not ok) and top > 0 and FRAME_CARRY_LIMB_ROOT and bool(self.carry) and dj > 0:  # V6 (item 3): the first joint of a limb (a shoulder) dragged: the trunk twists under it; the other limbs and the head ride in the chest's frame instead of staying in the room (arms pulled to extremes)
            p_ = int(S.parent[dj]); grp_ = set(j for g in self.groups for j in g); ok2 = True
            while p_ >= 0:
                if p_ not in trunk and p_ not in grp_: ok2 = False
                p_ = int(S.parent[p_]) if p_ > 0 else -1
            if ok2 and any(dj == r_ for r_, m_, e_, L_ in self.limb_chains): ok = True
        if ok and (dj == 0 or dj in trunk or S.parent[dj] in trunk or (FRAME_CARRY_LIMB_ROOT and any(dj == r_ for r_, m_, e_, L_ in self.limb_chains))):  # V52, V6 (item 3)
            for j in range(S.N):  # V52
                if j != top and S.anc[j, top]: out[j] = int(top)  # V52
            if self.carry_mode == "room":  # V53: the arms stay in the room (springs in the room, V5.1), the head and neck ride with the chest
                for j in list(out):  # V53
                    if any(j == r_ or S.anc[j, r_] for r_ in self.arm_roots): del out[j]  # V53
        self._fc[dj] = out; return out  # V52

    def solve(self, pose, pins, drag, ref=None, pin_rot=(), frozen=(), frozen_root=False, warm=None, lock_rv=None, lock_root=None, deadline=None, final=True, pin_rot_w=None, soft_pins=(), soft_rot=None):  # V5, V51, V52, V53
        S = self.S; dj, tgt = drag[0], drag[1]; tgt = np.asarray(tgt, float)  # V5  # V51
        tw_ = bool(len(drag) > 2 and drag[2] is not None) or any(dj == r_ for r_, m_, e_, L_ in self.limb_chains); inner = self.inner(dj, tw_)  # V6 (item 3)
        goff = (S.Q[dj] @ np.asarray(drag[2], float)) if (len(drag) > 2 and drag[2] is not None) else None  # V6 (grab point): the dragged point sits off the joint, attached to its bone
        if ref is None: ref = Reference.from_pose(pose)  # V51
        if warm is None: warm = {}  # V51
        pin_pts = []  # V5
        for pn in pins:  # V5
            c_ = pn[2] if len(pn) > 2 and pn[2] is not None else None  # V5
            pin_pts.append((pn[0], np.asarray(pn[1], float), c_))  # V5
        locks = set(int(x) for x in frozen); lock_rv = lock_rv or {}  # V51, V52
        n_mv = warm.get("n", 0); warm["n"] = n_mv + 1  # V51
        if "ref_pose" not in warm: warm["ref_pose"] = self._pose_at(pose, ref.P[0], ref.rv)  # V51: the reference pose with the root where the reference has it
        ref_pose = warm["ref_pose"]; self._ref_rv = ref_pose.rv; fcar = self.frame_carry(dj); chain = self.chain(dj)  # V52
        hit = [False]  # V52
        spring_k_ = [None]; inner.grace_zone = self.g_zone if self.graceful else 0.0  # V63 (item 2): the soft zone in front of the ball joint stops (inner solver is cached per dragged joint: set at every call, so the window can switch it)
        bend_k = None  # V61 (item 2): a point off the axis of a spine joint pulled along its swing tangent: the bend part of the spine prior is stiffened (see GRAB_BEND_K), so the torso twists instead of leaning
        if goff is not None and GRAB_BEND_K != 1.0 and dj in self.groups[1] and not self.chain_like and any(dj in g_ for g_ in inner.share_groups):  # V61 (item 2): only where a share rule couples the spine joints (the failure: equal bends over 3 joints have a long combined lever, lean beats twist); a spine of independent joints (the plain rig) already twisted (50 deg, lean 7.6) and reached the mouse (miss 3.3 mm, 57 mm with the stiffening)
            up_ = np.asarray(self.st.get("up", [0, 0, 1.0]), float); p0_ = ref.P[dj] + ref.W[dj] @ goff; r_ = p0_ - ref.P[dj]; r_ = r_ - (r_ @ up_) * up_; rn_ = float(np.linalg.norm(r_)); dl_ = tgt - p0_; dn_ = float(np.linalg.norm(dl_))
            if rn_ > 1e-9 and dn_ > 1e-9:
                tan_ = np.cross(up_, r_ / rn_); cs_ = abs(float(dl_ @ tan_)) / dn_; sm_ = lambda x: (lambda y: y * y * (3.0 - 2.0 * y))(min(max(x, 0.0), 1.0))
                s_ = sm_((cs_ - GRAB_TAN_LO) / (GRAB_TAN_HI - GRAB_TAN_LO)) * sm_((rn_ / self.height - GRAB_R0) / GRAB_R0)
                if s_ > 1e-4:
                    bend_k = np.ones(S.N)
                    for j_ in self.groups[1]: bend_k[j_] = 1.0 + (GRAB_BEND_K - 1.0) * s_

        def shortfall(o):  # V51
            miss = float(np.linalg.norm((o.P[dj] if goff is None else o.P[dj] + o.W[dj] @ goff) - tgt))  # V5  # V51  # V6 (grab point)
            pe = max([float(np.linalg.norm(((o.P[j] + c_[1] * (o.P[c_[0]] - o.P[j])) if c_ is not None else o.P[j]) - p)) for j, p, c_ in pin_pts], default=0.0)  # V5  # V51
            rp = pe / self.pin_tol  # V51: a pin is hard: its miss counts on a narrower ramp (from ramp[0] to pin_ramp_hi pin tolerances) than the drag's
            if rp > self.ramp[0]: rp = self.ramp[0] + (rp - self.ramp[0]) * (self.ramp[1] - self.ramp[0]) / (self.pin_ramp_hi - self.ramp[0])  # V51
            return max(miss / self.tol, rp)  # V51

        leg_drag = False  # V53: the dragged joint belongs to a limb that hangs from the hips group (a leg)
        if LEG_SOFT:  # V53
            ar_ = self.attach(dj); leg_drag = bool(ar_ >= 0 and int(S.parent[ar_]) in set(self.groups[2]))  # V53
        limb_pinned = False  # V53: a pinned joint on the chain between the dragged joint and the trunk
        if LIMB_PIN and chain is not None and dj not in self.st["trunk_set"]:  # V53
            pj_ = set(int(p_[0]) for p_ in pin_pts); p_ = int(S.parent[dj])  # V53
            while p_ >= 0 and p_ not in self.st["trunk_set"] and p_ not in set(g_ for gr_ in self.groups for g_ in gr_):  # V53
                if p_ in pj_: limb_pinned = True  # V53
                p_ = int(S.parent[p_])  # V53

        def pin_ratio(o):  # V53: the worst pin miss in pin tolerances
            return max([float(np.linalg.norm(((o.P[j] + c_[1] * (o.P[c_[0]] - o.P[j])) if c_ is not None else o.P[j]) - p)) for j, p, c_ in pin_pts], default=0.0) / self.pin_tol  # V53

        def fixed(kmax):  # V52: joints (and the root) that do not move in the problem with the first kmax groups free: the later groups and the locks, at the reference (or where the lock was captured)
            fz = set(j for g in self.groups[kmax:] for j in g if j != dj) | locks; return fz, bool((kmax <= 2 and dj != 0) or frozen_root)  # V52

        def patch(like, fz, froot):  # V52: a start pose whose frozen joints have their defined values (the previous result may come from a problem with other frozen joints)
            rv = like.rv.copy(); root = like.root.copy()  # V52
            for j in fz: rv[j] = lock_rv[j] if j in lock_rv else ref_pose.rv[j]  # V52
            if froot: root = np.array(lock_root, float) if lock_root is not None else ref_pose.root.copy()  # V52
            return self._pose_at(like, root, rv)  # V52

        def run(key, kmax, ks=None, rk=0.0, start=None, cold=False):  # V52: the minimiser with the first kmax groups free (finite stiffness ks per group), the rest frozen
            fz, froot = fixed(kmax); kscale = None  # V52
            if ks or self.hinge_k != 1.0:  # V52
                kscale = np.ones(S.N)  # V52
                if self.hinge_k != 1.0:  # V52
                    if chain is not None: kscale[chain[1]] = self.hinge_k      # the elbow and knee of the dragged limb (a ball joint in some maps)  # V52
                for g_, m_ in (ks or {}).items():  # V52
                    for j in self.groups[g_]:  # V52
                        if DJ_EXEMPT and j == dj: continue  # V6 (items 2, 3): the dragged joint keeps its own prior
                        kscale[j] = m_  # V52
            w_ = warm.get(key); w_ = w_[1] if (w_ is not None and w_[0] == n_mv - 1 and not cold) else None      # V52: the same problem's result of the move before, if it ran then (an older one is too far away); cold: from the reference
            if cold: start = ref_pose  # V52
            st0 = patch(w_ if w_ is not None else (start if start is not None else ref_pose), fz, froot)  # V52
            kw = dict(straight_chains=self.limb_chains, straight_k=self.straight_k, straight_e0=self.straight_e0, soft_reach=self.soft_reach, reach_k=self.reach_k, reach_chain=chain, ref=ref, pin_rot=pin_rot, pin_rot_w=pin_rot_w, frozen=sorted(fz), frozen_root=froot, carry=self.carry, tol=(self.solve_tol_final if final else self.solve_tol), stop_rel=(self.stop_rel_final if final else None), dcost=(self.dcost_final if final else None), lam0=warm.get(("lam", key)), max_iter=self.max_iter, kscale=kscale, root_k=rk, frame_carry=fcar or None, deadline=deadline, carry_mode=self.carry_mode, arm_roots=self.arm_roots, soft_pins=soft_pins, soft_rot=soft_rot, bend_k=bend_k, no_share=bool(HIPS_NOSHARE and dj in self.groups[2] and any(int(p_[0]) in self.groups[1] for p_ in pin_pts)), chest_free=bool(dj in self.groups[1] and (CHEST_ALWAYS or any(int(p_[0]) in self.groups[2] for p_ in pin_pts))))  # V52, V53, V61 (items 2, 3)
            if self.graceful and spring_k_[0] is not None and key == "F": kw["spring_k"] = spring_k_[0]  # V63 (item 2): graceful limits: only the solve with the trunk free
            if key == "F" and PIN_HARD != 1.0 and ELASTIC[0] > 0.0 and pin_pts: kw["pin_mult"] = PIN_HARD   # V611 (R-S3): pins stay exact when the trunk is free (Elastic > 0)
            o = inner.solve(st0, pins, drag, **kw)  # V52
            if self.guard and final and not hit[0] and not o.info.get("deadline_hit") and self._far_from_ref(o, dj):  # V52: guard (only for the solve at the target itself, the tight one): the same problem solved from the reference pose; the lower cost wins (two minima: the warm start may have found the other one)
                kw2 = dict(kw); kw2["lam0"] = None; o2 = inner.solve(patch(ref_pose, fz, froot), pins, drag, **kw2)  # V52
                if o2.info["cost"] < o.info["cost"] - self.guard_margin * (1.0 + o.info["cost"]): o = o2; self.n_guard += 1  # V52
            warm[("lam", key)] = min(o.info["lam"], 1.0); warm[key] = (n_mv, o); hit[0] = hit[0] or bool(o.info.get("deadline_hit")); return o  # V52

        if self.fixed_k is not None:  # V52 (experiment): one problem, finite trunk stiffness always, no thresholds
            ks = {0: self.fixed_k[0], 1: self.fixed_k[1], 2: self.fixed_k[2]}  # V52
            F = run("F", 3, ks=ks, rk=inner.mu * self.fixed_k[3]); self.stage_used.append(1); self.complete = not hit[0]  # V52
            self.last = dict(shortfall=[shortfall(F)], participation=[], stage=1, iters=[F.iters], rejected=[F.info["rejected"]], complete=self.complete)  # V52
            F = F.copy(); F.iters = sum(self.last["iters"]); return F  # V52
        if self.cont:  # V52: ONE scalar continuation. a = ramp(shortfall of the limb-only solution); the trunk groups then have the compliance 1/m = a / m_lo + (1 - a) / m_hi (a = 0: frozen, a = 1: the plain finite stiffness m_lo)
            chain_ok_k1 = bool(PRIORITY and dj not in self.st["trunk_set"] and self.has_limbs_k1())  # K1: a limb joint (not a trunk joint) of a body with limbs  # L1 (item 1): no attach(dj) >= 0 here any more: the limb root itself (thigh, clavicle) is a limb drag too, K1P.arm_or_leg decides (attach / limb_root)
            if chain_ok_k1:  # RK1 (finding 6): only an arm or a leg (on Rigify the head counts as a limb of the neck; K1 ran there and the head drag T12 missed the mouse by 45 mm at release instead of 6.5)
                import solve_priority as K1P
                chain_ok_k1 = K1P.arm_or_leg(self, dj) and (K1P.strength_on() or K1P.level_active(warm, n_mv))   # L1 (item 3): strength 0 = the old solver, nothing of the level solve runs; but a drag that the level solve already has keeps it (its loosest setting): handing the pose back to the old solver in the middle of a drag popped the head by 200-400 mm
            X = run(("X", 0), 0); s0 = shortfall(X); a0 = self._c(s0); its = [X.iters]; rej = [X.info["rejected"]]; ss = [s0]; a = []; k = 0  # V52
            if LIMB_PIN and a0 > 0.003 and limb_pinned and pin_ratio(X) < LIMB_PIN_OK: a0 = 0.0  # V53: a pin on the dragged limb between the dragged joint and the trunk (elbow pinned, hand dragged): the trunk has nothing to contribute, and it is held at the reference
            el_ = _elastic_shape(_elastic_now())  # V611 (R-S5): re-read at every solve   # V611 (G4): shaped so the response along the slider is even
            if el_ > 0.0 and not limb_pinned: a0 = max(a0, el_)  # V611 (A4): body elastic: the trunk groups share the pull from the first millimetre with at least this share (a0 = 1: the plain finite stiffness of every group, the whole body as elastic as the early puppets); 0 = unchanged. A pinned limb keeps its rule (nothing to give)
            k1_exit = False  # RK1 (finding 1): the limb alone can follow again, but the level solve had the drag the move before and its pose is still away from X: it keeps the drag (the trunk comes home) instead of a jump to X
            if PRIORITY and chain_ok_k1 and a0 <= 0.003:
                import solve_priority as K1P
                wx_ = warm.get("PF"); k1_exit = bool(wx_ is not None and wx_[0] == n_mv - 1 and float(np.linalg.norm(wx_[1].P - X.P, axis=1).max()) > K1P.RK_EXIT_MM * self.height / 1750.0)
            if a0 <= 0.003 and not k1_exit: F = X  # V52  # RK1 (finding 1): and not k1_exit
            else:  # V52
                mlo = self.m_lo_leg if leg_drag else self.m_lo  # V53: a leg joint is dragged: the hips and the body position are the soft groups (a knee is at a fixed distance from the hip joint: only the hips can bring it to the mouse, V5.2 bent the spine instead: knee 4 to 13 mm short, chest 62 to 142 mm)
                if el_ > 0.0 and ELASTIC_SOFT > 0.0 and not limb_pinned: mlo = tuple(float(m_) / (1.0 + ELASTIC_SOFT * el_) for m_ in mlo)  # V611 (I3): Elastic also makes the trunk cheaper to bend (see ELASTIC_SOFT); the pins keep their hard weight (PIN_HARD) so they stay exact
                comp = lambda m_lo: 1.0 / (a0 / m_lo + (1.0 - a0) / self.m_hi)  # V52
                ks = {0: comp(mlo[0]), 1: comp(mlo[1]), 2: comp(mlo[2])}; k = 3; a = [a0]  # V52  # V53
                rk_ = inner.mu * comp(mlo[3])  # V63 (item 2): the body position stiffness (was written inline in the call below)
                if PRIORITY and chain_ok_k1:  # K1: a limb drag past the reach of the limb: levels (pins > drag > body stays put, far parts first) instead of the weighted sum; the limb-only solve X above is unchanged and still gives s0 and a0
                    import solve_priority as K1P
                    w_ = warm.get("PF"); latched_ = w_ is not None and w_[0] == n_mv - 1  # RK1 (finding 6): the level solve ran for the move before: it keeps the drag (no switching between the two solvers while the trunk is needed)
                    if not latched_ and not K1P.gate_open(self, inner, X, ref, dj, tgt, s0 * self.tol): chain_ok_k1 = False  # RK1 (finding 6): no joint of the limb at a stop, or a plain over-reach: the old solver below, untouched
                if PRIORITY and chain_ok_k1:  # K1
                    wf_ = warm.get("F"); st_k1 = w_[1] if latched_ else (wf_[1] if (wf_ is not None and wf_[0] == n_mv - 1) else X)  # RK1 (finding 6): taking over from the old solver: start from the pose it showed, not from X (no jump at the hand-over)
                    st_k1 = patch(st_k1, locks, bool(frozen_root))
                    F = K1P.level_solve(self, inner, st_k1, pin_pts, drag, ref, pin_rot, pin_rot_w, locks, bool(frozen_root), soft_pins, soft_rot, a0, dj, goff, deadline, final, ref_pose, state=warm, entry=not latched_)  # RK1 (finding 3): warm carries the damping  # L1 (item 3): entry = the first call after the old solver (tight caps when the strength is below 1)
                    warm["PF"] = (n_mv, F); hit[0] = hit[0] or bool(F.info.get("deadline_hit")); its.append(F.iters); rej.append(0); ss.append(shortfall(F))
                    self.stage_used.append(k + 1); self.complete = not hit[0]
                    self.last = dict(shortfall=ss, participation=a, stage=k + 1, iters=its, rejected=rej, complete=self.complete)
                    F = F.copy(); F.iters = sum(its); return F
                if self.graceful and (self.g_share or self.g_hold > 0):  # V63 (item 2): every trunk group joins by its own share: the groups nearest to the limited limb at once, the others later and later (steps along the skeleton), and the room springs of the far parts let go in the same order
                    eg = self._grace_share(dj, s0) if self.g_share else [1.0, 1.0, 1.0]; compg = lambda g_, m_lo: 1.0 / (a0 * eg[g_] / m_lo + (1.0 - a0 * eg[g_]) / self.m_hi)
                    ks = {0: compg(0, mlo[0]), 1: compg(1, mlo[1]), 2: compg(2, mlo[2])}; rk_ = inner.mu * compg(2, mlo[3]); spring_k_[0] = self._grace_spring_k(dj, s0) if self.g_hold > 0 else None
                F = run("F", 3, ks=ks, rk=rk_, start=X); its.append(F.iters); rej.append(F.info["rejected"]); ss.append(shortfall(F))  # V52  # V53  # V63 (item 2): rk_ (was inline)
                if self.rescue and final and ss[-1] > self.rescue_s and not hit[0]:  # V52: rescue: the solve ended far from the target; the same problem from the reference pose; taken only if it misses less than half as much (a flat valley or a target out of reach gives no switch, so no jump)
                    Fa = run("F", 3, ks=ks, rk=inner.mu * comp(self.m_lo[3]), cold=True); sa = shortfall(Fa)  # V52
                    if sa < 0.5 * ss[-1] and (ss[-1] - sa) * self.tol > self.rescue_mm * self.height / 1750.0: F = Fa; ss.append(sa); self.n_rescue += 1  # V52
                    else: warm["F"] = (n_mv, F)  # V52  # V52
            self.stage_used.append(k + 1); self.complete = not hit[0]  # V52
            self.last = dict(shortfall=ss, participation=a, stage=k + 1, iters=its, rejected=rej, complete=self.complete)  # V52
            if DEBUG_LOG is not None: DEBUG_LOG.append(dict(n=n_mv, ss=[round(x, 2) for x in ss], a=[round(x, 3) for x in a], its=its))  # V52
            F = F.copy(); F.iters = sum(its); return F  # V52
        X = run(("X", 0), 0); s = shortfall(X); ss = [s]; xs = [X]; its = [X.iters]; rej = [X.info["rejected"]]; a = []  # V52
        k = 0  # V52
        while k < 3:  # V52: group k+1 joins with the share ramp(shortfall of the solution without it)
            ak = self._c(ss[-1])  # V52
            if ak <= 0.003: break  # V52
            k += 1; a.append(ak)  # V52
            if True:  # V52
                Xk = run(("X", k), k, start=xs[-1]); xs.append(Xk); ss.append(shortfall(Xk)); its.append(Xk.iters); rej.append(Xk.info["rejected"])  # V52
        # k groups take part; a[g] = their shares. Whole shares only (a >= 0.997 for all but the last)? then the pose is the last X, else one problem with finite stiffness V52
        if k == 0: F = xs[0]  # V52
        else:  # V52
            full = all(x >= 0.997 for x in a)  # V52
            # a group beyond the first only takes part when the one before could not close the gap: its share a[g] comes from ss[g] V52
            if full: F = xs[k]  # V52
            else:  # V52
                ks = {g: self._m(a[g]) for g in range(k)}  # V52
                rk = inner.mu * (ks[2] - 1.0) if k == 3 else 0.0  # V52: the body position is held with the weight of the prior of group 3
                F = run("F", k, ks=ks, rk=rk, start=xs[k])  # V52
                its.append(F.iters); rej.append(F.info["rejected"])  # V52
        r = shortfall(F); ss.append(r)  # V52
        self.stage_used.append(k + 1); self.complete = not hit[0]  # V52
        self.last = dict(shortfall=ss, participation=a, stage=k + 1, iters=its, rejected=rej, shortfall_X=ss[:len(xs)], complete=self.complete)  # V5, V51, V52
        if DEBUG_LOG is not None: DEBUG_LOG.append(dict(n=n_mv, ss=[round(x, 2) for x in ss], a=[round(x, 3) for x in a], k=k, its=its, rej=rej, cost=[round(float(o.info.get("cost", 0)), 6) for o in ([F] if k == 0 else xs + [F])], capped=[bool(o.info.get("capped")) for o in xs + [F]]))  # V52
        F = F.copy() if F is not None else F; F.iters = sum(its); return F  # V52
