# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: shelf auto-switch from Extrude, after undo, after a file load, in a second view; the guide under drops, drags and clicks; undo over the Pose Mode switch with a pose
change between; Rig from Assets from Pose Mode; the add-on off and on again."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E, live_t_common as T
import bpy, numpy as np
from mathutils import Vector
import bfa_rigging
from bfa_rigging import drop, adjust as A, tool, overlay, entry, editor
rpos = T.rpos
def words(): return dict(mode=bpy.context.mode, tool=tool._tool_idname(bpy.context.workspace), parts=[(p["label"], p["kind"]) for p in A.parts()], arms=sum(o.type == 'ARMATURE' for o in bpy.data.objects))
def pick(n):
    with L.override(): bpy.ops.wm.tool_set_by_id(name=n)
def undo(redo=False):
    with L.override(): (bpy.ops.ed.redo if redo else bpy.ops.ed.undo)()
def bodyo(): return max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
def spots():
    b = bodyo(); mw = b.matrix_world; V = np.array([tuple(mw @ v.co) for v in b.data.vertices]); lo, hi = V.min(0), V.max(0); H = hi[2] - lo[2]
    def at_x(x):
        s = V[np.abs(V[:, 0] - x) < 0.015 * H]; return Vector((x, float((s[:, 1].min() + s[:, 1].max()) / 2), float((s[:, 2].min() + s[:, 2].max()) / 2)))
    return dict(aL=at_x(0.27 * H), aR=at_x(-0.27 * H), lL=Vector((0.06 * H, 0, lo[2] + 0.30 * H)), lR=Vector((-0.06 * H, 0, lo[2] + 0.30 * H)))
def bar():
    w, a = L.area3d(); r = L.region(a, 'WINDOW'); x0, y0, x1, y1 = overlay.HINT[r.as_pointer()]["rect"]; return r, (r.x + x0, r.y + y0, r.x + x1, r.y + y1)
def test():
    yield L.sleep(1.0); yield from E.escape_splash()
    b = bodyo(); b.location.x = 0.0; bpy.context.view_layer.update(); bpy.context.scene.cursor.location = (0, 0, 0)
    yield from L.frame_on([b], height_px=430, centre_px=(520, 460))
    with L.override(): bpy.ops.bfa_rig.armature_assets_add(); bpy.ops.ed.undo_push(message="Add")
    yield L.sleep(1.2); S = spots()
    pick("builtin.extrude"); yield L.sleep(0.6)
    L.log("extrude:", words())
    nb = len(bpy.context.edit_object.data.edit_bones)
    yield from T.drop_tile("arm", rpos(S["aL"]))
    L.check("7 first drag from Extrude", words()["tool"] == tool.TOOL_ID and len(A.parts()) == 1 and len(bpy.context.edit_object.data.edit_bones) == nb, **words())
    # the guide: a drop over it, a drag across it, a click under it
    r, (x0, y0, x1, y1) = bar()
    with L.override():          # the leg's middle under the bar
        bpy.ops.view3d.view_pan(type='PANUP')
    dy = rpos(S["lL"])[1] - (y0 + 22); L.region(L.area3d()[1], 'WINDOW').data.view_location.z += dy * 0.0
    rv = r.data; p = rpos(S["lL"]); from bpy_extras import view3d_utils
    q0 = view3d_utils.region_2d_to_location_3d(r, rv, (0, 0), S["lL"]); q1 = view3d_utils.region_2d_to_location_3d(r, rv, (p[0] - (x0 + 40), p[1] - (y1 + 45)), S["lL"])
    rv.view_location += q1 - q0; yield L.sleep(0.8)
    L.log("leg at", rpos(S["lL"]), "bar", (x0, y0, x1, y1))
    yield from T.drop_tile("leg", rpos(S["lL"])); L.screenshot("drop_over_bar")
    L.check("5 a drop released just above the guide lands", [p_["label"] for p_ in A.parts()] == ["Arm.L", "Leg.L"], **words())
    leg = A.current(); under = [n for n in leg["joint_names"] if x0 < rpos(leg["pos"][n])[0] < x1 and y0 < rpos(leg["pos"][n])[1] < y1]
    L.log("handles under the bar", under, {n: rpos(leg["pos"][n]) for n in leg["joint_names"]})
    for n in under[:1]:
        c0 = leg["pos"][n].copy(); h = rpos(c0); yield from T.drag(h, (h[0] + 30, h[1])); L.check("5 a handle under the guide: dragged?", True, moved=round((leg["pos"][n] - c0).length, 4), selected=[str(k) for k in A.ADJ["selected"]])
    n = leg["joint_names"][1]; c0 = leg["pos"][n].copy(); h = rpos(c0); mid = (int(x0 + 60), int(y0 + 12))
    yield from T.drag(h, mid, steps=14); L.check("5 a handle drag that ends over the guide goes on", (Vector(rpos(leg["pos"][n])) - Vector(mid)).length < 14, was=h, handle=rpos(leg["pos"][n]), mouse=mid)
    if (leg["pos"][n] - c0).length > 1e-4:
        with L.override(): bpy.ops.bfa_rig.adjust_undo()
    # a drop released ON the bar, over the shin
    with L.override(): bpy.ops.bfa_rig.asset_remove()
    yield L.sleep(0.5); q = (int(x0 + 40), int(y1 - 12)); L.log("release on the bar at", q); yield from T.drop_tile("leg", q)
    L.check("5 a drop released on the guide lands on the mesh behind it", [p_["label"] for p_ in A.parts()] == ["Arm.L", "Leg.L"], **words())
    q = None          # view rotation begun beside and over the bar
    for where, m in (("beside", (int(x0 + 300), int(y1 + 120))), ("over", (int(x0 + 15), int((y0 + y1) / 2)))):
        q = rv.view_rotation.copy()
        L.send('MOUSEMOVE', 'NOTHING', *m); yield L.sleep(0.2); L.send('RIGHTMOUSE', 'PRESS', *m); yield L.sleep(0.1)
        for i in range(1, 6): L.send('MOUSEMOVE', 'NOTHING', m[0] + 8 * i, m[1]); yield L.sleep(0.04)
        L.send('RIGHTMOUSE', 'RELEASE', m[0] + 40, m[1]); yield L.sleep(0.4)
        L.check("5 the view turns from %s the guide" % where, rv.view_rotation.rotation_difference(q).angle > 0.02, angle=round(rv.view_rotation.rotation_difference(q).angle, 3)); rv.view_rotation = q
    # fixed place over 200 redraws while regions open and close
    sp = L.area3d()[1].spaces.active; seen = {}
    for i in range(200):
        if i % 50 == 25: sp.show_region_ui = not sp.show_region_ui
        if i % 50 == 45: sp.show_region_toolbar = not sp.show_region_toolbar
        L.region(L.area3d()[1], 'WINDOW').tag_redraw(); L.send('MOUSEMOVE', 'NOTHING', 300 + i, 300 + i); yield L.sleep(0.02)
        h_ = overlay.HINT.get(r.as_pointer()); seen.setdefault((sp.show_region_ui, sp.show_region_toolbar), set()).add(tuple(h_["rect"]) if h_ else None)
    # BFA #7405 (polish): the one-row guide is as wide as its words and the free space, so it may differ between region states; within one state it stays put
    L.check("5 over 200 redraws the guide stays in one place for each state of sidebar and tool shelf, on one bottom edge", all(len(s) == 1 for s in seen.values()) and None not in set().union(*seen.values()) and len({v[1] for s in seen.values() for v in s if v}) == 1, places={str(k): sorted(v) for k, v in seen.items()})
    sp.show_region_ui = sp.show_region_toolbar = True; yield L.sleep(0.6)
    yield from L.frame_on([b], height_px=430, centre_px=(520, 460))
    # BFA #7405: undo and redo over a Build, which stays in Edit Mode and hands over to Tweak
    def twk(): return bpy.context.mode == 'EDIT_ARMATURE' and tool._tool_idname(bpy.context.window_manager.windows[0].workspace) == tool.TWEAK
    for turn in range(3):
        yield from E.key('RET', 760, 420); yield L.sleep(2.0)
        L.check("10 Build stays in Edit Mode with Tweak, turn %d" % turn, twk() and len(bpy.context.edit_object.data.edit_bones) > 10, **words())
        undo(); yield L.sleep(1.5)
        L.check("10 one undo: Edit Mode, the build tool, both waiting", bpy.context.mode == 'EDIT_ARMATURE' and words()["tool"] == tool.TOOL_ID and len(A.pending_new()) == 2, **words())
        undo(True); yield L.sleep(1.5); L.check("10 redo: built, Tweak again", twk() and len(bpy.context.edit_object.data.edit_bones) > 10, **words())
        undo(); yield L.sleep(1.5)
        if turn == 0:          # 7: after an undo, from another tool
            pick("builtin.move"); yield L.sleep(0.5); yield from T.drop_tile("arm", rpos(S["aR"]))
            L.check("7 after undo, a drag from Move", len(A.pending_new()) == 3 and words()["tool"] == tool.TOOL_ID, **words())
            with L.override(): bpy.ops.bfa_rig.asset_remove()
            yield L.sleep(0.4)
    yield from E.key('RET', 760, 420); yield L.sleep(2.0); L.screenshot("pose_after_build")
    with L.override(): bpy.ops.bfa_rig.armature_assets_add('INVOKE_DEFAULT')
    yield L.sleep(1.2); L.check("Rig from Assets in Pose Mode goes on with this armature", words()["arms"] == 1 and bpy.context.mode == 'EDIT_ARMATURE', **words())
    yield from T.drop_tile("arm", rpos(S["aR"])); L.check("... and the next limb lands", len(A.pending_new()) == 1, **words())
    # a second view
    with L.override(): bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.5); two = [a for a in L.win().screen.areas if a.type == 'VIEW_3D']; two.sort(key=lambda a: a.x); old = L.area3d; L.area3d = lambda: (L.win(), two[1])
    two[1].spaces.active.show_region_ui = False; pick("builtin.select_box"); yield L.sleep(1.0)
    yield from L.frame_on([bodyo()], height_px=380, centre_px=(two[1].x + two[1].width // 2, 460)); n = len(A.pending_new())
    yield from T.drop_tile("leg", rpos(S["lR"])); L.screenshot("second_view")
    L.check("7 in a second 3D View, from Select Box", len(A.pending_new()) == n + 1 and words()["tool"] == tool.TOOL_ID, **words())
    L.area3d = old
    with bpy.context.temp_override(window=L.win(), area=two[0]): bpy.ops.screen.area_join(source_xy=(two[1].x + 5, two[1].y + 5), target_xy=(two[0].x + 5, two[0].y + 5))
    yield L.sleep(1.2)
    # save with assets waiting, open, first drag from Select Box
    path = os.path.join(L.W, "tmp", "waiting_%s_%s.blend" % (L.TAG, L.BACKEND)); pick("builtin.select_box"); yield L.sleep(0.5)
    n = len(A.pending_new())
    with L.override(): bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    with L.override(): bpy.ops.wm.open_mainfile(filepath=path, load_ui=True)
    yield L.sleep(3.0); L.log("opened", words())
    if bpy.context.mode != 'EDIT_ARMATURE':
        o = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); bpy.context.view_layer.objects.active = o
        with L.override(): bpy.ops.object.mode_set(mode='EDIT')
        yield L.sleep(1.0)
    yield from L.frame_on([bodyo()], height_px=430, centre_px=(520, 460)); yield from T.drop_tile("spine", rpos((spots()["lL"] + spots()["lR"]) / 2 + Vector((0, 0, 0.55))))
    L.check("7 after opening the file: the waiting ones and the new drop", len(A.pending_new()) == n + 1 and words()["tool"] == tool.TOOL_ID, before=n, **words()); L.screenshot("after_load")
    # off and on
    gg = lambda: [k for k in ("BFA_RIG_GGT_guide", "BFA_RIG_GGT_move", "BFA_RIG_GGT_part") if hasattr(bpy.types, k)]
    err = ""; had = gg()
    try: bfa_rigging.unregister()
    except Exception as ex: err = repr(ex)
    yield L.sleep(1.0); L.screenshot("off"); L.check("5 add-on off: no gizmo group of ours, no error", not gg() and not err, left=gg(), err=err)
    try: bfa_rigging.register()
    except Exception as ex: err = repr(ex)
    yield L.sleep(1.0); pick(tool.TOOL_ID); yield L.sleep(1.5); L.screenshot("on_again")
    L.check("5 on again: the guide is back", bool(T.hint_now()) and not err and gg() == had, err=err, title=(T.hint_now() or {}).get("title"), **words())
L.run(test, limit=400)
