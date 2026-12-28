# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: view turning under the tool; socket handles mirrored by mouse from the right side, an arm dropped near the right shoulder socket of a waiting spine; the two tools' places
in pictures; the smoothing preferences; Esc out of Capture Picture and a capture ended by opening a file; the bend arrow face on; Remove. Give 2 as the last argument for no mirror"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E, live_t_common as T
import bpy, numpy as np
from mathutils import Vector
from bfa_rigging import drop, adjust as A, tool, overlay, picture, prefs_aa, mirror, wizard, adjust_ui
rpos = T.rpos
def words(): return dict(mode=bpy.context.mode, tool=tool._tool_idname(bpy.context.workspace), parts=[(p["label"], p["kind"]) for p in A.parts()])
def pick(n):
    with L.override(): bpy.ops.wm.tool_set_by_id(name=n)
def turn(name, m, btn='RIGHTMOUSE'):
    rv = L.region(L.area3d()[1], 'WINDOW').data; q = rv.view_rotation.copy()
    L.send('MOUSEMOVE', 'NOTHING', *m); yield L.sleep(0.2); L.send(btn, 'PRESS', *m); yield L.sleep(0.15)
    for i in range(1, 9): L.send('MOUSEMOVE', 'NOTHING', m[0] + 15 * i, m[1] + 6 * i); yield L.sleep(0.06)
    ang = rv.view_rotation.rotation_difference(q).angle
    L.send(btn, 'RELEASE', m[0] + 120, m[1] + 48); yield L.sleep(0.4)
    L.check("view turns: " + name, max(ang, rv.view_rotation.rotation_difference(q).angle) > 0.02, angle=round(ang, 3)); rv.view_rotation = q; rv.view_perspective = 'ORTHO'; yield L.sleep(0.3)
def pop(kind, name, shot):
    L.send('MOUSEMOVE', 'NOTHING', 520, 420); yield L.sleep(0.2)
    with L.override(): getattr(bpy.ops.wm, "call_" + kind)('INVOKE_DEFAULT', name=name)
    yield L.sleep(0.8); L.screenshot(shot); yield from E.key('ESC', 40, 400)
def test():
    yield L.sleep(1.0); yield from E.escape_splash()
    b = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); b.location.x = 0.0; bpy.context.view_layer.update(); bpy.context.scene.cursor.location = (0, 0, 0)
    H = b.dimensions.z; sp = L.area3d()[1].spaces.active; sp.show_region_ui = True
    yield from L.frame_on([b], height_px=430, centre_px=(520, 460))
    with L.override(): bpy.ops.bfa_rig.armature_assets_add()
    bpy.context.edit_object.data.use_mirror_x = True; yield L.sleep(1.2)
    pick("builtin.select_box"); yield L.sleep(0.5); yield from turn("Select Box", (700, 560))
    pick(tool.TOOL_ID); yield L.sleep(0.6); yield from turn("Build tool, beside the guide", (700, 560))
    w, a = L.area3d(); r = L.region(a, 'WINDOW'); x0, y0, x1, y1 = overlay.HINT[r.as_pointer()]["rect"]; yield from turn("Build tool, over the guide", (r.x + x0 + 15, r.y + (y0 + y1) // 2))
    yield from L.frame_on([b], height_px=430, centre_px=(520, 460))
    # limb first, then the spine; then the other way round, on the right side
    yield from T.drop_tile("spine", rpos(Vector((0, 0, 0.62 * H)))); sp_ = A.current(); L.log("socks", {n: rpos(sp_["pos"][n]) for n in sp_["sock_names"]})
    n = next(n for n in sp_["sock_names"] if n.endswith("_R") and ("should" in n or "arm" in n or "clav" in n or "chest" in n) ) if any("should" in n or "arm" in n for n in sp_["sock_names"]) else [n for n in sp_["sock_names"] if n.endswith("_R")][-1]
    o = n[:-1] + "L"; h = rpos(sp_["pos"][n]); yield from T.drag(h, (h[0] - 14, h[1] + 10)); m = mirror.reflect(A.rig_of(), sp_["pos"][n])
    L.check("1 right socket dragged by mouse: the left one mirrors", (m - sp_["pos"][o]).length < 1e-5 and rpos(sp_["pos"][n]) != h, socket=n, off=(m - sp_["pos"][o]).length, was=h, now=rpos(sp_["pos"][n]))
    s = rpos(sp_["pos"][n]); yield from T.drop_tile("arm", (s[0] - 12, s[1] - 6)); arms = [p for p in A.pending_new() if p["variant"] == "arm"]
    L.check("19 arm dropped by the right shoulder socket: starts on it, its twin on the left one", len(arms) == 2 and all((p["pos"][p["joint_names"][0]] - sp_["pos"][n if p["side"] == "R" else o]).length < 1e-3 for p in arms), arms=[(p["label"], round((p["pos"][p["joint_names"][0]] - sp_["pos"][n if p["side"] == "R" else o]).length, 4)) for p in arms])
    tip = [p["pos"][p["joint_names"][2]] for p in arms]; L.check("19 ... and runs along the arm to the hand", all(abs(t.x) > 0.3 * H for t in tip), wrist_x=[round(t.x, 3) for t in tip], H=round(H, 2))
    title = (T.hint_now() or {}).get("title", ""); L.check("19 the guide says what it is attached to", "attached to Spine" in title, title=title)
    s2 = rpos(sp_["pos"][n]); yield from T.dbl(rpos((sp_["pos"][sp_["joint_names"][0]] + sp_["pos"][sp_["joint_names"][1]]) / 2)); L.log("active", A.current() and A.current()["label"])
    if A.current() is not sp_: A.select(sp_["uid"])
    Z = lambda: dict([(p["label"], rpos(p["pos"][p["joint_names"][0]])) for p in arms] + [(k, rpos(sp_["pos"][k])) for k in (n, o)]); z0 = Z()
    yield from T.drag(s2, (s2[0], s2[1] + 16)); L.check("1 the socket dragged again: both arm roots go along", all((p["pos"][p["joint_names"][0]] - sp_["pos"][n if p["side"] == "R" else o]).length < 1e-3 for p in arms), links=[str(k) for k in A.ADJ.get("links", ())], pos0=z0, pos1=Z(), active=A.current()["label"], moved=rpos(sp_["pos"][n]) != s2)
    L.screenshot("build_sidebar")
    for typ, name in (('UI', "Rig"), ('TOOLS', "Rig")):
        try: L.region(L.area3d()[1], typ).active_panel_category = name
        except Exception as ex: L.log(typ, ex)
    A.select(arms[0]["uid"]); L.send('MOUSEMOVE', 'NOTHING', 300, 560); yield L.sleep(0.8); L.screenshot("build_places")
    yield from pop("menu", "BFA_RIG_MT_armature_asset", "build_menu"); yield from pop("panel", "VIEW3D_PT_tools_armatureedit_options", "build_options")
    # smoothing preferences
    P = bpy.context.preferences.system; was = (P.viewport_aa, P.use_overlay_smooth_wire); got = []
    for aa, wire in (('8', True), ('OFF', True), ('8', False)):
        P.viewport_aa, P.use_overlay_smooth_wire = aa, wire; yield L.sleep(0.9); got.append(prefs_aa.smooth()); L.screenshot("aa_%s_%s" % (aa, wire))
    P.viewport_aa, P.use_overlay_smooth_wire = was; L.check("6 smoothing follows the two preferences", got == [True, False, False], got=got)
    # remove one built pair
    yield from E.key('RET', 760, 420); yield L.sleep(2.5); yield from T.back(); n0 = len(bpy.context.edit_object.data.edit_bones); p = next(p for p in A.parts() if p["variant"] == "arm"); A.select(p["uid"])
    with L.override(): bpy.ops.bfa_rig.asset_remove()
    yield L.sleep(1.2); L.check("Remove with mirror takes both built arms", [q["label"] for q in A.parts()] == ["Spine"] and len(bpy.context.edit_object.data.edit_bones) < n0, **words())
    with L.override(): bpy.ops.ed.undo()
    yield L.sleep(1.5); L.check("Ctrl+Z brings both back", len(A.parts()) == 3 and len(bpy.context.edit_object.data.edit_bones) == n0, **words())
    # make tool
    pick(tool.MAKE_ID); yield L.sleep(0.8); L.screenshot("make_idle"); yield from pop("menu", "BFA_RIG_MT_armature_asset", "make_menu"); yield from pop("panel", "VIEW3D_PT_tools_armatureedit_options", "make_options")
    ids = [e[0] for e in adjust_ui.entries(bpy.context) if e]; L.check("8 make tool: no build operator", not any("adjust" in i or "asset_remove" in i or "asset_mirror" in i for i in ids), ids=ids)
    with L.override(): bpy.ops.armature.select_all(action='DESELECT')
    for e in bpy.context.edit_object.data.edit_bones:
        if e.name.startswith("DEF-") and e.name.endswith(".R"): e.select = e.select_head = e.select_tail = True
    with L.override(): bpy.ops.bfa_rig.make_asset()
    yield L.sleep(0.8); L.log("step", wizard.step(), T.hint_now()["title"], T.hint_now()["next"]); L.screenshot("make_step1")
    k0 = wizard.step()
    with L.override(): bpy.ops.bfa_rig.picture_capture('INVOKE_DEFAULT')
    yield L.sleep(0.3); a_, b_ = (900, 700), (1200, 500); L.send('MOUSEMOVE', 'NOTHING', *a_); L.send('LEFTMOUSE', 'PRESS', *a_); yield L.sleep(0.1); L.send('MOUSEMOVE', 'NOTHING', *b_); yield L.sleep(0.1); yield L.sleep(0.2)
    rect = picture.CAPTURE["rect"]; yield from E.key('ESC', *b_); L.send('LEFTMOUSE', 'RELEASE', *b_); yield L.sleep(0.4)          # BFA #7405: Esc during the drag
    L.check("17 Esc leaves the capture only: no picture, the step stays", rect is not None and not picture.CAPTURE["handles"] and not picture.PICKED["path"] and wizard.active() and wizard.step() == k0, rect=rect)
    with L.override(): bpy.ops.bfa_rig.picture_capture('INVOKE_DEFAULT')
    yield L.sleep(0.4)
    with L.override(): bpy.ops.wm.open_mainfile(filepath=os.path.join(L.W, "blend", "body3d.blend"))
    yield L.sleep(2.5); L.check("17 a file opened during a capture: nothing stays on the screen", not picture.CAPTURE["handles"], left=len(picture.CAPTURE["handles"])); L.screenshot("after_open")
L.run(test, limit=300)
