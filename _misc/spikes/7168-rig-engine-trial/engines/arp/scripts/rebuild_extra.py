"""What survives Match to Rig that is not animation: manual pose, user constraint on a control, user custom property,
user bone collection assignment, widget (custom shape) change, a user-added driver, user-added child bone (edit mode)."""
import bpy, sys, os, json, importlib.util
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rb", os.path.join(here, "rebuild_arp.py"))
# reuse helper code by exec of the top part up to the first press
src = open(os.path.join(here, "rebuild_arp.py"), encoding="utf-8").read()
head = src[:src.index("# ---- the unchanged-rig presses, with timing")]
sys.argv = [sys.argv[0], "--", sys.argv[sys.argv.index("--") + 1], sys.argv[sys.argv.index("--") + 2], sys.argv[sys.argv.index("--") + 3]]
exec(compile(head, "rebuild_head", "exec"))
pb = rig.pose.bones["c_foot_ik.l"]
r = {}
pb.location[2] = 0.1
pb["user_prop"] = 7.0
c = pb.constraints.new('COPY_LOCATION'); c.name = "USERCON"; c.target = rig; c.subtarget = "c_pos"; c.influence = 0.0
cs_obj = bpy.data.objects.new("user_shape", None)
mark = rig.pose.bones["c_leg_pole.l"]; old_scale = mark.custom_shape_scale_xyz[:]
mark.custom_shape_scale_xyz = (2, 2, 2)
ncol = [c_.name for c_ in rig.data.bones["c_foot_ik.l"].collections]
newcol = rig.data.collections.new("USERCOL"); newcol.assign(rig.data.bones["c_foot_ik.l"])
fc = rig.driver_add('pose.bones["c_foot_ik.l"].scale', 0)
fc.driver.type = 'SCRIPTED'; fc.driver.expression = "1.0"
n_dr = len(rig.animation_data.drivers)
select_rig()
op(bpy.ops.object.mode_set, mode='EDIT')
nb = rig.data.edit_bones.new("USERBONE"); nb.head = (0, 0, 1); nb.tail = (0, 0, 1.2); nb.parent = rig.data.edit_bones["c_traj"]
op(bpy.ops.object.mode_set, mode='OBJECT')
rr, err, ms = press()
rig = bpy.data.objects[cfg["armature"]]
pb = rig.pose.bones["c_foot_ik.l"]
r["press"] = [rr, err, round(ms, 1)]
r["manual_pose_location_z_kept"] = round(pb.location[2], 4)
r["user_custom_property_kept"] = pb.get("user_prop")
r["user_constraint_kept"] = "USERCON" in pb.constraints
r["custom_shape_scale_change_kept"] = tuple(round(x, 2) for x in rig.pose.bones["c_leg_pole.l"].custom_shape_scale_xyz)
r["user_bone_collection_kept"] = "USERCOL" in rig.data.collections_all and "c_foot_ik.l" in [b.name for b in rig.data.collections_all["USERCOL"].bones] if "USERCOL" in rig.data.collections_all else False
r["user_driver_kept"] = any(f.data_path == 'pose.bones["c_foot_ik.l"].scale' for f in rig.animation_data.drivers)
r["drivers_before_after"] = [n_dr, len(rig.animation_data.drivers)]
r["user_bone_kept"] = "USERBONE" in rig.data.bones
r["bone_count_after"] = len(rig.data.bones)
json.dump(r, open(OUT, "w"), indent=1)
print("EXTRA", r)
