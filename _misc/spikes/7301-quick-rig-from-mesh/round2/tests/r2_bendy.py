"""r2_bendy.py (from rv_bendy_after.py, round 1 review) - what happens to Quick Rig's own operators after a chain was converted with Quick Bendy Bone (the current sister add-on).
Args: --code orig|patched --mesh tentacle. Operators called with an undo push, as the interface does. Prints bone names, whether Remove
recognises the rig, whether a second Quick Rig run is refused, and the B-Bone display size of the bones against the mesh thickness."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import bpy
a = rv.args()
mod = rv.use_code(a.get('code', 'r2'))
sys.path.insert(0, os.path.join(rv.REV, 'code_ref'))     # a copy of the sister add-on (7292_bendy/bfa_quick_bendy) as it was when round 2 started
import bfa_quick_bendy
mod.register(); bfa_quick_bendy.register()
from bfa_quick_rig import build as B
n = a.get('mesh', 'tentacle')
s, objs = rv.open_mesh(n); rv.select(objs)
print('RUN1', bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True))
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
print('bbone_x of the Quick Rig bones (m):', sorted({round(b.bbone_x, 4) for b in arm.data.bones}), ' head radius:', round(min(b.head_radius for b in arm.data.bones), 4), '-', round(max(b.head_radius for b in arm.data.bones), 4))
bpy.context.view_layer.objects.active = arm
for o in bpy.context.selected_objects:
    o.select_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
chain = [eb for eb in arm.data.edit_bones if eb.name.startswith(('spine', 'main'))] or list(arm.data.edit_bones)
for eb in arm.data.edit_bones:
    eb.select = eb.select_head = eb.select_tail = eb in chain
arm.data.edit_bones.active = chain[0]
print('BENDY', bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True), 'mode now', arm.mode)
bpy.ops.object.mode_set(mode='OBJECT')
print('bones after:', [b.name for b in arm.data.bones])
print('display', arm.data.display_type, 'in front', arm.show_in_front, 'objects', [o.name for o in bpy.data.objects])
print('rig_of(mesh) finds the rig:', B.rig_of(objs[0]) is not None)
rv.select(objs)
print('Remove poll:', bpy.ops.object.bfa_quick_rig_remove.poll())
if bpy.ops.object.bfa_quick_rig_remove.poll():
    pass
try:
    r2 = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True)
except RuntimeError as e:
    r2 = 'refused: ' + str(e).strip()
arms = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
print('SECOND RUN', r2, 'armatures', arms, 'Armature modifiers on the mesh', sum(1 for m in objs[0].modifiers if m.type == 'ARMATURE'))
rv.select(objs)
if bpy.ops.object.bfa_quick_rig_remove.poll():
    print('REMOVE', bpy.ops.object.bfa_quick_rig_remove('EXEC_DEFAULT', True), 'objects left', [o.name for o in bpy.data.objects], 'groups left', [g.name for g in objs[0].vertex_groups], 'modifiers', [m.type for m in objs[0].modifiers])

print('custom shape objects left:', [o.name for o in bpy.data.objects if 'Bendy' in o.name], 'collections:', [c.name for c in bpy.data.collections])
