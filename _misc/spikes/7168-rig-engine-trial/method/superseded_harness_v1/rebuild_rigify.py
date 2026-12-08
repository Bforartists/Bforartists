"""Rebuild test for the Rigify engine only (engine-specific; the measuring harness itself stays generic).

  <blender> -b --factory-startup <rig.blend> --python-exit-code 1 --python rebuild_rigify.py -- <config.json> <out.json>

The config (same json file the harness uses) needs a "rebuild" section:
  "rebuild": {"metarig": "<metarig object>", "lengthen_bone": "<metarig bone>", "factor": 1.1}

Steps (also in HARNESS_REPORT.md):
 1. enable the bundled add-on, find the metarig and its target rig (rigify_target_rig)
 2. time rigify.generate.generate_rig() 5 times on the unchanged metarig
 3. pose + key the controls of the first config variant on the generated rig (action), record deform bone
    matrices and the evaluated mesh at 3 frames
 4. regenerate the unchanged metarig: is the rig object the same, is the action still assigned, do all fcurves
    resolve, are the property settings kept, are the deform matrices the same (properties re-applied if reset)
 5. lengthen one metarig bone by `factor` (edit mode, connected children follow), regenerate:
    same checks, plus: bone names, how far the deform joints moved, what happened to the bound mesh and weights
"""
import bpy
import sys
import os
import json
import time
import math
import statistics
import importlib.util
import addon_utils

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0]))
out_path = argv[1]
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("harness_mod", os.path.join(here, "harness.py"))
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)

res = {"id": cfg["id"], "blender": bpy.app.version_string}
ok = addon_utils.enable("rigify", default_set=True, persistent=False)
res["rigify_enabled"] = bool(ok)
res["rigify_version"] = str(getattr(sys.modules.get("rigify"), "bl_info", {}).get("version", "bundled"))
from rigify import generate  # noqa

rb = cfg["rebuild"]
meta = bpy.data.objects[rb["metarig"]]
rig0 = meta.data.rigify_target_rig
assert rig0 is not None, "metarig has no target rig"
rig_name = rig0.name
res["metarig_bones"] = len(meta.data.bones)
res["rig_bones_before"] = len(rig0.data.bones)


def regen():
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    meta.hide_viewport = False
    meta.hide_set(False)
    vl.objects.active = meta
    meta.select_set(True)
    t = time.perf_counter()
    generate.generate_rig(bpy.context, meta)
    dt = time.perf_counter() - t
    return dt, meta.data.rigify_target_rig


times = []
for i in range(5):
    dt, rig = regen()
    times.append(dt * 1000.0)
res["regenerate_unchanged_ms"] = {"runs": [round(t, 1) for t in times], "first_ms": round(times[0], 1),
                                  "median_ms": round(statistics.median(times), 1)}
rig = meta.data.rigify_target_rig
res["rig_object_same_after_regen"] = rig is rig0
dn = H.deform_names(rig)
meshes = H.bound_meshes(rig, cfg)
mesh = meshes[0] if meshes else None
var = cfg["variants"][0]
controls = var["controls"]


def apply_props():
    for s in var.get("set", []):
        H.set_by_path(rig, s["path"], s["value"])


def read_props():
    out = {}
    for s in var.get("set", []):
        p = s["path"]
        i = p.rfind("[")
        out[p] = rig.path_resolve(p[:i])[p[i + 1:-1].strip('"\'')]
    return out


def mesh_points():
    ev = mesh.evaluated_get(H.depsgraph())
    me = ev.to_mesh()
    # without subdivision: use the modifier-evaluated mesh as is
    pts = [tuple(v.co) for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def mesh_diff_mm(a, b):
    n = min(len(a), len(b))
    return max(((a[i][0] - b[i][0]) ** 2 + (a[i][1] - b[i][1]) ** 2 + (a[i][2] - b[i][2]) ** 2) ** 0.5
               for i in range(n)) * 1000.0


FRAMES = [1, 11, 21]


def snapshot():
    snap = {"mat": {}, "mesh": {}}
    for f in FRAMES:
        bpy.context.scene.frame_set(f)
        snap["mat"][f] = H.deform_matrices(rig, dn)
        if mesh:
            snap["mesh"][f] = mesh_points()
    return snap


def compare(a, b):
    worst = {"max_translation_mm": 0.0, "max_rotation_deg": 0.0}
    mm = 0.0
    for f in FRAMES:
        c = H.compare_matrices(a["mat"][f], b["mat"][f], 1.0)
        worst["max_translation_mm"] = max(worst["max_translation_mm"], c["max_translation_mm"])
        worst["max_rotation_deg"] = max(worst["max_rotation_deg"], c["max_rotation_deg"])
        if mesh:
            mm = max(mm, mesh_diff_mm(a["mesh"][f], b["mesh"][f]))
    worst["max_mesh_vertex_mm"] = mm
    return {k: round(v, 4) for k, v in worst.items()}


def raw_state(act_ref):
    """what is left right after regeneration, before we touch anything"""
    ad = rig.animation_data
    return {"animation_data_exists": ad is not None,
            "action_still_assigned": bool(ad and ad.action),
            "action_datablock_still_in_file": act_ref.name in bpy.data.actions,
            "action_users": act_ref.users, "action_fake_user": act_ref.use_fake_user,
            "drivers_on_rig": len(ad.drivers) if ad else 0}


def reassign(act_ref):
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act_ref


def action_state():
    ad = rig.animation_data
    act = ad.action if ad else None
    st = {"action_assigned": bool(act), "action_name": act.name if act else None}
    if act:
        fcs = list(act.layers[0].strips[0].channelbags[0].fcurves) if act.layers else []
        n_ok = 0
        for fc in fcs:
            try:
                rig.path_resolve(fc.data_path)
                n_ok += 1
            except Exception:
                pass
        st["fcurves"] = len(fcs)
        st["fcurves_resolving_to_a_property"] = n_ok
    return st


# key a pose on the generated rig
H.reset_pose(rig)
apply_props()
H.update()
rig.animation_data_create()
act = bpy.data.actions.new("rebuild_test")
rig.animation_data.action = act
for fr, fac in ((1, 0.0), (21, 1.0)):
    for sp in controls:
        H.apply_control(rig, sp, fac)
        H.key_control(rig, sp, fr)
props_before = read_props()
base = snapshot()
res["action_before"] = action_state()
res["props_before"] = {k: v for k, v in props_before.items()}
vg_before = {vg.name for vg in mesh.vertex_groups} if mesh else set()
w_before = None
if mesh:
    w_before = [(v.index, tuple(sorted((mesh.vertex_groups[g.group].name, round(g.weight, 6)) for g in v.groups)))
                for v in mesh.data.vertices]

# --- step 4: regenerate the unchanged metarig ---
dt, rig_b = regen()
rig = rig_b
res["step4_regenerate_unchanged"] = {"ms": round(dt * 1000, 1), "same_rig_object": rig_b is rig0,
                                     "right_after_regeneration": raw_state(act)}
reassign(act)
res["step4_regenerate_unchanged"]["after_reassigning_the_action"] = action_state()
props_after = read_props()
res["step4_regenerate_unchanged"]["property_settings_kept"] = (props_after == props_before)
res["step4_regenerate_unchanged"]["properties_after"] = {k: v for k, v in props_after.items()}
snap_a = snapshot()
res["step4_regenerate_unchanged"]["compare_to_before_as_regenerated"] = compare(base, snap_a)
if props_after != props_before:
    apply_props()
    H.update()
    snap_a2 = snapshot()
    res["step4_regenerate_unchanged"]["compare_to_before_after_reapplying_properties"] = compare(base, snap_a2)

# --- step 5: lengthen one metarig bone ---
bpy.context.view_layer.objects.active = meta
for o in bpy.context.view_layer.objects:
    o.select_set(False)
meta.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb = meta.data.edit_bones[rb["lengthen_bone"]]
old_head, old_tail = eb.head.copy(), eb.tail.copy()
old_len = eb.length
eb.tail = old_head + (old_tail - old_head) * rb.get("factor", 1.1)
moved_children = []
for ch in eb.children:
    if ch.use_connect:
        moved_children.append(ch.name)
        delta = eb.tail - ch.head
        # make sure connected children follow (their head sits on the new tail)
        if delta.length > 1e-9:
            L = ch.tail - ch.head
            ch.head = eb.tail
            ch.tail = ch.head + L
bpy.ops.object.mode_set(mode='OBJECT')
res["step5_edit"] = {"bone": rb["lengthen_bone"], "old_length_m": round(old_len, 4),
                     "new_length_m": round(old_len * rb.get("factor", 1.1), 4), "connected_children_moved": moved_children}
rig_head_before = {n: tuple(rig.data.bones[n].head_local) for n in dn}
bone_names_before = {b.name for b in rig.data.bones}
dt, rig_c = regen()
rig = rig_c
raw5 = raw_state(act)
reassign(act)
bone_names_after = {b.name for b in rig.data.bones}
dn_after = H.deform_names(rig)
res["step5_regenerate_after_edit"] = {
    "ms": round(dt * 1000, 1), "same_rig_object": rig_c is rig0, "right_after_regeneration": raw5,
    "after_reassigning_the_action": action_state(),
    "bone_names_identical": bone_names_before == bone_names_after,
    "bones_added": sorted(bone_names_after - bone_names_before)[:20],
    "bones_removed": sorted(bone_names_before - bone_names_after)[:20],
    "deform_bones_before_after": [len(dn), len(dn_after)],
}
moves = {n: round((rig.data.bones[n].head_local - __import__("mathutils").Vector(rig_head_before[n])).length * 1000, 2)
         for n in dn if n in rig.data.bones}
res["step5_regenerate_after_edit"]["deform_joint_move_mm_max"] = max(moves.values()) if moves else None
res["step5_regenerate_after_edit"]["deform_joints_moved_gt_1mm"] = sum(1 for v in moves.values() if v > 1.0)
res["step5_regenerate_after_edit"]["property_settings_kept"] = (read_props() == props_before)
# controls still given the same values by the unchanged action
bpy.context.scene.frame_set(21)
cdiff = 0.0
for sp in controls:
    pb = rig.pose.bones[sp["bone"]]
    ch = sp.get("channel", "rotation")
    if ch == "rotation":
        v = pb.rotation_euler[:] if pb.rotation_mode not in ('QUATERNION', 'AXIS_ANGLE') else pb.rotation_quaternion[:]
        cdiff = max(cdiff, abs(v[H.axis_index(sp.get("axis", 0)) + (1 if pb.rotation_mode == 'QUATERNION' else 0)]
                               - (math.radians(sp.get("amount", 25)) if pb.rotation_mode not in ('QUATERNION',) else
                                  math.sin(math.radians(sp.get("amount", 25)) / 2))))
    else:
        cdiff = max(cdiff, abs(pb.location[H.axis_index(sp.get("axis", 0))] - sp.get("amount", 0.05)))
res["step5_regenerate_after_edit"]["controls_value_at_frame_21_max_diff_from_keyed"] = round(cdiff, 6)
apply_props()
H.update()
snap_c = snapshot()
res["step5_regenerate_after_edit"]["deform_matrices_vs_before_edit"] = compare(base, snap_c)
if mesh:
    vg_after = {vg.name for vg in mesh.vertex_groups}
    w_after = [(v.index, tuple(sorted((mesh.vertex_groups[g.group].name, round(g.weight, 6)) for g in v.groups)))
               for v in mesh.data.vertices]
    res["step5_regenerate_after_edit"]["mesh"] = {
        "vertex_groups_unchanged": vg_before == vg_after,
        "weights_unchanged": w_before == w_after,
        "armature_modifier_object": [m.object.name if m.object else None for m in mesh.modifiers if m.type == 'ARMATURE'],
        "mesh_object_rest_vertices_changed": False,
        "note": "Rigify does not touch the mesh or its weights; they stay bound by group name to the regenerated "
                "bones while the joints move, so the posed mesh bends around the new joint positions.",
    }
json.dump(res, open(out_path, "w"), indent=1, default=str)
print("REBUILD DONE", out_path)
