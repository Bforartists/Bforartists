# SPDX-License-Identifier: GPL-2.0-or-later
"""No add-on (also plain Blender): switching, linked, overridden, hiding by hand, keys.  run.sh - my/hide_use.py"""
import sys, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import bpy
F = os.path.join(R, "results", "rig_new.blend")
def up(rig): rig.update_tag(); bpy.context.view_layer.update()
def H(rig, n): return rig.pose.bones[n].hide
def show(rig, t): print("RES %-34s fk_hand.L hidden %s  ik_hand.L hidden %s  fk_hand.L.001 hidden %s" % (t, H(rig, "fk_hand.L"), H(rig, "ik_hand.L"), H(rig, "fk_hand.L.001")), flush=True)
def setik(rig, v): rig.pose.bones["ik_hand.L"]["ik"] = v; up(rig)
bpy.ops.wm.open_mainfile(filepath=F)
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
d = [f for f in rig.animation_data.drivers if f.data_path.endswith(".hide")]
print("RES", bpy.app.version_string, "hide drivers", len(d), "simple", all(f.driver.is_simple_expression for f in d), "valid", all(f.driver.is_valid for f in d), "expr", {f.driver.expression for f in d}, "autoexec", bpy.app.autoexec_fail)
up(rig); show(rig, "local ik 1"); setik(rig, 0.0); show(rig, "local ik 0"); setik(rig, .5); show(rig, "local ik .5"); setik(rig, 1.0)
# by hand
bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='POSE')
for p in rig.pose.bones: p.select = p.name in ("ik_hand.L",)
print("RES H on ik_hand.L", bpy.ops.pose.hide(unselected=False)); print("RES   right after", H(rig, "ik_hand.L")); up(rig); print("RES   after an update", H(rig, "ik_hand.L"))
print("RES Alt+H", bpy.ops.pose.reveal(select=False), "right after: fk_hand.L hidden", H(rig, "fk_hand.L")); up(rig); print("RES   after an update", H(rig, "fk_hand.L"))
for n in ("Arm.L", "IK", "FK"):
    c = rig.data.collections_all[n]; c.is_visible = False
b = rig.data.bones["ik_hand.L"]
print("RES hide collections Arm.L + IK + FK: visible collections left for ik_hand.L", [c.name for c in b.collections if c.is_visible_effectively])
for n in ("Arm.L", "IK", "FK"): rig.data.collections_all[n].is_visible = True
# keyed switch
pb = rig.pose.bones["ik_hand.L"]
for f, v in ((1, 1.0), (10, 0.0)): pb["ik"] = v; pb.keyframe_insert('["ik"]', frame=f)
for f in (1, 5, 10): bpy.context.scene.frame_set(f); show(rig, "keyed frame %d" % f)
bpy.ops.object.mode_set(mode='OBJECT')
# can a collection's visibility be driven instead?
try:
    fc = rig.data.driver_add('collections["FK"].is_visible'); print("RES collection is_visible driver", fc)
except Exception as ex: print("RES collection is_visible driver:", str(ex).strip()[:120])
# duplicate
bpy.ops.object.duplicate(); d2 = bpy.context.object; d2.pose.bones["ik_hand.L"]["ik"] = 0.0
if d2.animation_data and d2.animation_data.action: d2.animation_data.action = None
up(d2); show(d2, "duplicate ik 0"); print("RES duplicate drivers point at itself", {f.driver.variables[0].targets[0].id.name for f in d2.animation_data.drivers if f.data_path.endswith(".hide")})
# linked, overridden
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(F, link=True) as (a, b): b.collections = ["CH"]
col = b.collections[0]
e = bpy.data.objects.new("inst", None); e.instance_type = 'COLLECTION'; e.instance_collection = col; bpy.context.scene.collection.objects.link(e); bpy.context.view_layer.update()
lr = next(o for o in col.objects if o.type == 'ARMATURE'); show(lr, "linked instance")
ov = col.override_hierarchy_create(bpy.context.scene, bpy.context.view_layer, reference=e)
r = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library); up(r); show(r, "override ik 1")
r.pose.bones["ik_hand.L"]["ik"] = 0.0; up(r); show(r, "override ik 0")
r.override_library.is_system_override = False
r.pose.bones["fk_hand.L"].rotation_mode = 'XYZ'; r.pose.bones["fk_hand.L"].rotation_euler = (.3, 0, 0)
S = os.path.join(R, "results", "shot_%s.blend" % ("plain" if "bforartists" not in bpy.app.binary_path.lower() else "bfa"))
bpy.ops.wm.save_as_mainfile(filepath=S); bpy.ops.wm.open_mainfile(filepath=S)
r = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library); up(r)
show(r, "override saved, opened"); print("RES   ik", r.pose.bones["ik_hand.L"]["ik"], "fk rot", round(r.pose.bones["fk_hand.L"].rotation_euler[0], 3), "override properties", len(r.override_library.properties), [p.rna_path for p in r.override_library.properties if "hide" in p.rna_path][:4])
