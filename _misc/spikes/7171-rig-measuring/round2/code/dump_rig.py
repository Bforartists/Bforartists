import bpy, sys, json
a = sys.argv[sys.argv.index("--")+1:]
name, out = a[0], a[1]
o = bpy.data.objects[name]
rows = []
for p in o.pose.bones:
    b = p.bone
    rows.append(dict(name=p.name, parent=b.parent.name if b.parent else None, deform=b.use_deform, conn=b.use_connect,
        head=[round(x,4) for x in b.head_local], tail=[round(x,4) for x in b.tail_local],
        cols=[c.name for c in b.collections], hide=b.hide, shape=p.custom_shape.name if p.custom_shape else None,
        lockr=list(p.lock_rotation), lockl=list(p.lock_location), rmode=p.rotation_mode,
        cons=[dict(n=c.name,t=c.type,infl=round(c.influence,3),tgt=getattr(getattr(c,'target',None),'name',None),sub=getattr(c,'subtarget',None),mute=c.mute, pole=getattr(c,'pole_subtarget',None), chain=getattr(c,'chain_count',None)) for c in p.constraints],
        props={k:(v if isinstance(v,(int,float,str)) else None) for k,v in p.items() if not k.startswith('_')}))
cols = [dict(name=c.name, visible=c.is_visible, parent=c.parent.name if c.parent else None, n=len(c.bones)) for c in o.data.collections_all]
json.dump(dict(bones=rows, collections=cols, props={k:(v if isinstance(v,(int,float,str)) else None) for k,v in o.items() if not k.startswith('_')}), open(out,"w"), indent=0)
print("dumped", len(rows))
