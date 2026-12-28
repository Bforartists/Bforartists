# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: point 19, a limb dragged to a waiting spine's socket, release near it; the link while it waits and after Build. Points 7 to 9: the tool settings. Point 17: the
picture drawn as a square. run_live.ps1 -Script live_socket.py -Tag sock -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
import json
from mathutils import Vector
from bfa_rigging import drop, adjust as A, tool, overlay, picture, wizard
import live_t_common as T
from live_pix import limb_point


def wreg():
    return L.region(L.area3d()[1], 'WINDOW')


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on(ms, height_px=440, centre_px=(520, 450))
    H = body.dimensions.z
    rig = bpy.context.edit_object
    rig.data.use_mirror_x = True
    yield from T.drop_tile("spine", T.rpos(Vector((0, 0, 0.6 * H))))
    spine = A.current()
    L.check("a spine waits", spine is not None and spine["sock_names"], socks=spine and spine["sock_names"])
    hip = spine["pos"]["sock_hip_L"]
    at = T.rpos(hip)
    near = (at[0] + 16, at[1] - 12)          # beside the socket, inside its hot zone
    yield from L.drag_part("leg", near)
    yield L.sleep(0.8)
    st = drop._preview["state"]
    i = st.get("socket_index")
    L.check("while dragging near the socket it is the hot one", i is not None and st["sockets"][i]["bone"] == "SOCK-hip.L", got=None if i is None else st["sockets"][i]["bone"], kind=st.get("kind"))
    L.screenshot("socket_hot")
    L.send('LEFTMOUSE', 'RELEASE', *near)
    yield L.until(lambda: not drop._session_handles, 25.0)
    yield L.sleep(1.0)
    leg = next((p for p in A.parts() if p["label"] == "Leg.L"), None)
    off = None if leg is None else (leg["pos"][leg["joint_names"][0]] - spine["pos"]["sock_hip_L"]).length
    L.check("released beside the socket: the leg starts on it", off is not None and off < 1e-3, off=off, parts=[p["label"] for p in A.parts()])
    if leg is not None:
        ankle = leg["pos"][leg["joint_names"][2]]
        L.check("and follows the mesh from there to the foot", ankle.z < 0.2 * H and abs(ankle.x - hip.x) < 0.1 * H, ankle=tuple(ankle))
    L.send('MOUSEMOVE', 'NOTHING', 200, 600)
    yield L.sleep(0.8)
    title = overlay.HINT[wreg().as_pointer()]["title"]
    L.check("the guide names what it is attached to", "attached to Spine: hip L" in title, title=title)
    L.screenshot("socket_waiting")
    # tool settings: the flips and Mirror to Other Side by the mirror button, the options in the stock popover
    L.screenshot("tool_settings_build")
    with L.override():
        bpy.ops.wm.call_panel(name="VIEW3D_PT_tools_armatureedit_options")
    yield L.sleep(0.8)
    L.screenshot("options")
    yield from E.key('ESC', 200, 600)
    yield from E.key('RET', int(at[0]) - 260, int(at[1]) + 120)
    yield L.sleep(3.0)
    rig = bpy.context.object
    parents = {}
    for c in rig.data.collections_all:
        if "bfa_rigging_bones" in c and c.get("bfa_rig_kind") != "spine":
            bs = [b for b in json.loads(c["bfa_rigging_bones"]) if b in rig.data.bones]
            parents[c.name] = sorted({rig.data.bones[b].parent.name for b in bs if rig.data.bones[b].parent and rig.data.bones[b].parent.name not in bs})
    L.check("after Build each leg is the child of its side's socket", "SOCK-hip.L" in parents.get("Leg.L", []) and "SOCK-hip.R" in parents.get("Leg.R", []), mode=bpy.context.mode, parents=parents)
    # ---- the picture: Make Armature Asset on bones of its own
    with L.override():
        bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(0.8)
    with L.override():
        bpy.ops.armature.select_all(action='DESELECT')
        eb = bpy.context.edit_object.data.edit_bones
        for b in eb:
            if b.name.startswith("DEF-") and b.name.endswith(".L") and ("shin" in b.name or "thigh" in b.name or "foot" in b.name):
                b.select = b.select_head = b.select_tail = True
        bpy.ops.bfa_rig.make_toggle()
    yield L.sleep(0.8)
    L.screenshot("tool_settings_make_idle")
    with L.override():
        bpy.ops.bfa_rig.make_asset()
    yield L.sleep(0.8)
    L.screenshot("make_guide")
    reg = wreg()
    a, b = (reg.x + reg.width - 300, reg.y + 420), (reg.x + reg.width + 60, reg.y + 260)          # across the view and the sidebar
    with L.override():
        bpy.ops.bfa_rig.picture_capture('INVOKE_DEFAULT')
    yield L.sleep(0.4)
    L.send('MOUSEMOVE', 'NOTHING', *a); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'PRESS', *a); yield L.sleep(0.1)
    for k in range(1, 6):
        L.send('MOUSEMOVE', 'NOTHING', int(a[0] + (b[0] - a[0]) * k / 5), int(a[1] + (b[1] - a[1]) * k / 5)); yield L.sleep(0.05)
    L.send('LEFTMOUSE', 'RELEASE', *b); yield L.sleep(0.5)
    yield L.sleep(0.8)
    path = picture.PICKED["path"]
    size = None
    if path and os.path.isfile(path):
        img = bpy.data.images.load(path, check_existing=False); size = tuple(img.size); bpy.data.images.remove(img)
    L.check("letting go takes it: a 256 px picture, nothing left on the screen", size == (256, 256) and not picture.CAPTURE["handles"], size=size)
    yield L.sleep(0.5)
    L.screenshot("captured")
    L.check("the make tool's steps are still where they were", wizard.active() and tool.wizard_on(bpy.context))


L.run(test)
