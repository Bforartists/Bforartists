"""Regenerate the Rigify lightest IK leg (L4) and lightest IK biped (B4) the way the Rigify reviewer defined them
(engines/rigify/review/scripts/s3_lightest.py), and save each as a small blend for the timing pass.
bforartists -b -t 1 --factory-startup <split file> --python gen_rigify_light.py -- <leg|biped> <out.blend>"""
import bpy, sys, os
RV = "<work>/engines/rigify/review/scripts"
sys.path.insert(0, RV)
import rv_common as C

kind, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
LAB = "LEG Single" if kind == "leg" else "BIPED Light"
LIMBS = {"leg": ["thigh.L"], "biped": ["thigh.L", "thigh.R", "upper_arm.L", "upper_arm.R"]}[kind]
LEGS = [n for n in LIMBS if n.startswith("thigh")]
C.enable_rigify()
meta = bpy.data.objects["META " + LAB]


def p(n):
    return meta.pose.bones[n].rigify_parameters


for n in LIMBS:
    p(n).segments = 1
    p(n).bbones = 1
for n in LEGS:
    p(n).foot_pivot_type = "ANKLE"
if kind == "biped":
    for pb in meta.pose.bones:
        if pb.rigify_type in ("spines.basic_spine", "spines.super_head"):
            pb.rigify_type = "basic.copy_chain"
r, ms = C.press(meta)
print("PRESS", r, ms)
R = meta.data.rigify_target_rig
for pb in R.pose.bones:
    pb.location = (0, 0, 0)
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.rotation_euler = (0, 0, 0)
    pb.scale = (1, 1, 1)
print("RIG", R.name, len(R.pose.bones), "bones")
bpy.ops.wm.save_as_mainfile(filepath=OUT, copy=True, compress=True)
