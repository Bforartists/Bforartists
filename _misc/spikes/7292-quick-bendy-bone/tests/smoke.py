import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
V0 = orig_verts(tube)
select_edit(arm, {b.name for b in arm.data.edit_bones} if arm.mode=='EDIT' else {b.name for b in arm.data.bones})
r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True)
print("op", r, arm.mode)
to_mode(arm, 'OBJECT')
print([ (b.name, b.bbone_segments, b.use_deform, b.parent.name if b.parent else None) for b in arm.data.bones])
print([g.name for g in tube.vertex_groups])
V1 = eval_verts(tube)
print("T1 max disp", np.abs(V1-V0).max())
print([(c.name,len(c.bones)) for c in arm.data.collections_all])
