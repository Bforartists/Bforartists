"""look_test.py - v6.11 slice B window checks (LOOK). Runs after marry_test in the same window run when env LOOK_TEST is set (marry_test hands over in its last step).
Checks (prints MT| ok / FAIL, screenshots in MARRY_TEST folder, prefix <tag>_L_): Soft and Crisp (tight 0, 0.6, 1) on face, finger and a body patch; the whole hand lit in Full Body;
bendy sub-highlight at start / middle / end; one glyph per mode during a drag (and Fine); mode badge with the sidebar open and closed, and lit under Ctrl; level wedge at 0, 50, 90, 100 %
(100 % = Full body) and after setting wm.facegrab_level by script with nothing under the mouse."""
import bpy, os, re
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg, hand_bend as hb, look
# note: on a chain of bendy bones (body rigs) the skin point under the mouse may belong to the neighbour segment, so only tube_arm checks the place of the bend feedback

def start(PW, n, tag):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = S["rig"]; k = {}
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; B = lambda b: rig().pose.bones[b]; J = C.R.map["joints"]; FKM = C.R.map.get("fk", {})
    def pos(b, f=0.0): o = rig(); pb = B(b); return np.array(o.matrix_world @ (pb.matrix.translation * (1 - f) + pb.tail * f))
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT| L", "ok  " if ok else "FAIL", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def mv(p, **m): ev('MOUSEMOVE', 'NOTHING', p, **m)
    def shot(s):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "%s_L_%s.png" % (tag, s)))
    def lk(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def skin_at(p):
        P = S["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def hover(get, m={}): return [lambda: k.update(p=get()), lambda: mv((k["p"][0] + 2, k["p"][1]), **m), lambda: mv(k["p"], **m), lambda: None, lambda: None, lambda: None]
    W_ = [lambda: None] * 3
    names = S["scan"].names; H = float(np.ptp(S["ops"].P[:, 2])); vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
    jaw = next((x for x in names if "jaw" in x.lower()), None)
    bendy = sorted((b for b in rig().pose.bones if b.bone.bbone_segments > 1 and b.name in vg and "f_" not in b.name and "thumb" not in b.name), key=lambda b: -b.bone.length)
    bendy = next((b.name for b in bendy if "arm" in b.name.lower() and not b.name.endswith(".R")), bendy[0].name if bendy else None)
    limb = next((j for j in ("farm_L", "uarm_L") if j in FKM), None) or next((j for j in FKM if FKM[j].get("control") in rig().pose.bones), None)
    tipb = next((b.name for b in rig().pose.bones if b.name.startswith("DEF-f_index.03") and b.name.endswith(".L")), None)
    chin = (lambda: skin_at(S["ops"].world.read()[np.argmax(S["scan"].W[names.index(jaw)] - 0.01 * np.arange(S["ops"].world.N) / S["ops"].world.N)])) if jaw else None
    mid = None
    if bendy:   # V611 (F3): the bend checks aim at places of the whole bendy CHAIN (bend2), at skin the mouse can really hit
        import f_test as FT
        chb = FT.chain_of_bone(rig(), bendy); ray_, aim_ = FT.make_aim(S, win, a, r, sp, rig); mid = lambda: aim_(chb, 0.5, "middle")[0]
    steps = [lambda: print("MT| L start look checks on %s: jaw %s, finger tip %s, bendy %s, limb %s" % (tag, jaw, tipb, bendy, limb), flush=True), lambda: setattr(wm, "facegrab_body", False), lambda: setattr(wm, "facegrab_mode", 'MOVE'), lambda: setattr(wm, "facegrab_style", 'SOFT')]
    # ---- B1 / B2: styles on face, finger, body patch
    def styles(label, view, get, test):
        s_ = [view, lambda: None, lambda: None]
        for sty, t in (("SOFT", 0.6), ("CRISP", 0.0), ("CRISP", 0.6), ("CRISP", 1.0)):
            s_ += [(lambda a_, b_: lambda: (setattr(wm, "facegrab_style", a_), setattr(wm, "facegrab_tight", b_)))(sty, t)] + hover(get) + [lambda: None, (lambda l_: lambda: shot(l_))("%s_%s%s" % (label, sty.lower(), "" if sty == "SOFT" else "_t%d" % round(t * 10)))]
        return s_ + [lambda: chk("%s: style shows (lit: %s)" % (label, test()), test()), lambda: setattr(wm, "facegrab_style", 'SOFT')]
    if jaw:
        steps += styles("face", lambda: lk(pos(J["head"]["bone"], .5), 0.5 * H), chin, lambda: len(S["ov"].layers) > 0)
        steps += [lambda: setattr(wm, "facegrab_tight", 0.0), lambda: setattr(wm, "facegrab_style", 'CRISP'), lambda: chk("tight 0 = soft curve, tight 1 narrow edge: %s" % (look.style_params(),), look.style_params()[0] == 0.0), lambda: setattr(wm, "facegrab_tight", 1.0), lambda: chk("tight 1 edge width %.2f" % (look.style_params()[2] - look.style_params()[1]), look.style_params()[2] - look.style_params()[1] < 0.1), lambda: setattr(wm, "facegrab_style", 'SOFT'), lambda: setattr(wm, "facegrab_tight", 0.6)]
    if tipb: steps += [lambda: setattr(wm, "puppet_hands", 'CONTROLS')]   # V611 (M): with A's default puppet_hands = PUPPET a finger is left to the body solver and gets no skin highlight; this check is about the highlight of the finger control, so the direct grab is switched on for it
    if tipb: steps += styles("finger", lambda: lk(pos(tipb), 0.35 * H), lambda: skin_at(pos(tipb, .5)), lambda: len(S["ov"].layers) > 0 and bool(S["cands"]))
    if tipb: steps += [lambda: setattr(wm, "puppet_hands", 'PUPPET')] + hover(lambda: skin_at(pos(tipb, .5))) + [lambda: None, lambda: chk("default mode (PUPPET): a fingertip hovered gives a body joint hover, not a face grab control (hover %s, section %s, candidates %d)" % (C.hover, C.hover_sec, len([c for c in S["cands"] if c != fg.BODY])), not [c for c in S["cands"] if c != fg.BODY and S["scan"].names[c] in set(C.R.map.get("_finger_controls", ()))])]   # only the solver's own per-segment finger controls are left to the solver (R-S8: palm and master controls stay grabbable)   # V611 (M): back to the default; V611 (R): and the default mode's finger hover is checked, not only the CONTROLS one
    if limb:
        jb = J[limb]["bone"]; steps += styles("body", lambda: lk(pos(jb, .5), 1.2 * H), lambda: skin_at(pos(jb, .5)), lambda: C.hover_sec is not None or C.hover is not None)
    # ---- B3: the whole hand lights in Full Body
    if tipb:
        def hand_check():
            o = S.get("orph") or {}; w = o.get("hand_L"); who = S.get("orphan")
            if w is None: chk("full body hand: no hand_L patch (orphan %s)" % who, False); return
            fin = re.compile(r"(hand|palm|thumb|index|middle|ring|pinky|f_)", re.I); P = S["ops"].world; tot = lit = 0; ws = []
            for nm in P.names:
                a0, b0 = P.obj_of(nm); ob = bpy.data.objects[nm]
                if len(ob.data.vertices) != b0 - a0: continue
                for v in ob.data.vertices:
                    if not v.groups: continue
                    g = max(v.groups, key=lambda x: x.weight); gn = ob.vertex_groups[g.group].name
                    if gn.endswith(".L") and fin.search(gn) and g.weight > 0.5: tot += 1; lit += 1 if w[a0 + v.index] > 0.0 else 0; ws.append(float(w[a0 + v.index]))
            print("MT| L info hand weights quantiles 5/25/50/75:", np.percentile(ws, [5, 25, 50, 75]).round(2), "bone", J["hand_L"]["bone"], flush=True)
            chk("full body hand_L lit as %s: %d of %d hand and finger vertices lit (%.1f %%)" % (who, lit, tot, 100.0 * lit / max(tot, 1)), who == "hand_L" and tot > 0 and lit / tot > 0.95)
        steps += [lambda: setattr(wm, "facegrab_body", True), lambda: setattr(wm, "facegrab_style", 'SOFT'), lambda: lk(pos(tipb), 0.35 * H), lambda: None] + hover(lambda: skin_at(pos(tipb, .5))) + [lambda: shot("hand_fullbody_soft"), hand_check, lambda: setattr(wm, "facegrab_style", 'CRISP'), lambda: mv((k["p"][0] + 1, k["p"][1])), lambda: mv(k["p"]), lambda: None, lambda: None, lambda: shot("hand_fullbody_crisp"), lambda: setattr(wm, "facegrab_style", 'SOFT'), lambda: setattr(wm, "facegrab_body", False)]
    # ---- B4: bendy sub-highlight
    if bendy:   # V611 (F3): chain parts: start / middle / end of the whole chain and, where a second chain follows, the elbow; the label names the part, orange = the whole chain, blue = the part a drag changes (smaller)
        def b4(part, f):
            def go_():
                k.update(aim=aim_(chb, f, part))
            def check():
                bt = S.get("bend"); lbl = S["ov"].label; got = k["aim"][1]
                if got != part and ((part == "middle" and chb.m > 1) or (part == "elbow" and chb.next and chb.m > 1)): chk("bend %s: a skin point the mouse can hit gives that part (best: %s)" % (part, got), False); return   # V611 (R2-S8): not a skip
                if got != part: print("MT| L SKIPPED bend %s: no skin point the mouse can hit gives that part on this mesh (best: %s)" % (part, got), flush=True); return
                ora = int((bt.chain_W > 0.05).sum()) if bt is not None else 0; blu = int((bt[2] > 0.05).sum()) if bt is not None else 0
                if bt is None or not lbl: print("MT| L info bend %s EMPTY label: ray %s, body mode %s, level %s, hands %s, mouse %s" % (part, ray_(k["p"]), wm.facegrab_body, S.get("level"), wm.puppet_hands, k["p"]), flush=True)
                chk("bend %s: label %r, bone orange + blue sub-highlight (chain skin %d points orange, %d blue, blue smaller, layers %d)" % (part, lbl, ora, blu, len(S["ov"].layers)), bt is not None and bt.part == part and part in lbl and S["ov"].sub is not None and len(S["ov"].layers) > 0 and 0 < blu < ora)
            return [go_] + hover(lambda: k["aim"][0]) + [lambda: None, (lambda nm_: lambda: shot("bend_" + nm_))(part), check]
        steps += [lambda: setattr(wm, "facegrab_mode", 'BEND'), lambda: lk(FT.chain_at(rig(), chb, .5), 0.9 * H), lambda: None, lambda: None]
        for part, f in (("start", 0.27 if chb.prev else 0.12), ("middle", 0.5), ("end", 0.73 if chb.next else 0.88)) + ((("elbow", 1.0),) if chb.next else ()): steps += b4(part, f)
        steps += [lambda: setattr(wm, "facegrab_mode", 'MOVE')]
    # ---- B5: one glyph per mode during a drag, plus Fine
    tgt = chin if jaw else mid
    if tgt:
        steps += [lambda: lk(pos(J["head"]["bone"], .5), 0.5 * H) if jaw else lk(pos(bendy, .5), 0.9 * H), lambda: None, lambda: None]
        for mode, fine in (("MOVE", False), ("ROTATE", False), ("SCALE", False), ("BEND", False), ("TWIST", False), ("MOVE", True)):
            nm = mode.lower() + ("_fine" if fine else "")
            steps += [(lambda m_, f_: lambda: (setattr(wm, "facegrab_mode", m_), setattr(wm, "facegrab_fine", f_)))(mode, fine)] + hover(tgt) + [lambda: ev('LEFTMOUSE', 'PRESS', k["p"])] + [(lambda q: lambda: mv((k["p"][0] + 8 * q, k["p"][1] + 5 * q)))(q) for q in range(1, 7)] + [lambda: None, lambda: None, (lambda nm_: lambda: shot("glyph_" + nm_))(nm), (lambda nm_: lambda: chk("drag line (no glyph at the pointer) drawn during the %s drag (drag %s)" % (nm_, "running" if (S["ops"].dr or C.drag is not None) else "NOT started"), bool(S["ops"].dr) or C.drag is not None or (nm_ == "bend" and tgt is not mid)))(nm), lambda: ev('ESC', 'PRESS', k["p"]), lambda: None, lambda: mv(k["p"])]   # V611 (R): the glyph check could not fail before (it said True); the pointer glyph is gone (P2), the check is now that the drag runs
        steps += [lambda: setattr(wm, "facegrab_mode", 'MOVE'), lambda: setattr(wm, "facegrab_fine", False)]
    # ---- B6: the badge, sidebar open and closed, lit under Ctrl
    def badge_check(label):
        right, top, nav = look.corner(bpy.context, a, r); chk("badge %s: right %.0f top %.0f nav %.0f inside the view (width %d, height %d)" % (label, right, top, nav, r.width, r.height), 0 < right <= r.width and 0 < top <= r.height)
    steps += [lambda: lk(S["ops"].P.mean(axis=0), 1.6 * H), lambda: None, lambda: setattr(sp, "show_region_ui", True), lambda: None, lambda: None] + W_ + [lambda: mv((r.x + 300, r.y + 300)), lambda: None, lambda: None, lambda: shot("badge_sidebar_open"), lambda: badge_check("sidebar open")]
    steps += [lambda: mv((r.x + 300, r.y + 300), ctrl=True), lambda: None, lambda: None, lambda: shot("badge_lit_ctrl"), lambda: chk("badge lit under Ctrl (mode %s)" % wm.facegrab_mode, look.badge_lit(S) and wm.facegrab_mode == 'ROTATE'), lambda: mv((r.x + 301, r.y + 300)), lambda: None]
    steps += [lambda: setattr(sp, "show_region_ui", False), lambda: None, lambda: None, lambda: mv((r.x + 300, r.y + 300)), lambda: None, lambda: None, lambda: shot("badge_sidebar_closed"), lambda: badge_check("sidebar closed"), lambda: setattr(sp, "show_region_ui", True), lambda: None]
    # ---- B7: the level wedge
    if jaw:
        for lv, nm in ((0, "0"), (50, "50"), (90, "90"), (100, "100_fullbody")):
            steps += [lambda: lk(pos(J["head"]["bone"], .5), 0.5 * H)] + hover(chin) + [(lambda v_: lambda: setattr(wm, "facegrab_level", v_))(lv), lambda: None, lambda: None, (lambda nm_: lambda: shot("level_" + nm_))(nm), (lambda v_: lambda: chk("level %d %%: gizmo up (slider %s, held %s)" % (v_, S["ov"].slider, S.get("level")), S["ov"].slider is not None and S.get("level") is not None))(lv)]
    steps += [lambda: lk(S["ops"].P.mean(axis=0), 2.2 * H), lambda: mv((r.x + 200, r.y + 400)), lambda: None, lambda: None, lambda: None, lambda: setattr(S["ov"], "slider_t", -10.0), lambda: setattr(wm, "facegrab_level", 30.0), lambda: None, lambda: None, lambda: shot("level_by_script"),
              lambda: chk("level set by script with nothing under the mouse: gizmo up (slider %s share %s)" % (S["ov"].slider, S["ov"].share), S["ov"].slider is not None and S["ov"].share is not None and abs(S["ov"].share - 0.3) < 1e-6 and __import__("time").perf_counter() - S["ov"].slider_t < 2.0)]
    steps += [lambda: print("MT| %s look result %d ok, %d failed (cumulative with the marry checks)" % (tag, n["ok"], n["bad"]), flush=True), lambda: __import__("m_test").start(PW)]   # V611 (M): hand on to the merge checks (m_test), which hand on to the slice C checks (they quit the window)
    it = iter(steps)
    def run():
        f = next(it, None)
        if f is None: return None
        try: f()
        except Exception as e: chk("step error " + repr(e), False)
        return 0.15
    bpy.app.timers.register(run, first_interval=0.3)
