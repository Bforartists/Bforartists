import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C, refit
from mathutils import Vector, Matrix
with bpy.data.libraries.load(os.path.join(W, "library", "live", "rigify_leg.blend"), link=False) as (s, d):
    d.objects = ["Rigify leg"]
src = d.objects[0]; c = C.read(src); v = c["variants"][0]
R = json.load(open(os.path.join(W, "blend", "ref_light.json")))
lmk = {"hip": R["L"]["hip"], "knee": R["L"]["knee"], "ankle": [0.096, -0.006, 0.085], "toe_tip": [0.098, -0.19, 0.02]}
for tag, lm in (("placed", {k: Vector(p) for k, p in lmk.items()}), ("rest", {k: Vector(p) for k, p in refit.joint_rest_positions(src, v).items()})):
    rep = refit.build_armature_part(c, v["id"], src, lm, side="L", name="L" + tag, frame=Matrix.Identity(4))
    rig = bpy.data.objects[rep["armature"]]
    rig.update_tag(); bpy.context.view_layer.update()
    rows = []
    for b in rig.data.bones:
        if b.use_deform:
            pb = rig.pose.bones[b.name]
            rows.append((round(max((pb.head - b.head_local).length, (pb.tail - b.tail_local).length) * 1000, 2), b.name, [(cn.type, cn.name) for cn in pb.constraints]))
    print("JUMP", tag, sorted(rows, reverse=True)[:4])
# find the cause on the placed rig
rep = refit.build_armature_part(c, v["id"], src, {k: Vector(p) for k, p in lmk.items()}, side="L", name="Lcause", frame=Matrix.Identity(4))
rig = bpy.data.objects[rep["armature"]]
def jump(n):
    rig.update_tag(); bpy.context.view_layer.update()
    pb = rig.pose.bones[n]; b = rig.data.bones[n]
    return round(max((pb.head - b.head_local).length, (pb.tail - b.tail_local).length) * 1000, 2)
n = "DEF-shin.L.001"
pb = rig.pose.bones[n]
print("CAUSE base", jump(n))
for cn in pb.constraints:
    print("CAUSE", cn.type, "target", cn.subtarget, "rest_length", getattr(cn, "rest_length", None), "head_tail", cn.head_tail)
    cn.mute = True
    print("CAUSE muted", cn.type, jump(n))
    cn.mute = False
st = pb.constraints["Stretch To"]
tb = rig.data.bones[st.subtarget]; ob = rig.data.bones[n]
print("CAUSE target head dist", (Vector(tb.head_local) - Vector(ob.head_local)).length, "tail dist", (Vector(tb.tail_local) - Vector(ob.head_local)).length, "bone len", ob.length)
print("CAUSE aligned", rep.get("aligned"), len(refit.find_aligned(src, refit.ordered_bones(src), set(b.name for b in src.data.bones))))
n="DEF-shin.L.001"; sp=src.pose.bones[n]; cn=sp.constraints[0]
b=src.data.bones[n]; t=src.data.bones[cn.subtarget]
print("CAUSE src con", cn.type, cn.target==src, cn.subtarget, cn.target_space, cn.owner_space, cn.influence, cn.mix_mode, cn.mute)
print("CAUSE head dist", (Vector(b.head_local)-Vector(t.head_local)).length, "ang y", Vector(b.matrix_local.to_3x3().col[1]).angle(Vector(t.matrix_local.to_3x3().col[1]),0), "ang z", Vector(b.matrix_local.to_3x3().col[2]).angle(Vector(t.matrix_local.to_3x3().col[2]),0))
rows = []
for b in rig.data.bones:
    pb = rig.pose.bones[b.name]
    rows.append((round(max((pb.head - b.head_local).length, (pb.tail - b.tail_local).length) * 1000, 2), b.name, [(cn.type, getattr(cn, "subtarget", "")) for cn in pb.constraints], b.parent.name if b.parent else None))
for r in sorted(rows, reverse=True)[:14]:
    print("ROW", r)
def worst():
    rig.update_tag(); bpy.context.view_layer.update()
    return max(round(max((rig.pose.bones[b.name].head - b.head_local).length, (rig.pose.bones[b.name].tail - b.tail_local).length) * 1000, 2) for b in rig.data.bones if b.use_deform)
ld = rig.pose.bones["MCH-thigh_ik_target.L"].constraints["Limit Distance"]
print("EXP base", worst(), "ld distance", ld.distance, "limit_mode", ld.limit_mode, "target dist", (Vector(rig.data.bones["MCH-thigh_ik_target.L"].head_local) - Vector(rig.data.bones["MCH-thigh_parent.L"].head_local)).length)
ld.mute = True
print("EXP limit distance muted", worst())
ld.mute = False
ld.distance = 0.0
print("EXP limit distance auto (0)", worst())
