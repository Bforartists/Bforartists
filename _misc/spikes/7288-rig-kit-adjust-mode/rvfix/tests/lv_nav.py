# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live NAV (robot arm): a real drag of the Arm tile opens the adjust mode; then every way of changing the view while the handles are on (right-mouse orbit,
middle-mouse pan, wheel zoom, numpad, the navigation gizmo click and drag, the View menu), each followed by a check that the handles kept their world places and can still
be grabbed; navigation gestures that START on a handle; Esc during a handle drag; a handle dragged out of the window; Ctrl+Z inside adjust; Build from the header; undo.
-- <backend> <tag>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lv_lib as L
import bpy, json
from mathutils import Vector
A = L.A
BUILD_BTN = (690, 733)
VIEW_MENU = (206, 733)
GIZMO_Z = (812, 675)          # the Z ball of the navigation gizmo (window px, front view, 1300x800)
GIZMO_C = (812, 643)


def same_anchors(a0, tol=1e-6):
    a1 = L.anchors()
    return max(((a1[k] - a0[k]).length for k in a0), default=0.0) <= tol


def grab_test(label, name="elbow"):
    """press on a handle, move 14 px, release: the handle was invoked and moved; then it is put back exactly"""
    pi = 0
    p0 = A.ADJ["parts"][pi]["pos"][name].copy()
    moved0 = set(A.ADJ["parts"][pi]["moved"])
    px = L.to_win(p0)
    n0 = len(A.ADJ.get("invokes", []))
    if px is None:
        L.check("grab after %s: handle on screen" % label, False); return
    yield from L.mv((px[0] + 2, px[1] + 2)); yield from L.mv(px); yield L.sleep(0.25)
    hot = A.ADJ.get("hot")
    yield from L.button_drag('LEFTMOUSE', px, (px[0] + 14, px[1] + 4), steps=6)
    p1 = A.ADJ["parts"][pi]["pos"][name].copy()
    ok = len(A.ADJ.get("invokes", [])) == n0 + 1 and (p1 - p0).length > 1e-4
    L.check("after %s: the %s handle highlights and can be grabbed" % (label, name), ok and hot is not None, invoked=len(A.ADJ.get("invokes", [])) - n0, moved_mm=round((p1 - p0).length * 1000, 1), hot=hot)
    A.ADJ["parts"][pi]["pos"][name] = p0
    A.ADJ["parts"][pi]["moved"] = moved0
    A.sync_part(A.ADJ["parts"][pi])
    yield L.sleep(0.2)


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    col = bpy.data.collections["NoRig-Arm-RobotParts"]
    pieces = [o for o in col.objects if o.type == 'MESH']
    yield from L.frame(pieces, 'FRONT', px=460)
    up = bpy.data.objects["Arm_Prosthetic_Mat_0"]
    tgt = L.to_win(sum((up.matrix_world @ Vector(c) for c in up.bound_box), Vector()) / 8)
    census0 = L.scene_census()
    yield from L.drag_tile(0, tgt)
    yield from L.release_drop()
    L.check("the drop on the robot opened the adjust mode, nothing built", A.active() and A.ADJ["kind"] == "drop" and L.scene_census()["armatures"] == census0["armatures"],
            title=A.ADJ.get("title"), guess=A.ADJ.get("guess_kind"))
    yield L.sleep(0.4)
    L.screenshot("00_adjust_front")
    a0 = L.anchors()
    empty = (300, 600)          # empty viewport space (window px) away from the arm and the handles
    # ---- right-mouse drag (orbit in the Bforartists keymap)
    v0 = L.view_sig()
    yield from L.button_drag('RIGHTMOUSE', empty, (empty[0] + 90, empty[1] - 40))
    L.check("right-mouse drag changes the view, handles stay in world space", L.view_sig() != v0 and same_anchors(a0) and A.active(), view_changed=L.view_sig() != v0)
    L.screenshot("01_orbit_rmb")
    yield from grab_test("right-mouse orbit")
    # ---- middle-mouse drag (pan)
    v0 = L.view_sig()
    yield from L.button_drag('MIDDLEMOUSE', empty, (empty[0] + 60, empty[1] + 30))
    L.check("middle-mouse drag changes the view, handles stay", L.view_sig() != v0 and same_anchors(a0) and A.active())
    yield from grab_test("middle-mouse pan")
    # ---- wheel zoom
    v0 = L.view_sig()
    yield from L.mv(empty)
    for _ in range(3):
        L.send('WHEELUPMOUSE', 'PRESS', *empty); yield L.sleep(0.15)
    yield L.sleep(0.4)
    L.check("wheel zoom changes the view, handles stay", L.view_sig() != v0 and same_anchors(a0) and A.active(), distance=(v0[2], L.view_sig()[2]))
    L.screenshot("02_zoomed")
    yield from grab_test("wheel zoom")
    # ---- numpad
    for k in ('NUMPAD_3', 'NUMPAD_7', 'NUMPAD_1'):
        v0 = L.view_sig()
        yield from L.mv(empty)
        yield from L.key(k)
        L.check("%s changes the view, handles stay" % k, L.view_sig() != v0 and same_anchors(a0) and A.active())
        if k == 'NUMPAD_7':
            L.screenshot("03_numpad7_top")
            yield from grab_test("numpad 7 (top view)")
    yield from L.frame(pieces, 'FRONT', px=460)
    yield from grab_test("framing again")
    # ---- the navigation gizmo: click the Z ball (top view), then drag on the gizmo (orbit)
    L.screenshot("04_before_gizmo")
    v0 = L.view_sig()
    yield from L.click(GIZMO_Z)
    yield L.sleep(0.6)
    L.check("a click on the navigation gizmo's Z ball changes the view while adjusting", L.view_sig() != v0 and same_anchors(a0) and A.active(), view=L.view_sig())
    L.screenshot("05_gizmo_click")
    yield from grab_test("navigation gizmo click")
    v0 = L.view_sig()
    yield from L.button_drag('LEFTMOUSE', (GIZMO_C[0] - 12, GIZMO_C[1] - 12), (GIZMO_C[0] + 30, GIZMO_C[1] - 30))
    L.check("a drag on the navigation gizmo orbits while adjusting", L.view_sig() != v0 and same_anchors(a0) and A.active())
    yield from grab_test("navigation gizmo drag")
    yield from L.frame(pieces, 'FRONT', px=460)
    # ---- the View menu: open it, look, close it with Esc: the Esc must close the menu, not end the adjust mode
    yield from L.click(VIEW_MENU)
    yield L.sleep(0.5)
    L.screenshot("06_view_menu_open")
    yield from L.key('ESC')
    yield L.sleep(0.3)
    L.check("Esc in an open View menu closes the menu and leaves the adjust mode on", A.active(), adjusting=A.active())
    if not A.active():
        return
    # View menu > Frame All by its key in the menu: open again, then press HOME (the menu item's shortcut) over the viewport instead
    v0 = L.view_sig()
    yield from L.click(VIEW_MENU); yield L.sleep(0.5)
    yield from L.click((243, 284))          # View > Frame All (position read from the 06 screenshot)
    yield L.sleep(0.8)
    L.check("View menu > Frame All changes the view while adjusting, handles stay", L.view_sig() != v0 and same_anchors(a0) and A.active())
    L.screenshot("06b_view_menu_frame_all")
    yield from L.frame(pieces, 'FRONT', px=460)
    yield from grab_test("Frame All")
    # ---- gestures that START on a handle: orbit, pan, wheel with the cursor on the elbow handle
    pe = L.to_win(A.ADJ["parts"][0]["pos"]["elbow"])
    for btn in ('RIGHTMOUSE', 'MIDDLEMOUSE'):
        v0 = L.view_sig(); n0 = len(A.ADJ.get("invokes", []))
        yield from L.button_drag(btn, pe, (pe[0] + 70, pe[1] + 30))
        L.check("%s drag that starts ON a handle still navigates and does not move the handle" % btn, L.view_sig() != v0 and same_anchors(a0) and len(A.ADJ.get("invokes", [])) == n0,
                view_changed=L.view_sig() != v0, handle_invoked=len(A.ADJ.get("invokes", [])) - n0)
        yield from L.frame(pieces, 'FRONT', px=460)
        pe = L.to_win(A.ADJ["parts"][0]["pos"]["elbow"])
    v0 = L.view_sig()
    yield from L.mv(pe)
    for _ in range(2):
        L.send('WHEELUPMOUSE', 'PRESS', *pe); yield L.sleep(0.15)
    yield L.sleep(0.3)
    L.check("wheel over a handle zooms", L.view_sig() != v0 and same_anchors(a0))
    yield from L.frame(pieces, 'FRONT', px=460)
    # ---- Esc during a handle drag: cancels the drag only?
    pw = L.to_win(A.ADJ["parts"][0]["pos"]["wrist"])
    w0 = A.ADJ["parts"][0]["pos"]["wrist"].copy()
    yield from L.button_drag('LEFTMOUSE', pw, (pw[0] + 40, pw[1] - 10), release=False)
    mid = A.ADJ["parts"][0]["pos"]["wrist"].copy()
    L.send('ESC', 'PRESS', *L.CUR[0]); yield L.sleep(0.1); L.send('ESC', 'RELEASE', *L.CUR[0]); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0]); yield L.sleep(0.5)
    L.check("Esc during a handle drag puts the handle back and keeps the adjust mode on", A.active() and (A.ADJ["parts"][0]["pos"]["wrist"] - w0).length < 1e-6,
            adjusting=A.active(), moved_mid_drag_mm=round((mid - w0).length * 1000, 1), after_mm=round((A.ADJ["parts"][0]["pos"]["wrist"] - w0).length * 1000, 2) if A.active() else None)
    if not A.active():
        L.screenshot("07_esc_ended_mode")
        return
    # ---- a handle dragged out of the window and released there
    pt = L.to_win(A.ADJ["parts"][0]["pos"]["hand_tip"])
    t0 = A.ADJ["parts"][0]["pos"]["hand_tip"].copy()
    yield from L.button_drag('LEFTMOUSE', pt, (-60, pt[1]), steps=12)
    t1 = A.ADJ["parts"][0]["pos"]["hand_tip"].copy()
    L.check("a handle released outside the window: no error, the mode is still on", A.active(), moved_m=round((t1 - t0).length, 3), now=[round(x, 3) for x in t1])
    L.screenshot("08_dragged_out")
    A.ADJ["parts"][0]["pos"]["hand_tip"] = t0; A.ADJ["parts"][0]["moved"].discard("hand_tip"); A.sync_part(A.ADJ["parts"][0])
    # ---- move the elbow for real (it stays moved), then Ctrl+Z inside the adjust mode
    pe = L.to_win(A.ADJ["parts"][0]["pos"]["elbow"])
    e_before_move = A.ADJ["parts"][0]["pos"]["elbow"].copy()
    yield from L.button_drag('LEFTMOUSE', pe, (pe[0] - 10, pe[1] + 12), steps=6)
    e_moved = A.ADJ["parts"][0]["pos"]["elbow"].copy()
    yield from L.mv(empty)
    yield from L.key('Z', ctrl=True)
    yield L.sleep(0.6)
    L.check("Ctrl+Z inside the adjust mode (drop): the mode stays on and the moved handle goes back (the fixed behaviour; the review's version expected the handle to stay)", A.active() and (A.ADJ["parts"][0]["pos"]["elbow"] - e_before_move).length < 1e-6 and (e_moved - e_before_move).length > 1e-3 if A.active() else False,
            adjusting=A.active(), census=L.scene_census())
    L.screenshot("09_after_ctrl_z")
    if not A.active():
        return
    # ---- Build from the header button
    yield from L.click(BUILD_BTN)
    yield L.sleep(1.5)
    rig = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    tops = ["Shoulder_Joint", "Bicep", "Elbow_Joint", "Rotator", "Arm.001"]
    L.check("the header Build button built the bones and parented the pieces", not A.active() and len(rig) == 1 and sum(1 for o in bpy.data.collections["NoRig-Arm-RobotParts"].objects if o.type == 'MESH' and A.is_rigged(o)) == 28,
            rigs=[r.name for r in rig], parents={t: getattr(bpy.data.objects[t].parent, "name", None) for t in tops})
    L.screenshot("10_built")
    yield from L.mv(empty)
    yield from L.key('Z', ctrl=True)
    yield L.sleep(1.0)
    rig = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    L.check("one Ctrl+Z after Build: no rig, every piece has its old parent", not rig and all(bpy.data.objects[t].parent.name in ("Cybernetic_Arm", "Upper_Arm", "Forearm") for t in tops),
            rigs=[r.name for r in rig], census=L.scene_census())
    L.screenshot("11_undone")


L.run(test)
