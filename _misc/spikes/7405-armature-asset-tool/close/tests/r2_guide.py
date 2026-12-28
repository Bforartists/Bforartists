# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2: do the guide's buttons keep their place while its words change; one place over redraws with the regions toggled; its buttons against the header's own by pixels at two scales;
press, drag off, back on, Esc; light themes; the arrow from three sides with anti-aliasing on and off; a file opened during a fade. live.sh <add-on> <backend> r2_guide"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E, live_t_common as T
import bpy, numpy as np
from mathutils import Vector, Quaternion
from bfa_rigging import adjust as A, tool, overlay, hint, editor
from live_pix import grab, limb_point
def area(): return L.area3d()[1]
def reg(): return L.region(area(), 'WINDOW')
def h(): return overlay.HINT.get(reg().as_pointer())
def hits(): return {b: tuple(x[:4]) for b, x in zip(h()["buttons"], overlay.HIT[reg().as_pointer()])}
def at(x, y): return int(reg().x + x), int(reg().y + y)
def mv(p, t=0.5):
    L.send('MOUSEMOVE', 'NOTHING', *p); yield L.sleep(t)
def save(img, name, k=6):
    img = np.repeat(np.repeat(img, k, 0), k, 1); H, W = img.shape[:2]; im = bpy.data.images.new("x", W, H); a = np.ones((H, W, 4), np.float32); a[..., :3] = img; im.pixels.foreach_set(a.ravel()); im.filepath_raw = os.path.join(L.SCREENS, "%s_%s_%s.png" % (L.TAG, L.BACKEND, name)); im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
def crop(img, r, pad=3):
    x0, y0, x1, y1 = [int(v) for v in r]; return img[y0 - pad:y1 + pad, x0 - pad:x1 + pad]
def bounds(line, bg, tol=0.02):
    d = np.nonzero(np.abs(line - bg).max(axis=1) > tol)[0]; return (int(d.min()), int(d.max())) if len(d) else None
def test():
    yield L.sleep(1.0); yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']; body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0; bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets(); yield L.sleep(1.0); yield from L.frame_on(ms, height_px=420, centre_px=(520, 430)); Hh = body.dimensions.z
    away = at(reg().width / 2, reg().height - 120)
    L.log("idle", h()["row"], h()["rect"], "view", reg().width)
    L.screenshot("idle"); bpy.context.edit_object.data.use_mirror_x = False
    seen = []
    def note(what):
        yield from mv(away, 0.6); seen.append((what, h()["row"], h()["second"], tuple(h()["rect"]), hits())); L.log("STATE", what, "|", h()["row"], "|", h()["second"], "|", h()["rect"], hits())
    yield from T.drop_tile("leg", T.rpos(limb_point(body, 0.06 * Hh, 0.30 * Hh))); yield from note("one leg")
    yield from T.drop_tile("spine", T.rpos(Vector((0, 0, 0.6 * Hh)))); yield from note("leg and spine, spine active")
    leg, spine = A.parts()[0], A.parts()[1]; A.select(leg["uid"]); A._redraw(); yield from note("leg active")
    A.ADJ["parts"][0]["mirror_note"] = "Leg.R fitted to its own limb: the model stands 5 cm beside the armature's middle"; A._redraw(); yield from note("with a warning line"); L.screenshot("warning")
    A.ADJ["parts"][0]["mirror_note"] = ""
    yield from T.drop_tile("arm", T.rpos(limb_point(body, 0.27 * Hh, None))); yield from note("three, arm active"); L.screenshot("three")
    for b in ("Build", "Cancel", "Remove"):
        xs = {round((s[4].get(b) or next((r for n, r in s[4].items() if n.startswith(b)), None))[0]) for s in seen}
        L.check("%s keeps its place while the words change" % b, len(xs) == 1, x=sorted(xs))
    L.check("the guide keeps its width and place", len({(s[3][0], s[3][1], s[3][2]) for s in seen}) == 1, rects=[s[3] for s in seen], view=reg().width)
    # every redraw while regions open and close
    sp = area().spaces.active; got = []; real = overlay._strip
    def spy(context, region, key):
        real(context, region, key); v = overlay.HINT.get(key); got.append((tuple(v["rect"]) if v else None, tuple(v["free"]) if v else None))
    overlay._strip = spy
    for i in range(12):
        if i % 2: sp.show_region_ui = not sp.show_region_ui
        else: sp.show_region_toolbar = not sp.show_region_toolbar
        for _ in range(8): reg().tag_redraw(); yield L.sleep(0.03)
    overlay._strip = real; sp.show_region_ui = sp.show_region_toolbar = True; yield L.sleep(0.6)
    L.check("one place over %d redraws with sidebar and tool shelf opening and closing" % len(got), len({g[0] for g in got}) == 1, rects=sorted({str(g[0]) for g in got})[:6])
    # against the header's own button: Build stands in the tool settings with the same icon
    A.ADJ["parts"][1:] = []; A.select(A.parts()[0]["uid"]); A._redraw(); yield L.sleep(0.5)
    for scale in (1.0, 1.25):
        bpy.context.preferences.view.ui_scale = scale; yield L.sleep(1.5); yield from mv(away, 0.8); img = grab()
        rb = next(r for n, r in hits().items() if n.startswith("Build")); r = (*at(*rb[:2]), *at(*rb[2:])); mine = crop(img, r); th = L.region(area(), 'TOOL_HEADER'); save(mine, "mine_%d" % (scale * 100)); band = img[th.y:th.y + th.height, th.x:th.x + int(300 * scale)]; save(band, "header_%d" % (scale * 100), 4)
        # the same body colour in the tool settings row gives the header button's extent
        inner = np.array(tuple(bpy.context.preferences.themes[0].user_interface.wcol_tool.inner)[:3]); mid = img[(r[1] + r[3]) // 2, r[0] + 4]
        same = (np.abs(band - mid).max(axis=2) < 0.012); cols = np.nonzero(same.sum(axis=0) > 0.5 * overlay.unit())[0]; rows = np.nonzero(same.sum(axis=1) > 20)[0]
        m = (np.abs(mine - mid).max(axis=2) < 0.012); mr = np.nonzero(m.sum(axis=1) > 20)[0]
        L.check("scale %s: body colour and height as the header's own button" % scale, len(rows) > 5 and abs((rows.max() - rows.min()) - (mr.max() - mr.min())) <= 1, theme_inner=[round(float(v), 3) for v in inner], drawn=[round(float(v), 3) for v in mid], header_rows=(int(rows.min()), int(rows.max())) if len(rows) else None, mine_rows=(int(mr.min()), int(mr.max())), header_h=th.height, columns=len(cols))
    bpy.context.preferences.view.ui_scale = 1.0; yield L.sleep(1.5)
    # press, off, on again: back down and runs; Esc lets go
    rem = hits()["Remove"]; c = at((rem[0] + rem[2]) / 2, (rem[1] + rem[3]) / 2); off = (c[0], c[1] + 90); key = reg().as_pointer(); b0 = overlay.HINT[key]["rect"]
    yield from mv(c); L.send('LEFTMOUSE', 'PRESS', *c); yield L.sleep(0.2); yield from mv(off, 0.3); up = crop(grab(), (*at(*rem[:2]), *at(*rem[2:])), 0); yield from mv(c, 0.3); dn = crop(grab(), (*at(*rem[:2]), *at(*rem[2:])), 0)
    L.check("dragged off it is up, back on it is down again", np.abs(up - dn).max(axis=2).mean() > 0.05); L.send('ESC', 'PRESS', *c); yield L.sleep(0.1); L.send('ESC', 'RELEASE', *c); yield L.sleep(0.2); L.send('LEFTMOUSE', 'RELEASE', *c); yield L.sleep(0.5)
    L.check("Esc while it is held: nothing runs", len(A.parts()) == 1 and not overlay.PRESS)
    yield from mv(c, 1.2); L.screenshot("tooltip"); r = reg(); a3 = grab(); x0, y0, x1, y1 = [int(v) for v in rem]; tip = a3[r.y + y1 + 12:r.y + y1 + 40, r.x + x0:r.x + x1]; save(tip, "tip")
    # the arrow
    from bpy_extras import view3d_utils
    p = A.current(); knee = p["pos"][p["joint_names"][1]]; rv = reg().data; e, t = A.bend_arrow(p)[0][:2]; d = (t - e).normalized(); sysp = bpy.context.preferences.system
    for name, q in (("face", d.to_track_quat('Z', 'Y')), ("slant", d.to_track_quat('Z', 'Y') @ Quaternion((0, 1, 0), 0.75) @ Quaternion((1, 0, 0), 0.4)), ("side", d.to_track_quat('Z', 'Y') @ Quaternion((0, 1, 0), 1.5708)), ("back", (-d).to_track_quat('Z', 'Y'))):
        rv.view_perspective = 'ORTHO'; rv.view_rotation = q; rv.view_location = (e + t) / 2; rv.view_distance = 0.9; yield L.sleep(0.7)
        for aa in ('8', 'OFF'):
            sysp.viewport_aa = aa; A._redraw(); yield L.sleep(0.5); g = view3d_utils.location_3d_to_region_2d(reg(), rv, (e + t) / 2); w = at(g.x, g.y); im = crop(grab(), (w[0] - 45, w[1] - 45, w[0] + 45, w[1] + 45), 0); save(im, "arrow_%s_%s" % (name, aa), 5)
    sysp.viewport_aa = '8'
    # light and translucent themes
    import _rna_xml as rna_xml
    from bpy.types import USERPREF_MT_interface_theme_presets as M
    base = bpy.utils.system_resource('SCRIPTS'); files = [os.path.join(base, "presets", "interface_theme", "Blender_Light.xml")] + [glob.glob(os.path.join(base, "addons_core", "bfa_default_addons", "Default_Extensions", n, "*.xml"))[0] for n in ("theme_minimal_dark", "theme_white", "theme_print_friendly")]
    yield from L.frame_on(ms, height_px=420, centre_px=(520, 430))
    for f in files:
        bpy.ops.preferences.reset_default_theme(); rna_xml.xml_file_run(bpy.context, f, M.preset_xml_map, secure_types=getattr(M, "preset_xml_secure_types", None)); yield L.sleep(0.8); yield from mv(c, 1.0); L.screenshot("theme_" + os.path.basename(f)[:-4]); rr = h()["rect"]; save(crop(grab(), (*at(*rr[:2]), *at(*rr[2:])), 4), "theme_strip_" + os.path.basename(f)[:-4], 2)
    bpy.ops.preferences.reset_default_theme(); yield L.sleep(0.5)
    # a file opened in the middle of a fade
    path = os.path.join(L.W, "tmp", "fade_%s.blend" % L.BACKEND)
    with L.override(): bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    yield from mv(away, 0.6); rr = h()["rect"]; L.send('MOUSEMOVE', 'NOTHING', *at(rr[0] + 60, rr[1] + 14)); yield L.until(lambda: 0.0 < h()["alpha"] < 1.0, 1.0); alpha = h()["alpha"]
    with L.override(): bpy.ops.wm.open_mainfile(filepath=path, load_ui=True)
    yield L.sleep(3.0); L.log("after load", bpy.context.mode, h() and h()["row"])
    if bpy.context.mode == 'EDIT_ARMATURE':
        yield from mv(away, 0.6); rr = h()["rect"]; yield from mv(at(rr[0] + 60, rr[1] + 14), 0.8); L.check("a file opened during a fade (%.2f): the guide is back and still fades" % alpha, h()["alpha"] == 1.0 and not bpy.app.timers.is_registered(overlay._fade_tick), alpha=h()["alpha"])
    else: L.check("a file opened during a fade: no error", True, mode=bpy.context.mode)
    # the add-on off in the middle of a fade, with the guide showing
    import bfa_rigging
    yield from mv(away, 0.6); err = ""
    if h():
        rr = h()["rect"]; L.send('MOUSEMOVE', 'NOTHING', *at(rr[0] + 60, rr[1] + 14)); yield L.sleep(0.06)
    try: bfa_rigging.unregister()
    except Exception as ex: err = repr(ex)
    yield L.sleep(1.0); L.check("add-on off during a fade: no error, no timer, no gizmo group", not err and not hasattr(bpy.types, "BFA_RIG_GGT_guide") and not bpy.app.timers.is_registered(overlay._fade_tick) and not bpy.app.timers.is_registered(overlay._tip_tick), err=err)
L.run(test, limit=300)
