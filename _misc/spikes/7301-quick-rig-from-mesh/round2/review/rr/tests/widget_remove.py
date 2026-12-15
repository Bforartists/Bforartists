"""widget_remove.py - review, point 9: does Remove Quick Rig delete an object of the user's that is used as a bone shape? Operators are called with an undo step.
Args: --code r2|patched --mesh NAME"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import bpy
a = rv.args()
mod = rv.use_code(a.get('code', 'r2')); mod.register()
s, objs = rv.open_mesh(a.get('mesh', 'tentacle')); rv.select(objs)
bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
me = bpy.data.meshes.new('MyWidget'); me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
w = bpy.data.objects.new('MyWidget', me)
bpy.context.scene.collection.objects.link(w)          # the user's own object, in the scene
arm.pose.bones[0].custom_shape = w
rv.select(objs)
r = bpy.ops.object.bfa_quick_rig_remove('EXEC_DEFAULT', True)
print('WIDGET', a.get('code'), 'remove', list(r), 'user object still there:', 'MyWidget' in bpy.data.objects, 'armatures', len(bpy.data.armatures))
