"""Rest bend of the knee / elbow in the generated rig (angle between upper and lower limb bones)."""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
pairs = [("Thigh.L", "Knee.L"), ("UpperArm.L", "Forearm.L"), ("ORG-thigh.L", "ORG-shin.L"), ("ORG-upper_arm.L", "ORG-forearm.L"),
         ("CTRL-Thigh.L", "CTRL-Knee.L")]
out = {}
for o in bpy.data.objects:
    if o.type != 'ARMATURE':
        continue
    for a, b in pairs:
        if a in o.data.bones and b in o.data.bones:
            A = o.data.bones[a]; B = o.data.bones[b]
            out["%s: %s/%s" % (o.name, a, b)] = round(math.degrees((A.tail_local - A.head_local).angle(B.tail_local - B.head_local)), 2)
print(out)
C.dump(out, C.args()[0])
