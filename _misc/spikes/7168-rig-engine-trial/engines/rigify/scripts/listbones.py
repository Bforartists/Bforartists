import bpy, sys, json
argv=sys.argv[sys.argv.index("--")+1:]
arm=bpy.data.objects[argv[0]]
out={}
for pb in arm.pose.bones:
    b=pb.bone
    if b.name.startswith(("DEF-","MCH-","ORG-")): continue
    props={k:pb[k] for k in pb.keys() if not k.startswith("_") and isinstance(pb[k],(int,float))}
    out[b.name]={"coll":[c.name for c in b.collections],"props":props,"lock":[pb.lock_location[:],pb.lock_rotation[:]],"par":b.parent.name if b.parent else None}
json.dump(out,open(argv[1],"w"),indent=0)
print("N",len(out), len(arm.pose.bones))
