# REVIEW: the review's own tests for the ARP light biped. exec'd at the end of rvw_rev.py (every name of the harness is visible: R, S, B, SOLV, MODE, run_drag, summarize, pops,
# hand_events, smooth, evs, pinspec, pin_shorts, mesh_world, reset, CAPS, RES, OPT, MM, FWD, UP, RIGHT, LEFT, geo, limbs_state ...). Same call pattern as the tester's harness:
# mouse events every 16.7 ms, step() per coalesced event, settle()/polish() from the 8 ms timer, release(250); every shown frame measured on the evaluated rig.
import math as _m
from mathutils import Euler as _Eu, Quaternion as _Q, Matrix as _Mx

FEET = [("footL", "both"), ("footR", "both")]


def _cap(key, X0, X1, P1, tgt=None, pins=()):
    d = dict(X0=X0, X1=X1, P1=np.asarray(P1, float) / MM / 1000.0, pins=np.array([B.j(s) for s in pins] or [-1], np.float32))
    if tgt is not None: d["target"] = np.asarray(tgt, float) / MM / 1000.0
    CAPS[key] = d


def _pin_joints(pins):
    out = []
    for s, k in pins:
        if s == "footL": out += ["LeftFoot", "LeftToeBase", "LeftToeTip"]
        elif s == "footR": out += ["RightFoot", "RightToeBase", "RightToeTip"]
        elif s == "handL": out += ["LeftHand", "LeftHandTip"]
        elif s == "handR": out += ["RightHand", "RightHandTip"]
        else: out.append(s)
    return out


def ctrl_health(controls):
    """odd values left on the controls: Euler components past +-180 deg (wound up), an Euler triple that is not the plain decomposition of its rotation (flipped: another
    triple with the same rotation, e.g. (180, 180-y, 180) for (0, y, 0)), locked rotation / location channels that hold a non-zero value, scale off 1, quaternion length off 1"""
    o = dict(eul_max_deg=0.0, wound=[], flipped=[], locked_rot_nonzero=[], locked_loc_nonzero=[], scale_off=[], quat_len_dev=0.0)
    for c in controls:
        p = R.pb[c]
        if p.rotation_mode == 'QUATERNION': o["quat_len_dev"] = max(o["quat_len_dev"], abs(p.rotation_quaternion.magnitude - 1.0))
        elif p.rotation_mode != 'AXIS_ANGLE':
            e = [_m.degrees(x) for x in p.rotation_euler]; mx = max(abs(x) for x in e); o["eul_max_deg"] = max(o["eul_max_deg"], round(mx, 2))
            if mx > 180.0 + 1e-3: o["wound"].append((c, [round(x, 1) for x in e]))
            plain = [_m.degrees(x) for x in p.rotation_euler.to_quaternion().to_euler(p.rotation_mode)]
            dd = max(abs(((a - b) + 180.0) % 360.0 - 180.0) for a, b in zip(e, plain))
            if dd > 1.0: o["flipped"].append((c, [round(x, 1) for x in e], [round(x, 1) for x in plain]))
            for i in range(3):
                if p.lock_rotation[i] and abs(e[i]) > 0.01: o["locked_rot_nonzero"].append((c, "XYZ"[i], round(e[i], 3)))
        for i in range(3):
            if p.lock_location[i] and abs(p.location[i]) > 1e-6: o["locked_loc_nonzero"].append((c, "XYZ"[i], round(p.location[i] * 1e3, 3)))
            if abs(p.scale[i] - 1.0) > 1e-5: o["scale_off"].append((c, "XYZ"[i], round(p.scale[i], 5)))
    return o


def at_limits(pose, tol_deg=0.5):
    """joints of the solver pose that sit on one of the map's limits (box, hinge, rule), with the limit"""
    rv = np.asarray(pose.rv, float); tol = _m.radians(tol_deg); out = []
    for j in range(S.N):
        if S.is_end[j]: continue
        ax = S.hinge_axis_loc[j]
        if np.linalg.norm(ax) > 0.5:
            a = float(rv[j] @ ax)
            if a <= S.hlo[j] + tol or a >= S.hhi[j] - tol: out.append((S.names[j], "hinge", round(_m.degrees(a), 1)))
            continue
        for k in range(3):
            if S.lo[j, k] > -3.13 and rv[j, k] <= S.lo[j, k] + tol: out.append((S.names[j], "box-" + "xyz"[k], round(_m.degrees(rv[j, k]), 1)))
            if S.hi[j, k] < 3.13 and rv[j, k] >= S.hi[j, k] - tol: out.append((S.names[j], "box+" + "xyz"[k], round(_m.degrees(rv[j, k]), 1)))
        if j in S.rules:
            A_, lo, hi, act, _ = S.rules[j]; comp = A_ @ (S.Q[j] @ rv[j])
            for k in range(3):
                if act[k] and (comp[k] <= lo[k] + tol or comp[k] >= hi[k] - tol): out.append((S.names[j], "rule", round(_m.degrees(comp[k]), 1)))
    return out


# ------------------------------------------------------------------------------------------------ 1. the same drag repeated: where does the difference come from?
def t_repeat():
    m = MM * 1000; rows = []; nrep = int(OPT.get("nrep", "4"))
    cases = [("hand | hips", "RightHandTip", [("Hips", "both")], 0.3 * UP + 0.3 * FWD), ("head top | feet+hips", "HeadTop", FEET + [("Hips", "both")], 0.10 * FWD - 0.12 * UP),
             ("hips | feet", "Hips", FEET, -0.12 * UP + 0.06 * FWD)]
    variants = [("real clock, budget", "default", None), ("fixed clock 12 ms, budget", "default", 12.0), ("real clock, no budget", None, None), ("fixed clock 12 ms, no budget", None, 12.0)]
    want_v = OPT.get("variants")
    for lab, dn, pins, off in cases:
        for vi, (vl, bud, fx) in enumerate(variants):
            if want_v and str(vi) not in want_v.split(","): continue
            BUD[0] = bud; FIXMS[0] = fx; X = []; Pf = []; info = []
            for rep in range(nrep):
                reset(); a = R.joint_world()[0][B.j(dn)]; rng = np.random.default_rng(5); ev = hand_events(a, [a + off * m], rng, jump_p=1.0)
                rec = run_drag(dn, ev, pins=pinspec(pins), exact=False, cap_ms=250.0); fr = rec["frames"]
                X.append(mesh_world()); Pf.append([q.copy() for q in fr["Psol"]])
                ri = rec["release_info"] or {}
                info.append(dict(calls=len(fr["kind"]), steps=fr["kind"].count("step"), settle=fr["kind"].count("settle"), polish=fr["kind"].count("polish"), pattern=hash((tuple(fr["kind"]), tuple(fr["tk"]))),
                                 rel_early=ri.get("stopped_early"), rel_solve_ms=ri.get("solve_ms"), rel_substeps=ri.get("substeps"), rounds_max=max(rec["rounds"]) if rec["rounds"] else 0,
                                 gap_max=round(max(rec["gaps"]), 3) if rec["gaps"] else 0.0, step_ms_max=round(max([fr["ms"][k] for k in range(len(fr["kind"]))], default=0), 1)))
            d = [round(float(np.linalg.norm(x - X[0], axis=1).max() * 1e3), 3) for x in X[1:]]
            first = []
            for k in range(1, nrep):
                n = min(len(Pf[0]), len(Pf[k])); f0 = next((f for f in range(n) if float(np.linalg.norm(Pf[0][f] - Pf[k][f], axis=1).max() / MM) > 0.01), None)
                first.append(f0)
            row = dict(case=lab, variant=vl, mesh_vs_rep1_mm=d, same_call_pattern=len(set(i["pattern"] for i in info)) == 1, first_frame_differing=first, info=info)
            rows.append(row); log("REPEAT", json.dumps(row, default=str))
            if vi == 0 and d and max(d) > 1.0:
                k = int(np.argmax(d)) + 1; _cap("rep_%s" % dn, X[0], X[k], rec["P1"], pins=_pin_joints(pins))
    BUD[0] = "default"; FIXMS[0] = None
    # the rig alone: the same pose written twice from rest gives the same mesh?
    reset(); a = R.joint_world()[0][B.j("HeadTop")]; rec = run_drag("HeadTop", evs(smooth(a, a + (0.10 * FWD - 0.12 * UP) * m, 30), 300), pins=pinspec(FEET + [("Hips", "both")]), exact=False, cap_ms=250.0)
    pose = R.read_pose(clamp=False)[0]; X1 = mesh_world(); P1 = R.joint_world()[0].copy()
    reset(); R.clear_base(); f1 = R.fit(pose, MODE); Xa = mesh_world(); reset(); R.clear_base(); f2 = R.fit(pose, MODE); Xb = mesh_world()
    RES["repeat"] = dict(rows=rows, rig_write_twice_mm=round(float(np.linalg.norm(Xa - Xb, axis=1).max() * 1e3), 4), rig_rewrite_vs_drag_mm=round(float(np.linalg.norm(Xa - X1, axis=1).max() * 1e3), 3),
                         fit_updates=[f1["updates"], f2["updates"]])
    log("RIGWRITE", json.dumps({k: v for k, v in RES["repeat"].items() if k != "rows"}))


# ------------------------------------------------------------------------------------------------ 2. an erratic real hand: reversals, flicks, tremor, pauses
def erratic_events(a, rng, span_mm, legs=6):
    ev = []; cur = np.asarray(a, float); a = np.asarray(a, float)
    for leg in range(legs):
        d = rng.normal(size=3); d /= np.linalg.norm(d); b = a + d * rng.uniform(0.35, 1.0) * span_mm * MM
        kind = rng.choice(["smooth", "zigzag", "flick", "fast"])
        if kind == "flick": ev.append(("mv", b.copy(), "jump"))
        elif kind == "zigzag":
            n = int(rng.integers(10, 22)); e1, e2 = perp_basis(b - cur)
            for k in range(n):
                t = (k + 1) / n; z = (1 if k % 2 == 0 else -1) * rng.uniform(4.0, 14.0) * MM * (1 - t)
                ev.append(("mv", cur + t * (b - cur) + z * e1 + rng.normal(size=3) * 0.8 * MM, "main"))
        elif kind == "fast":
            n = max(2, int(np.linalg.norm(b - cur) / MM / rng.uniform(35.0, 60.0)))
            ev += [("mv", cur + (k + 1) / n * (b - cur), "main") for k in range(n)]
        else: ev += [("mv", p, "main") for p in segment(cur, b, rng, rng.uniform(6.0, 14.0), rng.uniform(1.0, 4.0), rng.uniform(-0.3, 0.3))]
        cur = b
        if rng.random() < 0.5: ev.append(("pause", float(rng.uniform(40.0, 400.0))))
    # tremor at the end: 3 mm at about 9 Hz around the last point, then rest
    for k in range(24): ev.append(("mv", cur + 3.0 * MM * np.array([_m.sin(k * 0.95), _m.cos(k * 1.3), _m.sin(k * 0.7)]) * 0.6, "correct"))
    ev.append(("mv", cur.copy(), "correct")); ev.append(("pause", 300))
    return ev


def t_erratic():
    m = MM * 1000; rows = []
    cases = [("hand R | hips", "RightHandTip", [("Hips", "both")], 350), ("hand R | feet", "RightHandTip", FEET, 350), ("foot L | foot R", "LeftFoot", [("footR", "both")], 300),
             ("hips | feet", "Hips", FEET, 200), ("head top | feet+hips", "HeadTop", FEET + [("Hips", "both")], 150), ("elbow L | feet", "LeftForeArm", FEET, 200)]
    for lab, dn, pins, span in cases:
        for seed in range(int(OPT.get("seeds", "3"))):
            reset(); X0 = mesh_world(); a = R.joint_world()[0][B.j(dn)]; rng = np.random.default_rng(700 + seed)
            ev = erratic_events(a, rng, span); rec = run_drag(dn, ev, pins=pinspec(pins), cap_ms=250.0)
            sm = summarize(rec, pin_shorts(pinspec(pins))); sm.update(case=lab, seed=seed, n_events=len(rec["tl"]))
            rows.append(sm); log("ERRATIC", json.dumps({k: v for k, v in sm.items() if k not in ("pop_list", "stills")}, default=str))
            if sm["pop_list"]: log("  POPS", json.dumps(sm["pop_list"][:6]))
            fr = rec["frames"]; tl = rec["tl"]
            big = [q for q in pops(fr) if q["mm"] > 40.0]
            for q in big[:2]:                                  # the frames around a big pop: what the mouse did, what the solver was doing
                f0 = q["f"]
                for f in range(max(0, f0 - 5), min(len(fr["kind"]), f0 + 4)):
                    k = fr["tk"][f]; lab_ = tl[k][3] if 0 <= k < len(tl) else "-"
                    log("  FR", f, fr["kind"][f], "ev", k, lab_, "t0 %.0f t1 %.0f ms %.1f" % (fr["t0"][f], fr["t1"][f], fr["ms"][f]), "mouse %.1f jump %.1f %s deg %.1f %s miss %.1f pend %s tight %s" % (fr["mouse"][f], fr["jump"][f], fr["jumpj"][f], fr["deg"][f], fr["degj"][f], fr["miss"][f], fr["pending"][f], fr["tight"][f]),
                        "vsx %.1f" % fr["vs_exact"][f] if "vs_exact" in fr else "")
            for s_ in sm["stills"]:
                if s_["twitch_mm"] > 20.0: log("  TWITCH", json.dumps(s_))
            _cap("err_%s_%d" % (dn, seed), X0, mesh_world(), rec["P1"], tgt=rec["tgt"], pins=_pin_joints(pins))
    RES["erratic"] = rows


# ------------------------------------------------------------------------------------------------ 3. six joints, 0 / 1 / 2 / 4 pins
def t_joints6():
    m = MM * 1000; rows = []
    J = [("hand R", "RightHandTip", [0.25 * FWD + 0.20 * UP, 0.15 * FWD + 0.35 * UP - 0.15 * RIGHT], "handL"),
         ("elbow L", "LeftForeArm", [0.15 * UP + 0.10 * FWD, 0.20 * UP - 0.05 * FWD + 0.05 * LEFT], "handR"),
         ("head top", "HeadTop", [0.10 * FWD - 0.08 * UP, 0.06 * FWD - 0.10 * UP + 0.08 * RIGHT], "handL"),
         ("chest", "Spine2", [0.12 * FWD - 0.05 * UP, 0.05 * FWD - 0.08 * UP + 0.08 * RIGHT], "handL"),
         ("knee L", "LeftLeg", [0.15 * UP + 0.15 * FWD, 0.25 * UP + 0.20 * FWD], None),
         ("foot R", "RightFoot", [0.25 * FWD + 0.10 * UP, 0.10 * FWD + 0.25 * UP + 0.10 * RIGHT], None)]
    for lab, dn, offs, other in J:
        if dn == "LeftLeg": sets = [[], [("footR", "both")], [("footR", "both"), ("Hips", "both")], [("footR", "both"), ("Hips", "both"), ("handL", "both"), ("handR", "both")]]
        elif dn == "RightFoot": sets = [[], [("footL", "both")], [("footL", "both"), ("Hips", "both")], [("footL", "both"), ("Hips", "both"), ("handL", "both"), ("handR", "both")]]
        else: sets = [[], [("Hips", "both")], FEET, FEET + [("Hips", "both"), (other, "both")]]
        for np_, pins in zip((0, 1, 2, 4), sets):
            reset(); X0 = mesh_world(); a = R.joint_world()[0][B.j(dn)]; rng = np.random.default_rng(31 + np_)
            ev = hand_events(a, [a + o * m for o in offs], rng)
            rec = run_drag(dn, ev, pins=pinspec(pins), cap_ms=250.0)
            sm = summarize(rec, pin_shorts(pinspec(pins))); sm.update(joint=lab, n_pins=np_, pins=[p[0] for p in pins], end_limits=at_limits(rec["sess"].pose), state=limbs_state(rec["P1"]))
            rows.append(sm); log("J6", json.dumps({k: v for k, v in sm.items() if k not in ("pop_list", "stills")}, default=str))
            if sm["pop_list"]: log("  POPS", json.dumps(sm["pop_list"][:6]))
            _cap("j6_%s_%d" % (dn, np_), X0, mesh_world(), rec["P1"], tgt=rec["tgt"], pins=_pin_joints(pins))
    RES["joints6"] = rows


# ------------------------------------------------------------------------------------------------ 4. a long session as the window runs it: 30 drags, pins on and off, remembered pose
class W5S(pp.DragSession):  # copied from puppet_window.W5Session (v5_3_window/code/puppet_window.py:54): pins hold the captured place, not the press pose
    w5_pos = {}; w5_rot = {}

    def _rebuild(self):
        super()._rebuild()
        for k, pn in enumerate(self.pins):
            if len(pn) == 2 and pn[0] in self.w5_pos: self.pins[k] = (pn[0], np.array(self.w5_pos[pn[0]], float))
        for j, Wm in self.w5_rot.items(): self.ref.W[j] = np.array(Wm, float)


SESSION = [("pin", "LeftFoot"), ("pin", "RightFoot"),
           ("drag", "Hips", -0.10 * UP + 0.05 * FWD), ("drag", "RightHandTip", 0.25 * FWD + 0.25 * UP), ("drag", "LeftHandTip", 0.20 * FWD + 0.10 * UP + 0.10 * RIGHT),
           ("pin", "RightHand"), ("drag", "Hips", 0.08 * RIGHT - 0.05 * UP), ("drag", "HeadTop", 0.08 * FWD - 0.06 * UP), ("drag", "Spine2", -0.06 * FWD + 0.05 * RIGHT),
           ("unpin", "LeftFoot"), ("drag", "LeftFoot", 0.25 * FWD + 0.12 * UP), ("drag", "LeftFoot", -0.10 * UP), ("pin", "LeftFoot"), ("drag", "Hips", 0.10 * FWD),
           ("unpin", "RightHand"), ("drag", "RightHandTip", -0.15 * UP + 0.10 * RIGHT), ("drag", "RightForeArm", 0.10 * UP), ("drag", "LeftForeArm", 0.08 * UP - 0.05 * FWD),
           ("pin", "Hips"), ("drag", "RightHandTip", 0.30 * UP), ("drag", "HeadTop", -0.05 * FWD + 0.06 * RIGHT), ("drag", "LeftHandTip", 0.25 * FWD), ("unpin", "Hips"),
           ("drag", "Hips", -0.15 * UP), ("drag", "Spine2", 0.10 * FWD - 0.05 * UP), ("pin", "LeftHand"), ("drag", "Hips", 0.05 * UP - 0.05 * FWD), ("drag", "RightHandTip", 0.20 * FWD - 0.20 * UP),
           ("unpin", "LeftHand"), ("drag", "LeftLeg", 0.10 * UP + 0.10 * FWD), ("drag", "RightFoot", 0.10 * FWD + 0.05 * UP), ("drag", "Hips", 0.05 * UP), ("drag", "HeadTop", 0.05 * UP - 0.05 * FWD),
           ("drag", "RightHandTip", 0.10 * RIGHT), ("drag", "Spine2", -0.05 * RIGHT), ("pin", "Hips"), ("drag", "LeftHandTip", 0.15 * UP + 0.10 * RIGHT), ("drag", "RightHandTip", -0.10 * FWD),
           ("unpin", "Hips"), ("drag", "Hips", 0.05 * UP), ("drag", "HeadTop", -0.05 * RIGHT), ("drag", "RightHandTip", 0.10 * FWD + 0.10 * UP)]


def t_session30():
    m = MM * 1000; rows = []; reset(); X_start = mesh_world(); P_start = R.joint_world()[0].copy()
    pins = {}; mem = None; ctr = [it[0] for it in R.plan(MODE)]; nd = 0
    for step in SESSION:
        what, sj = step[0], step[1]; jn = B.n(sj); j = B.j(sj)
        items = R.plan(MODE); controls = [it[0] for it in items]; key = R.state_key(controls)
        from_mem = bool(mem is not None and mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9)
        pose = mem[0].copy() if from_mem else R.read_pose()[0]
        if what == "pin": pins[jn] = dict(loc=pose.P[j].copy(), rot=pose.W[j].copy(), since=nd); continue
        if what == "unpin": pins.pop(jn, None); continue
        nd += 1; rng = np.random.default_rng(900 + nd)
        specs = []; pos = {}; rot = {}
        for pj, st in pins.items():
            q = S.idx[pj]
            if q == j: continue
            specs.append(dict(joint=pj, kind="both", along=None, id=None)); pos[q] = st["loc"]; rot[q] = st["rot"]
        def mk(pos=pos, rot=rot):
            s_ = W5S(R, SOLV, MODE, pinned=[], memory=None); s_.w5_pos = pos; s_.w5_rot = rot; return s_
        Prig_press = R.joint_world()[0]; mem_vs_rig = float(np.linalg.norm(pose.P - Prig_press, axis=1).max() / MM)
        a = pose.P[j].copy(); X0 = mesh_world()
        ev = hand_events(a, [a + step[2] * m], rng)
        rec = run_drag(sj, ev, pins=specs, cap_ms=250.0, exact=False, pose_in=pose, make_sess=mk)
        sess = rec["sess"]; sm = summarize(rec, [s for s in SN if B.n(s) in pins])
        Pr, Dr = R.joint_world(); gap_rel = float(np.linalg.norm(Pr - sess.pose.P, axis=1).max() / MM)
        mem = (sess.pose.copy(), sess.key_end)
        for pj, st in pins.items():                      # the dragged joint's own pin is captured again where it ended (window: Drag.finish)
            if S.idx[pj] == j: st["loc"] = sess.pose.P[j].copy(); st["rot"] = sess.pose.W[j].copy(); st["since"] = nd
        slip = {}
        for pj, st in pins.items():
            q = S.idx[pj]; slip[pj] = (round(float(np.linalg.norm(Pr[q] - st["loc"]) / MM), 3), round(float(rot_angle_deg(Dr[q], st["rot"])), 3), st["since"])
        h = ctrl_health(ctr)
        row = dict(n=nd, dragged=sj, pins=sorted(pins), from_mem=from_mem, mem_vs_rig_press_mm=round(mem_vs_rig, 3), gap_after_release_mm=round(gap_rel, 3), miss=sm["miss_release_mm"],
                   pops=sm["pops"], pops_in_reach=sm["pops_in_reach"], pop_max_in_reach=sm["pop_max_in_reach"], slip_during_max=sm["slip_max_mm"], slip_at_end=slip, rounds_max=sm["rounds"]["max"],
                   gap_drag_max=(sm["gap_mm"] or {}).get("max"), unf=sm["unf_n"], release_jump=sm["release_jump_mm"], health=h)
        rows.append(row); log("S30", json.dumps(row, default=str))
        if nd in (10, 20): _cap("s30_upto%d" % nd, X_start, mesh_world(), Pr, pins=[SN[SJ.index(S.idx[p])] for p in pins if S.idx[p] in SJ])
    X_end = mesh_world(); Pend = R.joint_world()[0].copy()
    pr = R.read_pose()[0]; rd = float(np.linalg.norm(pr.P - Pend, axis=1).max() / MM); mm_ = float(np.linalg.norm(mem[0].P - Pend, axis=1).max() / MM)
    prc = R.read_pose(clamp=False)[0]; clamp_deg = float(np.degrees(np.abs(np.asarray(prc.rv) - np.asarray(pr.rv)).max()))
    RES["session30"] = dict(rows=rows, end_read_vs_rig_mm=round(rd, 3), end_memory_vs_rig_mm=round(mm_, 3), end_read_clamp_deg=round(clamp_deg, 3), end_health=ctrl_health(ctr), end_limits=at_limits(pr))
    log("S30END", json.dumps({k: v for k, v in RES["session30"].items() if k != "rows"}, default=str))
    _cap("s30_end", X_start, X_end, Pend, pins=[SN[SJ.index(S.idx[p])] for p in pins if S.idx[p] in SJ])


# ------------------------------------------------------------------------------------------------ 5. the file as stored (IK limbs), the window's default write mode "keep"
def t_ikstored():
    global MODE
    m = MM * 1000; rows = []
    found = {ln: R.limb_mode_found(ln) for ln in R.limbs}; log("MODES FOUND", found, "MODE", MODE)
    cases = [("hand fwd-up | hips", "RightHandTip", [("Hips", "both")], [0.25 * FWD + 0.25 * UP]), ("crouch | feet", "Hips", FEET, [-0.20 * UP + 0.05 * FWD]),
             ("foot step | other foot", "LeftFoot", [("footR", "both")], [0.25 * FWD + 0.15 * UP]), ("head down | feet+hips", "HeadTop", FEET + [("Hips", "both")], [0.10 * FWD - 0.12 * UP]),
             ("chest fwd | feet", "Spine2", FEET, [0.15 * FWD - 0.05 * UP]), ("elbow up | feet", "RightForeArm", FEET, [0.15 * UP + 0.10 * FWD]), ("knee up | other foot", "LeftLeg", [("footR", "both")], [0.20 * UP + 0.15 * FWD]),
             ("hand to chest | feet", "RightHandTip", FEET, [0.25 * FWD - 0.10 * UP - 0.25 * RIGHT])]
    res = {}
    for mode in ("keep", "fk"):
        MODE = mode
        for lab, dn, pins, offs in cases:
            reset(); X0 = mesh_world(); a = R.joint_world()[0][B.j(dn)]; rng = np.random.default_rng(11)
            ev = hand_events(a, [a + o * m for o in offs], rng)
            rec = run_drag(dn, ev, pins=pinspec(pins), cap_ms=250.0)
            sm = summarize(rec, pin_shorts(pinspec(pins))); sess = rec["sess"]
            Pr = R.joint_world()[0]; gap = float(np.linalg.norm(Pr - sess.pose.P, axis=1).max() / MM)
            res[(mode, lab)] = dict(X=mesh_world(), P=Pr.copy(), X0=X0, sm=sm)
            row = dict(mode=mode, case=lab, written=sorted(R.changed), overridden=sorted(R.overridden), gap_after_release_mm=round(gap, 3), state=limbs_state(Pr),
                       **{k: sm[k] for k in ("pops", "pops_in_reach", "pop_max_in_reach", "slip_max_mm", "miss_release_mm", "free_moved_mm", "free_worst", "release_jump_mm", "unf_n", "unf_worst", "pose_vs_rig_press_mm", "shown_vs_exact", "rounds", "gap_mm", "step_ms")})
            rows.append(row); log("IKS", json.dumps(row, default=str))
            # switch states after the drag (did the tool flip anything?)
            row["switches_after"] = {b: float(R.pb[b][p]) for b, p in R.switches}
        if mode == "fk": R.set_mode("ik"); R.ob.update_tag(); R.vl.update()   # back to the file's state
    MODE = "keep"
    for lab, dn, pins, offs in cases:
        a_, b_ = res[("keep", lab)], res[("fk", lab)]
        d = float(np.linalg.norm(a_["X"] - b_["X"], axis=1).max() * 1e3)
        log("IKvsFK", lab, "mesh max mm %.1f" % d)
        for r_ in rows:
            if r_["mode"] == "keep" and r_["case"] == lab: r_["mesh_vs_fk_same_drag_mm"] = round(d, 1)
        _cap("iks_%s" % lab.split()[0] + lab.split()[1], b_["X"], a_["X"], a_["P"], pins=_pin_joints(pins))
    # hand-moved IK controls (the animator posed in IK first), then a drag in keep mode: is the pose read right, does the first frame jump?
    reset(); pb_ = R.pb
    pb_["c_hand_ik.r"].location = (0.0, -0.15, 0.20)
    pb_["c_foot_ik.l"].location = (0.0, -0.10, 0.12)
    pb_["c_foot_ik.l"].rotation_euler = (_m.radians(25), 0, 0)
    pb_["c_root_master.x"].location = (0.0, 0.0, -0.06)
    R.ob.update_tag(); R.vl.update(); Xh = mesh_world(); Ph = R.joint_world()[0].copy()
    pose = R.read_pose()[0]; prc = R.read_pose(clamp=False)[0]
    pv = float(np.linalg.norm(np.asarray(pose.P) - Ph, axis=1).max() / MM)
    a = Ph[B.j("HeadTop")]
    rec = run_drag("HeadTop", evs(smooth(a, a + (0.06 * FWD - 0.04 * UP) * m, 20), 300), pins=pinspec([("footR", "both"), ("Hips", "both")]), cap_ms=250.0, exact=False)
    fr = rec["frames"]; sm = summarize(rec, pin_shorts(pinspec([("footR", "both"), ("Hips", "both")])))
    RES["ik_handposed"] = dict(read_vs_rig_mm=round(pv, 3), clamp_deg=round(float(np.degrees(np.abs(np.asarray(prc.rv) - np.asarray(pose.rv)).max())), 3), first_frame_jump_mm=round(fr["jump"][0], 2), first_frame_joint=fr["jumpj"][0],
                               pops=sm["pops"], free_moved=sm["free_moved_mm"], free_worst=sm["free_worst"], miss=sm["miss_release_mm"], gap=(sm["gap_mm"] or {}).get("max"), unf=sm["unf_worst"])
    log("IKHAND", json.dumps(RES["ik_handposed"], default=str))
    _cap("ikhand", Xh, mesh_world(), rec["P1"], pins=["RightFoot", "Hips"])
    RES["ikstored"] = rows


# ------------------------------------------------------------------------------------------------ 6. a pose made by hand with the rig's own FK controls, then the tool
HAND_POSES = {
    "inside map limits": {"c_spine_01.x": (15, 0, 0), "c_spine_02.x": (10, 0, 8), "c_neck.x": (10, 15, 0), "c_head.x": (10, 0, 10), "c_shoulder.r": (0, 0, 12), "c_arm_fk.r": (30, 20, 40),
                          "c_forearm_fk.r": (0, 0, 50), "c_hand_fk.r": (25, 0, 20), "c_thigh_fk.l": (-35, 0, 0), "c_leg_fk.l": (0, 0, 45), "c_foot_fk.l": (20, 0, 0), "c_root.x": (0, 0, 8)},
    "beyond map limits": {"c_spine_01.x": (40, 0, 0), "c_spine_02.x": (35, 0, 10), "c_neck.x": (45, 30, 0), "c_head.x": (30, 0, 40), "c_shoulder.r": (0, 0, 35), "c_arm_fk.r": (30, 20, 40),
                          "c_forearm_fk.r": (0, 0, 50), "c_hand_fk.r": (80, 0, 20), "c_thigh_fk.l": (-35, 0, 0), "c_leg_fk.l": (0, 0, 45), "c_foot_fk.l": (65, 0, 0), "c_root.x": (0, 0, 8)},
    "twist on upper arm": {"c_arm_fk.r": (0, 60, 0), "c_forearm_fk.r": (0, 0, 60), "c_thigh_fk.l": (0, 40, 0)},
}


def t_handfk():
    global MODE
    MODE = "fk"; m = MM * 1000; rows = []
    for name, vals in HAND_POSES.items():
        for dname, pins, off in [("RightHandTip", [("Hips", "both")], 0.03 * FWD), ("LeftFoot", [("Hips", "both"), ("footR", "both")], 0.03 * FWD), ("HeadTop", FEET + [("Hips", "both")], 0.03 * FWD)]:
            reset()
            for c, e in vals.items(): R.pb[c].rotation_euler = _Eu([_m.radians(v) for v in e], 'XYZ')
            R.vl.update(); Xh = mesh_world(); Ph = R.joint_world()[0].copy(); Dh = R.joint_world()[1].copy()
            pose = R.read_pose()[0]; pu = R.read_pose(clamp=False)[0]
            Pread = np.asarray(pose.P); Pu = np.asarray(pu.P)
            dv = np.degrees(np.linalg.norm(np.asarray(pu.rv) - np.asarray(pose.rv), axis=1)); clamped = [(S.names[k], round(float(dv[k]), 1)) for k in np.argsort(-dv) if dv[k] > 0.05]
            # touch (press, no move). The window starts the drag target at the SOLVER's press position of the joint (puppet_window.invoke: pj = to_world(pose0.P[j])), not at the rig's
            a = Pread[B.j(dname)].copy(); dot_off = float(np.linalg.norm(Pread[B.j(dname)] - Ph[B.j(dname)]) / MM)
            rec_t = run_drag(dname, [("mv", a.copy(), "main")] * 6 + [("pause", 300)], pins=pinspec(pins), exact=False, cap_ms=250.0)
            touch_mm = float(np.linalg.norm(mesh_world() - Xh, axis=1).max() * 1e3)
            # a 30 mm drag
            for c, e in vals.items(): R.pb[c].rotation_euler = _Eu([_m.radians(v) for v in e], 'XYZ')
            R.vl.update()
            rec = run_drag(dname, evs(smooth(a, a + off * m, 10), 300), pins=pinspec(pins), exact=False, cap_ms=250.0)
            fr = rec["frames"]; P1 = rec["P1"]; dd = np.linalg.norm(P1 - Ph, axis=1) / MM
            uw = sorted(rec["unf_all"], key=lambda u: -u["mm"])[:2]; gmax = max(rec["gaps"]) if rec["gaps"] else 0.0; rmax = max(rec["rounds"]) if rec["rounds"] else 0
            Psol_end = np.asarray(rec["sess"].pose.P, float); gap_end = float(np.linalg.norm(P1 - Psol_end, axis=1).max() / MM)
            far = [s for s in SN if s not in limb_of(SN[SJ.index(B.j(dname))] if B.j(dname) in SJ else dname) and s not in pin_shorts(pinspec(pins))]
            worst_far = max(far, key=lambda s: dd[B.j(s)])
            row = dict(pose=name, dragged=dname, read_vs_rig_mm=round(float(np.linalg.norm(Pread - Ph, axis=1).max() / MM), 2), read_vs_rig_joint=S.names[int(np.argmax(np.linalg.norm(Pread - Ph, axis=1)))],
                       unclamped_read_vs_rig_mm=round(float(np.linalg.norm(Pu - Ph, axis=1).max() / MM), 2), clamped_deg=clamped[:8], touch_mesh_mm=round(touch_mm, 3),
                       first_frame_jump_mm=round(fr["jump"][0], 1), first_frame_joint=fr["jumpj"][0], first_frame_deg=round(fr["deg"][0], 1), first_frame_deg_joint=fr["degj"][0],
                       far_joint_moved_mm=round(float(dd[B.j(worst_far)]), 1), far_joint=worst_far, mesh_moved_mm=round(float(np.linalg.norm(mesh_world() - Xh, axis=1).max() * 1e3), 1),
                       pops=len(pops(fr)), miss=round(rec["miss_release_mm"], 2), dot_vs_mesh_joint_at_press_mm=round(dot_off, 1), gap_drag_max_mm=round(gmax, 1), rounds_max=rmax,
                       gap_after_release_mm=round(gap_end, 1), unfollowed=uw)
            rows.append(row); log("HANDFK", json.dumps(row, default=str))
            _cap("hf_%s_%s" % (name.split()[0], dname), Xh, mesh_world(), Psol_end, pins=_pin_joints(pins))   # dark lines = the SOLVER's skeleton (what the window draws during a drag)
    RES["handfk"] = rows


# ------------------------------------------------------------------------------------------------ 7. FK -> IK switch after posing: jump without snap, and with the IK controls snapped by the kit's own writer
def t_fk2ik():
    global MODE
    MODE = "fk"; m = MM * 1000; rows = []
    fkc = set(e["control"] for e in R.map["fk"].values())
    ik_items = [it for it in R.plan("ik") if it[0] not in fkc]
    log("IK ITEMS", [(it[0], it[1]) for it in ik_items])
    cases = [("crouch 300 | feet", "Hips", FEET, -0.30 * UP + 0.05 * FWD), ("hand fwd-up | hips", "RightHandTip", [("Hips", "both")], 0.25 * FWD + 0.25 * UP),
             ("foot step | foot R", "LeftFoot", [("footR", "both")], 0.25 * FWD + 0.15 * UP), ("knee up + hand | feet", "RightHandTip", FEET, 0.30 * FWD - 0.30 * UP)]
    for lab, dn, pins, off in cases:
        reset(); a = R.joint_world()[0][B.j(dn)]
        rec = run_drag(dn, evs(smooth(a, a + off * m, 30), 300), pins=pinspec(pins), exact=False, cap_ms=250.0)
        Xfk = mesh_world(); Pfk = R.joint_world()[0].copy()
        R.set_mode("ik"); R.vl.update(); Xik = mesh_world(); jump_nosnap = float(np.linalg.norm(Xik - Xfk, axis=1).max() * 1e3)
        _cap("f2i_nosnap_%s" % dn, Xfk, Xik, R.joint_world()[0], pins=[])
        R.set_mode("fk"); R.vl.update()
        # snap: write the IK targets, poles and IK toe controls to the FK pose (absolute write, nothing else touched), in FK mode
        pose = R.read_pose(clamp=False)[0]; R.clear_base(); t0 = time.perf_counter(); f = R.fit(pose, "ik", items=ik_items); ms = (time.perf_counter() - t0) * 1e3
        Xfk2 = mesh_world(); still = float(np.linalg.norm(Xfk2 - Xfk, axis=1).max() * 1e3)
        R.set_mode("ik"); R.vl.update(); Xik2 = mesh_world(); jump_snap = float(np.linalg.norm(Xik2 - Xfk, axis=1).max() * 1e3)
        jj = np.linalg.norm(R.joint_world()[0] - Pfk, axis=1) / MM
        _cap("f2i_snap_%s" % dn, Xfk, Xik2, R.joint_world()[0], pins=[])
        R.set_mode("fk"); R.vl.update()
        row = dict(case=lab, jump_no_snap_mm=round(jump_nosnap, 1), snap_changes_fk_pose_mm=round(still, 4), jump_after_snap_mm=round(jump_snap, 2), snap_worst_joint=S.names[int(np.argmax(jj))],
                   snap_worst_joint_mm=round(float(jj.max()), 2), snap_ms=round(ms, 1), snap_updates=f["updates"])
        rows.append(row); log("FK2IK", json.dumps(row))
    RES["fk2ik"] = rows


# ------------------------------------------------------------------------------------------------ 8. keys through the kit's key path (as the window's Drag.finish with auto key), played back
def _ctrl_rot(c):
    p = R.pb[c]
    if p.rotation_mode == 'QUATERNION': return p.rotation_quaternion.normalized()
    if p.rotation_mode == 'AXIS_ANGLE': return _Q(p.rotation_axis_angle[1:], p.rotation_axis_angle[0])
    return p.rotation_euler.to_quaternion()


def t_keys():
    global MODE
    MODE = "fk"; m = MM * 1000; sc = bpy.context.scene; reset(); R.clear_animation(); sc.frame_set(1); R.vl.update(); X_rest = mesh_world()
    plan_ = OPT.get("keyplan", "normal")
    def drag_key(frame, dn, pins, offs, seed):
        sc.frame_set(frame); R.vl.update(); a = R.joint_world()[0][B.j(dn)]; rng = np.random.default_rng(seed)
        rec = run_drag(dn, hand_events(a, [a + o * m for o in offs], rng), pins=pinspec(pins), exact=False, cap_ms=250.0)
        n = R.key_controls(rec["sess"].controls, frame, switch_props='changed', changed_switches=[])
        return rec, n
    k1 = [("Hips", FEET, [-0.15 * UP + 0.05 * FWD]), ("RightHandTip", FEET, [0.30 * FWD + 0.15 * UP]), ("HeadTop", FEET + [("Hips", "both")], [0.08 * FWD - 0.08 * UP + 0.05 * RIGHT])]
    k20 = [("RightHandTip", FEET, [0.10 * FWD + 0.55 * UP, -0.10 * FWD + 0.45 * UP - 0.45 * RIGHT]), ("Hips", FEET, [0.10 * RIGHT + 0.08 * UP]), ("LeftFoot", [("footR", "both")], [0.30 * FWD + 0.15 * UP]),
           ("HeadTop", [("footR", "both"), ("Hips", "both")], [-0.05 * FWD + 0.05 * UP - 0.10 * RIGHT]), ("LeftHandTip", [("footR", "both")], [0.35 * FWD - 0.20 * UP - 0.15 * RIGHT])]
    nk = []
    for i, (dn, pins, offs) in enumerate(k1): nk.append(drag_key(1, dn, pins, offs, 50 + i)[1])
    sc.frame_set(1); R.vl.update(); X1 = mesh_world(); C1 = [e["control"] for e in R.map["fk"].values()] + [R.map["translate"]["control"]]
    for i, (dn, pins, offs) in enumerate(k20): nk.append(drag_key(20, dn, pins, offs, 70 + i)[1])
    sc.frame_set(20); R.vl.update(); X20 = mesh_world(); P20 = R.joint_world()[0].copy()
    # playback
    pb1 = {}; frames = {}
    for f in range(1, 21): sc.frame_set(f); R.vl.update(); frames[f] = (mesh_world(), R.joint_world()[0].copy(), {c: _ctrl_rot(c) for c in C1}, {c: tuple(R.pb[c].rotation_euler) for c in C1}, {c: tuple(R.pb[c].location) for c in C1})
    play1 = float(np.linalg.norm(frames[1][0] - X1, axis=1).max() * 1e3); play20 = float(np.linalg.norm(frames[20][0] - X20, axis=1).max() * 1e3)
    # in between: each control against the shortest rotation between its two keys (slerp) at the same progress; Euler components that travel more than 180 deg
    wind = []; offg = {}
    for c in C1:
        q1 = frames[1][2][c]; q20 = frames[20][2][c]; e1 = frames[1][3][c]; e20 = frames[20][3][c]
        geo_deg = _m.degrees(q1.rotation_difference(q20).angle); geo_deg = min(geo_deg, 360 - geo_deg)
        de = [abs(_m.degrees(b - a)) for a, b in zip(e1, e20)]
        if max(de) > 180.0: wind.append((c, [round(x, 1) for x in de], round(geo_deg, 1)))
        worst = 0.0
        for f in range(2, 20):
            qf = frames[f][2][c]; best = min(_m.degrees(qf.rotation_difference(q1.slerp(q20, t)).angle) for t in np.linspace(0, 1, 101)); best = min(best, 360 - best); worst = max(worst, best)
        offg[c] = dict(off_geodesic_deg=round(worst, 2), key_to_key_deg=round(geo_deg, 1), euler_travel_deg=[round(x, 1) for x in de])
    # mesh in between against the same controls interpolated along the shortest rotation (slerp) at the progress of the curves
    ad = R.ob.animation_data; act = ad.action; fcs = R._fcurves()
    ref_fc = max([fc for fc in fcs if 'rotation_euler' in fc.data_path or 'location' in fc.data_path], key=lambda fc: abs(fc.evaluate(20) - fc.evaluate(1)))
    v1, v20 = ref_fc.evaluate(1), ref_fc.evaluate(20)
    ad.action = None; dev = {}
    for f in range(2, 20):
        s = (ref_fc.evaluate(f) - v1) / (v20 - v1)
        for c in C1:
            q = frames[1][2][c].slerp(frames[20][2][c], s); p = R.pb[c]; p.rotation_euler = q.to_euler(p.rotation_mode, _Eu(frames[f][3][c], p.rotation_mode))
            p.location = tuple(np.array(frames[1][4][c]) * (1 - s) + np.array(frames[20][4][c]) * s)
        R.vl.update(); Xr = mesh_world(); dev[f] = float(np.linalg.norm(frames[f][0] - Xr, axis=1).max() * 1e3)
        if f == 10: Xref10 = Xr
    ad.action = act; sc.frame_set(20); R.vl.update()
    fw = max(dev, key=dev.get)
    step_mm = [float(np.linalg.norm(frames[f + 1][0] - frames[f][0], axis=1).max() * 1e3) for f in range(1, 20)]
    RES["keys"] = dict(keys_inserted=nk, playback_f1_mm=round(play1, 4), playback_f20_mm=round(play20, 4), wound=wind, worst_off_geodesic=sorted([(c, v) for c, v in offg.items()], key=lambda kv: -kv[1]["off_geodesic_deg"])[:6],
                       mesh_vs_slerp_ref_mm={f: round(v, 1) for f, v in dev.items()}, worst_frame=fw, frame_step_mm=[round(x, 1) for x in step_mm], health_f20=ctrl_health(list(C1)))
    log("KEYS", json.dumps(RES["keys"], default=str))
    _cap("keys_f1_f20", X1, X20, P20, pins=[])
    _cap("keys_mid10", Xref10, frames[10][0], frames[10][1], pins=[])


# ------------------------------------------------------------------------------------------------ 9. the map's guessed limits: what the animator can reach (run once per map variant)
def t_limits():
    global MODE
    MODE = "fk"; m = MM * 1000; rows = []; p, sh, tip, L, el, fl, floor = geo()
    cases = [("L1 crouch 450 | feet", "Hips", FEET, p("Hips") - 0.45 * UP * m + 0.05 * FWD * m),
             ("L2 chest toe-touch | feet+hips", "Spine2", FEET + [("Hips", "both")], p("Spine2") + (0.35 * FWD - 0.30 * UP) * m),
             ("L3 chest back-bend | feet+hips", "Spine2", FEET + [("Hips", "both")], p("Spine2") + (-0.20 * FWD - 0.05 * UP) * m),
             ("L4 chest side-bend | feet+hips", "Spine2", FEET + [("Hips", "both")], p("Spine2") + (0.25 * RIGHT - 0.05 * UP) * m),
             ("L5 head down | feet+hips+chest", "HeadTop", FEET + [("Hips", "both"), ("Spine2", "both")], p("HeadTop") + (0.15 * FWD - 0.20 * UP) * m),
             ("L6 head back | feet+hips+chest", "HeadTop", FEET + [("Hips", "both"), ("Spine2", "both")], p("HeadTop") + (-0.15 * FWD - 0.03 * UP) * m),
             ("L7 hand high overhead | hips", "RightHandTip", [("Hips", "both")], sh + (1.02 * L + 0.06 * m) * UP),
             ("L8 hand far across | hips", "RightHandTip", [("Hips", "both")], sh + 0.35 * m * FWD - 0.55 * m * RIGHT),
             ("L9 wrist bend up | feet+elbow", "RightHandTip", FEET + [("RightForeArm", "loc"), ("RightArm", "loc")], tip + 0.13 * m * UP - 0.06 * m * RIGHT),
             ("L10 toes point (foot down-back) | hips", "LeftToeTip", [("Hips", "both"), ("footR", "both")], p("LeftToeTip") + (-0.04 * FWD - 0.10 * UP) * m)]
    for lab, dn, pins, tgt in cases:
        reset(); X0 = mesh_world(); a = R.joint_world()[0][B.j(dn)]
        rec = run_drag(dn, evs(smooth(a, tgt, 40), 300), pins=pinspec(pins), exact=False, cap_ms=250.0)
        lims = at_limits(rec["sess"].pose); P1 = rec["P1"]
        row = dict(case=lab, map=os.path.basename(mp), miss_mm=round(rec["miss_release_mm"], 1), asked_mm=round(float(np.linalg.norm(tgt - a) / MM), 1), slip=round(rec["slip_release_mm"], 2), at_limits=lims, pops=len(pops(rec["frames"])))
        rows.append(row); log("LIM", json.dumps(row, default=str))
        _cap("lim_%s" % lab.split()[0], X0, mesh_world(), P1, tgt=tgt, pins=_pin_joints(pins))
    RES["limits"] = rows


REV_T = dict(repeat=t_repeat, erratic=t_erratic, joints6=t_joints6, session30=t_session30, ikstored=t_ikstored, handfk=t_handfk, fk2ik=t_fk2ik, keys=t_keys, limits=t_limits)


# ------------------------------------------------------------------------------------------------ 7b. the other way: posed in the file's IK state (window default "keep"), then switched to FK
def t_ik2fk():
    global MODE
    MODE = "keep"; m = MM * 1000; rows = []
    ikc = set(R.limbs[ln]["ik"]["target"]["control"] for ln in R.limbs) | set(R.limbs[ln]["ik"]["pole"]["control"] for ln in R.limbs) | set(ex["control"] for ln in R.limbs for ex in (R.limbs[ln]["ik"].get("extra") or {}).values())
    fk_items = [it for it in R.plan("fk") if it[0] not in ikc and it[0] != R.map["translate"]["control"]]
    limb_fk = set(e["control"] for jn, e in R.map["fk"].items() if any(jn in lm["joints"] for lm in R.limbs.values()))
    fk_items = [it for it in fk_items if it[0] in limb_fk]
    for lab, dn, pins, off in [("crouch 300 | feet", "Hips", FEET, -0.30 * UP + 0.05 * FWD), ("hand fwd-up | hips", "RightHandTip", [("Hips", "both")], 0.25 * FWD + 0.25 * UP)]:
        reset(); a = R.joint_world()[0][B.j(dn)]
        rec = run_drag(dn, evs(smooth(a, a + off * m, 30), 300), pins=pinspec(pins), exact=False, cap_ms=250.0)
        Xik = mesh_world()
        R.set_mode("fk"); R.vl.update(); jump = float(np.linalg.norm(mesh_world() - Xik, axis=1).max() * 1e3); R.set_mode("ik"); R.vl.update()
        pose = R.read_pose(clamp=False)[0]; R.clear_base(); R.fit(pose, "fk", items=fk_items); still = float(np.linalg.norm(mesh_world() - Xik, axis=1).max() * 1e3)
        R.set_mode("fk"); R.vl.update(); jump2 = float(np.linalg.norm(mesh_world() - Xik, axis=1).max() * 1e3); R.set_mode("ik"); R.vl.update()
        row = dict(case=lab, ik_to_fk_jump_no_snap_mm=round(jump, 1), snap_changes_ik_pose_mm=round(still, 4), jump_after_fk_snap_mm=round(jump2, 2)); rows.append(row); log("IK2FK", json.dumps(row))
    RES["ik2fk"] = rows


REV_T["ik2fk"] = t_ik2fk
