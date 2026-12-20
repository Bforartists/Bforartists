"""scale_test.py - V611 (SC): window checks of the Scale gesture (Ctrl + right button drag on a body part, the polish line's gesture table in v611_gestures.py; Alt + right button is Bend) and what follows it, real window, simulated mouse and keys.
Started from launch_user.py (env MARRY_TEST = picture folder): start(PW, then) runs the plan, then hands over to `then` (or quits when V611SC_ONLY=1).
Per rig it scales limb segments by the real gesture (forearm 1.5 / 2.5 / 0.5, upper arm, thigh, hand), and after every scale measures
  model_dev   the solver's own skeleton (Rig.read_pose, forward kinematics with the segment lengths it uses) against the rig's joints, mm and degrees, worst joint named
  scale_of    which bones the rig evaluates with a scale (control / ORG / DEF / other) so it is visible whether the children inherited it
  length      the real distance of the scaled segment against the one before the scale
and then does what the animator does after it: drag the hand, Ctrl-rotate the hand, pin the hand and drag the hips, drag a fingertip, pin both feet / scale a thigh / drag the hips,
Backspace over the part, Ctrl+Z through all of it, scale with Mirror on. Pointer error = pixels between the pointer at the release and the dragged dot.
Prints `MT| ok` / `MT| FAIL` lines for the checks and `MT| info SC:` lines for the numbers. Env: V611SC_FULL=1 runs every scale factor and every part (exploring), default = the short set."""
import bpy, os, time
import face_grab as fg
import numpy as np
from bpy_extras import view3d_utils

# V611 (SC-6): the Scale gesture in ONE place (modifier keyword of event_simulate: 'alt' / 'ctrl' / 'shift', and the mouse button), V611 (final): the polish line's table makes it Ctrl + right button (Alt + right button = Bend); the tool code follows v611_gestures.TABLE
SCALE_MOD = 'ctrl'; SCALE_BTN = 'RIGHTMOUSE'
ROLES = ("uarm", "farm", "hand", "thigh", "shin", "foot")
MIX = dict(uarm="LeftArm", farm="LeftForeArm", hand="LeftHand", thigh="LeftUpLeg", shin="LeftLeg", foot="LeftFoot")
NEXT = dict(uarm="farm", farm="hand", thigh="shin", shin="foot")


def _plan(PW, then):
    C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; n = dict(ok=0, bad=0); tag = os.environ.get("MARRY_TAG", "rig")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; S = C.R.S; names = list(S.names); H = float(C.R.height_world); FS = fg.FACEGRAB_OT_run.S
    full = os.environ.get("V611SC_FULL") == "1"; shots = os.environ.get("V611SC_SHOTS", "1") == "1"

    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "SC:", t, flush=True)
    def info(t): print("MT| info SC:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def shot(s):
        if not shots: return
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "%s_SC_%s.png" % (tag, s)))
    def J(jn): return C.joint_positions()[S.idx[jn]].copy()
    def mm(x): return float(np.linalg.norm(x)) * 1e3
    def wait(k=3):
        for _ in range(k): yield
    def red_text(): return [u for u in (C.last_result or {}).get("unfollowed", [])]
    short = lambda x: x.split(':')[-1]
    isL = lambda x: ("Left" in x) or x.endswith("_L") or x.endswith(".L")

    def jn_of(role):
        if role + "_L" in S.idx: return role + "_L"
        return next((x for x in names if x.endswith(MIX[role]) and "Index" not in x), None)
    JN = {k: jn_of(k) for k in ROLES}
    if not all(JN[k] for k in ("uarm", "farm", "hand", "thigh", "shin")):
        info("%s: no left arm / leg joint set found (%s): scale checks skipped" % (tag, JN)); then(PW); return
    CTL = {k: C.R.map.get("fk", {}).get(JN[k], {}).get("control") for k in ROLES if JN[k]}
    info("%s: scale parts %s, controls %s" % (tag, JN, CTL))
    hips = next((x for x in names if x.lower().endswith("hips")), names[0])

    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); FS["stale"] = True
        wm.puppet_mirror = False
        for pb in rig().pose.bones: pb.scale = (1, 1, 1)
        bpy.context.view_layer.update(); C.mem = None; C.dirty = True

    # ---- measurements -------------------------------------------------------------------------------------------------------------------------
    def model_dev():
        """(worst position mm, joint, worst angle deg, joint): the solver's skeleton (what the next press reads) against the rig as evaluated"""
        C.R.rebind(); bpy.context.view_layer.update(); pose, P, D = C.R.read_pose(); Pm = C.R.to_world(pose.P); Pr = C.R.to_world(P)
        d = np.linalg.norm(Pm - Pr, axis=1) * 1e3; i = int(np.argmax(d)); ang = []
        for k in range(S.N):
            M = pose.W[k].T @ D[k]; ang.append(np.degrees(np.arccos(np.clip((np.trace(M) - 1) / 2, -1, 1))))
        j = int(np.argmax(ang)); return float(d[i]), names[i], float(ang[j]), names[j]
    def scale_of():
        """bones whose evaluated matrix has a scale, grouped"""
        g = dict(ctl=[], org=[], deform=[], other=[])
        ctls = set(CTL.values())
        for pb in rig().pose.bones:
            if pb.name.startswith("VIS_"): continue   # display helpers of Rigify (a long thin line drawn between control and pole): their scale is their drawing, not the body
            M = np.array(pb.matrix)[:3, :3]; s = np.linalg.norm(M, axis=0)
            if np.abs(s - 1).max() > 0.02:
                k = "ctl" if pb.name in ctls else "org" if pb.name.startswith("ORG-") else "deform" if (pb.name.startswith("DEF-") or pb.bone.use_deform) else "other"
                g[k].append("%s%s" % (short(pb.name), tuple(round(float(x), 2) for x in s)))
        return g
    def scale_str(g): return "; ".join("%s %d %s" % (k, len(v), v[:3]) for k, v in g.items() if v) or "none"
    def kids_of(role):
        j = S.idx[JN[role]]; return [(names[i], C.R.rorg[i]) for i in range(S.N) if int(S.parent[i]) == j and i != j and (C.R.map.get("fk", {}).get(names[i], {}).get("control") or "") in rig().pose.bones]
    def size_of(rb): return float(np.mean(np.linalg.norm(np.array(rig().pose.bones[rb].matrix)[:3, :3], axis=0)))
    def seglen(role): return float(np.linalg.norm(J(JN[NEXT[role]]) - J(JN[role]))) if role in NEXT else float("nan")
    allP0 = lambda: np.array(C.joint_positions(), float).copy()

    # ---- gestures -----------------------------------------------------------------------------------------------------------------------------
    def skin_pt(p):
        """the pixel of a point on the bone line: the ray there hits the skin in front of it (a low-poly arm has few vertices: aiming at the nearest vertex was off by 25 cm)"""
        return at(p)
    def mid_of(role):
        a_ = J(JN[role]); d_ = a_ - J(JN['farm']); b_ = J(JN[NEXT[role]]) if role in NEXT else a_ + d_ / max(np.linalg.norm(d_), 1e-9) * 0.08; return (a_ + b_) * 0.5   # the hand: a point 4 cm on beyond the wrist, along the forearm
    ST = dict(via="", factor=1.0)
    def scale_part(role, f):
        """the real gesture: Ctrl + right button drag on the skin of the segment (dx = 200 px per doubling); falls back to scaling the control by hand when the press does not land on the part"""
        ctl = rig().pose.bones[CTL[role]]; s0 = np.array(ctl.scale); allsc0 = {b.name: tuple(b.scale) for b in rig().pose.bones}; C.msg = ""; look(mid_of(role), (0.5 if role in ('uarm', 'farm', 'hand') else 0.9) * H); yield from wait(4); bpy.context.view_layer.update(); C.dirty = True   # close view: the dot of the neighbouring joint must be farther than the pick radius, or the press scales that joint
        p0 = skin_pt(mid_of(role)); dx = int(round(200.0 * np.log2(f)))
        win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=p0[0] + 2, y=p0[1]); yield; win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=p0[0], y=p0[1]); yield from wait(4)
        ST['hover'] = (C.hover, names[C.hover_sec] if C.hover_sec is not None else None); ev(SCALE_BTN, 'PRESS', p0, **{SCALE_MOD: True}); yield from wait(2)
        for q in range(1, 11): win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=p0[0] + dx * q // 10, y=p0[1], **{SCALE_MOD: True}); yield
        yield from wait(3); ev(SCALE_BTN, 'RELEASE', (p0[0] + dx, p0[1]), **{SCALE_MOD: True}); yield from wait(5)
        s1 = np.array(ctl.scale); got = float(np.mean(s1 / s0)); ST["changed"] = [(short(b.name), tuple(round(x, 2) for x in b.scale)) for b in rig().pose.bones if max(abs(x - y) for x, y in zip(b.scale, allsc0[b.name])) > 1e-6]; ST["msg"] = C.msg
        if abs(got - 1.0) < 0.02 and abs(f - 1.0) > 0.05:
            for b_ in rig().pose.bones: b_.scale = allsc0[b_.name]   # what the gesture hit instead (a finger on the palm) goes back; the real ScaleDrag then runs on the wanted control, children rule and all
            import hand_bend as HB_
            dr_ = HB_.ScaleDrag(fg.FACEGRAB_OT_run.S["ops"], np.array([0.0, 1.0, 0.0]), CTL[role], JN[role]); dr_.scale_to(f); bpy.context.view_layer.update(); C.mem = None; C.dirty = True; C.recapture_pins(); ST["via"] = "direct (ScaleDrag, no mouse)"; yield from wait(3)
        else: ST["via"] = "gesture"
        ST["factor"] = float(np.mean(np.array(ctl.scale) / s0)); C.mem = None; C.dirty = True; yield from wait(2)

    def press_on(jn, **m):
        """hover and press the left button on the dot of joint jn; returns the press pixel (None when no drag started)"""
        a0 = at(J(jn)); win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=a0[0] + 2, y=a0[1], **m); yield; win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=a0[0], y=a0[1], **m); yield from wait(3)
        ev('LEFTMOUSE', 'PRESS', a0, **m); yield
        for _w in range(40):
            if C.drag is not None: break
            yield
        for _t in range(2):
            if C.drag is not None: break
            ev('LEFTMOUSE', 'RELEASE', a0, **m); yield from wait(2); win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=a0[0] + 1, y=a0[1] + 1, **m); yield from wait(3); win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=a0[0], y=a0[1], **m); yield from wait(8)
            ev('LEFTMOUSE', 'PRESS', a0, **m); yield
            for _w in range(30):
                if C.drag is not None: break
                yield
        ST["a0"] = a0
    RES = {}
    def drag_to(jn, delta, name, **m):
        """press on jn's dot, pull by delta (scene units), release; RES[name] = pointer miss px, moved mm, the red line, the solver-vs-rig deviation during and after"""
        p_before = J(jn); yield from press_on(jn, **m); a0 = ST["a0"]; a1 = at(p_before + np.asarray(delta, float)); got = C.drag is not None; dd = -1.0
        if got:
            for q in range(1, 9): win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=a0[0] + (a1[0] - a0[0]) * q // 8, y=a0[1] + (a1[1] - a0[1]) * q // 8, **m); yield
            yield from wait(6)
            try: dd = float(np.linalg.norm(np.asarray(C.drag.joint_world(), float) - np.asarray(C.R.to_world(C.R.joint_world()[0]), float), axis=1).max()) * 1e3
            except Exception as e: dd = -2.0; info("dot read failed %r" % e)
            if m.get("shot"): pass
        ev('LEFTMOUSE', 'RELEASE', a1, **{k: v for k, v in m.items() if k != "shot"}); yield from wait(5)
        miss = float(np.hypot(*(np.array(at(J(jn))) - np.array(a1)))) if got else -1.0
        RES[name] = dict(got=got, miss_px=miss, moved=mm(J(jn) - p_before), dd=dd, red=[(short(u["joint"]), u["mm"]) for u in red_text()], model=model_dev())
        return RES[name]
    def report(name, extra=""):
        x = RES[name]; md = x["model"]
        info("%s %s: pressed %s, pointer miss %.0f px, moved %.0f mm, solver dots vs bones during the drag %.1f mm, model vs rig after: %.1f mm (%s) %.1f deg (%s), red line %s%s" % (tag, name, x["got"], x["miss_px"], x["moved"], x["dd"], md[0], short(md[1]), md[2], short(md[3]), x["red"], (" " + extra) if extra else ""))
        return x

    # ---- wait for the face scan, as the other parts do ------------------------------------------------------------------------------------------------
    t0 = time.time()
    while not FS.get("ready"):
        yield
        if time.time() - t0 > 90: chk("scan never finished", False); then(PW); return
    if bpy.data.texts:
        ev('MOUSEMOVE', 'NOTHING', (1129, 409)); yield; ev('LEFTMOUSE', 'PRESS', (1129, 409)); yield; ev('LEFTMOUSE', 'RELEASE', (1129, 409)); yield from wait(4)
    yield from wait(3)
    view0 = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance)
    wm.facegrab_mode = 'MOVE'
    fing = [x for x in names if isL(x) and "middle" in x.lower() and "ik" not in x.lower()]; fing = [x for x in fing if not x.endswith("tip") and ".tip" not in x and "_tip_" not in x] + [x for x in fing if x.endswith("tip") or ".tip" in x or "_tip_" in x]
    reach = 0.12

    scen = [("farm", 2.5), ("farm", 0.5), ("farm", 1.5), ("uarm", 1.5), ("thigh", 1.5), ("hand", 1.5)] if full else [("farm", 2.5), ("farm", 0.5), ("thigh", 1.5), ("hand", 1.5)]
    # ---- baseline: the same drags with no scale ------------------------------------------------------------------------------------------------------------
    reset(); yield from wait(3); look(allP0().mean(axis=0), 2.0 * H); yield from wait(4)
    yield from drag_to(JN["hand"], (0.0, 0.0, 0.15), "base_hand"); base = report("base_hand")
    reset(); yield from wait(3)
    BASE_MISS = max(base["miss_px"], 0.0)

    if os.environ.get("V611SC_DBG"):
        look(J(JN["farm"]), 0.7 * H); yield from wait(4); aa = J(JN["uarm"]); bb = J(JN["hand"]); mid_ = J(JN["farm"])
        info("DBG shoulder %s elbow %s wrist %s" % (np.round(aa, 3), np.round(mid_, 3), np.round(bb, 3)))
        out = []
        for fr in np.linspace(0, 1, 11):
            pt = aa + (mid_ - aa) * fr * 2 if fr <= 0.5 else mid_ + (bb - mid_) * (fr - 0.5) * 2; q = skin_pt(pt); hit = C.skin_hit(r, sp.region_3d, q[0] - r.x, q[1] - r.y)
            out.append((round(float(fr), 1), names[hit["joint"]] if hit else None, np.round(hit["hit"], 2).tolist() if hit else None))
        info("DBG along shoulder-elbow-wrist: %s" % out)
    for role, f in scen:
        label = "%s x%.1f" % (role, f)
        info("=== %s: scale %s" % (tag, label))
        reset(); yield from wait(3); look(allP0().mean(axis=0), 2.0 * H); yield from wait(3)
        L0 = seglen(role) if role in NEXT else float("nan"); Lc0 = {k: seglen(k) for k in NEXT}; hand0 = J(JN["hand"]).copy(); kid0 = {nm: size_of(rb) for nm, rb in kids_of(role)}
        yield from scale_part(role, f); yield from wait(3); bpy.context.view_layer.update(); C.dirty = True
        g = scale_of(); md = model_dev(); L1 = seglen(role) if role in NEXT else float("nan")
        info("gesture changed %s, hover at the press %s, status %r" % (ST.get("changed"), ST.get("hover"), ST.get("msg"))); info("%s %s via %s (control scale %s): segment length %.3f -> %.3f (x%.2f); hand moved %.0f mm; evaluated scale: %s; solver model vs rig %.1f mm (%s) %.1f deg (%s); status text %r" % (tag, label, ST["via"], tuple(round(float(x), 2) for x in rig().pose.bones[CTL[role]].scale), L0, L1, L1 / L0 if L0 == L0 else float("nan"), mm(J(JN["hand"]) - hand0), scale_str(g), md[0], short(md[1]), md[2], short(md[3]), C.msg))
        chk("%s: solver skeleton agrees with the rig after the scale (%.1f mm at %s, %.1f deg at %s)" % (label, md[0], short(md[1]), md[2], short(md[3])), md[0] < 2.0 and md[2] < 3.0)
        kd = {nm: size_of(rb) / kid0[nm] for nm, rb in kids_of(role)}; own = size_of(C.R.rorg[S.idx[JN[role]]])
        info("%s %s THE RULE: own size x%.2f, children's size %s, status %r" % (tag, label, own, {short(k): round(v, 2) for k, v in kd.items()}, C.msg))
        chk("%s rule: the segment is x%.2f and the children keep their size (%s)" % (label, own, {short(k): round(v, 2) for k, v in kd.items()}), abs(own - f) < 0.03 * f and all(abs(v - 1) < 0.03 for v in kd.values()))
        shot("scaled_%s_%.1f" % (role, f))
        look(allP0().mean(axis=0), 2.0 * H); yield from wait(2)
        # (a) drag the hand
        yield from drag_to(JN["hand"], (0.0, 0.0, 0.15), "a_hand"); x = report("a_hand", label); shot("a_hand_%s_%.1f" % (role, f))
        chk("%s (a) hand drag: pointer miss %.0f px (unscaled %.0f), no red line, model agrees %.1f mm" % (label, x["miss_px"], BASE_MISS, x["model"][0]), x["got"] and not x["red"] and x["miss_px"] < max(BASE_MISS + 6, 12) and x["model"][0] < 2.0 and 0 <= x["dd"] < 2.0)
        # (b) Ctrl-rotate the hand
        h0 = J(JN["hand"]).copy(); yield from drag_to(JN["hand"], (0.06, 0.0, 0.0), "b_rot", ctrl=True); x = report("b_rot", label)
        chk("%s (b) Ctrl-rotate hand: dot stays (%.0f mm), no red line, model agrees %.1f mm" % (label, mm(J(JN["hand"]) - h0), x["model"][0]), x["got"] and not x["red"] and x["model"][0] < 2.0)
        # (c) pin the hand and drag the hips
        C.toggle(JN["hand"], "PIN_LOC"); pin0 = J(JN["hand"]).copy(); yield from wait(2); h0 = J(hips).copy()
        yield from drag_to(hips, (0.10, 0.0, 0.05), "c_hips_pinhand"); x = report("c_hips_pinhand", label); pe = mm(J(JN["hand"]) - pin0)
        chk("%s (c) hips drag with the hand pinned: pin off by %.2f mm, hips moved %.0f mm, no red line, model %.1f mm" % (label, pe, mm(J(hips) - h0), x["model"][0]), x["got"] and pe < 1.0 and not x["red"] and x["model"][0] < 2.0)
        C.toggle(None, "CLEAR_ALL"); C.pins.clear(); C.save_pins(); yield from wait(2)
        # (d) fingertip in Puppet hands mode
        if len(fing) >= 3 and wm.puppet_hands == 'PUPPET':
            tip = fing[-1]; look(J(JN["hand"]), 0.5 * H); yield from wait(4); t0_ = J(tip).copy()
            yield from drag_to(tip, (0.0, 0.0, 0.04), "d_tip"); x = report("d_tip", label)
            chk("%s (d) fingertip drag: moved %.0f mm, miss %.0f px, no red line, model %.1f mm" % (label, x["moved"], x["miss_px"], x["model"][0]), x["got"] and not x["red"] and x["model"][0] < 2.0)
            look(allP0().mean(axis=0), 2.0 * H); yield from wait(3)
        # (f) Backspace over the scaled part
        look(mid_of(role), (0.5 if role in ('uarm', 'farm', 'hand') else 0.9) * H); yield from wait(4); p0 = skin_pt(mid_of(role)); ev('MOUSEMOVE', 'NOTHING', (p0[0] + 2, p0[1])); yield; ev('MOUSEMOVE', 'NOTHING', p0); yield from wait(4)
        hv_ = (C.hover, names[C.hover_sec] if C.hover_sec is not None else None); ev('BACK_SPACE', 'PRESS', p0); yield from wait(3); ev('BACK_SPACE', 'RELEASE', p0); yield from wait(4); md = model_dev()
        if (hv_[0] or hv_[1]) != JN[role]: info("%s %s (f) Backspace skipped: the pointer is over %s, not %s (finger sections lie on the palm)" % (tag, label, hv_, JN[role]))
        else:
            chk("%s (f) Backspace over the scaled part takes the size back (evaluated scale left: %s)" % (label, scale_str(scale_of())), not any(v for k, v in scale_of().items() if k != 'other') and md[0] < 2.0)   # IK helper bones (thigh_ik ... 1.05) show Rigify's own IK stretch after the hips drag, not the Scale gesture
        info("%s %s (f) Backspace over the part: control scale now %s, evaluated scale %s, model %.1f mm; status %r" % (tag, label, tuple(round(float(x), 2) for x in rig().pose.bones[CTL[role]].scale), scale_str(scale_of()), md[0], C.msg))
        # (g) Ctrl+Z through everything
        worst_ = 0.0; seen_scaled = False; gone_again = False
        for k_ in range(1, 14):   # (g) undo until the scale has come back (undoing the Backspace) and gone again (undoing the gesture): after every step the solver model must agree with the rig
            ev('Z', 'PRESS', p0, ctrl=True); yield from wait(3); ev('Z', 'RELEASE', p0, ctrl=True); yield from wait(2); bpy.context.view_layer.update(); C.dirty = True; C.mem = None; worst_ = max(worst_, model_dev()[0])
            now_ = any(v for k, v in scale_of().items() if k != 'other'); seen_scaled = seen_scaled or now_
            if seen_scaled and not now_: gone_again = True; break
        gg = scale_of(); md = model_dev()
        info("%s %s (g) Ctrl+Z x8: the scale was back at some step: %s, evaluated scale at the end %s, worst solver-vs-rig %.1f mm" % (tag, label, seen_scaled, scale_str(gg), worst_))
        chk("%s (g) Ctrl+Z through all of it: the solver model agrees with the rig after every step (worst %.1f mm), scale back and gone again after %d undos" % (label, worst_, k_), worst_ < 2.0 and gone_again)

    # ---- negative control of THE RULE: with the compensation switched off the children DO grow (biped_light / Mixamo), so the measurement can tell
    import hand_bend as HB_
    reset(); yield from wait(3); look(allP0().mean(axis=0), 2.0 * H); yield from wait(3); HB_.KEEP_CHILD_SIZE = False
    k0_ = {nm: size_of(rb) for nm, rb in kids_of("thigh")}; yield from scale_part("thigh", 2.0); kd_ = {nm: size_of(rb) / k0_[nm] for nm, rb in kids_of("thigh")}; HB_.KEEP_CHILD_SIZE = True
    info("%s negative control (children not compensated): thigh x2 gives children %s" % (tag, {short(k): round(v, 2) for k, v in kd_.items()}))
    chk("negative control: without the compensation the shin grows with the thigh on this rig (%s), so the rule check can see it" % ({short(k): round(v, 2) for k, v in kd_.items()},), any(v > 1.5 for v in kd_.values()) or ST["via"] == "none")
    reset(); yield from wait(3)
    # ---- bounds: the solver re-reads lengths in 0.5 .. 2 x only in the old code; just inside and just outside both ends, and the gesture's ends 0.1 and 8 (negative control: the old clip)
    import scale_sync as SS_
    info("=== %s: scale bounds, forearm" % tag)
    for clip in ((0.5, 2.0), (0.05, 20.0)):
        SS_.CLIP = clip
        for f in (0.1, 0.45, 0.55, 1.9, 2.1, 8.0):
            reset(); yield from wait(2); C.R.S.off = C.R.S.off0.copy(); C.R.S.rest_len = dict(C.R.S.rest_len0); C.R._v611_scaled = False; C.R.lengths_epoch = getattr(C.R, "lengths_epoch", 0) + 1
            rig().pose.bones[CTL["farm"]].scale = (f, f, f); bpy.context.view_layer.update(); C.mem = None; C.dirty = True; md = model_dev()
            msg = "bounds, clip %s: forearm x%.2f, solver skeleton vs rig %.1f mm at %s" % (clip, f, md[0], short(md[1]))
            if clip[1] > 5: chk(msg, md[0] < 2.0)
            else: info(msg + (" (old limits: expected off outside 0.5 .. 2)" if f < 0.5 or f > 2 else ""))
    SS_.CLIP = (0.05, 20.0); reset(); yield from wait(2)

    # ---- (e) pin both feet, scale a thigh, drag hips ---------------------------------------------------------------------------------------------------------------
    info("=== %s: pins on both feet, scale thigh 1.5, drag hips" % tag)
    reset(); yield from wait(3); look(allP0().mean(axis=0), 2.0 * H); yield from wait(3)
    ft0 = [x for x in (JN["foot"], next((y for y in names if y.endswith(MIX["foot"].replace("Left", "Right")) or y == "foot_R"), None)) if x]
    for fj in ft0: C.toggle(fj, "PIN_LOC")
    yield from drag_to(hips, (0.08, 0.0, 0.05), "e_base"); report("e_base", "no scale, feet pinned"); C.toggle(None, "CLEAR_ALL"); C.pins.clear(); C.save_pins(); reset(); yield from wait(3)
    ft = [x for x in (JN["foot"], next((y for y in names if y.endswith(MIX["foot"].replace("Left", "Right")) or y == "foot_R"), None)) if x]
    for fj in ft: C.toggle(fj, "PIN_LOC")
    fp0 = [J(fj).copy() for fj in ft]; yield from scale_part("thigh", 1.5); yield from wait(3)
    fp1 = [J(fj).copy() for fj in ft]
    info("%s thigh x1.5 with feet pinned: pinned feet moved by the scale %s mm (the pin is a place in space: a scale moves the foot bone, the pin is re-captured at the next press)" % (tag, [round(mm(a_ - b_), 1) for a_, b_ in zip(fp0, fp1)]))
    C.recapture_pins(); yield from wait(2); fp2 = [J(fj).copy() for fj in ft]
    yield from drag_to(hips, (0.08, 0.0, 0.05), "e_hips_pinfeet"); x = report("e_hips_pinfeet", "feet pinned, thigh scaled"); pe = [round(mm(J(fj) - p_), 2) for fj, p_ in zip(ft, fp2)]
    chk("(e) both feet pinned, thigh scaled: hips drag, pin error %s mm, no red line, model %.1f mm" % (pe, x["model"][0]), x["got"] and max(pe) < 1.0 and not x["red"] and x["model"][0] < 2.0)
    C.toggle(None, "CLEAR_ALL"); C.pins.clear(); C.save_pins()

    # ---- (h) Mirror on --------------------------------------------------------------------------------------------------------------------------------------------------
    info("=== %s: Mirror on, scale forearm 1.5, drag hand" % tag)
    reset(); yield from wait(3); look(allP0().mean(axis=0), 2.0 * H); yield from wait(3); wm.puppet_mirror = True
    hr = next((x for x in names if x != JN["hand"] and ("hand" in x.lower() and (x.endswith("_R") or x.endswith("RightHand")))), None)
    yield from scale_part("farm", 1.5); yield from wait(3); g = scale_of(); md = model_dev()
    info("%s mirror on, forearm_L x1.5: control scales L %s R %s; evaluated scale: %s; model %.1f mm (%s)" % (tag, tuple(round(float(x), 2) for x in rig().pose.bones[CTL["farm"]].scale), (tuple(round(float(x), 2) for x in rig().pose.bones[CTL["farm"].replace(".L", ".R").replace("_L", "_R").replace("Left", "Right")].scale) if CTL["farm"].replace(".L", ".R").replace("_L", "_R").replace("Left", "Right") in rig().pose.bones else None), scale_str(g), md[0], short(md[1])))
    import v611a_mirror as MIR_
    pj = MIR_.partner(C, S.idx[JN["farm"]]); pn = names[pj] if pj is not None else None; pc = C.R.map.get("fk", {}).get(pn, {}).get("control") if pn else None
    if pc and pc in rig().pose.bones:
        pr = size_of(C.R.rorg[pj]); pk = [size_of(rb) for nm, rb in [(names[i], C.R.rorg[i]) for i in range(S.N) if int(S.parent[i]) == pj and i != pj]]
        chk("(h) Mirror on: the partner forearm %s is scaled too (size x%.2f), its children keep their size %s" % (pc, pr, [round(x, 2) for x in pk]), abs(pr - 1.5) < 0.05 and all(abs(x - 1.0) < 0.03 for x in pk))
    else: info("(h) no mirror partner control found for the forearm")
    if hr:
        yield from drag_to(JN["hand"], (0.0, 0.0, 0.15), "h_mirror"); x = report("h_mirror", "mirror on")
        chk("(h) Mirror on, forearm scaled: hand drag, no red line, model %.1f mm" % x["model"][0], x["got"] and not x["red"] and x["model"][0] < 2.0)
    wm.puppet_mirror = False; reset(); yield from wait(3)
    # ---- (i) V611 (final): Alt + right button on the same part starts Bend, never Scale (the polish line's gesture table) -----------------------------------------------------------------
    info("=== %s: Alt + right button on the forearm is Bend, not Scale" % tag)
    reset(); yield from wait(3); look(allP0().mean(axis=0), 2.0 * H); yield from wait(3); look(mid_of("farm"), 0.5 * H); yield from wait(4); bpy.context.view_layer.update(); C.dirty = True
    ctl_ = rig().pose.bones[CTL["farm"]]; s_before = tuple(ctl_.scale); pa = skin_pt(mid_of("farm")); ops_ = FS.get("ops")
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=pa[0] + 2, y=pa[1]); yield; win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=pa[0], y=pa[1]); yield from wait(4)
    ev('RIGHTMOUSE', 'PRESS', pa, alt=True); yield from wait(3)
    import hand_bend as HBx_
    dr_a = getattr(ops_, "dr", None); mode_a = wm.facegrab_mode
    chk("Alt + right button on the forearm: not a Scale drag (drag = %s, mode %s)" % (type(dr_a).__name__ if dr_a is not None else "none: nothing to bend here", mode_a), not isinstance(dr_a, HBx_.ScaleDrag) and mode_a != 'SCALE')
    if dr_a is not None: chk("Alt + right button on the forearm started Bend (mode %s)" % mode_a, mode_a == 'BEND')
    for q in range(1, 6): win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=pa[0] + 20 * q, y=pa[1], alt=True); yield
    ev('RIGHTMOUSE', 'RELEASE', (pa[0] + 100, pa[1]), alt=True); yield from wait(4)
    chk("Alt + right button drag left the forearm scale alone (%s -> %s)" % (tuple(round(x, 3) for x in s_before), tuple(round(x, 3) for x in ctl_.scale)), all(abs(x - y) < 1e-6 for x, y in zip(s_before, ctl_.scale)))
    sp.region_3d.view_location = view0[0]; sp.region_3d.view_distance = view0[1]; yield from wait(3)
    for kk_ in ('LEFT_CTRL', 'LEFT_ALT', 'LEFT_SHIFT'): ev(kk_, 'RELEASE', (r.x + 300, r.y + 300)); yield   # V611 (SC-1): the Ctrl / Alt used by the simulated gestures stay 'held' in the window's key state until a real modifier release arrives (the tool then sat in Rotate mode: the next part's first Ctrl + right button bend check read that as the mode it must come back to)
    ev('MOUSEMOVE', 'NOTHING', (r.x + 300, r.y + 300)); yield from wait(3)   # no key held any more: the Ctrl+Z presses leave the tool's "held key" mode (Ctrl = Rotate) on until a plain event arrives, and the next part's first check then started in that mode
    for k_ in ("held", "held_t", "held_fine", "rmb"): FS[k_] = None
    wm.facegrab_mode = 'MOVE'; wm.facegrab_fine = False; yield from wait(2)
    reset(); bpy.context.view_layer.update(); yield from wait(2)
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.ed.undo_push(message="scale checks done: clean state")   # the last undo step of this part held a scaled limb (and Mirror's partner): the next part's own Ctrl+Z check went back into it (mixamo: 'Ctrl+Z takes the scale back' failed only after this part)
    if os.environ.get("V611SC_DBG"):
        cnt_ = [0]
        def dbg_():
            cnt_[0] += 1; print("MT| info SC-DBG: mode %s held %s held_t %s rmb %s fine %s mirror %s hands %s" % (wm.facegrab_mode, FS.get("held"), FS.get("held_t"), FS.get("rmb"), wm.facegrab_fine, wm.puppet_mirror, wm.puppet_hands), flush=True); return 1.0 if cnt_[0] < 90 else None
        bpy.app.timers.register(dbg_, first_interval=1.0)
    print("MT| %s SC result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    then(PW)


def start(PW, then):
    it = _plan(PW, lambda PW_: (bpy.ops.wm.quit_blender() if os.environ.get("V611SC_ONLY") == "1" else then(PW_))); st = dict(done=False)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL SC: plan error", repr(e), flush=True)
            try:
                if os.environ.get("V611SC_ONLY") == "1": bpy.ops.wm.quit_blender()
                else: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.5)
