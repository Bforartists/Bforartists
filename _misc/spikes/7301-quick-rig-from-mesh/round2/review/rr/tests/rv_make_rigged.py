"""rv_make_rigged.py - run the operator (patched or original copy) on a test mesh and save review/blend_rigged/<name>_<code>_rig.blend.
Args: --code orig|patched --mesh NAME [--opts JSON]"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import bpy
a = rv.args()
mod = rv.use_code(a.get('code', 'patched'))
mod.register()
n = a['mesh']
s, objs = rv.open_mesh(n)
rv.select(objs)
r = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True, **json.loads(a.get('opts', '{}')))
out = os.path.join(rv.REV, 'blend_rigged'); os.makedirs(out, exist_ok=True)
fp = os.path.join(out, '%s_%s_rig.blend' % (n, a.get('code', 'patched')))
mod.unregister()
bpy.ops.wm.save_as_mainfile(filepath=fp, copy=False, compress=True)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
print('SAVED', r, os.path.basename(fp), arm.name, 'bones', len(arm.data.bones))
