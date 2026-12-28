# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2: gizmo arrows, Ctrl snapping to vertex / edge / face / volume, axis keys, right click and Esc, click times, Tweak against Move Selected on overlapping handles."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *


def test():
    yield from start(height=420, centre=(520, 470))
    b = body_obj(); P = pts(b)
    yield from drop_tile("leg", rpos(P["leg"]))
    yield from drop_tile("arm", rpos(P["arm"]))
    arm = A.current(); u = arm["uid"]; n = arm["joint_names"][1]
    leg = next(p for p in A.parts() if p["variant"] == "leg")
    L.screenshot("two")
    pos = lambda: A.part(u)["pos"][n].copy()
    p0 = handle(u, n)
    # Esc and right click cancel
    for k in ('ESC', 'RIGHTMOUSE'):
        q = pos()
        L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.2)
        L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.1)
        for i in range(6):
            L.send('MOUSEMOVE', 'NOTHING', p0[0] + 8 * i, p0[1] + 6 * i); yield L.sleep(0.05)
        yield L.sleep(0.2)
        far = (pos() - q).length
        L.send(k, 'PRESS', p0[0] + 40, p0[1] + 30); yield L.sleep(0.2)
        L.send(k, 'RELEASE', p0[0] + 40, p0[1] + 30); yield L.sleep(0.1)
        L.send('LEFTMOUSE', 'RELEASE', p0[0] + 40, p0[1] + 30); yield L.sleep(0.4)
        L.check("%s cancels a drag" % k, far > 0.01 and (pos() - q).length < 1e-6 and not A.ADJ["selected"] ^ {(u, n)}, moved=round(far, 3))
    # Shift ratio
    q = pos(); yield from drag(p0, (p0[0] + 60, p0[1])); full = (pos() - q).length
    yield from E.key('Z', *p0, ctrl=True)
    q = pos(); yield from drag(p0, (p0[0] + 60, p0[1]), shift=True); fine = (pos() - q).length
    yield from E.key('Z', *p0, ctrl=True)
    L.check("shift ratio", 0.08 < fine / full < 0.12, ratio=round(fine / full, 3))
    # Shift+drag adds to selection?  Ctrl snaps
    ts = bpy.context.scene.tool_settings
    me = b.data
    VW = np.array([tuple(b.matrix_world @ v.co) for v in me.vertices])
    ts.use_snap = True          # BFA #7405: Ctrl now turns the tool's Snap the other way; the program's elements are used where its magnet is on
    for el in ('VERTEX', 'EDGE', 'EDGE_MIDPOINT', 'FACE', 'FACE_MIDPOINT', 'VOLUME', 'GRID', 'INCREMENT'):
        ts.snap_elements_base = {el}
        q0 = pos()
        p0 = handle(u, n)
        yield from drag(p0, (p0[0] + 43, p0[1] - 2))
        q = pos()
        dv = float(np.linalg.norm(VW - np.array(q), axis=1).min())
        ok, loc, _nn, fi = b.closest_point_on_mesh(b.matrix_world.inverted() @ q)
        ds = (b.matrix_world @ loc - q).length
        inside = (b.matrix_world @ loc - q).dot((b.matrix_world.to_3x3() @ _nn)) > 0
        L.log("SNAP", el, "moved", round((q - q0).length, 4), "to vertex", round(dv, 6), "to surface", round(ds, 6), "inside", inside, [round(x, 4) for x in q])
        L.check("magnet %s" % el, dict(VERTEX=dv < 1e-4, EDGE=ds < 1e-4, EDGE_MIDPOINT=ds < 1e-4, FACE=ds < 1e-3, FACE_MIDPOINT=ds < 1e-3, VOLUME=inside and ds > 0.005).get(el, (q - q0).length > 0))
        yield from E.key('Z', *p0, ctrl=True)
    ts.use_snap = False
    # gizmo arrows
    bpy.context.window_manager.bfa_rig_adj_gizmo = True
    p0 = handle(u, n)
    yield L.sleep(0.6)
    yield from E.click(p0)
    yield L.sleep(0.8)
    L.screenshot("gizmo")
    for k, d in ((0, (1, 0)), (2, (0, 1))):
        q = pos(); p0 = handle(u, n)
        g = (p0[0] + d[0] * 75, p0[1] + d[1] * 75)
        L.send('MOUSEMOVE', 'NOTHING', *g); yield L.sleep(0.3)
        L.send('MOUSEMOVE', 'NOTHING', g[0] + 1, g[1]); yield L.sleep(0.4)
        L.screenshot("gizmo_hover%d" % k)
        L.send('LEFTMOUSE', 'PRESS', *g); yield L.sleep(0.2)
        for i in range(1, 9):
            L.send('MOUSEMOVE', 'NOTHING', g[0] + 6 * i, g[1] + 5 * i); yield L.sleep(0.05)
        yield L.sleep(0.2)
        L.send('LEFTMOUSE', 'RELEASE', g[0] + 48, g[1] + 40); yield L.sleep(0.6)
        v = pos() - q
        L.check("gizmo arrow %s moves along its axis only" % "XYZ"[k], abs(v[k]) > 0.02 and all(abs(v[i]) < 1e-5 for i in range(3) if i != k), d=[round(x, 4) for x in v], busy=editor.busy())
        yield from E.key('ESC', *p0) if editor.busy() else iter(())
        yield from E.key('Z', *p0, ctrl=True)
    bpy.context.window_manager.bfa_rig_adj_gizmo = False
    # G, X axis, right click
    q = pos()
    L.send('MOUSEMOVE', 'NOTHING', 800, 300); yield L.sleep(0.2)
    yield from E.key('G', 800, 300)
    for i in range(1, 6):
        L.send('MOUSEMOVE', 'NOTHING', 800 + 8 * i, 300 + 8 * i); yield L.sleep(0.05)
    yield from E.key('X', 840, 340)
    v = pos() - q
    L.check("G then X", abs(v.x) > 0.02 and abs(v.z) < 1e-6, d=[round(x, 4) for x in v])
    yield from E.key('RIGHTMOUSE', 840, 340)
    L.check("right click cancels G", (pos() - q).length < 1e-6)
    # two clicks further apart than the double click time
    t = bpy.context.preferences.inputs.mouse_double_click_time / 1000
    k = handle(leg["uid"], leg["joint_names"][1])
    for gap, want in ((t + 0.15, u), (t - 0.2, leg["uid"])):
        A.select(u); yield L.sleep(t + 0.3)
        L.send('MOUSEMOVE', 'NOTHING', *k); yield L.sleep(0.1)
        for i in range(2):
            L.send('LEFTMOUSE', 'PRESS', *k); yield L.sleep(0.02)
            L.send('LEFTMOUSE', 'RELEASE', *k); yield L.sleep(max(0.0, gap - 0.02))
        yield L.sleep(0.5)
        L.check("two clicks %.2f s apart (system time %.2f)" % (gap, t), A.ADJ["sel"] == want, sel=A.ADJ["sel"], want=want)
    # overlapping handles: put the elbow of the arm onto the wrist
    A.select(u); yield L.sleep(0.6)
    names = arm["joint_names"]
    A.push_history()
    A.move_anchor(u, names[2], A.part(u)["pos"][names[1]] + Vector((0.004, 0, 0)))
    A.ADJ["selected"] = {(u, names[2])}; A._redraw(); yield L.sleep(0.5)
    bpy.context.window_manager.bfa_rig_adj_mode = 'MOVE'
    a0, b0 = A.part(u)["pos"][names[1]].copy(), A.part(u)["pos"][names[2]].copy()
    p0 = handle(u, names[1])
    yield from drag(p0, (p0[0] + 40, p0[1]))
    L.check("Move Selected on overlapping handles moves the selected one", (A.part(u)["pos"][names[1]] - a0).length < 1e-6 and (A.part(u)["pos"][names[2]] - b0).length > 0.02, sel=sorted(A.ADJ["selected"]))
    yield from E.click((900, 250))
    L.check("Move Selected: a click on nothing keeps the selection", bool(A.ADJ["selected"]), sel=sorted(A.ADJ["selected"]))
    bpy.context.window_manager.bfa_rig_adj_mode = 'TWEAK'


L.run(test)
