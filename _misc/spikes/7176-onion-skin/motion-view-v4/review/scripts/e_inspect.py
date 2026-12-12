import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
import bpy
arm = bpy.data.objects["PLAIN ARMATURE A"]
from collections import defaultdict
ch = defaultdict(set)
for fc in C.iter_fcurves(arm):
    b = C.bone_of_path(fc.data_path)
    ch[b].add(fc.data_path.rsplit(".",1)[-1])
for b, s in sorted(ch.items(), key=lambda x: str(x[0])): print("INFO", b, sorted(s))
print("INFO bones", len(arm.pose.bones), [pb.name for pb in arm.pose.bones][:30])
for o in bpy.data.objects: print("INFO ob", o.name, o.type, o.parent.name if o.parent else None, o.parent_bone, bool(o.animation_data and o.animation_data.action), [m.type for m in getattr(o,'modifiers',[])])
print("INFO rotmode", {pb.name: pb.rotation_mode for pb in arm.pose.bones if pb.rotation_mode!='QUATERNION'})
