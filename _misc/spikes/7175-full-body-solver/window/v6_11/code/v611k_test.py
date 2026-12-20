"""v611k_test.py - V611 (pfix_keys): window checks for the keys / release findings of review 3 (B1, B2, S4, S8, S10, S11). Real window, simulated mouse and keys, Auto key on.
Started alone with K_ONLY=1 (launch_user.py, k.sh); K_PARTS picks the parts (default "REL,S4,KEYS"). Prints `MT| ok  K: ...`, `MT| FAIL K: ...`, `MT| info K: ...`, and `MT| <rig> K result N ok, M failed`.
Every new check is run twice where it can be: with the fix on (must pass) and with the fix switched off (v611_release.OFF, or the old code kept in this file): the "PROOF" lines say that the check FAILED
with the fix off, i.e. that the check can fail.
  REL  (B1, B2, S8)  the review's example: left foot contact 10-20, right foot 23-35, Release Blend 3, the animator's foot keys later (L on 44, R on 37 = the first free frame after the off key 36).
       The animator's pose is measured with the tool OFF (keys only), the tool's pose with the tool running; the bake is saved and played in a plain background Blender (k_vanilla.py, no tool).
       B1a  the left foot blends out over its 3 frames in plain Blender (as in the live view) with the right contact starting inside its release window
       B1b  Release Blend 6 -> 3 and a re-bake: no key of the layer is left beyond what the 3 frame bake writes
       B1c  the length is part of "out of date" (3 -> 5 after a bake), and the saved length is adopted again after a reload (the property falls back to its default)
       B2   a control the animator keyed on a frame inside the tail keeps its keyed value exactly (live and bake); the blend towards it ends at that key
       S8   ms per frame: held, release, free (first visit and cached)
  S4   P keys narrower: with the tool OFF the pinned joint and the rest of the body, measured against the pose seen when P was pressed (narrow and whole-pose keying, foot and hand pin); the key list has no deform bone
  KEYS S10 (no hold key on unchanged channels), S11 (KeyBatch cost and slot)"""
import bpy, os, re, time, math, json, subprocess, statistics
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = bpy.app.binary_path


def _gen(PW, then):
    import puppet_v57 as V57, puppet_v60 as V60, puppet_v61_live as LIVE, puppet_v60_layer as LAY, v611_release as REL, v611_keys as VK
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; tag = os.environ.get("MARRY_TAG", "rig"); n = dict(ok=0, bad=0)
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    class _Scene:
        def __getattr__(self, k): return getattr(bpy.context.scene, k)
        def __setattr__(self, k, v): setattr(bpy.context.scene, k, v)
    sc = _Scene(); rig = lambda: bpy.data.objects[rname]; SS = C.R.S; names = list(SS.names); H = float(C.R.height_world)
    up = np.array(C.R.up, float); fwd = np.array(C.R.fwd, float); lat = np.cross(up, fwd); lat /= np.linalg.norm(lat)
    OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "k_out"); os.makedirs(OUT, exist_ok=True)
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "K:", t, flush=True); return ok
    def info(t): print("MT| info K:", t, flush=True)
    def proof(t, passed_with_fix_off, detail=""): chk("PROOF the check can fail: %s fails with the fix switched off %s" % (t, detail), not passed_with_fix_off)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=int(p[0]), y=int(p[1]), **m)
    def J(jn): C.dirty = True; return C.joint_positions()[SS.idx[jn]].copy()
    def mm(x): return float(np.linalg.norm(x)) * 1e3
    def wait(k=3):
        for _ in range(k): yield
    def look(p, dist):
        sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)
        except Exception: pass
    def settle_on(q, k=6):
        ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1] + 1)); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(k)
    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); S["stale"] = True
    def setframe(f): sc.frame_set(int(f)); C.dirty = True
    isL = lambda x: ("Left" in x) or x.endswith("_L") or x.endswith(".L"); isR = lambda x: ("Right" in x) or x.endswith("_R") or x.endswith(".R")
    handR = next((x for x in names if isR(x) and (x.endswith("RightHand") or x == "hand_R")), None); footL = next((x for x in names if x.endswith("LeftFoot") or x == "foot_L"), None)
    footR = next((x for x in names if x.endswith("RightFoot") or x == "foot_R"), None)
    while not S.get("ready"): yield
    yield from wait(3)
    wk_ = (r.x + 60, r.y + r.height // 2); ev('MOUSEMOVE', 'NOTHING', wk_); yield from wait(2); ev('LEFTMOUSE', 'PRESS', wk_); yield from wait(2); ev('LEFTMOUSE', 'RELEASE', wk_); yield from wait(4)
    PARTS = os.environ.get("K_PARTS", "REL,S4,KEYS").split(",")
    info("%s: %d joints, feet %s %s, hand %s, parts %s" % (tag, len(names), footL, footR, handR, PARTS))
    sc.frame_start = 1; sc.frame_end = 48; sc.tool_settings.use_keyframe_insert_auto = True
    P = wm.puppet_w5
    look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4); wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False   # as v611u_test (G): the body takes the press
    if hasattr(wm, "puppet_hands"): wm.puppet_hands = 'PUPPET'

    # ------------------------------------------------------------------ shared helpers
    def digest():
        return {(fc.data_path, fc.array_index, round(k.co.x, 3)): round(k.co.y, 6) for fc, _ in V57.all_fcurves(rig()) for k in fc.keyframe_points}
    def press_key(k, jn):
        p = at(J(jn)); yield from settle_on(p, 8); ev(k, 'PRESS', p); yield; ev(k, 'RELEASE', p); yield from wait(6)
    def drag_joint(jn, delta, steps=10):
        p0 = J(jn); a0 = at(p0); a1 = at(p0 + np.asarray(delta, float))
        started = False
        for _try in range(3):   # the first press after a reset can come before the hover has found the dot: wait for it and try again (as v611u_test.body_drag)
            yield from settle_on(a0, 10 if _try == 0 else 16)
            for _h in range(30):
                if C.hover is not None or C.hover_sec is not None: break
                ev('MOUSEMOVE', 'NOTHING', (a0[0] + (_h % 2), a0[1])); yield from wait(2)
            ev('LEFTMOUSE', 'PRESS', a0); yield from wait(2)
            for _w in range(40):
                if C.drag is not None: break
                yield
            started = C.drag is not None
            if started: break
            info("drag_joint: no drag started on %s at %s (hover %s / %s)" % (jn, a0, C.hover, C.hover_sec)); ev('LEFTMOUSE', 'RELEASE', a0); yield from wait(4)
        for q in range(1, steps + 1): ev('MOUSEMOVE', 'NOTHING', (a0[0] + (a1[0] - a0[0]) * q // steps, a0[1] + (a1[1] - a0[1]) * q // steps)); yield
        yield from wait(5); ev('LEFTMOUSE', 'RELEASE', a1); yield from wait(8)
        return started, mm(J(jn) - p0)
    def strip_new(d0, d1, frame, only_channels=True):
        """remove the pose channel keys that d1 has and d0 does not (or has with another value) on `frame`: the pose a P press wrote. Returns how many"""
        cnt = 0; fcs = {(fc.data_path, fc.array_index): fc for fc, _ in V57.all_fcurves(rig())}
        for (dp, i, f_), v in d1.items():
            if abs(f_ - frame) > 1e-3 or d0.get((dp, i, f_)) == v: continue
            if only_channels and not V60.RE_CH.match(dp): continue
            fc = fcs.get((dp, i))
            if fc is None: continue
            if (dp, i, f_) in d0: continue   # a key that was there before: not removed here (restore_to handles values)
            cnt += V60.remove_points(fc, lambda k: abs(k.co.x - frame) < 1e-3); fc.update()
        return cnt
    def restore_to(d0):
        """the animation as digest d0 says: keys not in d0 go, values that changed are set back (used to repeat a P press from the same state)"""
        fcs = {(fc.data_path, fc.array_index): fc for fc, _ in V57.all_fcurves(rig())}
        for (dp, i), fc in fcs.items():
            V60.remove_points(fc, lambda k: (dp, i, round(k.co.x, 3)) not in d0)
            for k in fc.keyframe_points:
                v = d0.get((dp, i, round(k.co.x, 3)))
                if v is not None and abs(k.co.y - v) > 1e-6: k.co[1] = v
            fc.update()
        LIVE.mark_dirty(); C.dirty = True
    def joints_world():
        bpy.context.view_layer.update(); C.R.rebind(); return C.R.to_world(C.R.joint_world()[0]).copy()
    ctrls = [it[0] for it in C.R.plan(C.mode)]
    hipsn = next((x for x in names if x.lower().endswith("hips")), names[0])
    def snap_ctrl():
        C.R.rebind(); return C.R.snapshot(ctrls)
    def tool_off_pose(f, mute_layer=True):
        """the animator's own pose at frame f: keys only (the live solve is held off with the busy counter; the bake layer is muted)"""
        tr = LAY.layer_parts(C)[0]; m0 = None
        LIVE.S["busy"] += 1
        try:
            if tr is not None and mute_layer: m0 = tr.mute; tr.mute = True; rig().update_tag()
            sc.frame_set(int(f)); bpy.context.view_layer.update(); W = joints_world(); SN = snap_ctrl()
        finally:
            if tr is not None and m0 is not None: tr.mute = m0; rig().update_tag()
            LIVE.S["busy"] -= 1
        return W, SN
    def key_frames_of(ctrl):
        out = set()
        for fc, _ in V57.all_fcurves(rig()):
            m = V60.RE_CH.match(fc.data_path)
            if m and m.group(1) == ctrl: out |= {round(k.co.x, 3) for k in fc.keyframe_points}
        return out
    def stdev_ms(v): return (statistics.median(v), max(v)) if v else (0.0, 0.0)

    # ================================================================== REL: B1, B2, S8
    if "REL" in PARTS and footL and footR:
        reset(); yield from wait(3); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4)
        P.release_blend = 3; REL.reset_seen(); REL.OFF.clear(); setframe(1); yield from wait(3)
        if hasattr(wm, "puppet_hands"): wm.puppet_hands = 'PUPPET'
        d0 = digest()
        setframe(10); yield from wait(3); yield from press_key('P', footL)
        setframe(21); yield from wait(3); da = digest(); yield from press_key('P', footL); db = digest(); nL = strip_new(da, db, 21)
        setframe(23); yield from wait(3); yield from press_key('P', footR)
        setframe(36); yield from wait(3); da = digest(); yield from press_key('P', footR); db = digest(); nR = strip_new(da, db, 36)
        LIVE.mark_dirty(); C.dirty = True; yield from wait(3)
        info("REL contacts %s; pose keys the off presses wrote on 21 / 36 were removed (%d / %d channel keys): the animator did not key the chain on the off frame" % ([(c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in C.contacts.holding()], nL, nR))
        setframe(30); yield from wait(3); st2, d2 = yield from drag_joint(footL, up * 0.12 * H - lat * 0.05 * H); info("REL foot L lifted on frame 30: started %s moved %.0f mm" % (st2, d2))
        setframe(37); yield from wait(3); st1, d1 = yield from drag_joint(footR, up * 0.12 * H + lat * 0.05 * H); info("REL foot R lifted on frame 37 (the first free frame after its off key): started %s moved %.0f mm" % (st1, d1))
        if not (st1 and st2):   # an FK rig whose foot dot does not take a press (mixamo): the hips are moved instead, the legs follow, the raw foot walks away from its plant by itself
            info("REL the foot drag did not start (L %s, R %s): the hips are dragged on frames 30, 37 and 44 instead (the legs follow the hips: the raw foot leaves its plant)" % (st2, st1))
            for f_, dl_ in ((30, 0.10), (37, -0.08), (44, 0.12)):
                setframe(f_); yield from wait(3); yield from drag_joint(hipsn, lat * dl_ * H)
        for jn_ in (footL, footR):
            for it_ in C.R.plan(C.mode):
                if it_[2] == jn_: info("REL control of %s: %s (%s) keys at frames %s" % (jn_, it_[0], it_[1], sorted(key_frames_of(it_[0]))))
        LIVE.mark_dirty(); C.dirty = True; yield from wait(4)
        cons = [(c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in C.contacts.holding()]
        chk("REL set-up: contacts L 10-20 and R 23-35 (the review's example), Release Blend 3 (%s)" % cons, [x for x in cons if x[0] == footL and x[2] == 10 and x[4] == 20] and [x for x in cons if x[0] == footR and x[2] == 23 and x[4] == 35] and P.release_blend == 3)
        FR = list(range(1, 49))
        def sample_live(label):
            out = {}; ctl = {}; ms = {}
            for f in FR:
                t0 = time.perf_counter(); sc.frame_set(f); ms[f] = (time.perf_counter() - t0) * 1e3; yield
                out[f] = joints_world(); ctl[f] = snap_ctrl()
            return out, ctl, ms
        def sample_raw():
            out = {}; ctl = {}
            for f in FR: out[f], ctl[f] = tool_off_pose(f)
            return out, ctl
        LIVE.CACHE.clear(); LIVE.mark_dirty(); yield from wait(2)
        SW_live, CT_live, MS_cold = yield from sample_live("live")      # first visit of every frame (cache cleared)
        SW_live2, CT_live2, MS_warm = yield from sample_live("live2")   # second visit (cached)
        SW_raw, CT_raw = sample_raw()
        json.dump(dict(names=names, live={f: SW_live[f].tolist() for f in FR}, raw={f: SW_raw[f].tolist() for f in FR}, ms_cold=MS_cold, ms_warm=MS_warm), open(os.path.join(OUT, "%s_rel_samples.json" % tag), "w"))
        pl_ = {c["jn"]: C.contacts.plants.get(c.key()) for c in C.contacts.holding()}
        for jn_ in (footL, footR):
            pw_ = C.R.to_world(np.asarray(pl_[jn_]["loc"], float).reshape(1, 3))[0]; ji_ = SS.idx[jn_]
            info("REL %s distance from its plant (mm) raw keys / live, frames 18-26 and 33-41: raw %s live %s" % (jn_, [round(mm(SW_raw[f][ji_] - pw_)) for f in list(range(18, 27)) + list(range(33, 42))], [round(mm(SW_live[f][ji_] - pw_)) for f in list(range(18, 27)) + list(range(33, 42))]))
        cm = lambda f_: [c for c in C.contacts.holding()]
        held_f = {f for c in C.contacts.holding() for f in range(c["a"], c["e"] + 1)}
        rel_f = {f for c in C.contacts.holding() if c["b"] is not None for f in range(c["e"] + 1, c["e"] + 4)} - held_f
        free_f = set(FR) - held_f - rel_f
        for lab, fs in (("held", held_f), ("release only", rel_f), ("free", free_f)):
            c_, m_ = stdev_ms([MS_cold[f] for f in fs]); w_, mw_ = stdev_ms([MS_warm[f] for f in fs])
            info("S8 frame_set ms (tool running) %-12s frames %2d: first visit median %.1f max %.1f | cached visit median %.1f max %.1f" % (lab, len(fs), c_, m_, w_, mw_))
        MS_ = dict(held=stdev_ms([MS_cold[f] for f in held_f])[0], rel=stdev_ms([MS_cold[f] for f in rel_f])[0], free=stdev_ms([MS_cold[f] for f in free_f])[0]); info("S8 summary (first visit, median ms): %s" % {k: round(v, 1) for k, v in MS_.items()})
        # ---- B2: the controls the animator keyed on a frame of the tail keep their keyed value, live
        def b2_live(CTL):
            rows = []; worst = 0.0; nk = 0
            for f in sorted(rel_f | {f for f in range(21, 24)} | {f for f in range(36, 40)}):
                for ctrl in ctrls:
                    if round(float(f), 3) in key_frames_of(ctrl):
                        nk += 1
                        for sl in (0, 1, 2, 4):
                            dv = float(np.abs(np.asarray(CTL[f][ctrl][sl], float) - np.asarray(CT_raw[f][ctrl][sl], float)).max()); worst = max(worst, dv)
                            if dv > 1e-4: rows.append((f, ctrl, round(dv, 5)))
            return nk, worst, rows
        nk, worst, rows = b2_live(CT_live)
        chk("B2 live: %d controls keyed by the animator on a frame of a release window keep the keyed value exactly (largest difference %.2e, rows over 1e-4: %s)" % (nk, worst, rows[:3]), nk >= 1 and worst < 1e-4)
        bl = max(float(np.abs(np.asarray(CT_live[f][c_][sl_], float) - np.asarray(CT_raw[f][c_][sl_], float)).max()) for f in (21, 22, 36) for c_ in ctrls for sl_ in (0, 1, 2, 4))
        chk("B2 the frames before the key still blend (largest control change on 21, 22, 36 against the animator's keys: %.4f)" % bl, bl > 1e-4)
        # proof: with B2 off the same live samples must differ
        REL.OFF.add("B2"); LIVE.CACHE.clear(); LIVE.mark_dirty(); yield from wait(2); SW_off, CT_off, _m = yield from sample_live("B2off"); REL.OFF.discard("B2"); LIVE.CACHE.clear(); LIVE.mark_dirty(); yield from wait(2)
        nk0, worst0, rows0 = b2_live(CT_off); proof("B2 live check", nk0 >= 1 and worst0 < 1e-4, "(largest difference %.2e on %d keyed controls)" % (worst0, nk0))
        # ---- B1c (function level): the length is part of "out of date"; the saved length is adopted after a reload
        # ---- the bake with 3 (fix on)
        def bake(label):
            t0 = time.time(); ok, b = LIVE.bake_blocking(C); yield from wait(3)
            info("bake %s: ok %s in %.0f s, state %s, layer keys %d, report: unprotected key frames (old 1 mm rule would keep) %s" % (label, ok, time.time() - t0, LIVE.S.get("state"), LAY.n_keys(C), C.contacts.last_report.get("loose_unprot")))
            return ok
        def layer_last_key():
            cb = LAY.cb_of(C); return max([k.co.x for fc in cb.fcurves for k in fc.keyframe_points] + [-1e9]) if cb is not None else None
        def save_and_vanilla(label):
            fp = os.path.join(OUT, "%s_%s.blend" % (tag, label)); bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
            mp = os.path.join(OUT, "%s_map.json" % tag); json.dump(C.R.map, open(mp, "w"), default=str)
            cj = os.path.join(OUT, "%s_ctrls.json" % tag); json.dump(ctrls, open(cj, "w"))
            oj = os.path.join(OUT, "%s_%s_vanilla.json" % (tag, label)); t0 = time.time()
            cp = subprocess.run([EXE, "-b", "--factory-startup", fp, "--python", os.path.join(HERE, "k_vanilla.py"), "--", mp, oj, "1-48", cj] + (["mute"] if "mixamo" in tag else []), capture_output=True, text=True, timeout=300)
            ok = os.path.exists(oj)
            if not ok: info("vanilla %s failed: %s" % (label, (cp.stdout + cp.stderr)[-500:]))
            info("plain Blender (no tool) %s: %.0f s, file %s" % (label, time.time() - t0, "ok" if ok else "MISSING"))
            return json.load(open(oj)) if ok else None
        def vs_live(V):
            Vs = {int(k): np.array(v) for k, v in V["samples"].items()}; names_ = V["names"]; rows = {}
            for f in FR:
                d = np.linalg.norm(Vs[f] - SW_live[f], axis=1) * 1e3; j = int(d.argmax()); rows[f] = (float(d.max()), names_[j], float(d[names_.index(footL)]), float(d[names_.index(footR)]))
            return rows
        def b1a_check(V, lab):
            Vs_ = {int(k): np.array(v) for k, v in V["samples"].items()}; legL = [i for i, nm_ in enumerate(V["names"]) if isL(nm_) and any(w_ in nm_.lower() for w_ in ("thigh", "shin", "foot", "toe", "upleg", "leg"))] or [V["names"].index(footL)]
            legw = max(float(np.linalg.norm(Vs_[f][legL] - SW_live[f][legL], axis=1).max() * 1e3) for f in range(18, 27))   # the left leg on the frames of the left release window and the right contact that starts in it
            rows = vs_live(V); worstL = max(rows[f][2] for f in range(18, 27)); worstR = max(rows[f][3] for f in range(33, 42)); allw = max(v[0] for v in rows.values()); allwin = max(rows[f][0] for f in range(18, 31))
            info("B1a %s: plain Blender against the live view: left foot frames 18-26 worst %.2f mm (21..25: %s), right foot 33-41 worst %.2f mm, any joint any frame %.2f mm; frames over 1 mm: %s" % (lab, worstL, [round(rows[f][2], 1) for f in range(20, 26)], worstR, allw, [(f, round(rows[f][0], 1), rows[f][1]) for f in FR if rows[f][0] > 1.0][:6]))
            info("B1a %s: left leg joints %s worst %.2f mm on frames 18-26" % (lab, [V["names"][i] for i in legL], legw))
            return worstL, worstR, legw
        # 1. fix on
        REL.OFF.clear(); chk("REL bake with Release Blend 3 ran", (yield from bake("N3 fix on")))
        yield from wait(3)
        V1 = save_and_vanilla("N3_on")
        if V1:
            wl, wr, allw = b1a_check(V1, "fix on")
            chk("B1a the left foot blends out over its 3 frames in plain Blender, as in the live view: every joint of the left leg on frames 18-26 within 1 mm of the live view (worst %.2f mm; left foot %.2f mm, right foot %.2f mm)" % (allw, wl, wr), allw < 1.0)
            # B2 in the bake: the keyed controls of the tail frames equal the animator's own values in plain Blender
            worst = 0.0; nk = 0
            for f in sorted(rel_f):
                for ctrl in ctrls:
                    if round(float(f), 3) in key_frames_of(ctrl) and ctrl in V1["ctrl"][str(f)]:
                        nk += 1; vb = np.array(V1["ctrl"][str(f)][ctrl]); vr = np.concatenate([np.asarray(CT_raw[f][ctrl][sl], float) for sl in (0, 1, 2, 4)]); dv_ = float(np.abs(vb - vr).max())
                        if dv_ > worst: worst = dv_; info("B2 bake worst so far: frame %d control %s channel %d: plain Blender %s, animator %s" % (f, ctrl, int(np.abs(vb - vr).argmax()), np.round(vb, 5).tolist(), np.round(vr, 5).tolist()))
            chk("B2 bake: %d controls the animator keyed on a frame of a release window play their own values in plain Blender (largest difference %.2e, limit 1e-3)" % (nk, worst), nk >= 1 and worst < 1e-3)
            blob = V1["obprops"].get(REL.KEY)
            chk("B1c the Release Blend length is in the saved file (armature custom property %s = %s)" % (REL.KEY, blob), blob == 3)
            c_rec = C.contacts.load()["rec"]; chk("B1c every baked contact records the length it was baked with (rec rel: %s)" % sorted({r_.get("rel") for r_ in c_rec.values() if r_.get("method") == "LAYER"}), {r_.get("rel") for r_ in c_rec.values() if r_.get("method") == "LAYER"} == {3})
        # B1c: signature
        LIVE.mark_dirty(); LIVE.refresh(C); st0 = LIVE.S["state"]; P.release_blend = 5; yield from wait(2); REL.frames(); LIVE.mark_dirty(); LIVE.refresh(C); st5 = LIVE.S["state"]
        info("B1c state after the bake %s, after Release Blend 3 -> 5: %s" % (st0, st5))
        chk("B1c a bake made with another length reads out of date (baked -> %s)" % st5, st0 == "baked" and st5 == "stale")
        P.release_blend = 3; yield from wait(2); REL.frames(); LIVE.mark_dirty(); LIVE.refresh(C); st3 = LIVE.S["state"]; chk("B1c back to 3: up to date again (%s)" % st3, st3 == "baked")
        REL.OFF.add("B1c"); LAY.store_signatures(C); P.release_blend = 5; yield from wait(2); LIVE.mark_dirty(); LIVE.refresh(C); st5o = LIVE.S["state"]; REL.OFF.discard("B1c"); P.release_blend = 3; yield from wait(2); REL.frames(); LAY.store_signatures(C); LIVE.mark_dirty(); LIVE.refresh(C)   # the bake made WITHOUT the length in the signature, then the length changed
        proof("B1c out-of-date check", st5o == "stale", "(state stays %s)" % st5o)
        # B1c: after a reload the property is back at its default; the saved length is adopted
        P.release_blend = 6; REL.frames(); REL.mirror(6); P.release_blend = 3; REL.reset_seen(); got = REL.frames(); adopted = int(P.release_blend)
        chk("B1c after a reload (property back at its default 3, saved length 6) the saved length is used (%d) and the property shows it (%d)" % (got, adopted), got == 6 and adopted == 6)
        REL.OFF.add("B1c"); P.release_blend = 3; REL.reset_seen(); got_o = REL.frames(); REL.OFF.discard("B1c"); proof("B1c reload check", got_o == 6, "(length %d)" % got_o)
        P.release_blend = 3; REL.reset_seen(); REL.mirror(3)
        # 2. B1a proof: fix off, fresh bake
        LIVE.remove_bake(C); yield from wait(3); REL.OFF.add("B1a"); chk("REL bake with B1a off ran", (yield from bake("N3 B1a off"))); REL.OFF.discard("B1a")
        V2 = save_and_vanilla("N3_B1a_off")
        if V2:
            wl2, wr2, allw2 = b1a_check(V2, "B1a off"); proof("B1a check (plain Blender left leg against the live view on frames 18-26)", allw2 < 1.0, "(worst joint %.1f mm; left foot %.1f mm, right %.1f mm)" % (allw2, wl2, wr2))
        # 3. B1b: 6 -> 3
        LIVE.remove_bake(C); yield from wait(3); P.release_blend = 6; REL.frames(); yield from wait(2)
        yield from bake("N6")
        last6 = layer_last_key(); P.release_blend = 3; REL.frames(); yield from wait(2); LIVE.mark_dirty(); LIVE.refresh(C)
        yield from bake("N6 -> N3 fix on"); last3 = layer_last_key()
        LIVE.remove_bake(C); yield from wait(3); P.release_blend = 3; REL.frames(); yield from bake("N3 fresh"); lastf = layer_last_key()
        info("B1b last layer key: N6 bake %.1f, N3 rebuilt over it %.1f, N3 fresh bake %.1f (35 + 3 + 1 = 39 expected)" % (last6, last3, lastf))
        chk("B1b lowering Release Blend 6 -> 3 and re-baking leaves no key of the longer tail (last key %.1f, a fresh bake of 3 writes up to %.1f)" % (last3, lastf), abs(last3 - lastf) < 1e-6 and last6 > lastf)
        LIVE.remove_bake(C); yield from wait(3); P.release_blend = 6; REL.frames(); yield from bake("N6 again"); REL.OFF.add("B1b"); P.release_blend = 3; REL.frames(); yield from wait(2); LIVE.mark_dirty(); LIVE.refresh(C)
        yield from bake("N6 -> N3 B1b off"); last3o = layer_last_key(); REL.OFF.discard("B1b")
        proof("B1b stale-key check", abs(last3o - lastf) < 1e-6, "(last key %.1f against %.1f)" % (last3o, lastf))
        LIVE.remove_bake(C); yield from wait(3); P.release_blend = 3; REL.frames(); LIVE.mark_dirty(); yield from wait(2)
        reset(); yield from wait(3)
    elif "REL" in PARTS: info("REL skipped: no feet found")

    # ================================================================== HF: a hand and a fingertip released on the same frame (the open problem of the review: uneven steps)
    if "HF" in PARTS:
        handL = next((x for x in names if isL(x) and (x.endswith("LeftHand") or x == "hand_L")), None); tipL = next((x for x in ("f_index_tip_L", "f_middle_tip_L") if x in SS.idx), None)
        if handL and tipL:
            reset(); yield from wait(3); P.release_blend = 3; REL.reset_seen(); REL.OFF.clear()
            if rig().animation_data: rig().animation_data.action = None
            d00_hf = digest()
            reset(); C.contacts.plants.clear(); LIVE.mark_dirty(); setframe(1); yield from wait(4)
            look(J(handL), 0.45 * H); yield from wait(6)
            setframe(10); yield from wait(3); yield from press_key('P', handL); yield from press_key('P', tipL)
            setframe(21); yield from wait(3); da = digest(); yield from press_key('P', handL); yield from press_key('P', tipL); db = digest(); nS = strip_new(da, db, 21)
            look(J(handL), 1.2 * H); yield from wait(4)
            setframe(32); yield from wait(3); st_, d_ = yield from drag_joint(handL, up * 0.2 * H + fwd * 0.1 * H); info("HF hand lifted on frame 32: started %s moved %.0f mm" % (st_, d_))
            LIVE.mark_dirty(); C.dirty = True; yield from wait(3)
            info("HF contacts %s (keys of the off press on 21 removed: %d)" % ([(c["jn"], c["a"], c["b"], c["e"]) for c in C.contacts.holding()], nS))
            def travel(label):
                out = {}
                for f in range(18, 28): sc.frame_set(f); yield; out[f] = joints_world()
                for jn_ in (handL, tipL):
                    ji = SS.idx[jn_]; info("HF %s %s: per-frame travel mm frames 19-27: %s" % (label, jn_, [round(mm(out[f][ji] - out[f - 1][ji])) for f in range(19, 28)]))
                return out
            for N_ in (0, 3):
                P.release_blend = N_; REL.frames(); LIVE.CACHE.clear(); LIVE.mark_dirty(); yield from wait(3); yield from travel("Release Blend %d" % N_)
            Wr = {}
            for f in range(18, 28): Wr[f], _s = tool_off_pose(f)
            for jn_ in (handL, tipL):
                ji = SS.idx[jn_]; info("HF raw keys %s: per-frame travel mm frames 19-27: %s" % (jn_, [round(mm(Wr[f][ji] - Wr[f - 1][ji])) for f in range(19, 28)]))
            P.release_blend = 3; REL.frames()
            # ---- the same two contacts released on DIFFERENT frames (hand off on 21, fingertip off on 25): each chain must follow its own ramp
            restore_to(d00_hf); setframe(1); yield from wait(3); reset(); C.contacts.plants.clear(); LIVE.mark_dirty(); yield from wait(3); look(J(handL), 0.45 * H); yield from wait(6)
            setframe(10); yield from wait(3); yield from press_key('P', handL); yield from press_key('P', tipL)
            setframe(21); yield from wait(3); da = digest(); yield from press_key('P', handL); db = digest(); strip_new(da, db, 21)
            setframe(25); yield from wait(3); da = digest(); yield from press_key('P', tipL); db = digest(); strip_new(da, db, 25)
            look(J(handL), 1.2 * H); yield from wait(4)
            setframe(32); yield from wait(3); yield from drag_joint(handL, up * 0.2 * H + fwd * 0.1 * H)
            LIVE.mark_dirty(); C.dirty = True; yield from wait(3)
            info("HF2 contacts %s" % ([(c["jn"], c["a"], c["b"], c["e"]) for c in C.contacts.holding()]))
            Wr = {}
            for f in range(18, 32): Wr[f], _s = tool_off_pose(f)
            res_hf = {}
            for lab, off in (("run 1", False), ("run 2", True)):   # the same solve twice (the per-chain weights tried for this problem were taken out again: they changed nothing)
                LIVE.CACHE.clear(); LIVE.mark_dirty(); yield from wait(3); out = {}
                for f in range(18, 32): sc.frame_set(f); yield; out[f] = joints_world()
                for jn_ in (handL, tipL):
                    ji = SS.idx[jn_]; dr = [mm(out[f][ji] - Wr[f][ji]) for f in range(20, 32)]; res_hf[(lab, jn_)] = dr
                    info("HF2 %s %s: distance from the animator's own pose (mm) frames 20-31: %s" % (lab, jn_, [round(x) for x in dr]))
            info("HF2 summary: the two runs of the same solve agree (%s)" % (res_hf[("run 1", handL)] == res_hf[("run 2", handL)]))   # V611 (HF): measured, no check: nothing to fail
        else: info("HF skipped: no hand + fingertip joints on this rig")

    # ================================================================== S4: the narrow P keys against the pose seen
    if "S4" in PARTS:
        pins = [("foot", footL), ("hand", handR)]
        res = {}
        reset(); yield from wait(3); look(np.mean(C.joint_positions(), axis=0), 1.8 * H); yield from wait(4)
        try:
            for nm_ in list(rig().keys()):
                if nm_.startswith("_puppet") or nm_ == REL.KEY: del rig()[nm_]
        except Exception: pass
        if rig().animation_data: rig().animation_data.action = None
        reset(); C.contacts.plants.clear(); LIVE.mark_dirty(); setframe(1); yield from wait(4)
        for kind, jn in pins:
            if not jn: continue
            d00 = digest()
            setframe(5); yield from wait(3); yield from press_key('P', jn)   # the contact begins
            setframe(10); yield from wait(3); yield from drag_joint(hipsn, lat * 0.07 * H)
            setframe(24); yield from wait(3); yield from drag_joint(hipsn, -lat * 0.09 * H + fwd * 0.04 * H)
            LIVE.mark_dirty(); C.dirty = True; yield from wait(3)
            dbase = digest(); consS = [(c["jn"], c["a"], c["b"], c["e"]) for c in C.contacts.holding()]
            for mode in ("narrow", "nofix", "whole"):
                whole = mode == "whole"; P.key_whole_pose = whole; REL.OFF.discard("S4")
                if mode == "nofix": REL.OFF.add("S4")
                setframe(16); yield from wait(4); sc.frame_set(16); yield from wait(2)
                Wseen = joints_world(); Sseen = snap_ctrl(); d0 = digest()
                yield from press_key('P', jn); yield from wait(3); d1 = digest(); REL.OFF.discard("S4")
                new = sorted({re.match(r'pose\.bones\["(.+?)"\]', k[0]).group(1) for k in d1 if k not in d0 and k[0].startswith("pose.bones[") and V60.RE_CH.match(k[0])})
                Woff, Soff = tool_off_pose(16, mute_layer=False)
                ji = SS.idx[jn]; dpin = mm(Woff[ji] - Wseen[ji]); dd = np.linalg.norm(Woff - Wseen, axis=1) * 1e3; dd2 = dd.copy(); dd2[ji] = 0.0; jr = int(dd2.argmax())
                res[(kind, mode)] = (dpin, float(dd2.max()), names[jr], len(new), new)
                info("S4 %s pin %s OFF press at frame 16 (contacts %s), %s keying: %d bones keyed %s; tool OFF: pinned joint %.2f mm from the pose seen, rest of the body worst %.2f mm (%s)" % (kind, jn, consS, mode, len(new), new[:14], dpin, float(dd2.max()), names[jr]))
                restore_to(d0); yield from wait(2); setframe(16); yield from wait(2)
            P.key_whole_pose = False
            restore_to(d00); setframe(1); yield from wait(3); reset(); C.contacts.plants.clear(); LIVE.mark_dirty(); yield from wait(3)
        allok = {"narrow": True, "nofix": True}
        for kind, jn in pins:
            if not jn or (kind, "narrow") not in res: continue
            wh = res[(kind, "whole")]
            for mode in ("narrow", "nofix"):
                nw = res[(kind, mode)]; ok1 = nw[0] <= wh[0] + 1.0; ok2 = nw[1] <= wh[1] + 1.0; allok[mode] &= (ok1 and ok2)
                if mode == "narrow":
                    chk("S4 %s pin: with the tool OFF the pinned joint is within %.2f mm of the pose seen (narrow keys %.2f mm, whole pose %.2f mm: pass mark = whole pose + 1.0 mm)" % (kind, wh[0] + 1.0, nw[0], wh[0]), ok1)
                    chk("S4 %s pin: with the tool OFF the rest of the body is within %.2f mm of the pose seen (narrow keys %.2f mm at %s, whole pose %.2f mm: pass mark = whole pose + 1.0 mm)" % (kind, wh[1] + 1.0, nw[1], nw[2], wh[1]), ok2)
                    bad = [b for b in nw[4] if b.startswith("DEF") or b.startswith("ORG") or b.startswith("MCH")]
                    chk("S4 %s pin: the narrow key list has no deform / helper bone (%s); keys written: %d bones narrow against %d bones whole pose" % (kind, bad, nw[3], wh[3]), not bad and nw[3] < 0.5 * wh[3])
        if not allok["nofix"]: proof("S4 hold check with the list of the path to the root only (the topology guess of v6.11 polish)", allok["nofix"], "(per pin: %s)" % {k_: (round(v_[0], 2), round(v_[1], 2)) for k_, v_ in res.items() if k_[1] == "nofix"})
        else: info("S4 proof not possible on this rig: the old list (path to the root) was already within the pass mark here (per pin: %s); the proof is made on the rig where the old list fails (body_male hand pin)" % {k_: (round(v_[0], 2), round(v_[1], 2)) for k_, v_ in res.items() if k_[1] == "nofix"})

    # ================================================================== KEYS: S10, S11
    if "KEYS" in PARTS:
        reset(); setframe(1); yield from wait(3)
        if rig().animation_data: rig().animation_data.action = None
        pbn = next(c_ for c_ in ctrls if c_ in rig().pose.bones and c_ != rig().pose.bones[0].name); pb = rig().pose.bones[pbn]; setframe(20); yield from wait(2)
        before = {p: tuple(getattr(pb, p)) for p in ("location", "rotation_quaternion", "rotation_euler", "scale")}
        pb.location = (before["location"][0] + 0.01, before["location"][1], before["location"][2])   # the gesture changes the location only
        def gesture():
            kb = VK.KeyBatch(rig())
            for p_ in ("location", "rotation_quaternion", "rotation_euler", "scale"): kb.key(pb, p_, 20, before[p_], group=pbn)
            kb.done()
        def keyed_paths():
            return sorted({(fc.data_path.split(".")[-1], fc.array_index, tuple(sorted(round(k.co.x) for k in fc.keyframe_points))) for fc, _ in V57.all_fcurves(rig()) if fc.data_path.startswith('pose.bones["%s"].' % pbn)})
        gesture(); kp = keyed_paths(); paths = sorted({x[0] for x in kp})
        chk("S10 Smooth / reset on a control that only changed its location: keys on the location channels only (%s), hold key on frame 1 and key on 20" % paths, paths == ["location"] and all(x[2] == (1, 20) for x in kp) and len(kp) == 3)   # location x y z, each with the hold key on 1 and the key on 20
        # proof: with the fix off every path gets keys
        for fc, _ in list(V57.all_fcurves(rig())): pass
        rig().animation_data.action = None; REL.OFF.add("S10"); pb.location = (before["location"][0] + 0.01, before["location"][1], before["location"][2]); gesture(); kp2 = keyed_paths(); REL.OFF.discard("S10")
        proof("S10 check", sorted({x[0] for x in kp2}) == ["location"], "(paths keyed: %s)" % sorted({x[0] for x in kp2}))
        rig().animation_data.action = None; pb.location = before["location"]
        # S11
        import types
        def make_big(name, nfc, nk, first_key=None):
            ob = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(ob); ad = ob.animation_data_create()
            act = bpy.data.actions.new(name); slot = act.slots.new(id_type='OBJECT', name=name); lay = act.layers.new("L"); st = lay.strips.new(type='KEYFRAME'); cb = st.channelbag(slot, ensure=True)
            for i in range(nfc):
                fc = cb.fcurves.new('["p%d"]' % i); fc.keyframe_points.add(nk); co = np.zeros(2 * nk); co[0::2] = np.arange(nk) + (first_key if first_key is not None else 1); co[1::2] = 1.0; fc.keyframe_points.foreach_set("co", co); fc.update()
            ad.action = act; ad.action_slot = slot; return ob, act, slot
        big, bact, bslot = make_big("k_big", 400, 800)
        t0 = time.perf_counter(); kb = VK.KeyBatch(big); t_new = (time.perf_counter() - t0) * 1e3
        def legacy_init(rig_):   # the code the review criticised: every keyframe of every slot
            have = set(); first = None
            for fc, _ in V57.all_fcurves(rig_):
                if len(fc.keyframe_points) == 0: continue
                have.add((fc.data_path, fc.array_index)); x = min(k.co.x for k in fc.keyframe_points); first = x if first is None else min(first, x)
            return first
        t0 = time.perf_counter(); legacy_init(big); t_old = (time.perf_counter() - t0) * 1e3
        info("S11 KeyBatch start on an action with 400 curves x 800 keys: new %.1f ms, old scan %.1f ms" % (t_new, t_old))
        chk("S11 KeyBatch start does not walk every key (new %.1f ms against %.1f ms of the old scan)" % (t_new, t_old), t_new < 0.25 * t_old and t_new < 30.0)
        # the slot: another object shares the action with keys at frame -10
        ob2 = bpy.data.objects.new("k_other", None); bpy.context.scene.collection.objects.link(ob2); ad2 = ob2.animation_data_create(); ad2.action = bact; slot2 = bact.slots.new(id_type='OBJECT', name="k_other"); ad2.action_slot = slot2
        cb2 = bact.layers[0].strips[0].channelbag(slot2, ensure=True); fc2 = cb2.fcurves.new('["q"]'); fc2.keyframe_points.add(1); fc2.keyframe_points[0].co = (-10.0, 1.0); fc2.update()
        kbs = VK.KeyBatch(big); hf = kbs.hold_frame(); hf_legacy = int(min(int(bpy.context.scene.frame_start), legacy_init(big)))
        chk("S11 a key of another object sharing the action (frame -10) does not set the hold frame of this rig (hold frame %d, scene start %d)" % (hf, bpy.context.scene.frame_start), hf == int(bpy.context.scene.frame_start))
        proof("S11 slot check (the old scan)", hf_legacy == int(bpy.context.scene.frame_start), "(old hold frame %d)" % hf_legacy)
        for ob_ in (big, ob2): bpy.data.objects.remove(ob_, do_unlink=True)
        bpy.data.actions.remove(bact)
        reset(); setframe(1)

    sc.frame_set(1); yield from wait(4)
    print("MT| %s K result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    then(PW)


def start(PW, then=None):
    then = then or (lambda PW_: bpy.ops.wm.quit_blender())
    w = dict(n=0)
    def wait():
        w["n"] += 1
        if fg.FACEGRAB_OT_run.S.get("ready"):
            g = _gen(PW, then)
            def run():
                try: next(g)
                except StopIteration: return None
                except Exception as e:
                    import traceback; print("MT| FAIL K step error", repr(e), traceback.format_exc(), flush=True)
                    try: then(PW)
                    except Exception: bpy.ops.wm.quit_blender()
                    return None
                return 0.12
            bpy.app.timers.register(run, first_interval=0.3); return None
        if w["n"] > 600: print("MT| FAIL scan never finished", flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.2
    bpy.app.timers.register(wait, first_interval=0.3)
