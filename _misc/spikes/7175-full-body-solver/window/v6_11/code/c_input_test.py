"""c_input_test.py - builder's window checks of v6.11 slice C (input behaviour and options UI). Chained after marry_test.py in the same window run (env MARRY_TEST = picture folder).
Simulated mouse and keys in the real window. Checks print `MT| ok` / `MT| FAIL`. Written as a generator: every `yield` waits one timer tick.
Covers: C1 modifier hover (body and face), C2 Backspace on a bendy bone and the header Reset (+ one undo step), C3 Smooth brush, C4 header content and the Options popover, C5 level mark."""
import bpy, os
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg, hand_bend as hb, c_input as CI


def _gen(PW):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; n = dict(ok=0, bad=0)
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active; tag = os.environ.get("MARRY_TAG", "rig")
    rig = lambda: bpy.data.objects[rname]; B = lambda b: rig().pose.bones[b]; J = C.R.map["joints"]; FKM = C.R.map.get("fk", {}); names = S["scan"].names
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "C:", t, flush=True)
    def pos(b, f=0.0): o = rig(); pb = B(b); return np.array(o.matrix_world @ (pb.matrix.translation * (1 - f) + pb.tail * f))
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def mv(p, **m): ev('MOUSEMOVE', 'NOTHING', p, **m)
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def shot(s):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot(filepath=os.path.join(os.environ["MARRY_TEST"], "C_%s_%s.png" % (tag, s)))
    def skin_at(p):
        P = S["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def w(k=2):
        for _ in range(k): yield
    def hov(): return C.hover or (C.R.S.names[C.hover_sec] if C.hover_sec is not None else None)
    def go(p, **m):   # the mouse arrives at p: two moves, like a hand
        mv((p[0] + 3, p[1]), **m); yield from w(1); mv(p, **m); yield from w(2)
    def skin_joint(p):
        hit = C.skin_hit(r, sp.region_3d, p[0] - r.x, p[1] - r.y); return C.R.S.names[hit["joint"]] if hit and hit.get("joint") is not None else None
    allpb = lambda: {b.name: (tuple(b.location), tuple(b.rotation_quaternion), tuple(b.rotation_euler), tuple(b.scale), tuple(getattr(b, p) for p in hb.BB)) for b in rig().pose.bones}
    def far_from_rest(): return [b.name for b in rig().pose.bones if CI.offset(b) > 1e-4]
    print("MT| C slice start %s" % tag, flush=True)
    H = float(np.ptp(S["ops"].P[:, 2])); centre = S["ops"].P.mean(axis=0)
    yield from w(2)
    # ------------------------------------------------------------------ header content (C4)
    hdr = []
    class _L:   # records which props and operators the header draws
        def __getattr__(self, k): return lambda *a, **kw: (hdr.append((k, a[1] if k == "prop" and len(a) > 1 else (a[0] if a else kw.get("panel") or kw.get("text")))), self)[1]
    import face_bridge as FB, io
    class _Lay(_L):
        def row(self, *a, **k): return self
        def column(self, *a, **k): return self
        ui_units_x = 0
    class _Self: layout = _Lay()
    S["area"] = a
    with bpy.context.temp_override(window=win, area=a, region=r):
        try: FB.draw_header(_Self, bpy.context)
        except Exception as e: print("MT| header draw raised", repr(e), flush=True)
        try: bpy.types.VIEW3D_HT_tool_header.draw_mode_settings(_Self, bpy.context)   # V611 (M12): Puppet Options is drawn by the wrapped mode-settings draw at the far right (where Pose Options was)
        except Exception as e: print("MT| mode settings draw raised", repr(e), flush=True)
    props = [x[1] for x in hdr if x[0] == "prop"]; pops = [x[1] for x in hdr if x[0] == "popover"]
    chk("header has no Show Control (props %s)" % props, "facegrab_show_control" not in props)
    chk("header has the Elastic slider and the Puppet Options popover: props %s popovers %s" % (props, pops), "puppet_elastic" in props and "VIEW3D_PT_puppet_options" in pops)   # V611 (M16)
    chk("the Smooth mode exists in the mode enum", 'SMOOTH' in [i.identifier for i in bpy.types.WindowManager.bl_rna.properties["facegrab_mode"].enum_items])
    ov_src = []
    class _Lay2(_Lay):
        def prop(self, d, nm, **k): ov_src.append(nm)
    class _Self2: layout = _Lay2()
    wm.puppet_w5.show_overlay = True
    try: FB.draw_overlay(_Self2, bpy.context)
    except Exception as e: print("MT| overlay draw raised", repr(e), flush=True)
    chk("the overlay panel has Show Control: %s" % ov_src, "facegrab_show_control" in ov_src)
    # ------------------------------------------------------------------ C1 body hover with a modifier held
    pairs = []
    cand = [(j, FKM[j]["control"], J[j]["bone"]) for j in FKM if j in J and FKM[j].get("control") in rig().pose.bones and J[j].get("bone") in rig().pose.bones]
    sk = [(c[0], c[2]) for c in cand]
    ja = jb = None; look(centre, 1.6 * H); yield from w(3)
    for i in range(len(sk)):
        for k in range(len(sk)):
            if i == k or ja: continue
            pa = skin_at(pos(sk[i][1], .5)); pb_ = skin_at(pos(sk[k][1], .5))
            sa = skin_joint(pa); sb = skin_joint(pb_)
            if sa and sb and sa != sb and np.hypot(pa[0] - pb_[0], pa[1] - pb_[1]) > 40: ja, jb = (sk[i], pa, sa), (sk[k], pb_, sb)
    if ja:
        (bonea, pa, sa), (boneb, pb_, sb) = (ja[0][1], ja[1], ja[2]), (jb[0][1], jb[1], jb[2])
        yield from go(pa); h1 = hov(); yield from go(pb_); h2 = hov()
        chk("plain hover A %s then B %s (reference)" % (h1, h2), h1 is not None and h2 is not None and h1 != h2)
        yield from go(pa); k_ = {}
        for m_, lab in (dict(alt=True), "Alt"), (dict(ctrl=True), "Ctrl"), (dict(shift=True), "Shift"):
            yield from go(pa, **m_); g1 = hov(); yield from go(pb_, **m_); g2 = hov(); yield from go(pa, **m_); g3 = hov()
            chk("%s held, nothing pressed: hover follows A -> B -> A (%s %s %s)" % (lab, g1, g2, g3), g1 == h1 and g2 == h2 and g3 == h1)
            yield from go(pa)
        # Ctrl + right drag scales (V611 H1) the NEW bone (the one hovered under Ctrl, not the one before)
        ctl_b = next(c[1] for c in cand if c[0] == h2); lock = all(B(ctl_b).lock_scale)
        scaled = lambda: [(b.name) for b in rig().pose.bones if max(abs(x - 1) for x in b.scale) > 0.02]
        yield from go(pa); s0 = tuple(B(ctl_b).scale); yield from go(pa, ctrl=True); yield from go(pb_, ctrl=True)
        ev('RIGHTMOUSE', 'PRESS', pb_, ctrl=True); yield from w(2)
        for q in range(1, 7): mv((pb_[0] + 12 * q, pb_[1]), ctrl=True); yield from w(1)
        ev('RIGHTMOUSE', 'RELEASE', (pb_[0] + 72, pb_[1]), ctrl=True); yield from w(3); mv((pb_[0] + 72, pb_[1])); yield from w(2)
        chk("Ctrl + right drag after moving over to %s scaled that bone (%s scaled, rig locks scale: %s)" % (h2, scaled(), lock), lock or ctl_b in scaled())
        ev('Z', 'PRESS', pb_, ctrl=True); yield from w(4)
        chk("Ctrl+Z took the scale back", not scaled())
    else: print("MT| C skip body hover: no two joints with distinct skin", flush=True)
    # ------------------------------------------------------------------ C1 face hover with Ctrl held
    jaw = next((x for x in names if "jaw" in x.lower()), None)
    if jaw:
        hb_ = J["head"]["bone"]; look(pos(hb_, .5), 0.5 * H); yield from w(3)
        P0 = S["ops"].world.read(); Wm = S["scan"].W
        def vert_of(i): return int(np.argmax(Wm[i] - 0.01 * np.arange(len(P0)) / len(P0)))
        def vis_pt(v): return skin_at(P0[v])
        ji = names.index(jaw); chin = vis_pt(vert_of(ji)); others = []
        for i, nm in enumerate(names):
            if i == ji or S["scan"].mass[i] > 0.12: continue
            q = vis_pt(vert_of(i))
            if np.hypot(q[0] - chin[0], q[1] - chin[1]) > 60: others.append((i, q))
        yield from go(chin); c1 = names[S["choice"]] if S.get("choice") is not None else None
        pick = None
        for i, q in others[:12]:
            yield from go(q); cq = names[S["choice"]] if S.get("choice") is not None else None
            if cq and cq != c1: pick = (q, cq); break
        if pick:
            q, c2 = pick; yield from go(chin); yield from go(chin, ctrl=True); k1 = names[S["choice"]] if S.get("choice") is not None else None
            yield from go(q, ctrl=True); k2 = names[S["choice"]] if S.get("choice") is not None else None; yield from go(chin, ctrl=True); k3 = names[S["choice"]] if S.get("choice") is not None else None
            chk("Ctrl held, nothing pressed: the face hover follows chin -> %s -> chin (%s %s %s; plain %s %s)" % (c2, k1, k2, k3, c1, c2), k1 == c1 and k2 == c2 and k3 == c1)
            # Ctrl + left drag now acts on the control under the mouse at the press (rotate)
            yield from go(q, ctrl=True); before = CI.offset(B(c2)); allb = allpb()
            ev('LEFTMOUSE', 'PRESS', q, ctrl=True); yield from w(2)
            for k in range(1, 7): mv((q[0] + 6 * k, q[1] + 8 * k), ctrl=True); yield from w(1)
            ev('LEFTMOUSE', 'RELEASE', (q[0] + 36, q[1] + 48), ctrl=True); yield from w(3); mv((q[0] + 36, q[1] + 48)); yield from w(2)
            now = allpb(); movedb = [b for b in now if now[b] != allb[b]]
            chk("Ctrl + left drag acted on the control hovered at the press: moved %s, expected %s" % (movedb[:4], c2), c2 in movedb and jaw not in movedb)
            ev('Z', 'PRESS', q, ctrl=True); yield from w(4)
        else: print("MT| C skip face Ctrl hover: no second face area with another control", flush=True)
        yield from go((chin[0] + 200, chin[1] - 200))
    else: print("MT| C skip face parts: no jaw", flush=True)
    # ------------------------------------------------------------------ C2 Backspace on a bent bendy bone, plain hover, no mode
    vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
    bendy = sorted((b for b in rig().pose.bones if b.bone.bbone_segments > 1 and b.name in vg and "f_" not in b.name and "thumb" not in b.name), key=lambda b: -b.bone.length)
    bendy = next((b.name for b in bendy if "arm" in b.name.lower() and not b.name.endswith(".R")), bendy[0].name if bendy else None)
    if bendy:   # V611 (F3): the whole CHAIN is bent (every bone of it, as an older version of the tool or a script would leave it) and Backspace over it straightens all of them; the aim is a skin point of the chain the mouse can hit
        import f_test as FT
        chb = FT.chain_of_bone(rig(), bendy); ray_, aim_ = FT.make_aim(S, win, a, r, sp, rig); cb = lambda: np.array([[getattr(B(x), q) for q in hb.BB] for x in chb.bones])
        look(FT.chain_at(rig(), chb, .5), 0.9 * H); yield from w(3); wm.facegrab_mode = 'MOVE'; yield from w(1)
        for i_, x_ in enumerate(chb.bones):
            for p_, v_ in zip(hb.BB, (0.3, 0.2, -0.25, 0.15)): setattr(B(x_), p_, v_ * (1 if i_ % 2 == 0 else -1))
        bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="test: bend"); S["stale"] = True; yield from w(2)   # the undo step the test needs: the curves it set are part of the state Ctrl+Z returns to
        p, got_, _ = aim_(chb, 0.5, "middle"); yield from go(p); b0 = cb(); s0 = FT.snap(rig())
        ev('BACK_SPACE', 'PRESS', p); yield from w(2); ev('BACK_SPACE', 'RELEASE', p); yield from w(3)
        b1 = cb(); moved_ = [b_ for b_ in FT.changed(s0, FT.snap(rig()))]
        chk("Backspace over the middle of bent chain %s (%d bones, mode %s) with a plain hover zeroes the curves of ALL its bones (largest %.2f -> %.4f); only chain bones changed: %s" % (chb.bones[0], chb.m, wm.facegrab_mode, np.abs(b0).max(), np.abs(b1).max(), moved_), np.abs(b0).max() > 0.1 and np.abs(b1).max() < 1e-6 and set(moved_) <= FT.own_bones(rig(), [c_ for c_ in (chb, chb.prev, chb.next) if c_ is not None]))
        ev('Z', 'PRESS', p, ctrl=True); yield from w(4); extra = 0
        while np.abs(cb()).max() <= 0.1 and extra < 40: yield from w(1); extra += 1   # V611 (P9): a heavy rig undoes slowly: wait up to 40 more frames and say how many it took
        if np.abs(cb()).max() <= 0.1:   # diagnostic only: does the undo itself work when called directly? (tells a swallowed key event from broken undo data)
            try:
                with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.ed.undo()
                yield from w(6); print("MT| info C: direct ed.undo() gives curves %s (the key event did not undo)" % cb().round(2).tolist(), flush=True)
                with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.ed.redo()
                yield from w(4)
            except Exception as e_: print("MT| info C: direct undo failed", repr(e_), flush=True)
        chk("Ctrl+Z brings the chain's curves back (after %d extra frames, largest %.2f)" % (extra, np.abs(cb()).max()), np.abs(b0 - cb()).max() < 1e-5)
        for x_ in chb.bones:
            for q in hb.BB: setattr(B(x_), q, 0.0)
        bpy.context.view_layer.update(); S["stale"] = True; yield from w(2)
    else: print("MT| C skip Backspace on a bendy bone: no bendy bone with skin", flush=True)
    # ------------------------------------------------------------------ C2 header Reset of the whole character: body pull + jaw drag + finger pull, one undo step
    look(centre, 2.0 * H); yield from w(3)
    limb = next((j for j in ("farm_L", "uarm_L") if j in FKM), None) or next((j for j in FKM if FKM[j].get("control") in rig().pose.bones), None)
    def pull(p, dx, dy, **m):
        yield from go(p, **m); ev('LEFTMOUSE', 'PRESS', p, **m); yield from w(2)
        for q in range(1, 9): mv((p[0] + dx * q // 8, p[1] + dy * q // 8), **m); yield from w(1)
        ev('LEFTMOUSE', 'RELEASE', (p[0] + dx, p[1] + dy), **m); yield from w(3); mv((p[0] + dx, p[1] + dy)); yield from w(2)
    start = allpb()
    if limb:
        jb_ = J[limb]["bone"]; look(pos(jb_, .5), 1.3 * H); yield from w(3); yield from pull(skin_at(pos(jb_, .6)), 60, -40); chk("body pull moved something: %d controls off rest" % len(far_from_rest()), len(far_from_rest()) > 0)
    if jaw:
        look(pos(J["head"]["bone"], .5), 0.5 * H); yield from w(3); yield from pull(chin, 0, 25); chk("jaw drag moved the jaw: offset %.3f" % CI.offset(B(jaw)), CI.offset(B(jaw)) > 1e-3)
    tipb = next((b.name for b in rig().pose.bones if b.name.startswith("DEF-f_index.03") and b.name.endswith(".L")), None)
    if tipb:
        look(pos(tipb), 0.35 * H); yield from w(3); yield from pull(skin_at(pos(tipb, .5)), 10, 20)
    posed = allpb(); off0 = far_from_rest(); chk("posed: %d controls off rest" % len(off0), len(off0) > 0)
    with bpy.context.temp_override(window=win, area=a, region=next(x for x in a.regions if x.type == 'TOOL_HEADER' or x.type == 'HEADER')): res = bpy.ops.facegrab.reset()
    yield from w(3); off1 = far_from_rest()
    chk("header Reset %s: the whole character is at rest (left off rest: %s)" % (res, off1[:5]), not off1)
    mid = (r.x + r.width // 2, r.y + r.height // 2); flat = lambda t: sum((list(x) for x in t), [])
    ev('Z', 'PRESS', mid, ctrl=True); yield from w(5)
    back = allpb(); diff = [b for b in back if max(abs(x - y) for x, y in zip(flat(back[b]), flat(posed[b]))) > 1e-5]
    chk("one Ctrl+Z brings the whole posed state back (differing bones: %s)" % diff[:5], not diff)
    # ------------------------------------------------------------------ C3 Smooth brush
    if jaw and limb:
        S["stale"] = True; yield from w(1)
        # pose arm + jaw: jaw by a drag, the arm by a pull
        jb_ = J[limb]["bone"]; ctl = FKM[limb]["control"]
        look(pos(jb_, .5), 1.3 * H); yield from w(3)
        if CI.offset(B(ctl)) < 1e-3: yield from pull(skin_at(pos(jb_, .6)), 60, -40)
        look(pos(J["head"]["bone"], .5), 0.5 * H); yield from w(3)
        if CI.offset(B(jaw)) < 1e-3: yield from pull(chin, 0, 25)
        arm0 = CI.offset(B(ctl)); jaw0 = CI.offset(B(jaw)); armsnap = {b: tuple(getattr(B(ctl), x) for x in ("location",)) for b in (ctl,)}; armrot = tuple(B(ctl).rotation_quaternion) + tuple(B(ctl).rotation_euler)
        chk("ready to smooth: arm control %.3f off rest, jaw %.3f" % (arm0, jaw0), arm0 > 1e-3 and jaw0 > 1e-3)
        # V611 (P9): the probe point was the projection of the jaw's best vertex; on body_female the pick there lands on a neighbour vertex where the jaw weighs little, so the brush only relaxed ~15 % (the stroke WORKED, the probe was weak). Search the pixel whose picked skin point carries a strong jaw weight:
        best = None; strong = np.nonzero(Wm[ji] >= 0.5)[0]
        for v_ in strong[::max(1, len(strong) // 300)]:
            q_ = at(P0[int(v_)])
            with bpy.context.temp_override(window=win, area=a, region=r): vv = S["ops"].pick_vertex(bpy.context, (q_[0] - r.x, q_[1] - r.y))   # the vertex the pointer would pick there (front-most skin)
            if vv is not None and Wm[ji, vv] >= 0.5: best = q_; break
        print("MT| info C: Smooth probe pixel %s (strong jaw weight under the pointer: %s)" % (best or chin, best is not None), flush=True)
        if best: chin = best
        yield from go(chin); ev('LEFTMOUSE', 'PRESS', chin, shift=True); yield from w(2); series = [CI.offset(B(jaw))]
        for q in range(1, 13): mv((chin[0] + (14 if q % 2 else -14), chin[1] + (3 if q % 2 else -3)), shift=True); yield from w(1); series.append(CI.offset(B(jaw)))
        shot("smooth_midstroke")
        print("MT| info C: smooth debug (vertex, face controls, body controls, bend, radius) %s; chin px %s; jaw vertex %d; candidates now %s" % (S.get("smooth_dbg"), chin, vert_of(ji), [S["scan"].names[c] if c != fg.BODY else "BODY" for c in S["cands"]]), flush=True)
        ev('LEFTMOUSE', 'RELEASE', chin, shift=True); yield from w(3); mv(chin); yield from w(2); series.append(CI.offset(B(jaw)))
        mono = all(series[i + 1] <= series[i] + 1e-9 for i in range(len(series) - 1))
        chk("Shift + drag over the jaw: jaw offset falls monotonically %s" % [round(x, 3) for x in series], mono and series[-1] < 0.6 * series[0])
        chk("the arm control is untouched by the jaw stroke (%.4f -> %.4f)" % (arm0, CI.offset(B(ctl))), abs(CI.offset(B(ctl)) - arm0) < 1e-6)
        ev('Z', 'PRESS', chin, ctrl=True); yield from w(4)
        chk("one Ctrl+Z undoes the whole stroke (jaw back at %.3f, was %.3f)" % (CI.offset(B(jaw)), jaw0), abs(CI.offset(B(jaw)) - jaw0) < 1e-4)
        # Shift pressed DURING a move drag stays Fine: quarter travel, no smoothing
        look(pos(J["head"]["bone"], .5), 0.5 * H); yield from w(3); P1 = S["ops"].world.read(); yield from go(chin)
        v_ = S["ops"].v; v0 = P1[v_].copy() if v_ is not None else None
        def drag_chin(fine):
            ev('LEFTMOUSE', 'PRESS', chin); yield from w(2)
            for q in range(1, 9):
                mv((chin[0], chin[1] + 4 * q), shift=bool(fine) and q > 1); yield from w(1)
            return None
        o_a = CI.offset(B(jaw)); ev('LEFTMOUSE', 'PRESS', chin); yield from w(2)
        for q in range(1, 9): mv((chin[0], chin[1] + 5 * q)); yield from w(1)
        ev('LEFTMOUSE', 'RELEASE', (chin[0], chin[1] + 40)); yield from w(3); full = CI.offset(B(jaw)) - o_a
        ev('Z', 'PRESS', chin, ctrl=True); yield from w(4); mv(chin); yield from w(2)
        o_b = CI.offset(B(jaw)); ev('LEFTMOUSE', 'PRESS', chin); yield from w(2); mv((chin[0], chin[1] + 5), shift=True); yield from w(1)
        for q in range(2, 9): mv((chin[0], chin[1] + 5 * q), shift=True); yield from w(1)
        ev('LEFTMOUSE', 'RELEASE', (chin[0], chin[1] + 40), shift=True); yield from w(3); fine = CI.offset(B(jaw)) - o_b
        chk("Shift pressed during a drag = Fine (offset change %.4f full vs %.4f fine; a smooth stroke would lower it)" % (full, fine), abs(full) > 1e-6 and fine > -1e-6 and fine < 0.6 * full)   # V611 (R): the check passed when the full drag moved nothing; now the full drag must move
        ev('Z', 'PRESS', chin, ctrl=True); yield from w(4)
    else: print("MT| C skip Smooth: no jaw or limb", flush=True)
    # body Smooth, and the Smooth mode button with the pen only
    if limb:
        jb_ = J[limb]["bone"]; ctl = FKM[limb]["control"]; look(pos(jb_, .5), 1.3 * H); yield from w(3)
        if CI.offset(B(ctl)) < 1e-3: yield from pull(skin_at(pos(jb_, .6)), 60, -40)
        if CI.offset(B(ctl)) < 1e-3: yield from pull(skin_at(pos(jb_, .6)), 90, 60)   # a rig whose limb control did not answer the first pull: pull it the other way (plain skeletons turn the bone)
        o0 = CI.offset(B(ctl)); p = skin_at(pos(jb_, .5)); wm.facegrab_mode = 'SMOOTH'; yield from w(2); yield from go(p)
        ev('LEFTMOUSE', 'PRESS', p); yield from w(2)
        for q in range(1, 13): mv((p[0] + (16 if q % 2 else -16), p[1]), ); yield from w(1)
        ev('LEFTMOUSE', 'RELEASE', p); yield from w(3); o1 = CI.offset(B(ctl)); wm.facegrab_mode = 'MOVE'; yield from w(2)
        if o0 < 1e-3: print("MT| C skip body Smooth: the control of %s did not move by a pull (%.4f)" % (limb, o0), flush=True)
        else: chk("Smooth mode (no key held), stroke over %s: its control relaxes %.3f -> %.3f" % (limb, o0, o1), o1 < o0 - 1e-4)
        ev('Z', 'PRESS', p, ctrl=True); yield from w(4)
    # ------------------------------------------------------------------ C5 level slider marks the level as changed now
    import time as _t
    import time as _pt   # V611 (M): the one mechanism is B's overlay stamp ov.slider_t (perf_counter); C's S["level_t"] is gone
    S["ov"].slider_t = -10.0; wm.facegrab_level = 20; yield from w(2); t1 = S["ov"].slider_t
    chk("the Level slider stamps the overlay's slider_t (%.2f s ago), so the level gizmo shows" % (_pt.perf_counter() - t1), _pt.perf_counter() - t1 < 5 and t1 > 0)
    # ------------------------------------------------------------------ C4 the Options popover draws; look at it
    look(centre, 2.2 * H); yield from w(3)
    ok_call = False
    try:
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.call_panel(name="VIEW3D_PT_puppet_options", keep_open=True); ok_call = True
    except Exception as e: print("MT| call_panel", repr(e), flush=True)
    yield from w(4); shot("options_popover"); chk("Options popover opened by call_panel and drew (look at the picture)", ok_call)
    try: win.event_simulate(type='ESC', value='PRESS', x=100, y=100); yield from w(2)
    except Exception: pass
    # V611 (M16): the Elastic popover is gone (one slider in the header now)
    shot("header")
    # a real click on the header button (position measured in the picture of the 1500 x 900 test window)
    bp = (950, win.height - 94); mv(bp); yield from w(2); ev('LEFTMOUSE', 'PRESS', bp); yield from w(1); ev('LEFTMOUSE', 'RELEASE', bp); yield from w(5); shot("options_click")
    win.event_simulate(type='ESC', value='PRESS', x=bp[0], y=bp[1]); yield from w(2)
    print("MT| %s slice C result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
    import bend_test, f_test   # V611 (F2): the bend checks (BB_TEST=0 skips them) and the final-slice checks (F_TEST=0 skips them) run before the error / restart checks, which stay last
    last0_ = lambda PW_: __import__("p_test").start_last(PW_)   # V611 (R-S1): the error / restart checks run last, then p_test quits the window
    last_ = (lambda PW_: __import__("v611u_test").start(PW_, last0_)) if os.environ.get("U_TEST", "1") == "1" else last0_   # V611 (U/G/K): the polish checks (v611u_test) run after the final-slice checks, before the error / restart checks (U_TEST=0 skips them)
    f_ = (lambda PW_: f_test.start(PW_, last_)) if os.environ.get("F_TEST", "1") == "1" else last_
    if os.environ.get("BB_TEST", "1") == "1": bend_test.start(PW, f_)
    else: f_(PW)


def start(PW):
    g = _gen(PW)
    def run():
        try: next(g)
        except StopIteration: return None
        except Exception as e:
            import traceback; print("MT| FAIL C step error", repr(e), traceback.format_exc(), flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.15
    bpy.app.timers.register(run, first_interval=0.3)
