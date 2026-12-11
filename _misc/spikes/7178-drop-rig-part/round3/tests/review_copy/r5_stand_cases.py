# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R5 (torso stand): wheel on a socket, second part on the wrist socket, click then click, Pose Mode drop, a socket
with nothing under it, two 3D Views, Edit Mode toggling with the kit on, unregister while the kit is on. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy
from mathutils import Vector

FAILS = []


def drag(p0, T, label, steps=10):
    """press on the tile and drag to T; retries once when the drag did not start (counted in FAILS)"""
    drop = L.drop_mod()
    for k in range(3):
        n0 = L.n_invokes()
        yield from L.press_drag(p0, L.small_then(p0, T, steps))
        if L.n_invokes() > n0:
            return True
        FAILS.append(label)
        L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(0.5)
        if drop._session_handles:          # the release started the click mode: leave it
            L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.3)
        L.send('MOUSEMOVE', 'NOTHING', 600, 450); yield L.sleep(0.3)
    return False


def esc(T):
    L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.3)


def test():
    bfa_rigging = L.boot()
    drop = L.drop_mod()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = body
    L.send('MOUSEMOVE', 'NOTHING', 250, 500); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'PRESS', 250, 500); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', 250, 500); yield L.sleep(0.4)
    wm.bfa_rig_kit = True
    yield L.sleep(1.5)
    L.view('FRONT', [body], dist_scale=1.1)
    yield L.sleep(0.8)
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    T = L.to_px(sock["pos"]); p0 = L.tile()
    nb0 = len(rig.data.bones)

    # ---- wheel on the socket: does the variant change and the ghost follow?
    ok = yield from drag(p0, T, "wheel")
    v0 = wm.bfa_rig_variant
    j0 = len(drop._preview["state"]["tube"]["joints"]) if drop._preview["state"].get("tube") else None
    L.send('WHEELUPMOUSE', 'PRESS', *T); yield L.sleep(0.5)
    v1 = wm.bfa_rig_variant
    j1 = len(drop._preview["state"]["tube"]["joints"]) if drop._preview["state"].get("tube") else None
    L.note("wheel_shot", L.shot("01_wheel_socket"))
    L.send('WHEELDOWNMOUSE', 'PRESS', *T); yield L.sleep(0.5)
    v2 = wm.bfa_rig_variant
    L.check("wheel changes the variant during the drag (socket)", ok and v1 != v0 and v2 == v0, started=ok, variants=[v0, v1, v2], joints=[j0, j1])
    yield from esc(T)
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(0.5)

    # ---- first arm, second part on the wrist socket
    ok = yield from drag(p0, T, "first_arm")
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.2)
    nb1 = len(rig.data.bones)
    socks = drop.find_sockets(bpy.context.scene, "limb_root,digit_root")
    wr = [s for s in socks if s["kind"] == "digit_root"]
    L.check("first arm built with a wrist socket", nb1 > nb0 and wr, bones=nb1, sockets=[(s["label"], s["kind"]) for s in socks])
    if wr:
        Q = L.to_px(wr[0]["pos"])
        ok = yield from drag(p0, Q, "wrist")
        st = drop._preview["state"]; t = st.get("tube") or {}
        L.note("wrist_mid", dict(started=ok, kind=st.get("kind"), socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None),
                                 length_m=t.get("length"), finder=t.get("finder"), reason=st.get("reason")))
        L.note("wrist_mid_shot", L.shot("02_wrist_mid"))
        L.send('LEFTMOUSE', 'RELEASE', *Q); yield L.sleep(1.2)
        nb2 = len(rig.data.bones)
        L.check("second part built on the wrist", nb2 > nb1, before=nb1, after=nb2)
        sec = {b.name: round(b.length * 1000, 1) for b in rig.data.bones if b.name.startswith("DEF-") and b.name.endswith(".001")}
        first = {b.name: round(b.length * 1000, 1) for b in rig.data.bones if b.name.startswith("DEF-") and b.name.endswith(".R")}
        L.note("deform_lengths_mm_first_and_second", dict(first=first, second=sec))
        L.note("wrist_built_shot", L.shot("03_wrist_built"))
        # zoom on the hand for the picture
        L.view('FRONT', [body], dist_scale=0.35, centre=wr[0]["pos"]); yield L.sleep(0.6)
        L.note("wrist_zoom_shot", L.shot("04_wrist_zoom"))
        L.view('FRONT', [body], dist_scale=1.1); yield L.sleep(0.6)

    # ---- click then click
    nb2 = len(rig.data.bones); n0 = L.n_invokes()
    L.send('MOUSEMOVE', 'NOTHING', p0[0] + 2, p0[1] + 2); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.4)
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', *p0); yield L.sleep(0.6)
    inv = drop.INVOKES[n0:]
    for q in L.line(p0, T, 10):
        L.send('MOUSEMOVE', 'NOTHING', *q); yield L.sleep(0.05)
    yield L.sleep(0.4)
    st = drop._preview["state"]
    L.note("click_follow", dict(invokes=[(i["type"], i["value"]) for i in inv], kind=st.get("kind"), socket=st.get("socket_index")))
    L.note("click_follow_shot", L.shot("05_click_follow"))
    L.send('LEFTMOUSE', 'PRESS', *T); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.2)
    L.check("click on the tile, then a click in the viewport builds", len(rig.data.bones) > nb2, before=nb2, after=len(rig.data.bones))
    L.note("selected_after_click_build", sorted(o.name for o in bpy.context.selected_objects))

    # ---- Pose Mode drop on the socket
    with L.override():
        bpy.ops.ed.undo(); bpy.ops.ed.undo(); bpy.ops.ed.undo()
    yield L.sleep(0.8)
    rig = bpy.data.objects["Arm"]
    L.note("bones_after_3_undos", len(rig.data.bones))
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True); bpy.context.view_layer.objects.active = rig
    with L.override():
        bpy.ops.object.mode_set(mode='POSE')
    yield L.sleep(0.8)
    L.check("Pose Mode: our shelf is active", L.active_shelf() == "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf(), mode=bpy.context.mode)
    nbp = len(rig.data.bones)
    ok = yield from drag(p0, T, "pose_mode")
    st = drop._preview["state"]
    L.note("pose_mid", dict(started=ok, kind=st.get("kind"), reason=st.get("reason"), socket=st.get("socket_index")))
    L.note("pose_mid_shot", L.shot("06_pose_mid"))
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.2)
    L.check("Pose Mode drop builds on the socket", len(rig.data.bones) > nbp, before=nbp, after=len(rig.data.bones))
    L.note("mode_after_pose_drop", dict(mode=bpy.context.mode, active=bpy.context.view_layer.objects.active.name))
    L.note("pose_after_shot", L.shot("07_pose_after"))
    if bpy.context.mode != 'OBJECT':
        with L.override():
            bpy.ops.object.mode_set(mode='OBJECT')
    with L.override():
        bpy.ops.ed.undo()
    yield L.sleep(0.8)
    rig = bpy.data.objects["Arm"]
    L.note("after_undo_of_pose_drop", dict(mode=bpy.context.mode, bones=len(rig.data.bones)))
    if bpy.context.mode != 'OBJECT':
        with L.override():
            bpy.ops.object.mode_set(mode='OBJECT')
        yield L.sleep(0.5)

    # ---- a socket with nothing under it: hide the body (no bfa_rig_socket_dir on this file: the bone's +Y)
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    body.hide_set(True)
    yield L.sleep(0.5)
    nbs = len(rig.data.bones)
    ok = yield from drag(p0, T, "socket_alone")
    st = drop._preview["state"]; t = st.get("tube") or {}
    L.note("socket_alone_mid", dict(started=ok, kind=st.get("kind"), finder=t.get("finder"), reason=st.get("reason")))
    L.note("socket_alone_shot", L.shot("08_socket_alone_mid"))
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.2)
    rig = bpy.data.objects["Arm"]
    built = len(rig.data.bones) > nbs
    sfx = [b.name[len("DEF-upper_arm"):] for b in rig.data.bones if b.name.startswith("DEF-upper_arm") and "twist" not in b.name and not b.name.endswith(".L")]
    dirs = {}
    for s_ in sfx:
        a = rig.matrix_world @ rig.data.bones["DEF-upper_arm" + s_].head_local
        b = rig.matrix_world @ rig.data.bones["DEF-hand" + s_].head_local
        dirs[s_] = [round(x, 3) for x in (b - a).normalized()]
    L.check("socket with nothing under it builds", built, before=nbs, after=len(rig.data.bones), arm_direction_world=dirs)
    L.note("socket_alone_after_shot", L.shot("09_socket_alone_after"))
    body.hide_set(False)
    with L.override():
        bpy.ops.ed.undo()
    yield L.sleep(0.8)

    # ---- two 3D Views: split the view, drag into the second one
    a = L.area3d()
    with bpy.context.temp_override(window=L.win(), area=a, region=L.region(a, 'WINDOW'), screen=L.win().screen):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.0)
    views = L.areas3d()
    L.note("views", [(v.x, v.y, v.width, v.height) for v in views])
    if len(views) == 2:
        right = max(views, key=lambda v: v.x)
        body = bpy.data.objects["BIPED Light"]
        L.view('FRONT', [body], area=right, dist_scale=1.3); yield L.sleep(0.8)
        shelves = [L.active_shelf(v) for v in views]
        L.note("shelves_two_views", shelves)
        p0r = L.tile(right) if L.region(right, 'ASSET_SHELF').width > 1 else p0
        Tr = L.to_px(sock["pos"], right)
        rig = bpy.data.objects["Arm"]; nbv = len(rig.data.bones)
        ok = yield from drag(p0, Tr, "two_views")
        st = drop._preview["state"]
        L.note("two_views_mid", dict(started=ok, kind=st.get("kind"), socket=st.get("socket_index"), target_px=Tr, from_tile=p0))
        L.note("two_views_shot", L.shot("10_two_views_mid"))
        L.send('LEFTMOUSE', 'RELEASE', *Tr); yield L.sleep(1.2)
        L.check("drag from the left view's shelf into the right view builds", len(bpy.data.objects["Arm"].data.bones) > nbv, before=nbv, after=len(bpy.data.objects["Arm"].data.bones))
        with L.override(views[0]):
            bpy.ops.ed.undo()
        yield L.sleep(0.6)

    # ---- Edit Mode with the kit on
    body = bpy.data.objects["BIPED Light"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    body.select_set(True); bpy.context.view_layer.objects.active = body
    a0 = L.areas3d()[0]
    with L.override(a0):
        bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(0.6)
    wm.bfa_rig_kit = False; yield L.sleep(0.4)
    wm.bfa_rig_kit = True; yield L.sleep(0.6)
    L.note("edit_mode_shelf", dict(mode=bpy.context.mode, shelf=L.active_shelf(a0)))
    L.note("edit_mode_shot", L.shot("11_edit_mode_kit_on"))
    with L.override(a0):
        bpy.ops.object.mode_set(mode='OBJECT')
    yield L.sleep(0.8)
    L.check("back in Object Mode our shelf is active", L.active_shelf(a0) == "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf(a0))

    # ---- unregister while the kit is on
    import bfa_rigging as B
    B.unregister()
    yield L.sleep(1.0)
    import importlib
    obj_cls = bpy.types.VIEW3D_AST_object
    L.check("unregister with the kit on: object shelf back, no error", L.active_shelf(a0) == "VIEW3D_AST_object",
            shelf=L.active_shelf(a0), poll_in_dict="poll" in obj_cls.__dict__, asset_poll_qualname=obj_cls.__dict__["asset_poll"].__func__.__qualname__)
    L.note("unregistered_shot", L.shot("12_unregistered"))
    B.register()
    yield L.sleep(0.6)
    L.note("kit_after_reregister", wm.bfa_rig_kit)
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    L.check("register again: kit works", L.active_shelf(a0) == "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf(a0))
    ok = yield from drag(L.tile(a0), L.to_px(sock["pos"], a0), "after_reregister")
    L.check("a drag starts after re-register", ok)
    yield from esc(T)
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(0.4)
    L.note("drag_start_failures", FAILS)


L.run(test)
