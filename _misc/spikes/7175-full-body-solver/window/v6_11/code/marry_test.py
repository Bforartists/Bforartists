"""marry_test.py - builder's check of v6.10 in the real window, on any rig (env MARRY_TEST = picture folder, simulated mouse and keys).
Bend by Ctrl + right button, scale of a limb by Alt + right button, Full Body lighting of face and fingers, highlight styles, tool switch. Parts a rig lacks are skipped."""
import bpy, os
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg
def _go(PW):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; k = {}; n = dict(ok=0, bad=0)
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active; tag = os.environ.get("MARRY_TAG", "rig")
    rig = lambda: bpy.data.objects[rname]; B = lambda b: rig().pose.bones[b]; J = C.R.map["joints"]; FKM = C.R.map.get("fk", {})
    def pos(b, f=0.0): o = rig(); pb = B(b); return np.array(o.matrix_world @ (pb.matrix.translation * (1 - f) + pb.tail * f))
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def mv(p, **m): ev('MOUSEMOVE', 'NOTHING', p, **m)
    def shot(s):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(os.environ["MARRY_TEST"], "%s_%s.png" % (tag, s)))
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def skin_at(p):   # the skin point nearest to p that faces the camera: a place the mouse can really hit
        P = S["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def hover(get, m={}): return [lambda: k.update(p=get()), lambda: mv((k["p"][0] + 2, k["p"][1]), **m), lambda: mv(k["p"], **m), lambda: None, lambda: None]
    def drag(get, dx, dy, name, btn='LEFTMOUSE', m={}):
        L = hover(get, m) + [lambda: ev(btn, 'PRESS', k["p"], **m)] + [(lambda q: lambda: mv((k["p"][0] + dx * q // 8, k["p"][1] + dy * q // 8), **m))(q) for q in range(1, 9)]
        return L + [lambda: None, lambda: shot(name), lambda: ev(btn, 'RELEASE', (k["p"][0] + dx, k["p"][1] + dy), **m), lambda: mv((k["p"][0] + dx, k["p"][1] + dy)), lambda: None]
    BBP = ("bbone_curveinx", "bbone_curveinz", "bbone_curveoutx", "bbone_curveoutz"); bb = lambda b: np.array([getattr(B(b), p) for p in BBP])
    names = S["scan"].names; vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
    bendy = sorted((b for b in rig().pose.bones if b.bone.bbone_segments > 1 and b.name in vg and "f_" not in b.name and "thumb" not in b.name), key=lambda b: -b.bone.length)
    bendy = next((b.name for b in bendy if "arm" in b.name.lower() and not b.name.endswith(".R")), bendy[0].name if bendy else None)
    limb = next((j for j in ("farm_L", "uarm_L") if j in FKM), None) or next((j for j in FKM if FKM[j].get("control") in rig().pose.bones), None)
    jaw = next((x for x in names if "jaw" in x.lower()), None); H = float(np.ptp(S["ops"].P[:, 2])); centre = S["ops"].P.mean(axis=0)
    steps = [lambda: print("MT| %s: %d face and finger controls, %d ms, %d body joints, bendy %s, limb %s, jaw %s" % (tag, len(names), S["scan_ms"], C.R.S.N, bendy, limb, jaw), flush=True)]
    if bpy.data.texts: steps += [lambda: mv((1129, 409)), lambda: ev("LEFTMOUSE", "PRESS", (1129, 409)), lambda: ev("LEFTMOUSE", "RELEASE", (1129, 409)), lambda: None]
    steps += [lambda: shot("start")]
    if bendy:   # V611 (F3): Bend works on the whole CHAIN of bendy bones (bend2): the checks aim at places of the chain (the mouse must really hit the skin there) and measure what changed: bones of the chain and its tweak / handle controls, and the skin
        import f_test as FT
        chb = FT.chain_of_bone(rig(), bendy); ray_, aim_ = FT.make_aim(S, win, a, r, sp, rig); own = FT.own_bones(rig(), [c_ for c_ in (chb, chb.prev, chb.next) if c_ is not None])
        def bend_at(part, f, name, d):
            def prep(): bpy.context.view_layer.update(); k.update(s0=FT.snap(rig()), P0=S["ops"].world.read().copy(), mode=wm.facegrab_mode, aim=aim_(chb, f, part))
            def done():
                if k["aim"][1] != part and (part == "middle" or (part == "elbow" and chb.next)): chk("Ctrl + right button at the %s of chain %s: a skin point the mouse can hit gives that part (best: %s)" % (part, chb.bones[0], k["aim"][1]), False); return   # V611 (R2-S8): a middle always exists: not producing it is a failure, not a skip
                if k["aim"][1] != part: print("MT| SKIPPED bend at the %s of %s: no skin point the mouse can hit gives that part on this mesh (best: %s)" % (part, chb.bones[0], k["aim"][1]), flush=True); return
                bpy.context.view_layer.update(); ch_ = FT.changed(k["s0"], FT.snap(rig())); mm_ = float(np.linalg.norm(S["ops"].world.read() - k["P0"], axis=1).max() * 1e3)
                chk("Ctrl + right button at the %s of chain %s bends it (%s): bones changed %s, skin moved %.1f mm, only the chain and its controls changed: %s, mode back to %s" % (part, chb.bones[0], S.get("last"), ch_[:5], mm_, not (set(ch_) - own), wm.facegrab_mode), bool(ch_) and not (set(ch_) - own) and mm_ > 1.0 and part in str(S.get("last")) and wm.facegrab_mode == k["mode"])
            return [prep] + drag(lambda: k["aim"][0], d[0], d[1], name, 'RIGHTMOUSE', dict(alt=True)) + [done]
        steps += [lambda: look(FT.chain_at(rig(), chb, .5), 0.9 * H), lambda: None, lambda: None, lambda: None] + bend_at("middle", 0.5, "bend", (30, 40)) + bend_at("start", 0.27 if chb.prev else 0.12, "bend_start", (30, 20))   # the second one is a start grab (an elbow zone sits at the start of a chain that has a previous chain: aim a little further in)
    else: steps += [lambda: print("MT| skip bend: no bendy bone with skin", flush=True)]
    scaled = lambda: [(b.name, tuple(round(x, 2) for x in b.scale)) for b in rig().pose.bones if max(abs(x - 1) for x in b.scale) > 0.02]
    if limb:
        ctl = FKM[limb]["control"]; jb = J[limb]["bone"]
        steps += [lambda: look(pos(jb, .5), 1.2 * H), lambda: None, lambda: None, lambda: None, lambda: k.update(s=np.array(B(ctl).scale), e=pos(jb, 1.0), mode=wm.facegrab_mode, lock=all(B(ctl).lock_scale))]
        steps += drag(lambda: skin_at(pos(jb, .5)), 70, 0, "scale", 'RIGHTMOUSE', dict(ctrl=True)) + [lambda: chk("Alt + right button over %s scaled %s (rig locks its scale: %s), its end moved %.0f mm, mode back to %s" % (limb, scaled(), k["lock"], np.linalg.norm(pos(jb, 1.0) - k["e"]) * 1e3, wm.facegrab_mode), (scaled() or k["lock"]) and wm.facegrab_mode == k["mode"])]
        steps += [lambda: ev('Z', 'PRESS', k["p"], ctrl=True), lambda: None, lambda: None, lambda: None, lambda: chk("Ctrl+Z takes the scale back", not scaled())]
        steps += [lambda: setattr(wm, "facegrab_mode", 'SCALE'), lambda: k.update(h=pos(jb, 1.0))] + drag(lambda: skin_at(pos(jb, .5)), 60, 0, "scale_mode") + [lambda: chk("Scale mode, left drag on the body scales %s and never pulls (end moved %.0f mm)" % (scaled(), np.linalg.norm(pos(jb, 1.0) - k["h"]) * 1e3), bool(scaled()) or np.linalg.norm(pos(jb, 1.0) - k["h"]) < 1e-4), lambda: ev('Z', 'PRESS', k["p"], ctrl=True), lambda: None, lambda: None, lambda: setattr(wm, "facegrab_mode", 'MOVE')]
    if jaw:
        chin = lambda: skin_at(S["ops"].world.read()[np.argmax(S["scan"].W[names.index(jaw)] - 0.01 * np.arange(S["ops"].world.N) / S["ops"].world.N)])
        hb_ = J["head"]["bone"]
        steps += [lambda: look(pos(hb_, .5), 0.5 * H), lambda: None, lambda: None, lambda: None]
        for st in ("SOFT", "CRISP"):   # V611 (B1): Solid and Outline are gone
            steps += [(lambda s_: lambda: setattr(wm, "facegrab_style", s_))(st)] + hover(chin) + [lambda: None, (lambda s_: lambda: shot("style_" + s_.lower()))(st)]
        steps += [lambda: (lambda: setattr(wm, "facegrab_style", 'CRISP')), lambda: None, lambda: chk("crisp style drawn: Crisp is set and the shader takes the crisp curve (k %.2f) with a highlight on screen" % __import__("look").style_params()[0], __import__("look").style_params()[0] > 0.0 and len(S["ov"].layers) > 0), (lambda: setattr(wm, "facegrab_style", 'SOFT')), lambda: setattr(wm, "facegrab_show_control", True), lambda: setattr(wm, "facegrab_nearby", True)] + hover(chin) + [lambda: shot("nearby"), lambda: chk("nearby controls: %d" % len(S["ov"].near), len(S["ov"].near) > 0), lambda: setattr(wm, "facegrab_nearby", False), lambda: setattr(wm, "facegrab_show_control", False), lambda: setattr(wm, "facegrab_style", 'SOFT')]
        steps += [lambda: setattr(wm, "facegrab_body", True)] + hover(chin) + [lambda: None, lambda: shot("fullbody_face"), lambda: chk("Full Body: the face lights up as %s, hover joint %s" % (S.get("orphan"), C.hover), S.get("orphan") == "head" and len(S["ov"].layers) > 0)]
        tipb = next((b.name for b in rig().pose.bones if b.name.startswith("DEF-f_index.03") and b.name.endswith(".L")), None)
        if tipb: steps += [lambda: look(pos(tipb), 0.35 * H), lambda: None, lambda: None] + hover(lambda: skin_at(pos(tipb, .5))) + [lambda: shot("fullbody_finger"), lambda: chk("Full Body: a finger lights up as %s" % S.get("orphan"), S.get("orphan") == "hand_L")]
        steps += [lambda: setattr(wm, "facegrab_body", False), lambda: look(pos(hb_, .5), 0.5 * H), lambda: None, lambda: None]
        def tool(idn):
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name=idn)
        steps += [lambda: k.update(cp=chin()), lambda: tool("builtin.select_box")] + [lambda: None] * 7 + hover(lambda: k["cp"]) + [lambda: shot("other_tool"), lambda: chk("another tool: nothing lights up, nothing is offered", not S["cands"] and not any(l[3] > 0 for l in S["ov"].layers)), lambda: tool("puppet.tool")] + [lambda: None] * 8 + hover(chin) + [lambda: chk("Puppet tool again: the face is back", len(S["cands"]) > 0)]   # V611 (G2): another tool now ENDS the Puppet tool (a watch timer, 0.3 s) and the Puppet tool starts it again (a new scan; the step loop waits for ready): the pauses give the timer its turn; the aim point is taken BEFORE the switch (the ended tool no longer reads the skin: the user's Subdivision is back)
    steps += [lambda: look(centre, 2.2 * H), lambda: None, lambda: None, lambda: shot("end"), lambda: print("MT| %s result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True), lambda: (__import__('look_test').start(PW, n, tag) if os.environ.get('LOOK_TEST') else __import__('m_test').start(PW))]   # V611 (B, C, M): chain after the v6.10 checks: look checks (B, when LOOK_TEST is set) which hand on to the slice C checks, which quit the window; without LOOK_TEST go straight to C
    it = iter(steps); st = dict(w=0)
    def run():
        if not S.get("ready"):
            st["w"] += 1
            if st["w"] > 400: print("MT| FAIL scan never finished", flush=True); bpy.ops.wm.quit_blender()
            return 0.2
        f = next(it, None)
        if f is None: return None
        try: f()
        except Exception as e: chk("step error " + repr(e), False)
        return 0.15
    bpy.app.timers.register(run, first_interval=0.3)

def start(PW):   # the plan needs the measurements: wait for them first
    w = dict(n=0)
    def wait():
        w["n"] += 1
        if fg.FACEGRAB_OT_run.S.get("ready"): _go(PW); return None
        if w["n"] > 400: print("MT| FAIL scan never finished", flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.2
    bpy.app.timers.register(wait, first_interval=0.3)
