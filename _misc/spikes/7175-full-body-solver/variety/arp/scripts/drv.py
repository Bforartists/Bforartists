import bpy, re, json, sys
ob=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
out={}
for f in ob.animation_data.drivers:
    k=f.data_path.split('.')[-1]
    if k in('rotation_euler','location','pole_angle'):
        m=re.match(r'pose\.bones\["([^"]+)"\]',f.data_path); vs=[(t.data_path or t.bone_target) for v in f.driver.variables for t in v.targets]
        out.setdefault(k,[]).append((m.group(1) if m else f.data_path, f.array_index, f.driver.expression, vs[:2]))
json.dump(out,open(sys.argv[sys.argv.index('--')+1],'w'),indent=0)
