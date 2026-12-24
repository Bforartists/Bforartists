# SPDX-License-Identifier: GPL-2.0-or-later
"""Does the IK switch of an overridden rig survive a save? both add-ons"""
import sys, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import bpy
for t in ("old", "new"):
  for sysov in (True, False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(os.path.join(R, "results", "rig_%s.blend" % t), link=True) as (a, b): b.collections = ["CH"]
    e = bpy.data.objects.new("inst", None); e.instance_type = 'COLLECTION'; e.instance_collection = b.collections[0]; bpy.context.scene.collection.objects.link(e); bpy.context.view_layer.update()
    b.collections[0].override_hierarchy_create(bpy.context.scene, bpy.context.view_layer, reference=e)
    r = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library); r.override_library.is_system_override = sysov
    pb = r.pose.bones["ik_hand.L"]; pb["ik"] = 0.0
    S = os.path.join(R, "results", "ov.blend"); bpy.ops.wm.save_as_mainfile(filepath=S); bpy.ops.wm.open_mainfile(filepath=S)
    r = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library)
    print("RES", t, "system override", sysov, "ik after reopen", r.pose.bones["ik_hand.L"]["ik"], "overridable flag", r.pose.bones["ik_hand.L"].is_property_overridable_library('["ik"]'))
