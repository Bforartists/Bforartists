"""Review R1: open the file with auto-run off and read everything back (both programs).
  <program> -b -Y --factory-startup <file> --python r1_open_check.py -- <out.json>
Written for the review, independent of the builder's t1.
"""
import bpy, sys, json
import rna_prop_ui

OUT = sys.argv[sys.argv.index("--") + 1]
res = {"program": bpy.app.version_string, "file": bpy.path.basename(bpy.data.filepath)}
res["autoexec_fail"] = bpy.app.autoexec_fail
res["autoexec_fail_message"] = bpy.app.autoexec_fail_message
res["pref_auto_run"] = bpy.context.preferences.filepaths.use_scripts_auto_execute
res["texts"] = len(bpy.data.texts)
res["actions"] = len(bpy.data.actions)
res["objects"] = sorted(o.name for o in bpy.data.objects)
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
res["custom_shapes"] = sum(1 for p in rig.pose.bones if p.custom_shape)
bpy.context.view_layer.update()

drv = []
for ob in bpy.data.objects:
    for ad in (ob.animation_data, getattr(ob.data, "animation_data", None)):
        if not ad:
            continue
        for fc in ad.drivers:
            d = fc.driver
            vars_ok = all(t.id is not None for v in d.variables for t in v.targets[:1])
            try:
                ob.path_resolve(fc.data_path)
                path_ok = True
            except Exception:
                path_ok = False
            drv.append({"owner": ob.name, "path": fc.data_path, "type": d.type, "expression": d.expression,
                        "is_valid": d.is_valid, "is_simple_expression": d.is_simple_expression,
                        "variables": [(v.name, v.type, v.targets[0].data_path, v.is_name_valid) for v in d.variables],
                        "vars_have_target": vars_ok, "path_resolves": path_ok})
res["drivers"] = drv
res["drivers_all_valid"] = all(x["is_valid"] and x["path_resolves"] for x in drv)
res["scripted_all_simple"] = all(x["is_simple_expression"] for x in drv if x["type"] == 'SCRIPTED')

# the enum custom property as the UI sees it
pb = rig.pose.bones["ik_hand.L"]
res["parent_ui"] = {k: (list(map(list, v)) if k == "items" else v) for k, v in pb.id_properties_ui("parent").as_dict().items()}
res["ik_ui"] = pb.id_properties_ui("ik").as_dict()
res["parent_rna_value"] = pb.path_resolve('["parent"]')       # an identifier string means RNA treats it as an enum
res["ik_rna_value"] = pb.path_resolve('["ik"]')


class Rec:
    """records what a layout is asked to draw (no window)"""
    calls = []

    def __getattr__(self, k):
        return None

    def __setattr__(self, k, v):
        pass

    def row(self, **kw): return Rec()
    def column(self, **kw): return Rec()
    def split(self, **kw): return Rec()
    def separator(self, **kw): pass
    def label(self, **kw): Rec.calls.append(["label", kw.get("text"), kw.get("icon")])
    def prop(self, data, path, **kw): Rec.calls.append(["prop", path, kw.get("text"), kw.get("icon")])
    def template_ID(self, *a, **kw): Rec.calls.append(["template_ID"])

    def operator(self, idname, **kw):
        Rec.calls.append(["operator", idname, kw.get("text"), kw.get("icon")])
        return Rec()


Rec.property_split_factor = 0.4


class Ctx:
    """stand-in context for the Custom Properties panel code (headless has no Properties editor)"""
    def __init__(self, member, item):
        self.space_data = object()          # not a Properties editor: no pin
        self._m, self._i = member, item
        self.preferences = bpy.context.preferences

    def path_resolve(self, member):
        assert member == self._m
        return self._i
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
rig.data.bones.active = rig.data.bones["ik_hand.L"]
if True:
    try:
        rna_prop_ui.draw(Rec(), Ctx("active_pose_bone", pb), "active_pose_bone", bpy.types.PoseBone)
        res["custom_props_panel_pose_mode"] = Rec.calls[:]
    except Exception as e:
        res["custom_props_panel_pose_mode"] = "error: %r" % e
Rec.calls.clear()
bpy.ops.object.mode_set(mode='OBJECT')
if True:
    try:
        rna_prop_ui.draw(Rec(), Ctx("active_bone", rig.data.bones["ik_hand.L"]), "active_bone", bpy.types.Bone)
        res["custom_props_panel_object_mode_bone"] = [c for c in Rec.calls if c[0] in ("label", "prop")]
    except Exception as e:
        res["custom_props_panel_object_mode_bone"] = "error: %r" % e

# description, read by id (independent count)
ids = {}
def add(owner, i):
    ids.setdefault(int(i), []).append(owner)
for b in rig.data.bones:
    if "bfa_rig_id" in b:
        add("bone:" + b.name, b["bfa_rig_id"])
for c in rig.data.collections_all:
    if "bfa_rig_id" in c:
        add("coll:" + c.name, c["bfa_rig_id"])
refs, bad = 0, []
REF = ("bfa_rig_body", "bfa_rig_pin", "bfa_rig_switch_bone", "bfa_rig_part", "bfa_rig_deform", "bfa_rig_ik_target", "bfa_rig_follow_bone")
for owner in [rig.data] + list(rig.data.collections_all) + list(rig.data.bones):
    for k in REF:
        if k in owner:
            refs += 1
            if len(ids.get(int(owner[k]), [])) != 1:
                bad.append((getattr(owner, "name", "data"), k))
res["description"] = {"ids": len(ids), "bone_ids": sum(1 for v in ids.values() if v[0].startswith("bone:")),
                      "part_ids": sum(1 for v in ids.values() if v[0].startswith("coll:")),
                      "duplicates": [v for v in ids.values() if len(v) > 1], "refs": refs, "unresolved": bad}
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("R1", res["program"], "autoexec_fail", res["autoexec_fail"], "texts", res["texts"], "actions", res["actions"],
      "drivers", len(drv), "valid", res["drivers_all_valid"], "simple", res["scripted_all_simple"],
      "parent_rna", res["parent_rna_value"], "ids", res["description"]["ids"], "refs", refs, "bad", bad)
