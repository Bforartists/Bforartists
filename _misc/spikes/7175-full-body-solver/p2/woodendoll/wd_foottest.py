"""Does FK rotation of foot.L / Toe.L / foot.R show in the evaluated rig? (foot and toe IK constraints have influence 1.0, not driven.)"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rigio
rigio.RIGS["woodendoll"] = dict(path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "woodendoll.blend"), kind="blend")
from rigio import open_rig, find_armature
open_rig("woodendoll"); rig = find_armature(); pb = rig.pose.bones; vl = bpy.context.view_layer
for p in pb: p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0)
def ev():
    rig.update_tag(); vl.update(); e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones
    return {n: tuple(round(v, 4) for v in e[n].head) for n in ("foot.L", "Toe.L", "toe.R", "leg.L", "lap.L", "palm.L", "forearm.L")}
base = ev(); print("T0", base)
def test(name, bone, ang, axis=0):
    q = [math.cos(ang / 2), 0, 0, 0]; q[1 + axis] = math.sin(ang / 2)
    pb[bone].rotation_quaternion = q; r = ev(); pb[bone].rotation_quaternion = (1, 0, 0, 0)
    print("T", name, {k: tuple(round((a - b) * 1000 / 0.3006, 1) for a, b in zip(r[k], base[k])) for k in r if r[k] != base[k]}, "(mm, bone units)")
test("foot.L rot X 30deg", "foot.L", math.radians(30))
test("foot.R rot X 30deg", "foot.R", math.radians(30))
test("lap.L rot X 30deg", "lap.L", math.radians(30))
test("forearm.L rot Z 30deg", "forearm.L", math.radians(30), 2)
test("Toe.L rot X 30deg", "Toe.L", math.radians(30))
for ax in (0, 1, 2): test("foot.L axis%d 30deg" % ax, "foot.L", math.radians(30), ax)
# same with the foot IK constraints muted, to see whether they are what blocks it
for n in ("foot.L", "Toe.L"):
    for c in pb[n].constraints: c.mute = True
base = ev()
for ax in (0, 1, 2): test("MUTED foot.L axis%d 30deg" % ax, "foot.L", math.radians(30), ax)
