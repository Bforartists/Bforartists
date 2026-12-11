# SPDX-License-Identifier: GPL-2.0-or-later
"""L7: nothing buildable under the cursor: the A-posed female body at the shoulder pixel (a torso seed) and empty space: orange mark and a reason in the
status bar, a release builds nothing."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def orange_count(path, box=(140, 150, 860, 670)):
    a = L._load_rgb(path)[box[1]:box[3], box[0]:box[2]]
    return int(((a[..., 0] > 220) & (a[..., 1] > 110) & (a[..., 1] < 170) & (a[..., 2] < 70)).sum())


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["GEO-body_female_stylized"]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    ref = json.load(open(os.path.join(L.W, "blend", "ref_body_female_stylized.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    yield from L.frame_on([body], 'FRONT')
    p_ready = L.screenshot("00_ready")
    p0 = L.shelf_item_pos(0)
    objs0 = sorted(o.name for o in bpy.data.objects)
    for name, target in (("shoulder", L.view_to_window(J["shoulder"])), ("empty", (700, 250))):
        yield from L.drag_to(p0, target, steps=12)
        st = drop._preview["state"]
        L.OUT["state_" + name] = dict(kind=st.get("kind"), reason=st.get("reason"))
        p = L.screenshot("01_mid_%s" % name)
        o0, o1 = orange_count(p_ready), orange_count(p)
        L.OUT["orange_" + name] = (o0, o1)
        L.check("%s: doubtful state with a reason" % name, st.get("kind") == "doubtful" and bool(st.get("reason")), state=L.OUT["state_" + name])
        yield from L.release_at(target)
        yield L.sleep(0.5)
        L.check("%s: release builds nothing" % name, sorted(o.name for o in bpy.data.objects) == objs0 and not drop._session_handles)
    L.screenshot("02_end")


L.run(test)
