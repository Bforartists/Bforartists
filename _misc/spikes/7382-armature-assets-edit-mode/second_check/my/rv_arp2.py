import bpy, json, os
H = os.path.dirname(os.path.abspath(__file__)); bpy.ops.wm.open_mainfile(filepath=os.path.join(H, "rigs", "arp_leg.blend")); r = bpy.data.objects[json.load(open(os.path.join(H, "rigs", "arp_leg.json")))["rig"]]
print("ARP2 has", [n in r.data.bones for n in ("c_ikfk_arm.l", "c_ikfk_leg.l")]); import collections
def jump():
    r.update_tag(); bpy.context.view_layer.update(); return round(max((p.head - r.data.bones[p.name].head_local).length for p in r.pose.bones if p.bone.use_deform) * 1000, 1)
print("ARP2 jump", jump(), collections.Counter((t.id == r, t.data_path[:60], (d.data_path.split('"')[1])[:20]) for d in r.animation_data.drivers for v in d.driver.variables for t in v.targets if "c_ikfk" in t.data_path).most_common(40))
r.data.pose_position = 'REST'; bpy.context.view_layer.update(); r.data.pose_position = 'POSE'; print("ARP2 after rest/pose", jump())
for d in r.animation_data.drivers: d.driver.expression = d.driver.expression
print("ARP2 drivers re-evaluated", jump(), "vals", [round(c.influence, 2) for p in r.pose.bones for c in p.constraints][:30])
