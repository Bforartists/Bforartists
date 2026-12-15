import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import bpy
s, objs = K.open_mesh('octopus')
K.register(); K.select(objs)
bpy.ops.ed.undo_push(message='s')
bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True)
def nb(): return [len(o.data.bones) for o in bpy.data.objects if o.type == 'ARMATURE']
print('first', nb())
for prop, val in (('shape', 'LIMBS'), ('detail', 0.2), ('shape', 'BLOB')):
    op = bpy.context.window_manager.operators[-1]
    print('op', op.bl_idname, 'before', getattr(op.properties, prop))
    setattr(op.properties, prop, val)
    print('after set', getattr(op.properties, prop))
    r = bpy.ops.ed.undo_redo('EXEC_DEFAULT', True)
    print(prop, val, r, nb(), 'op props now', bpy.context.window_manager.operators[-1].properties.shape, bpy.context.window_manager.operators[-1].properties.detail)
