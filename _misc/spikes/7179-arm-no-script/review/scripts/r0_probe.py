"""Reviewer probe: what is in the rig (names, object matrix, IK settings, description fields)."""
import bpy, sys, json
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
print("OBJ", rig.name, [list(r) for r in rig.matrix_world], rig.data.name)
for b in rig.data.bones:
    pb = rig.pose.bones[b.name]
    print("BONE", b.name, "parent", b.parent.name if b.parent else None, "deform", b.use_deform, "rotmode", pb.rotation_mode,
          "colls", [c.name for c in b.collections], "desc", {k: (b[k] if not hasattr(b[k], "to_dict") else b[k].to_dict()) for k in b.keys()},
          "pose_props", {k: pb[k] for k in pb.keys()},
          "cons", [(c.type, c.name, getattr(c, "subtarget", None)) for c in pb.constraints])
for c in rig.data.collections_all:
    print("COLL", c.name, c.is_visible, {k: c[k] for k in c.keys()})
print("ARMDATA", {k: rig.data[k] for k in rig.data.keys()})
ik = rig.pose.bones["ik_forearm.L"].constraints["IK"]
print("IK", ik.pole_angle, ik.chain_count, ik.use_tail, ik.use_stretch)
for n in ("ik_upper_arm.L", "ik_forearm.L"):
    p = rig.pose.bones[n]
    print("IKBONE", n, p.lock_ik_x, p.lock_ik_y, p.lock_ik_z, p.ik_stretch, p.use_ik_limit_x, p.ik_min_x, p.ik_max_x)
print("UI parent", rig.pose.bones["ik_hand.L"].id_properties_ui("parent").as_dict())
print("UI ik", rig.pose.bones["ik_hand.L"].id_properties_ui("ik").as_dict())
print("RESOLVE", repr(rig.pose.bones["ik_hand.L"].path_resolve('["parent"]')))
for fc in rig.animation_data.drivers:
    print("DRV", fc.data_path, fc.driver.type, fc.driver.expression, fc.driver.is_valid, fc.driver.is_simple_expression)
