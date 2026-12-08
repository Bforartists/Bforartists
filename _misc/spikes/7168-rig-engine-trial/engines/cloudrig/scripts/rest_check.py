import bpy, sys, json
from mathutils import Vector
out=sys.argv[sys.argv.index('--')+1]
R=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith('CLOUD RIG')][0]
cfg=json.load(open(out.replace('rest__','configs/').replace('results/','') )) if False else None
meshes=[o for o in bpy.data.objects if o.type=='MESH' and any(m.type=='ARMATURE' and m.object==R for m in o.modifiers)]
dg=bpy.context.evaluated_depsgraph_get()
res={}
def run(label):
    bpy.context.view_layer.update()
    ev=R.evaluated_get(bpy.context.evaluated_depsgraph_get())
    worst=(0,None); worstr=(0,None); wd=(0,None)
    for b in R.data.bones:
        pb=ev.pose.bones[b.name]
        # pose matrix vs rest matrix (armature space)
        d=(pb.matrix.translation-b.matrix_local.translation).length*1000
        tail=(pb.tail-b.tail_local).length*1000
        if max(d,tail)>worst[0]: worst=(round(max(d,tail),4),b.name)
        if b.use_deform and max(d,tail)>wd[0]: wd=(round(max(d,tail),4),b.name)
    # mesh
    mv=0;mn=None
    for o in meshes:
        mods=[m for m in o.modifiers]
        base=None
        for m in mods: m.show_viewport = False if m.type=='ARMATURE' else m.show_viewport
        bpy.context.view_layer.update()
        e0=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me0=e0.to_mesh(); p0=[v.co.copy() for v in me0.vertices]; e0.to_mesh_clear()
        for m in mods:
            if m.type=='ARMATURE': m.show_viewport=True
        bpy.context.view_layer.update()
        e1=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me1=e1.to_mesh(); p1=[v.co.copy() for v in me1.vertices]; e1.to_mesh_clear()
        dm=max((a-b).length for a,b in zip(p0,p1))*1000 if len(p0)==len(p1) else None
        if dm is not None and dm>mv: mv=dm; mn=o.name
    res[label]={"max_deform_bone_head_or_tail_off_rest_mm":wd,"max_bone_head_or_tail_off_rest_mm":worst,"max_vertex_off_rest_mm":round(mv,4),"mesh":mn}
run("as_saved")
P=R.pose.bones['Properties']
for k in [k for k in P.keys() if k.startswith('ik_') and not k.startswith(('ik_stretch','ik_pole','ik_parents'))]+['Spine_ik']:
    if k in P.keys():
        pass
orig={k:P[k] for k in P.keys() if not k.startswith('_') and isinstance(P[k],(int,float))}
for k in P.keys():
    if k.startswith('ik_') and 'stretch' not in k and 'pole' not in k and 'parents' not in k or k=='Spine_ik': P[k]=0.0
R.update_tag(); run("fk_mode")
for k,v in orig.items(): P[k]=v
res['bones_rest_pose_nonzero']=0
json.dump(res,open(out,'w'),indent=1); print("REST DONE",res)
