"""Size + own hop count + depsgraph D1 on a split Rigify file, as saved and after one Generate press.
bforartists -b -t 1 --factory-startup <file> --python s0_depth_size.py -- <rig name> <meta name> <out.json>"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv_common as C

rig_name, meta_name, out = sys.argv[sys.argv.index("--") + 1:][:3]
work = os.path.join(C.REVIEW, "work")
res = {"file": bpy.data.filepath}
R = bpy.data.objects[rig_name]
res["as_saved"] = {"size": C.size(R), "hops": C.hops(R), "d1": C.d1_ops(R, work)}
res["as_saved"]["hops"].pop("per_bone")
res["as_saved"]["size"].pop("controls")
# file facts the tester relies on
res["file_facts"] = {
    "non_quaternion_rotation_modes": {pb.name: pb.rotation_mode for pb in R.pose.bones
                                      if pb.rotation_mode != 'QUATERNION' and not pb.name.startswith(("ORG-", "MCH-", "DEF-"))},
    "deform_bbone_segments": {b.name: b.bbone_segments for b in R.data.bones if b.use_deform},
    "texts": [t.name for t in bpy.data.texts],
    "metarig_types": {pb.name: pb.rigify_type for pb in bpy.data.objects[meta_name].pose.bones if pb.rigify_type}
    if hasattr(bpy.types.PoseBone, "rigify_type") else "add-on off",
}
C.enable_rigify()
meta = bpy.data.objects[meta_name]
res["metarig_types"] = {pb.name: pb.rigify_type for pb in meta.pose.bones if pb.rigify_type}
r, ms = C.press(meta)
R = meta.data.rigify_target_rig
res["after_one_press"] = {"op": r, "ms": ms, "same_object": R.name == rig_name, "size": C.size(R), "hops": C.hops(R),
                          "d1": C.d1_ops(R, work)}
res["after_one_press"]["hops"].pop("per_bone")
res["after_one_press"]["size"].pop("controls")
res["after_one_press"]["non_quaternion_rotation_modes"] = {
    pb.name: pb.rotation_mode for pb in R.pose.bones
    if pb.rotation_mode != 'QUATERNION' and not pb.name.startswith(("ORG-", "MCH-", "DEF-"))}
res["after_one_press"]["deform_bbone_segments"] = {b.name: b.bbone_segments for b in R.data.bones if b.use_deform}
C.dump(res, out)
print("S0 DONE")
