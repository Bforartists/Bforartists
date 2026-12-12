# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live GUESS: pictures of the guesses an artist sees. A real drag of the Arm tile onto the alien arm and onto the skeleton arm, release (the adjust mode opens),
screenshots from the front and from the side (numpad 3); the robot arm from the side. What the scene holds after each Cancel (temporary objects of the group guess).
-- <backend> <tag>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lv_lib as L
import bpy, json
from mathutils import Vector
A = L.A


def centre(o):
    return sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8


def one(label, objs, aim_obj, aim_frac=0.5):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield from L.frame(objs, 'FRONT', px=480, centre=(560, 400))
    c0 = L.scene_census()
    me = aim_obj.data
    import numpy as np
    n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(n, 3)
    M = np.array(aim_obj.matrix_world); P = co.astype(np.float64) @ M[:3, :3].T + M[:3, 3]
    z = np.percentile(P[:, 2], 100 * aim_frac)
    i = int(np.argmin(np.abs(P[:, 2] - z) + 0.2 * np.abs(P[:, 0] - np.median(P[:, 0]))))
    tgt = L.to_win(Vector(P[i]))
    yield from L.drag_tile(0, tgt)
    st = L.drop._preview["state"]
    L.note(label + "_mid_drag", dict(kind=st.get("kind"), guess=(st.get("guess") or {}).get("kind"), text=(st.get("guess") or {}).get("text"), targets=len(st.get("targets") or [])))
    L.screenshot(label + "_01_mid_drag")
    yield from L.release_drop()
    L.check(label + ": the release opened the adjust mode", A.active(), guess=A.ADJ.get("guess_text"), skin=A.ADJ.get("skin_info"))
    if not A.active():
        return
    L.note(label + "_anchors", {n: [round(x, 3) for x in p] for (pi, n), p in L.anchors().items()})
    L.screenshot(label + "_02_front")
    yield from L.mv((300, 600)); yield from L.key('NUMPAD_3')
    yield L.sleep(0.5)
    L.screenshot(label + "_03_side")
    with L.override():
        bpy.ops.bfa_rig.adjust_cancel()
    yield L.sleep(0.5)
    c1 = L.scene_census()
    L.check(label + ": Cancel leaves nothing behind (objects, meshes, orphans, temporary names)", {k: v for k, v in c1.items() if k != "offer"} == {k: v for k, v in c0.items() if k != "offer"}, before=c0, after=c1)


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    al = [bpy.data.objects["Volume173_Volume172_0"], bpy.data.objects["Volume173_Volume81_copy000_0"]]
    yield from one("alien", al, al[0], 0.6)
    sk = bpy.data.objects["Object_4"]
    yield from one("skeleton", [sk], sk, 0.7)
    col = bpy.data.collections["NoRig-Arm-RobotParts"]
    pieces = [o for o in col.objects if o.type == 'MESH']
    yield from one("robot", pieces, bpy.data.objects["Arm_Prosthetic_Mat_0"], 0.5)


L.run(test)
