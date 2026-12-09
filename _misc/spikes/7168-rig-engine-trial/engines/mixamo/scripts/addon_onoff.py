import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
mode, out = sys.argv[sys.argv.index("--")+1:][:2]
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
if mode == "on": enable_addon()
rig = get_rig(); activate(rig); DEF = deform_names(rig)
R = {"mode": mode, "addon_registered": hasattr(bpy.types.Scene, "mix_source_armature"), "mr_ops": hasattr(bpy.ops, "mr") and len(dir(bpy.ops.mr)), "handlers": [len(bpy.app.handlers.depsgraph_update_post), len(bpy.app.handlers.frame_change_post), len(bpy.app.handlers.load_post)]}
states = {}
def posed(ik_sw, ctrl_variants, factor=1.0):
    zero_pose(rig)
    for n in SWITCH_BONES: rig.pose.bones[n]["ik_fk_switch"] = ik_sw.get(n, 0.0)
    for vi in ctrl_variants:
        for s in CFG["variants"][vi]["controls"]: apply_control(rig, s, factor)
    rig.update_tag(); bpy.context.view_layer.update(); bpy.context.view_layer.update()
    return {n: [list(r) for r in (rig.matrix_world @ rig.pose.bones[n].matrix)] for n in DEF}
S = {n: 1.0 for n in SWITCH_BONES}
states["rest"] = posed({}, [])
states["ik_full"] = posed({}, [0])
states["fk_full"] = posed(S, [1])
states["mixed_arms_fk_legs_ik"] = posed({"Ctrl_Hand_IK_Left": 1.0, "Ctrl_Hand_IK_Right": 1.0}, [0, 1])
states["half_switch"] = posed({n: 0.5 for n in SWITCH_BONES}, [0, 1], 0.7)
R["states"] = states
# a keyed pose too
act = make_action(rig, CFG, True); R["keyed"] = record(rig, DEF)
json.dump(R, open(out, "w")); print("DONE")
