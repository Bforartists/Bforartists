import bpy, json
m = json.load(open("<work>/v3_kit/code/maps/rigify__biped_light.json"))
ob = bpy.data.objects[m["armature"]]
ctl = [e["control"] for e in m["fk"].values()] + [m["translate"]["control"]]
for c in ctl:
    p = ob.pose.bones[c]
    print("RIGIFYLOCK %-16s rot=%-10s lockLoc=%s lockRot=%s" % (c, p.rotation_mode, "".join("1" if x else "0" for x in p.lock_location), "".join("1" if x else "0" for x in p.lock_rotation)))
