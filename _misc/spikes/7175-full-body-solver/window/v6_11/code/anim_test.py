"""anim_test.py - V611 (AN): the ANIMATION PASS. A real window, simulated mouse and keys, Auto key ON: two short shots are animated with the tool,
then measured frame by frame. Run by anim.sh (env ANIM_TEST=1, ANIM_SHOT=A|AB, ANIM_OUT=<folder>); NOT part of t.sh (takes about 6-10 minutes).
  Shot A (48 frames, any rig): both feet pinned as keyed contacts, one foot lifted (contact off), moved, planted (contact on), hips shifted,
          one hand reaches a point in space and is held 12 frames as a keyed contact while the hips move, then let go. Poses on 1, 9, 17, 25, 31, 37, 48.
  Shot B (body_male only, on top of A): face change (jaw) on two keys, two fingers curled and one fingertip pinned, a bend on a forearm, one Smooth stroke.
After each shot the file stores `anim_out/<tag>_<shot>_samples.json`: for every frame the world position of every body joint (evaluated rig, tool running),
the F-curve inventory, the contacts with their plants, what each action keyed. anim_report.py turns that into the tables.
Prints `MT| AN ...` lines. The plan is a generator: every `yield` lets the window handle the simulated events (same style as v611i_test.py)."""
import bpy, os, re, time, json, traceback
import numpy as np
import face_grab as fg
from bpy_extras import view3d_utils

OUT = os.environ.get("ANIM_OUT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "anim_out")
os.makedirs(OUT, exist_ok=True)


def _plan(PW, then):
    import puppet_v57 as V57, puppet_v61_live as LIVE
    C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; tag = os.environ.get("MARRY_TAG", "rig")
    class _Scene:   # the scene looked up at every use: an undo reloads the data and an old reference to the scene is dead afterwards (it killed the first run of the Ctrl+Z check)
        def __getattr__(self, n): return getattr(bpy.context.scene, n)
        def __setattr__(self, n, v): setattr(bpy.context.scene, n, v)
    sc = _Scene()
    SHOT = os.environ.get("ANIM_SHOT", "A"); LABEL = os.environ.get("ANIM_LABEL", "A")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; S = C.R.S; names = list(S.names); H = float(C.R.height_world); FS = fg.FACEGRAB_OT_run.S
    up = np.array(C.R.up, float); fwd = np.array(C.R.fwd, float); lat = np.cross(up, fwd); lat /= np.linalg.norm(lat)
    LOGF = open(os.path.join(OUT, "%s_log.txt" % tag), "a", encoding="utf-8")

    def info(t): print("MT| AN info:", t, flush=True); LOGF.write(t + "\n"); LOGF.flush()
    def chk(t, ok): print("MT|", "ok  " if ok else "FAIL", "AN:", t, flush=True); LOGF.write(("ok   " if ok else "FAIL ") + t + "\n"); LOGF.flush()
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=int(p[0]), y=int(p[1]), **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def J(jn): C.dirty = True; return C.joint_positions()[S.idx[jn]].copy()
    def mm(x): return float(np.linalg.norm(x)) * 1e3
    def wait(k=3):
        for _ in range(k): yield
    def shot(path):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=path)
    def skin_here(p):
        P = FS["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); FS["stale"] = True
    def settle_on(q, k=8):
        ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1] + 1)); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(k)
    def setframe(f):
        sc.frame_set(int(f)); C.dirty = True; yield from wait(2)

    # ------------------------------------------------------------------ names
    isL = lambda x: ("Left" in x) or x.endswith("_L") or x.endswith(".L"); isR = lambda x: ("Right" in x) or x.endswith("_R") or x.endswith(".R")
    hipsn = next((x for x in names if x.lower().endswith("hips")), names[0])
    handR = next((x for x in names if isR(x) and (x.endswith("RightHand") or x == "hand_R")), None); handL = next((x for x in names if isL(x) and (x.endswith("LeftHand") or x == "hand_L")), None)
    footL = next((x for x in names if x.endswith("LeftFoot") or x == "foot_L"), None); footR = next((x for x in names if x.endswith("RightFoot") or x == "foot_R"), None)
    farmR = next((x for x in names if isR(x) and (x.endswith("RightForeArm") or x == "farm_R")), None)
    info("rig %s: %d joints, hips %s, feet %s %s, hands %s %s, frame range %d-%d, unit height %.3f, up %s fwd %s" % (tag, len(names), hipsn, footL, footR, handL, handR, sc.frame_start, sc.frame_end, H, np.round(up, 2), np.round(fwd, 2)))

    # ------------------------------------------------------------------ the mouse
    def press_drag(q, delta_px, steps=10):
        ev('LEFTMOUSE', 'PRESS', q); yield
        for _w in range(40):
            if C.drag is not None or FS.get("drag") is not None: break
            yield
        kind = "puppet" if C.drag is not None else ("face" if FS.get("drag") is not None else None)
        for k in range(1, steps + 1): ev('MOUSEMOVE', 'NOTHING', (q[0] + delta_px[0] * k // steps, q[1] + delta_px[1] * k // steps)); yield
        yield from wait(5)
        ev('LEFTMOUSE', 'RELEASE', (q[0] + delta_px[0], q[1] + delta_px[1])); yield from wait(6)
        return kind

    def drag_joint(jn, delta, steps=10):
        """a press right on the dot of joint jn, pulled by delta (world units); returns (started drag, joint moved mm)"""
        p0 = J(jn); a0 = at(p0); a1 = at(p0 + np.asarray(delta, float))
        yield from settle_on(a0, 8)
        ev('LEFTMOUSE', 'PRESS', a0); yield
        for _w in range(40):
            if C.drag is not None: break
            yield
        started = C.drag is not None
        for q in range(1, steps + 1): ev('MOUSEMOVE', 'NOTHING', (a0[0] + (a1[0] - a0[0]) * q // steps, a0[1] + (a1[1] - a0[1]) * q // steps)); yield
        yield from wait(5)
        ev('LEFTMOUSE', 'RELEASE', a1); yield from wait(8)
        return started, mm(J(jn) - p0)

    def press_key(k, jn=None, pos=None, **m):
        """a key over joint jn (the mouse hovers its dot first so the tool knows the joint)"""
        p = pos or at(J(jn)); yield from settle_on(p, 8)
        ev(k, 'PRESS', p, **m); yield; ev(k, 'RELEASE', p, **m); yield from wait(6)

    # ------------------------------------------------------------------ what the action wrote
    def digest():
        return {(fc.data_path, fc.array_index, round(k.co.x, 3)): round(k.co.y, 5) for fc, _ in V57.all_fcurves(rig()) for k in fc.keyframe_points}
    def keyset():
        return {(fc.data_path, fc.array_index, round(k.co.x, 3)) for fc, _ in V57.all_fcurves(rig()) for k in fc.keyframe_points}
    def bonesnap():
        o = rig(); d = {}
        for b in o.pose.bones:
            d[b.name] = np.array(list(b.location) + list(b.rotation_quaternion) + list(b.rotation_euler) + list(b.scale) + [getattr(b, p) for p in ("bbone_curveinx", "bbone_curveinz", "bbone_curveoutx", "bbone_curveoutz")])
        return d
    def bonecustom():
        o = rig(); return {b.name: {k: float(b[k]) for k in b.keys() if isinstance(b[k], (int, float))} for b in o.pose.bones}
    ACT = []   # one record per action: what it keyed (new channels) and which bones changed at that frame

    def action(label, frame, gen_fn):
        """run a generator of mouse work at `frame`; record the keys it added (data path, index) and the bones whose pose values changed"""
        yield from setframe(frame); k0 = digest(); s0 = bonesnap(); t0 = time.perf_counter()
        res = yield from gen_fn()
        k1 = digest(); s1 = bonesnap(); new = sorted(k for k in k1 if k not in k0 or abs(k1[k] - k0[k]) > 1e-6)   # a key that already sat on the frame and got a new value counts as keyed (the first version counted only NEW channels and reported finger poses on an existing key as "not keyed")
        chg = sorted(b for b in s1 if b in s0 and np.abs(s1[b] - s0[b]).max() > 1e-6)
        keyed_bones = sorted({re.match(r'pose\.bones\["(.+?)"\]', dp).group(1) for dp, i, f in new if re.match(r'pose\.bones\["(.+?)"\]', dp)})
        notkeyed = [b for b in chg if b not in keyed_bones and b not in ("root",)]
        seg = [("loc", 0, 3), ("quat", 3, 7), ("euler", 7, 10), ("scale", 10, 13), ("bbone", 13, 17)]
        why_nk = {b: [(n_, round(float(np.abs(s1[b][i0:i1] - s0[b][i0:i1]).max()), 4)) for n_, i0, i1 in seg if np.abs(s1[b][i0:i1] - s0[b][i0:i1]).max() > 1e-6] for b in notkeyed[:4]}
        keyedonly = [b for b in keyed_bones if b not in chg]
        rec = dict(label=label, frame=frame, new_keys=len(new), keyed_bones=keyed_bones, changed_bones=chg, touched_not_keyed=notkeyed, keyed_not_touched=keyedonly, by_prop={}, msg=getattr(C, "msg", ""))
        for dp, i, f in new:
            p = re.sub(r'^pose\.bones\["(.+?)"\]\.', '', dp); rec["by_prop"][p] = rec["by_prop"].get(p, 0) + 1
        ACT.append(rec)
        info("ACTION %s @%d: %d new keys on %d bones; props %s; touched but NOT keyed %s; keyed but untouched %s; msg %r; changed channels of the first not keyed %s" % (label, frame, len(new), len(keyed_bones), rec["by_prop"], notkeyed[:8], keyedonly[:8], rec["msg"], why_nk))
        return res

    # ------------------------------------------------------------------ sampling of the playback
    def contacts_dump():
        E = C.contacts; E._cl_key = None; out = []
        for c in E.read():
            pl = E.plants.get(c.key()) or E.plant_of(c) or {}
            out.append(dict(jn=c["jn"], kind=c["kind"], a=c["a"], b=c["b"], e=c["e"], plant=(C.R.to_world(np.asarray(pl["loc"], float).reshape(1, 3))[0].tolist() if pl.get("loc") is not None else None)))
        return out
    def fcurves_dump():
        return [dict(path=fc.data_path, idx=fc.array_index, frames=[round(k.co.x, 2) for k in fc.keyframe_points], vals=[round(k.co.y, 4) for k in fc.keyframe_points], interp=sorted({k.interpolation for k in fc.keyframe_points}), types=sorted({k.type for k in fc.keyframe_points})) for fc, _ in V57.all_fcurves(rig())]
    def sample_all(frames, label):
        """play back frame by frame (frame_set, the live solve of the tool running): world position of every body joint at every frame, and the time frame_set took"""
        out = {}; ms = {}
        for f in frames:
            t0 = time.perf_counter(); sc.frame_set(int(f)); t1 = time.perf_counter(); yield; yield
            bpy.context.view_layer.update(); C.R.rebind(); out[int(f)] = C.R.to_world(C.R.joint_world()[0]).tolist(); ms[int(f)] = (t1 - t0) * 1e3
        return out, ms
    def dump(label, extra=None):
        d = dict(tag=tag, label=label, names=names, frames=[], contacts=contacts_dump(), fcurves=fcurves_dump(), actions=ACT, lat=lat.tolist(), up=up.tolist(), fwd=fwd.tolist(), unit_height=H)
        if extra: d.update(extra)
        json.dump(d, open(os.path.join(OUT, "%s_%s.json" % (tag, label)), "w"), default=str)
        return d

    if os.environ.get("ANIM_OFF"):   # V611 (pfix_keys): fixes switched off for a before / after measurement (v611_release.OFF: "S4", "B1a", "B1b", "B1c", "B2", "S10")
        import v611_release as REL_; REL_.OFF.update(x for x in os.environ["ANIM_OFF"].split(",") if x); info("fixes switched OFF for this run: %s" % sorted(REL_.OFF))
    t0 = time.time()
    while not FS.get("ready"):
        yield
        if time.time() - t0 > 240: chk("scan never finished", False); return
    if bpy.data.texts:
        ev('MOUSEMOVE', 'NOTHING', (1129, 409)); yield; ev('LEFTMOUSE', 'PRESS', (1129, 409)); yield; ev('LEFTMOUSE', 'RELEASE', (1129, 409)); yield from wait(4)
    yield from wait(3)

    def hold_err(frames):
        """worst distance of a held joint from its plant over the frames (rig as evaluated now, the tool running)"""
        E = C.contacts; E._cl_key = None; worst = (0.0, None, None)
        for f in frames:
            sc.frame_set(int(f)); bpy.context.view_layer.update(); C.R.rebind(); P = C.R.to_world(C.R.joint_world()[0])
            for c in E.read():
                if c["kind"] == "loc" and c["a"] <= f <= c["e"] and c.key() in E.plants:
                    dd = float(np.linalg.norm(P[S.idx[c["jn"]]] - C.R.to_world(np.asarray(E.plants[c.key()]["loc"], float).reshape(1, 3))[0]) * 1e3)
                    if dd > worst[0]: worst = (dd, c["jn"], f)
        return worst
    def use_phase():
        E = C.contacts
        # ---- U1: scrub with the tool running: forward, back, jumps; time per frame, the pins the tool holds at each frame against the contacts' ranges
        E._cl_key = None; cons = [c for c in E.read() if c["kind"] in ("loc", "rot")]; wrong = []; ms = []
        seq = list(range(1, 49)) + list(range(48, 0, -1)) + [24, 3, 40, 12, 47, 1]
        for f in seq:
            t0 = time.perf_counter(); sc.frame_set(int(f)); ms.append((time.perf_counter() - t0) * 1e3); yield; yield
            want = {c["jn"] for c in cons if c["a"] <= f <= c["e"] and c["kind"] == "loc"}; have = {jn for jn, st in C.pins.items() if st.get("loc") is not None}
            if want != have: wrong.append((f, sorted(want ^ have)))
        info("U1 scrub: %d frame changes, frame_set ms mean %.1f median %.1f max %.1f; frames where the tool's pins differ from the contacts: %d %s" % (len(seq), np.mean(ms), np.median(ms), max(ms), len(wrong), wrong[:6]))
        chk("U1 the pins at every frame equal the contacts' ranges (scrub forward, back, jumps)", not wrong)
        w = hold_err(range(1, 49)); info("U1 after the scrub: worst hold error %.2f mm (%s at frame %s)" % w)
        chk("U1 holds still exact after the scrub (%.2f mm)" % w[0], w[0] < 1.0)
        yield from scrub_phase()   # U4: the playhead dragged with the mouse (before U2 / U3: those change keys and Ctrl+Z reloads the data)
        # ---- U2: re-pose on an existing key: foot_L at frame 9 pulled somewhere else
        yield from setframe(1); S0, _m = yield from sample_all(range(1, 49), "before_repose"); d0 = digest(); n0 = len(V57.all_fcurves(rig()))
        def rp():
            st, d = yield from drag_joint(footL, lat * 0.08 * H + fwd * 0.05 * H); info("U2 re-pose foot at frame 9: started %s moved %.0f mm" % (st, d)); return None
        yield from action("U2 re-pose foot on existing key", 9, rp)
        d1 = digest(); n1 = len(V57.all_fcurves(rig())); S1, _m = yield from sample_all(range(1, 49), "after_repose")
        newkeys = [k for k in d1 if k not in d0]; changedv = [k for k in d1 if k in d0 and abs(d1[k] - d0[k]) > 1e-4]
        frs = sorted({k[2] for k in changedv}); frs_new = sorted({k[2] for k in newkeys})
        dmax = {f: max(np.linalg.norm(np.array(S1[f]) - np.array(S0[f]), axis=1) * 1e3) for f in range(1, 49)}
        info("U2 re-pose: f-curves %d -> %d, keys added %d (frames %s), key values changed %d (frames %s); per-frame joint change mm at frames 1,5,9,13,17,20,30,48: %s" % (n0, n1, len(newkeys), frs_new, len(changedv), frs, {f: round(dmax[f], 1) for f in (1, 5, 9, 13, 17, 20, 30, 48)}))
        chk("U2 re-pose on an existing key overwrites it: no new key channel, no keys on other frames (changed frames %s, new key frames %s)" % (frs, frs_new), n1 == n0 and set(frs) <= {9} and set(frs_new) <= {9})
        info("U2 frames whose evaluated pose changed by more than 1 mm: %s" % [f for f in range(1, 49) if dmax[f] > 1.0])
        # ---- U3: Ctrl+Z across frame changes
        yield from setframe(31); dA = digest()
        def dr():
            st, d = yield from drag_joint(hipsn, lat * 0.05 * H); info("U3 hips drag at frame 31: started %s moved %.0f mm" % (st, d)); return None
        yield from action("U3 drag to undo", 31, dr); dB = digest(); chB = [k for k in dB if dB.get(k) != dA.get(k)]
        yield from setframe(10); yield from wait(3); q = (r.x + r.width // 2, r.y + r.height // 2); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(2)
        f_before = sc.frame_current; ev('Z', 'PRESS', q, ctrl=True); yield; ev('Z', 'RELEASE', q, ctrl=True); yield from wait(10)
        dC = digest(); chC = [k for k in dC if dC.get(k) != dA.get(k)] + [k for k in dA if k not in dC]
        info("U3 after Ctrl+Z from frame 10: frame now %d (was %d), key values still different from before the drag: %d (the drag changed %d)" % (sc.frame_current, f_before, len(chC), len(chB)))
        chk("U3 Ctrl+Z from another frame takes the drag at frame 31 back completely", len(chC) == 0 and len(chB) > 0)
        w = hold_err(range(25, 37)); info("U3 holds after the undo: worst %.2f mm (%s frame %s)" % w); chk("U3 holds exact after the undo", w[0] < 1.0)
        yield from setframe(31); yield from wait(3); ev('Z', 'PRESS', q, ctrl=True, shift=True); yield; ev('Z', 'RELEASE', q, ctrl=True, shift=True); yield from wait(10)
        dD = digest(); chD = [k for k in dD if dD.get(k) != dB.get(k)]; info("U3 redo (Ctrl+Shift+Z): keys differing from the dragged state %d" % len(chD)); chk("U3 redo brings the drag back", len(chD) == 0)
        return None
    def scrub_phase():
        """U4: the playhead dragged with the mouse on a Dope Sheet ruler while the tool runs (real events). Every redraw of the 3D view reads the evaluated rig (no update call) and compares each held joint with its plant: what the animator sees (method of win_test_scrub.py)"""
        E = C.contacts; E._cl_key = None; R = C.R; ob = rig(); cons = [c for c in E.read() if c["kind"] == "loc" and c.key() in E.plants]
        plants = {c.key(): R.to_world(np.asarray(E.plants[c.key()]["loc"], float).reshape(1, 3))[0] for c in cons}
        W0 = R.to_world(R.joint_world()[0]); off = {}
        for c in cons:
            p_ = W0[R.S.idx[c["jn"]]]; best = min(((np.linalg.norm(np.array(ob.matrix_world @ getattr(b, e)) - p_), b.name, e) for b in ob.pose.bones for e in ("head", "tail")), key=lambda t: t[0]); off[c["jn"]] = (best[1], best[2])
        SAMP = []; MODE = [""]
        def sample():
            try:
                dg = bpy.context.evaluated_depsgraph_get(); eo = ob.evaluated_get(dg); f = sc.frame_current; w = 0.0; wj = None
                for c in cons:
                    if c["a"] <= f <= c["e"]:
                        b_, e_ = off[c["jn"]]; dd = float(np.linalg.norm(np.array(eo.matrix_world @ getattr(eo.pose.bones[b_], e_)) - plants[c.key()]) * 1e3)
                        if dd > w: w, wj = dd, c["jn"]
                SAMP.append((MODE[0], f, round(w, 2), wj))
            except Exception as ex: SAMP.append((MODE[0], repr(ex)))
        h = bpy.types.SpaceView3D.draw_handler_add(sample, (), 'WINDOW', 'POST_PIXEL')
        before = {x.as_pointer() for x in win.screen.areas}
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.area_split(direction='HORIZONTAL', factor=0.3)
        yield from wait(5); v3 = [x for x in win.screen.areas if x.type == 'VIEW_3D']; tl = min(v3, key=lambda x: x.y); tl.type = 'DOPESHEET_EDITOR'; tl.spaces[0].show_region_ui = False; yield from wait(6)
        rg = [x for x in tl.regions if x.type == 'WINDOW'][0]
        with bpy.context.temp_override(window=win, area=tl, region=rg):
            try: bpy.ops.action.view_all()
            except Exception as ex: info("view_all %r" % (ex,))
        yield from wait(5); v2 = rg.view2d; y = rg.y + rg.height - 8; fx = lambda f: rg.x + v2.view_to_region(f, 0, clip=False)[0]
        def pdrag(name, f0, f1, n, dt_steps):
            MODE[0] = name; ev('MOUSEMOVE', 'NOTHING', (fx(f0), y)); yield from wait(2); ev('LEFTMOUSE', 'PRESS', (fx(f0), y)); yield from wait(2)
            for i in range(n + 1):
                ev('MOUSEMOVE', 'NOTHING', (fx(f0) + (fx(f1) - fx(f0)) * i / n, y)); yield from wait(dt_steps)
            MODE[0] = name + "_hold"; yield from wait(8); ev('LEFTMOUSE', 'RELEASE', (fx(f1), y)); yield from wait(8); MODE[0] = "idle"
        yield from pdrag("slow", 1, 47, 60, 1); yield from pdrag("fast", 47, 1, 12, 1); yield from pdrag("wiggle", 22, 34, 40, 1)
        MODE[0] = "play"; sc.frame_set(1); yield from wait(4)
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.animation_play()
        yield from wait(40)
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.animation_cancel(restore_frame=False)
        bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
        for m in sorted({x[0] for x in SAMP}):
            v = [x for x in SAMP if x[0] == m and len(x) > 3]
            if v: b = max(v, key=lambda x: x[2]); info("U4 playhead %s: %d draws, %d frames, worst hold error seen %.2f mm (%s at frame %s), draws over 1 mm %d" % (m, len(v), len({x[1] for x in v}), b[2], b[3], b[1], sum(1 for x in v if x[2] > 1)))
        chk("U4 no hold error over 1 mm seen at any redraw while scrubbing (slow, fast, wiggle) with the mouse", all(x[2] <= 1.0 for x in SAMP if len(x) > 3 and x[0] in ("slow", "slow_hold", "fast", "fast_hold", "wiggle", "wiggle_hold")))
        return None
    def setview(v): sp.region_3d.view_location = v[0]; sp.region_3d.view_distance = v[1]; sp.region_3d.view_rotation = v[2]; a.tag_redraw()
    def record_B(view0):
        """shot B on top of A (body_male): face (jaw, brow) on two keys, two fingers curled and a fingertip pinned for one pose, a bend on a forearm on one key, one Smooth stroke on a key"""
        import f_test as FT
        names_fg = FS["scan"].names; jaw = next((x for x in names_fg if "jaw" in x.lower()), None); brow = next((x for x in names_fg if "brow" in x.lower() and x.endswith((".L", "_L"))), None) or next((x for x in names_fg if "brow" in x.lower()), None)
        hb_ = names.index("head") if "head" in names else None
        def ctrl_skin(nm):
            P = FS["ops"].world.read(); w = FS["scan"].W[names_fg.index(nm)]; return skin_here(P[int(np.argmax(w))])
        info("B controls: jaw %s, brow %s" % (jaw, brow))
        # --- B1 frame 13: jaw opens, brow up (two face controls)
        def b1():
            look(J("head"), 0.5 * H); yield from wait(6)
            wm.facegrab_body = False
            for nm_, d_, t_ in ((jaw, (0, 45), "jaw"), (brow, (0, -25), "brow")):
                if not nm_: continue
                q = ctrl_skin(nm_); yield from settle_on(q, 12); j0 = FS["scan"].names[FS["cands"][FS.get("ci_pos", 0)]] if FS.get("cands") and FS["cands"][FS.get("ci_pos", 0)] != fg.BODY else "BODY"
                k = yield from press_drag(q, d_); info("B1 %s drag: hover offered %s, drag kind %s" % (t_, j0, k))
            setview(view0); yield from wait(4); return None
        yield from action("B1 face: jaw open + brow up", 13, b1)
        # --- B2 frame 37: jaw closes again
        def b2():
            look(J("head"), 0.5 * H); yield from wait(6)
            wm.facegrab_body = False
            if jaw: q = ctrl_skin(jaw); yield from settle_on(q, 12); k = yield from press_drag(q, (0, -45)); info("B2 jaw drag back kind %s" % k)
            setview(view0); yield from wait(4); return None
        yield from action("B2 face: jaw closes", 37, b2)
        # --- B3 frame 25: curl two fingers of the left hand (the free hand)
        tips = [x for x in ("f_middle_tip_L", "f_index_tip_L") if x in S.idx]
        def b3():
            look(J("hand_L"), 0.45 * H); yield from wait(6)
            for t_ in tips:
                q = skin_here(J(t_)); yield from settle_on(q, 8); h0 = J(t_); k = yield from press_drag(q, (0, -60)); info("B3 finger %s drag kind %s, tip moved %.0f mm" % (t_, k, mm(J(t_) - h0)))
            setview(view0); yield from wait(4); return None
        yield from action("B3 curl two fingers", 25, b3)
        # --- B4 frame 31: pin a fingertip (contact keyed), B4b frame 37: let it go
        def b4():
            look(J("hand_L"), 0.45 * H); yield from wait(6)
            yield from press_key('P', tips[0]); setview(view0); yield from wait(4); return None
        if tips: yield from action("B4 pin fingertip", 31, b4)
        def b4b():
            look(J("hand_L"), 0.45 * H); yield from wait(6)
            yield from press_key('P', tips[0]); setview(view0); yield from wait(4); return None
        if tips: yield from action("B4b release fingertip", 37, b4b)
        # --- B5 frame 19: bend the right forearm chain (Ctrl + right drag in the middle)
        vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
        bendy = sorted((b for b in rig().pose.bones if b.bone.bbone_segments > 1 and b.name in vg and "f_" not in b.name and "thumb" not in b.name), key=lambda b: -b.bone.length)
        bendy = next((b.name for b in bendy if "arm" in b.name.lower() and not b.name.endswith(".R")), bendy[0].name if bendy else None)
        def b5():
            if not bendy: return None
            chb = FT.chain_of_bone(rig(), bendy); ray_, aim_ = FT.make_aim(FS, win, a, r, sp, rig); look(FT.chain_at(rig(), chb, .5), 0.9 * H); yield from wait(6)
            pt, part, _n = aim_(chb, 0.5, "middle"); info("B5 bend on chain %s: aim part %s at %s" % (chb.bones[0], part, pt)); yield from settle_on(pt, 6)
            ev('RIGHTMOUSE', 'PRESS', pt, alt=True); yield from wait(3)
            for k in range(1, 9): ev('MOUSEMOVE', 'NOTHING', (pt[0] + 30 * k // 8, pt[1] + 40 * k // 8), alt=True); yield
            yield from wait(4); ev('RIGHTMOUSE', 'RELEASE', (pt[0] + 30, pt[1] + 40), alt=True); yield from wait(8); setview(view0); yield from wait(4); return None
        yield from action("B5 bend forearm", 19, b5)
        # --- B6 frame 43: one Smooth stroke (Shift + left drag) over the right arm
        def b6():
            look(J("uarm_R"), 1.0 * H); yield from wait(6)
            p0 = skin_here((J("uarm_R") + J("farm_R")) / 2); p1 = skin_here((J("farm_R") + J("hand_R")) / 2); yield from settle_on(p0, 6)
            ev('LEFTMOUSE', 'PRESS', p0, shift=True); yield from wait(3)
            for k in range(1, 13): ev('MOUSEMOVE', 'NOTHING', (p0[0] + (p1[0] - p0[0]) * k // 12, p0[1] + (p1[1] - p0[1]) * k // 12), shift=True); yield
            yield from wait(3); ev('LEFTMOUSE', 'RELEASE', p1, shift=True); yield from wait(8); setview(view0); yield from wait(4); return None
        yield from action("B6 smooth stroke on the arm", 43, b6)
        return None
    from bpy.app.handlers import persistent
    @persistent
    def _probe_save_pre(*aa):   # runs after the tool's own save_pre (added later in the list): what the bake layer looks like at the moment the file is written
        try:
            tr = LIVE.LAY.layer_parts(C)[0]; info("   (handler order check) save_pre handlers %s; save_pre sees: layer %s muted %s saving %s state %s" % ([getattr(h_, "__module__", "?") + "." + getattr(h_, "__name__", "?") for h_ in bpy.app.handlers.save_pre], tr is not None, (tr.mute if tr is not None else None), LIVE.S["saving"], LIVE.S["state"]))
        except Exception as e: info("probe save_pre error %r" % (e,))
    if _probe_save_pre not in bpy.app.handlers.save_pre: bpy.app.handlers.save_pre.append(_probe_save_pre)
    def save_copy(name, real=False):
        """save the file the way an animator would (Ctrl+S = real, else a copy) and log what the bake layer looked like at that moment"""
        tr = LIVE.LAY.layer_parts(C)[0]
        info("SAVE %s: bake state %s, loaded %s, layer %s, muted %s, bake running %s" % (name, LIVE.S["state"], LIVE.S["loaded"], tr is not None, (tr.mute if tr is not None else None), LIVE.S["bake_running"]()))
        fp = os.path.join(OUT, name)
        if real: bpy.ops.wm.save_as_mainfile(filepath=fp)
        else: bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    def do_B():
        ACT.append(dict(label="---- shot B starts ----")); yield from record_B((sp.region_3d.view_location.copy(), sp.region_3d.view_distance, sp.region_3d.view_rotation.copy()))
        yield from setframe(1); yield from wait(4); S_ab, MS_ab = yield from sample_all(range(1, 49), "AB_live"); dump("AB_live", dict(samples=S_ab, ms=MS_ab))
        shdir = os.path.join(OUT, "sheet_%s_AB" % tag); os.makedirs(shdir, exist_ok=True)
        for f in list(range(1, 49, 6)) + [48]:
            yield from setframe(f); yield from wait(5); shot(os.path.join(shdir, "f%02d.png" % f))
        save_copy("%s_AB_prebake.blend" % tag); info("saved %s_AB_prebake.blend" % tag)

        return None
    PHASE = os.environ.get('ANIM_PHASE', 'REC,BAKE,USE')
    def prepare_loaded():   # a file saved by a REC run: the contacts and the keys are in it; the tool reads them from the keys
        sc.frame_start = 1; sc.frame_end = 48; sc.tool_settings.use_keyframe_insert_auto = True; yield from setframe(1); yield from wait(6)
        H_ = bpy.app.handlers; info("handlers: " + "; ".join("%s=%s" % (n_, [getattr(h_, "__module__", "?") + "." + getattr(h_, "__name__", "?") for h_ in getattr(H_, n_)]) for n_ in ("frame_change_post", "depsgraph_update_post", "save_pre", "save_post", "load_post", "undo_post")))
        info("loaded file: contacts %s, %d f-curves" % ([(c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in contacts_dump()], len(V57.all_fcurves(rig()))))
    def record_A():
        # ================================================================== SHOT A
        sc.frame_start = 1; sc.frame_end = 48; sc.tool_settings.use_keyframe_insert_auto = True
        reset(); yield from wait(3)
        if rig().animation_data and rig().animation_data.action: info("the rig file comes with an action: %s, %d f-curves" % (rig().animation_data.action.name, len(V57.all_fcurves(rig()))))
        full0 = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance, sp.region_3d.view_rotation.copy())
        if hasattr(wm, "puppet_hands"): wm.puppet_hands = 'PUPPET'
        P0 = {jn: J(jn) for jn in (hipsn, footL, footR, handR) if jn}
        side = lat * 0.5   # a step to the side (world units): about half a metre at unit height
        SK = 0.12 * H

        def a1():    # both feet pinned as keyed contacts (frame 1)
            yield from press_key('P', footL); yield from press_key('P', footR); return None
        yield from action("A1 pin both feet", 1, a1)
        info("contacts after A1: %s" % [(c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in contacts_dump()])

        def a2():    # frame 9: left foot lifts: end the contact, lift and move
            yield from press_key('P', footL)   # P inside a contact after its first frame = End contact here
            st, d = yield from drag_joint(footL, up * 0.12 * H + lat * 0.05 * H); info("A2 foot lift: started %s moved %.0f mm" % (st, d)); return None
        yield from action("A2 lift left foot", 9, a2)

        def a3():    # frame 17: plant the left foot a step to the side, contact on
            st, d = yield from drag_joint(footL, -up * 0.10 * H + lat * 0.12 * H); info("A3 foot move: started %s moved %.0f mm" % (st, d))
            yield from press_key('P', footL); return None
        yield from action("A3 plant left foot", 17, a3)

        def a4():    # frame 25: hips shift, hand reaches up to a point in space and is pinned (held until frame 36)
            st, d = yield from drag_joint(hipsn, lat * 0.10 * H); info("A4 hips shift: started %s moved %.0f mm" % (st, d))
            st, d = yield from drag_joint(handR, up * 0.28 * H + fwd * 0.12 * H - lat * 0.22 * H); info("A4 hand reach: started %s moved %.0f mm" % (st, d))
            yield from press_key('P', handR); return None
        yield from action("A4 hips + reach + pin hand", 25, a4)

        def a5():    # frame 31: hips move while the hand is held
            st, d = yield from drag_joint(hipsn, lat * 0.06 * H + fwd * 0.04 * H); info("A5 hips move: started %s moved %.0f mm; hand %.1f mm from its plant" % (st, d, mm(J(handR) - P_hand_hold[0]))); return None
        P_hand_hold = [None]
        def a4b(): P_hand_hold[0] = J(handR); return None
        yield from setframe(25); P_hand_hold[0] = J(handR)
        yield from action("A5 hips while hand held", 31, a5)

        def a6():    # frame 37: hips again, the hand lets go (contact ends), the hand drops
            st, d = yield from drag_joint(hipsn, -lat * 0.04 * H); info("A6 hips: started %s moved %.0f mm" % (st, d))
            yield from press_key('P', handR)
            st, d = yield from drag_joint(handR, -up * 0.25 * H - fwd * 0.05 * H); info("A6 hand drop: started %s moved %.0f mm" % (st, d)); return None
        yield from action("A6 hips, release hand, drop it", 37, a6)

        def a7():    # frame 48: closing pose, hips back near the middle
            st, d = yield from drag_joint(hipsn, -lat * 0.08 * H); info("A7 hips: started %s moved %.0f mm" % (st, d)); return None
        yield from action("A7 closing pose", 48, a7)
        info("contacts at the end of shot A: %s" % [(c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in contacts_dump()])
        for f in (1, 9, 17, 25, 31, 37, 48): pass

        # --- measurement 1: the tool running, live holds
        yield from setframe(1); yield from wait(4)
        S_live, MS_live = yield from sample_all(range(1, 49), "A_live")
        d = dump("A_live", dict(samples=S_live, ms=MS_live))
        info("A live: frame_set time ms: mean %.1f max %.1f" % (np.mean(list(MS_live.values())), max(MS_live.values())))
        # contact sheet frames (the tool drawing is ON: that is what the animator sees)
        shdir = os.path.join(OUT, "sheet_%s_A" % tag); os.makedirs(shdir, exist_ok=True)
        for f in list(range(1, 49, 6)) + [48]:
            yield from setframe(f); yield from wait(5); shot(os.path.join(shdir, "f%02d.png" % f))
        # --- save the pre-bake file for the vanilla check
        save_copy("%s_A_prebake.blend" % tag); info("saved %s_A_prebake.blend" % tag)
        if "B" in SHOT and tag.startswith("body_male"): yield from do_B()   # shot B on top of A: more keys, measured again as AB
        return None
    if 'REC' in PHASE.split(','): yield from record_A()
    else:
        yield from prepare_loaded()
        if 'RECB' in PHASE.split(','): yield from do_B()

    # --- the bake
    C.contacts.__dict__.pop("_loose_all", None)   # V611 (S4): the key frames that change with the tight bake tolerance are collected over this bake
    yield from setframe(1)
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.puppet.bake('INVOKE_DEFAULT')
    t0 = time.time()
    tl = 0.0; lastp = [None, time.time(), False]
    while time.time() - t0 < float(os.environ.get("ANIM_BAKE_MAX", "600")):
        b = LIVE.S.get("bake")
        if b and (b.get("done") or b.get("cancelled")): break
        if b and b.get("pct") != lastp[0]: lastp[0] = b.get("pct"); lastp[1] = time.time()
        if b and time.time() - lastp[1] > 90 and not lastp[2]:   # no progress for 90 s: which frames of the bake were never cached?
            lastp[2] = True; CACHE = C.contacts.__dict__.get("_rv_cache", {}); miss = [f for f in b["whole"] if float(f) not in CACHE]
            info("BAKE STALL at %s %%: frames not cached %s; contacts %s; in_build %s; pending %s; msgs %s" % (b.get("pct"), miss, [(c["jn"], c["a"], c["e"], C.contacts.methods.get(c.key())) for c in C.contacts.holding()], C.contacts.in_build, getattr(C.contacts, "_rv_pending", None), list(getattr(C, "contact_msgs", []))[:5]))
            if os.environ.get("ANIM_PROFILE"):
                import cProfile, pstats, io; pr = cProfile.Profile(); pr.enable(); yield from wait(25); pr.disable(); st_ = io.StringIO(); pstats.Stats(pr, stream=st_).sort_stats("cumulative").print_stats(28); LOGF.write(st_.getvalue()); LOGF.flush()
            LIVE.bake_cancel(C)
        if time.time() - tl > 15: tl = time.time(); info("bake running %.0f s: %s" % (time.time() - t0, {k: b.get(k) for k in ("pct", "slices", "running", "cancel")} if b else None))
        yield
    la_ = dict(getattr(C.contacts, "_loose_all", {})); info("TOL key frames the old 1 mm rule kept as the animator made them and the tight rule (0.1 / 0.2 mm) solves: %d frames, pose change on them (mm, largest joint): %s; largest %.2f mm" % (len(la_), sorted(((round(v_, 2), f_) for f_, v_ in la_.items()), reverse=True)[:12], max(la_.values()) if la_ else 0.0))   # V611 (S4)
    info("bake finished in %.1f s: state %s, %s" % (time.time() - t0, LIVE.S.get("state"), LIVE.state_text(C)[1][:120]))
    yield from wait(5)
    S_bk, MS_bk = yield from sample_all(range(1, 49), "baked")
    dump("%s_baked" % LABEL, dict(samples=S_bk, ms=MS_bk))
    save_copy("%s_%s_baked.blend" % (tag, LABEL)); info("saved %s_%s_baked.blend" % (tag, LABEL))
    if "USE" in PHASE.split(","):
        yield from use_phase()
    print("MT| AN shot A done", flush=True)
    then(PW)


def start(PW, then=None):
    then = then or (lambda PW_: bpy.ops.wm.quit_blender())
    it = _plan(PW, then)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            traceback.print_exc(); print("MT| FAIL AN: plan error", repr(e), flush=True)
            try: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.5)
