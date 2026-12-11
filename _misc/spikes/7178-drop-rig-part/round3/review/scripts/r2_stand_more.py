# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R2 (torso stand): more drag start patterns, wheel, right button, releases over other regions and editors,
second part on the wrist socket, click then click. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy


def test():
    L.boot()
    drop = L.drop_mod()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = body
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    L.view('FRONT', [body], dist_scale=1.1)
    yield L.sleep(0.8)
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    T = L.to_px(sock["pos"])
    p0 = L.tile()
    nb0 = len(rig.data.bones); names0 = L.scene_names()

    # ---- A: is "one jump" a simulation artefact (the first move after the press is not used) or a real limit?
    patterns = [
        ("one_jump_then_1px", [T, (T[0] + 1, T[1])], False),
        ("first_move_80px_up_then_target", [(p0[0], p0[1] + 80), T], False),
        ("first_move_150px_then_target", [(p0[0] + 60, p0[1] + 140), T], False),
        ("one_jump_again", [T], False),
        ("two_moves_inside_tile_then_jump", [(p0[0] + 2, p0[1] + 2), (p0[0] + 4, p0[1] + 4), T], False),
    ]
    res = {}
    for name, path, burst in patterns:
        n0 = L.n_invokes()
        yield from L.press_drag(p0, path, burst=burst)
        inv = L.n_invokes() > n0
        res[name] = dict(invoked=inv, state=drop._preview["state"].get("kind") if inv else None)
        if inv:
            L.send('ESC', 'PRESS', *T); yield L.sleep(0.1); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.2)
        L.send('LEFTMOUSE', 'RELEASE', *T)
        yield L.sleep(0.6)
        res[name]["bones"] = len(rig.data.bones)
        L.log("PATTERN", name, res[name])
        L.send('MOUSEMOVE', 'NOTHING', 600, 450); yield L.sleep(0.3)
    L.note("drag_patterns_2", res)

    # ---- B: wheel on the socket, right button cancels
    n0 = L.n_invokes()
    yield from L.press_drag(p0, L.small_then(p0, T, 10))
    L.send('WHEELUPMOUSE', 'PRESS', *T); yield L.sleep(0.4)
    st = drop._preview["state"]
    L.note("wheel_variant", wm.bfa_rig_variant)
    L.note("wheel_shot", L.shot("01_wheel_on_socket"))
    L.send('RIGHTMOUSE', 'PRESS', *T); yield L.sleep(0.1); L.send('RIGHTMOUSE', 'RELEASE', *T); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(0.6)
    L.check("right button cancels: nothing built", len(rig.data.bones) == nb0 and not drop._session_handles, bones=len(rig.data.bones), variant=wm.bfa_rig_variant)
    wm.bfa_rig_variant = "arm"

    # ---- C: release over other regions and editors
    regs = {r.type: r for r in L.area3d().regions}
    others = {
        "shelf_header": (regs['ASSET_SHELF_HEADER'].x + 300, regs['ASSET_SHELF_HEADER'].y + 10),
        "toolbar": (regs['TOOLS'].x + 60, regs['TOOLS'].y + 200),
        "header": (regs['HEADER'].x + 500, regs['HEADER'].y + 12),
        "sidebar": (regs['UI'].x + 100, regs['UI'].y + 300),
        "outliner_editor": (1200, 700),
        "properties_editor": (1200, 400),
        "timeline_editor": (500, 30),
        "navigation_gizmo": (L.region(L.area3d(), 'WINDOW').x + 810, L.region(L.area3d(), 'WINDOW').y + 600),
    }
    rel = {}
    for name, q in others.items():
        n0 = L.n_invokes()
        yield from L.press_drag(p0, L.small_then(p0, T, 8) + L.line(T, q, 6))
        inv = L.n_invokes() > n0
        kind = drop._preview["state"].get("kind")
        L.send('LEFTMOUSE', 'RELEASE', *q); yield L.sleep(0.8)
        rel[name] = dict(invoked=inv, state_before_release=kind, bones=len(rig.data.bones), objects_same=L.scene_names() == names0, handlers=len(drop._session_handles))
        L.log("RELEASE_OVER", name, rel[name])
        if len(rig.data.bones) != nb0:
            L.note("built_over_" + name, L.shot("02_built_over_" + name))
            with L.override():
                bpy.ops.ed.undo()
            yield L.sleep(0.6)
            rig = bpy.data.objects["Arm"]
    L.note("release_over", rel)
    L.check("release over any non-viewport place builds nothing", all(v["bones"] == nb0 and v["objects_same"] for v in rel.values()), rel=rel)

    # ---- E: first arm, then a second part on its wrist socket
    yield from L.press_drag(p0, L.small_then(p0, T, 10))
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.2)
    nb1 = len(rig.data.bones)
    socks = drop.find_sockets(bpy.context.scene, "limb_root,digit_root")
    wr = [s for s in socks if s["kind"] == "digit_root" and s["pos"].x < body.matrix_world.translation.x]
    L.note("sockets_after_first", [(s["label"], s["kind"]) for s in socks])
    L.check("first arm built, it has a wrist socket", nb1 > nb0 and len(wr) >= 1, bones=nb1)
    if wr:
        Q = L.to_px(wr[0]["pos"])
        yield from L.press_drag(p0, L.small_then(p0, Q, 12))
        st = drop._preview["state"]
        L.note("wrist_mid_state", dict(kind=st.get("kind"), socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None),
                                       length=(st.get("tube") or {}).get("length"), finder=(st.get("tube") or {}).get("finder")))
        L.note("wrist_mid_shot", L.shot("03_wrist_mid"))
        L.send('LEFTMOUSE', 'RELEASE', *Q); yield L.sleep(1.2)
        nb2 = len(rig.data.bones)
        new = sorted(set(b.name for b in rig.data.bones) - set())
        L.check("second part built on the wrist", nb2 > nb1, before=nb1, after=nb2)
        # the second part's bone lengths: how big is a part built on a wrist?
        sec = [b for b in rig.data.bones if b.name.endswith(".001") and b.name.startswith("DEF-")]
        L.note("second_part_deform_lengths_mm", {b.name: round(b.length * 1000, 1) for b in sec})
        L.note("wrist_after_shot", L.shot("04_wrist_built"))

    # ---- F: click then click
    nb2 = len(rig.data.bones)
    n0 = L.n_invokes()
    L.send('MOUSEMOVE', 'NOTHING', p0[0] + 2, p0[1] + 2); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.4)
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.12)
    L.send('LEFTMOUSE', 'RELEASE', *p0); yield L.sleep(0.6)
    L.check("click on the tile starts the drop", L.n_invokes() > n0, inv=drop.INVOKES[n0:])
    for q in L.line(p0, T, 10):
        L.send('MOUSEMOVE', 'NOTHING', *q); yield L.sleep(0.05)
    yield L.sleep(0.4)
    L.note("click_follow_state", drop._preview["state"].get("kind"))
    L.note("click_follow_shot", L.shot("05_click_follow"))
    L.send('LEFTMOUSE', 'PRESS', *T); yield L.sleep(0.12)
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(1.2)
    L.check("second click builds", len(rig.data.bones) > nb2, before=nb2, after=len(rig.data.bones))
    L.note("selected_after_click_build", [o.name for o in bpy.context.selected_objects])
    # click on the tile, then Esc
    nb3 = len(rig.data.bones); n0 = L.n_invokes()
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.4)
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.12)
    L.send('LEFTMOUSE', 'RELEASE', *p0); yield L.sleep(0.5)
    L.send('MOUSEMOVE', 'NOTHING', *T); yield L.sleep(0.3)
    L.send('ESC', 'PRESS', *T); yield L.sleep(0.1); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.4)
    L.check("click mode then Esc builds nothing", len(rig.data.bones) == nb3 and not drop._session_handles, bones=len(rig.data.bones))
    L.note("end_shot", L.shot("06_end"))


L.run(test)
