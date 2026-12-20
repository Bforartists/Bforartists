"""v611l_test.py - V611 (L-1): the Crisp outline. Run alone: L_ONLY=1 (l.sh). Hover scenes: a face patch (jaw), a body section (forearm), a hand in Full Body, a bend chain with its blue part.
Each scene is shot in Soft once and in Crisp at Tightness 0, 0.6 and 1 (UI scale 1.0), and in Soft / Crisp 0.6 at UI scale 1.5: screens/L_<rig>_<scene>_<style>_t<tight>_s<scale>.png.
Pixel check: the Crisp picture has outline-coloured pixels (the patch colour at full strength, a thin ring) that the Soft picture of the same scene does not have."""
import bpy, os
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg


def _gen(PW, then):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; tag = os.environ.get("MARRY_TAG", "rig"); n = dict(ok=0, bad=0)
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; SS = C.R.S; names = list(SS.names); H = float(C.R.height_world); prefs = bpy.context.preferences.view
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", "L:", t, flush=True)
    def info(t): print("MT| info L:", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=int(p[0]), y=int(p[1]), **m)
    def J(jn): C.dirty = True; return C.joint_positions()[SS.idx[jn]].copy()
    def wait(k=3):
        for _ in range(k): yield
    def look(p, dist):
        sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)
        except Exception: pass
    def skin_here(p):
        P = S["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def settle(q, k=14):
        ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1] + 1)); yield from wait(3); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(k)
    def shot(nm):
        path = os.path.join(os.environ["MARRY_TEST"], "L_%s_%s.png" % (tag, nm))
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=path)
        im = bpy.data.images.load(path); im.colorspace_settings.name = "Non-Color"; w, h = im.size; px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4); bpy.data.images.remove(im); return px
    isR = lambda x: ("Right" in x) or x.endswith("_R") or x.endswith(".R")
    handR = next((x for x in names if isR(x) and (x.endswith("RightHand") or x == "hand_R")), None); farmR = next((x for x in names if isR(x) and (x.endswith("RightForeArm") or x == "farm_R")), None)
    while not S.get("ready"): yield
    yield from wait(3)
    w_ = (r.x + 300, r.y + r.height // 2); ev('MOUSEMOVE', 'NOTHING', w_); yield from wait(2); ev('LEFTMOUSE', 'PRESS', w_); yield from wait(2); ev('LEFTMOUSE', 'RELEASE', w_); yield from wait(4)
    names_fg = list(S["scan"].names); jaw = next((x for x in names_fg if "jaw" in x.lower()), None)
    scenes = []
    if jaw: scenes.append(("jaw", lambda: (J("head") if "head" in SS.idx else np.mean(C.joint_positions(), axis=0), 0.45 * H), lambda: skin_here(S["ops"].world.read()[int(np.argmax(S["scan"].W[names_fg.index(jaw)]))]), dict(body=False, mode='MOVE')))
    if farmR and handR: scenes.append(("forearm", lambda: (J(farmR), 0.8 * H), lambda: skin_here((J(farmR) + J(handR)) / 2), dict(body=False, mode='MOVE')))
    if handR: scenes.append(("hand_fullbody", lambda: (J(handR), 0.5 * H), lambda: skin_here(J(handR)), dict(body=True, mode='MOVE')))
    import f_test as FT
    vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
    bendy = sorted((b for b in rig().pose.bones if b.bone.bbone_segments > 1 and b.name in vg and "f_" not in b.name and "thumb" not in b.name), key=lambda b: -b.bone.length)
    if bendy:
        chb = FT.chain_of_bone(rig(), bendy[0].name); ray_, aim_ = FT.make_aim(S, win, a, r, sp, rig)
        scenes.append(("bend", lambda: (FT.chain_at(rig(), chb, .5), 0.9 * H), lambda: aim_(chb, 0.5, "middle")[0], dict(body=False, mode='BEND')))
    import look as LK
    variants = [("soft", 0.6, 1.0, True), ("soft", 0.6, 1.0, False), ("crisp", 0.0, 1.0, True), ("crisp", 0.6, 1.0, True), ("crisp", 0.6, 1.0, False), ("crisp", 1.0, 1.0, True), ("soft", 0.6, 1.5, True), ("crisp", 0.6, 1.5, True), ("crisp", 0.6, 1.5, False)]   # same-scale shots stay together (a change of the UI scale re-lays out the regions)
    for sname, loc, aim, st in scenes:
        shots = {}
        for style, tight, uis, ol in variants:
            LK.OUTLINE[0] = ol; prefs.ui_scale = uis; wm.facegrab_style = 'SOFT' if style == "soft" else 'CRISP'; wm.facegrab_tight = tight; wm.facegrab_body = st["body"]; wm.facegrab_mode = st["mode"]; yield from wait(14)
            p0, dist = loc(); look(p0, dist); yield from wait(6); q = aim(); yield from settle(q, 16)
            shots[(style, tight, uis, ol)] = shot("%s_%s_t%.1f_s%.1f%s" % (sname, style, tight, uis, "" if ol else "_noline"))
        LK.OUTLINE[0] = True
        for uis in (1.0, 1.5):
            on = shots[("crisp", 0.6, uis, True)]; off = shots[("crisp", 0.6, uis, False)]
            hh = min(on.shape[0], off.shape[0]); diff = np.abs(on[:hh] - off[:hh]).sum(axis=2) > 0.15; nd = int(diff.sum())
            sd = 0
            if uis == 1.0: s1_, s2_ = shots[("soft", 0.6, 1.0, True)], shots[("soft", 0.6, 1.0, False)]; h2_ = min(s1_.shape[0], s2_.shape[0]); sd = int((np.abs(s1_[:h2_] - s2_[:h2_]).sum(axis=2) > 0.15).sum())
            info("%s UI scale %.1f: pixels the outline adds in Crisp %d; in Soft %d" % (sname, uis, nd, sd))
            chk("%s at UI scale %.1f: Crisp has outline pixels on the patch border that Crisp without the line does not (%d) and Soft has none (%d)" % (sname, uis, nd, sd), nd > 60 and sd == 0)
    # ---- S5: the outline shader on a synthetic mesh, off screen: a ramp patch (weight 0 -> 1: its 0.5 contour is a line as long as the patch is high) next to a patch whose weight is exactly 0.5 everywhere (V611 S5: the whole triangle was painted)
    import gpu
    from gpu_extras.batch import batch_for_shader
    from mathutils import Matrix
    W_, H_ = 360, 220
    def quad(x0, y0, x1, y1, w0, w1):
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y0), (x1, y1), (x0, y1)]; ws = [w0, w1, w1, w0, w1, w0]
        return [(x, y, 0.0) for x, y in pts], [(1.0, 0.5, 0.0, w) for w in ws]
    pa, ca = quad(20, 20, 180, 200, 0.0, 1.0); pb, cb = quad(200, 20, 340, 200, 0.5, 0.5)   # ramp 160 x 180 px; flat 140 x 180 px
    def render(guard=True, line=None, gain=0.0):
        sh = LK.weight_shader(guard); off = gpu.types.GPUOffScreen(W_, H_)
        try:
            with off.bind():
                fb = gpu.state.active_framebuffer_get(); fb.clear(color=(0.0, 0.0, 0.0, 0.0)); gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('NONE')
                mvp = Matrix(((2.0 / W_, 0, 0, -1.0), (0, 2.0 / H_, 0, -1.0), (0, 0, 1, 0), (0, 0, 0, 1)))
                for pos, col in ((pa, ca), (pb, cb)):
                    b = batch_for_shader(sh, 'TRIS', {"pos": pos, "color": col}); sh.bind(); LK.set_style(sh, gain, 1.0, mvp, line=line); b.draw(sh)
                buf = fb.read_color(0, 0, W_, H_, 4, 0, 'FLOAT'); px = np.array(buf.to_list(), dtype=np.float32).reshape(H_, W_, 4)
        finally: off.free(); gpu.state.blend_set('NONE')
        al = px[..., 3]; return float(al[:, :190].sum()), float(al[:, 190:].sum()), px
    wm.facegrab_style = 'CRISP'; wm.facegrab_tight = 0.6; LK.OUTLINE[0] = True
    try:
        res_ = {}
        for uis in (1.0, 1.5):
            prefs.ui_scale = uis; yield from wait(14); sysp = bpy.context.preferences.system
            res_[uis] = render(); info("S5 UI scale %.1f (system.ui_scale %.2f, pixel_size %s): line coverage on the ramp patch %.0f (a %.0f px long contour x %.2f px wide = %.0f), on the flat 0.5 patch %.1f" % (uis, sysp.ui_scale, sysp.pixel_size, res_[uis][0], 180, 1.5 * sysp.ui_scale * sysp.pixel_size, 180 * 1.5 * sysp.ui_scale * sysp.pixel_size, res_[uis][1]))
            exp_ = 180.0 * 1.5 * sysp.ui_scale * sysp.pixel_size
            chk("S5 the Crisp line at UI scale %.1f is %.1f px wide: coverage %.0f against contour length x width %.0f (0.8 .. 1.25 x), flat 0.5 patch %.1f (a filled patch would be ~25000)" % (uis, 1.5 * sysp.ui_scale * sysp.pixel_size, res_[uis][0], exp_, res_[uis][1]), 0.8 * exp_ <= res_[uis][0] <= 1.25 * exp_ and res_[uis][1] < 5.0)   # V611 (S5): measured against the perimeter, not "some pixels differ"
            if uis == 1.0:
                cov_half = render(line=0.4)[0]
                chk("S5 the line follows the fill's own factor (hover fade x tint strength x gizmo opacity): 0.4 gives %.2f of the full line (0.4 +- 0.06)" % (cov_half / max(res_[1.0][0], 1e-6)), 0.34 <= cov_half / max(res_[1.0][0], 1e-6) <= 0.46)
                ng = render(guard=False); chk("S5 control: the shader WITHOUT the zero-gradient guard (the old one) paints the flat 0.5 patch (coverage %.0f of ~25200): the check above can fail" % ng[1], ng[1] > 5000.0)
        chk("S5 the line is wider at UI scale 1.5 (coverage ratio %.2f: 1.5 expected, 1.15 .. 1.7 accepted: the 2 x 2 pixel derivatives blur thin lines, the absolute widths above are the real check)" % (res_[1.5][0] / max(res_[1.0][0], 1e-6)), 1.15 <= res_[1.5][0] / max(res_[1.0][0], 1e-6) <= 1.7)
        px_ = render()[2]; img = bpy.data.images.new("S5_offscreen", W_, H_, alpha=True)   # the picture: coverage as grey (ramp patch left with its line, flat patch right must stay black)
        img.pixels = np.dstack([px_[..., 3], px_[..., 3], px_[..., 3], np.ones_like(px_[..., 3])]).ravel().tolist(); img.filepath_raw = os.path.join(os.environ["MARRY_TEST"], "L_%s_S5_offscreen.png" % tag); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    except Exception as e_:
        import traceback; chk("S5 the off-screen outline check ran without an error (%r %s)" % (e_, traceback.format_exc()[-400:]), False)
    prefs.ui_scale = 1.0; wm.facegrab_style = 'SOFT'; wm.facegrab_body = False; wm.facegrab_mode = 'MOVE'
    print("MT| %s L result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True)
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
                    import traceback; print("MT| FAIL L step error", repr(e), traceback.format_exc(), flush=True)
                    try: then(PW)
                    except Exception: bpy.ops.wm.quit_blender()
                    return None
                return 0.12
            bpy.app.timers.register(run, first_interval=0.3); return None
        if w["n"] > 600: print("MT| FAIL scan never finished", flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.2
    bpy.app.timers.register(wait, first_interval=0.3)
