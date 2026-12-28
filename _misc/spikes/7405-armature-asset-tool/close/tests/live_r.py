# SPDX-License-Identifier: GPL-2.0-or-later
"""A hand-made armature (skinned and not), re-adjusting a built asset, redraw times, tool off and on, another tool and Edit Mode left mid-session, the guided steps on a rig
of one's own with a captured picture, Save, and a file saved and opened mid-session.  run_t.ps1 -Script live_r.py -Tag r"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
import numpy as np
from mathutils import Vector
from bfa_rigging import drop, adjust as A, editor, overlay, tool, hint, picture, partedit, wizard as W
from live_t_common import *
import json


def over():
    w, a = L.area3d()
    return bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW'))


def body_obj():
    return max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))


def make_armature(name, bones, at=(0, 0, 0)):
    with over():
        if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        arm = bpy.data.armatures.new(name)
        ob = bpy.data.objects.new(name, arm)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = at
        for o in bpy.context.view_layer.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode='EDIT')
        prev = None
        for n, h, t in bones:
            e = arm.edit_bones.new(n)
            e.head, e.tail = h, t
            if prev is not None:
                e.parent, e.use_connect = prev, True
            prev = e
            e.select = e.select_head = e.select_tail = True
    return ob


def mode(m):
    with over():
        bpy.ops.object.mode_set(mode=m)


def set_tool(name):
    with over():
        bpy.ops.wm.tool_set_by_id(name=name)


def redraw_ms(n=30):
    import time
    with over():
        t = time.perf_counter()
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=n)
        return (time.perf_counter() - t) * 1000.0 / n


def bones_shown():
    w, a = L.area3d()
    return a.spaces.active.overlay.show_bones


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    body = body_obj()
    body_name = body.name
    cx = body.matrix_world.translation.x
    yield from L.frame_on([body], height_px=420, centre_px=(520, 470))
    arm_at = None
    V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
    H = V[:, 2].max() - V[:, 2].min()
    s = V[np.abs(V[:, 0] - (cx + 0.27 * H)) < 0.015 * H]
    arm_at = Vector((cx + 0.27 * H, float(s[:, 1].mean()), float(s[:, 2].mean())))

    # ---- a hand-made armature with one root bone: skinned (A), not skinned (B)
    for skinned in (True, False):
        tag = "skinned" if skinned else "unskinned"
        ob = make_armature("Hand_" + tag, [("root", (0, 0, 0), (0, 0, 0.3))], at=(cx, 0, 0))
        b = bpy.data.objects[body_name]
        for m in [m for m in b.modifiers if m.type == 'ARMATURE']:
            b.modifiers.remove(m)
        if skinned:
            b.modifiers.new("Armature", 'ARMATURE').object = ob
        if not tool.tool_on(bpy.context):
            with over():
                bpy.ops.bfa_rig.tool_toggle()
        yield L.sleep(0.8)
        L.check("%s: button's operator turns the tool on, Bones setting left alone" % tag, tool.tool_on(bpy.context) and bones_shown())
        yield from drop_tile("arm", rpos(arm_at))
        inv = drop.INVOKES[-1]
        L.check("%s: drop target" % tag, inv["allowed"] == ([body_name] if skinned else []) and len(A.pending_new()) == 1, allowed=inv["allowed"], parts=[p["label"] for p in A.parts()])
        L.screenshot("01_%s_dropped" % tag)
        yield from E.key('RET', 800, 300)
        yield L.sleep(2.0)
        yield from back()
        rig = bpy.context.edit_object
        ok = rig is not None and A.asset_colls(rig)
        top = []
        if ok:
            names = set(json.loads(A.asset_colls(rig)[0]["bfa_rigging_bones"]))
            top = sorted({rig.data.edit_bones[n].parent.name for n in names if rig.data.edit_bones[n].parent is not None and rig.data.edit_bones[n].parent.name not in names})
        L.check("%s: built onto the root bone" % tag, ok and top == ["root"], parents=top)
        L.screenshot("02_%s_built" % tag)

    # ---- re-adjust the built asset: the first drag, live bones, redraw times
    rig = bpy.context.edit_object
    p = next(x for x in A.parts() if x["kind"] == "built")
    A.select(p["uid"])
    yield L.sleep(0.4)
    name = p["joint_names"][1]
    p0 = handle(p["uid"], name)
    b = p["pos"][name].copy()
    yield from drag(p0, (p0[0], p0[1] + 35))
    p = A.current()
    L.check("built asset: handle drags, change waits", p is not None and (p["pos"][name] - b).length > 0.02 and len(A.pending()) == 1)
    L.screenshot("03_readjust_live")
    import time
    bones = {n: (h, t) for n, h, t, _s in overlay._rig_bones(rig)}
    t0 = time.perf_counter()
    for _ in range(200):
        out = overlay.live_bones(rig, p, bones)
    per = (time.perf_counter() - t0) * 1000 / 200
    ms_tool = redraw_ms()
    set_tool("builtin.select_box")
    yield L.sleep(0.8)
    ms_off = redraw_ms()
    L.check("another tool: the change is kept", len(A.pending()) == 1 and bones_shown() and not tool.tool_on(bpy.context), shown=bones_shown(), waiting=len(A.pending()))
    L.screenshot("04_other_tool")
    set_tool(tool.TOOL_ID)
    yield L.sleep(0.8)
    L.check("tool back: the change is there", len(A.pending()) == 1 and bones_shown() and (A.current()["pos"][name] - b).length > 0.02)
    L.check("redraw times", ms_tool < 50, live_bones_ms=round(per, 3), bones=len(out), redraw_ms_tool=round(ms_tool, 1), redraw_ms_plain=round(ms_off, 1),
            fps_tool=round(1000 / ms_tool), fps_plain=round(1000 / ms_off))
    mode('OBJECT')
    yield L.sleep(0.8)
    L.check("edit mode left: change kept", bones_shown() and len(A.pending()) == 1)
    L.screenshot("05_left_edit")
    mode('EDIT')
    yield L.sleep(0.8)
    L.check("edit mode back: the change is there", len(A.pending()) == 1 and tool.tool_on(bpy.context) and bones_shown())
    yield from E.key('RET', 800, 300)
    yield L.sleep(2.0)
    rig = bpy.context.edit_object
    anchors = A.asset_colls(rig)[0]["bfa_rigging_anchors"]
    L.check("apply", not A.pending())
    yield from E.key('Z', 800, 300, ctrl=True)
    yield L.sleep(1.5)
    rig = bpy.context.edit_object
    L.check("one ctrl z takes the apply back", rig is not None and A.asset_colls(rig)[0]["bfa_rigging_anchors"] != anchors, mode=bpy.context.mode)
    yield from E.key('Z', 800, 300, ctrl=True, shift=True)
    yield L.sleep(1.5)
    rig = bpy.context.edit_object
    L.check("redo", rig is not None and A.asset_colls(rig)[0]["bfa_rigging_anchors"] == anchors)

    # ---- the guided steps on a rig of one's own
    own = make_armature("Own", [("a", (0.22, 0, 1.43), (0.45, 0.02, 1.43)), ("b", (0.45, 0.02, 1.43), (0.68, 0, 1.43)), ("c", (0.68, 0, 1.43), (0.82, 0, 1.43))], at=(cx, 0, 0))
    yield L.sleep(1.0)
    set_tool(tool.MAKE_ID)          # BFA #7405: making an asset is its own tool now
    yield L.sleep(0.8)
    h = hint_now()
    L.check("own rig: the make tool's guide offers Start", h is not None and "Start" in h["buttons"], hint=h and h["title"], buttons=h and h["buttons"])
    L.screenshot("06_own")
    yield from E.click(button_at("Start"), settle=1.2)
    L.check("wizard starts in edit mode", W.active() and bpy.context.mode == 'EDIT_ARMATURE', step=W.WZ.get("step"))
    if not W.active():
        return
    L.screenshot("07_wizard_what")
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    cards = W.cards(a, r)
    t, x, y, cw, ch = next((c for c in cards if c[0] == "arm"), cards[0])
    yield from E.click((int(r.x + x + cw / 2), int(r.y + y + ch / 2)), settle=1.2)
    L.check("a picture chooses what it is", W.step() == "bend", step=W.step())
    L.screenshot("08_wizard_bend")
    k = 0
    while W.step() == "bend" and k < 8:
        yield from E.click(button_at("Next"), settle=0.8)
        k += 1
    L.check("Next in the strip walks the bends", W.step() == "attach", step=W.step())          # BFA #7405: the step that only showed a try-out drag is gone
    L.screenshot("10_wizard_attach")
    yield from E.click(button_at("Next"), settle=0.8)
    L.check("name step", W.step() == "name", step=W.step())
    W.WZ["name"] = "Test Arm Asset"
    yield from E.click(button_at("Capture Picture"), settle=0.6)          # BFA #7405: now a square drawn anywhere, taken on release
    a0, b0 = (640, 520), (840, 320)
    L.send('MOUSEMOVE', 'NOTHING', *a0)
    yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'PRESS', *a0)
    yield L.sleep(0.1)
    for i in range(1, 6):
        L.send('MOUSEMOVE', 'NOTHING', int(a0[0] + (b0[0] - a0[0]) * i / 5), int(a0[1] + (b0[1] - a0[1]) * i / 5))
        yield L.sleep(0.05)
    L.send('LEFTMOUSE', 'RELEASE', *b0)
    yield L.sleep(0.4)
    L.screenshot("10_capture_drawn")
    yield L.sleep(1.5)
    L.check("picture captured", bool(picture.PICKED["path"]) and os.path.isfile(picture.PICKED["path"]), path=os.path.basename(picture.PICKED["path"]))
    import shutil
    if picture.PICKED["path"]:
        shutil.copy(picture.PICKED["path"], os.path.join(L.W, "screens", "%s_captured_picture.png" % L.TAG))
    w, a = L.area3d()
    a.spaces.active.show_region_ui = True
    ui = L.region(a, 'UI')
    try:
        ui.active_panel_category = "Rig"
    except Exception:
        pass
    yield L.sleep(1.2)
    L.screenshot("11_wizard_name")
    yield from E.click(button_at("Save Asset"), settle=2.0)
    own = bpy.context.edit_object or bpy.data.objects.get("Own")
    L.check("saved as an asset", own is not None and own.asset_data is not None, asset=own is not None and own.asset_data is not None, mode=bpy.context.mode,
            preview=own is not None and own.preview is not None and list(own.preview.image_size))
    L.screenshot("12_saved")
    if W.active():
        W.end()
    if partedit.active():
        with over():
            bpy.ops.bfa_rig.part_done()
    yield L.sleep(1.5)
    L.screenshot("13_after_save")

    # ---- a file saved and opened while something waits
    mode('OBJECT')
    with over():
        bpy.ops.bfa_rig.armature_assets_add()
    bpy.context.object.location = (cx, 0, 0)
    yield L.sleep(1.0)
    yield from drop_tile("arm", rpos(arm_at))
    L.check("one waits", len(A.pending()) == 1)
    path = os.path.join(L.W, "tmp", "live_r_mid.blend")
    with over():
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    yield L.sleep(1.0)
    L.check("save keeps the session", len(A.pending()) == 1 and bones_shown())
    L.screenshot("14_saved_mid")
    with over():
        bpy.ops.wm.open_mainfile(filepath=path)
    yield L.sleep(2.5)
    L.check("open: the waiting asset is back", len(A.pending()) == 1, mode=bpy.context.mode, shown=bones_shown(),
            on=tool.tool_on(bpy.context))
    L.screenshot("15_opened")
    os.remove(path)


L.run(test, limit=170.0)
