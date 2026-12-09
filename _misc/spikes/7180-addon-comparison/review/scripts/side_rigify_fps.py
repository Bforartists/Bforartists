"""Side findings. args: out.json
(a) addon_utils.enable('rigify', default_set=False) then generate a human rig.
(b) frame rate after glTF-only and FBX-only imports into a fresh factory scene."""
import bpy, sys, json, addon_utils, traceback
out = sys.argv[sys.argv.index('--') + 1]
res = dict(app=bpy.app.version_string, hash=bpy.app.build_hash.decode())
errs = []
try:
    m = addon_utils.enable('rigify', default_set=False, persistent=False, handle_error=lambda e: errs.append(repr(e)))
    res['rigify_enable_default_set_false'] = dict(module=bool(m), errors=errs, in_prefs='rigify' in bpy.context.preferences.addons)
    bpy.ops.object.armature_human_metarig_add()
    meta = bpy.context.active_object
    bpy.ops.pose.rigify_generate()
    res['rigify_generate_default_set_false'] = 'ok: %d bones' % len(bpy.data.objects['rig'].data.bones)
except Exception as e:
    res['rigify_generate_default_set_false'] = repr(e)[:300]
    res['trace'] = traceback.format_exc()[-800:]
# (b)
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
fps = {}
fresh(); fps['factory'] = bpy.context.scene.render.fps
bpy.ops.import_scene.gltf(filepath=r"C:\3D_Stuff\bfa_spikes\7181-mesh2motion\decoded\human\animations\walk.glb"); fps['after_glb_only'] = bpy.context.scene.render.fps
a = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; fps['glb_action_range_at_24'] = list(a.animation_data.action.frame_range) if a.animation_data and a.animation_data.action else None
fresh(); bpy.context.scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=r"C:\3D_Stuff\bfa_spikes\7181-mesh2motion\decoded\human\animations\walk.glb")
a = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; fps['glb_action_range_at_30'] = list(a.animation_data.action.frame_range) if a.animation_data and a.animation_data.action else None
fresh(); bpy.ops.import_scene.fbx(filepath=r"D:\LIBRARY\RIGS\Mixamo\Animations\F_Walking.fbx"); fps['after_fbx_only'] = bpy.context.scene.render.fps
res['fps'] = fps
import inspect
res['fbx_import_props'] = [p.identifier for p in bpy.ops.import_scene.fbx.get_rna_type().properties if 'fps' in p.identifier.lower() or 'frame' in p.identifier.lower() or 'anim' in p.identifier.lower()]
res['gltf_import_props'] = [p.identifier for p in bpy.ops.import_scene.gltf.get_rna_type().properties if 'fps' in p.identifier.lower() or 'frame' in p.identifier.lower() or 'anim' in p.identifier.lower()]
json.dump(res, open(out, 'w'), indent=1)
print("SIDE", json.dumps(res)[:2500])
