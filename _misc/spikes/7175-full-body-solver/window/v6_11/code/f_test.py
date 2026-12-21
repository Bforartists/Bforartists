"""f_test.py - V611 (F) final-slice window checks, chained after bend_test (env F_ONLY=1 runs only this part, F_ONLY=2 bend_test + this part; both quit at the end).
Simulated mouse and keys in the real window, one generator, every `yield` is one timer tick. Prints `MT| F ok` / `MT| F FAIL`, pictures in MARRY_TEST as <tag>_F_*.png.
Parts:
  F4  Bend hover: a bendy chain under the pointer must give a label and the orange / blue highlight at start / middle / end / elbow, with the mode on BEND and in the default Puppet hands mode,
      also where a solver joint dot is within the pick radius (the I2 rule `prefer_body` must never take that away from Bend); and a Ctrl + right button press there starts a bend (mode MOVE).
  F5  Undo: Ctrl+Z of a Bend drag is ONE step and brings the skin back; two Ctrl+Z in a row (a Bend drag, and a plain Move drag) walk back to a state saved with the user's Subdivision on: the tool
      must have its Simplify / subdivision settings again, read the same number of points and keep running.
Also exports the helpers the OLD bend checks of marry_test / look_test / c_input_test use to measure CHAINS (not one bone): snap, changed, own_bones, chain_at, skin_pick, chain_of_bone."""
import bpy, os, math
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg, bend2

# ------------------------------------------------------------------ helpers shared with the older window checks
def snap(rig):
    """{bone: values} of everything Bend can write: location, rotations, scale, the four curve properties."""
    return {b.name: np.array(list(b.location) + list(b.rotation_quaternion) + list(b.rotation_euler) + list(b.scale) + [getattr(b, p) for p in bend2.BB]) for b in rig.pose.bones}

def changed(a, b, eps=1e-6):
    """Names of the bones whose values differ between two snapshots."""
    return sorted(k for k in b if k in a and np.abs(b[k] - a[k]).max() > eps)

def chain_of_bone(rig, bone):
    """The bend2.Chain that holds `bone` (None when the bone is not a bendy deform bone)."""
    return next((c for c in bend2.chains_of(rig) if bone in c.bones), None)

def own_bones(rig, chains):
    """What a Bend of these chains may write: their bones and the tweak / handle controls of their nodes."""
    out = set()
    for c in chains:
        out |= set(c.bones)
        for i in range(c.m + 1):
            for f in (bend2._tweak_of, bend2._handle_of):
                x = f(rig, c, i)
                if x: out.add(x)
    return out

def chain_at(rig, ch, f):
    """World point at the place f (0..1) of the whole chain."""
    P_, L_ = bend2._polyline(rig, ch); s = f * L_[-1]; i = min(int(np.searchsorted(L_, s, side="right")) - 1, ch.m - 1); t = (s - L_[i]) / max(L_[i + 1] - L_[i], 1e-9)
    return P_[i] * (1 - t) + P_[i + 1] * t

def skin_pick(S, sp, p):
    """Shown skin point (index) of the camera-facing side nearest to the world point p (the front of the limb at that place): the place the mouse can really hit."""
    P = S["ops"].world.read(); eye = np.array(sp.region_3d.view_matrix.inverted().translation); dv = p - eye; dp = float(np.linalg.norm(dv)); dv = dv / dp
    c = np.argsort(np.linalg.norm(P - p, axis=1))[:400]; q = P[c] - eye; dep = q @ dv; ok = dep <= dp + 0.01
    if not ok.any(): ok[:] = True
    d3 = np.linalg.norm(P[c] - p, axis=1); return int(c[np.argmin(np.where(ok, d3, 1e9))])

def make_aim(S, win, a, r, sp, rig):
    """(ray, aim) for a window check: ray(p) = what the mouse ray hits at screen point p (object name, in the tool's world, shown point or None);
    aim(chain, f, part) = a screen position near place f of the chain that the mouse can hit and whose bend target is `part`. Used by the older checks too (marry_test, look_test, c_input_test), they aimed at ONE bone before."""
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ray(p):
        """What the mouse ray hits at screen point p (diagnostic): (object name, in the tool's world, shown point or None)."""
        from mathutils import Vector
        with bpy.context.temp_override(window=win, area=a, region=r):
            o, d = fg.region_ray(bpy.context, (p[0] - r.x, p[1] - r.y)); ok, loc, nrm, idx, ob, mat = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector(o), Vector(d))
            return (ob.name if ok and ob else None, bool(ok and ob and ob.name in S["ops"].world.names), S["ops"].pick_vertex(bpy.context, (p[0] - r.x, p[1] - r.y)))
    def aim(c, f, part, k=40):
        """Screen position of a skin point near place f of chain c that the MOUSE can hit (ray cast ok, point in the tool's world) and whose bend target is `part` of that chain (of its link for an elbow).
        Returns (pos, found part, tried). The search runs over every camera-facing skin point of the chain (window of its place u), nearest to the wanted point first; when the mesh has no such point (a low-poly arm has few rings) the found part is None and the caller says so."""
        P = S["ops"].world.read(); p = chain_at(rig(), c, f); eye = np.array(sp.region_3d.view_matrix.inverted().translation); dv = p - eye; dp = float(np.linalg.norm(dv)); dv = dv / dp
        cw = bend2._chain_weight(S["ops"], c.bones); cand = np.where(cw > 0.3)[0]
        if not len(cand): return at(P[int(np.argmin(np.linalg.norm(P - p, axis=1)))]), None, 0
        u = bend2.chain_pos(rig(), c, P[cand]); lo, hi = {"start": (0.0, 0.31), "middle": (0.37, 0.63), "end": (0.69, 1.0), "elbow": (0.8, 1.0)}[part]
        sel = (u >= lo) & (u <= hi) & (((P[cand] - eye) @ dv) <= dp + 0.01)
        if not sel.any(): sel = (P[cand] - eye) @ dv <= dp + 0.01
        if not sel.any(): sel[:] = True
        idx = cand[sel]; order = [int(i) for i in idx[np.argsort(np.linalg.norm(P[idx] - p, axis=1))[:k]]]; first = None
        for n_, v in enumerate(order):
            pos = at(P[v]); hit = ray(pos)
            if hit[2] is None: continue
            bt = bend2.bend_target(S["ops"], hit[2]); got = getattr(bt, "part", None)
            if first is None: first = (pos, got)
            if got == part and bt is not None and (c.idx == bt.chain_idx or (bt.link is not None and bt.link.idx == c.idx)): return pos, got, n_ + 1
        return (first[0] if first else at(P[order[0]])), (first[1] if first else None), len(order)
    return ray, aim

# ------------------------------------------------------------------ the checks
def _gen_g(PW, n):
    """G2: another toolbar tool ends the Puppet tool cleanly (settings, muted constraints, icons, overlay), choosing it again starts it again, a hips drag works."""
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; tag = os.environ.get("MARRY_TAG", "rig")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT| F", "ok  " if ok else "FAIL", t, flush=True)
    def info(t): print("MT| F info", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def mv(p, **m): ev('MOUSEMOVE', 'NOTHING', p, **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def w(k=2):
        for _ in range(k): yield
    scn = lambda: bpy.data.scenes.get(fg.BRIDGE["keep"]["scene"]) or bpy.context.scene
    def tool_state(): return (bool(scn().render.use_simplify), int(scn().render.simplify_subdivision), bool(bpy.context.preferences.system.use_gpu_subdivision))
    ops = S["ops"]; H = float(np.ptp(ops.P[:, 2]))
    # ---------------------------------------------------------------- G2 switching the toolbar tool ends the Puppet tool cleanly, choosing it again starts it again
    import v611a_plain, look as LK
    wm.facegrab_mode = 'MOVE'; look(ops.P.mean(axis=0), 2.2 * H); yield from w(4)
    keep = dict(fg.BRIDGE["keep"]); arm_ = lambda: bpy.data.objects[C.R.map["armature"]]; nmute = lambda: sum(1 for pb in arm_().pose.bones for c in pb.constraints if c.mute); nrec = lambda: len(__import__("json").loads(arm_().get(v611a_plain.PROP, "[]")))   # V611 (R2-S8): nmute counts the constraints that are really muted (it counted the entries of the record, 0 as soon as the record was deleted: the check could not see a mute left behind); nrec = the tool's own mutes
    def tool(idn):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name=idn)
    m0 = nmute(); mbase = m0 - nrec(); st0 = tool_state(); info("%s tool on: Simplify/subdivision/GPU-sub-off %s, %d control-rig constraints muted, user had %s" % (tag, st0, m0, (keep["simplify"], keep["sub"], not keep["gpu_sub"])))
    tool("builtin.select_box"); k_ = 0
    while S.get("running") and k_ < 100: yield from w(1); k_ += 1
    st1 = tool_state(); imgs = [i.name for i in bpy.data.images if i.name.endswith(".png")]
    chk("%s another tool ends the Puppet tool (running %s after %d ticks): Simplify %s / subdivision %s / GPU subdivision %s as the user had (%s %s %s), %d constraints muted (was %d), icon images %s, draw handlers removed %s" % (tag, S.get("running"), k_, st1[0], st1[1], not st1[2], keep["simplify"], keep["sub"], not keep["gpu_sub"], nmute(), m0, imgs, S["ov"].h is None and S["ov"].h2 is None),
        not S.get("running") and st1 == (keep["simplify"], keep["sub"], keep["gpu_sub"]) and nmute() == mbase and not imgs and S["ov"].h is None and S["ov"].h2 is None)
    mv((r.x + 300, r.y + 300)); yield from w(3); mv((r.x + 320, r.y + 310)); yield from w(3)
    chk("%s with another tool nothing is offered or lit (candidates %d)" % (tag, len(S.get("cands") or [])), not S.get("cands"))
    tool("puppet.tool"); k_ = 0
    while not (S.get("running") and S.get("ready")) and k_ < 1500: yield from w(1); k_ += 1
    chk("%s choosing the Puppet tool again starts it (running %s, ready %s after %d ticks), settings are the tool's again %s, %d constraints muted (was %d before)" % (tag, S.get("running"), S.get("ready"), k_, tool_state(), nmute(), m0), bool(S.get("running") and S.get("ready")) and tool_state() == st0 and nmute() == m0)
    ops = S["ops"]; wm.facegrab_mode = 'MOVE'; look(ops.P.mean(axis=0), 2.2 * H); yield from w(4)
    jn0 = C.R.S.names[0]; Jp = lambda: C.joint_positions()[C.R.S.idx[jn0]].copy(); h0 = at(Jp()); j0 = Jp()
    mv((h0[0] + 2, h0[1])); yield from w(2); mv(h0); yield from w(3); ev('LEFTMOUSE', 'PRESS', h0); yield from w(2)
    for q in range(1, 7): mv((h0[0] + 8 * q, h0[1])); yield from w(1)
    ev('LEFTMOUSE', 'RELEASE', (h0[0] + 48, h0[1])); yield from w(4)
    chk("%s after the restart a drag of the %s joint works: it moved %.0f mm" % (tag, jn0, float(np.linalg.norm(Jp() - j0)) * 1e3), float(np.linalg.norm(Jp() - j0)) > 0.005)
    ev('Z', 'PRESS', h0, ctrl=True); yield from w(6)

def _gen_h(PW, n):
    """G3: face skin versus the head. Full Body: a press on face skin drags the whole HEAD (body solver), the hover shows the head, no face control is taken. Automatic level (any level below Full Body): face skin goes to its face control, also right next to the head joint dot; only a pointer ON the dot takes the head joint."""
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; tag = os.environ.get("MARRY_TAG", "rig"); rname = S["rig"]
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT| F", "ok  " if ok else "FAIL", t, flush=True)
    def info(t): print("MT| F info", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def mv(p, **m): ev('MOUSEMOVE', 'NOTHING', p, **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def shot(nm):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "%s_F_%s.png" % (tag, nm)))
    def w(k=2):
        for _ in range(k): yield
    ops = S["ops"]; names = S["scan"].names; H = float(np.ptp(ops.P[:, 2])); rig = lambda: bpy.data.objects[rname]
    if "head" not in C.R.S.idx or not any("jaw" in x.lower() for x in names): n["skip"] += 1; info("%s G3 skipped: no head joint or no face controls on this rig" % tag); return
    hp = lambda: C.joint_positions()[C.R.S.idx["head"]].copy(); face = [i for i, x in enumerate(names) if not __import__("hand_bend").FINGER.search(x)]
    wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False; wm.puppet_hands = 'PUPPET'; S["level"] = None; look(hp(), 0.45 * H); yield from w(5)
    P = ops.world.read(); eye = np.array(sp.region_3d.view_matrix.inverted().translation); d0 = at(hp()); sc_ = max(0.8, bpy.context.preferences.system.ui_scale)
    # a face skin point 14..30 px from the head dot (outside the 9 px of the dot itself), camera-facing and hit by the mouse ray
    ray, aim = make_aim(S, win, a, r, sp, rig); best = None
    order = np.argsort(np.linalg.norm(P - hp(), axis=1))[:900]
    for v in order:
        pos = at(P[v]); dd = math.hypot(pos[0] - d0[0], pos[1] - d0[1])
        if not (14 * sc_ <= dd <= 32 * sc_) or ray(pos)[2] is None: continue
        c_ = fg.candidates_at(S["scan"], int(ray(pos)[2]))
        if any(x in face for x in c_): best = (pos, dd, [names[x] for x in c_ if x in face][:2]); break
    if best is None: chk("%s G3 a face skin point 14-32 px from the head dot exists in this view (this rig has a head joint and face controls, so a missing point is a failure, not a skip)" % tag, False); return   # V611 (R2-S8): was an info skip on a rig that was just shown to have face controls
    pos, dd, fc = best; info("%s G3: face skin point %.0f px from the head dot, face controls there %s" % (tag, dd, fc))
    def drag_at(p, dx):
        mv((p[0] + 2, p[1])); yield from w(2); mv(p); yield from w(3)
        ev('LEFTMOUSE', 'PRESS', p); yield from w(2)
        for q in range(1, 7): mv((p[0] + dx * q // 6, p[1])); yield from w(1)
        ev('LEFTMOUSE', 'RELEASE', (p[0] + dx, p[1])); yield from w(4); mv((p[0] + dx, p[1])); yield from w(3)
    def run_case(tagc):
        s0 = snap(rig()); h0 = hp(); yield from drag_at(pos, 40); ch = changed(s0, snap(rig())); moved = float(np.linalg.norm(hp() - h0)) * 1e3
        fcs = [b for b in ch if b in set(names)]   # a face control among the changed bones
        return ch, moved, fcs
    # ---- lower level (automatic): the face control takes it, hover and press agree
    mv(pos); yield from w(3); cands = list(S["cands"]); on_body = bool(cands) and cands[S.get("ci_pos", 0)] == fg.BODY
    hov_ = "%s" % (names[S["choice"]] if S.get("choice") is not None and not on_body else "BODY")
    ch, moved, fcs = yield from run_case("auto"); shot("head_vs_face_auto")
    chk("%s G3 automatic level, face skin %.0f px from the head dot: the hover offers %s, the press moves a face control %s and the head joint %.1f mm (< 6)" % (tag, dd, hov_, fcs[:3], moved), not on_body and bool(fcs) and moved < 6.0)
    ev('Z', 'PRESS', pos, ctrl=True); yield from w(6)
    # ---- directly ON the dot: the head joint
    mv((d0[0] + 2, d0[1])); yield from w(2); mv(d0); yield from w(3); on_dot = (S.get("cands") and S["cands"][S.get("ci_pos", 0)] == fg.BODY) or C.hover is not None
    chk("%s G3 pointer ON the head dot: the body tool has it (candidate BODY %s, joint hover %s)" % (tag, bool(S.get("cands")) and S["cands"][S.get("ci_pos", 0)] == fg.BODY, C.hover), bool(on_dot))
    # ---- Full Body: the head, whole
    wm.facegrab_body = True; yield from w(3); mv((pos[0] + 2, pos[1])); yield from w(2); mv(pos); yield from w(4)
    orphan = S.get("orphan"); lit = len(S["ov"].layers) > 0; shot("head_vs_face_fullbody")
    ch, moved, fcs = yield from run_case("full")
    chk("%s G3 Full Body, same face skin: the hover shows the head (patch %s, lit %s), the press drags the HEAD %.1f mm (> 8) and takes no face control (%s)" % (tag, orphan, lit, moved, fcs[:3]), orphan == "head" and lit and moved > 8.0 and not fcs)
    ev('Z', 'PRESS', pos, ctrl=True); yield from w(6); wm.facegrab_body = False; yield from w(3)
    # ---- V611 (R2-B2): Full Body, a press on lower-lip and chin skin FAR from the head dot must drag the HEAD joint (C.drag.jd), not the neck or a collarbone. The v6.11 check above aimed 14-32 px from the dot, where the head is the nearest dot anyway, and only asked that the head moved (a neck drag moves it too).
    import re as _re
    wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False; wm.puppet_hands = 'PUPPET'; S["level"] = None
    out_aims = {}
    Mw = np.array(rig().matrix_world); pbs = rig().pose.bones
    marks = {"lip": [n_ for n_ in ("lip.B", "lip.B.L", "lip.B.R") if n_ in pbs][:1], "chin": [n_ for n_ in ("lip.B", "lip.B.L", "lip.B.R") if n_ in pbs][:1]}   # the chin = 4 cm (x character height / 1.8) straight below the lower lip bone: the Rigify "chin" bone floats 120 mm in front of the skin, so its place is no skin   # Rigify lower lip and chin bones: the skin right on them is lower-lip / chin skin (no weight guess: jaw_master has the largest weight there, a lip control only a small one)
    for dist in (0.45 * H, 0.25 * H, 0.9 * H):
        look(hp(), dist); yield from w(5)
        P = ops.world.read(); d0 = at(hp()); sc_ = max(0.8, bpy.context.preferences.system.ui_scale); out_aims = {}
        for key, bl in marks.items():
            if not bl: continue
            pb_ = pbs[bl[0]]; best_ = None
            for q_ in (pb_.head, pb_.tail, 0.5 * (pb_.head + pb_.tail)):   # the bone's head, tail or middle: whichever lies on the skin
                wp_ = Mw[:3, :3] @ np.array(q_) + Mw[:3, 3] - (np.array([0.0, 0.0, 0.04 * H / 1.8]) if key == 'chin' else 0.0); v_ = skin_pick(S, sp, wp_); pos_ = at(P[v_]); dd_ = math.hypot(pos_[0] - d0[0], pos_[1] - d0[1]); hit_ = ray(pos_)
                err_ = float(np.linalg.norm(P[hit_[2]] - wp_)) if hit_[2] is not None else 1e9
                if best_ is None or err_ < best_[0]: best_ = (err_, wp_, pos_, dd_, hit_)
            _, wp, pos, dd, hit = best_
            info('%s G3 far aim try dist %.2f %s bone %s: %.0f px from the head dot, ray vertex %s, %.0f mm from the bone' % (tag, dist, key, bl[0], dd, hit[2], (float(np.linalg.norm(P[hit[2]] - wp)) * 1e3 if hit[2] is not None else -1)))
            if dd >= 60 * sc_ and hit[2] is not None and float(np.linalg.norm(P[hit[2]] - wp)) < 0.04 * H: out_aims[key] = (pos, dd, bl[0])   # at least 60 px from the head dot, the mouse ray lands within 4 % of the character height of the bone
        if len(out_aims) == len(marks) and out_aims: break
    info("%s G3 far aims (dist %.2f m): %s" % (tag, sp.region_3d.view_distance, {k: (v[1], v[2]) for k, v in out_aims.items()}))
    chk("%s G3 far aims found: lower lip and chin skin 60+ px from the head dot (%s)" % (tag, sorted(out_aims)), len(out_aims) == 2)   # a rig with a jaw but without these bones would need its own marks: then this FAILs on purpose
    def press_joint(p, dx=40):
        """Press at p, drag a little, return (name of the dragged joint, head moved mm, changed bones), then undo."""
        s0 = snap(rig()); h0 = hp(); mv((p[0] + 2, p[1])); yield from w(2); mv(p); yield from w(4)
        ev('LEFTMOUSE', 'PRESS', p); yield from w(3)
        for q in range(1, 7): mv((p[0] + dx * q // 6, p[1])); yield from w(1)
        dj = None
        if C.drag is not None: dj = C.R.S.names[C.drag.jd]; sj = C.R.S.names[C.drag.surf.J] if C.drag.surf is not None else None
        else: sj = None
        ev('LEFTMOUSE', 'RELEASE', (p[0] + dx, p[1])); yield from w(4); mv((p[0] + dx, p[1])); yield from w(3)
        res = (dj, sj, float(np.linalg.norm(hp() - h0)) * 1e3, changed(s0, snap(rig())))
        ev('Z', 'PRESS', p, ctrl=True); yield from w(6); return res
    for surface in (True, False):   # "Drag by surface" on (default) and off (nearest dot within 90 px)
        wm.puppet_w5.surface_drag = surface
        for key, (pos2, dd2, top2) in sorted(out_aims.items()):
            wm.facegrab_body = True; yield from w(3); mv((pos2[0] + 2, pos2[1])); yield from w(2); mv(pos2); yield from w(4); orphan2 = S.get("orphan")
            dj, sj, mm, ch2 = yield from press_joint(pos2)
            chk("%s G3 Full Body, press on %s skin (%s, %.0f px from the head dot, Drag by surface %s): hover patch %s, DRAGGED JOINT %s (surface joint %s) must be head, head moved %.1f mm, face controls changed %s" % (tag, key, top2, dd2, surface, orphan2, dj, sj, mm, [b for b in ch2 if b in set(names)][:3]), dj == "head" and sj is None and orphan2 == "head")
            wm.facegrab_body = False; yield from w(3)
    # negative control: a press ON the neck dot in Full Body must NOT be taken for the head (the pointer is directly on another dot)
    if "neck" in C.R.S.idx and C.R.S.idx["neck"] != C.R.S.idx["head"]:
        wm.puppet_w5.surface_drag = True; nk = at(C.joint_positions()[C.R.S.idx["neck"]])
        if math.hypot(nk[0] - at(hp())[0], nk[1] - at(hp())[1]) > 20 * max(0.8, bpy.context.preferences.system.ui_scale):
            wm.facegrab_body = True; yield from w(3); dj, sj, mm, ch2 = yield from press_joint(nk, 20)
            chk("%s G3 negative control: Full Body press ON the neck dot drags %s (must not be head)" % (tag, dj), dj is not None and dj != "head")
            wm.facegrab_body = False; yield from w(3)
        else: info("%s G3 negative control skipped: neck dot too close to the head dot to tell apart" % tag)
    wm.puppet_w5.surface_drag = True

def _gen(PW, then):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; n = dict(ok=0, bad=0, skip=0)   # V611 (R2-S8): skips are counted and named in the result line
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active; tag = os.environ.get("MARRY_TAG", "rig")
    rig = lambda: bpy.data.objects[rname]
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT| F", "ok  " if ok else "FAIL", t, flush=True)
    def info(t): print("MT| F info", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def mv(p, **m): ev('MOUSEMOVE', 'NOTHING', p, **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def shot(s):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "%s_F_%s.png" % (tag, s)))
    def w(k=2):
        for _ in range(k): yield
    def go(p, **m):
        mv((p[0] + 3, p[1]), **m); yield from w(1); mv(p, **m); yield from w(3)
    def world(): bpy.context.view_layer.update(); return S["ops"].world.read()
    ray, aim = make_aim(S, win, a, r, sp, rig)
    seen = []
    if os.environ.get("F_NOGUARD") == "1":   # (negative control, not part of the checks) take the tool's undo guard away to show the failure it prevents
        for l_ in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
            for h_ in [h for h in l_ if getattr(h, "__name__", "") == "keep_after_undo"]: l_.remove(h_)
    @bpy.app.handlers.persistent
    def spy(*a_):   # runs BEFORE the tool's own undo guard: shows what the undo really restored (Simplify, subdivision, one bone of the bend)
        try: seen.append((a_[0].name if a_ and hasattr(a_[0], "name") else "", bool(bpy.context.scene.render.use_simplify), int(bpy.context.scene.render.simplify_subdivision), round(float(rig().pose.bones["DEF-upper_arm.L.001" if "DEF-upper_arm.L.001" in rig().pose.bones else rig().pose.bones[0].name].bbone_curveinx), 4)))
        except Exception as e_: seen.append(repr(e_))
    bpy.app.handlers.undo_post.insert(0, spy); bpy.app.handlers.redo_post.insert(0, spy)
    k_ = 0
    while not S.get("ready") and k_ < 600: yield; k_ += 1   # V611 (F2): run alone (F_ONLY) the face-grab scan may still be measuring: it swallows every key until it is ready
    print("MT| F slice start %s (scan ready after %d ticks)" % (tag, k_), flush=True)
    yield from w(2)
    if os.environ.get("F_ONLY") and bpy.data.texts:   # V611 (F2): run alone (F_ONLY) the rig file's script asks "Continue Safely" first, as marry_test does; in the main chain it was answered long ago
        mv((1129, 409)); yield from w(2); ev("LEFTMOUSE", "PRESS", (1129, 409)); ev("LEFTMOUSE", "RELEASE", (1129, 409)); yield from w(4)
    wm.facegrab_body = False; wm.facegrab_mode = 'MOVE'; wm.facegrab_fine = False; S["level"] = None   # a known start (an earlier part may have left Full Body on)
    chs = [c for c in bend2.chains_of(rig()) if "f_" not in c.bones[0] and "thumb" not in c.bones[0] and not c.bones[0].endswith(".R")]
    ops = S["ops"]; wt = lambda c: float(bend2._chain_weight(ops, c.bones).sum())
    arm = [c for c in chs if "upper_arm" in c.bones[0]] or sorted((c for c in chs if wt(c) > 0), key=lambda c: -wt(c))[:1]
    if not arm:
        print("MT| F skip: no bendy chain with skin on", tag, flush=True); yield from _gen_h(PW, n); yield from _gen_g(PW, n); print("MT| %s F result %d ok, %d failed, %d skipped" % (tag, n["ok"], n["bad"], n["skip"]), flush=True); then(PW); return   # the bend and undo parts need a bendy chain; the tool-switch part (G2) does not
    A = arm[0]; H = float(np.ptp(ops.P[:, 2])); Lc = float(bend2._polyline(rig(), A)[1][-1])
    # place of the pick: start / middle / end of the whole chain, the elbow = its end where a second chain follows
    plan = [("start", 0.27 if A.prev else 0.12), ("middle", 0.5), ("end", 0.73 if A.next else 0.88)] + ([("elbow", 1.0)] if A.next else [])
    def view(): look(chain_at(rig(), A, 0.5), max(0.5, 1.8 * Lc / 0.3) * 0.35 + 0.3)
    view(); yield from w(4)
    # ---------------------------------------------------------------- F4 hover in Bend mode (default Puppet hands)
    wm.puppet_hands = 'PUPPET'; wm.facegrab_mode = 'BEND'; yield from w(2)
    # why was the label EMPTY in the old look check? Repeat its aiming (nearest of 60 skin points to a place of the FIRST bone only) and say what the mouse ray and the weights there are
    pb0 = rig().pose.bones[A.bones[0]]; M_ = np.array(rig().matrix_world)
    for f in (0.1, 0.5, 0.9):
        p_ = M_[:3, :3] @ np.array(pb0.head * (1 - f) + pb0.tail * f) + M_[:3, 3]; P_ = ops.world.read(); c_ = np.argsort(np.linalg.norm(P_ - p_, axis=1))[:60]; eye_ = np.array(sp.region_3d.view_matrix.inverted().translation)
        v_old = int(c_[np.argmin(np.linalg.norm(P_[c_] - eye_, axis=1))]); pos_ = at(P_[v_old]); yield from go(pos_); yield from w(2); hit = ray(pos_); name_, ws_ = bend2._weights_at(ops, hit[2]) if hit[2] is not None else (None, {})
        bt_ = S.get("bend"); top = sorted(ws_.items(), key=lambda x: -x[1])[:3]
        info("%s OLD aim at %.0f %% of %s: ray hits %s, mesh point %s, weights %s, hover gives %s, label %r" % (tag, 100 * f, A.bones[0], hit[:2], hit[2], [(k_, round(x_, 2)) for k_, x_ in top], getattr(bt_, "part", None), S["ov"].label))
    for part, f in plan:
        pt = [None]
        v = skin_pick(S, sp, chain_at(rig(), A, f)); pt[0], got_, tried_ = aim(A, f, part)
        yield from go(pt[0]); yield from w(2)
        bt = S.get("bend"); lbl = S["ov"].label
        Pw = wm.puppet_w5; sc_ = max(0.8, bpy.context.preferences.system.ui_scale)
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): dot = C.pick(r, sp.region_3d, pt[0][0] - r.x, pt[0][1] - r.y, PW.DOT_PX * sc_ if Pw.surface_drag else PW.HOVER_PX)
        except Exception as e_: dot = "err %r" % e_
        info("%s ray at the picked point hits %s" % (tag, ray(pt[0])))
        info("%s hover Bend %s: pick vertex %s, op.v %s, bend target %s, label %r, a solver dot within the pick radius: %s, level %s" % (tag, part, v, ops.v, getattr(bt, "part", None), lbl, dot is not None, S.get("level")))
        shot("hover_%s" % part)
        if got_ != part:   # no skin point of this mesh facing the camera gives that part (the chain's skin has too few rings there): say so, nothing to check
            if part == "middle" or (part == "elbow" and A.next): chk("%s hover at the %s of %s: a skin point the mouse can hit gives that part (best: %s after %d tried)" % (tag, part, A.bones[0], got_, tried_), False)   # V611 (R2-S8): a middle always exists, an elbow where a second chain follows: not producing it is a failure, not a skip
            else: n["skip"] += 1; info("%s hover at the %s of %s: no skin point the mouse can hit gives that part on this mesh (best: %s after %d tried): skipped (counted)" % (tag, part, A.bones[0], got_, tried_))
            continue
        chk("%s hover in Bend mode at the %s of %s: label %r, target %s, orange chain skin %s" % (tag, part, A.bones[0], lbl, getattr(bt, "part", None), (int((bt.chain_W > 0.05).sum()) if bt is not None else 0)),
            bt is not None and bool(lbl) and getattr(bt, "part", None) == part and S["ov"].sub is not None and len(S["ov"].layers) > 0 and (A.idx == bt.chain_idx or (bt.link is not None and bt.link.idx == A.idx)) and (part != "elbow" or "elbow" in lbl))
    # ---------------------------------------------------------------- F4b Ctrl + right button in the plain MOVE mode, pressed exactly where a solver dot is near
    wm.facegrab_mode = 'MOVE'; yield from w(2)
    for part, f in plan:
        s_before = snap(rig()); p0, got_, tried_ = aim(A, f, part)
        if got_ != part:
            if part == "middle" or (part == "elbow" and A.next): chk("%s Ctrl + right at the %s: a skin point the mouse can hit gives that part (best: %s)" % (tag, part, got_), False)   # V611 (R2-S8)
            else: n["skip"] += 1; info("%s Ctrl + right at the %s: no skin point the mouse can hit gives that part on this mesh (best: %s): skipped (counted)" % (tag, part, got_))
            continue
        yield from go(p0, ctrl=True)
        pre = None
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): pre = bool(fg.BRIDGE["prefer_body"](ops, bpy.context, p0[0] - r.x, p0[1] - r.y, list(S["cands"]) or [fg.BODY]))
        except Exception as e_: pre = "err %r" % e_
        ev('RIGHTMOUSE', 'PRESS', p0, alt=True); yield from w(3)
        bt = S.get("bend"); dr = S.get("drag")
        for q in range(1, 5): mv((p0[0] + 4 * q, p0[1] + 3 * q), ctrl=True); yield from w(1)
        ok_ = bt is not None and dr is not None
        info("%s Ctrl + right press at the %s: prefer_body would say %s, bend target %s, drag running %s" % (tag, part, pre, getattr(bt, "part", None), dr is not None))
        chk("%s Ctrl + right button at the %s of %s starts a bend of the chain (target %s, drag %s)" % (tag, part, A.bones[0], getattr(bt, "label", None), dr is not None), ok_ and (A.idx == bt.chain_idx or (bt.link is not None and bt.link.idx == A.idx)))
        ev('RIGHTMOUSE', 'RELEASE', (p0[0] + 16, p0[1] + 12), alt=True); yield from w(3); mv((p0[0] + 16, p0[1] + 12)); yield from w(2)
        ev('Z', 'PRESS', p0, ctrl=True); yield from w(3); t_ = 0
        while changed(s_before, snap(rig())) and t_ < 80: yield from w(1); t_ += 1   # a heavy rig undoes slowly: the next press must not meet the late undo
        yield from w(3)
    wm.facegrab_mode = 'MOVE'; yield from w(2)
    # ---------------------------------------------------------------- F5 undo
    scn = lambda: bpy.data.scenes.get(fg.BRIDGE["keep"]["scene"]) or bpy.context.scene   # a fresh handle every time: undo replaces the scene data
    mid = aim(A, 0.5, 'middle')[0]
    def tool_state(): return (bool(scn().render.use_simplify), int(scn().render.simplify_subdivision), bool(bpy.context.preferences.system.use_gpu_subdivision))
    def alive(): return S.get("running") and not S.get("dead") and not S.get("error")
    def undo_pair(kind):
        """Save a state with the user's settings, then the tool's, then act (kind 'bend' | 'move'), Ctrl+Z, Ctrl+Z."""
        N0 = len(world())
        rs = scn().render; rs.use_simplify = False; rs.simplify_subdivision = 6; bpy.ops.ed.undo_push(message="F: the state the user had (Subdivision on)")   # what the file looked like before the tool started
        rs = scn().render; rs.use_simplify = True; rs.simplify_subdivision = 0; bpy.ops.ed.undo_push(message="F: tool settings on"); S["stale"] = True
        yield from w(3); P0 = world(); s0 = snap(rig())
        m = dict(alt=True) if kind == "bend" else {}; btn = 'RIGHTMOUSE' if kind == "bend" else 'LEFTMOUSE'
        yield from go(mid, **m); ev(btn, 'PRESS', mid, **m); yield from w(3)
        for q in range(1, 9): mv((mid[0] + 5 * q, mid[1] + 7 * q), **m); yield from w(1)
        ev(btn, 'RELEASE', (mid[0] + 40, mid[1] + 56), **m); yield from w(3); mv((mid[0] + 40, mid[1] + 56)); yield from w(3)
        P1 = world(); moved = float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3); s1 = snap(rig()); ch1 = changed(s0, s1)
        chk("%s undo test, %s drag: the skin moved (%.1f mm), bones changed %s" % (tag, kind, moved, ch1[:6]), moved > 0.5 and bool(ch1))
        ev('Z', 'PRESS', mid, ctrl=True); yield from w(2); t_ = 0
        while not changed(s1, snap(rig())) and t_ < 40: yield from w(1); t_ += 1   # a slow undo: wait for it (up to 40 more ticks)
        yield from w(4); info("%s undo handler saw (Simplify, subdivision as the undo restored them, before the tool put its own back; last 3) %s" % (tag, seen[-3:])); info("%s the first Ctrl+Z took %d extra ticks to show" % (tag, t_))
        P2 = world(); back = float(np.linalg.norm(P2 - P0, axis=1).max() * 1e3) if len(P2) == len(P0) else -1.0
        chk("%s Ctrl+Z of the %s drag is ONE step: skin back within 0.1 mm (%.3f mm), %d points like before, bones differing from before: %s" % (tag, kind, back, len(P2), changed(s0, snap(rig()))[:6]), 0 <= back < 0.1 and len(P2) == len(P0) and not changed(s0, snap(rig())))
        ev('Z', 'PRESS', mid, ctrl=True); yield from w(8)   # the second one in a row: back to the state with the user's Subdivision
        st = tool_state(); P3 = None
        try: P3 = world()
        except Exception as e_: info("%s read after the second undo failed: %r" % (tag, e_))
        chk("%s two Ctrl+Z in a row after a %s drag: the tool's settings are back (Simplify %s, subdivision %s, GPU subdivision preference untouched %s), %s points (before %d), tool %s" % (tag, kind, st[0], st[1], st[2], None if P3 is None else len(P3), N0, "running" if alive() else "STOPPED (%s)" % S.get("error")),
            st[0] and st[1] == 0 and st[2] == fg.BRIDGE['keep']['gpu_sub'] and P3 is not None and len(P3) == N0 and alive())   # V611 (R2-S2): the tool no longer writes the GPU subdivision preference: it must be as the user had it (was: forced off)
        yield from go((mid[0] + 60, mid[1])); yield from go(mid); yield from w(2)
        info("%s objects after the undos: %s" % (tag, [(o_, bpy.data.objects[o_].visible_get(), bpy.data.objects[o_].hide_viewport, [(m_.type, m_.show_viewport) for m_ in bpy.data.objects[o_].modifiers]) for o_ in list(S["ops"].world.names)[:2]]))
        info("%s ray at mid after the undos %s, body %s" % (tag, ray(mid), [o for o in S["ops"].world.names][:3]))
        chk("%s the hover still works after the undos (candidates %d, hover joint %s)" % (tag, len(S.get("cands") or []), C.hover), alive() and S.get("hover") is not None)
        rs = scn().render; rs.use_simplify, rs.simplify_subdivision = True, 0
    yield from undo_pair("bend")
    yield from undo_pair("move")
    yield from _gen_h(PW, n)   # V611 (G3): face skin versus head
    yield from _gen_g(PW, n)   # V611 (G2): the tool-switch checks, on every rig (also those without a bendy chain)
    print("MT| %s F result %d ok, %d failed, %d skipped" % (tag, n["ok"], n["bad"], n["skip"]), flush=True)
    for l_ in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if spy in l_: l_.remove(spy)   # the spy only lives for these checks
    wm.facegrab_mode = 'MOVE'; wm.facegrab_body = False; look(S["ops"].P.mean(axis=0), 2.2 * H); yield from w(4)   # V611 (F6): the next part (the error / restart checks of p_test) aims at the first solver joint (the hips) and needs the whole character in view, as c_input_test left it; this part (and bend_test) zoom on the arm
    then(PW)

def start(PW, then):
    g = _gen(PW, then)
    def run():
        try: next(g)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL F: step error", repr(e), flush=True)
            try: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.15
    bpy.app.timers.register(run, first_interval=0.4)
