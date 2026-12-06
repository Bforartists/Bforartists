import bpy, sys, json, math, re
from mathutils import Vector
base, out = sys.argv[sys.argv.index('--')+1:][:2]
rigs = ['human','fox','horse','dog' ,'bird','dragon','kaiju','shark','snake','spider']
res = {}
for r in rigs:
    p = f"{base}/{r}/skeleton.glb"
    import os
    if not os.path.exists(p): continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=p)
    arm = [o for o in bpy.data.objects if o.type=='ARMATURE'][0]
    mw = arm.matrix_world
    bones = arm.data.bones
    roots = [b.name for b in bones if b.parent is None]
    heads = {b.name: mw @ b.head_local for b in bones}
    tails = {b.name: mw @ b.tail_local for b in bones}
    # mirror check
    pairs=[]; unpaired=[]
    names=set(bones.keys())
    def mir(n):
        for a,b in (('_l','_r'),('_r','_l'),('.L','.R'),('.R','.L'),('_L','_R'),('_R','_L')):
            if n.endswith(a): return n[:-len(a)]+b
            if a+'_' in n: return n.replace(a+'_',b+'_')
        return None
    maxasym=0; nm=0
    for n in names:
        m = mir(n)
        if m is None: continue
        if m not in names: unpaired.append(n); continue
        nm+=1
        h=heads[n]; hm=heads[m]
        d=Vector((h.x+hm.x,h.y-hm.y,h.z-hm.z)).length
        maxasym=max(maxasym,d)
    sided=[n for n in names if mir(n)]
    centre=[n for n in names if not mir(n)]
    # depth
    def depth(b):
        d=0
        while b.parent: b=b.parent; d+=1
        return d
    maxdepth=max(depth(b) for b in bones)
    # bounds
    allp=list(heads.values())+list(tails.values())
    mn=[min(v[i] for v in allp) for i in range(3)]; mx=[max(v[i] for v in allp) for i in range(3)]
    # rest pose: for human, upperarm direction vs. horizontal
    info = dict(bone_count=len(bones), roots=roots, max_depth=maxdepth, sided=len(sided), centre=len(centre),
        unpaired_sided=unpaired, mirror_pairs_checked=nm, max_mirror_headpos_err_m=round(maxasym,5),
        bbox_min=[round(x,3) for x in mn], bbox_max=[round(x,3) for x in mx], height_m=round(mx[2]-mn[2],3),
        extent_xyz=[round(mx[i]-mn[i],3) for i in range(3)],
        armature_scale=[round(x,3) for x in arm.matrix_world.to_scale()], armature_rot=[round(math.degrees(x),1) for x in arm.matrix_world.to_euler()],
        bone_names=[b.name for b in bones],
        hierarchy={b.name:(b.parent.name if b.parent else None) for b in bones})
    if r=='human':
        for side in 'lr':
            ua=bones[f'upperarm_{side}']; la=bones[f'lowerarm_{side}']
            v=(mw@la.head_local)-(mw@ua.head_local)
            horiz=Vector((v.x,v.y,0)).length
            info[f'upperarm_{side}_angle_below_horizontal_deg']=round(math.degrees(math.atan2(-v.z,horiz)),1)
        # rest body dims
        info['hips_height_m']=round(heads['pelvis'].z-mn[2],3)
    res[r]=info
    # model.glb
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f"{base}/{r}/model.glb")
    meshes=[o for o in bpy.data.objects if o.type=='MESH' and o.name!='Icosphere']
    tris=sum(len(m.data.polygons) for m in meshes)
    allc=[]
    for m in meshes:
        for c in m.bound_box: allc.append(m.matrix_world@Vector(c))
    info['model']=dict(meshes=len(meshes), polys=tris, verts=sum(len(m.data.vertices) for m in meshes),
         bbox_h_m=round(max(c.z for c in allc)-min(c.z for c in allc),3) if allc else None,
         materials=sorted({s.material.name for m in meshes for s in m.material_slots if s.material}),
         images=sorted({im.name for im in bpy.data.images}))
json.dump(res, open(out,'w'), indent=1)
for r,i in res.items():
    print(r, i['bone_count'], 'roots',i['roots'], 'depth',i['max_depth'],'sided',i['sided'],'centre',i['centre'],'unpaired',i['unpaired_sided'],'asym',i['max_mirror_headpos_err_m'],'h',i['height_m'],'ext',i['extent_xyz'],'scale',i['armature_scale'],i['armature_rot'], i['model'])
    if r=='human': print({k:v for k,v in i.items() if 'angle' in k})
