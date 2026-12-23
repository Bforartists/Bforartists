# Test 4 (#7179): World / Chest / Hips switch keeping the pose inside an animation, with later keys, later switches, merge.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OPS = args[0] if args else "bfa_rig_ops"
O = load_ops(OPS)
NEW = OPS == "bfa_rig_ops"
R = {}


def anim(mode=None):
    """IK arm: hand and pole keyed at 1, 14, 28, 40 while the torso moves"""
    fresh()
    fk_animation()
    pb("ik_hand.L")["ik"] = 1.0
    if mode:
        pb("ik_hand.L").rotation_mode = mode
    rig().update_tag()
    base = {}
    frame(1)
    l0 = list(pb("ik_hand.L").location)
    for f, d, rot, interp in ((1, (0, 0, 0), (0, 0, 0), 'BEZIER'), (14, (0.05, -0.15, 0.2), (0.4, 0.2, 0.0), 'LINEAR'),
                             (28, (-0.1, -0.05, 0.3), (-0.3, 0.5, 0.2), 'BEZIER'), (40, (0.0, -0.2, 0.1), (0.2, -0.2, 0.4), 'BEZIER')):
        key("ik_hand.L", "location", [a + b_ for a, b_ in zip(l0, d)], f, interp)
        if mode == 'QUATERNION':
            key("ik_hand.L", "rotation_quaternion", Euler(rot).to_quaternion(), f, interp)
        else:
            key("ik_hand.L", "rotation_euler", rot, f, interp)
    frame(1)


def world_at(bone, frames):
    out = {}
    for f in frames:
        frame(f)
        p = pb(bone)
        out[f] = (rig().matrix_world @ p.matrix).copy()
    return out


def hand_error(a, b):
    worst = [0.0, 0.0]
    for f in a:
        e = O.err(a[f], b[f])
        worst = [max(worst[0], e[0]), max(worst[1], e[1])]
    return [round(v, 4) for v in worst]


def one(mode=None, save=None, **kw):
    anim(mode)
    orig = world_at("ik_hand.L", (28, 40))
    omeas = measure()
    out = {"1_to_CHEST_at_20": switched("switch_parent", 20, space='CHEST', **kw)[0]}
    out["1_hand_on_later_keys_28_40_mm_deg"] = hand_error(orig, world_at("ik_hand.L", (28, 40)))
    out["2_to_HIPS_at_32"] = switched("switch_parent", 32, space='HIPS', **kw)[0]
    out["2_hand_on_later_key_40_mm_deg"] = hand_error({40: orig[40]}, world_at("ik_hand.L", (40,)))
    out["3_to_WORLD_at_37"] = switched("switch_parent", 37, space='WORLD', **kw)[0]
    out["3_hand_on_later_key_40_mm_deg"] = hand_error({40: orig[40]}, world_at("ik_hand.L", (40,)))
    out["4_end_vs_original_before_19"] = diff(omeas, measure(), lambda x: x < 20 - 1 or x == 19)
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(K, "blend", save), copy=True, compress=True)
    return out


if not NEW:
    R["A_three_switches_old_operator"] = one()
    save_json("t2_parent_" + OPS, R)
    sys.exit(0)

R["A_three_switches"] = one(save="parent_anim.blend")
R["B_quaternion_hand"] = one('QUATERNION')
R["C_no_convert_later_keys"] = one(convert_later=False)

# D: a user's own parent key later (Hips at 35): switch to Chest at 20, everything from 35 stays
anim()
key("ik_hand.L", '["parent"]', 0, 1, 'CONSTANT'); key("ik_hand.L", '["parent"]', 2, 35, 'CONSTANT'); frame(1)
out = switched("switch_parent", 20, space='CHEST')[0]
fc = next(c for c in curves() if c.data_path.endswith('["parent"]'))
out["prop_values_1_19_20_34_35"] = [fc.evaluate(x) for x in (1, 19, 20, 34, 35)]
R["D_user_switch_later_at_35"] = out

# E: merge. switch to Chest at 30, then decide to do it at 20 already
anim()
switched("switch_parent", 30, space='CHEST')
after30 = measure()
world30 = world_at("ik_hand.L", (30, 40))
out, a, b = switched("switch_parent", 20, space='CHEST')
fc = next(c for c in curves() if c.data_path.endswith('["parent"]'))
out["prop_values_19_to_45"] = sorted({(x >= 20, fc.evaluate(x)) for x in [19 + i / 4 for i in range(105)]})
out["hand_at_30_40_vs_first_switch"] = hand_error(world30, world_at("ik_hand.L", (30, 40)))
out["from_30_vs_first_switch"] = diff(after30, b, lambda x: x >= 30)
R["E_merge"] = out

# F: parent switch while in FK mode (hand control invisible to the deform bones), and at a key frame
anim(); pb("ik_hand.L")["ik"] = 0.0; rig().update_tag()
R["F_in_FK_mode"] = switched("switch_parent", 20, space='CHEST')[0]
anim()
R["G_on_an_existing_key_frame_14"] = switched("switch_parent", 14, space='HIPS')[0]
# H: parent then IK/FK on the same frame
anim()
switched("switch_parent", 20, space='CHEST')
R["H_then_to_FK_same_frame"] = switched("switch_ikfk", 20, mode='FK')[0]
save_json("t2_parent_" + OPS, R)
