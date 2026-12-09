import bpy, sys, json, os
files = sys.argv[sys.argv.index('--')+1:]
out=[]
for p in files:
    rec=dict(file=p, bytes=os.path.getsize(p))
    try:
        bpy.ops.wm.open_mainfile(filepath=p, load_ui=False)
    except Exception as e:
        rec['open_error']=str(e)[:200]
        try:
            with bpy.data.libraries.load(p) as (df,dt):
                rec['lib_objects']=len(df.objects); rec['lib_actions']=df.actions[:5]; rec['lib_armatures']=df.armatures[:5]
        except Exception as e2: rec['lib_error']=str(e2)[:200]
        out.append(rec); continue
    rec['texts']=[(t.name, t.as_string()[:300]) for t in bpy.data.texts][:5]
    rec['scene_props']={k:str(v)[:100] for s in bpy.data.scenes for k,v in s.items() if not k.startswith('_')}
    rec['ob_props']={o.name:{k:str(v)[:80] for k,v in o.items() if not k.startswith('_')} for o in bpy.data.objects if len(o.keys())}
    rec['actions']=len(bpy.data.actions)
    rec['images']=[(i.name,i.filepath) for i in bpy.data.images][:6]
    rec['libraries']=[l.filepath for l in bpy.data.libraries]
    arms=[]
    for o in bpy.data.objects:
        if o.type=='ARMATURE':
            cons=sum(len(pb.constraints) for pb in o.pose.bones) if o.pose else 0
            deform=sum(1 for b in o.data.bones if b.use_deform)
            drv=len(o.animation_data.drivers) if o.animation_data else 0
            arms.append(dict(name=o.name,bones=len(o.data.bones),deform=deform,constraints=cons,drivers=drv,collections=len(o.data.collections_all),override=bool(o.override_library)))
    rec['armatures']=arms
    rec['meshes']=[(o.name,len(o.data.polygons)) for o in bpy.data.objects if o.type=='MESH'][:6]
    rec['generator']=bpy.data.version
    out.append(rec)
json.dump(out,open(os.environ.get('OUTJSON','blends_out.json'),'w'),indent=1,default=str)
for r in out: print(json.dumps(r,default=str)[:700])
