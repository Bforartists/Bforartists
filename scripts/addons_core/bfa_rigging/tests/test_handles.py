# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The handles of the Build Rig from Assets tool, on their data (#7201). Guards: moving handles (one, several, linked
ones), their own undo and redo step by step, a drag that is cancelled or moves nothing, Remove of a waiting asset,
Cancel, Flip Root, changing a built asset again, the shape of the bend arrow and the look of the preview (no rings).
The gesture itself (Shift, an axis, cancel, single and double click, an asset carried by a click) runs on a made-up view
and made-up events. What is drawn, and the events as the program sends them, need a window and are not covered here.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_handles.py
"""

import os
import sys
import types

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math

import kit_tool as kit
from kit_tool import A, Vector, bpy, check, section
from mathutils import Matrix

from bfa_rigging import drop, editor, overlay

STEP = Vector((0.03, 0.0, 0.02))


def history():
    return len(A.ADJ.get("undo", ())), len(A.ADJ.get("redo", ()))


def start(*limbs):
    kit.open_body3d()
    rig = kit.new_armature()
    for kind, side in limbs:
        kit.add(kind, side)
    return rig


def where(p):
    return {n: v.copy() for n, v in p["pos"].items()}


def same(p, pos):
    return all((p["pos"][n] - pos[n]).length < 1e-6 for n in pos)


@section
def one_handle():
    start(("arm", "L"), ("leg", "L"))
    arm, leg = A.pending_new()
    n = arm["joint_names"][1]
    was, other = where(arm), where(leg)
    before_move = history()
    A.push_history()
    A.move_anchor(arm["uid"], n, was[n] + STEP)
    check("the handle goes where it is put", (arm["pos"][n] - was[n] - STEP).length < 1e-6 and n in arm["moved"])
    check("no other handle of the asset moves", all((arm["pos"][k] - was[k]).length < 1e-6 for k in was if k != n))
    check("no handle of another asset moves", same(leg, other))
    check("one step in the history", history() == (before_move[0] + 1, 0), history=history(), before=before_move)
    r = bpy.ops.bfa_rig.adjust_undo()
    check("handle undo", r == {'FINISHED'} and same(arm, was) and n not in arm["moved"], r=str(r))
    r = bpy.ops.bfa_rig.adjust_redo()
    check(
        "handle redo",
        r == {'FINISHED'} and (
            arm["pos"][n] -
            was[n] -
            STEP).length < 1e-6 and n in arm["moved"],
        r=str(r))
    check("two waiting after undo and redo", kit.labels() == ["Arm.L", "Leg.L"], parts=kit.labels())


@section
def several_handles():
    start(("arm", "L"))
    p = A.current()
    names = p["joint_names"][1:3]
    keys = {(p["uid"], n) for n in names}
    was = where(p)
    A.ADJ["selected"] = set(keys)
    A.push_history()          # one step for one drag
    for n in names:
        A.move_anchor(p["uid"], n, was[n] + STEP)
    check("both selected handles moved", all((p["pos"][n] - was[n] - STEP).length < 1e-6 for n in names))
    A.history_undo()
    check("one undo puts both back", same(p, was))
    check("the handles stay selected", A.ADJ["selected"] == keys, selected=A.ADJ["selected"])
    A.history_redo()
    check("one redo moves both again", all((p["pos"][n] - was[n] - STEP).length < 1e-6 for n in names))


@section
def steps_in_order():
    """two moves are two steps: each undo takes back one, each redo gives back one"""
    start(("arm", "L"))
    p = A.current()
    n = p["joint_names"][1]
    was = p["pos"][n].copy()
    base = history()[0]
    for k in (1, 2):
        A.push_history()
        A.move_anchor(p["uid"], n, was + STEP * k)
    seen = []
    for op in ("adjust_undo", "adjust_undo", "adjust_redo", "adjust_redo"):
        getattr(bpy.ops.bfa_rig, op)()
        seen.append(round((p["pos"][n] - was).length / STEP.length, 4))
    check("undo, undo, redo, redo", seen == [1.0, 0.0, 1.0, 2.0], seen=seen)
    check("the history is back to two steps", history() == (base + 2, 0), history=history())


@section
def a_drag_that_ends():
    """what the end of a drag does with the history (editor._Drag.finish)"""
    start(("arm", "L"))
    p = A.current()
    key = (p["uid"], p["joint_names"][1])
    was = p["pos"][key[1]].copy()
    base = history()

    def drag(move, cancel):
        d = editor._Drag()
        d.starts = {key: p["pos"][key[1]].copy()}
        A.push_history()
        if move:
            A.move_anchor(key[0], key[1], was + STEP)
        d.finish(bpy.context, cancel)

    drag(move=True, cancel=True)
    check("cancelled: the handle is back", (p["pos"][key[1]] - was).length < 1e-6)
    check("cancelled: no step and no redo left", history() == (base[0], 0), history=history(), base=base)
    drag(move=False, cancel=False)
    check("moved nothing: no step", history() == (base[0], 0), history=history())
    drag(move=True, cancel=False)
    check("moved: one step", history() == (base[0] + 1, 0), history=history())


def front_view(size=1000, metres=2.0):
    """what the gesture reads of a view: 1000 x 1000 pixels, orthographic, from the front, 2 m wide, so that a pixel is
    2 mm"""
    view = Matrix.Rotation(math.radians(-90.0), 4, 'X')
    window = Matrix.Diagonal((2.0 / metres, 2.0 / metres, -0.01, 1.0))
    c = bpy.context
    return types.SimpleNamespace(
        region=types.SimpleNamespace(width=size, height=size, type='WINDOW', tag_redraw=lambda: None,
                                     as_pointer=lambda: 0),
        region_data=types.SimpleNamespace(view_matrix=view, window_matrix=window, perspective_matrix=window @ view,
                                          is_perspective=False, view_perspective='ORTHO'),
        scene=c.scene, window_manager=c.window_manager, preferences=c.preferences, workspace=None,
        edit_object=c.edit_object, evaluated_depsgraph_get=c.evaluated_depsgraph_get)


def at(x, y, **keys):
    keys = {**dict(shift=False, ctrl=False, alt=False, type='MOUSEMOVE', value='NOTHING'), **keys}
    return types.SimpleNamespace(mouse_region_x=x, mouse_region_y=y, mouse_x=x, mouse_y=y, **keys)


class Gesture(editor._Drag):
    grab = False


@section
def dragging():
    """the handles follow the mouse: 1:1, a tenth with Shift, along one axis, all the selected ones alike"""
    start(("arm", "L"))
    view = front_view()
    view.scene.bfa_rig_snap = False
    p = A.current()
    one, two = ((p["uid"], n) for n in p["joint_names"][1:3])
    was = where(p)

    def moved(keys, *events, axis=None):
        d = Gesture()
        d.start_drag(view, (500, 500), one, keys)
        d.axis = axis
        for e in events:
            d.move_to(view, e)
        return d, [p["pos"][k[1]] - was[k[1]] for k in (one, two)]

    d, (a, b) = moved({one}, at(530, 460))
    check("a drag follows the mouse", (a - Vector((0.06, 0.0, -0.08))).length < 1e-4 and b.length < 1e-6, by=a)
    d.finish(view, True)
    check("cancelled: back", same(p, was) and editor.STATE["drag"] is None)
    d, (a, b) = moved({one}, at(530, 460, shift=True))
    check("Shift: a tenth", (a - Vector((0.006, 0.0, -0.008))).length < 1e-4, by=a)
    d.finish(view, True)
    d, (a, b) = moved({one, two}, at(530, 460))
    check("two selected handles move alike", (a - b).length < 1e-5 and a.length > 0.09, one=a, two=b)
    d.finish(view, True)
    # along an axis: in steps of the view (0.1 m here) with the program's magnet, or with Ctrl turning Snap on
    free, stepped = Vector((0.0, 0.0, -0.074)), Vector((0.0, 0.0, -0.1))
    for snap, magnet, ctrl, want in ((False, False, False, free), (False, True, False, free),
                                     (True, False, False, free), (True, True, False, stepped),
                                     (False, False, True, stepped), (False, True, True, stepped),
                                     (True, False, True, free), (True, True, True, free)):
        view.scene.bfa_rig_snap, view.scene.tool_settings.use_snap = snap, magnet
        d, (a, b) = moved({one}, at(530, 463, ctrl=ctrl), axis=2)
        check("along Z (Snap %s, magnet %s, Ctrl %s): %s" %
              (snap, magnet, ctrl, "steps" if want == stepped else "free"), (a - want).length < 1e-4, by=a)
        d.finish(view, True)
    view.scene.bfa_rig_snap, view.scene.tool_settings.use_snap = True, False


@section
def another_file_mid_drag():
    """the program ends a gesture when a file is opened: a tool that stayed busy would do nothing any more"""
    for op in (editor.BFA_RIG_OT_tool_press, editor.BFA_RIG_OT_tool_grab):
        editor.STATE.update(busy=True, drag={}, box=(0, 0, 1, 1, 0))
        op.cancel(types.SimpleNamespace(), bpy.context)
        check("%s ended: not busy" % op.bl_idname, not editor.busy() and editor.STATE["drag"] is None
              and editor.STATE["box"] is None)


@section
def clicks():
    """a single click on another asset leaves the active one, a double click switches"""
    start(("arm", "L"), ("leg", "L"))
    arm, leg = A.pending_new()
    view = front_view()
    real = editor.other_at, editor.handle_at, editor.piece_at, editor.object_at
    editor.other_at = lambda *_a, **_k: arm["uid"]
    editor.handle_at = lambda *_a: (arm["uid"], arm["joint_names"][1])
    editor.piece_at = editor.object_at = lambda *_a: None
    tool = kit.tool()
    session_here, tool.session_here = tool.session_here, lambda _c: True
    view.window_manager = types.SimpleNamespace(bfa_rig_adj_mode='TWEAK', modal_handler_add=lambda _op: None)
    try:
        press = types.SimpleNamespace(report=lambda *_a: None)
        r = editor.BFA_RIG_OT_tool_press.invoke(press, view, at(500, 500, type='LEFTMOUSE', value='PRESS'))
        editor.BFA_RIG_OT_tool_press._click(press, view)
        check("single click: the leg stays active", r == {'RUNNING_MODAL'} and A.current() is leg, r=str(r))
        r = editor.BFA_RIG_OT_tool_press.invoke(press, view, at(500, 500, type='LEFTMOUSE', value='DOUBLE_CLICK'))
        check("double click: the arm", r == {'FINISHED'} and A.current() is arm, r=str(r))
    finally:
        editor.other_at, editor.handle_at, editor.piece_at, editor.object_at = real
        tool.session_here = session_here
        editor.STATE.update(busy=False, click=None)


@section
def box_select():
    """a box takes the handles of the active asset only"""
    start(("arm", "L"), ("leg", "L"))
    leg = A.pending_new()[-1]
    editor.STATE["box"] = (-1e4, -1e4, 1e4, 1e4, 0)
    editor.BFA_RIG_OT_tool_press._box_select(types.SimpleNamespace(shift0=False), front_view())
    editor.STATE["box"] = None
    check("a box over everything: the leg's handles", A.ADJ["selected"] == {
        (leg["uid"], n) for n in leg["joint_names"] + leg["sock_names"]}, selected=len(A.ADJ["selected"]))


@section
def one_release_one_asset():
    kit.open_body3d()
    kit.new_armature()
    said = []
    op = types.SimpleNamespace(report=lambda _kind, words: said.append(words))
    op.defn, st = kit.drop_state("arm", "L")
    drop.prepare_build(bpy.context, st)
    drop.BFA_RIG_OT_drop_part.add_to_tool(op, bpy.context, st)
    check("the release adds one asset", kit.labels() == ["Arm.L"], parts=kit.labels())
    right, up = Vector((1, 0, 0)), Vector((0, 0, 1))
    st = drop.default_state("arm", op.defn, Vector((-1, 0, 1)), right, up, 1.0, [])
    drop.prepare_build(bpy.context, st)
    drop.BFA_RIG_OT_drop_part.add_to_tool(op, bpy.context, st)
    words = ["default shape" in w for w in said]
    check("the default shape is said to be one", words == [False, True], said=said)


@section
def carried_by_a_click():
    """while an asset hangs on the mouse the shelf must see the mouse, else the next drag brings the wrong asset"""
    kit.open_body3d()
    kit.new_armature()
    real, inside = drop.view3d_under_mouse, []
    drop.view3d_under_mouse = lambda *_a: tuple(inside) or None
    try:
        for release_mode, over_view, want in ((False, False, 'PASS_THROUGH'), (False, True, 'RUNNING_MODAL'),
                                              (True, False, 'RUNNING_MODAL')):
            inside[:] = [1] * over_view
            op = types.SimpleNamespace(release_mode=release_mode, update=lambda *_a: None,
                                       session=types.SimpleNamespace(stop_count=drop.STOPPED[0]))
            r = drop.BFA_RIG_OT_drop_part._modal(op, bpy.context, at(5, 5))
            check("mouse move, by a %s, %s the view" % ("drag" if release_mode else "click",
                                                        "over" if over_view else "outside"), r == {want}, r=str(r))
    finally:
        drop.view3d_under_mouse = real


@section
def preview_look():
    """what a drag draws over the body: a filled patch and one line per bone, no rings along the limb"""
    kit.open_body3d()
    kit.new_armature()
    for kind, side in (("arm", "L"), ("leg", "L"), ("spine", None)):
        _d, st = kit.drop_state(kind, side)
        g = drop.preview_geometry(st)
        roles = [x["role"] for x in g["polylines"]]
        check("%s: a filled patch" % kind, [f["role"] for f in g["faces"]] == ["patch"]
              and len(g["faces"][0]["tris"]) > 0, faces=len(g["faces"]))
        check("%s: no rings" % kind, "ring" not in roles
              and sum(r.startswith("bone:") for r in roles) == len(st["tube"]["joints"]) - 1, roles=sorted(set(roles)))


@section
def drop_only_in_edit_mode():
    kit.open_body3d()
    kit.new_armature()
    check("Edit Mode: an asset can be placed", bpy.ops.bfa_rig.drop_part.poll())
    bpy.ops.object.mode_set(mode='OBJECT')
    check("Object Mode: no drop", not bpy.ops.bfa_rig.drop_part.poll())


@section
def linked_handles():
    """a limb dropped on a socket of a waiting spine: the socket and the limb's root are one point"""
    kit.open_body3d()
    rig = kit.new_armature()
    lo, hi = kit.bounds()
    d = kit.definition("spine")
    st = kit.state(d, "spine", Vector((0, lo[1] - 20, lo[2] + 0.6 * (hi[2] - lo[2]))), Vector((0, 1, 0)), sockets=[])
    st["attach"] = None
    kit.drop.prepare_build(bpy.context, st)
    A.add_new(bpy.context, st, d)
    spine = A.parts()[0]
    sock = next(n for n in sorted(spine["sock_names"]) if "hip" in n and n.endswith("_L"))
    d = kit.definition("leg")
    rig.update_from_editmode()
    socks = A.waiting_sockets(rig, d["plug"])
    check("a waiting spine offers its sockets", len(socks) >= 2 and all(
        "waiting" in s for s in socks), socks=[s["bone"] for s in socks])
    st = kit.state(d, "leg", spine["pos"][sock] + Vector((0, -20, 0)), Vector((0, 1, 0)), sockets=socks)
    st["attach"] = None
    kit.drop.prepare_build(bpy.context, st)
    leg, _note = A.add_new(bpy.context, st, d)
    root = leg["joint_names"][0]
    check("its root sits on the socket",
          (leg["pos"][root] - spine["pos"][sock]).length < 1e-4,
          off=(leg["pos"][root] - spine["pos"][sock]).length)
    was = where(leg)
    A.push_history()
    A.move_anchor(spine["uid"], sock, spine["pos"][sock] + STEP)
    check("the limb's root goes with the socket", (leg["pos"][root] -
                                                   spine["pos"][sock]).length < 1e-4 and (leg["pos"][root] -
                                                                                          was[root]).length > 0.5 *
          STEP.length)
    A.history_undo()
    check("undo takes both back", same(leg, was))


@section
def remove_and_cancel():
    start(("arm", "L"), ("leg", "L"))
    leg = A.pending_new()[-1]
    A.remove_new(leg["uid"])
    check("a waiting asset is removed", kit.labels() == ["Arm.L"], parts=kit.labels())
    A.history_undo()
    check("ctrl z brings it back", kit.labels() == ["Arm.L", "Leg.L"], parts=kit.labels())
    p = A.pending_new()[0]
    n = p["joint_names"][1]
    A.push_history()
    A.move_anchor(p["uid"], n, p["pos"][n] + STEP)
    was = kit.waiting()
    r = bpy.ops.bfa_rig.adjust_cancel()
    check(
        "cancel gives up what waits",
        r == {'FINISHED'} and not A.pending() and not A.parts(),
        r=str(r),
        parts=kit.labels())
    r = bpy.ops.bfa_rig.adjust_undo()
    check("ctrl z brings the cancelled assets and their handles back",
          r == {'FINISHED'} and kit.waiting() == was, n=len(A.pending()))


@section
def flip_root():
    start(("arm", "L"))
    p = A.current()
    names = p["joint_names"]
    was = where(p)
    r = bpy.ops.bfa_rig.adjust_flip()
    check("flip root: the handles take each other's places", r == {'FINISHED'} and all(
        (p["pos"][a] - was[b]).length < 1e-6 for a, b in zip(names, names[::-1])), r=str(r))
    A.history_undo()
    check("flip root is one undo step", same(p, was))


@section
def built_again():
    start(("spine", None), ("arm", "L"), ("leg", "L"))
    words = kit.build_all()
    rig = bpy.context.edit_object
    check("built", rig is not None and len(A.asset_colls(rig)) == 3 and not A.pending_new(), words=words)
    p = next(x for x in A.parts() if x["kind"] == "built" and x["variant"] == "arm")
    A.select(p["uid"])
    name = p["joint_names"][1]

    def bones():
        bpy.context.edit_object.update_from_editmode()
        return {b.name: [round(x, 5) for x in list(b.head_local) + list(b.tail_local)]
                for b in bpy.context.edit_object.data.bones}
    b0 = bones()
    was = where(p)
    A.push_history()
    A.move_anchor(p["uid"], name, p["pos"][name] + STEP)
    check("edit waits", len(A.pending()) == 1, n=len(A.pending()))
    rig.update_from_editmode()
    M = rig.matrix_world
    live = overlay.live_bones(rig, p, {b.name: (M @ b.head_local, M @ b.tail_local) for b in rig.data.bones})
    check("live bones", bool(live), n=len(live or []))
    check("the bones wait for Apply", bones() == b0)
    n = A.cancel()
    p = next(x for x in A.parts() if x["kind"] == "built" and x["variant"] == "arm")
    check("cancel puts a built asset's handles back", n == 1 and same(p, was) and not A.pending(), n=n)
    A.select(p["uid"])
    A.push_history()
    A.move_anchor(p["uid"], name, p["pos"][name] + STEP)
    words = kit.build_all()
    b1 = bones()
    check(
        "applied", sum(
            b0[k] != b1.get(k) for k in b0) > 0 and len(
            A.asset_colls(
                bpy.context.edit_object)) == 3, words=words)
    p = next(x for x in A.parts() if x["variant"] == "leg")
    A.select(p["uid"])
    bpy.ops.bfa_rig.asset_remove()
    rig = bpy.context.edit_object
    check("asset removed", rig is not None and len(A.asset_colls(rig)) == 2,
          left=rig and [c.name for c in A.asset_colls(rig)], mode=bpy.context.mode)


@section
def arrow():
    faces = overlay.arrow_faces(Vector((0, 0, 0)), Vector((0, 0, 1)), 0.004, Vector((1, 0, 0)))
    head = [f for f in faces if len(f) == 3]
    check("the head is a four-sided pyramid on a square shaft", len(head)
          == 4 and len(faces) == 13, head=len(head), faces=len(faces))
    tones = []
    for f in head:          # seen face on: the view's axes are the world's here
        normal = (f[1] - f[0]).cross(f[2] - f[0]).normalized()
        tones.append(overlay.arrow_tone(normal, Vector((0, 0, 1)))[0])
    apart = min(abs(a - b) for i, a in enumerate(tones) for b in tones[i + 1:])
    check("face on, the four faces have four tones", apart > 0.08,
          tones=[round(t, 3) for t in tones], closest=round(apart, 3))


kit.main("test_handles")
