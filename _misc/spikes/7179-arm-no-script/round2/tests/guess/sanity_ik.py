# Sanity check for #7179: does a two-bone IK chain move in this build? Writes nothing to disk.
import bpy
from mathutils import Vector
bpy.ops.object.armature_add(); ob = bpy.context.object
bpy.ops.object.mode_set(mode='EDIT'); eb = ob.data.edit_bones
a = eb[0]; a.name = "a"; a.head = (0, 0, 0); a.tail = (0, 0.05, 1)
b = eb.new("b"); b.head = a.tail; b.tail = (0, 0, 2); b.parent = a
t = eb.new("t"); t.head = (0, 0, 2); t.tail = (0, 0, 2.3)
bpy.ops.object.mode_set(mode='POSE')
c = ob.pose.bones["b"].constraints.new('IK'); c.target = ob; c.subtarget = "t"; c.chain_count = 2
bpy.context.view_layer.update(); before = ob.pose.bones["b"].tail.copy()
ob.pose.bones["t"].location = (0.5, -0.5, 0); bpy.context.view_layer.update()
after = ob.pose.bones["b"].tail.copy()
print("SANITY tip moved mm", (after - before).length * 1000)
