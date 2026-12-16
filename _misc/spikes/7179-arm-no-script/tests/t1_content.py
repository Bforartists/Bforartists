"""T1: dump the content of a built rig file and validate the rig description.
  <program> -b -Y --factory-startup <file> --python t1_content.py -- <out.json> [label]
"""
import bpy, sys, json, collections

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
arm = rig.data
res = {"program": bpy.app.version_string, "file": bpy.data.filepath.replace("\\", "/").split("/")[-1]}


def props(idb):
    out = {}
    for k in idb.keys():
        v = idb[k]
        if hasattr(v, "to_dict"):
            v = v.to_dict()
        elif hasattr(v, "to_list"):
            v = v.to_list()
        out[k] = v
    return out


res["operators_module_present"] = {"bpy.ops.bfa_rig": "bfa_rig" in dir(bpy.ops), "VIEW3D_PT_bfa_rig": hasattr(bpy.types, "VIEW3D_PT_bfa_rig"),
                                   "text_blocks": len(bpy.data.texts)}
res["counts"] = {
    "objects": len(bpy.data.objects), "armature_objects": sum(o.type == 'ARMATURE' for o in bpy.data.objects),
    "mesh_objects": sum(o.type == 'MESH' for o in bpy.data.objects), "bones": len(arm.bones),
    "deform_bones": sum(b.use_deform for b in arm.bones), "constraints": sum(len(p.constraints) for p in rig.pose.bones),
    "text_blocks": len(bpy.data.texts), "actions": len(bpy.data.actions), "bone_collections": len(arm.collections_all),
    "widget_objects_custom_shapes": sum(1 for p in rig.pose.bones if p.custom_shape is not None),
}
ct = collections.Counter(c.type for p in rig.pose.bones for c in p.constraints)
res["constraints_by_type"] = dict(ct)
drv = []
for ad_owner, ad in (("object", rig.animation_data), ("data", arm.animation_data)):
    if ad:
        for fc in ad.drivers:
            d = fc.driver
            drv.append({"owner": ad_owner, "path": fc.data_path, "type": d.type, "expression": d.expression,
                        "is_simple_expression": d.is_simple_expression, "is_valid": d.is_valid,
                        "variables": [(v.name, v.type, v.targets[0].data_path) for v in d.variables]})
res["drivers"] = {"count": len(drv), "by_type": dict(collections.Counter(d["type"] for d in drv)),
                  "all_simple": all(d["is_simple_expression"] for d in drv if d["type"] == 'SCRIPTED'),
                  "all_valid": all(d["is_valid"] for d in drv), "list": drv}
res["python_in_file"] = {"text_blocks": len(bpy.data.texts), "actions": len(bpy.data.actions),
                         "scripted_drivers_not_simple": sum(1 for d in drv if d["type"] == 'SCRIPTED' and not d["is_simple_expression"]),
                         "mesh_has_animation_data": any(o.animation_data for o in bpy.data.objects if o.type == 'MESH'),
                         "armature_data_has_animation_data": bool(arm.animation_data)}
res["autoexec"] = {"autoexec_fail": bpy.app.autoexec_fail, "autoexec_fail_message": bpy.app.autoexec_fail_message,
                   "use_autoexec_pref": bpy.context.preferences.filepaths.use_scripts_auto_execute}
res["custom_properties"] = {
    "armature_object": props(rig), "armature_data": props(arm),
    "pose_bones": {p.name: props(p) for p in rig.pose.bones if p.keys()},
    "bones": {b.name: props(b) for b in arm.bones if b.keys()},
    "bone_collections": {c.name: props(c) for c in arm.collections_all if c.keys()},
}
# enum UI data of the parent property
if rig.pose.bones.get("ik_hand.L") and "parent" in rig.pose.bones["ik_hand.L"].keys():
    ui = rig.pose.bones["ik_hand.L"].id_properties_ui("parent").as_dict()
    res["parent_property_ui"] = json.loads(json.dumps(ui, default=str))
    res["ik_property_ui"] = json.loads(json.dumps(rig.pose.bones["ik_hand.L"].id_properties_ui("ik").as_dict(), default=str))
# rig description read back, references resolved by id
by_id = collections.defaultdict(list)
for b in arm.bones:
    if "bfa_rig_id" in b:
        by_id[int(b["bfa_rig_id"])].append(("bone", b.name))
for c in arm.collections_all:
    if "bfa_rig_id" in c:
        by_id[int(c["bfa_rig_id"])].append(("part", c.name))
errors = []
for i, owners in by_id.items():
    if len(owners) != 1:
        errors.append("id %d held by %s" % (i, owners))


def ref(i):
    o = by_id.get(int(i))
    return o[0][1] if o and len(o) == 1 else None


desc = {"armature": {k: v for k, v in props(arm).items() if k.startswith("bfa_rig_")}, "parts": {}, "bones": {}}
if "bfa_rig_body" in arm:
    desc["armature"]["body_resolved"] = ref(arm["bfa_rig_body"])
    if ref(arm["bfa_rig_body"]) is None:
        errors.append("body unresolved")
REFS = ("bfa_rig_pin", "bfa_rig_switch_bone", "bfa_rig_part", "bfa_rig_deform", "bfa_rig_follow_bone", "bfa_rig_ik_target",
        "bfa_rig_copies", "bfa_rig_mirror")
nrefs = 0
for c in arm.collections_all:
    if "bfa_rig_kind" in c:
        d = {k: v for k, v in props(c).items() if k.startswith("bfa_rig_")}
        for k in REFS:
            if k in d:
                nrefs += 1
                d[k + "_resolved"] = ref(d[k])
                if d[k + "_resolved"] is None:
                    errors.append("%s %s unresolved" % (c.name, k))
        d["bones_in_collection"] = [b.name for b in c.bones]
        desc["parts"][c.name] = d
for b in arm.bones:
    d = {k: v for k, v in props(b).items() if k.startswith("bfa_rig_")}
    if d:
        for k in REFS:
            if k in d:
                nrefs += 1
                d[k + "_resolved"] = ref(d[k])
                if d[k + "_resolved"] is None:
                    errors.append("%s %s unresolved" % (b.name, k))
        if "bfa_rig_part" in d:
            if ref(d["bfa_rig_part"]) is None or d["bfa_rig_part"] not in [p["bfa_rig_id"] for p in desc["parts"].values()]:
                errors.append("%s part is not a part collection" % b.name)
        if d.get("bfa_rig_id_name") != b.name:
            errors.append("%s id_name differs" % b.name)
        desc["bones"][b.name] = d
res["description"] = desc
res["description_check"] = {"ids": len(by_id), "references_checked": nrefs, "errors": errors, "ok": not errors,
                            "every_id_exactly_once": all(len(v) == 1 for v in by_id.values())}
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("T1", res["program"], "bones", res["counts"]["bones"], "deform", res["counts"]["deform_bones"], "constraints",
      res["counts"]["constraints"], "drivers", len(drv), "texts", len(bpy.data.texts), "actions", len(bpy.data.actions),
      "ids", len(by_id), "refs", nrefs, "desc_ok", not errors, "autoexec_fail", bpy.app.autoexec_fail)
