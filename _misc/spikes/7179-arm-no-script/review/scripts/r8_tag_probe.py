"""Review R8: does a custom property written from Python reach the drivers without an update tag? (both programs)
  <program> -b -Y --factory-startup <arm_noscript.blend> --python r8_tag_probe.py -- <out.json>
"""
import bpy, sys, json
OUT = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
pb = rig.pose.bones
pb["ik_hand.L"].location = (-0.1, 0.05, 0.2)
rig.update_tag(); bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
infl = lambda: rig.evaluated_get(dg).pose.bones["DEF-forearm.L"].constraints["IKFK"].influence
w = lambda: [t.weight for t in rig.evaluated_get(dg).pose.bones["ik_hand.L"].constraints["parent_switch"].targets]
r = {"start": [infl(), w()]}
pb["ik_hand.L"]["ik"] = 0.0
pb["ik_hand.L"]["parent"] = 2
bpy.context.view_layer.update()
r["after_write_no_tag"] = [infl(), w()]
rig.update_tag(); bpy.context.view_layer.update()
r["after_tag"] = [infl(), w()]
bpy.context.scene.frame_set(2)
pb["ik_hand.L"]["ik"] = 1.0
bpy.context.scene.frame_set(3)
r["write_then_frame_change_no_tag"] = [infl(), w()]
json.dump(r, open(OUT, "w"))
print("R8", bpy.app.version_string, r)
