import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rigio
rigio.RIGS["woodendoll"] = dict(path=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "woodendoll.blend"), kind="blend")
from rigio import open_rig, find_armature
open_rig("woodendoll"); rig = find_armature(); pb = rig.pose.bones
print("OBJSCALE", tuple(rig.scale), "loc", tuple(rig.location))
for f in rig.animation_data.drivers:
    for v in f.driver.variables:
        for t in v.targets: print("DRV", f.data_path, v.type, t.bone_target, t.transform_type, t.transform_space, t.rotation_mode, "valid", f.driver.is_valid)
for n in ("Bone", "Bone.008", "Bone.001", "Bone.009"):
    p = pb[n]; print("SW", n, "loc", tuple(p.location), "lock", tuple(p.lock_location), tuple(p.lock_rotation), "par", p.parent, [(c.type, c.use_min_x, c.min_x, c.use_max_x, c.max_x, c.use_min_y, c.min_y, c.use_max_y, c.max_y, c.use_min_z, c.min_z, c.use_max_z, c.max_z, c.owner_space) for c in p.constraints if c.type == 'LIMIT_LOCATION'], "head", tuple(p.bone.head_local), "tail", tuple(p.bone.tail_local))
for p in pb:
    for c in p.constraints:
        if c.type == 'IK': print("IK", p.name, "->", c.target.name if c.target else None, c.subtarget, "pole", c.pole_subtarget, "chain", c.chain_count, "rot", c.use_rotation, "tail", c.use_tail, "mute", c.mute, "infl", c.influence, "polang", c.pole_angle)
for n in ("arm.L.001","Bone.005"): print("EXISTS", n, n in pb)
print("MESH", [(o.name, len(o.data.vertices), o.hide_viewport, o.hide_get(), [m.type for m in o.modifiers], o.parent.name if o.parent else None) for o in bpy.data.objects if o.type=='MESH'])
vl = bpy.context.view_layer
for x in (0.0, -1.0, -0.5, 0.5, 1.0, 2.0):
    for n in ("Bone", "Bone.008"): pb[n].location = (x, 0, 0)
    rig.update_tag(); vl.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    print("INFL x=%g" % x, "arm", ev.pose.bones["forearm.L"].constraints["IK"].influence, ev.pose.bones["arm.L"].constraints["IK"].influence, "leg", ev.pose.bones["leg.L"].constraints["IK"].influence, ev.pose.bones["lap.L"].constraints["IK"].influence, "evalloc", tuple(ev.pose.bones["Bone"].location), "forearm head", tuple(round(v,3) for v in ev.pose.bones["forearm.L"].head))
