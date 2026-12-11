# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R1 (torso stand): shelf switch, drag start patterns (how fast can the first move be), the acceptance drop on the
socket with a mid-drag screenshot, Ctrl+Z / Ctrl+Shift+Z as key events, kit off again. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy
from mathutils import Vector


def test():
    L.boot()
    drop = L.drop_mod()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    L.note("start_shot", L.shot("00_start"))
    L.note("shelf_before", L.active_shelf())
    L.note("regions", {r.type: (r.x, r.y, r.width, r.height) for r in L.area3d().regions})
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = body
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    L.view('FRONT', [body], dist_scale=1.1)
    yield L.sleep(0.8)
    L.check("kit on: our shelf is the active one", L.active_shelf() == "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf())
    L.note("kit_on_shot", L.shot("01_kit_on"))
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    T = L.to_px(sock["pos"])
    p0 = L.tile()
    L.note("socket_px", T); L.note("tile_px", p0)
    nb0 = len(rig.data.bones); names0 = L.scene_names()

    # ---- drag start patterns: does the drag start when the first move after the press is large (a fast hand)?
    patterns = [
        ("one_jump_to_target", [T], False),
        ("jump_40px_then_target", [(p0[0], p0[1] + 40), T], False),
        ("first_move_20px_then_target", [(p0[0] + 5, p0[1] + 20)] + L.line((p0[0] + 5, p0[1] + 20), T, 6), False),
        ("burst_10_moves_one_tick", L.line(p0, T, 10), True),
        ("burst_3_moves_one_tick", L.line(p0, T, 3), True),
        ("small_steps_like_builder", L.small_then(p0, T, 12), False),
    ]
    res = {}
    for name, path, burst in patterns:
        n0 = L.n_invokes()
        yield from L.press_drag(p0, path, burst=burst)
        inv = L.n_invokes() > n0
        kind = drop._preview["state"].get("kind") if inv else None
        sock_hot = drop._preview["state"].get("socket_index") if inv else None
        if inv:
            L.send('ESC', 'PRESS', *T); yield L.sleep(0.1); L.send('ESC', 'RELEASE', *T)
            yield L.sleep(0.3)
            L.send('LEFTMOUSE', 'RELEASE', *T)
        else:
            L.send('LEFTMOUSE', 'RELEASE', *T)
        yield L.sleep(0.6)
        res[name] = dict(invoked=inv, state=kind, socket_hot=sock_hot, bones_after=len(rig.data.bones), objects_same=(L.scene_names() == names0),
                         handlers=len(drop._session_handles))
        L.log("PATTERN", name, res[name])
        # move away and back so the tile is hovered fresh for the next pattern
        L.send('MOUSEMOVE', 'NOTHING', 600, 450); yield L.sleep(0.3)
    L.note("drag_patterns", res)
    L.check("nothing built or left by the pattern tests", len(rig.data.bones) == nb0 and L.scene_names() == names0 and not drop._session_handles,
            bones=len(rig.data.bones), objects=L.scene_names())

    # ---- the acceptance drop on the socket
    n0 = L.n_invokes()
    yield from L.press_drag(p0, L.small_then(p0, T, 12))
    L.check("drop invoked", L.n_invokes() > n0, inv=drop.INVOKES[n0:])
    st = drop._preview["state"]
    L.check("mid-drag state: ok on the socket", st.get("kind") == "ok" and st.get("socket_index") is not None, kind=st.get("kind"), reason=st.get("reason"))
    L.note("mid_shot", L.shot("02_mid_socket"))
    L.send('LEFTMOUSE', 'RELEASE', *T)
    yield L.sleep(1.2)
    L.note("after_shot", L.shot("03_after_release"))
    nb1 = len(rig.data.bones)
    L.check("released: bones added to the stand", nb1 > nb0, before=nb0, after=nb1)
    L.check("released: no new scene object (part asset not linked)", L.scene_names() == names0, objects=L.scene_names())
    L.check("released: no draw handler left", not drop._session_handles)
    L.note("mode_after_release", bpy.context.mode)
    L.note("active_after_release", bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None)
    # undo / redo as an artist does it: Ctrl+Z over the viewport
    vx, vy = 600, 450
    L.send('MOUSEMOVE', 'NOTHING', vx, vy); yield L.sleep(0.3)
    L.send('Z', 'PRESS', vx, vy, ctrl=True); yield L.sleep(0.05); L.send('Z', 'RELEASE', vx, vy, ctrl=True)
    yield L.sleep(1.0)
    rig = bpy.data.objects["Arm"]
    L.check("Ctrl+Z removes the arm in one step", len(rig.data.bones) == nb0, bones=len(rig.data.bones))
    L.send('Z', 'PRESS', vx, vy, ctrl=True, shift=True); yield L.sleep(0.05); L.send('Z', 'RELEASE', vx, vy, ctrl=True, shift=True)
    yield L.sleep(1.0)
    rig = bpy.data.objects["Arm"]
    L.check("Ctrl+Shift+Z brings it back", len(rig.data.bones) == nb1, bones=len(rig.data.bones))
    L.note("redo_shot", L.shot("04_after_redo"))
    # kit off again after a drop
    wm.bfa_rig_kit = False
    yield L.sleep(1.0)
    L.check("kit off after a drop: object shelf back", L.active_shelf() == "VIEW3D_AST_object", shelf=L.active_shelf())
    L.note("kit_off_shot", L.shot("05_kit_off"))


L.run(test)
