import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
a = sys.argv[sys.argv.index('--') + 1:]
src, out = a[0], a[1]
r = json.load(open(src))
bpy.ops.wm.open_mainfile(filepath=r['saved'], load_ui=False)
ob = bpy.data.objects[r.get('verify_object', 'RigS1')]
bone = r.get('verify_bone', 'b')
sc = bpy.context.scene
pos = []
if 'final_tip_positions' in r:
    f0, f1 = r['frames']; bone = 'hand_fk.L'
    for f in range(f0, f1 + 1):
        sc.frame_set(f); pos.append(list(ob.matrix_world @ ob.pose.bones[bone].tail))
    ref = r['final_tip_positions']
else:
    for f in range(1, 41):
        sc.frame_set(f); pos.append(list(ob.matrix_world @ ob.pose.bones[bone].head))
    ref = r['final_positions']
d = [(Vector(p) - Vector(q)).length for p, q in zip(pos, ref)]
res = dict(app=bpy.app.version_string, max_diff_mm=1000 * max(d), scene_keys=list(sc.keys()),
           scene_idprops_emp={k: str(v)[:200] for k, v in (sc.get('emp') or {}).items()} if sc.get('emp') else None,
           scenes=[s.name for s in bpy.data.scenes], texts=[t.name for t in bpy.data.texts],
           object_keys=list(ob.keys()), data_keys=list(ob.data.keys()), action_keys=list(ob.animation_data.action.keys()),
           constraints=sum(len(pb.constraints) for pb in ob.pose.bones),
           drivers=len(ob.animation_data.drivers), handlers={n: len(getattr(bpy.app.handlers, n)) for n in dir(bpy.app.handlers) if not n.startswith('_') and isinstance(getattr(bpy.app.handlers, n), list) and len(getattr(bpy.app.handlers, n))},
           bone_custom_props=[k for pb in ob.pose.bones for k in pb.keys()],
           libs=[str(l) for l in bpy.data.libraries])
dump(out, res); print("EMPVERIFY", res['max_diff_mm'], res['scene_keys'])
