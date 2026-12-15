import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
sys.path.insert(0, os.path.join(K.WORK, 'code_ref'))
import bpy, numpy as np
import bfa_quick_bendy
bfa_quick_bendy.register()
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
for o in bpy.context.view_layer.objects: o.select_set(False)
arm.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
for eb in arm.data.edit_bones:
    eb.select = eb.select_head = eb.select_tail = True
print('bones before', [b.name for b in arm.data.edit_bones])
r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, action='CONVERT')
print('result', r, 'mode', arm.mode)
print('bones after', [(b.name, round(b.bbone_segments)) for b in arm.data.bones])
