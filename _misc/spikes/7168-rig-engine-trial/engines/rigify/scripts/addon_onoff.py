"""Same file, same pose, Rigify add-on on and off: deform matrices, evaluated mesh, what registered classes/props exist, drivers valid."""
import bpy, sys, json, os, importlib.util, addon_utils
argv=sys.argv[sys.argv.index("--")+1:]
cfg=json.load(open(argv[0])); OUT=argv[1]
here=os.path.dirname(os.path.abspath(__file__))
spec=importlib.util.spec_from_file_location("hm",os.path.join(here,"..","harness_v2.py")); H=importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
res={"id":cfg["id"],"rigify_enabled_at_start_in_this_session":any(k.endswith("rigify") for k in bpy.context.preferences.addons.keys())}
R=bpy.data.objects[cfg["armature"]]
var=cfg["variants"][0]
H.reset_pose(R)
for s in var.get("set",[]): H.set_by_path(R,s["path"],s["value"])
for sp in var["controls"]: H.apply_control(R,sp,1.0)
bpy.context.view_layer.update()
dn=H.deform_names(R)
def evalmesh():
    dg=bpy.context.evaluated_depsgraph_get(); out=[]
    for o in H.bound_meshes(R,cfg):
        eo=o.evaluated_get(dg); me=eo.to_mesh(); out+= [tuple(v.co) for v in me.vertices]; eo.to_mesh_clear()
    return out
def state():
    bpy.context.view_layer.update()
    d={"m":H.deform_matrices(R,dn),"mesh":evalmesh()}
    drv=[fc for ad in (R.animation_data,R.data.animation_data) if ad for fc in ad.drivers]
    d["drivers"]=len(drv); d["drivers_valid"]=sum(1 for f in drv if f.is_valid)
    d["has_rigify_type_prop"]=hasattr(bpy.types.PoseBone,"rigify_type")
    d["has_generate_operator"]=hasattr(bpy.ops.pose,"rigify_generate")
    d["rigify_panels"]=sorted(c.__name__ for c in bpy.types.Panel.__subclasses__() if "rigify" in c.__name__.lower() or "rigify" in getattr(c,"bl_idname","").lower())
    d["rigify_operators_registered"]=sorted(n for n in dir(bpy.ops.pose) if "rigify" in n)
    d["custom_props_on_bones_still_readable"]=sum(1 for pb in R.pose.bones for k in pb.keys() if not k.startswith("_"))
    d["bone_rigify_params_attr_on_metarig"]=hasattr(bpy.data.objects[cfg["rebuild"]["metarig"]].pose.bones[0],"rigify_parameters")
    return d
addon_utils.enable("rigify",default_set=True,persistent=False)
on=state()
addon_utils.disable("rigify",default_set=True)
off=state()
c=H.compare_matrices(on["m"],off["m"])
mm=max((sum((a-b)**2 for a,b in zip(p,q))**.5*1000 for p,q in zip(on["mesh"],off["mesh"])),default=0)
res["deform_matrices_on_vs_off"]={"max_translation_mm":c["max_translation_mm"],"max_rotation_deg":c["max_rotation_deg"]}
res["evaluated_mesh_max_diff_mm"]=round(mm,6)
for k in ("drivers","drivers_valid","has_rigify_type_prop","has_generate_operator","rigify_panels","rigify_operators_registered","custom_props_on_bones_still_readable","bone_rigify_params_attr_on_metarig"):
    res[k]={"on":on[k],"off":off[k]}
# data kept in the file with add-on off: id properties of rigify on metarig pose bones
meta=bpy.data.objects[cfg["rebuild"]["metarig"]]
res["metarig_pose_bone_idprops_with_addon_off"]=sorted({k for pb in meta.pose.bones for k in pb.keys()})[:10]
json.dump(res,open(OUT,"w"),indent=1,default=str); print("ONOFF DONE")
