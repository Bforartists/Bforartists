# Attacks on the operators in the scene: shared actions, fractional keys, rotation modes, flips, animated object, unkeyed poses,
# repeated switching, undo/redo, NLA blend modes, message accuracy, negative frames, preview range.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *


def two_rigs(same_slot=True):
    fresh(); fk_animation()
    a = rig(); b = a.copy(); bpy.context.collection.objects.link(b)       # Alt+D: shares armature data and action
    if not same_slot:
        s = a.animation_data.action.slots.new(id_type='OBJECT', name="second"); b.animation_data.action_slot = s
    def pose():
        out = {}
        for x in range(1, 46):
            frame(x); out[x] = {p.name: (p.head.copy(), p.tail.copy(), p.matrix.to_quaternion()) for p in b.pose.bones if p.bone.use_deform}
        return out
    m = pose(); d0 = dump_curves()
    r = call("switch_ikfk", 20, mode='IK')
    return {"slot_users": len(a.animation_data.action_slot.users()), "result": r, "other_rig_changed": diff(m, pose(), lambda x: True), "curves_changed": d0 != dump_curves()}


guarded("two_rigs_one_slot", two_rigs)
guarded("two_rigs_two_slots", lambda: two_rigs(False))


def near_key(dx, on=20):
    fresh(); fk_animation()
    for b in ("ik_hand.L",): key(b, "location", (0, .1, .1), 1); key(b, "location", (.1, .1, .1), on + dx); key(b, "location", (.1, .2, .1), 40)
    frame(20); d0 = dump_curves(); ik0 = pb("ik_hand.L")["ik"]
    r = call("switch_ikfk", 20, mode='IK')
    return {"result": r, "nothing_changed": d0 == dump_curves(), "ik_before_after": [ik0, pb("ik_hand.L")["ik"]]}


for dx in (-1.005, -.005, .005, .3, -.3): guarded("key_%g_from_F" % dx, lambda: near_key(dx))


def frac_all():
    fresh(); fk_animation(); key("ik_hand.L", '["ik"]', 0., 1, 'CONSTANT'); key("ik_hand.L", '["ik"]', 1., 30.5, 'CONSTANT'); frame(1)
    for fc in curves():
        if "fk_" in fc.data_path:
            for k in fc.keyframe_points: k.co.x += .4
            fc.update()
    return brief(switched("switch_ikfk", 20, mode='IK')[0])


guarded("fractional_keys_everywhere", frac_all)


def rotmode(mode, ctl_mode=None, flip=0.0):
    fresh(); fk_animation()
    frame(1)
    for b in FK + ["ik_hand.L"]: pb(b).rotation_mode = mode
    from mathutils import Quaternion, Vector as V
    for f, ang in ((1, .2), (14, 1.2 + flip), (28, -.7 - flip), (40, .5)):
        for b in FK:
            q = Quaternion((1, .3, .2), ang)
            if mode == 'AXIS_ANGLE': key(b, "rotation_axis_angle", (ang, 1, .3, .2), f)
            elif mode == 'QUATERNION': key(b, "rotation_quaternion", q, f)
            else: key(b, "rotation_euler", q.to_euler(mode), f)
    frame(1)
    out = {"IK20": brief(switched("switch_ikfk", 20, mode='IK')[0]), "FK32": brief(switched("switch_ikfk", 32, mode='FK')[0])}
    # after the switch back to FK the controls go on to the next authored key: how far do they turn per frame on the way?
    worst = 0
    prev = None
    for i in range(32 * 4, 40 * 4 + 1):
        frame(i / 4); qs = [pb(b).matrix_basis.to_quaternion() for b in FK]
        if prev:
            for p, q in zip(prev, qs):
                a = p.rotation_difference(q).angle; worst = max(worst, math.degrees(min(a, 2 * math.pi - a)))
        prev = qs
    out["largest_turn_per_quarter_frame_32_40_deg"] = round(worst, 2)
    out["ends"] = {b: [[round(fc.evaluate(x), 2) for fc in curves() if ('"%s"' % b) in fc.data_path and "rotation" in fc.data_path and len(fc.keyframe_points) > 2] for x in (32, 40)] for b in FK}
    return out


for m in ('XYZ', 'ZYX', 'QUATERNION', 'AXIS_ANGLE'): guarded("rotation_" + m, lambda: rotmode(m))
for m in ('XYZ', 'QUATERNION', 'AXIS_ANGLE'): guarded("rotation_big_" + m, lambda: rotmode(m, flip=2.6))


def parent_spin(turn, mode='XYZ', chest=0.0):
    """hand keyed at 1, 14, 28, 40, turning by `turn` radians between 14 and 40 about its own axis; torso turned by `chest`"""
    fresh(); fk_animation(); pb("ik_hand.L")["ik"] = 1.0; frame(1)
    r = rig()
    if chest:
        for f in (1, 14, 28, 40): key("spine_3", "rotation_euler", (0, chest, 0), f)
    for f, a in ((1, 0), (14, 0), (28, turn / 2), (40, turn)):
        key("ik_hand.L", "location", (0, .1, .1), f)
        key("ik_hand.L", "rotation_euler", (.1, a, .2), f)
    def path():
        tot = 0; prev = None; big = 0
        for i in range(20 * 8, 40 * 8 + 1):
            frame(i / 8); q = pb("ik_hand.L").matrix.to_quaternion()
            if prev:
                a = prev.rotation_difference(q).angle; a = min(a, 2 * math.pi - a); tot += a; big = max(big, a)
            prev = q
        return [round(math.degrees(tot), 1), round(math.degrees(big), 2)]
    p0 = path()
    o = brief(switched("switch_parent", 20, space='CHEST')[0])
    return {"hand_turn_20_to_40_deg_and_max_step": {"before": p0, "after": path()}, "op": o}


for t in (0, math.radians(300), math.radians(720)):
    for ch in (0, 1.5, 3.0): guarded("later_keys_turn_%d_chest_%g" % (round(math.degrees(t)), ch), lambda: parent_spin(t, chest=ch))


def object_moves():
    fresh(); fk_animation(); r = rig()
    p = bpy.data.objects.new("P", None); bpy.context.collection.objects.link(p); p.scale = (2, .7, 1.3); p.rotation_euler = (.3, .4, 1)
    r.parent = p; r.scale = (1.5, 1.5, 1.5)
    r.location = (0, 0, 0); r.keyframe_insert("location", frame=1); r.location = (1, 2, 0); r.rotation_euler = (0, 0, 2); r.keyframe_insert("location", frame=40); r.keyframe_insert("rotation_euler", frame=40)
    frame(1)
    out = {"IK": brief(switched("switch_ikfk", 20, mode='IK')[0]), "CHEST": brief(switched("switch_parent", 25, space='CHEST')[0]), "FK": brief(switched("switch_ikfk", 32, mode='FK')[0])}
    return out


guarded("object_animated_scaled_parented", object_moves)


def negative():
    fresh(); fk_animation(); s = bpy.context.scene; bpy.context.preferences.edit.use_negative_frames = True
    for fc in curves():
        for k in fc.keyframe_points: k.co.x -= 30
        fc.update()
    s.use_preview_range = True; s.frame_preview_start, s.frame_preview_end = 5, 10
    out = []
    for F, m in ((-10, 'IK'), (0, 'FK'), (30, 'IK')):
        a = {x: None for x in range(-32, 40)}
        a = measure(list(a)); res = call("switch_ikfk", F, mode=m); b = measure(list(a)); out.append([F, res[0], report_frames(a, b, F)["before_F-1"]["mm"], report_frames(a, b, F)["F-1"]["mm"], report_frames(a, b, F)["F"]["mm"], s.frame_current])
    return out


guarded("negative_frames_preview_range", negative)


def pile_up():
    fresh(); fk_animation(); n = [nkeys()]
    for i in range(20): call("switch_ikfk", 20, mode='IK' if i % 2 == 0 else 'FK'); n.append(nkeys())
    m = measure(range(1, 46)); a = n[:3] + n[-1:]
    fresh(); fk_animation(); m0 = measure(); s = [nkeys()]
    w = 0
    for i in range(20):
        F = 5 + i; o = switched("switch_ikfk", F, mode='IK' if i % 2 == 0 else 'FK')[0]; w = max(w, o["frames"]["before_F-1"]["mm"], o["frames"]["F-1"]["mm"], o["frames"]["F"]["mm"]); s.append(nkeys())
    fresh(); fk_animation(); m0 = measure(); w2 = 0
    for i in range(20):
        F = 24 - i; o = switched("switch_ikfk", F, mode='IK' if i % 2 == 0 else 'FK')[0]; w2 = max(w2, o["frames"]["before_F-1"]["mm"], o["frames"]["F-1"]["mm"], o["frames"]["F"]["mm"])
    return {"same_frame_keys": a, "consecutive_frames_keys": [s[0], s[1], s[-1]], "consecutive_worst_mm": w, "walking_backwards_worst_mm": w2, "keys_backwards": nkeys()}


guarded("pile_up", pile_up)


def unkeyed():
    """the animator posed something without a key (Auto Key off), then asks for a keyed switch"""
    fresh(autokey=False); fk_animation(); frame(20)
    bpy.data.objects.new("Cube", None); c = bpy.data.objects["Cube"]; bpy.context.collection.objects.link(c)
    c.location = (0, 0, 0); c.keyframe_insert("location", frame=1); frame(20); c.location = (5, 0, 0)
    pb("spine_3").rotation_euler.x += .5; pb("fk_forearm.L").rotation_euler.x += .5
    bpy.context.view_layer.update()
    t0 = pb("DEF-hand.L").matrix.translation.copy(); sp = pb("spine_3").rotation_euler.x
    r = call("switch_ikfk", mode='IK', keying='ALWAYS')
    return {"result": r, "hand_moved_mm": (pb("DEF-hand.L").matrix.translation - t0).length * 1000, "spine_x": [sp, pb("spine_3").rotation_euler.x], "unrelated_object_x_was_5_now": c.location.x}


guarded("unkeyed_pose_elsewhere", unkeyed)


def undo_many():
    fresh(); fk_animation(); frame(20); bpy.ops.ed.undo_push(message="a")
    st = [dump_curves()]
    for F, m in ((20, 'IK'), (30, 'FK'), (35, 'IK')):
        frame(F); call("switch_ikfk", mode=m); st.append(dump_curves())
    ok = []
    for rounds in range(3):
        for i in (2, 1, 0): bpy.ops.ed.undo(); ok.append(dump_curves() == st[i])
        for i in (1, 2, 3): bpy.ops.ed.redo(); ok.append(dump_curves() == st[i])
    return {"all_equal": all(ok), "n": len(ok), "ik": pb("ik_hand.L")["ik"]}


guarded("undo_redo_three_rounds", undo_many)


def nla_blend(mode):
    fresh(); fk_animation(); r = rig(); ad = r.animation_data
    act = bpy.data.actions.new("base"); slot = act.slots.new(id_type='OBJECT', name=r.name)
    c = O.anim_utils.action_ensure_channelbag_for_slot(act, slot).fcurves.new('pose.bones["spine_2"].location', index=2)
    c.keyframe_points.insert(1, 0.); c.keyframe_points.insert(40, .05)
    st = ad.nla_tracks.new().strips.new("base", 1, act); st.action_slot = slot
    ad.action_blend_type = mode
    if mode != 'REPLACE':
        for b in FK + ["ik_hand.L", "ik_arm_pole.L"]: pb(b).rotation_mode = 'QUATERNION'
    return brief(switched("switch_ikfk", 20, mode='IK')[0])


for m in ('REPLACE', 'COMBINE', 'ADD', 'SUBTRACT', 'MULTIPLY'): guarded("nla_action_blend_" + m, lambda: nla_blend(m))


def easing_explosion(length):
    fresh(); pb("ik_hand.L")["ik"] = 1.0; rig().update_tag()
    for b in FK: key(b, "rotation_euler", (.1, .1, .1), 1, 'SINE'); key(b, "rotation_euler", (.6, .1, .4), length, 'SINE')
    n0 = nkeys(); frame(length // 2); t = time.time(); r = call("switch_ikfk", length // 2, mode='FK')
    return {"keys": [n0, nkeys()], "seconds": round(time.time() - t, 2), "operator_said": r[1].get("keys"), "on_frames": r[1].get("frames")}


for n in (100, 1000, 3000): guarded("sine_segment_%d" % n, lambda: easing_explosion(n))


def dense(n):
    """motion capture like: a key on every frame"""
    fresh(); pb("ik_hand.L")["ik"] = 1.0; rig().update_tag()
    rnd = random.Random(3)
    for f in (1, 2): [key(b, "rotation_euler", (.1, .1, .1), f) for b in FK]
    for fc in curves():
        fc.keyframe_points.add(n - 2)
        fc.keyframe_points.foreach_set("co", [v for i in range(1, n + 1) for v in (i, .3 * math.sin(i / 15) + .01 * rnd.random())]); fc.update()
    t = time.time(); r = call("switch_ikfk", n // 2, mode='FK'); return {"seconds": round(time.time() - t, 2), "r": r[0], "free": sum(k.handle_left_type == 'FREE' for fc in curves() for k in fc.keyframe_points)}


for n in (500, 5000): guarded("dense_%d_frames" % n, lambda: dense(n))


def handles_freed():
    fresh(); fk_animation(); call("switch_ikfk", 20, mode='IK'); ik_key(26, (.05, -.08, .1), (.3, 0, .2)); d = dump_curves()
    o = brief(switched("switch_ikfk", 32, mode='FK')[0]); e = dump_curves()
    ch = sum(1 for k in d for x in d[k] for y in e[k] if x[0] == y[0] and x[4:6] != y[4:6]); return {"animator_keys_that_lost_auto_handles": ch, "op": o}


guarded("handles_freed", handles_freed)


def edited_hold():
    """the animator edits the operator's hold key at 29, then an earlier switch merges"""
    fresh(); fk_animation(); call("switch_ikfk", 30, mode='IK'); frame(29); key("ik_hand.L", "location", (.2, .2, .2), 29)
    t = [k.type for fc in curves() if fc.data_path.endswith('hand.L"].location') for k in fc.keyframe_points if k.co.x == 29]
    call("switch_ikfk", 20, mode='IK'); return {"type_after_edit": t, "key_left_on_29": any(k.co.x == 29 for fc in curves() if fc.data_path.endswith('hand.L"].location') for k in fc.keyframe_points)}


guarded("animator_edited_hold_key", edited_hold)


def user_key_on_29():
    fresh(); fk_animation(); key("ik_hand.L", '["ik"]', 0., 29, 'CONSTANT'); call("switch_ikfk", 30, mode='IK'); r = call("switch_ikfk", 20, mode='IK')
    fc = next(c for c in curves() if c.data_path.endswith('["ik"]')); return {"info": r, "ik_27_31": [fc.evaluate(x) for x in range(27, 32)]}


guarded("merge_when_the_animator_owned_the_hold_key", user_key_on_29)


def redundant_key():
    """a switch key with the same value later (many animators key the switch with every pose)"""
    fresh(); fk_animation(); [key("ik_hand.L", '["ik"]', 0., f, 'CONSTANT') for f in (1, 14, 28, 40)]
    return brief(switched("switch_ikfk", 20, mode='IK')[0])


guarded("switch_keyed_with_every_pose", redundant_key)


def parent_between():
    fresh(); fk_animation(); pb("ik_hand.L")["ik"] = 1.0; frame(1)
    for f, l in ((1, (0, .1, .1)), (14, (.1, 0, .2)), (28, (0, -.1, .1)), (40, (0, .1, .2))): key("ik_hand.L", "location", l, f); key("ik_hand.L", "rotation_euler", (l[1], l[0], .1), f)
    a = {}
    for x in range(1, 46): frame(x); a[x] = pb("ik_hand.L").matrix.copy()
    call("switch_parent", 20, space='CHEST')
    w = {}
    for x in range(1, 46): frame(x); w[x] = (pb("ik_hand.L").matrix.translation - a[x].translation).length * 1000
    return {"hand_drift_mm": {k: round(max(v for x, v in w.items() if p(x)), 3) for k, p in {"<=19": lambda x: x <= 19, "20": lambda x: x == 20, "21-27": lambda x: 20 < x < 28, "28": lambda x: x == 28, "29-39": lambda x: 28 < x < 40, "40": lambda x: x == 40, "41-45": lambda x: x > 40}.items()}}


guarded("parent_drift_between_later_keys", parent_between)
save("r2_scene")
