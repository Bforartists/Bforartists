# Probe for #7179: a two-bone IK chain moves, and which animation/undo API exists. Changes no file.
import bpy
from mathutils import Vector
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
a = bpy.data.armatures.new("A"); r = bpy.data.objects.new("A", a); bpy.context.collection.objects.link(r)
bpy.context.view_layer.objects.active = r; bpy.ops.object.mode_set(mode='EDIT')
e = a.edit_bones
u = e.new("u"); u.head=(0,0,0); u.tail=(1,0.1,0)
l = e.new("l"); l.head=u.tail; l.tail=(2,0,0); l.parent=u; l.use_connect=True
t = e.new("t"); t.head=(2,0,0); t.tail=(2,0,0.3)
bpy.ops.object.mode_set(mode='POSE')
c = r.pose.bones["l"].constraints.new('IK'); c.target=r; c.subtarget="t"; c.chain_count=2
bpy.context.view_layer.update(); p0 = r.pose.bones["l"].tail.copy()
r.pose.bones["t"].location=(0,0,0); r.pose.bones["t"].matrix_basis.translation
m = r.pose.bones["t"].matrix.copy(); m.translation=Vector((1,1,0)); r.pose.bones["t"].matrix=m
bpy.context.view_layer.update(); print("IK sanity: tip moved", (r.pose.bones["l"].tail-p0).length, "tip", tuple(r.pose.bones["l"].tail))
print("keytypes", [i.identifier for i in bpy.types.Keyframe.bl_rna.properties['type'].enum_items])
import bpy_extras.anim_utils as au
print([n for n in dir(au) if 'channelbag' in n])
print([f.identifier for f in bpy.types.AnimData.bl_rna.functions], [p.identifier for p in bpy.types.AnimData.bl_rna.properties])
r.pose.bones["u"]["p"]=0.0
bpy.ops.ed.undo_push(message="a"); r.pose.bones["u"]["p"]=1.0; print("push", bpy.ops.ed.undo_push(message="b")); print("undo", bpy.ops.ed.undo()); print("after undo", bpy.data.objects["A"].pose.bones["u"]["p"])
