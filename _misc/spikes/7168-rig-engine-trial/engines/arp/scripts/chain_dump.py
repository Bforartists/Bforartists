import bpy, sys, json, re
a=sys.argv[sys.argv.index("--")+1:]
rig=bpy.data.objects[a[0]]
drv={}
for fc in rig.animation_data.drivers:
    m=re.search(r'bones\["(.+?)"\]\.(?:constraints\["(.+?)"\]\.)?(\w+)',fc.data_path)
    if m: drv.setdefault(m.group(1),[]).append((m.group(2),m.group(3),fc.driver.expression,[ (v.targets[0].data_path) for v in fc.driver.variables]))
for n in a[1].split(","):
    pb=rig.pose.bones[n]
    print("CH",n,"parent",pb.parent.name if pb.parent else None,"collections",[c.name for c in pb.bone.collections][:2])
    for c in pb.constraints:
        print("   CON",c.name,c.type,"->",getattr(c,"target",None) and c.target.name,getattr(c,"subtarget",""),"pole",getattr(c,"pole_subtarget",""),"infl",round(c.influence,2),"chain",getattr(c,"chain_count",""),"mute" if c.mute else "")
    for d in drv.get(n,[]): print("   DRV",d)
