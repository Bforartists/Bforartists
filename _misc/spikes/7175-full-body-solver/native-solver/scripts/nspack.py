"""Pack the complete input and output of one PuppetSolver.solve call into plain arrays (neutral format), and rebuild a solver + call from those arrays alone (replay).
Only what solve() reads is packed. Anything the packer does not know raises, so a silently missing input is impossible."""
import math, numpy as np

GLOBALS = ["NPASS", "STOP_KEEP", "STOP_ABS", "EXPAND", "EXPAND_RHO", "EXPAND_MAX", "SOFT_LIMITS", "STOP_ROW_W", "HOLD_SKIP_SHARED", "HOLD_DRAGGED_W", "SHARED_DRAG", "CHEST_HOLD_W", "CHEST_SHARE", "STOP_REL", "DCOST_TOL", "SW_SKIP_PINNED",
           "LIMIT_MODE", "LIMIT_W", "LIMIT_W_HINGE"]
KIND_CODE = {"ball": 0, "hinge": 1, "fixed": 2, "tip": 3}
LIM_MODE = {"v53": 0, "stops": 1, "stopsc": 2, "stopsr": 3, "hinge": 4, "soft": 5}
CARRY = {"rigid": 0, "hang": 1, "room": 2}
SHARED = {"noshare": 0, "nohold": 1, "off": 2}
KNOWN_KW = {"pin_rot", "frozen", "frozen_root", "pin_rot_w", "carry", "tol", "lam0", "max_iter", "prior_to", "prior_w", "kscale", "root_k", "frame_carry", "deadline", "soft_reach", "reach_k", "reach_chain", "straight_chains", "straight_k",
            "straight_e0", "stop_rel", "dcost", "carry_mode", "arm_roots", "soft_pins", "soft_rot", "bend_k", "no_share", "chest_free"}


def pack_globals(SP):
    d = {}
    for g in GLOBALS:
        v = getattr(SP, g)
        if isinstance(v, str): v = {"SHARED_DRAG": SHARED, "LIMIT_MODE": LIM_MODE}[g][v]
        d["g." + g] = v
    return d


def pack_skeleton(S, sid):
    d = dict(sid=sid, N=S.N, parent=S.parent, P0=S.P0, Q=S.Q, kind=[KIND_CODE[k] for k in S.kind], hinge_axis_loc=S.hinge_axis_loc, lo=S.lo, hi=S.hi, hlo=S.hlo, hhi=S.hhi, anc=S.anc)
    rj = [j for j in S.rules]
    d["rules_j"] = np.array(rj, int); d["rules_A"] = np.array([S.rules[j][0] for j in rj]).reshape(-1, 3, 3); d["rules_lo"] = np.array([S.rules[j][1] for j in rj]).reshape(-1, 3)
    d["rules_hi"] = np.array([S.rules[j][2] for j in rj]).reshape(-1, 3); d["rules_act"] = np.array([S.rules[j][3] for j in rj]).reshape(-1, 3)
    return d


def _ragged(prefix, lists, dtype=int):
    flat = [x for l in lists for x in l]; off = [0]
    for l in lists: off.append(off[-1] + len(l))
    return {prefix + "_flat": np.array(flat, dtype), prefix + "_off": np.array(off, int)}


def pack_call(SP, sol, sid, pose, pins, drag, ref, kw, out, dt_s):
    S = sol.S; d = {"sid": sid}
    bad = set(kw) - KNOWN_KW
    if bad: raise KeyError("unknown solve kwargs %s" % bad)
    # ---- solver instance
    cfg = sol.cfg
    d["s.prior_press"] = sol.prior == "press"; d["s.orient_ref_press"] = sol.orient_ref == "press"
    for a in ("w_pin", "w_drag", "orient_w", "mu", "lam_min", "lam_max", "max_iter", "tol", "drag_clamp", "hold_w", "share_w", "swivel_w", "limit_w", "limit_w_hinge", "root_w", "ori_w", "hpos_w", "dir_w", "reach_margin"):
        d["s." + a] = float(getattr(sol, a))
    d["s.hinge_prior"] = bool(sol.hinge_prior); d["s.use_rules"] = bool(sol.use_rules); d["s.use_stiff"] = bool(sol.use_stiff); d["s.hold_dragged"] = bool(sol.hold_dragged)
    d["s.hold_when_dragged"] = bool(sol.hold_when_dragged); d["s.hold_when_pinned"] = bool(getattr(sol, "hold_when_pinned", False)); d["s.use_share"] = bool(sol.use_share); d["s.use_swivel"] = bool(sol.use_swivel)
    d["s.swivel_constrained_only"] = bool(getattr(sol, "swivel_constrained_only", False)); d["s.soft"] = bool(sol.soft); d["s.lim_mode"] = LIM_MODE[sol.lim_mode]
    d["s.has_pos_spring"] = sol.pos_spring is not None; d["s.pos_spring"] = sol.pos_spring if sol.pos_spring is not None else np.zeros(S.N)
    d["s.k_all"] = sol.k_all; d["s.kcol"] = sol.kcol; d["s.twist_k"] = sol.twist_k
    d["s.orient_joints"] = np.array(sorted(sol.orient_joints), int); d["s.hold_joints"] = np.array(sol.hold_joints, int); d["s.tw_joints"] = np.array(sol._tw_joints, int)
    d.update(_ragged("s.share_groups", sol.share_groups)); d["s.swivel_chains"] = np.array(sol.swivel_chains, int).reshape(-1, 3)
    d["s.cost_clamped"] = bool(cfg["cost_clamped"])
    if sol.reach_margin > 0 or sol.dir_w > 0 or sol.ori_w > 0 or sol.hpos_w > 0: d["unsupported"] = 1
    # ---- skeleton parts that can change between calls
    d["off"] = S.off; d["rest_len"] = np.array([0.0] + [S.rest_len[(int(S.parent[j]), j)] for j in range(1, S.N)])
    # ---- call arguments
    d["root"] = pose.root; d["rv"] = pose.rv
    if ref is None: ref = type("R", (), dict(rv=pose.rv, W=pose.W, P=pose.P))
    d["ref_rv"] = ref.rv; d["ref_W"] = ref.W; d["ref_P"] = ref.P
    d["n_pins"] = len(pins); d["pins_j"] = np.array([int(p[0]) for p in pins], int); d["pins_xyz"] = np.array([np.asarray(p[1], float) for p in pins]).reshape(-1, 3)
    d["pins_hasc"] = np.array([len(p) > 2 and p[2] is not None for p in pins], bool); d["pins_c"] = np.array([[p[2][0], p[2][1]] if (len(p) > 2 and p[2] is not None) else [0, 0.0] for p in pins], float).reshape(-1, 2)
    d["has_drag"] = drag is not None
    if drag is not None:
        d["drag_j"] = int(drag[0]); d["drag_xyz"] = np.asarray(drag[1], float); d["has_grab"] = bool(len(drag) > 2 and drag[2] is not None); d["drag_grab"] = np.asarray(drag[2], float) if d["has_grab"] else np.zeros(3)
    d["pin_rot"] = np.array([int(j) for j in kw.get("pin_rot", ())], int)
    prw = kw.get("pin_rot_w") or {}; d["prw_j"] = np.array(list(prw), int); d["prw_W"] = np.array([np.asarray(prw[j], float) for j in prw]).reshape(-1, 3, 3)
    d["frozen"] = np.array([int(j) for j in kw.get("frozen", ())], int); d["frozen_root"] = bool(kw.get("frozen_root", False)); d["carry"] = bool(kw.get("carry", False))
    d["has_tol"] = kw.get("tol") is not None; d["tol"] = float(kw["tol"]) if kw.get("tol") is not None else 0.0
    d["has_lam0"] = kw.get("lam0") is not None; d["lam0"] = float(kw["lam0"]) if kw.get("lam0") is not None else 0.0
    d["has_max_iter"] = kw.get("max_iter") is not None; d["max_iter_arg"] = int(kw["max_iter"]) if kw.get("max_iter") is not None else 0
    d["has_stop_rel"] = kw.get("stop_rel") is not None; d["stop_rel"] = float(kw["stop_rel"]) if kw.get("stop_rel") is not None else 0.0
    d["has_dcost"] = kw.get("dcost") is not None; d["dcost"] = float(kw["dcost"]) if kw.get("dcost") is not None else 0.0
    if kw.get("prior_to") is not None: d["unsupported"] = 1
    d["has_kscale"] = kw.get("kscale") is not None; d["kscale"] = np.asarray(kw["kscale"], float) if kw.get("kscale") is not None else np.ones(S.N)
    d["root_k"] = float(kw.get("root_k", 0.0)); d["no_share"] = bool(kw.get("no_share", False)); d["chest_free"] = bool(kw.get("chest_free", False))
    fcar = kw.get("frame_carry") or {}; d["fc_j"] = np.array(list(fcar), int); d["fc_c"] = np.array([fcar[j] for j in fcar], int)
    d["carry_mode"] = CARRY[kw.get("carry_mode", "rigid")]; d["arm_roots"] = np.array(list(kw.get("arm_roots", ())), int)
    sp = list(kw.get("soft_pins") or ()); d["sp_j"] = np.array([int(p[0]) for p in sp], int); d["sp_pt"] = np.array([np.asarray(p[1], float) for p in sp]).reshape(-1, 3)
    d["sp_hasc"] = np.array([p[2] is not None for p in sp], bool); d["sp_c"] = np.array([[p[2][0], p[2][1]] if p[2] is not None else [0, 0.0] for p in sp], float).reshape(-1, 2); d["sp_s"] = np.array([float(p[3]) for p in sp], float)
    sr = kw.get("soft_rot") or {}; d["sr_j"] = np.array(list(sr), int); d["sr_W"] = np.array([np.asarray(sr[j][0], float) for j in sr]).reshape(-1, 3, 3); d["sr_s"] = np.array([float(sr[j][1]) for j in sr], float)
    d["has_bend_k"] = kw.get("bend_k") is not None; d["bend_k"] = np.asarray(kw["bend_k"], float) if kw.get("bend_k") is not None else np.ones(S.N)
    if (kw.get("straight_k", 0) or 0) > 0 or (kw.get("soft_reach", 0) or 0) > 0: d["unsupported"] = 1
    d["deadline_given"] = kw.get("deadline") is not None
    # ---- output
    d["o.root"] = out.root; d["o.rv"] = out.rv; d["o.P"] = out.P; d["o.W"] = out.W; d["o.iters"] = int(out.iters)
    for k in ("capped", "deadline_hit"): d["o." + k] = bool(out.info[k])
    d["o.rejected"] = int(out.info["rejected"]); d["o.active_set_passes"] = int(out.info["active_set_passes"]); d["o.cost"] = float(out.info["cost"]); d["o.lam"] = float(out.info["lam"])
    d["py_solve_s"] = float(dt_s)
    return d


# ------------------------------------------------------------------------------------------------ replay (Python side, from the arrays alone)
def build_skeleton(SG, d):
    """SkelGen subclass instance filled from the skeleton record only"""
    s = SG.__new__(SG); N = int(d["N"]); s.N = N; s.parent = d["parent"].astype(int); s.P0 = d["P0"]; s.Q = d["Q"]
    kinds = ["ball", "hinge", "fixed", "tip"]; s.kind = [kinds[k] for k in d["kind"]]
    s.names = ["j%d" % i for i in range(N)]; s.idx = {n: i for i, n in enumerate(s.names)}
    s.is_end = np.array([k == "tip" for k in s.kind]); depth = np.zeros(N, int)
    for i in range(1, N): depth[i] = depth[s.parent[i]] + 1
    s.depth = depth; s.levels = [np.where(depth == k)[0] for k in range(depth.max() + 1)]
    s.dof_joints = [i for i, k in enumerate(s.kind) if k in ("ball", "hinge")]; s.is_hinge = np.array([k == "hinge" for k in s.kind]); s.kind_ball = np.array([k == "ball" for k in s.kind])
    s.hinge_axis_loc = d["hinge_axis_loc"]; s.lo = d["lo"]; s.hi = d["hi"]; s.hlo = d["hlo"]; s.hhi = d["hhi"]; s.anc = d["anc"].astype(bool)
    s.rules = {int(j): (d["rules_A"][i], d["rules_lo"][i], d["rules_hi"][i], d["rules_act"][i].astype(bool), {}) for i, j in enumerate(d["rules_j"])}
    s.dof_mask = np.zeros(N, bool); s.dof_mask[s.dof_joints] = True; s.total_dof = 3 + sum(1 if s.is_hinge[j] else 3 for j in s.dof_joints)
    return s


def set_globals(SP, d):
    for g in GLOBALS:
        v = d["g." + g]; cur = getattr(SP, g)
        if isinstance(cur, str):
            inv = {"SHARED_DRAG": {v_: k_ for k_, v_ in SHARED.items()}, "LIMIT_MODE": {v_: k_ for k_, v_ in LIM_MODE.items()}}[g]; setattr(SP, g, inv[int(v)])
        elif isinstance(cur, bool): setattr(SP, g, bool(v))
        elif isinstance(cur, int): setattr(SP, g, int(v))
        else: setattr(SP, g, float(v))


def build_solver(SP, S, d):
    """a PuppetSolver for skeleton stub S from the arrays alone (constructor derives the column maps from S; every attribute solve() reads is then set from the dump)"""
    N = S.N; S.off = d["off"].copy(); S.rest_len = {(int(S.parent[j]), j): float(d["rest_len"][j]) for j in range(1, N)}
    g = lambda k: d["s." + k].item(); gb = lambda k: bool(d["s." + k])
    ps = d["s.pos_spring"] if gb("has_pos_spring") else None
    sol = SP.PuppetSolver(S, preset="press_e", w_pin=g("w_pin"), w_drag=g("w_drag"), orient_w=g("orient_w"), mu=g("mu"), lam_min=g("lam_min"), lam_max=g("lam_max"), max_iter=int(g("max_iter")), tol=g("tol"), drag_clamp=g("drag_clamp"),
                          orient_joints=[int(x) for x in d["s.orient_joints"]], stiffness=d["s.k_all"], hold_joints=[int(x) for x in d["s.hold_joints"]], hold_w=g("hold_w"), share_groups=[[int(x) for x in d["s.share_groups_flat"][d["s.share_groups_off"][i]:d["s.share_groups_off"][i + 1]]] for i in range(len(d["s.share_groups_off"]) - 1)],
                          share_w=g("share_w"), swivel_chains=[tuple(int(x) for x in c) for c in d["s.swivel_chains"]], swivel_w=g("swivel_w"), pos_spring=ps)
    sol.prior = "press" if gb("prior_press") else "rest"; sol.orient_ref = "press" if gb("orient_ref_press") else "rest"; sol.hinge_prior = gb("hinge_prior"); sol.use_rules = gb("use_rules"); sol.use_stiff = gb("use_stiff")
    sol.hold_dragged = gb("hold_dragged"); sol.hold_when_dragged = gb("hold_when_dragged"); sol.hold_when_pinned = gb("hold_when_pinned"); sol.use_share = gb("use_share"); sol.use_swivel = gb("use_swivel"); sol.swivel_constrained_only = gb("swivel_constrained_only")
    for a in ("dir_w", "root_w", "ori_w", "hpos_w", "reach_margin", "limit_w", "limit_w_hinge"): setattr(sol, a, g(a))
    inv = {v: k for k, v in LIM_MODE.items()}; sol.soft = gb("soft"); sol.lim_mode = inv[int(g("lim_mode"))]; sol._stop_b = sol.lim_mode in ("stops", "stopsc", "stopsr"); sol._stop_h = sol.lim_mode in ("stops", "stopsc", "stopsr", "hinge")
    sol.twist_k = d["s.twist_k"].copy(); sol._tw_joints = [int(x) for x in d["s.tw_joints"]]; sol.cfg["cost_clamped"] = gb("cost_clamped"); sol.k_all = d["s.k_all"]; sol.kcol = d["s.kcol"].copy()
    return sol


def build_args(SP, d, use_iters_as_max=True):
    """(args, kwargs) of solve() from the arrays alone. A solve that the wall clock deadline cut is replayed with max_iter = the iterations it did (same state, no clock)"""
    from skel_gen import Pose
    ref = SP.Reference(d["ref_rv"].copy(), d["ref_W"].copy(), d["ref_P"].copy())
    pins = []
    for i in range(int(d["n_pins"])):
        pins.append((int(d["pins_j"][i]), d["pins_xyz"][i].copy(), (int(d["pins_c"][i][0]), float(d["pins_c"][i][1])) if d["pins_hasc"][i] else None))
    drag = None
    if d["has_drag"]: drag = (int(d["drag_j"]), d["drag_xyz"].copy()) + ((d["drag_grab"].copy(),) if d["has_grab"] else ())
    kw = dict(ref=ref, pin_rot=[int(x) for x in d["pin_rot"]], pin_rot_w=({int(j): d["prw_W"][i].copy() for i, j in enumerate(d["prw_j"])} or None), frozen=[int(x) for x in d["frozen"]], frozen_root=bool(d["frozen_root"]), carry=bool(d["carry"]),
              tol=(d["tol"].item() if d["has_tol"] else None), lam0=(d["lam0"].item() if d["has_lam0"] else None), max_iter=(int(d["max_iter_arg"]) if d["has_max_iter"] else None), stop_rel=(d["stop_rel"].item() if d["has_stop_rel"] else None),
              dcost=(d["dcost"].item() if d["has_dcost"] else None), kscale=(d["kscale"].copy() if d["has_kscale"] else None), root_k=d["root_k"].item(), frame_carry=({int(j): int(d["fc_c"][i]) for i, j in enumerate(d["fc_j"])} or None),
              carry_mode={v: k for k, v in CARRY.items()}[int(d["carry_mode"])], arm_roots=[int(x) for x in d["arm_roots"]],
              soft_pins=[(int(j), d["sp_pt"][i].copy(), ((int(d["sp_c"][i][0]), float(d["sp_c"][i][1])) if d["sp_hasc"][i] else None), float(d["sp_s"][i])) for i, j in enumerate(d["sp_j"])],
              soft_rot={int(j): (d["sr_W"][i].copy(), float(d["sr_s"][i])) for i, j in enumerate(d["sr_j"])}, bend_k=(d["bend_k"].copy() if d["has_bend_k"] else None), no_share=bool(d["no_share"]), chest_free=bool(d["chest_free"]))
    if d["deadline_given"] and bool(d["o.deadline_hit"]) and use_iters_as_max: kw["max_iter"] = int(d["o.iters"])
    pose = Pose.__new__(Pose); pose.root = d["root"].copy(); pose.rv = d["rv"].copy(); N = d["rv"].shape[0]; pose.P = np.zeros((N, 3)); pose.W = np.zeros((N, 3, 3)); pose.L = np.zeros((N, 3, 3)); pose.iters = 0; pose.info = {}
    return (pose, pins, drag), kw
