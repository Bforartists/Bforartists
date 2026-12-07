import bpy, sys, os, json, time
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
t0=time.time()
info = rigload.open_rig("rain"); print(info, "open s", time.time()-t0)
rig = rigload.find_armature(None)
print(rig.name, len(rig.pose.bones), rig.data.pose_position, "collections", len(rig.data.collections_all))
print("rig props:", {k: (rig[k] if not hasattr(rig[k],'to_dict') else '...') for k in rig.keys()} if rig.keys() else None)
out = {"collections": [], "bones": {}}
for c in rig.data.collections_all:
    out["collections"].append(dict(name=c.name, visible=c.is_visible, own_visible=c.is_visible_ancestors if hasattr(c,'is_visible_ancestors') else None, parent=c.parent.name if c.parent else None, nbones=len(c.bones)))
names = sys.argv[sys.argv.index("--")+1:]
names = names[0].split(",")
ad = rig.animation_data
print("anim data:", ad and (ad.action and ad.action.name), "drivers", ad and len(ad.drivers))
for n in names:
    pb = rig.pose.bones.get(n)
    if not pb: out["bones"][n]="MISSING"; continue
    b = pb.bone
    out["bones"][n] = dict(collections=[c.name for c in b.collections], coll_visible=[c.is_visible for c in b.collections], hide=b.hide, hide_select=b.hide_select, shape=pb.custom_shape.name if pb.custom_shape else None,
        lock_rot=list(pb.lock_rotation), lock_loc=list(pb.lock_location), rotmode=pb.rotation_mode, parent=b.parent.name if b.parent else None, connected=b.use_connect,
        constraints=[(c.type, c.name, round(c.influence,3), getattr(getattr(c,'subtarget',None),'__str__',lambda:'')() if hasattr(c,'subtarget') else '') for c in pb.constraints],
        props={k: (pb[k] if isinstance(pb[k],(int,float,str)) else '?') for k in pb.keys()}, bbone_segments=b.bbone_segments, head=list(b.head_local), tail=list(b.tail_local),
        loc=list(pb.location), rot=list(pb.rotation_euler) if pb.rotation_mode not in("QUATERNION","AXIS_ANGLE") else list(pb.rotation_quaternion), use_deform=b.use_deform)
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rain/out/probe_a.json","w"), indent=1, default=str)
print("done", time.time()-t0)
