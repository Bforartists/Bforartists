import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
key = rigload.args()[0]; rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
p = rig.pose.bones["MCH-torso.parent"]
for c in p.constraints:
    print(key, "CON", c.name, c.type, [(t.target.name if t.target else None, t.subtarget, t.weight) for t in c.targets])
ad = rig.animation_data
for fc in ad.drivers:
    if "MCH-torso.parent" in fc.data_path:
        print(key, "DRV", fc.data_path, fc.driver.type, fc.driver.expression, [(v.name, [(t.data_path) for t in v.targets]) for v in fc.driver.variables])
ui = rig.pose.bones["torso"].id_properties_ui("torso_parent").as_dict(); print(key, "UI", ui, rig.pose.bones["torso"]["torso_parent"])
ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
print(key,"evaluated weights",[ (t.subtarget, t.weight) for t in ev.pose.bones["MCH-torso.parent"].constraints[0].targets])
