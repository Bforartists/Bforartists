"""v611i_test.py - V611 (I): integration checks of the final pass, real window with simulated mouse events.
Run after the slice A checks (v611a_test.start hands over to it; V611I_ONLY=1 runs only this part, V611I_FULL=1 adds the long measurements I3 / I4 / I6):
  I2  press priority in Puppet hands mode: the hand dot, a fingertip, the palm through the level (Ctrl + wheel down)
  I3  elastic feel (FULL): a 300 mm hand pull at Elastic 0 / 0.4 / 1, with and without the feet pinned: travel of spine, chest, hips, head, other shoulder, pin error
  I4  Simplify / GPU subdivision preference / muted control-rig constraints come back when the tool ends, and a Restart does the whole start again (FULL)
  I6  per-mouse-move cost of a body drag, a face drag, a Smooth stroke and a Bend hover (FULL)
Prints `MT| ok ...`, `MT| FAIL ...`, `MT| info ...`, and one `MT| TABLE ...` line per measured row. The plan is a generator: every `yield` lets the window process the simulated events."""
import bpy, os, re, time, json
import face_grab as fg
import numpy as np
from bpy_extras import view3d_utils


def _plan(PW, then):
    C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; n = dict(ok=0, bad=0); tag = os.environ.get("MARRY_TAG", "rig")
    FULL = os.environ.get("V611I_FULL") == "1"
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; S = C.R.S; names = list(S.names); H = float(C.R.height_world); FS = fg.FACEGRAB_OT_run.S

    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "I:", t, flush=True)
    def info(t): print("MT| info I:", t, flush=True)
    def table(t): print("MT| TABLE", tag, t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def J(jn): return C.joint_positions()[S.idx[jn]].copy()
    def mm(x): return float(np.linalg.norm(x)) * 1e3
    def wait(k=3):
        for _ in range(k): yield
    def shot(s):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "%s_I_%s.png" % (tag, s)))
    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); FS["stale"] = True
    def skin_here(p):
        P = FS["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def ctrl_point(rx, side_ok):
        """screen point of the skin vertex nearest to the eye among the skin the best matching control reaches (weight above 60 % of its maximum): where a palm / master control of the left hand really is"""
        P = FS["ops"].world.read(); eye = np.array(sp.region_3d.view_matrix.inverted().translation); best = None
        for i, nm in enumerate(FS["scan"].names):
            if not re.search(rx, nm, re.I) or not side_ok(nm): continue
            w = FS["scan"].W[i]; vv = np.nonzero(w > 0.6 * w.max())[0]
            if len(vv) == 0: continue
            k = vv[np.argmin(np.linalg.norm(P[vv] - eye, axis=1))]; d = float(np.linalg.norm(P[k] - eye))
            if best is None or d < best[0]: best = (d, nm, k)
        return (at(P[best[2]]), best[1]) if best else (None, None)
    def body_chosen(): return (not FS["cands"]) or FS["cands"][FS.get("ci_pos", 0)] == fg.BODY
    def chosen_name(): return FS["scan"].names[FS["choice"]] if FS.get("choice") is not None else None
    def settle_on(q, k=10):
        ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1] + 1)); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(k)
    def press_drag(q, delta_px, steps=10, release=True, wait_start=40):
        """press at q, wait for ANY drag (puppet or face) to start, move by delta_px, release. Returns (started, kind)"""
        ev('LEFTMOUSE', 'PRESS', q); yield
        for _w in range(wait_start):
            if C.drag is not None or FS.get("drag") is not None: break
            yield
        kind = "puppet" if C.drag is not None else ("face" if FS.get("drag") is not None else None)
        for k in range(1, steps + 1): ev('MOUSEMOVE', 'NOTHING', (q[0] + delta_px[0] * k // steps, q[1] + delta_px[1] * k // steps)); yield
        yield from wait(6)
        if release: ev('LEFTMOUSE', 'RELEASE', (q[0] + delta_px[0], q[1] + delta_px[1])); yield from wait(5)
        return kind

    t0 = time.time()
    while not FS.get("ready"):
        yield
        if time.time() - t0 > 240: chk("scan never finished", False); return
    if bpy.data.texts:
        ev('MOUSEMOVE', 'NOTHING', (1129, 409)); yield; ev('LEFTMOUSE', 'PRESS', (1129, 409)); yield; ev('LEFTMOUSE', 'RELEASE', (1129, 409)); yield from wait(4)
    yield from wait(3)
    isL = lambda x: ("Left" in x) or x.endswith("_L") or x.endswith(".L")
    isR = lambda x: ("Right" in x) or x.endswith("_R") or x.endswith(".R")
    hipsn = next((x for x in names if x.lower().endswith("hips")), names[0])
    handn = next((x for x in names if isL(x) and (x.endswith("LeftHand") or x == "hand_L")), None); rhand = next((x for x in names if isR(x) and (x.endswith("RightHand") or x == "hand_R")), None)
    lfoot = next((x for x in names if x.endswith("LeftFoot") or x == "foot_L"), None); rfoot = next((x for x in names if x.endswith("RightFoot") or x == "foot_R"), None)
    chestn = next((x for x in names if x.endswith("Spine2") or x.endswith("spine3")), None); spine1 = next((x for x in names if re.search(r"(^|:)spine1$|(^|:)Spine$", x)), None)
    headn = next((x for x in names if re.search(r"(^|[:_])head$", x, re.I)), None); shoR = next((x for x in names if x == "clav_R" or x.endswith("RightShoulder")), None)
    mid = [x for x in names if isL(x) and ("middle" in x.lower()) and "ik" not in x.lower()]
    mid = [x for x in mid if not (x.endswith("tip") or ".tip" in x or "_tip_" in x)] + [x for x in mid if (x.endswith("tip") or ".tip" in x or "_tip_" in x)]
    info("rig %s: hand %s rhand %s feet %s %s chest %s spine1 %s head %s other shoulder %s middle chain %s" % (tag, handn, rhand, lfoot, rfoot, chestn, spine1, headn, shoR, mid))
    view0 = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance)
    full_view = lambda: (look(view0[0], view0[1]), None)[1]

    def drag_dot(jn, delta, steps=10, hold=False):
        """a press right on the dot of joint jn (like the A part)"""
        p0 = J(jn); a0 = at(p0); a1 = at(p0 + np.asarray(delta, float))
        ev('MOUSEMOVE', 'NOTHING', (a0[0] + 2, a0[1])); yield; ev('MOUSEMOVE', 'NOTHING', a0); yield from wait(4)
        ev('LEFTMOUSE', 'PRESS', a0); yield
        for _w in range(40):
            if C.drag is not None: break
            yield
        started = C.drag is not None
        if not started: info("press on %s at %s started no drag: hover %r cands %s ci_pos %s choice %s hands %s drag %r" % (jn, a0, C.hover, FS.get("cands"), FS.get("ci_pos"), FS.get("choice"), wm.puppet_hands, FS.get("drag")))
        jd = S.names[C.drag.jd] if started else None
        for q in range(1, steps + 1): ev('MOUSEMOVE', 'NOTHING', (a0[0] + (a1[0] - a0[0]) * q // steps, a0[1] + (a1[1] - a0[1]) * q // steps)); yield
        yield from wait(6)
        times = list(getattr(C.drag, "times", []) or []) if started else []
        if not hold: ev('LEFTMOUSE', 'RELEASE', a1); yield from wait(5)
        return started, jd, times

    # ================================================================ I2: press priority in Puppet hands mode
    wm.puppet_hands = 'PUPPET'; reset(); yield from wait(3)
    if handn:
        # (a) the hand dot at the default zoom
        full_view(); yield from wait(4); q = at(J(handn)); yield from settle_on(q, 12)
        info("state: level %r prefer %r hands %r mode %r body %r" % (FS.get("level"), FS.get("prefer_body"), wm.puppet_hands, wm.facegrab_mode, wm.facegrab_body))
        info("over the hand dot: face candidates %s, chosen position %s, body tool hover %r" % ([FS["scan"].names[c] if c != fg.BODY else "BODY" for c in FS["cands"]], FS.get("ci_pos"), C.hover))
        chk("I2 hover over the hand dot shows the body tool (no face control chosen; hover joint %r)" % C.hover, body_chosen() and C.hover == handn); shot("hand_dot_hover")
        h0 = J(handn); st, jd, _t = yield from drag_dot(handn, (0.0, 0.0, 0.2), steps=8)
        chk("I2 a press on the hand dot starts a puppet drag of %s (started %s) and the hand moved %.0f mm" % (jd, st, mm(J(handn) - h0)), st and jd == handn and mm(J(handn) - h0) > 100)
        reset(); yield from wait(3)
        # (b) a fingertip: press on the SKIN at the tip (zoomed in), pull the finger chain
        if len(mid) >= 3:
            tipn = mid[-1]; look(J(handn), 0.45 * H); yield from wait(6); q = skin_here(J(tipn)); yield from settle_on(q, 12)
            info("over the fingertip skin: candidates %s, hover %r sec %r" % ([FS["scan"].names[c] if c != fg.BODY else "BODY" for c in FS["cands"]], C.hover, S.names[C.hover_sec] if C.hover_sec is not None else None))
            before = {j: J(j) for j in mid}; hand0 = J(handn)
            kind = yield from press_drag(q, (0, -60), steps=10)
            moved = {j: mm(J(j) - before[j]) for j in mid}
            chk("I2 a press on a fingertip pulls the finger chain through the puppet (drag kind %s; finger joints moved %s mm, hand %.0f mm)" % (kind, {j.split(':')[-1][-12:]: round(v) for j, v in moved.items()}, mm(J(handn) - hand0)), kind == "puppet" and max(moved.values()) > 30 and sum(1 for v in moved.values() if v > 3) >= 2)
            reset(); yield from wait(3)
        # (c) the palm / master controls through the level: Ctrl + wheel down from the body
        pal = [i for i, nm in enumerate(FS["scan"].names) if re.search(r"(palm|master)", nm, re.I)]
        if pal and len(mid) >= 2:
            look(J(handn), 0.45 * H); yield from wait(6); q, cn_ = ctrl_point(r"(palm|master)", isL); info("palm point: skin of control %s at %s" % (cn_, q)); yield from settle_on(q, 12)
            offered = [FS["scan"].names[c] for c in FS["cands"] if c != fg.BODY]
            info("over the palm: offered %s, body chosen %s, hover %r" % (offered, body_chosen(), C.hover))
            has = any(re.search(r"(palm|master)", x, re.I) for x in offered)
            chk("I2 over the palm the body tool is the default (palm / master controls offered: %s, body chosen %s)" % (offered[:4], body_chosen()), (not has) or body_chosen())
            if has:
                ev('WHEELDOWNMOUSE', 'PRESS', q, ctrl=True); yield from wait(6)
                nm = chosen_name(); info("after Ctrl + wheel down: chosen %s, level %s, share %s" % (nm, FS.get("level"), FS.get("ci_pos")))
                chk("I2 Ctrl + wheel down over the palm offers a palm / master control (chosen %s)" % nm, nm is not None and re.search(r"(palm|master|thumb|index|middle|ring|pinky)", nm, re.I) is not None)
                if nm:
                    pb = rig().pose.bones[nm]; w0 = np.array((rig().matrix_world @ pb.matrix).translation); P0 = FS["ops"].P.copy()
                    kind = yield from press_drag(q, (0, -50), steps=10, release=False)
                    w1 = np.array((rig().matrix_world @ rig().pose.bones[nm].matrix).translation); dP = float(np.abs(FS["ops"].P - P0).max()) * 1e3
                    chk("I2 a drag after the level step moves that control (drag kind %s, %s moved %.1f mm, skin moved up to %.1f mm)" % (kind, nm, mm(w1 - w0), dP), kind == "face" and (mm(w1 - w0) > 2 or dP > 3))
                    ev('LEFTMOUSE', 'RELEASE', (q[0], q[1] - 50)); yield from wait(5)
                reset(); yield from wait(4); ev('MOUSEMOVE', 'NOTHING', (q[0] + 2, q[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(6); ev('HOME', 'PRESS', q); yield from wait(6)
                chk("I2 Home goes back to the automatic level and the body tool is the default again over the palm (level %r, body chosen %s)" % (FS.get("level"), body_chosen()), FS.get("level") is None and body_chosen())
            reset(); yield from wait(3)
        else: info("no palm / master control on this rig: palm check skipped")
        full_view(); yield from wait(4)
        # (d) CONTROLS mode keeps the old behaviour: the hand control is the default over the palm
        wm.puppet_hands = 'CONTROLS'; yield from wait(2)
        if pal and len(mid) >= 2:
            look(J(handn), 0.45 * H); yield from wait(6); q, cn_ = ctrl_point(r"(palm|master)", isL); yield from settle_on(q, 12)
            info("CONTROLS over the palm: candidates %s, chosen %s" % ([FS["scan"].names[c] if c != fg.BODY else "BODY" for c in FS["cands"]], chosen_name()))
            chk("I2 in CONTROLS mode the face grab keeps the hand (a finger / palm control chosen: %s)" % chosen_name(), chosen_name() is not None)
        wm.puppet_hands = 'PUPPET'; full_view(); reset(); yield from wait(4)
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.auto()   # a held level (the Ctrl + wheel above) is the animator's own choice and stays until Home / Auto: the next parts start automatic
        yield from wait(3)
        ev('MOUSEMOVE', 'NOTHING', (r.x + 4, r.y + 4)); yield from wait(4)
    else: info("no left hand joint: I2 skipped")

    if not FULL:
        print("MT| %s I result %d ok, %d failed; I3 (pins exact under Elastic), I4 (restore on exit, Restart) and I6 (timings) did NOT run (V611I_FULL not set)" % (tag, n["ok"], n["bad"]), flush=True)   # V611 (R2-S8): the result line says what did not run
        then(PW); return

    # ================================================================ I3: elastic feel
    if handn and hipsn and lfoot and rfoot and chestn:
        full_view(); yield from wait(4)
        sx = 1.0 if J(handn)[0] >= J(hipsn)[0] else -1.0; SC = H / 1.8; delta = (sx * 0.2121 * SC, 0.0, 0.2121 * SC)   # V611 (R2-S8): pulls and thresholds scale with the character's height (300 mm was absolute: the same pull meant something else on every rig)
        tr = dict(spine=spine1 or hipsn, chest=chestn, hips=hipsn, head=headn or chestn, shoulderR=shoR or rhand)
        import solve_puppet as SP_
        rows = {}; dirs = (("up", (0.0, 0.0, 0.30 * SC)), ("side", delta))   # a 300 mm pull straight up, and one 212 mm sideways + 212 mm up
        for dn, dl_ in dirs:
            for pinned in (True, False):
                for el in (0.0, 0.4, 1.0):
                    wm.puppet_elastic = el; yield from wait(2); reset(); yield from wait(3)
                    if pinned: C.toggle(lfoot, "PIN_LOC"); C.toggle(rfoot, "PIN_LOC")
                    P0 = {k: J(v) for k, v in tr.items()}; f0 = (J(lfoot), J(rfoot)); h0 = J(handn)
                    st, jd, _t = yield from drag_dot(handn, dl_, steps=14)
                    row = {k: round(mm(J(v) - P0[k]), 1) for k, v in tr.items()}; row["hand"] = round(mm(J(handn) - h0), 0); row["foot_err"] = round(max(mm(J(lfoot) - f0[0]), mm(J(rfoot) - f0[1])), 3) if pinned else None; row["unf"] = len(((C.last_result or {}).get("unfollowed", [])))
                    rows[(dn, pinned, el)] = row; table("I3 %s pinned=%s elastic=%.1f %s started=%s" % (dn, pinned, el, json.dumps(row), st))
                    C.toggle(None, "CLEAR_ALL")
        for dn, _d in dirs:
            for pinned in (True, False):
                r0, r4, r1 = rows[(dn, pinned, 0.0)], rows[(dn, pinned, 0.4)], rows[(dn, pinned, 1.0)]
                if dn == "up":
                    chk("I3 pull %s, pinned=%s: chest travel %.1f mm at 0, %.1f at 0.4, %.1f at 1 (0: the trunk stays, under 8 mm and under a quarter of the value at 1; 1 over 20 and not below 0.4)" % (dn, pinned, r0["chest"], r4["chest"], r1["chest"]), r0["chest"] < 8.0 * SC and r0["chest"] < 0.25 * r1["chest"] and r1["chest"] > 20.0 * SC and r1["chest"] >= r4["chest"] - 0.5 and r4["chest"] >= r0["chest"] - 0.5)
                    if not pinned: chk("I3 pull %s, no pins: hips travel %.1f mm at 0, %.1f at 0.4, %.1f at 1 (hips shift at 1: over 3 mm and 3 mm more than at 0)" % (dn, r0["hips"], r4["hips"], r1["hips"]), r1["hips"] > 3.0 * SC and r1["hips"] > r0["hips"] + 3 * SC)
                else: info("I3 pull %s (an arm already stretched out sideways reaches by itself, the body hardly has to follow), pinned=%s: chest %.1f / %.1f / %.1f mm, head %.1f / %.1f / %.1f mm at Elastic 0 / 0.4 / 1" % (dn, pinned, r0["chest"], r4["chest"], r1["chest"], r0["head"], r4["head"], r1["head"]))
                if pinned: chk("I3 pull %s: pins exact at every Elastic: foot error %s mm (limit 0.1)" % (dn, [rows[(dn, True, e)]["foot_err"] for e in (0.0, 0.4, 1.0)]), all(rows[(dn, True, e)]["foot_err"] < 0.1 for e in (0.0, 0.4, 1.0)))
        if os.environ.get("V611I_G4"):   # V611 (G4): the response of the chest to the Elastic slider along the whole slider (V611I_G4 = the slider values, e.g. "0,0.2,0.4,0.6,0.8,1"): a 300 mm hand pull straight up, with and without the feet pinned
            g4 = {}
            for pinned in (False, True):
                for el in [float(x) for x in os.environ["V611I_G4"].split(",")]:
                    wm.puppet_elastic = el; yield from wait(2); reset(); yield from wait(3)
                    if pinned: C.toggle(lfoot, "PIN_LOC"); C.toggle(rfoot, "PIN_LOC")
                    P0 = {k: J(v) for k, v in tr.items()}; f0 = (J(lfoot), J(rfoot)); h0 = J(handn)
                    st, jd, _t = yield from drag_dot(handn, (0.0, 0.0, 0.30 * SC), steps=14)
                    row = {k: round(mm(J(v) - P0[k]), 1) for k, v in tr.items()}; row["hand"] = round(mm(J(handn) - h0), 0); row["foot_err"] = round(max(mm(J(lfoot) - f0[0]), mm(J(rfoot) - f0[1])), 3) if pinned else None
                    g4[(pinned, el)] = row; table("G4 up300 pinned=%s elastic=%.2f chest %.1f hips %.1f head %.1f hand %s foot_err %s" % (pinned, el, row["chest"], row["hips"], row["head"], row["hand"], row["foot_err"])); C.toggle(None, "CLEAR_ALL")
            els = sorted({e for (_p, e) in g4}); ch_ = [g4[(False, e)]["chest"] for e in els]
            if 0.0 in els and 1.0 in els and 0.4 in els:
                t0_, t4_, t1_ = g4[(False, 0.0)]["chest"], g4[(False, 0.4)]["chest"], g4[(False, 1.0)]["chest"]
                chk("G4 even response (no pins): chest travel %s mm at Elastic %s: 0.4 gives %.1f mm (wanted 12..26), 1 gives %.1f (more than 0.4 by at least 8), never falling with a higher slider" % (ch_, els, t4_, t1_), 12.0 * SC <= t4_ <= 26.0 * SC and t1_ >= t4_ + 8.0 * SC and all(b >= a_ - 1.0 for a_, b in zip(ch_, ch_[1:])))
            chk("G4 pins exact along the slider: foot error %s mm (limit 0.1)" % [g4[(True, e)]["foot_err"] for e in els], all(g4[(True, e)]["foot_err"] < 0.1 for e in els))
        if os.environ.get("V611I_DIAG") == "1":   # (diagnostic, not part of the checks) tuning of ELASTIC_SOFT
            for soft in [float(x) for x in os.environ.get("V611I_SOFTS", "0,8,20").split(",")]:
                SP_.ELASTIC_SOFT = soft
                for pins_, dl_, lab in (((), (0.0, 0.0, 0.30 * SC), "no pins up300"), ((lfoot, rfoot), (0.0, 0.0, 0.30), "feet pinned up300"), ((lfoot, rfoot), delta, "feet pinned diag300"), ((), delta, "no pins diag300")):
                    for el in (0.4, 1.0):
                        wm.puppet_elastic = el; yield from wait(2); reset(); yield from wait(3)
                        for pj in pins_: C.toggle(pj, "PIN_LOC")
                        P0 = {k: J(v) for k, v in tr.items()}; h0 = J(handn); f0 = (J(lfoot), J(rfoot))
                        st, jd, _t = yield from drag_dot(handn, dl_, steps=14)
                        row = {k: round(mm(J(v) - P0[k]), 1) for k, v in tr.items()}; row["hand"] = round(mm(J(handn) - h0), 0); row["foot_err"] = round(max(mm(J(lfoot) - f0[0]), mm(J(rfoot) - f0[1])), 3) if pins_ else None
                        table("DIAG soft=%g %s elastic=%.1f %s" % (soft, lab, el, json.dumps(row))); C.toggle(None, "CLEAR_ALL")
            SP_.ELASTIC_SOFT = 8.0
        wm.puppet_elastic = 0.4; reset(); yield from wait(3)
    else: info("I3 skipped: the rig has no hands / feet / chest joints (%s %s %s %s)" % (handn, lfoot, rfoot, chestn))

    # ================================================================ I6: timing (before I4: I4 restarts the tool)
    full_view(); reset(); yield from wait(4)
    tm = dict(body=[], face=[], smooth=[], bend=[])
    import c_input as CI_
    sm0 = CI_.smooth_event; first0 = fg.BRIDGE["first"]
    def sm_t(*a, **k):
        t = time.perf_counter(); out = sm0(*a, **k)
        if a[2].type == 'MOUSEMOVE': tm["smooth"].append((time.perf_counter() - t) * 1e3)
        return out
    def first_t(op, context, event):
        t = time.perf_counter(); out = first0(op, context, event)
        if event.type == 'MOUSEMOVE' and wm.facegrab_mode == 'BEND': tm["bend"].append((time.perf_counter() - t) * 1e3)
        return out
    CI_.smooth_event = sm_t; fg.BRIDGE["first"] = first_t
    if handn:
        st, jd, times = yield from drag_dot(handn, (sx * 0.1, 0.0, 0.1), steps=40); tm["body"] = list(times)
    # face drag
    if headn:
        look(J(headn), 0.9 * H * 0.5); yield from wait(6); q, cn_f = ctrl_point(r"(lips|nose|brow|cheek)", lambda nm_: True); 
        if q is None: info("no face control on this rig: face drag timing skipped"); q = at(J(headn)); cn_f = None
        yield from settle_on(q, 12); FS["step_ms"] = []   # a face control's own skin, away from the head dot (a press near the dot is the body's, see I2)
        info("face drag start: candidates %s chosen %s" % ([FS["scan"].names[c] if c != fg.BODY else "BODY" for c in FS["cands"]], chosen_name()))
        if chosen_name() is not None and cn_f:
            ev('LEFTMOUSE', 'PRESS', q); yield from wait(2)
            for k in range(1, 41): ev('MOUSEMOVE', 'NOTHING', (q[0] + k, q[1] - k // 2)); yield
            yield from wait(4); tm["face"] = list(FS.get("step_ms") or []); ev('LEFTMOUSE', 'RELEASE', (q[0] + 40, q[1] - 20)); yield from wait(5)
        else: info("no face control under the head point: face drag timing skipped")
        full_view(); reset(); yield from wait(4)
    # Smooth stroke on the body skin
    if chestn:
        wm.facegrab_mode = 'SMOOTH'; yield from wait(2); q = skin_here(J(chestn)); yield from settle_on(q, 8)
        ev('LEFTMOUSE', 'PRESS', q); yield from wait(2)
        for k in range(1, 61): ev('MOUSEMOVE', 'NOTHING', (q[0] + (k % 30) * 2, q[1] + (k // 2))); yield
        yield from wait(4); ev('LEFTMOUSE', 'RELEASE', q); yield from wait(5); wm.facegrab_mode = 'MOVE'; yield from wait(2); reset(); yield from wait(3)
        # Bend hover over the upper arm / forearm region
        farm = next((x for x in names if x.endswith("LeftForeArm") or x == "farm_L"), None)
        if farm and handn:
            wm.facegrab_mode = 'BEND'; yield from wait(2); p0 = at((J(farm) + J(handn)) * 0.5); look(view0[0], view0[1])
            for k in range(60): ev('MOUSEMOVE', 'NOTHING', (p0[0] - 30 + k, p0[1] + (k % 7))); yield
            yield from wait(4); wm.facegrab_mode = 'MOVE'; yield from wait(2)
    CI_.smooth_event = sm0; fg.BRIDGE["first"] = first0
    for k, v in tm.items():
        if v: s = sorted(v); table("I6 %s moves=%d median=%.2f ms p90=%.2f ms worst=%.2f ms" % (k, len(v), s[len(s) // 2], s[int(0.9 * (len(s) - 1))], s[-1]))
        else: table("I6 %s no samples" % k)
    reset(); yield from wait(3)

    # ================================================================ I4: the tool ends and starts again
    K = fg.BRIDGE.get("keep")
    if K is not None:
        import v611a_plain as VP_
        sc_ = bpy.data.scenes[K["scene"]]; prefs = bpy.context.preferences.system
        orig = (K["simplify"], K["sub"], K["gpu_sub"]); imgs0 = sorted(i.name for i in bpy.data.images)
        now = lambda: (sc_.render.use_simplify, sc_.render.simplify_subdivision, prefs.use_gpu_subdivision)
        had_mute = VP_.PROP in rig(); n_mut0 = sum(1 for pb in rig().pose.bones for c in pb.constraints if c.mute)
        chk("I4 while the tool runs: Simplify on, subdivision 0, GPU subdivision preference untouched (%s); what the user had: %s" % (now(), orig), now() == (True, 0, orig[2]))   # V611 (R2-S2): the tool no longer writes the preference
        FS["dead"] = True; FS["error"] = "I4 test: the tool is ended the way an error ends it (Esc is passed on to Blender while the tool runs; the real exits are an error, quit, or Esc while it still measures)"; ev('MOUSEMOVE', 'NOTHING', (r.x + 200, r.y + 200)); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', (r.x + 210, r.y + 200)); yield from wait(8)
        info("tool running after the end: %s" % FS.get("running"))
        chk("I4 after the tool ended the three values are what the user had: %s against %s; tool stopped: %s" % (now(), orig, not FS.get("running")), now() == orig and not FS.get("running"))
        chk("I4 no image data left over: %d images before, %d after (new: %s)" % (len(imgs0), len(bpy.data.images), sorted(set(i.name for i in bpy.data.images) - set(imgs0))), sorted(i.name for i in bpy.data.images) == imgs0)
        n_mut1 = sum(1 for pb in rig().pose.bones for c in pb.constraints if c.mute)
        chk("I4 the muted control-rig constraints are restored on exit (had %s: muted %d before, %d after, property gone %s)" % (had_mute, n_mut0, n_mut1, VP_.PROP not in rig()), (n_mut1 == 0 and VP_.PROP not in rig()) if had_mute else n_mut1 == n_mut0)
        shot("after_end")
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.restart()
        t1 = time.time()
        while not FS.get("ready"):
            yield
            if time.time() - t1 > 240: break
        chk("I4 the tool starts again (ready %s after %.1f s)" % (FS.get("ready"), time.time() - t1), bool(FS.get("ready")))
        yield from wait(4)
        chk("I4 after the restart the tool settings are made again: %s" % (now(),), now() == (True, 0, orig[2]))   # V611 (R2-S2)
        n_mut2 = sum(1 for pb in rig().pose.bones for c in pb.constraints if c.mute)
        chk("I4 after the restart the constraints are muted again exactly as before (had %s: %d now, %d at first)" % (had_mute, n_mut2, n_mut0), n_mut2 == n_mut0 and ((VP_.PROP in rig()) == had_mute))
        chk("I4 no image data left after the restart: %d" % len(bpy.data.images), sorted(i.name for i in bpy.data.images) == imgs0)
        if hipsn:
            full_view(); yield from wait(4); reset(); yield from wait(3); h0 = J(hipsn); st, jd, _t = yield from drag_dot(hipsn, (0.1, 0.0, 0.0), steps=8)
            chk("I4 a hips drag works after the restart (moved %.0f mm)" % mm(J(hipsn) - h0), st and mm(J(hipsn) - h0) > 60)
    else: info("I4 skipped: no BRIDGE keep")
    print("MT| %s I result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    then(PW)


def start(PW, then):
    it = _plan(PW, lambda PW_: (bpy.ops.wm.quit_blender() if os.environ.get("V611I_ONLY") == "1" else then(PW_)))
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL I: plan error", repr(e), flush=True)
            try:
                if os.environ.get("V611I_ONLY") == "1": bpy.ops.wm.quit_blender()
                else: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.5)
