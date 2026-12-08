"""usage: -- <config.json> <out.json> <on|off>"""
import bpy, sys, json, importlib.util, addon_utils
argv=sys.argv[sys.argv.index('--')+1:]
cfg=json.load(open(argv[0])); out=argv[1]; mode=argv[2]
spec=importlib.util.spec_from_file_location("hm","<work>/method/harness_v2.py")
H=importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
if mode=='on':
    addon_utils.enable("bl_ext.user_default.cloudrig", default_set=True, persistent=False)
R=bpy.data.objects[cfg['armature']]
dn=H.deform_names(R)
res={"mode":mode,"addon_enabled":any('cloudrig' in k for k in bpy.context.preferences.addons.keys()),
     "operators_present":[n for n in ('POSE_OT_cloudrig_snap_bake','POSE_OT_cloudrig_toggle_ikfk_bake','POSE_OT_cloudrig_switch_parent_bake','POSE_OT_cloudrig_keyframe_all_settings','POSE_OT_armature_reset','CLOUDRIG_OT_generate') if hasattr(bpy.types,n)],
     "panel_types":[t for t in dir(bpy.types) if t.startswith('CLOUDRIG_PT')][:12],
     "has_prop_cloudrig_on_armature_obj": hasattr(R,'cloudrig'),
     "has_bonecoll_cloudrig_info": hasattr(R.data.collections_all[0],'cloudrig_info') if len(R.data.collections_all) else None,
     "handlers_depsgraph_update_post":len(bpy.app.handlers.depsgraph_update_post),"handlers_frame_change_post":len(bpy.app.handlers.frame_change_post),
     "driver_namespace_keys":[k for k in bpy.app.driver_namespace.keys()][:10],
     "variants":{}}
def vis():
    return {c.name:c.is_visible for c in R.data.collections_all}
res['collections_visible_at_load']=vis()
for v in cfg['variants']:
    H.reset_pose(R)
    for s in v.get('set',[]): H.set_by_path(R,s['path'],s['value'])
    for sp in v['controls']: H.apply_control(R,sp,1.0)
    bpy.context.view_layer.update()
    bpy.context.scene.frame_set(1)
    res['variants'][v['name']]={"matrices":H.deform_matrices(R,dn),"collections_visible":vis()}
json.dump(res,open(out,'w'))
print("ONOFF DONE",mode)
