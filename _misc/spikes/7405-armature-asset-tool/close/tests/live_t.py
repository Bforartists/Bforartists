# SPDX-License-Identifier: GPL-2.0-or-later
"""The whole path on a 3D body in a real window with simulated events: Add > Armature > Armature Assets, drop an arm, drop a leg with X-Axis Mirror on, drag a handle of the
second drop as the very first action, Shift and Ctrl drags, Move Selected, switch the asset by a click, the move gizmo, Build by Enter, one Ctrl+Z.
run_live.ps1 -Script live_t.py -Tag t -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
import numpy as np
from mathutils import Vector
from bfa_rigging import drop, adjust as A, editor, overlay, tool, hint


def rpos(p):
    q = L.view_to_window(p)
    return (int(q[0]), int(q[1]))


def body_points(body):
    mw = body.matrix_world
    V = np.array([tuple(mw @ v.co) for v in body.data.vertices])
    lo, hi = V.min(0), V.max(0)
    H = hi[2] - lo[2]
    cx = (lo[0] + hi[0]) / 2

    def at_x(x):
        s = V[np.abs(V[:, 0] - x) < 0.015 * H]
        return Vector((x, float((s[:, 1].min() + s[:, 1].max()) / 2), float((s[:, 2].min() + s[:, 2].max()) / 2)))
    arm = at_x(cx + 0.27 * H)
    leg = Vector((cx + 0.06 * H, 0.0, lo[2] + 0.30 * H))
    return dict(arm=arm, leg=leg, H=H)


def region_origin():
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    return (r.x, r.y)


def handle(uid, name):
    return rpos(A.part(uid)["pos"][name])          # may lie under the hint strip: a handle stays draggable there


def hint_now():
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    return overlay.HINT.get(r.as_pointer())


def button_at(text):
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    h = overlay.HINT[r.as_pointer()]
    hits = [x for x in overlay.HIT[r.as_pointer()] if x[4]]
    i = h["buttons"].index(text)
    x0, y0, x1, y1 = hits[i][:4]
    return (int(r.x + (x0 + x1) / 2), int(r.y + (y0 + y1) / 2))


def drag(p0, p1, steps=8, **mods):
    L.send('MOUSEMOVE', 'NOTHING', *p0, **mods)
    yield L.sleep(0.25)
    L.send('LEFTMOUSE', 'PRESS', *p0, **mods)
    yield L.sleep(0.15)
    for k in range(1, steps + 1):
        L.send('MOUSEMOVE', 'NOTHING', *[int(v) for v in L.lerp(p0, p1, k / steps)], **mods)
        yield L.sleep(0.05)
    yield L.sleep(0.3)
    L.screenshot("dragging") if mods.get("shot") else None
    L.send('LEFTMOUSE', 'RELEASE', *p1, **mods)
    yield L.sleep(0.6)


def drop_tile(part, at):
    n0 = len(A.pending_new())
    yield from L.drag_part(part, at)
    L.screenshot("drag_%s" % part)
    L.send('LEFTMOUSE', 'RELEASE', *at)
    yield L.until(lambda: not drop._session_handles, 25.0)
    yield L.sleep(1.0)
    L.CUR[0] = tuple(at)


from live_t_common import back


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    yield from L.frame_on([body], height_px=420, centre_px=(520, 470))
    P = body_points(body)
    L.screenshot("00_empty")
    bpy.context.scene.cursor.location = (body.matrix_world.translation.x, 0.0, 0.0)          # the armature in the model's middle, as a centred model has it
    yield from E.add_armature_assets()
    yield L.sleep(1.0)
    rig = bpy.context.edit_object
    L.check("add menu: edit mode and tool", rig is not None and rig.type == 'ARMATURE' and tool.tool_on(bpy.context), mode=bpy.context.mode,
            tool=tool._tool_idname(bpy.context.workspace))
    w, a = L.area3d()
    L.check("shelf showing", L.region(a, 'ASSET_SHELF').height > 10, h=L.region(a, 'ASSET_SHELF').height)
    yield from L.frame_on([body], height_px=420, centre_px=(520, 480))
    L.screenshot("01_tool_on")
    L.check("hint at start", bool(hint_now()), hint=hint_now() and hint_now()["title"])
    yield from drop_tile("arm", rpos(P["arm"]))
    L.check("arm waits", len(A.pending_new()) == 1, parts=[p["label"] for p in A.parts()], invokes=drop.INVOKES[-1:] )
    L.screenshot("02_arm")
    rig.data.use_mirror_x = True
    yield L.sleep(0.4)
    yield from drop_tile("leg", rpos(P["leg"]))
    labels = [p["label"] for p in A.parts()]
    L.check("leg with mirror: both sides wait", len(A.pending_new()) == 3, parts=labels)
    L.screenshot("03_leg_mirrored")
    if len(A.pending_new()) < 3:
        return
    # the very first action after the second drop: drag a handle of the second dropped limb
    leg = A.current()
    other = next(p for p in A.pending_new() if p["variant"] == "leg" and p["uid"] != leg["uid"])
    name = leg["joint_names"][1]
    p0 = handle(leg["uid"], name)
    before, before_o = leg["pos"][name].copy(), other["pos"][name].copy()
    yield from drag(p0, (p0[0] + 40, p0[1] + 10))
    after, after_o = A.part(leg["uid"])["pos"][name], A.part(other["uid"])["pos"][name]
    L.check("second drop: first drag moves the handle", (after - before).length > 0.02, d=round((after - before).length, 4), at=p0)
    L.check("mirror follows live", (after_o - before_o).length > 0.02 and abs((after - before).x + (after_o - before_o).x) < 1e-3, d=[round((after - before).x, 4), round((after_o - before_o).x, 4)])
    L.screenshot("04_dragged_leg")
    # and the first limb (the arm), not active
    arm = next(p for p in A.pending_new() if p["variant"] == "arm")
    name_a = arm["joint_names"][1]
    p0 = handle(arm["uid"], name_a)
    for _n in range(2):
        L.send('MOUSEMOVE', 'NOTHING', *p0)
        yield L.sleep(0.05)
        L.send('LEFTMOUSE', 'PRESS', *p0)
        yield L.sleep(0.05)
        L.send('LEFTMOUSE', 'RELEASE', *p0)
        yield L.sleep(0.05)
    yield L.sleep(0.6)
    L.check("double click on another limb's handle switches", A.ADJ["sel"] == arm["uid"], sel=A.ADJ["sel"])
    b = arm["pos"][name_a].copy()
    yield from drag(p0, (p0[0], p0[1] + 30))
    L.check("then its handle drags", (A.part(arm["uid"])["pos"][name_a] - b).length > 0.02)
    # hover: the hint's line lights
    L.send('MOUSEMOVE', 'NOTHING', *handle(arm["uid"], name_a))
    yield L.sleep(0.6)
    h = hint_now()
    L.check("hint lights the drag line over a handle", h["lit"] == 'handle', lit=h["lit"], lines=h["lines"])
    L.screenshot("05_hover_handle")
    # Shift drag is fine
    p0 = handle(arm["uid"], name_a)
    b = A.part(arm["uid"])["pos"][name_a].copy()
    yield from drag(p0, (p0[0] + 60, p0[1]), shift=True)
    d_shift = (A.part(arm["uid"])["pos"][name_a] - b).length
    p0 = handle(arm["uid"], name_a)
    b = A.part(arm["uid"])["pos"][name_a].copy()
    yield from drag(p0, (p0[0] + 60, p0[1]))
    d_full = (A.part(arm["uid"])["pos"][name_a] - b).length
    L.check("shift drag is fine", 0 < d_shift < 0.3 * d_full, shift=round(d_shift, 4), full=round(d_full, 4))
    # the program's snap settings (increment) with its magnet on. BFA #7405: Ctrl now turns the tool's Snap the other way
    bpy.context.scene.tool_settings.use_snap = True
    p0 = handle(arm["uid"], name_a)
    b = A.part(arm["uid"])["pos"][name_a].copy()
    yield from drag(p0, (p0[0] + 47, p0[1] + 23))
    bpy.context.scene.tool_settings.use_snap = False
    d = A.part(arm["uid"])["pos"][name_a] - b
    step = d.length
    L.check("magnet on: the drag snaps to steps", any(all(abs(v / s - round(v / s)) < 1e-3 for v in d) for s in (0.1, 0.01)) and step > 0, d=[round(v, 5) for v in d],
            elements=list(bpy.context.scene.tool_settings.snap_elements_base))
    # Ctrl+Z steps the handles back
    before = A.part(arm["uid"])["pos"][name_a].copy()
    yield from E.key('Z', *L.CUR[0], ctrl=True)
    L.check("ctrl z takes one handle step back", (A.part(arm["uid"])["pos"][name_a] - before).length > 1e-3 and len(A.pending_new()) == 3)
    # box select and Move Selected (on the active asset only)
    A.select(leg["uid"])          # as one click in the sidebar list does
    yield L.sleep(0.4)
    pts = [handle(leg["uid"], n) for n in leg["joint_names"][1:3]]
    x0, x1 = min(p[0] for p in pts) - 14, max(p[0] for p in pts) + 14
    y0, y1 = min(p[1] for p in pts) - 14, max(p[1] for p in pts) + 14
    yield from drag((x0 - 20, y1), (x1, y0))
    sel = set(A.ADJ["selected"])
    L.check("box selects two handles", len(sel) >= 2, sel=sorted(sel))
    bpy.context.window_manager.bfa_rig_adj_mode = 'MOVE'
    yield L.sleep(0.4)
    L.screenshot("06_move_selected")
    b = {k: A.part(k[0])["pos"][k[1]].copy() for k in sel}
    far = (760, 300)
    yield from drag(far, (far[0] + 30, far[1]))
    moved = [(A.part(k[0])["pos"][k[1]] - v).length for k, v in b.items()]
    L.check("move selected: drag anywhere moves them together", min(moved) > 0.02 and max(moved) - min(moved) < 1e-4, moved=[round(m, 4) for m in moved])
    bpy.context.window_manager.bfa_rig_adj_mode = 'TWEAK'
    # G moves the selection
    b = {k: A.part(k[0])["pos"][k[1]].copy() for k in sel}
    L.send('MOUSEMOVE', 'NOTHING', 800, 300)
    yield L.sleep(0.2)
    yield from E.key('G', 800, 300)
    for k in range(1, 6):
        L.send('MOUSEMOVE', 'NOTHING', 800 - k * 6, 300)
        yield L.sleep(0.05)
    yield from E.click((770, 300))
    moved = [(A.part(k[0])["pos"][k[1]] - v).length for k, v in b.items()]
    L.check("G moves the selection", min(moved) > 0.02, moved=[round(m, 4) for m in moved])
    # click another asset's area to switch
    arm_p = A.part(arm["uid"])
    j = arm_p["joint_names"]
    mid = rpos((arm_p["pos"][j[0]] + arm_p["pos"][j[1]]) / 2)
    A.select(leg["uid"])
    yield L.sleep(0.3)
    sel0 = set(A.ADJ["selected"])
    pos0 = {p["uid"]: {n: v.copy() for n, v in p["pos"].items()} for p in A.parts()}
    yield L.sleep(0.6)          # past the double click time of the clicks before
    yield from E.click(mid)
    L.check("single click on another limb: active limb unchanged", A.ADJ.get("sel") == leg["uid"], sel=A.ADJ.get("sel"), want=leg["uid"])
    L.check("single click moves nothing", all((p["pos"][n] - v).length < 1e-6 for p in A.parts() for n, v in pos0[p["uid"]].items()))
    h = hint_now()
    L.check("hint says double-click over another limb", h["lit"] == 'other' and any("Double-click to switch to Arm.L" in x for x in h["lines"]), lit=h["lit"], lines=h["lines"])
    L.screenshot("07_other_hover")
    yield L.sleep(0.8)
    k = handle(arm["uid"], j[1])
    yield from drag(k, (k[0], k[1] + 30))
    L.check("drag on another limb's handle moves nothing", all((p["pos"][n] - v).length < 1e-6 for p in A.parts() for n, v in pos0[p["uid"]].items()) and A.ADJ.get("sel") == leg["uid"])
    yield L.sleep(0.8)
    for _n in range(2):
        L.send('MOUSEMOVE', 'NOTHING', *mid)
        yield L.sleep(0.05)
        L.send('LEFTMOUSE', 'PRESS', *mid)
        yield L.sleep(0.05)
        L.send('LEFTMOUSE', 'RELEASE', *mid)
        yield L.sleep(0.05)
    yield L.sleep(0.6)
    L.check("double click switches", A.ADJ.get("sel") == arm["uid"], sel=A.ADJ.get("sel"), want=arm["uid"])
    L.screenshot("07_switched")
    # the optional gizmo
    bpy.context.window_manager.bfa_rig_adj_gizmo = True
    A.ADJ["selected"] = {(arm["uid"], j[2])}
    A._redraw()
    yield L.sleep(0.6)
    L.screenshot("08_gizmo")
    bpy.context.window_manager.bfa_rig_adj_gizmo = False
    A.ADJ["selected"] = set()
    # snap zone: drag a leg's root near a socket of nothing / onto another handle
    k0 = handle(arm["uid"], j[1])
    k1 = handle(arm["uid"], j[2])
    L.send('MOUSEMOVE', 'NOTHING', *k0)
    yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *k0)
    yield L.sleep(0.2)
    leg_hip = handle(leg["uid"], leg["joint_names"][0])
    for k in range(1, 9):
        L.send('MOUSEMOVE', 'NOTHING', *[int(v) for v in L.lerp(k0, (leg_hip[0] + 4, leg_hip[1] + 3), k / 8)])
        yield L.sleep(0.05)
    yield L.sleep(0.4)
    L.check("snap zone lights at another handle", editor.STATE["drag"] and editor.STATE["drag"]["lit"] is not None, lit=editor.STATE["drag"] and editor.STATE["drag"]["lit"])
    L.screenshot("09_snap_zone")
    yield from E.key('ESC', *leg_hip)
    L.send('LEFTMOUSE', 'RELEASE', *leg_hip)
    yield L.sleep(0.5)
    L.check("esc cancels the drag", editor.STATE["drag"] is None and (handle(arm["uid"], j[1])[0] - k0[0]) ** 2 < 4)
    # Build by Enter
    n_obj = len(bpy.data.objects)
    groups0 = [g.name for g in body.vertex_groups]
    L.send('MOUSEMOVE', 'NOTHING', 800, 300)
    yield L.sleep(0.2)
    yield from E.key('RET', 800, 300)
    yield L.sleep(2.0)
    # BFA #7405: Build stays in Edit Mode and picks Tweak
    L.check("Build stays in Edit Mode, Tweak picked", bpy.context.mode == 'EDIT_ARMATURE' and tool._tool_idname(bpy.context.window_manager.windows[0].workspace) == tool.TWEAK, mode=bpy.context.mode)
    yield from back()
    rig = bpy.context.edit_object
    L.check("enter builds", rig is not None and len(A.asset_colls(rig)) == 3 and not A.pending_new(), colls=rig and [c.name for c in A.asset_colls(rig)], mode=bpy.context.mode,
            bones=rig and len(rig.data.edit_bones))
    L.screenshot("10_built")
    body_name = body.name
    groups1 = [g.name for g in bpy.data.objects[body_name].vertex_groups]
    mods1 = [m.type for m in bpy.data.objects[body_name].modifiers]
    yield from E.key('Z', 800, 300, ctrl=True)
    yield L.sleep(2.0)
    rig = bpy.context.edit_object
    body = bpy.data.objects[body_name]
    L.check("one ctrl z takes the build back", rig is not None and not A.asset_colls(rig) and [g.name for g in body.vertex_groups] == groups0,
            mode=bpy.context.mode, colls=rig and [c.name for c in A.asset_colls(rig)], groups=len(body.vertex_groups), groups_built=len(groups1), mods=[m.type for m in body.modifiers], mods_built=mods1,
            objects=(len(bpy.data.objects), n_obj))
    L.screenshot("11_after_undo")
    L.log("after undo: parts", [(p["label"], p["kind"]) for p in A.parts()])
    yield from E.key('Z', 800, 300, ctrl=True, shift=True)
    yield L.sleep(2.0)
    rig = bpy.context.object
    L.check("redo brings it back", rig is not None and len(A.asset_colls(rig)) == 3, mode=bpy.context.mode)
    L.screenshot("12_redo")


L.run(test)
