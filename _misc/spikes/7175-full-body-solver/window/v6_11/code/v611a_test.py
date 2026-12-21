"""v611a_test.py - V611 (A): window checks of slice A (solver robustness, fingers as solver chains, elastic pull, mirror), real window with simulated mouse events.
Started from launch_user.py (env MARRY_TEST): start(PW, then) runs the plan below, then hands over to marry_test.start (the v6.10 checks) which quits the window.
A check prints `MT| ok ...` or `MT| FAIL ...`. The plan is a generator: every `yield` lets the window process the simulated events."""
import bpy, os, re, time
import face_grab as fg
import numpy as np
from bpy_extras import view3d_utils


def _plan(PW, then):
    C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; n = dict(ok=0, bad=0); tag = os.environ.get("MARRY_TAG", "rig")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; S = C.R.S; names = list(S.names); H = float(C.R.height_world)

    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "A:", t, flush=True)
    then_ = then; then = lambda PW_: (print("MT| info A: %d presses needed a second try" % retried[0], flush=True), print("MT| %s A result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True), (bpy.ops.wm.quit_blender() if os.environ.get("V611A_ONLY") == "1" else then_(PW_)))   # V611 (R-test): V611A_ONLY=1 runs these checks alone and quits (a faster loop for the solver-side fixes)   # V611 (M): one total line per part (every exit of the plan goes through then)
    def info(t): print("MT| info A:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def shot(s):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "%s_A_%s.png" % (tag, s)))
    def J(jn): return C.joint_positions()[S.idx[jn]].copy()          # scene units, where the rig is now
    def allP(): return np.array(C.joint_positions(), float).copy()
    def mm(x): return float(np.linalg.norm(x)) / C.R.K * 1e3 if False else float(np.linalg.norm(x)) * 1e3
    def wait(k=3):
        for _ in range(k): yield
    moved = [0.0]; dragged_name = [None]; retried = [0]
    def drag_joint(jn, delta, steps=8, hold=False):
        """press on the dot of joint jn, move by delta (scene units, in the view plane x/z of the screen), release"""
        p0 = J(jn); a0 = at(p0); a1 = at(p0 + np.asarray(delta, float))
        ev('MOUSEMOVE', 'NOTHING', (a0[0] + 2, a0[1])); yield; ev('MOUSEMOVE', 'NOTHING', a0); yield from wait(2)
        pj = J(jn); ev('LEFTMOUSE', 'PRESS', a0); yield
        for _w in range(40):   # a loaded machine (other test windows) answers late: wait for the drag to start (up to ~5 s) instead of moving the mouse before the press was seen
            if C.drag is not None: break
            yield
        for _try in range(2):   # the hover needs time to settle on the dot on a busy machine: release, let the mouse rest on the dot, press again (counted in `retried`)
            if C.drag is not None: break
            ev('LEFTMOUSE', 'RELEASE', a0); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', (a0[0] + 1, a0[1] + 1)); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', a0); yield from wait(8); retried[0] += 1
            ev('LEFTMOUSE', 'PRESS', a0); yield
            for _w in range(30):
                if C.drag is not None: break
                yield
        if C.drag is None:
            with bpy.context.temp_override(window=win, area=a, region=r): us = PW.usable(bpy.context); ta = PW.tool_active(bpy.context); pk = C.pick(r, sp.region_3d, a0[0] - r.x, a0[1] - r.y, 60.0)
            info("press on %s at %s started no puppet drag: usable %s tool %s pick-within-60px %s, hover %s, surface_drag %s, drag state %s, solver ready %s" % (jn, a0, us, ta, pk, C.hover, wm.puppet_w5.surface_drag, C.drag, C.ready))
        else: dragged_name[0] = S.names[C.drag.jd]
        for q in range(1, steps + 1):
            ev('MOUSEMOVE', 'NOTHING', (a0[0] + (a1[0] - a0[0]) * q // steps, a0[1] + (a1[1] - a0[1]) * q // steps)); yield
        yield from wait(6)
        moved[0] = mm(J(jn) - pj)
        if dragged_name[0] != jn: info("the press on %s picked joint %s" % (jn, dragged_name[0]))
        if hold: return
        ev('LEFTMOUSE', 'RELEASE', a1); yield from wait(4)
        if red_text(): info("drag of %s: moved %.0f mm, red line: %s" % (jn, moved[0], [(short(u["joint"]), u["mm"]) for u in red_text()]))
    items0 = C.R.plan(C.mode); ov = [it[0] for it in items0 if C.R.has_cons[it[0]] and C.R.replace_info(it[0])[1] >= 0.999]
    info("plan has %d controls, %d fully replaced by a constraint (rotation): %s; writable: %s" % (len(items0), len(ov), [x.split(":")[-1] for x in ov][:40], [it[0].split(":")[-1] for it in items0 if it[0] not in ov][:40]))
    short = lambda x: x.split(':')[-1]
    def red_text():
        lr = C.last_result or {}
        return [u for u in lr.get("unfollowed", [])]
    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); fg.FACEGRAB_OT_run.S["stale"] = True
    view0 = (sp.region_3d.view_location.copy(), sp.region_3d.view_distance)
    # let the face scan finish first (the window is busy measuring)
    import face_grab as fg
    t0 = time.time()
    while not fg.FACEGRAB_OT_run.S.get("ready"):
        yield
        if time.time() - t0 > 90: chk("scan never finished", False); return
    info("scan (Building Puppet) took %.1f s from the plan start to ready" % (time.time() - t0))   # V611 (I6): wall time as the window shows it; the plan starts right after the tool starts
    if bpy.data.texts:   # a rig with scripts shows a 'trust' bar: the v6.10 checks click it away the same way (1129, 409)
        ev('MOUSEMOVE', 'NOTHING', (1129, 409)); yield; ev('LEFTMOUSE', 'PRESS', (1129, 409)); yield; ev('LEFTMOUSE', 'RELEASE', (1129, 409)); yield from wait(4)
    yield from wait(3)
    # ---- R-SC: pose scale is part of the solver's model (limbs scaled 1.6x, then hand, foot and spine drags): the solver's own skeleton must sit on the scaled limb, the limb keeps 1.6x its length, pins hold
    if all(k in S.idx for k in ("uarm_L", "farm_L", "thigh_L", "shin_L", "spine1", "hand_L", "foot_L", "foot_R", "hand_R")) and "upper_arm_fk.L" in arm.pose.bones if (arm := rig()) else False:
        import scale_sync as SS_
        def dots_vs_rig():
            Pd = np.asarray(C.R.to_world(C.drag.pose.P) if False else C.drag.joint_world(), float); Pr = np.asarray(C.R.to_world(C.R.joint_world()[0]), float); return float(np.linalg.norm(Pd - Pr, axis=1).max()) * 1e3
        def seg(a, b): return float(np.linalg.norm(J(a) - J(b)))
        for enabled in (False, True):   # the disabled pass first (what the tool did before), its lengths are put back to the rest ones afterwards
            SS_.ENABLED = enabled; reset(); yield from wait(3); C.dirty = True; C.mem = None
            l0 = (seg("uarm_L", "farm_L"), seg("thigh_L", "shin_L"))
            for cn in ("upper_arm_fk.L", "thigh_fk.L"): arm.pose.bones[cn].scale = (1.6, 1.6, 1.6)
            bpy.context.view_layer.update(); C.dirty = True; yield from wait(3)
            l1 = (seg("uarm_L", "farm_L"), seg("thigh_L", "shin_L")); info("R-SC (sync %s): limb lengths from the rig: upper arm %.3f -> %.3f (x%.2f), thigh %.3f -> %.3f (x%.2f)" % (enabled, l0[0], l1[0], l1[0] / l0[0], l0[1], l1[1], l1[1] / l0[1]))
            for jn, dl, pinj in (("hand_L", (0.0, 0.0, 0.25), "foot_R"), ("foot_L", (0.0, 0.0, 0.2), "hand_R"), ("spine1", (0.12, 0.0, 0.0), "foot_R")):
                C.toggle(pinj, "PIN_LOC"); pin0 = J(pinj); yield from drag_joint(jn, dl, hold=True)
                dd = dots_vs_rig() if C.drag is not None else -1.0; ev('LEFTMOUSE', 'RELEASE', at(J(jn))); yield from wait(4)
                l2 = (seg("uarm_L", "farm_L"), seg("thigh_L", "shin_L")); mem_dev = float(np.linalg.norm(np.asarray(C.R.to_world(C.mem[0].P), float) - np.asarray(C.R.to_world(C.R.joint_world()[0]), float), axis=1).max()) * 1e3 if C.mem is not None else -1.0
                r_ = (l2[0] / l1[0], l2[1] / l1[1]); pe = mm(J(pinj) - pin0)
                msg = "R-SC (sync %s) drag %s: solver skeleton vs bones during the drag %.1f mm, after %.1f mm; limb length kept: upper arm x%.3f thigh x%.3f of the scaled length; pin %s off by %.2f mm; hand moved %.0f mm; red line %s" % (enabled, jn, dd, mem_dev, r_[0], r_[1], pinj, pe, moved[0], [(short(u["joint"]), u["mm"]) for u in red_text()])
                if enabled: chk(msg, 0 <= dd < 2.0 and 0 <= mem_dev < 2.0 and abs(r_[0] - 1) < 0.01 and abs(r_[1] - 1) < 0.01 and pe < 1.0 and not red_text() and abs(l1[0] / l0[0] - 1.6) < 0.02)
                else: info(msg)
                C.toggle(None, "CLEAR_ALL"); l1 = l2
            for cn in ("upper_arm_fk.L", "thigh_fk.L"): arm.pose.bones[cn].scale = (1, 1, 1)
            bpy.context.view_layer.update()
            if not enabled: C.R.S.off = C.R.S.off0.copy(); C.R.S.rest_len = dict(C.R.S.rest_len0); C.R._v611_scaled = False; C.R.lengths_epoch = getattr(C.R, 'lengths_epoch', 0) + 1
        SS_.ENABLED = True; reset(); yield from wait(3)
    # ---- R-S2 (any rig): a plain drag is followed; on a control-rig duplicate the mute is recorded on the armature and the product's own restore / mute functions bring it back and forth
    import v611a_plain as VP_
    reset(); yield from wait(3); hips0 = next((x for x in names if x.lower().endswith("hips")), names[0]); h0_ = J(hips0)
    yield from drag_joint(hips0, (0.10, 0.0, 0.10)); chk("R-S2 a hips drag of 141 mm is followed on this rig: moved %.0f mm, red line %s" % (mm(J(hips0) - h0_), [(short(u["joint"]), u["mm"]) for u in red_text()]), not red_text() and mm(J(hips0) - h0_) > 85)   # a drag in the screen plane is shorter in 3D when the character is turned
    import json as json_
    rec = json_.loads(rig().get(VP_.PROP, "[]"))
    if rec:
        n_all = sum(1 for pb in rig().pose.bones for c in pb.constraints if c.mute)
        kinds = {rig().pose.bones[b].constraints[c].type for b, c in rec}; part = [c for pb in rig().pose.bones for c in pb.constraints if c.type in ('COPY_TRANSFORMS', 'COPY_ROTATION', 'CHILD_OF', 'ARMATURE') and c.mute and c.influence < 0.999]
        chk("R-S2 %d control-rig duplicates muted, recorded on the armature (%s); kinds %s; no partial-influence, Child Of or Armature constraint muted (partial muted: %d)" % (len(rec), VP_.PROP, sorted(kinds), len(part)), kinds <= {'COPY_TRANSFORMS', 'COPY_ROTATION'} and not part and n_all == len(rec))
        nr = VP_.restore_deform_constraints(rig()); left = sum(1 for pb in rig().pose.bones for c in pb.constraints if c.mute)
        chk("R-S2 restore_deform_constraints un-mutes exactly what was muted (%d of %d) and forgets it (property gone: %s, muted left %d)" % (nr, len(rec), VP_.PROP not in rig(), left), nr == len(rec) and VP_.PROP not in rig() and left == 0)
        nm_, msg_ = VP_.mute_deform_constraints(rig()); bpy.context.view_layer.update(); C.dirty = True; yield from wait(2)
        chk("R-S2 muting again gives the same count (%d) and a HUD message (%r)" % (nm_, msg_[:60]), nm_ == len(rec) and bool(msg_))
    else: info("no control-rig duplicates on this rig: nothing muted (rig is a plain skeleton or a Rigify rig)")
    isL = lambda x: ("Left" in x) or x.endswith("_L") or x.endswith(".L")
    fing = [x for x in names if isL(x) and any(k in x.lower() for k in ("middle", "index"))]
    info("%s: %d joints; left finger joints %s" % (tag, S.N, fing[:10]))
    arm = rig(); vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
    hips = next((x for x in names if x.lower().endswith("hips")), names[0])
    handn = next((x for x in names if isL(x) and (x.endswith("LeftHand") or x == "hand_L")), None)
    mid = [x for x in names if isL(x) and ("middle" in x.lower()) and "ik" not in x.lower()]
    mid = [x for x in mid if not x.endswith("tip") and ".tip" not in x and "_tip_" not in x] + [x for x in mid if x.endswith("tip") or ".tip" in x or "_tip_" in x]
    if handn is None or len(mid) < 3:
        info("no left hand with a middle finger chain: A1 checks skipped"); C.hover = None; then(PW); return
    tip = mid[-1]
    info("middle: %s tip %s" % (mid, tip))
    look(allP().mean(axis=0), 2.0 * H); yield from wait(4)
    # ---- run 1: no pins: drag the hand then the hips, remember the result
    def episode(pinned):
        res = {}
        reset(); yield from wait(3)
        if pinned:
            for jn in (mid[-2], tip):
                C.toggle(jn, "PIN_LOC")
            info("pins: %s" % sorted(C.pins))
            yield from drag_joint(handn, (0.0, 0.0, 0.15)); res["hand_drag_unf"] = red_text()
            yield from drag_joint(hips, (0.15, 0.0, 0.0)); res["body_drag_unf"] = red_text()
            C.toggle(None, "CLEAR_ALL"); info("pins cleared: %d" % len(C.pins))
            C.pins.clear(); C.save_pins()
        reset(); yield from wait(3)
        yield from drag_joint(hips, (0.10, 0.0, 0.10)); res["P1"] = allP(); res["unf1"] = red_text()
        yield from drag_joint(handn, (0.0, 0.0, 0.2)); res["P2"] = allP(); res["unf2"] = red_text()
        return res
    out = {}
    out["plain"] = yield from episode(False)
    out["pin"] = yield from episode(True)
    for k in ("plain", "pin"): info("%s unfollowed after drags: %s | %s" % (k, out[k]["unf1"], out[k]["unf2"]))
    chk("pin episode: nothing 'could not follow' in the pin drags: %s %s" % (out["pin"].get("hand_drag_unf"), out["pin"].get("body_drag_unf")), not out["pin"].get("hand_drag_unf") and not out["pin"].get("body_drag_unf"))
    chk("after unpinning, drags show no 'could not follow': %s %s" % (out["pin"]["unf1"], out["pin"]["unf2"]), not out["pin"]["unf1"] and not out["pin"]["unf2"])
    d1 = float(np.abs(out["pin"]["P1"] - out["plain"]["P1"]).max()) * 1e3; d2 = float(np.abs(out["pin"]["P2"] - out["plain"]["P2"]).max()) * 1e3
    chk("a drag after the pin episode equals the run without it: hips drag %.2f mm, hand drag %.2f mm" % (d1, d2), d1 < 1.0 and d2 < 1.0)
    # ---- A2 / R-S14: no joint for a leaf bone that owns no vertex as its dominant bone and whose total weight is negligible next to its parent's; real bones stay
    amx = {}; wsm = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH': continue
        gi = {g.index: g.name for g in ob.vertex_groups}
        for v in ob.data.vertices:
            bb = None; bw = 0.0
            for g in v.groups:
                if g.group in gi:
                    wsm[gi[g.group]] = wsm.get(gi[g.group], 0.0) + g.weight
                    if g.weight > bw: bw = g.weight; bb = gi[g.group]
            if bb: amx[bb] = amx.get(bb, 0) + 1
    leaves = [b for b in arm.data.bones if b.use_deform and not [c for c in b.children if c.use_deform] and b.parent is not None and "Head" not in b.name]
    deadleaf = [b.name for b in leaves if amx.get(b.name, 0) == 0 and wsm.get(b.name, 0.0) < 0.10 * wsm.get(b.parent.name, 0.0)]
    reall = [b.name for b in leaves if b.name not in deadleaf and b.length > 0.01 * H]
    bad = [d for d in deadleaf if d in S.idx or (d + ".tip") in S.idx]
    chk("no joint or tip for the %d dead leaf bones %s: %s" % (len(deadleaf), [d.split(":")[-1] for d in deadleaf][:6], bad), not bad)
    plain_rig = sum(1 for b in arm.data.bones if b.use_deform and b.name in S.idx) > 0.7 * sum(1 for b in arm.data.bones if b.use_deform)   # only a plain skeleton has a joint per deform bone
    badr = [] if not plain_rig else [d for d in reall if d not in S.idx and (d + ".tip") not in S.idx and not any(x.startswith(d) for x in names)]
    chk("the %d real leaf bones that own skin stay joints %s: missing %s" % (len(reall), [d.split(":")[-1] for d in reall][:6], badr), not badr)
    jbones_ = {str(j_.get("bone", "")) for j_ in C.R.map["joints"].values()} | {str(j_.get("read", "")) for j_ in C.R.map["joints"].values()}   # V611 (I5): a Rigify map names its joints f_middle_2_R, not by the bone: a joint also counts when its bone is the parent
    nodead = [d for d in deadleaf if arm.data.bones[d].parent.name not in S.idx and (arm.data.bones[d].parent.name + ".tip") not in S.idx and arm.data.bones[d].parent.name not in jbones_]
    if deadleaf: chk("the parent of every folded leaf is a joint (it carries the tip): unplaced %s" % nodead, not nodead)
    else: info("no dead leaf bones on this rig")
    chk("finger bones are solver joints with a tip: %d finger joints on this rig" % len(fing), len(fing) >= 4)
    # ---- A3: fingers are solver chains: a fingertip pulled past its reach pulls hand and forearm; a pinned fingertip stays while the arm is dragged
    ftip = tip
    fore = next((x for x in names if isL(x) and (x.endswith("LeftForeArm") or x == "farm_L")), None)
    if ftip and fore:
        reset(); yield from wait(3)
        hand0 = J(handn); fore0 = J(fore); tip0 = J(ftip)
        yield from drag_joint(ftip, (0.0, 0.0, 0.45))
        chk("fingertip pulled 450 mm: tip moved %.0f mm, hand %.0f mm, forearm %.0f mm (hand and forearm must follow)" % (mm(J(ftip) - tip0), mm(J(handn) - hand0), mm(J(fore) - fore0)), mm(J(handn) - hand0) > 20 and mm(J(fore) - fore0) > 5 and not red_text())
        reset(); yield from wait(3)
        C.toggle(ftip, "PIN_LOC"); tip0 = J(ftip); fore0 = J(fore)
        yield from drag_joint(fore, (0.0, 0.0, 0.12))
        chk("pinned fingertip stays while the forearm is dragged: tip off by %.2f mm, forearm moved %.0f mm" % (mm(J(ftip) - tip0), mm(J(fore) - fore0)), mm(J(ftip) - tip0) < 1.0 and mm(J(fore) - fore0) > 8)
        yield from drag_joint(hips, (0.15, 0.0, 0.0))
        chk("pinned fingertip stays while the hips are dragged: tip off by %.2f mm" % mm(J(ftip) - tip0), mm(J(ftip) - tip0) < 1.0)
        C.toggle(None, "CLEAR_ALL"); reset(); yield from wait(3)
    # ---- A3 switch: puppet_hands PUPPET leaves the finger skin to the solver, CONTROLS offers the finger controls of the direct grab (only on a rig that has such controls)
    FS = fg.FACEGRAB_OT_run.S; fcs = [i for i, nm in enumerate(FS["scan"].names) if re.search(r"(thumb|index|middle|ring|pinky)", nm, re.I)]
    if fcs and "f_middle_2_L" in S.idx:
        reset(); yield from wait(2); look(J("f_middle_2_L"), 0.35 * H); yield from wait(6)
        def skin_here(p):
            P = FS["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
        got = {}; mode_q = [None]
        import v611a_hands as VH0_
        wr0_ = VH0_.solver_finger_controls(C); ci0_ = next((i for i in fcs if "middle" in FS["scan"].names[i].lower() and FS["scan"].names[i] in wr0_), next((i for i in fcs if FS["scan"].names[i] in wr0_), fcs[0])); w0_ = FS["scan"].W[ci0_]; vv0_ = np.nonzero(w0_ > 0.6 * w0_.max())[0]   # V611 (I5): the probe point is the skin the finger control itself reaches (the point 60-nearest to the joint missed the realistic hands: no control there in either mode)
        P0_ = FS["ops"].world.read(); eye0_ = np.array(sp.region_3d.view_matrix.inverted().translation); mode_q[0] = at(P0_[vv0_[np.argmin(np.linalg.norm(P0_[vv0_] - eye0_, axis=1))]])
        for mode in ('PUPPET', 'CONTROLS'):
            wm.puppet_hands = mode; FS["ops"].v = None; q = skin_here(J("f_middle_2_L")) if mode_q[0] is None else mode_q[0]; ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(4)
            got[mode] = [FS["scan"].names[c] for c in FS["cands"] if c != fg.BODY]
        info("candidates over a finger: PUPPET %s | CONTROLS %s" % (got["PUPPET"][:4], got["CONTROLS"][:4]))
        import v611a_hands as VH_
        written = VH_.solver_finger_controls(C)
        chk("puppet_hands: PUPPET offers no control the solver writes (offered %s), CONTROLS offers them (%s); R-S8: a finger master / palm control is still offered in PUPPET (%s)" % (got["PUPPET"][:4], got["CONTROLS"][:4], [x for x in got["PUPPET"] if x not in written][:3]), not [x for x in got["PUPPET"] if x in written] and bool(got["CONTROLS"]))
        wm.puppet_hands = 'PUPPET'; C.hover = None; reset(); sp.region_3d.view_location = view0[0]; sp.region_3d.view_distance = view0[1]; yield from wait(5)
        ev('MOUSEMOVE', 'NOTHING', (r.x + 4, r.y + 4)); yield from wait(4); ev('MOUSEMOVE', 'NOTHING', (r.x + 8, r.y + 8)); yield from wait(4)   # the mouse leaves the body: the face grab's candidates over the finger (CONTROLS mode above) must not stay and take the next press on the hand
    # ---- A4: elastic body: the same small pull of a hand moves the far joints (spine) more when body_elastic is 1 than when it is 0; a pin holds either way
    spn = next((x for x in names if x.endswith("Spine2") or x.endswith("spine3")), None) or names[3]
    rhand = next((x for x in names if x.endswith("RightHand") or x == "hand_R"), None); rfoot = next((x for x in names if x.endswith("RightFoot") or x == "foot_R"), None); lfoot = next((x for x in names if x.endswith("LeftFoot") or x == "foot_L"), None)
    chk("props registered: puppet_hands %s, puppet_elastic %.2f (fingers %.2f), puppet_mirror %s" % (wm.puppet_hands, wm.puppet_elastic, wm.facegrab_elastic, wm.puppet_mirror), wm.puppet_hands == 'PUPPET' and abs(wm.puppet_elastic - 0.4) < 1e-6 and not hasattr(wm, "puppet_body_elastic") and abs(wm.facegrab_elastic - 0.4) < 1e-6 and wm.puppet_mirror is False)   # V611 (M16): one Elastic slider, default 0.4, drives both old values
    res = {}
    import solve_puppet as SP_
    for el in (0.0, 0.4, 1.0):
        wm.puppet_elastic = el; yield from wait(2); reset(); yield from wait(3)   # V611 (M16): the single slider
        chk("the single Elastic slider writes the finger follow value and the solver: %.2f -> fingers %.2f, solver %.2f" % (el, wm.facegrab_elastic, SP_.ELASTIC[0]), abs(wm.facegrab_elastic - el) < 1e-6)
        sl_ = wm.puppet_w5.soft_limits
        C.toggle(rfoot, "PIN_LOC"); C.toggle(rhand, "PIN_LOC"); pin0 = (J(rfoot), J(rhand)); sp0 = J(spn); h0 = J(handn)
        yield from drag_joint(handn, (0.0, 0.0, 0.18), steps=10)   # V611 (I2): the hand again (the press on the hand dot belongs to the body tool, see face_bridge.prefer_body)
        res[el] = dict(spine=mm(J(spn) - sp0), hand=mm(J(handn) - h0), foot=mm(J(rfoot) - pin0[0]), rhand=mm(J(rhand) - pin0[1]), env=os.environ.get("PUPPET_SOFT_LIMITS"), sl=sl_, solver_el=SP_.ELASTIC[0])
        C.toggle(None, "CLEAR_ALL")
    info("elastic 0: %s | 0.4: %s | 1: %s" % (res[0.0], res[0.4], res[1.0]))
    chk("elastic 1 moves the far joint (spine) more than elastic 0: %.1f mm against %.1f mm" % (res[1.0]["spine"], res[0.0]["spine"]), res[1.0]["spine"] > res[0.0]["spine"] + 0.3)
    for el in (0.0, 0.4, 1.0):
        chk("R-S3 pins hold at Elastic %.1f: foot %.3f mm, pinned hand %.3f mm (limit 1.0; the dragged limb moved %.0f mm)" % (el, res[el]["foot"], res[el]["rhand"], res[el]["hand"]), max(res[el]["foot"], res[el]["rhand"]) < 1.0 and res[el]["hand"] > 50)
    ph_ = SP_.PIN_HARD; SP_.PIN_HARD = 1.0; base_ = {}   # info only: the same drag WITHOUT the pin hardening (what the pins did before R-S3), to show what the fix is worth
    for el in (0.4, 1.0):
        wm.puppet_elastic = el; yield from wait(2); reset(); yield from wait(3)
        C.toggle(rfoot, "PIN_LOC"); C.toggle(rhand, "PIN_LOC"); pin0 = (J(rfoot), J(rhand)); yield from drag_joint(handn, (0.0, 0.0, 0.18), steps=10)   # V611 (I2): the hand again (the press on the hand dot belongs to the body tool, see face_bridge.prefer_body)
        base_[el] = (round(mm(J(rfoot) - pin0[0]), 3), round(mm(J(rhand) - pin0[1]), 3)); C.toggle(None, "CLEAR_ALL")
    SP_.PIN_HARD = ph_; info("pin error (foot, hand) mm WITHOUT the pin hardening: Elastic 0.4 %s, Elastic 1.0 %s" % (base_[0.4], base_[1.0]))
    chk("R-S4 Elastic does not touch the soft limit strength: the strength the solver got is the slider (%.3f) at every Elastic value: %s" % (res[0.0]["sl"], [res[e]["env"] for e in (0.0, 0.4, 1.0)]), all(abs(float(res[e]["env"]) - res[e]["sl"]) < 1e-3 for e in res))
    chk("R-S5 the solver value follows the slider at each solve (read back after the drag): %s" % [res[e]["solver_el"] for e in res], all(abs(res[e]["solver_el"] - e) < 1e-6 for e in res))
    wm.puppet_elastic = 0.4; yield from wait(2)
    hipsb = next((b for b in rig().pose.bones if b.name.lower().endswith("hips") or b.name == "torso" or b.name == "hips"), None)
    def lat_hips_rest():
        lt = next((x for x in names if isL(x) and re.search(r"(upleg|thigh)", x, re.I) and "tip" not in x), None); rt = next((x for x in names if (not isL(x)) and re.search(r"(upleg|thigh)", x, re.I) and "tip" not in x and re.search(r"(Right|_R$|\.R$)", x)), None)
        v = J(lt) - J(rt); return v / np.linalg.norm(v)
    reset(); yield from wait(3); lat_rest = lat_hips_rest(); hips_rest3 = np.array(hipsb.matrix)[:3, :3].copy() if hipsb else None
    def lat_geo():
        """the character's lateral axis now, computed from the HIPS BONE's world matrix: the rest lateral axis (thigh to thigh, measured at rest) carried by the turn of the hips bone since rest"""
        if hipsb is None: return lat_hips_rest()
        Wm = np.array(rig().matrix_world)[:3, :3]; Wm = Wm / np.linalg.norm(Wm, axis=0); d = np.array(hipsb.matrix)[:3, :3] @ hips_rest3.T; v = Wm @ d @ Wm.T @ lat_rest; return v / np.linalg.norm(v)
    def lat_geo_legs():
        lt = next((x for x in names if isL(x) and re.search(r"(upleg|thigh)", x, re.I) and "tip" not in x), None)
        rt = next((x for x in names if (not isL(x)) and re.search(r"(upleg|thigh)", x, re.I) and "tip" not in x and re.search(r"(Right|_R$|\.R$)", x)), None)
        v = J(lt) - J(rt); return v / np.linalg.norm(v)
    # ---- A5: mirror: dragging the left hand also drives the right hand to the mirrored place
    rfore = next((x for x in names if x.endswith("RightForeArm") or x == "farm_R"), None)
    if rhand and rfore and fore:
        wm.puppet_mirror = True; reset(); yield from wait(3)
        if fore:
            mp_ = (J(fore) + J(handn)) * 0.5; look(mp_ * np.array([0, 1, 1]) + np.array([0, 0, 0]) * 0 + (allP().mean(axis=0) * np.array([1, 0, 0])), 1.6 * H); yield from wait(6)
            q_ = at(mp_); ev('MOUSEMOVE', 'NOTHING', (q_[0] + 3, q_[1])); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', q_); yield from wait(12); shot("mirror_hover")
            info("mirror hover: section of %s (the partner section is tinted too, see the screenshot)" % (C.hover or (S.names[C.hover_sec] if C.hover_sec is not None else None)))
            sp.region_3d.view_location = view0[0]; sp.region_3d.view_distance = view0[1]; yield from wait(4)
        import v611a_mirror as MIRX_
        try:
            p_ = C.get_pose()[0]; hr_ = C.R.S.idx[C.R.map["roles"]["hips"]]; info("mirror plane: R.lat %s, lateral_now %s, thigh-to-thigh %s, hips W@Q^T %s" % (np.round(C.R.lat, 3), np.round(MIRX_.lateral_now(C, p_), 3), np.round(lat_geo(), 3), np.round(np.asarray(p_.W[hr_]) @ np.asarray(C.R.S.Q[hr_]).T, 2).tolist()))
        except Exception as e_: info("mirror plane debug failed: %r" % (e_,))
        lh0 = J(handn); rh0 = J(rhand); lat = lat_geo()   # V611 (R-test): the mirror plane is computed here from the two thigh joints (where the rig is now), not from R.lat the code uses
        yield from drag_joint(handn, (0.0, 0.0, 0.18)); dl = J(handn) - lh0; dr = J(rhand) - rh0; want = dl - 2 * lat * float(dl @ lat)
        chk("R-S9 mirror: left hand moved %.0f mm, right hand moved %.0f mm, error against the mirrored move (plane from the thigh joints, lateral %s) %.1f mm" % (mm(dl), mm(dr), np.round(lat, 2), mm(dr - want)), mm(dl) > 100 and mm(dr - want) < 8.0)
        wm.puppet_mirror = False; reset(); yield from wait(3); rh1 = J(rhand)
        yield from drag_joint(handn, (0.0, 0.0, 0.18)); chk("mirror off: the right hand moves much less than the left (%.1f mm against %.0f mm)" % (mm(J(rhand) - rh1), mm(J(handn) - lh0)), mm(J(rhand) - rh1) < 0.3 * mm(J(handn) - lh0))
    # ---- A1 recovery: a drag the rig cannot follow must not spoil the next drag. A constraint made by this test (and removed by it) locks Spine1, so the rig cannot follow; no product constraint is touched
    spb = next((pb for pb in arm.pose.bones if pb.name.endswith("Spine1")), None)   # the Mixamo rigs only (as before)
    if spb is not None and not os.environ.get('V611A_SKIP_RECOVER'):
        reset(); yield from wait(3)
        lc = spb.constraints.new('LIMIT_ROTATION'); lc.use_limit_x = lc.use_limit_y = lc.use_limit_z = True; lc.owner_space = 'LOCAL'
        lc2 = spb.constraints.new('LIMIT_LOCATION'); lc2.use_min_x = lc2.use_max_x = lc2.use_min_y = lc2.use_max_y = lc2.use_min_z = lc2.use_max_z = True; lc2.owner_space = 'LOCAL'
        bpy.context.view_layer.update(); yield from wait(2)
        yield from drag_joint(hips, (0.10, 0.0, 0.10)); fail = red_text(); info("with a locking constraint on %s the rig cannot follow: %s resync flag %s" % (spb.name, [(short(u["joint"]), u["mm"]) for u in fail], getattr(C, "resync", None)))
        spb.constraints.remove(lc); spb.constraints.remove(lc2)
        bpy.context.view_layer.update(); yield from wait(2)
        C.toggle(mid[-2], "PIN_LOC"); C.toggle(mid[-2], "PIN_LOC")     # a pin on / off between the two drags
        hp0 = J(hips); yield from drag_joint(hips, (0.0, 0.0, 0.10)); hp1 = J(hips)
        chk("after a failed drag the next drag is followed (no red line: %s) and the hips travel %.0f mm of the 100 asked" % (red_text(), mm(hp1 - hp0)), not red_text() and abs(mm(hp1 - hp0) - 100) < 12)
    # (diagnostic) the same drag before / after the curl block: a bone edit made outside the tool must not stop the next drag
    reset(); yield from wait(3); h0_ = J(hips); yield from drag_joint(hips, (0.10, 0.0, 0.0)); info("before the curl checks a hips drag moves %.0f mm" % mm(J(hips) - h0_)); reset(); yield from wait(3)
    # ---- R-S6 / R-S7 curl check, independent of the code's own palm normal: curl the finger joints by the larger end of their solver range (the "curl" end) with the rig's bones, then measure bone positions: the fingertips must end on the palm side
    # (palm side from the thumb: n = f x t for a left hand, -(f x t) for a right hand, f = along the fingers, t = towards the thumb; a recipe different from the code's, which uses the knuckle row) and nearer to the palm centre; the other end of the range (hyperextension) must move them to the back.
    def hand_bones(side):
        B_ = arm.data.bones
        if "DEF-f_index.01.L" in B_:
            ctl = lambda f, i: ("thumb.%02d.%s" % (i, side)) if f == "Thumb" else ("f_%s.%02d.%s" % (f.lower(), i, side)); jk = lambda f, i: ("thumb_%d_%s" % (i, side)) if f == "Thumb" else ("f_%s_%d_%s" % (f.lower(), i, side)); dfm = lambda f, i: "DEF-" + ctl(f, i)
            hand = "DEF-hand." + side
        else:
            pre = next((b.name[:-len("LeftHandIndex1")] for b in B_ if b.name.endswith("LeftHandIndex1")), None)
            if pre is None: return None
            w = "Left" if side == "L" else "Right"; ctl = lambda f, i: "%s%sHand%s%d" % (pre, w, f, i); jk = ctl; dfm = ctl; hand = "%s%sHand" % (pre, w)
        return dict(ctl=ctl, jk=jk, dfm=dfm, hand=hand)
    def bone_world(name, tail=False):
        b = arm.pose.bones[name]; return np.array(arm.matrix_world @ (b.tail if tail else b.head))   # the POSED bone (the rest bone does not move)
    touched = {}
    def undo_rot():
        for cn_, (m_, q_, e_) in touched.items():
            pb_ = arm.pose.bones[cn_]; pb_.rotation_mode = m_; pb_.rotation_quaternion = q_; pb_.rotation_euler = e_
        touched.clear(); bpy.context.view_layer.update(); C.mem = None; C.dirty = True
    def rot_ctl(cname, ax_w, ang):
        pbn = arm.pose.bones[cname]; touched.setdefault(cname, (pbn.rotation_mode, pbn.rotation_quaternion.copy(), pbn.rotation_euler.copy())); M3 = pbn.bone.matrix_local.to_3x3(); Wm = arm.matrix_world.to_3x3()
        la = (M3.inverted() @ Wm.inverted() @ __import__("mathutils").Vector(ax_w)).normalized(); pbn.rotation_mode = 'QUATERNION'; pbn.rotation_quaternion = __import__("mathutils").Quaternion(la, ang)
    def curl_run(side, which, only_first=False):
        """which 'curl' or 'hyper': rotate every finger joint by that end of its solver range; returns tips (dict finger -> world pos), after the pose is read back"""
        hb = hand_bones(side); JJ = C.R.map["joints"]; out = {}
        for F in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for i in (1, 2, 3):
                if only_first and i > 1: continue
                if F == "Thumb" and i == 1: continue
                j = JJ.get(hb["jk"](F, i))
                if not j or j.get("kind") != "hinge" or not isinstance(j["hinge"].get("axis"), list): continue
                lo, hi = j["hinge"]["range_rad"]; big = hi if abs(hi) >= abs(lo) else lo; small = lo if big is hi else hi
                rot_ctl(hb["ctl"](F, i), j["hinge"]["axis"], big if which == "curl" else small)
        bpy.context.view_layer.update()
        for F in ("Index", "Middle", "Ring", "Pinky", "Thumb"): out[F] = bone_world(hb["dfm"](F, 3), tail=True)
        return out
    for side in ("L", "R"):
        hb = hand_bones(side)
        if hb is None or not all(hb["ctl"](F, 1) in arm.data.bones for F in ("Index", "Middle", "Pinky", "Thumb")) or hb["jk"]("Index", 2) not in C.R.map["joints"]: info("no finger chain to curl on side %s" % side); continue
        reset(); yield from wait(2); bpy.context.view_layer.update()
        kn = np.array([bone_world(hb["ctl"](F, 1)) for F in ("Index", "Middle", "Ring", "Pinky") if hb["ctl"](F, 1) in arm.data.bones]); hnd = bone_world(hb["hand"]); centre = np.mean(np.vstack([kn, hnd]), axis=0)
        f_ = kn.mean(axis=0) - hnd; f_ /= np.linalg.norm(f_); t_ = bone_world(hb["ctl"]("Thumb", 1)) - kn.mean(axis=0); t_ = t_ - (t_ @ f_) * f_; t_ /= np.linalg.norm(t_)
        n_t = np.cross(f_, t_) * (1.0 if side == "L" else -1.0)
        rest = {F: bone_world(hb["dfm"](F, 3), tail=True) for F in ("Index", "Middle", "Ring", "Pinky", "Thumb")}; L_ = {F: float(np.linalg.norm(rest[F] - bone_world(hb["ctl"](F, 1)))) for F in rest}
        res_ = {}
        for tag_, which, first in (("knuckle curl", "curl", True), ("knuckle hyper", "hyper", True), ("all curl", "curl", False)):
            reset(); yield from wait(2)
            tips = curl_run(side, which, only_first=first); res_[tag_] = tips; undo_rot(); reset(); yield from wait(2)
        fing = ("Index", "Middle", "Ring", "Pinky")
        side_mv = np.mean([float((res_["knuckle curl"][F] - rest[F]) @ n_t) / L_[F] for F in fing]); back_mv = np.mean([float((res_["knuckle hyper"][F] - rest[F]) @ n_t) / L_[F] for F in fing])
        d_rest = np.mean([np.linalg.norm(rest[F] - centre) for F in fing]); d_all = np.mean([np.linalg.norm(res_["all curl"][F] - centre) for F in fing]); d_th = np.linalg.norm(res_["all curl"]["Thumb"] - centre) / max(np.linalg.norm(rest["Thumb"] - centre), 1e-9)
        chk("R-S6 side %s: curling the knuckles moves the fingertips to the palm side (%.2f finger lengths along the thumb-derived palm normal), the hyperextension end to the back (%.2f)" % (side, side_mv, back_mv), side_mv > 0.15 and back_mv < -0.05)
        chk("R-S6 side %s: all finger joints curled: fingertips %.0f mm from the palm centre against %.0f mm at rest" % (side, d_all * 1e3, d_rest * 1e3), d_all < 0.7 * d_rest)
        thj = C.R.map["joints"].get(hb["jk"]("Thumb", 1), {}); th2 = C.R.map["joints"].get(hb["jk"]("Thumb", 2), {})
        chk("R-S7 side %s: thumb: first bone %s (box %s), next bone %s; curled thumb tip is %.2f of its rest distance from the palm centre" % (side, thj.get("kind"), thj.get("box_rad", [None])[-1] if thj.get("box_rad") else None, th2.get("kind"), d_th), thj.get("kind") == "ball" and bool(thj.get("box_rad")) and th2.get("kind") == "hinge" and d_th < 0.95)
        reset(); yield from wait(2)
    h0_ = J(hips); yield from drag_joint(hips, (0.10, 0.0, 0.0)); info("AFTER the curl checks a hips drag moves %.0f mm (drag %s, hover %s, FS ready %s stale %s)" % (mm(J(hips) - h0_), C.drag, C.hover, fg.FACEGRAB_OT_run.S.get("ready"), fg.FACEGRAB_OT_run.S.get("stale")))
    C.hover = None; C.hover_sec = None; C.toggle(None, 'CLEAR_ALL'); reset(); sp.region_3d.view_location = view0[0]; sp.region_3d.view_distance = view0[1]; yield from wait(4)   # leave the window as the v6.10 checks expect it
    jbn = C.R.map["joints"]["mixamorig:Spine"]["bone"] if "mixamorig:Spine" in S.idx else None
    if jbn:
        pbs = rig().pose.bones[jbn]; pm = np.array(rig().matrix_world @ ((pbs.matrix.translation + pbs.tail) * 0.5)); q = at(pm); look(pm, 1.2 * H); yield from wait(3); q = at(pm)
        hit = C.skin_hit(r, sp.region_3d, q[0] - r.x, q[1] - r.y); info("final state: skin hit at the middle of the Spine bone is joint %s; pose changed bones %s; live lengths %s" % (S.names[hit["joint"]] if hit else None, [b.name for b in rig().pose.bones if np.abs(np.array(b.location)).max() > 1e-6 or abs(b.rotation_quaternion[0] - 1) > 1e-6][:5], getattr(C.R, "live_lengths", None)))
    then(PW)


def start(PW, then):
    import v611i_test   # V611 (I): the integration checks run after these (V611I_ONLY=1: they run alone)
    if os.environ.get("V611I_ONLY") == "1": v611i_test.start(PW, then); return
    it = _plan(PW, then if os.environ.get("V611A_ONLY") == "1" else (lambda PW_: v611i_test.start(PW_, then))); st = dict(done=False)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL A: plan error", repr(e), flush=True)
            try: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.5)
