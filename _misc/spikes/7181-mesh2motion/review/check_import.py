# Review check: import an original (meshopt) GLB and the decoded skeletons, report errors and bone counts.
# Run: bforartists.exe -b --factory-startup --disable-autoexec --python check_import.py -- <spike_dir>
import bpy, sys, os, traceback
base = sys.argv[sys.argv.index('--') + 1]
orig = os.path.join(base, 'src', 'mesh2motion-app', 'static', 'assets')
dec = os.path.join(base, 'decoded')

from io_scene_gltf2.io.com import library
print('REVIEW dll_path ->', library.dll_path('bf_intern_meshopt_bridge', 'MeshOptimizer'))
print('REVIEW resource LOCAL ->', bpy.utils.resource_path('LOCAL'))

for p in [os.path.join(orig, 'human', 'animations', 'walk.glb'), os.path.join(orig, 'horse', 'skeleton.glb')]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.import_scene.gltf(filepath=p)
        print('REVIEW ORIG OK', p)
    except Exception as e:
        print('REVIEW ORIG FAIL', p, '|', str(e).strip().splitlines()[-1][:300])

for rig in ['human', 'fox', 'horse', 'bird', 'dragon', 'kaiju', 'shark', 'snake', 'spider']:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(dec, rig, 'skeleton.glb'))
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    print('REVIEW BONES', rig, [len(a.data.bones) for a in arms], 'roots', [b.name for a in arms for b in a.data.bones if b.parent is None])
