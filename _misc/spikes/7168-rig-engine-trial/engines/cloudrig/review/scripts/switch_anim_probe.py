"""Does a keyed IK/FK switch property reach the drivers on frame change? Fresh file, no add-on, scripts off."""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
R = C.find_rig(); P = R.pose.bones; sc = bpy.context.scene
mode = C.args()[0]
out = []


def infl():
    ev = R.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return round(ev.pose.bones["Thigh.L"].constraints["Copy Transforms IK"].influence, 3), round(ev.pose.bones["Properties"]["ik_left_leg"], 3), \
        [round(x, 3) for x in ev.pose.bones["DEF-Knee_1.L"].head]


P["FK-Thigh.L"].rotation_euler = (0.5, 0, 0)
P["FK-Thigh.L"].keyframe_insert("rotation_euler", frame=1)
if mode == "single_key":
    P["Properties"]["ik_left_leg"] = 0.0
    R.keyframe_insert('pose.bones["Properties"]["ik_left_leg"]', frame=1)
    for f in (2, 1):
        sc.frame_set(f); out.append((f, infl()))
    R.update_tag(); bpy.context.view_layer.update(); out.append(("update_tag", infl()))
    P["Properties"]["ik_left_leg"] = 0.0; R.update_tag(); bpy.context.view_layer.update(); out.append(("rewrite", infl()))
    sc.frame_set(5); out.append((5, infl()))
    fc = [d for d in R.animation_data.drivers if 'Thigh.L"].constraints["Copy Transforms IK"].influence' in d.data_path][0]
    out.append(("driver_valid", fc.driver.is_valid, [(v.name, v.type, v.targets[0].data_path, v.targets[0].id.name if v.targets[0].id else None) for v in fc.driver.variables]))
    print(mode, out); C.dump({"mode": mode, "frames": out}, C.args()[1]); raise SystemExit
if mode == "update_first":
    bpy.context.view_layer.update()
for f, v in ((1, 1.0), (21, 0.0)):
    P["Properties"]["ik_left_leg"] = v
    R.keyframe_insert('pose.bones["Properties"]["ik_left_leg"]', frame=f)
for f in (1, 21, 11, 1, 21, 21):
    sc.frame_set(f)
    out.append((f, infl()))
print(mode, out)
C.dump({"mode": mode, "frames": out}, C.args()[1])
