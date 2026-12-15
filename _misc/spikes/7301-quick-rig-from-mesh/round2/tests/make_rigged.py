"""make_rigged.py - run the operator on a test mesh and save the rigged file: blend/rigged/<name>_rig.blend. Args: --mesh NAME [--opts JSON]
Used for the pairing tests (Puppet Pose, Quick Bendy Bone) and for launch_puppet.ps1."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import bpy
a = K.parse_args()
n = a['mesh']
opts = json.loads(a.get('opts', '{}'))
s, objs = K.open_mesh(n)
K.register()
K.select(objs)
bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, **opts)
out = os.path.join(K.WORK, 'blend', 'rigged')
os.makedirs(out, exist_ok=True)
fp = os.path.join(out, a.get('name', n) + '_rig.blend')
bpy.ops.wm.save_as_mainfile(filepath=fp, copy=False, compress=True)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
print('SAVED', fp, 'bones', len(arm.data.bones))
