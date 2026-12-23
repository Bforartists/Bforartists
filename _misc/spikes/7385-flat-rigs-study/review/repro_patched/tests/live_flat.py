# SPDX-License-Identifier: GPL-2.0-or-later
"""Live: drag the shipped Arm from the shelf onto the upper arm of a flat character, then Build in the adjust mode, then pose.
-- <backend> <tag> <today|flat>   (today: the add-on as it was, from baseline/; flat: with the study's trial code). The file is given to the launcher."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[sys.argv.index("--") + 1:]
MODE = ARGS[2]
if MODE == "today":
    os.environ["BFA_RIG_BASE"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "baseline")
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector, Matrix
from bfa_rigging import drop, adjust as A

NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
T = json.load(open(os.path.join(L.W, "blend", NAME + ".json")))["joints"]


def point(f, a="shoulder", b="elbow", limb="arm.L"):
    return Vector(T[limb][a]).lerp(Vector(T[limb][b]), f)


def shade():
    w, a = L.area3d()
    s = a.spaces.active
    s.shading.type = 'MATERIAL'
    s.overlay.show_floor = False
    s.overlay.show_axis_x = s.overlay.show_axis_y = False
    s.show_region_ui = False


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    shade()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield L.sleep(20.0)   # a new window compiles the material shaders first: before that the viewport is empty
    yield from L.frame_on([o for o in bpy.data.objects if o.type in ('MESH', 'GREASEPENCIL')], 'FRONT', height_px=460, centre_px=(520, 410))
    yield from LP.settle_view()
    L.screenshot("00_ready")
    target = L.view_to_window(point(0.5))
    n0 = len(drop.INVOKES)
    L.log("shelf", L.active_shelf(), L.regions_info())
    ok = yield from LP.drag_named_part("Part Arm", target)
    L.log("dragged", ok, len(drop.INVOKES), drop.INVOKES[-1:] )
    L.check("the Arm tile was dragged from the shelf", len(drop.INVOKES) > n0, id=drop.INVOKES[-1].get("relative_id") if drop.INVOKES else None)
    yield L.sleep(0.8)
    st = L.state()
    g = st.get("guess") or {}
    t = st.get("tube") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), reason=st.get("reason"), guess=g.get("kind"), text=g.get("text"), target=st.get("target"), targets=st.get("targets"),
                             joints={n: [round(v, 3) for v in p] for n, p, _s in t.get("joints", [])} if t.get("ok") else {}, highlighted=sorted(drop._highlights), draw_log=list(drop.DRAW_LOG))
    L.screenshot("01_mid_drag")
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    adj = A.active()
    L.OUT["released"] = dict(adjust_open=adj, kind=A.ADJ.get("kind") if adj else None, text=A.ADJ.get("guess_text") if adj else None,
                             targets=list(A.ADJ.get("objs", {})) if adj else [], parent_option=bool(wm.bfa_rig_adj_parent), skin_option=bool(wm.bfa_rig_adj_skin),
                             skin=dict(A.ADJ.get("skin_info") or {}) if adj else None)
    L.screenshot("02_released")
    if adj:
        if MODE == "flat":
            # drag the elbow handle and back: it must stay on the working plane
            p = A.ADJ["parts"][0]
            e0 = Vector(p["pos"]["elbow"])
            pe = L.view_to_window(e0)
            yield from LP.drag(pe, (pe[0] + 26, pe[1] - 14))
            e1 = Vector(p["pos"]["elbow"])
            L.check("the elbow handle moved in the plane", (e1 - e0).length > 0.01 and abs(e1.y - e0.y) < 1e-4, moved_mm=round((e1 - e0).length * 1000, 1), depth_change_mm=round((e1.y - e0.y) * 1000, 3))
            L.screenshot("03_handle_dragged")
            yield from LP.drag(L.view_to_window(e1), pe)
        x = yield from LP.click_header_green("build")
        L.check("Build pressed in the adjust header", not A.active(), x=x)
    yield L.sleep(0.8)
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    L.OUT["built"] = dict(rig=rigs[0].name if rigs else None, bones=len(rigs[0].data.bones) if rigs else 0,
                          parents={o.name: o.parent_bone for o in bpy.data.objects if o.parent in rigs and o.parent_type == 'BONE'},
                          layer_parents={l.name: l.parent_bone for o in bpy.data.objects if o.type == 'GREASEPENCIL' for l in o.data.layers if l.parent},
                          modifiers={o.name: [m.type for m in o.modifiers] for o in bpy.data.objects if o.modifiers and o.type != 'ARMATURE'})
    L.screenshot("04_built")
    if not rigs:
        return
    rig = rigs[0]
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    with L.override():
        bpy.ops.object.mode_set(mode='POSE')
    for pb in rig.pose.bones:
        if "ik" in pb.keys():
            pb["ik"] = 0.0
    rig.update_tag()
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    for n, deg in (("fk_upper_arm.L", -35), ("fk_forearm.L", -45), ("fk_hand.L", -20)):
        pb = rig.pose.bones[n]
        h = rig.matrix_world @ pb.head
        R = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, 'Y') @ Matrix.Translation(-h)
        pb.matrix = rig.matrix_world.inverted() @ R @ rig.matrix_world @ pb.matrix
        bpy.context.view_layer.update()
    for o in rig.data.bones:
        pass
    yield L.sleep(1.0)
    L.screenshot("05_posed")


L.run(test, limit=150.0)
