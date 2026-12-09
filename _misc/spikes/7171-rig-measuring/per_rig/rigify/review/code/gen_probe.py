"""Claim 3: collection visibility of the Rigify human.
(a) the saved spike file (opened, never saved)
(b) a fresh in-memory generation through the same operators the interface uses (Add > Armature > Human meta-rig, Generate Rig),
    before and after executing the generated rig's own UI script (the rig_ui text block), with and without a second generation.
Nothing is saved. Output: review/results/gen_probe.json"""
import bpy, json, addon_utils, sys
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rigify/review/results/gen_probe.json"
res = {}
def coll_state(rig):
    out = {}
    for c in rig.data.collections_all:
        out[c.name] = dict(is_visible=c.is_visible, n_bones=len(c.bones), ui_row=getattr(c, "rigify_ui_row", None))
    return out
def ctrl_counts(rig, names):
    out = {}
    for n in names:
        b = rig.data.bones.get(n)
        if not b: out[n] = None; continue
        out[n] = dict(collections=[c.name for c in b.collections], visible=any(c.is_visible for c in b.collections), hide=b.hide, shape=rig.pose.bones[n].custom_shape is not None)
    return out
NAMES = ["spine_fk", "spine_fk.001", "spine_fk.002", "spine_fk.003", "hips", "chest", "torso", "tweak_spine.001", "upper_arm_fk.L", "upper_arm_ik.L", "hand_ik.L", "thigh_fk.L", "forearm_tweak.L", "shoulder.L"]
# (a) the spike's file
bpy.ops.wm.open_mainfile(filepath="D:/bfa_spikes_work/7171-measure/rigs/rigify_human.blend", load_ui=False, use_scripts=False)
rig = bpy.data.objects["rig"]
res["file"] = dict(collections=coll_state(rig), controls=ctrl_counts(rig, NAMES), texts=[t.name for t in bpy.data.texts])
# (b) fresh generation
bpy.ops.wm.read_homefile(use_empty=True)
addon_utils.enable("rigify", default_set=True, persistent=False)
bpy.ops.object.armature_human_metarig_add()
meta = bpy.context.active_object
res["metarig_collections_visible"] = {c.name: c.is_visible for c in meta.data.collections_all}
bpy.ops.pose.rigify_generate()
rig = bpy.data.objects["rig"]
res["fresh_after_generate"] = dict(collections=coll_state(rig), controls=ctrl_counts(rig, NAMES), texts=[t.name for t in bpy.data.texts])
# run the rig's own UI script, as Blender does on load with auto-run, or as Generate does in the interface
txt = [t for t in bpy.data.texts if t.name.startswith("rig_ui")]
res["ui_script"] = txt[0].name if txt else None
if txt:
    try:
        exec(compile(txt[0].as_string(), txt[0].name, "exec"), {"__name__": "__main__"})
        res["ui_script_ran"] = True
    except Exception as e:
        res["ui_script_ran"] = repr(e)
res["fresh_after_ui_script"] = dict(collections=coll_state(rig), controls=ctrl_counts(rig, NAMES))
# regenerate once more (the generator keeps the user's visibility of an existing rig): toggle one collection first to show that behaviour
rig.data.collections_all["Torso (Tweak)"].is_visible = False
bpy.context.view_layer.objects.active = meta; meta.select_set(True)
bpy.ops.pose.rigify_generate()
rig = bpy.data.objects["rig"]
res["regenerate_after_user_hid_torso_tweak"] = {c.name: c.is_visible for c in rig.data.collections_all if c.name in ("Torso", "Torso (Tweak)", "ORG", "MCH", "DEF")}
json.dump(res, open(OUT, "w"), indent=1)
print("GEN PROBE DONE")
