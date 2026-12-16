# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H6: where the source bones go stale in a second build with the source linked into the scene. Repeats the first build, then the steps of build_armature_part one
by one and reads the source Bone objects after each step. Headless."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
from bfa_rigging import contract as C, refit

with bpy.data.libraries.load(wblend("test_part_arm.blend"), link=False) as (s, d):
    d.objects = ["Arm FKIK"]
src = d.objects[0]
bpy.context.scene.collection.objects.link(src)
c = C.read(src)
rj = refit.joint_rest_positions(src, c["variants"][0])
lm = {k: src.matrix_world @ p for k, p in rj.items()}
rep = refit.build_armature_part(c, c["variants"][0]["id"], src, lm, side="L", name="Built", frame=Matrix.Identity(4))
first = bpy.data.objects[rep["armature"]]
print("after first build: mode of first", first.mode, "active", bpy.context.view_layer.objects.active.name, "src mode", src.mode, "src.data is first.data", src.data == first.data)
bones = refit.ordered_bones(src)


def ok(step):
    try:
        names = [b.name for b in bones]
        print("STEP", step, "ok", names[:2])
    except Exception as ex:
        print("STEP", step, "STALE", type(ex).__name__)


ok("listed")
arm = bpy.data.armatures.new("Two")
rig = bpy.data.objects.new("Two", arm)
bpy.context.scene.collection.objects.link(rig)
ok("new rig linked")
for o in bpy.context.view_layer.objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
ok("selected")
bpy.ops.object.mode_set(mode='EDIT')
ok("edit entered")
e = arm.edit_bones.new("x")
e.head, e.tail = (0, 0, 0), (0, 0, 1)
bpy.ops.object.mode_set(mode='OBJECT')
ok("edit left")
print("objects in edit after first build:", [o.name for o in bpy.data.objects if o.mode != 'OBJECT'])
