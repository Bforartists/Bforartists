# SPDX-License-Identifier: GPL-3.0-or-later
# C: what a build produces, how long it takes, what a rebuild keeps and what it changes. Headless.
#   run.sh bfa|blender t_c_measure.py -- <out.json>
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import mantis_boot
import arm_graph

OUT = sys.argv[sys.argv.index("--") + 1]
mantis_boot.enable(verbose=False)
R = {"core": bpy.app.version_string, "hash": bpy.app.build_hash.decode()}


def scene_state():
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    return {"objects": sorted(o.name for o in bpy.data.objects),
            "selected": sorted(o.name for o in bpy.data.objects if o.select_get()),
            "active": vl.objects.active.name if vl.objects.active else None,
            "frame": sc.frame_current, "use_lock_interface": sc.render.use_lock_interface,
            "armatures": sorted(a.name for a in bpy.data.armatures), "actions": sorted(a.name for a in bpy.data.actions),
            "texts": [t.name for t in bpy.data.texts], "node_groups": [n.name for n in bpy.data.node_groups],
            "collections": sorted(c.name for c in bpy.data.collections),
            "meshes": sorted(m.name for m in bpy.data.meshes),
            "mode": bpy.context.object.mode if bpy.context.object else None}


def fcs(ob):
    # Blender 5 layered actions: fcurves live in the channelbag of the object's slot
    ad = ob.animation_data
    if not ad or not ad.action:
        return []
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return [(f.data_path, len(f.keyframe_points)) for f in cb.fcurves] if cb else []


def timed(fn):
    t = time.perf_counter(); r = fn(); return time.perf_counter() - t, r


def parse_exec(tree):
    tree.do_live_update = False
    t1, _ = timed(lambda: tree.update_tree(None, force=True))
    t2, _ = timed(lambda: tree.execute_tree(bpy.context))
    return t1, t2


# ---- 1 small graph: content and timing
tree, g, bones = arm_graph.build_arm_tree()
R["small_nodes"] = len(tree.nodes); R["small_links"] = len(tree.links)
times = []
for i in range(5):
    times.append(parse_exec(tree) if i == 0 else None)
    if i:
        tree.hash_recursive = ""
        times[-1] = parse_exec(tree)
R["small_parse_exec_s"] = [[round(a, 4), round(b, 4)] for a, b in times]
ob = bpy.data.objects["Arm"]
R["rig"] = {
    "bones": len(ob.data.bones), "deform": sum(b.use_deform for b in ob.data.bones),
    "constraints": {t: sum(1 for pb in ob.pose.bones for c in pb.constraints if c.type == t) for t in sorted({c.type for pb in ob.pose.bones for c in pb.constraints})},
    "drivers": [{"path": fc.data_path, "type": fc.driver.type, "expr": fc.driver.expression, "simple": fc.driver.is_simple_expression,
                 "valid": fc.driver.is_valid, "vars": [(v.name, v.type, v.targets[0].data_path) for v in fc.driver.variables]} for fc in ob.animation_data.drivers],
    "collections": {c.name: [b.name for b in c.bones] for c in ob.data.collections_all},
    "pose_position": ob.data.pose_position, "object_props": dict(ob.items()), "data_props": dict(ob.data.items()),
    "bone_props": {pb.name: {k: pb[k] for k in pb.keys()} for pb in ob.pose.bones if pb.keys()},
    "texts": len(bpy.data.texts), "shapes": sum(1 for pb in ob.pose.bones if pb.custom_shape),
    "parents": {b.name: (b.parent.name if b.parent else None) for b in ob.data.bones},
    "head_tail": {b.name: [list(map(lambda x: round(x, 5), b.head_local)), list(map(lambda x: round(x, 5), b.tail_local))] for b in ob.data.bones},
    "ik_chain_pole": [(c.chain_count, round(c.pole_angle, 4)) for pb in ob.pose.bones for c in pb.constraints if c.type == 'IK'],
    "scene_after_build": scene_state(),
}
# ---- 2 live re-execution: move the elbow input, parse + execute
live = []
for i in range(10):
    tree.nodes["In_Elbow"].outputs[0].default_value = (0.45, 0.03 + 0.005 * i, 1.15)
    live.append(parse_exec(tree))
R["live_reexec_s"] = [[round(a, 4), round(b, 4)] for a, b in live]
R["live_reexec_mean_ms"] = round(1000 * sum(a + b for a, b in live) / len(live), 2)

# ---- 3 larger graph: 8 arms in one tree
big = bpy.data.node_groups.new("Big", "MantisTree")
for k in range(8):
    arm_graph.build_arm_tree(tree=big, prefix="A%d_" % k, row0=k * 12, armature_name="ArmBig%d" % k, side=".L" if k % 2 == 0 else ".R",
                             joints={"Shoulder": (0.2 + k, 0, 1.4), "Elbow": (0.45 + k, 0.03, 1.15), "Wrist": (0.7 + k, 0, 0.95), "Tip": (0.8 + k, 0, 0.88)})
R["big_nodes"] = len(big.nodes); R["big_links"] = len(big.links)
bt = []
for i in range(3):
    big.hash_recursive = ""
    bt.append(parse_exec(big))
R["big_parse_exec_s"] = [[round(a, 4), round(b, 4)] for a, b in bt]
R["big_bones"] = sum(len(bpy.data.objects["ArmBig%d" % k].data.bones) for k in range(8))
# change one input in the big tree: cost of a live re-execution of everything
big.nodes["A3_In_Elbow"].outputs[0].default_value = (3.5, 0.08, 1.15)
R["big_live_one_input_s"] = [round(x, 4) for x in parse_exec(big)]
for k in range(8):
    bpy.data.objects.remove(bpy.data.objects["ArmBig%d" % k])
bpy.data.node_groups.remove(big)

# ---- 4 rebuild: what survives
tree.nodes["In_Elbow"].outputs[0].default_value = (0.45, 0.03, 1.15)
parse_exec(tree)
ob = bpy.data.objects["Arm"]
cube = bpy.data.objects.new("UserCube", bpy.data.meshes.new("UserCubeMesh"))
bpy.context.scene.collection.objects.link(cube)
cam = bpy.data.objects.new("UserEmpty", None); bpy.context.scene.collection.objects.link(cam)
# user work on the rig
pb = ob.pose.bones["fk_forearm.L"]
pb.rotation_mode = 'XYZ'
pb.rotation_euler = (0.4, 0, 0)
pb.keyframe_insert("rotation_euler", frame=1)
pb.rotation_euler = (0.9, 0, 0)
pb.keyframe_insert("rotation_euler", frame=20)
bpy.context.scene.frame_set(10)
c_user = ob.pose.bones["fk_hand.L"].constraints.new('LIMIT_ROTATION'); c_user.name = "UserLimit"
ob.pose.bones["fk_upper_arm.L"]["user_prop"] = 7
ob.pose.bones["fk_upper_arm.L"].custom_shape_scale_xyz = (2, 2, 2)
ob["object_prop"] = "mine"
ob.parent = cube  # user parented the rig under something
mesh = bpy.data.meshes.new("SkinMesh"); mo = bpy.data.objects.new("SkinMesh", mesh); bpy.context.scene.collection.objects.link(mo)
mesh.from_pydata([(0.2, 0, 1.4), (0.45, 0.03, 1.15), (0.7, 0, 0.95), (0.8, 0, 0.88)], [], []);
for vg in ("DEF-upper_arm.L", "DEF-forearm.L"):
    mo.vertex_groups.new(name=vg).add([0, 1], 1.0, 'REPLACE')
mod = mo.modifiers.new("Armature", 'ARMATURE'); mod.object = ob
for o in bpy.data.objects:
    o.select_set(False)
cube.select_set(True); bpy.context.view_layer.objects.active = cube   # the artist is working on another object
bpy.context.view_layer.update()
before = {"scene": scene_state(), "bones": [b.name for b in ob.data.bones],
          "rot": list(ob.pose.bones["fk_forearm.L"].rotation_euler), "has_action": bool(ob.animation_data and ob.animation_data.action),
          "fcurves": fcs(ob),
          "user_constraint": [c.name for c in ob.pose.bones["fk_hand.L"].constraints],
          "user_prop": ob.pose.bones["fk_upper_arm.L"].get("user_prop"), "obj_prop": ob.get("object_prop"),
          "parent": ob.parent.name if ob.parent else None, "vgroups": [v.name for v in mo.vertex_groups], "mod_object": mod.object.name,
          "shape_scale": list(ob.pose.bones["fk_upper_arm.L"].custom_shape_scale_xyz)}
bone_ids = {b.name: b.as_pointer() for b in ob.data.bones}
tree.nodes["In_Elbow"].outputs[0].default_value = (0.47, 0.06, 1.14)  # the artist moved a joint
tr = parse_exec(tree)
ob2 = bpy.data.objects.get("Arm")
bpy.context.view_layer.update()
after = {"scene": scene_state(), "same_object": ob2 is ob, "bones": [b.name for b in ob2.data.bones],
         "rot": list(ob2.pose.bones["fk_forearm.L"].rotation_euler), "has_action": bool(ob2.animation_data and ob2.animation_data.action),
         "fcurves": fcs(ob2),
         "user_constraint": [c.name for c in ob2.pose.bones["fk_hand.L"].constraints],
         "user_prop": ob2.pose.bones["fk_upper_arm.L"].get("user_prop"), "obj_prop": ob2.get("object_prop"),
         "parent": ob2.parent.name if ob2.parent else None, "vgroups": [v.name for v in mo.vertex_groups], "mod_object": mod.object.name if mod.object else None,
         "shape_scale": list(ob2.pose.bones["fk_upper_arm.L"].custom_shape_scale_xyz),
         "elbow_head_moved": [round(x, 4) for x in ob2.data.bones["fk_forearm.L"].head_local],
         "action_still_animates_at_frame_10": round(ob2.pose.bones["fk_forearm.L"].rotation_euler[0], 4),
         "pose_position": ob2.data.pose_position}
R["rebuild"] = {"before": before, "after": after, "time_s": [round(x, 4) for x in tr]}
# frames: does evaluation after the rebuild still drive the bone from the action?
bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
R["rebuild"]["rot_at_frame1_after"] = round(ob2.pose.bones["fk_forearm.L"].rotation_euler[0], 4)
# a second rebuild without any change: identical?
parse_exec(tree)
R["rebuild"]["second_rebuild_bones"] = [b.name for b in bpy.data.objects["Arm"].data.bones]

# ---- 5 hash skip: no change -> does update_tree do nothing
t0 = time.perf_counter(); tree.update_tree(None); tree.execute_tree(bpy.context)
R["no_change_update_exec_s"] = round(time.perf_counter() - t0, 5)

json.dump(R, open(OUT, "w"), indent=1, default=str)
print("DONE", OUT)
