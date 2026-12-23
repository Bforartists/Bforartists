# Test 5-6 (#7179): Auto Key off, the keying option, half blend, refusals, other slots and NLA, undo.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

O = load_ops()
R = {}


def now():
    """what is on screen right now, without changing frame"""
    r = rig()
    bpy.context.view_layer.update()
    return {p.name: (r.matrix_world @ p.matrix).copy() for p in r.pose.bones if p.bone.use_deform}


def moved(a, b):
    w = [0.0, 0.0]
    for k in a:
        e = O.err(a[k], b[k])
        w = [max(w[0], e[0]), max(w[1], e[1])]
    return [round(v, 4) for v in w]


def state():
    r = rig()
    p = r.pose.bones
    return (dump_curves(), float(p["ik_hand.L"]["ik"]), int(p["ik_hand.L"]["parent"]),
            [[round(v, 5) for v in (*p[n].location, *p[n].rotation_euler, *p[n].rotation_quaternion, *p[n].scale)] for n in FK + ["ik_hand.L", "ik_arm_pole.L"]])


def run(name, F=20, **kw):
    """one operator: what moved on screen, whether anything at all changed, what a frame change does afterwards"""
    frame(F)
    a, s0 = now(), state()
    res, info = call(name, **kw)
    b, s1 = now(), state()
    out = {"result": res, "info": info, "visible_change_mm_deg": moved(a, b), "curves_changed": s0[0] != s1[0],
           "nothing_at_all_changed": s0 == s1, "property_after": {"ik": s1[1], "parent": s1[2]}}
    frame(F + 1); frame(F)
    out["after_leaving_and_returning_mm_deg"] = moved(a, now())
    out["property_after_frame_change"] = float(pb("ik_hand.L")["ik"])
    return out


# ---- Auto Key off
fresh(autokey=False); fk_animation()
R["off_switch_property_static"] = run("switch_ikfk", mode='IK')
fresh(autokey=False); fk_animation(); key("ik_hand.L", '["ik"]', 0.0, 1, 'CONSTANT')
R["off_switch_property_animated"] = run("switch_ikfk", mode='IK')
fresh(autokey=False); fk_animation()
R["off_parent_switch"] = run("switch_parent", space='CHEST')
fresh(autokey=False); fk_animation()
a = measure()
out = switched("switch_ikfk", 20, mode='IK', keying='ALWAYS')[0]
R["off_keying_ALWAYS"] = out
fresh(autokey=True); fk_animation()
R["on_keying_NEVER"] = run("switch_ikfk", mode='IK', keying='NEVER')

# ---- half blend
for label, to in (("half_to_IK", 'IK'), ("half_to_FK", 'FK')):
    for allow in (False, True):
        fresh(); fk_animation()
        pb("ik_hand.L")["ik"] = 0.5; rig().update_tag()
        R["%s_static_allow=%s" % (label, allow)] = run("switch_ikfk", mode=to, allow_jump=allow)
# half blend where the IK controls already match the FK pose: nothing is shortened, so it goes through
fresh(); fk_animation()
call("switch_ikfk", 20, mode='IK', keying='NEVER')
pb("ik_hand.L")["ik"] = 0.5; rig().update_tag()
R["half_blend_but_both_sides_agree"] = run("switch_ikfk", mode='IK', keying='NEVER')
# an animated blend (property ramps 0 to 1): refuse in the middle of the ramp, then allow
fresh(); fk_animation(); key("ik_hand.L", '["ik"]', 0.0, 1); key("ik_hand.L", '["ik"]', 1.0, 30)
R["ramp_refused"] = run("switch_ikfk", F=15, mode='IK')
fresh(); fk_animation(); key("ik_hand.L", '["ik"]', 0.0, 1); key("ik_hand.L", '["ik"]', 1.0, 30)
R["ramp_allowed"] = switched("switch_ikfk", 15, mode='IK', allow_jump=True)[0]
# how much shorter the arm is when half blended (why no exact pose exists)
fresh(); fk_animation(); frame(20)


def segment_lengths(ik):
    pb("ik_hand.L")["ik"] = ik; rig().update_tag(); bpy.context.view_layer.update()
    h = [pb(n).head.copy() for n in ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L")]
    return [round((h[1] - h[0]).length * 1000, 2), round((h[2] - h[1]).length * 1000, 2)]


R["arm_segment_lengths_mm"] = {str(v): segment_lengths(v) for v in (0.0, 0.5, 1.0)}


# ---- refusals: each must change nothing
def refusal(setup):
    fresh(); fk_animation(); frame(20)
    setup()
    frame(20)
    return run("switch_ikfk", mode='IK')


def nla(paths_overlap):
    def setup():
        r = rig()
        act = bpy.data.actions.new("base")
        slot = act.slots.new(id_type='OBJECT', name=r.name)
        cb = O.anim_utils.action_ensure_channelbag_for_slot(act, slot)
        bone = "ik_hand.L" if paths_overlap else "spine_2"
        fc = cb.fcurves.new('pose.bones["%s"].location' % bone, index=2)
        fc.keyframe_points.insert(1, 0.0); fc.keyframe_points.insert(40, 0.05)
        track = r.animation_data.nla_tracks.new()
        strip = track.strips.new("base", 1, act)
        strip.action_slot = slot
    return setup


def lock_curve():
    pb("ik_hand.L").keyframe_insert("location", frame=1)
    next(c for c in curves() if c.data_path == 'pose.bones["ik_hand.L"].location').lock = True


def driver_on_control():
    rig().driver_add('pose.bones["ik_hand.L"].location', 0).driver.expression = "0.1"


def linear_extrapolation():
    pb("ik_hand.L").keyframe_insert("location", frame=1)
    next(c for c in curves() if c.data_path == 'pose.bones["ik_hand.L"].location').extrapolation = 'LINEAR'


R["nla_strip_on_the_same_channels"] = refusal(nla(True))
R["nla_strip_on_other_channels"] = refusal(nla(False))
R["locked_curve"] = refusal(lock_curve)
R["driver_on_a_control"] = refusal(driver_on_control)
R["linear_extrapolation"] = refusal(linear_extrapolation)
fresh(); fk_animation(); frame(20.5)
a = state(); res = call("switch_ikfk", mode='IK')
R["between_two_frames"] = {"result": res[0], "info": res[1], "nothing_changed": a == state()}

# ---- a second slot in the same action, for another object
fresh(); fk_animation()
act = rig().animation_data.action
other = bpy.data.objects.new("Other", None); bpy.context.collection.objects.link(other)
other.animation_data_create().action = act
oslot = act.slots.new(id_type='OBJECT', name="Other")
other.animation_data.action_slot = oslot
other.keyframe_insert("location", frame=1); other.keyframe_insert("location", frame=30)
other_keys = {k: v for k, v in dump_curves().items() if "|%d|" % oslot.handle in k}
n_actions = len(bpy.data.actions)
out = switched("switch_ikfk", 20, mode='IK')[0]
after = dump_curves()
out["other_slot_curves_unchanged"] = all(after[k] == v for k, v in other_keys.items()) and len(other_keys) == 3
out["new_actions"] = len(bpy.data.actions) - n_actions
out["slots"] = [s.identifier for s in rig().animation_data.action.slots]
out["keys_in_other_slot"] = sum(1 for k in after if "|%d|" % oslot.handle in k)
R["second_slot"] = out

# ---- where the keys land: a rig without any action
fresh(); frame(20)
out = run("switch_ikfk", mode='FK')
ad = rig().animation_data
out["action"] = ad.action.name; out["slot"] = ad.action_slot.identifier
out["paths_all_pose_bones"] = all(fc.data_path.startswith("pose.bones[") for fc in curves())
out["armature_data_animation"] = bool(rig().data.animation_data and rig().data.animation_data.action)
R["no_action_before"] = out


# ---- undo: one step back gives every curve and value back
def undo_case(name, prepare, **kw):
    fresh(); prepare(); frame(20)
    bpy.ops.ed.undo_push(message="before")
    s0, m0 = state(), measure()
    res = call(name, **kw)
    s1 = state()
    u = bpy.ops.ed.undo()
    s2 = state()
    return {"operator": res[0], "undo": list(u)[0], "operator_changed_something": s0 != s1, "curves_equal_after_one_undo": s0[0] == s2[0],
            "values_equal_after_one_undo": s0[1:] == s2[1:], "actions_after_undo": len(bpy.data.actions),
            "deform_after_undo": diff(m0, measure(), lambda x: True)}


def keyed_anim():
    fk_animation(('BEZIER', 'LINEAR', 'SINE', 'BEZIER'))
    ik_key(1, (0, 0, 0), (0, 0, 0)); ik_key(30, (0.02, 0.03, 0.05), (0.2, 0.1, 0.0))


R["undo_ikfk_in_animation"] = undo_case("switch_ikfk", keyed_anim, mode='IK')
R["undo_parent_in_animation"] = undo_case("switch_parent", keyed_anim, space='CHEST')
R["undo_without_any_action"] = undo_case("switch_ikfk", lambda: None, mode='FK')
save_json("t3_cases", R)
