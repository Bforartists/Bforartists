# SPDX-License-Identifier: GPL-2.0-or-later
"""Review R-REGRESS: round 3's acceptance on the round 4 code, on the torso stand. Shelf switch (object shelf, kit on: our shelf with three tiles, kit off:
object shelf back), an Arm dropped on the stand's socket, the wrist socket of that arm, Ctrl+Z / Ctrl+Shift+Z, wheel (variant), F (flip), Esc (nothing built),
release over the shelf (nothing built), click on the tile then click in the viewport (builds). -- <backend> <tag>"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot as RV
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def nbones():
    return {o.name: len(o.data.bones) for o in bpy.data.objects if o.type == 'ARMATURE'}


def key(k, ctrl=False, shift=False):
    L.send(k, 'PRESS', *L.CUR[0], ctrl=ctrl, shift=shift); yield L.sleep(0.1)
    L.send(k, 'RELEASE', *L.CUR[0], ctrl=ctrl, shift=shift); yield L.sleep(0.8)


def test():
    wm = bpy.context.window_manager
    w, a = L.area3d()
    a.spaces.active.show_region_asset_shelf = True
    yield L.sleep(0.8)
    L.check("kit off: the object shelf", L.active_shelf() == "VIEW3D_AST_object", shelf=L.active_shelf())
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    L.check("kit on: the rig parts shelf", L.active_shelf() == "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf())
    body = bpy.data.objects["BIPED Light"]
    L.deselect_all()
    yield from L.frame_on([body], 'FRONT', height_px=430, centre_px=(500, 410))
    L.screenshot("00_kit_on_shelf")
    S = drop.find_sockets(bpy.context.scene, "limb_root")
    L.OUT["sockets"] = [s["label"] for s in S]
    p = L.view_to_window(S[0]["pos"])
    b0 = nbones()
    yield from L.drag_part("arm", p)
    yield L.sleep(0.6)
    st = L.state()
    L.check("socket: hot socket under the cursor", st.get("socket_index") is not None, kind=st.get("kind"))
    yield from L.release_and_wait()
    b1 = nbones()
    L.check("socket drop built bones", sum(b1.values()) > sum(b0.values()), before=b0, after=b1)
    L.screenshot("01_socket_built")
    # the wrist socket of the arm just built
    W_ = [s for s in drop.find_sockets(bpy.context.scene, "digit_root")]
    L.OUT["wrist_sockets"] = [s["label"] for s in W_]
    if W_:
        yield from L.drag_part("arm", L.view_to_window(W_[0]["pos"]))
        yield L.sleep(0.6)
        st = L.state()
        hot = st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None
        yield from L.release_and_wait()
        b2 = nbones()
        rig = bpy.data.objects[W_[0]["armature"]]
        roots = [b.name for b in rig.data.bones if b.parent is not None and b.parent.name == W_[0]["bone"]]
        L.check("wrist socket: a part built on it, its roots on the hand bone", sum(b2.values()) > sum(b1.values()) and len(roots) > 0, hot=hot, roots=roots[:4])
        # Ctrl+Z / Ctrl+Shift+Z
        L.CUR[0] = (520, 300); L.send('MOUSEMOVE', 'NOTHING', 520, 300); yield L.sleep(0.3)
        yield from key('Z', ctrl=True)
        b3 = nbones()
        yield from key('Z', ctrl=True, shift=True)
        b4 = nbones()
        L.check("Ctrl+Z removes the wrist part, Ctrl+Shift+Z brings it back", b3 == b1 and b4 == b2, after_undo=b3, after_redo=b4)
    # wheel, F, Esc on the stand's left arm (bare arm of the bound mesh: offered into the stand's rig)
    pl = L.view_to_window(body.matrix_world @ Vector((0.55, 0.0, 1.41)))
    before = nbones()
    yield from L.drag_part("arm", pl)
    yield L.sleep(0.6)
    v0 = wm.bfa_rig_variant
    L.send('WHEELUPMOUSE', 'PRESS', *L.CUR[0]); yield L.sleep(0.6)
    v1 = wm.bfa_rig_variant
    t = L.state().get("tube") or {}
    r0 = t.get("points", [None])[0] if t.get("points") else None
    L.send('F', 'PRESS', *L.CUR[0]); yield L.sleep(0.1); L.send('F', 'RELEASE', *L.CUR[0]); yield L.sleep(0.6)
    t = L.state().get("tube") or {}
    r1 = t.get("points", [None])[0] if t.get("points") else None
    L.check("wheel changes the variant", v1 != v0, before=v0, after=v1)
    L.check("F flips the root end", r0 is not None and r1 is not None and (Vector(r0) - Vector(r1)).length > 0.2, kind=L.state().get("kind"))
    L.screenshot("02_wheel_flip")
    L.send('ESC', 'PRESS', *L.CUR[0]); yield L.sleep(0.15); L.send('ESC', 'RELEASE', *L.CUR[0]); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0]); yield L.sleep(0.6)
    L.check("Esc: nothing built, no handler, flip and variant of the next drag", nbones() == before and not drop._session_handles, after=nbones(), flip=wm.bfa_rig_flip_root)
    wm.bfa_rig_variant = "arm"
    # release over the shelf
    yield from L.drag_part("arm", pl)
    yield L.sleep(0.4)
    sh = L.tile_pos("spine")
    yield from L.mv((sh[0] + 200, sh[1]), steps=6)
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0]); yield L.sleep(0.8)
    L.check("release over the shelf: nothing built", nbones() == before and not drop._session_handles, after=nbones())
    # click on the tile, then a click in the viewport on the stand's socket (the socket is used already: the arm part goes onto it again)
    tp = L.tile_pos("arm")
    L.CUR[0] = tp
    L.send('MOUSEMOVE', 'NOTHING', *tp); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *tp); yield L.sleep(0.08); L.send('LEFTMOUSE', 'RELEASE', *tp); yield L.sleep(0.6)
    inv = drop.INVOKES[-1] if drop.INVOKES else {}
    yield from L.mv(pl, steps=8)
    yield L.sleep(0.6)
    L.send('LEFTMOUSE', 'PRESS', *L.CUR[0]); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0])
    yield L.until(lambda: not drop._session_handles, 10.0)
    yield L.sleep(0.8)
    L.check("click on the tile, click in the viewport: builds", sum(nbones().values()) > sum(before.values()), invoke=dict(type=inv.get("type"), value=inv.get("value")), after=nbones())
    wm.bfa_rig_kit = False
    yield L.sleep(0.8)
    L.check("kit off again: object shelf back", L.active_shelf() == "VIEW3D_AST_object", shelf=L.active_shelf())
    L.check("no draw handler left", not drop._session_handles)


L.run(test, limit=175.0)
