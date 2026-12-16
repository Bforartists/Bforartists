# SPDX-License-Identifier: GPL-3.0-or-later
# D: does a rig built by Mantis behave the same without the add-on?
#   run.sh <core> t_d_poses.py -- make  <outdir>          (add-on ON: build, record poses, save two files)
#   run.sh <core> t_d_poses.py -- check <blend> <out.json> (add-on never loaded; open the file, record the same poses)
# Poses are written by script, the rig is tagged so drivers run (EXPRESSIONS.md note), evaluated pose-bone
# matrices (armature space) are stored. Comparing the JSON files gives the largest difference.
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
MODE = argv[0]

POSES = [
    ("rest", {}),
    ("ik_move", {"ik": 1.0, "ik_hand.L": {"loc": (0.04, 0.05, 0.08)}}),
    ("ik_rot_pole", {"ik": 1.0, "ik_hand.L": {"rot": (0.3, 0.2, 0.5), "loc": (-0.03, 0.0, 0.06)}, "ik_arm_pole.L": {"loc": (0.05, 0.0, 0.0)}}),
    ("fk_bend", {"ik": 0.0, "fk_upper_arm.L": {"rot": (0.3, 0.0, 0.2)}, "fk_forearm.L": {"rot": (0.8, 0.0, 0.0)}, "fk_hand.L": {"rot": (0.0, 0.5, 0.0)}}),
    ("blend_half", {"ik": 0.5, "ik_hand.L": {"loc": (0.0, 0.03, 0.1)}, "fk_forearm.L": {"rot": (0.5, 0.0, 0.1)}}),
    ("ik_far", {"ik": 1.0, "ik_hand.L": {"loc": (0.0, 0.0, 0.25)}}),
]


def capture(ob):
    out = {}
    for name, spec in POSES:
        for pb in ob.pose.bones:
            pb.location = (0, 0, 0); pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
        ob.pose.bones["ik_hand.L"]["ik"] = spec.get("ik", 1.0)
        for bn, v in spec.items():
            if bn == "ik":
                continue
            if "loc" in v:
                ob.pose.bones[bn].location = v["loc"]
            if "rot" in v:
                ob.pose.bones[bn].rotation_euler = v["rot"]
        ob.update_tag()
        bpy.context.view_layer.update()
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        out[name] = {pb.name: [list(r) for r in pb.matrix] for pb in ev.pose.bones}
    for pb in ob.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0)
    ob.pose.bones["ik_hand.L"]["ik"] = 1.0
    return out


def inspect():
    return {"core": bpy.app.version_string, "autoexec_fail": bpy.app.autoexec_fail,
            "texts": [t.name for t in bpy.data.texts], "node_groups": [(n.name, n.bl_idname, len(n.nodes)) for n in bpy.data.node_groups],
            "objects": [(o.name, o.type) for o in bpy.data.objects],
            "handlers": {n: len(getattr(bpy.app.handlers, n)) for n in ("depsgraph_update_pre", "depsgraph_update_post", "load_post", "undo_post", "exit_pre")},
            "timers_registered": None,
            "addons_enabled": [a for a in bpy.context.preferences.addons.keys() if "mantis" in a.lower()],
            "mantis_module_loaded": any("mantis" in m.lower() for m in sys.modules),
            "driver_summary": [(fc.data_path.split(".")[-2] if False else fc.data_path, fc.driver.type, fc.driver.expression, fc.driver.is_simple_expression, fc.driver.is_valid)
                               for fc in bpy.data.objects["Arm"].animation_data.drivers] if bpy.data.objects.get("Arm") and bpy.data.objects["Arm"].animation_data else [],
            "id_props_object": list(bpy.data.objects["Arm"].keys()) if bpy.data.objects.get("Arm") else [],
            "all_ids_with_mantis_in_name": [i.name for coll in (bpy.data.node_groups, bpy.data.texts, bpy.data.objects) for i in coll if "mantis" in i.name.lower()]}


if MODE == "make":
    import mantis_boot, arm_graph
    outdir = argv[1]
    mantis_boot.enable(verbose=False)
    tree, g, bones = arm_graph.build_arm_tree()
    arm_graph.execute(tree)
    ob = bpy.data.objects["Arm"]
    # a skinned mesh so the deform side is part of the comparison
    mesh = bpy.data.meshes.new("SkinMesh"); mo = bpy.data.objects.new("SkinMesh", mesh); bpy.context.scene.collection.objects.link(mo)
    import bmesh
    bm = bmesh.new()
    for b in ob.data.bones:
        if b.use_deform:
            bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.04, radius2=0.03, depth=b.length,
                                  matrix=Matrix.Translation(b.head_local) @ b.matrix_local.to_3x3().to_4x4() @ Matrix.Translation((0, b.length / 2, 0)) @ Matrix.Rotation(-1.5707963, 4, 'X'))
    bm.to_mesh(mesh); bm.free()
    mo.parent = ob
    bpy.context.view_layer.objects.active = mo
    for o in bpy.data.objects: o.select_set(False)
    mo.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    R = {"addon_on": capture(ob), "inspect_on": inspect(), "verts": len(mesh.vertices), "vgroups": [v.name for v in mo.vertex_groups]}
    # same file state with the add-on switched off in this process
    mantis_boot.disable()
    R["inspect_off_same_process"] = inspect()
    R["addon_off_same_process"] = capture(ob)
    mantis_boot.enable(verbose=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, "arm_with_tree.blend"), compress=False)
    bpy.data.node_groups.remove(bpy.data.node_groups["Arm_IKFK"])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, "arm_clean.blend"), compress=False)
    json.dump(R, open(os.path.join(outdir, "d_make_%s.json" % ("bfa" if "Bforartists" in bpy.app.binary_path or "bforartists" in bpy.app.binary_path.lower() else "blender")), "w"))
    print("MADE", R["verts"], R["vgroups"])
else:
    blend, out = argv[1], argv[2]
    ob = bpy.data.objects["Arm"]
    R = {"inspect": inspect(), "poses": capture(ob)}
    json.dump(R, open(out, "w"))
    print("CHECKED", out)
