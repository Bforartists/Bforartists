# SPDX-License-Identifier: GPL-2.0-or-later
"""N2 (round 4): the preselection filter. Two meshes side by side. With the light biped (A) selected, a drag can only target A: over the female (B) there is no
target and the status says why; with nothing selected both are targets again. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    A, B = bpy.data.objects["BIPED Light"], bpy.data.objects["GEO-body_female_stylized"]
    yield from L.frame_on([A, B], 'FRONT', height_px=380)
    boxA, boxB = L.box_of([A], pad=-30), L.box_of([B], pad=-30)
    pA, pB = L.view_to_window(Vector((-1.0, 0.0, 1.2))), L.view_to_window(Vector((0.7, 0.0, 1.05)))
    # --- A selected: drag over B first, then A
    L.set_selected([A])
    yield L.sleep(0.4)
    p_ready = L.screenshot("00_A_selected")
    lum0 = dict(A=L.mean_lum(p_ready, boxA), B=L.mean_lum(p_ready, boxB))
    yield from L.drag_part("arm", pB)
    inv = drop.INVOKES[-1]
    L.check("the drag started with the selection as the filter", inv.get("allowed") == [A.name], allowed=inv.get("allowed"))
    yield L.sleep(0.5)
    st = L.state()
    p1 = L.screenshot("01_over_B_filter_on")
    L.check("A selected, cursor over B: no target", L.target_of() is None, target=L.target_of(), kind=st.get("kind"), reason=st.get("reason"))
    L.check("the reason names the filter", "selected" in (st.get("reason") or ""), reason=st.get("reason"))
    L.check("B is not highlighted", L.mean_lum(p1, boxB) - lum0["B"] < 1.0, gain=round(L.mean_lum(p1, boxB) - lum0["B"], 2))
    yield from L.mv(pA, steps=10)
    yield L.until(lambda: L.target_of() == A.name, 2.0)
    yield L.sleep(0.5)
    p2 = L.screenshot("02_over_A_filter_on")
    L.check("A selected, cursor over A: target is A", L.target_of() == A.name, target=L.target_of())
    L.check("A is highlighted", L.mean_lum(p2, boxA) - lum0["A"] > 2.0, gain=round(L.mean_lum(p2, boxA) - lum0["A"], 2))
    L.send('ESC', 'PRESS', *L.CUR[0])
    yield L.sleep(0.8)
    # --- nothing selected: both are targets
    L.deselect_all()
    yield L.sleep(0.4)
    yield from L.drag_part("arm", pB)
    inv = drop.INVOKES[-1]
    L.check("nothing selected: no filter", inv.get("allowed") == [], allowed=inv.get("allowed"))
    yield L.until(lambda: L.target_of() == B.name, 2.0)
    yield L.sleep(0.5)
    p3 = L.screenshot("03_over_B_no_selection")
    L.check("nothing selected, cursor over B: target is B", L.target_of() == B.name, target=L.target_of())
    L.check("B is highlighted", L.mean_lum(p3, boxB) - lum0["B"] > 2.0, gain=round(L.mean_lum(p3, boxB) - lum0["B"], 2))
    L.send('ESC', 'PRESS', *L.CUR[0])
    yield L.sleep(0.8)
    L.check("nothing built, no handler left", not [o for o in bpy.data.objects if o.type == 'ARMATURE'] and not drop._session_handles)


L.run(test)
