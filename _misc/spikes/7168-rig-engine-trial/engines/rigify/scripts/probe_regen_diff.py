"""what differs between the file's rig and a freshly regenerated rig (same metarig): rotation modes, bbone segments, rest pose"""
import bpy, sys, json, importlib.util, addon_utils, os
argv=sys.argv[sys.argv.index("--")+1:]
cfg=json.load(open(argv[0])); OUT=argv[1]
here=os.path.dirname(os.path.abspath(__file__))
spec=importlib.util.spec_from_file_location("hm",os.path.join(here,"..","harness_v2.py")); H=importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
addon_utils.enable("rigify",default_set=True,persistent=False)
R=bpy.data.objects[cfg["armature"]]
def info(R):
    d={}
    for pb in R.pose.bones:
        b=pb.bone
        d[pb.name]={"rm":pb.rotation_mode,"seg":b.bbone_segments,"head":tuple(round(x,5) for x in b.head_local),"tail":tuple(round(x,5) for x in b.tail_local),
          "roll":None,"deform":b.use_deform,"lockr":tuple(pb.lock_rotation),"cs":pb.custom_shape.name if pb.custom_shape else None,"ik_stretch":pb.ik_stretch}
    return d
a=info(R)
def mesh(R):
    dg=bpy.context.evaluated_depsgraph_get(); out={}
    for o in H.bound_meshes(R,cfg):
        eo=o.evaluated_get(dg); me=eo.to_mesh(); out[o.name]=[tuple(v.co) for v in me.vertices]; eo.to_mesh_clear()
    return out
ma=mesh(R)
meta=bpy.data.objects[cfg["rebuild"]["metarig"]]
vl=bpy.context.view_layer
for o in vl.objects: o.select_set(False)
meta.hide_viewport=False; meta.hide_set(False); vl.objects.active=meta; meta.select_set(True)
bpy.ops.pose.rigify_generate()
R2=meta.data.rigify_target_rig
b=info(R2)
mb=mesh(R2)
diff={"rotation_mode":[],"bbone_segments":[],"head_tail_moved_mm":[],"deform":[],"lock_rot":[],"custom_shape":[],"only_before":[],"only_after":[]}
for n in a:
    if n not in b: diff["only_before"].append(n); continue
    x,y=a[n],b[n]
    if x["rm"]!=y["rm"]: diff["rotation_mode"].append([n,x["rm"],y["rm"]])
    if x["seg"]!=y["seg"]: diff["bbone_segments"].append([n,x["seg"],y["seg"]])
    d=max(max(abs(p-q) for p,q in zip(x["head"],y["head"])),max(abs(p-q) for p,q in zip(x["tail"],y["tail"])))*1000
    if d>0.01: diff["head_tail_moved_mm"].append([n,round(d,3)])
    if x["deform"]!=y["deform"]: diff["deform"].append(n)
    if x["lockr"]!=y["lockr"]: diff["lock_rot"].append(n)
    if x["cs"]!=y["cs"]: diff["custom_shape"].append([n,x["cs"],y["cs"]])
diff["only_after"]=[n for n in b if n not in a]
mm=0;cnt=0
for k in ma:
    for p,q in zip(ma[k],mb[k]):
        dd=sum((u-v)**2 for u,v in zip(p,q))**.5*1000
        mm=max(mm,dd); cnt+= dd>0.01
diff["rest_mesh_max_move_mm"]=round(mm,3); diff["rest_mesh_verts_moved"]=cnt
json.dump(diff,open(OUT,"w"),indent=1)
print("PROBE DONE")
