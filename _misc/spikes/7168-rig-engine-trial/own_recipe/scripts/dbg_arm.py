import bpy, math
from mathutils import Vector
rig=bpy.data.objects["RIG BIPED Light"]; pb=rig.pose.bones; vl=bpy.context.view_layer
P=pb["upper_arm_parent.L"]; P["pole_vector"]=True; P["IK_FK"]=0.0; rig.update_tag(); vl.update()
def W(n): return rig.matrix_world@pb[n].head
for n in ("hand_ik.L","DEF-hand.L","MCH-upper_arm_ik_target.L","upper_arm_ik_target.L","DEF-upper_arm.L","DEF-forearm.L"): print(n,[round(x,3) for x in W(n)])
print([ (c.name,c.type,round(c.influence,2)) for c in pb["MCH-hand_ik.parent.L"].constraints])
b=rig.data.bones["hand_ik.L"]; print("rest head", [round(x,3) for x in (rig.matrix_world@b.head_local)], "tail",[round(x,3) for x in (rig.matrix_world@b.tail_local)])
pb["hand_ik.L"].location=(0,0,0.15); vl.update()
for n in ("hand_ik.L","DEF-hand.L","MCH-upper_arm_ik_target.L"): print(n,[round(x,3) for x in W(n)])
print(rig.matrix_world.to_3x3()@b.matrix_local.to_3x3())
