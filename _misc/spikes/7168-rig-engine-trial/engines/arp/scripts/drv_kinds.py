import bpy,sys,json,re
from collections import Counter
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
c=Counter(); ex=Counter(); props=Counter()
for fc in rig.animation_data.drivers:
    p=fc.data_path
    m=re.search(r'\.constraints\["(.+?)"\]\.(\w+)$',p)
    if m: k="constraint."+m.group(2)
    else: k=p.split(".")[-1]
    c[k]+=1; ex[fc.driver.expression]+=1
    for v in fc.driver.variables:
        for t in v.targets: props[re.sub(r'^pose\.bones\["[^"]+"\]','',t.data_path)]+=1
print("DK",json.dumps({"kinds":c,"expressions":ex.most_common(12),"source_props":props.most_common(14)}))
