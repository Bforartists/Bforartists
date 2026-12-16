"""Dumps projected geometry for the picture (no GPU): for the S-curved 12-bone chain, rest / plain chain bent 60 degrees / converted (3 units) with the controls on the plain bend,
and the tail control moved and turned only. Writes results/bent_pose.json. Drawn by draw_pic.py with the system Python.
Run: run_bfa.sh - tests/dump_bent.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
out = {}


def geom(arm, tube, label):
    V = eval_verts(tube)
    me = tube.data
    edges = [(e.vertices[0], e.vertices[1]) for e in me.edges]
    bones = []
    for pb in arm.pose.bones:
        pts = None
        if pb.bone.bbone_segments > 1:
            m = [pb.matrix @ pb.bbone_segment_matrix(i, rest=False) for i in range(pb.bone.bbone_segments + 1)]
            pts = [list(x.translation) for x in m]
        bones.append(dict(name=pb.name, head=list(pb.head), tail=list(pb.tail), deform=pb.bone.use_deform, curve=pts))
    out[label] = dict(verts=V.tolist(), edges=edges, bones=bones)

bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "s12.blend"))
arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
names = [b.name for b in arm.data.bones]
to_mode(arm, 'POSE'); geom(arm, tube, "rest")
pos, jrot = bend_plain(arm, names, math.radians(60)); geom(arm, tube, "plain")
reset_pose(arm)
convert(arm, units='COUNT', unit_count=3)
cs = sorted([b for b in arm.data.bones if not b.use_deform], key=lambda b: b.head_local.z)
to_mode(arm, 'POSE')
pose_controls(arm, [c.name for c in cs], [0, 4, 8, 12], pos, jrot)
geom(arm, tube, "bendy_same_pose")
reset_pose(arm)
last = arm.pose.bones[cs[-1].name]; last.rotation_mode = 'XYZ'; last.location = (0.25, 0.3, 0); last.rotation_euler = (0, math.radians(60), 0)
bpy.context.view_layer.update(); geom(arm, tube, "bendy_tail_control_only")
save_json("bent_pose.json", out)
print("ok")
