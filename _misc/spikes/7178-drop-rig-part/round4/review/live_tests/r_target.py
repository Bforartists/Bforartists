# SPDX-License-Identifier: GPL-2.0-or-later
"""Review R-TARGET: target clarity on two meshes (light biped A, A-posed female B). Fast jumps A, B, A, B; one mesh standing in front of the other; a hidden
mesh; an unselectable mesh; the selection filter with both meshes selected and with only the one behind selected. Each redraw is checked against the mesh
under the cursor; screenshots of the white highlight. -- <backend> <tag>"""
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

A, B = "BIPED Light", "GEO-body_female_stylized"
perf = time.perf_counter


def esc():
    L.send('ESC', 'PRESS', *L.CUR[0]); yield L.sleep(0.15); L.send('ESC', 'RELEASE', *L.CUR[0]); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0]); yield L.sleep(0.4)


def at(label, p, expect):
    """move to p in 4 steps, wait 0.5 s, record target/kind/reason and the mesh under the cursor"""
    yield from L.mv(p, steps=4, dt=0.03)
    yield L.sleep(0.5)
    st = L.state()
    rec = dict(label=label, target=L.target_of(st), kind=st.get("kind"), reason=st.get("reason"), under=RV.mesh_under(int(p[0]), int(p[1])), expect=expect)
    L.OUT.setdefault("points", []).append(rec)
    L.check("%s: target %s" % (label, expect), rec["target"] == expect, **rec)
    return rec


def overlap_point(a, b):
    """window pixel whose view ray hits B first and A behind it (scan over B's projected bounding box)"""
    from bfa_rigging import placement
    w = L.win()
    bx = L.box_of([b])
    H = w.height
    best = None
    for yy in range(bx[1] + 10, bx[3] - 10, 6):
        for xx in range(bx[0] + 4, bx[2] - 4, 4):
            y_win = H - yy
            hit = drop.view3d_under_mouse(w, xx, y_win)
            if hit is None:
                continue
            area, region, rv3d = hit
            o, d = drop.RegionView(region, rv3d).ray_at((xx - region.x, y_win - region.y))
            hs = placement.all_hits(bpy.context.evaluated_depsgraph_get(), o, d, 1.0e4)
            objs = [h["obj"].name for h in hs if h["obj"] is not None]
            if objs and objs[0] == b.name and a.name in objs:
                best = (xx, y_win)
                if yy > (bx[1] + bx[3]) / 2:      # prefer a point in B's lower half (its body, not its head)
                    return best
    return best


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    a, b = bpy.data.objects[A], bpy.data.objects[B]
    L.deselect_all()
    yield L.sleep(1.0)
    yield from L.frame_on([a, b], 'FRONT', height_px=430, centre_px=(500, 410))
    pa = L.view_to_window(a.matrix_world @ Vector((0.0, 0.0, 1.15)))            # chest of A
    pb = L.view_to_window(b.matrix_world @ Vector((0.0, 0.0, 1.1)))             # chest of B
    pa_arm = L.view_to_window(a.matrix_world @ Vector((0.55, 0.0, 1.41)))       # A's left forearm (T pose)
    # 1. fast jumps, one move each, 40 ms apart, then sampled
    yield from L.drag_part("arm", pa_arm)
    yield L.sleep(0.6)
    under = {}
    for p in (pa_arm, pb):
        under[(int(p[0]), int(p[1]))] = RV.mesh_under(int(p[0]), int(p[1]))
    t0 = perf()
    for k in range(8):
        p = pb if k % 2 == 0 else pa_arm
        L.send('MOUSEMOVE', 'NOTHING', int(p[0]), int(p[1])); L.CUR[0] = (int(p[0]), int(p[1]))
        yield L.sleep(0.04)
    yield L.sleep(0.5)
    L.OUT["fast_jumps"] = RV.stale_report(t0, perf(), under)
    L.check("fast jumps: no redraw shows the other mesh", L.OUT["fast_jumps"]["stale"] == 0, **L.OUT["fast_jumps"])
    yield from at("jumps end on A's forearm", pa_arm, A)
    L.screenshot("01_on_A_forearm")
    yield from at("on B's chest", pb, B)
    L.screenshot("02_on_B_chest")
    yield from esc()
    # 2. B stands in front of A, overlapping in this view
    b.location = a.location + Vector((0.35, -0.6, 0.0))
    bpy.context.view_layer.update()
    yield L.sleep(0.4)
    pov = overlap_point(a, b)                                                    # a pixel where the ray crosses B first, then A
    pa_only = L.view_to_window(a.matrix_world @ Vector((-0.6, 0.0, 1.41)))      # A's right forearm, nothing in front
    L.OUT["pov_px"] = pov
    L.OUT["overlap_under"] = dict(pov=RV.mesh_under(*map(int, pov)), pa_only=RV.mesh_under(*map(int, pa_only)))
    yield from L.drag_part("arm", pa_only)
    yield L.sleep(0.5)
    yield from at("overlap: front mesh B over A", pov, B)
    L.screenshot("03_overlap_front_B")
    yield from at("overlap: A alone", pa_only, A)
    yield from at("overlap: back over B", pov, B)
    yield from esc()
    # 3. B hidden: the cursor where B stands
    b.hide_set(True)
    yield L.sleep(0.3)
    yield from L.drag_part("arm", pa_only)
    yield L.sleep(0.5)
    rec = yield from at("B hidden: cursor where B stands (A behind)", pov, A)
    L.screenshot("04_B_hidden")
    yield from esc()
    b.hide_set(False)
    # 4. B unselectable
    b.hide_select = True
    yield L.sleep(0.3)
    yield from L.drag_part("arm", pa_only)
    yield L.sleep(0.5)
    rec = yield from at("B unselectable: cursor over B", pov, B)
    L.screenshot("05_B_unselectable")
    yield from esc()
    b.hide_select = False
    # 5. both selected: both are targets
    L.set_selected([a, b])
    yield L.sleep(0.3)
    yield from L.drag_part("arm", pa_only)
    yield L.sleep(0.5)
    L.OUT["allowed_both"] = drop.INVOKES[-1].get("allowed")
    yield from at("both selected: over B", pov, B)
    yield from at("both selected: A alone", pa_only, A)
    yield from esc()
    # 6. only A (behind) selected, cursor over B in front of A
    L.set_selected([a])
    yield L.sleep(0.3)
    yield from L.drag_part("arm", pa_only)
    yield L.sleep(0.5)
    rec = yield from at("A selected, cursor over B standing in front of A", pov, A)
    L.screenshot("06_A_selected_cursor_on_B_in_front")
    yield from esc()
    L.check("no draw handler left", not drop._session_handles)


L.run(test, limit=170.0)
