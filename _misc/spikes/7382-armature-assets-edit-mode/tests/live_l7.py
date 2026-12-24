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
        # BFA #7288: round 4 expected an orange "doubtful" state with a reason. Now a target the limb finder cannot measure gets a guess (the group, the shape, or the default shape at the
        # drop point) and the release opens the adjust mode; nothing is built until Build. The test checks that: a guess marked needs_adjust, nothing built after the release, Cancel leaves the scene as it was.
        from bfa_rigging import adjust as A
        gk = (st.get("guess") or {}).get("kind")
        L.OUT["guess_" + name] = gk
        ok_state = (st.get("kind") == "doubtful" and bool(st.get("reason"))) or (st.get("kind") == "outside") or (st.get("kind") == "ok" and bool(st.get("needs_adjust")) and gk in ("group", "shape", "default", "tree"))
        L.check("%s: a doubtful state with a reason, or a guess that needs the adjust mode (%s)" % (name, gk), ok_state, state=L.OUT["state_" + name], guess=gk)
        yield from L.release_at(target)
        yield L.sleep(0.8)
        L.OUT["adjust_after_release_" + name] = A.active()
        L.check("%s: release builds nothing (adjust %s)" % (name, "open" if A.active() else "not open"), sorted(o.name for o in bpy.data.objects) == objs0 and not drop._session_handles, adjusting=A.active())
        if A.active():
            L.screenshot("01b_adjust_%s" % name)
            bpy.ops.bfa_rig.adjust_cancel()
            yield L.sleep(0.4)
            L.check("%s: Cancel leaves the scene as it was" % name, sorted(o.name for o in bpy.data.objects) == objs0 and not A.active())
    L.screenshot("02_end")


L.run(test)
