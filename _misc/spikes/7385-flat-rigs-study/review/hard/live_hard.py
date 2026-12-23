# SPDX-License-Identifier: GPL-2.0-or-later
"""One window: drag the shipped Arm on the upper arm of a harder character, look at the highlight, build from the adjust mode, undo with Ctrl+Z, redo, pose.
-- <backend> <tag>. The add-on: BFA_RIG_BASE (a folder that holds bfa_rigging/), default the copy of the study's final code. Pictures in screens/live, results in results/live."""
import sys, os, json, math
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
sys.path.insert(0, os.path.join(R, "repro", "tests"))
os.environ.setdefault("BFA_RIG_BASE", os.path.join(R, "repro"))
import live_boot
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector, Matrix
from bfa_rigging import drop, adjust as A
L.SCREENS = os.path.join(R, "screens", "live"); L.RESULTS = os.path.join(R, "results", "live")
for p in (L.SCREENS, L.RESULTS): os.makedirs(p, exist_ok=True)
NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
T = json.load(open(os.path.join(H, "blend", NAME + ".json")))
J = {k: Vector(v) for k, v in T["joints"]["arm.L"].items()}


def snap():
    return dict(armatures=sorted(o.name for o in bpy.data.objects if o.type == 'ARMATURE'), parents={o.name: [o.parent.name, o.parent_bone] for o in bpy.data.objects if o.parent and o.type != 'EMPTY'},
                layers={l.name: [l.parent.name, l.parent_bone] for o in bpy.data.objects if o.type == 'GREASEPENCIL' for l in o.data.layers if l.parent},
                mods={o.name: [m.name for m in o.modifiers] for o in bpy.data.objects if o.modifiers}, verts={o.name: len(o.data.vertices) for o in bpy.data.objects if o.type == 'MESH' and o.users_collection and not o.name.startswith("WGT")},
                places={o.name: [round(x, 4) for r in o.matrix_world for x in r] for o in bpy.data.objects if o.type in ('MESH', 'GREASEPENCIL') and o.users_collection and not o.name.startswith("WGT")})


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    s = L.area3d()[1].spaces.active
    s.shading.type = 'MATERIAL'; s.overlay.show_floor = s.overlay.show_axis_x = s.overlay.show_axis_y = False; s.show_region_ui = False
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield L.sleep(15.0)
    yield from L.frame_on([o for o in bpy.data.objects if o.type in ('MESH', 'GREASEPENCIL') and o.visible_get()], 'FRONT', height_px=460, centre_px=(520, 410))
    yield from LP.settle_view()
    before = snap()
    L.screenshot("00_ready")
    target = L.view_to_window(J["shoulder"].lerp(J["elbow"], 0.5))
    ok = False
    for tries in range(3):          # the first press on a freshly drawn shelf does not always start a drag in this simulated setup
        ok = ok or (yield from LP.drag_named_part("Part Arm", target))
    L.check("the Arm tile was dragged", ok)
    if not ok:
        return
    yield L.sleep(0.8)
    st = L.state() or {}
    g, t = st.get("guess") or {}, st.get("tube") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), reason=st.get("reason"), guess=g.get("kind"), text=g.get("text"), targets=st.get("targets"),
                             highlight={k: dict(line_points=len(v.get("lines", ())), triangle_points=len(v.get("tris", ()))) for k, v in drop._highlights.items()},
                             error_mm={n: round((Vector(p) - J[n]).length * 1000) for n, p, _s in t.get("joints", []) if n in J} if t.get("ok") else {})
    L.log("MID", L.OUT["mid_drag"])
    L.screenshot("01_mid_drag")
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    L.OUT["adjust_open"] = A.active()
    L.screenshot("02_released")
    if A.active():
        x = yield from LP.click_header_green("build")
        L.check("Build pressed", not A.active(), x=x)
    yield L.sleep(0.8)
    built = snap(); L.OUT["built"] = {k: v for k, v in built.items() if k != "places"}
    L.screenshot("03_built")
    c = (520, 600)
    L.send('MOUSEMOVE', 'NOTHING', *c); yield L.sleep(0.3)
    n = 0
    while n < 4 and snap()["armatures"] != before["armatures"]:
        L.send('Z', 'PRESS', *c, ctrl=True); yield L.sleep(0.1); L.send('Z', 'RELEASE', *c, ctrl=True); yield L.sleep(1.2); n += 1
    u = snap()
    L.OUT["undo"] = dict(presses=n, not_restored={k: [before[k], u[k]] for k in u if u[k] != before[k]})
    L.check("Ctrl+Z gives the scene back", not L.OUT["undo"]["not_restored"], presses=n)
    L.screenshot("04_undone")
    for _ in range(n):
        L.send('Z', 'PRESS', *c, ctrl=True, shift=True); yield L.sleep(0.1); L.send('Z', 'RELEASE', *c, ctrl=True, shift=True); yield L.sleep(1.2)
    r = snap()
    L.check("Ctrl+Shift+Z builds it again", r == built, differs=[k for k in r if r[k] != built[k]])
    new = [n_ for n_ in r["armatures"] if n_ not in before["armatures"]]
    if not new:
        return
    rig = bpy.data.objects[new[0]]
    with L.override():
        if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
        for o in bpy.context.view_layer.objects: o.select_set(False)
        bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
    for pb in rig.pose.bones:
        if "ik" in pb.keys(): pb["ik"] = 0.0
    rig.update_tag(); bpy.context.scene.frame_set(bpy.context.scene.frame_current); bpy.context.view_layer.update()
    sfx = ".L" if "fk_upper_arm.L" in rig.pose.bones else ".R"
    for nm, deg in (("fk_upper_arm", -35), ("fk_forearm", -45), ("fk_hand", -20)):
        pb = rig.pose.bones[nm + sfx]; h = rig.matrix_world @ pb.head
        pb.matrix = rig.matrix_world.inverted() @ Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, 'Y') @ Matrix.Translation(-h) @ rig.matrix_world @ pb.matrix
        bpy.context.view_layer.update()
    yield L.sleep(1.0)
    L.screenshot("05_posed")


L.run(test, limit=150.0)
