import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
convert(arm, units='COUNT', unit_count=3, segments_mode='FIXED', segments=4)
to_mode(arm,'POSE')
pb = arm.pose.bones["Tail.bendy"] if "Tail.bendy" in arm.pose.bones else arm.pose.bones[[b.name for b in arm.pose.bones if 'bendy' in b.name][0]]
print(pb.name, pb.bone.head_local, pb.bone.tail_local)
for i in range(4):
    print(i, pb.bbone_segment_matrix(i, rest=False).translation, pb.bbone_segment_matrix(i, rest=True).translation)
print(pb.bbone_segment_index(Vector((0,0,0.1))))
