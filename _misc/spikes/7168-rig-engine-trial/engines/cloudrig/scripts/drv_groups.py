import bpy, sys, json, re
from collections import defaultdict, Counter
out = sys.argv[sys.argv.index('--')+1]
A=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith('CLOUD RIG')][0]
res=[]
def scan(idb, where):
    ad=idb.animation_data
    if not ad: return
    for fc in ad.drivers:
        d=fc.driver
        dp=fc.data_path
        m=re.match(r'pose\.bones\["([^"]+)"\](?:\.constraints\["([^"]+)"\])?\.?(.*)',dp)
        bone,con,prop=(m.groups() if m else (None,None,dp))
        vs=[]
        for v in d.variables:
            t=v.targets[0]
            vs.append({"type":v.type,"id":t.id.name if t.id else None,"bone":t.bone_target,"path":t.data_path,"ttype":t.transform_type if v.type=='TRANSFORMS' else None,"space":t.transform_space if v.type=='TRANSFORMS' else None})
        res.append({"where":where,"data_path":dp,"bone":bone,"con":con,"prop":prop,"index":fc.array_index,"type":d.type,"expr":d.expression,"vars":vs,"mods":len(fc.modifiers)})
scan(A,'object'); scan(A.data,'armature')
for o in bpy.data.objects:
    if o is not A: scan(o,'obj:'+o.name)
    if o.type=='MESH': 
        scan(o.data,'mesh:'+o.name)
        if o.data.shape_keys: scan(o.data.shape_keys,'sk')
json.dump(res,open(out,'w'),indent=0)
print("DRV",len(res))
