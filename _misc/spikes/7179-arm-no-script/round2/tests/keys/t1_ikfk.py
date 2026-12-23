# Test 1-3 (#7179): IK/FK switch inside an animation: unanimated switch, pre-animated switch, existing keys on F, merge.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OPS = (sys.argv[sys.argv.index("--") + 1:] + ["bfa_rig_ops"])[0]
load_ops(OPS)
R = {}


def scenario(prop_keys=None, keys_on_F=False, F1=20, F2=32, save=None):
    fresh()
    fk_animation(('BEZIER', 'LINEAR', 'SINE', 'BEZIER'))
    for f, v, interp in (prop_keys or []):
        key("ik_hand.L", '["ik"]', v, f, interp)
    if keys_on_F:
        for bone in FK:
            frame(F1)
            key(bone, "rotation_euler", tuple(pb(bone).rotation_euler), F1)
        ik_key(F1, (0, 0, 0), (0, 0, 0))
        key("ik_hand.L", '["ik"]', 0.0, F1 - 1, 'CONSTANT')
    frame(1)
    original = measure()
    out = {}
    out["1_to_IK"], _, _ = switched("switch_ikfk", F1, mode='IK')
    # the animator goes on in IK
    ik_key(26, (0.05, -0.08, 0.10), (0.3, 0.0, 0.2))
    ik_key(32, (-0.04, 0.02, 0.06), (-0.2, 0.3, 0.0), 'LINEAR')
    with_ik = measure()
    out["2_after_IK_keys_vs_original_upto_F"] = diff(original, with_ik, lambda x: x <= F1 - 1)
    out["3_to_FK"], a, b = switched("switch_ikfk", F2, mode='FK')
    out["4_end_vs_original_before_F1-1"] = diff(original, b, lambda x: x < F1 - 1 or x == F1 - 1)
    out["5_end_vs_original_from_40"] = diff(original, b, lambda x: x >= 40)
    out["prop_values"] = [next(fc for fc in curves() if fc.data_path.endswith('["ik"]')).evaluate(x) if any(
        fc.data_path.endswith('["ik"]') for fc in curves()) else None for x in (F1 - 1, F1, F2 - 1, F2, 40)]
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(K, "blend", save), copy=True, compress=True)
    return out


R["A_switch_not_animated"] = scenario(save="ikfk_anim.blend" if OPS == "bfa_rig_ops" else None)
if OPS == "bfa_rig_ops":
    R["B_switch_pre_animated_constant"] = scenario(prop_keys=[(1, 0.0, 'CONSTANT')])
    R["C_switch_pre_animated_bezier"] = scenario(prop_keys=[(1, 0.0, 'BEZIER'), (14, 0.0, 'BEZIER')])
    R["D_keys_already_on_F-1_and_F"] = scenario(keys_on_F=True)

    # E: a switch to IK already exists later (property keyed), switch earlier
    fresh(); fk_animation()
    key("ik_hand.L", '["ik"]', 0.0, 1, 'CONSTANT'); key("ik_hand.L", '["ik"]', 1.0, 36, 'CONSTANT')
    ik_key(36, (0.03, -0.05, 0.08), (0.1, 0.2, 0.0)); frame(1)
    out, a, b = switched("switch_ikfk", 20, mode='IK')
    R["E_user_keys_later_at_36"] = out

    # F: merge. Switch at 30 by the operator, then decide to switch at 20 already
    fresh(); fk_animation()
    first, _, after30 = switched("switch_ikfk", 30, mode='IK')
    out, a, b = switched("switch_ikfk", 20, mode='IK')
    fc = next(c for c in curves() if c.data_path.endswith('["ik"]'))
    out["prop_19_to_45"] = sorted({(x >= 20, fc.evaluate(x)) for x in [19 + i / 4 for i in range(105)]})
    out["from_30_vs_first_switch"] = diff(after30, b, lambda x: x >= 30)
    out["prop_keys"] = [(k.co.x, k.co.y, k.type) for k in fc.keyframe_points]
    R["F_merge_with_later_switch"] = out

    # G: switching back and forth at neighbouring frames
    fresh(); fk_animation()
    for F, m in ((20, 'IK'), (21, 'FK'), (22, 'IK')):
        R.setdefault("G_neighbouring_frames", []).append(switched("switch_ikfk", F, mode=m)[0])
    # H: switch on the first frame
    fresh(); fk_animation()
    R["H_first_frame"] = switched("switch_ikfk", 1, mode='IK')[0]
    # I: quaternion FK and IK controls
    fresh(); fk_animation()
    for bone in FK + ["ik_hand.L"]:
        pb(bone).rotation_mode = 'QUATERNION'
    for f, ang in ((1, 0.2), (14, 1.2), (28, -0.7), (40, 0.5)):
        for bone in FK:
            key(bone, "rotation_quaternion", Quaternion((1, 0.3, 0.2), ang), f)
    out = {"1_to_IK": switched("switch_ikfk", 20, mode='IK')[0]}
    ik_key_q = measure()
    out["2_to_FK"] = switched("switch_ikfk", 32, mode='FK')[0]
    R["I_quaternion"] = out
save_json("t1_ikfk_" + OPS, R)
