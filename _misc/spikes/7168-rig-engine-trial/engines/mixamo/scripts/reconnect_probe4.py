import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
out = sys.argv[sys.argv.index("--")+1]
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
enable_addon(); rig = get_rig(); activate(rig); DEF = deform_names(rig)
act = make_action(rig, CFG, True)
base = record(rig, DEF)
R = {}
for press_at in (1, 11, 21):
    bpy.ops.wm.open_mainfile(filepath="<rigs>/mixamo__biped_light.blend"); enable_addon(); rig = get_rig(); activate(rig)
    act = make_action(rig, CFG, True)
    base = record(rig, DEF)
    bpy.context.scene.frame_set(press_at); bpy.context.view_layer.update()
    bpy.ops.mr.reconnect_rig('EXEC_DEFAULT')
    a = record(rig, DEF)
    R["pressed_at_frame_%d" % press_at] = diff(base, a)
# and with no action, pose zeroed
bpy.ops.wm.open_mainfile(filepath="<rigs>/mixamo__biped_light.blend"); enable_addon(); rig = get_rig(); activate(rig)
act = make_action(rig, CFG, True); base = record(rig, DEF)
rig.animation_data.action = None; zero_pose(rig); bpy.context.view_layer.update()
bpy.ops.mr.reconnect_rig('EXEC_DEFAULT')
rig.animation_data.action = act
R["pressed_at_zeroed_pose_no_action"] = diff(base, record(rig, DEF))
json.dump(R, open(out, "w"), indent=1); print("DONE")
