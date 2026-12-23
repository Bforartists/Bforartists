# More attacks: refusals the builder wrote but did not test, object transforms one by one, parent switched back and forth,
# axis-angle sign, whether other data is touched, message texts, group lock, one-frame flash size, frame time remapping.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *


def refusal(setup, op="switch_ikfk", **kw):
    fresh(); fk_animation(); pb("ik_hand.L").keyframe_insert("location", frame=1); frame(20); setup(); frame(20)
    d0, v0 = dump_curves(), [list(p.location) + list(p.rotation_euler) + [float(p.get("ik", 0)), float(p.get("parent", 0))] for p in rig().pose.bones]
    r = call(op, **(kw or {"mode": 'IK'}))
    v1 = [list(p.location) + list(p.rotation_euler) + [float(p.get("ik", 0)), float(p.get("parent", 0))] for p in rig().pose.bones]
    return {"result": r[0], "why": r[1] if isinstance(r[1], str) else r[1].get("op"), "nothing_changed": d0 == dump_curves() and v0 == v1}


loc = lambda: next(c for c in curves() if c.data_path == 'pose.bones["ik_hand.L"].location')
def mute(): loc().mute = True
def cyc(): loc().modifiers.new('CYCLES')
def grp(): loc().group.lock = True
def with_strip(fn):
    def s():
        r = rig(); act = bpy.data.actions.new("base"); slot = act.slots.new(id_type='OBJECT', name=r.name)
        c = O.anim_utils.action_ensure_channelbag_for_slot(act, slot).fcurves.new('pose.bones["spine_2"].location', index=2); c.keyframe_points.insert(1, 0.); c.keyframe_points.insert(40, .05)
        st = r.animation_data.nla_tracks.new().strips.new("base", 1, act); st.action_slot = slot; fn(r.animation_data, st)
    return s
def infl(ad, st): ad.action_influence = .5
def tweak(ad, st): ad.nla_tracks[0].is_solo = False; ad.nla_tracks.active = ad.nla_tracks[0]; st.select = True; ad.use_tweak_mode = True


for n, f in (("muted", mute), ("cycles_modifier", cyc), ("group_locked", grp), ("influence", with_strip(infl)), ("tweak", with_strip(tweak))):
    guarded("refuse_" + n, lambda: refusal(f)); guarded("refuse_parent_" + n, lambda: refusal(f, "switch_parent", space='CHEST'))


def obj(kind):
    fresh(); fk_animation(); r = rig()
    if kind == "moving": r.keyframe_insert("location", frame=1); r.location = (1, 2, 3); r.rotation_euler = (0, .5, 2); r.keyframe_insert("location", frame=40)
    if kind == "uniform_scale": r.scale = (2.5,) * 3; r.rotation_euler = (.3, .2, 1)
    if kind == "nonuniform_scale": r.scale = (1, 1, 1.5)
    if kind == "sheared":
        p = bpy.data.objects.new("P", None); bpy.context.collection.objects.link(p); p.scale = (2, .7, 1.3); p.rotation_euler = (.3, .4, 1); r.parent = p
    frame(1); o = {}
    for F, n, kw in ((20, "switch_ikfk", {"mode": 'IK'}), (25, "switch_parent", {"space": 'CHEST'}), (32, "switch_ikfk", {"mode": 'FK'})):
        x = switched(n, F, **kw)[0]; f = x["frames"]; o[str(kw)] = [f["before_F-1"]["mm"], f["F-1"]["mm"], f["F"]["mm"], f["F"]["deg"], "said %.3f mm" % x["info"]["residual_mm"]]
    return o


for k in ("moving", "uniform_scale", "nonuniform_scale", "sheared"): guarded("object_" + k, lambda: obj(k))


def other_data():
    fresh(); fk_animation(); r = rig()
    def snap(): return {"counts": {n: len(getattr(bpy.data, n)) for n in ("objects", "meshes", "armatures", "actions", "texts", "node_groups")}, "arm": repr(sorted((k, repr(v)) for k, v in r.data.items())),
                        "bones": [(b.name, sorted((k, repr(v)) for k, v in b.items())) for b in r.data.bones], "xf": [(o.name, [list(x) for x in o.matrix_basis]) for o in bpy.data.objects if o != r],
                        "cons": [(p.name, [(c.name, round(c.influence, 5), c.mute) for c in p.constraints]) for p in r.pose.bones if p.name != "x"], "drv": len(r.animation_data.drivers), "frame": bpy.context.scene.frame_current,
                        "sel": [p.name for p in r.pose.bones if p.select], "modes": [p.rotation_mode for p in r.pose.bones]}
    frame(20); a = snap(); d = dump_curves(); call("switch_ikfk", 20, mode='IK'); call("switch_ikfk", 20, mode='FK'); call("switch_parent", 20, space='CHEST'); call("switch_parent", 20, space='WORLD'); frame(20); b = snap()
    e = dump_curves(); return {"differs": [k for k in a if a[k] != b[k]], "curves_outside_controls_changed": [k for k in d if d[k] != e[k] and "ik_" not in k and "fk_" not in k]}


guarded("other_data_touched", other_data)


def parent_back_forth(same):
    fresh(); fk_animation(); pb("ik_hand.L")["ik"] = 1.0; frame(1)
    for f, l in ((1, (0, .1, .1)), (14, (.1, 0, .2)), (28, (0, -.1, .1)), (40, (0, .1, .2))): key("ik_hand.L", "location", l, f); key("ik_hand.L", "rotation_euler", (l[1], l[0], .1), f)
    m0 = measure(); n = [nkeys()]
    for i in range(24): call("switch_parent", 20 if same else 16 + i % 11, space=('CHEST', 'HIPS', 'WORLD')[i % 3]); n.append(nkeys())
    m = measure(); return {"keys": [n[0], n[1], n[-1]], "keyed_later_frames_mm": diff(m0, m, lambda x: x in (28, 40))["mm"], "before": diff(m0, m, lambda x: x <= (19 if same else 15))["mm"], "between_after_24": diff(m0, m, lambda x: x > 20)["mm"]}


guarded("parent_24_times_same_frame", lambda: parent_back_forth(True))
guarded("parent_24_times_wandering", lambda: parent_back_forth(False))


def aa_flip():
    fresh(); fk_animation(); r = rig(); pb("ik_hand.L")["ik"] = 1.0
    pb("ik_hand.L").rotation_mode = 'AXIS_ANGLE'
    for f in (1, 14, 28, 40): key("ik_hand.L", "rotation_axis_angle", (-1.2 - f / 100, 0, 0, 1), f); key("ik_hand.L", "location", (0, .1, .1), f)
    def big():
        w = 0; prev = None
        for i in range(20 * 8, 40 * 8 + 1):
            frame(i / 8); q = pb("ik_hand.L").matrix.to_quaternion()
            if prev: a = prev.rotation_difference(q).angle; w = max(w, min(a, 2 * math.pi - a))
            prev = q
        return round(math.degrees(w), 2)
    a = big(); o = brief(switched("switch_parent", 20, space='CHEST')[0]); return {"largest_turn_per_eighth_frame_deg": [a, big()], "F": o["F"], "result": o["result"],
        "keys": {x: [round(fc.evaluate(x), 2) for fc in curves() if fc.data_path.endswith("rotation_axis_angle")] for x in (19, 20, 28, 40)}}


guarded("axis_angle_negative", aa_flip)


def fk_flip():
    """FK controls keyed with a negative angle, axis-angle: IK -> FK writes the opposite sign"""
    fresh(); fk_animation()
    for b in FK:
        pb(b).rotation_mode = 'AXIS_ANGLE'
        for f, a in ((1, -.3), (14, -.9), (28, -.7), (40, -.5)): key(b, "rotation_axis_angle", (a, 1, .1, 0), f)
    frame(1); call("switch_ikfk", 16, mode='IK'); call("switch_ikfk", 22, mode='FK'); w = 0; prev = None
    for i in range(22 * 8, 40 * 8 + 1):
        frame(i / 8); qs = [pb(b).matrix_basis.to_quaternion() for b in FK]
        if prev: w = max([w] + [min(p.rotation_difference(q).angle, 2 * math.pi - p.rotation_difference(q).angle) for p, q in zip(prev, qs)])
        prev = qs
    return {"largest_turn_per_eighth_frame_deg": round(math.degrees(w), 2)}


guarded("axis_angle_fk_flip", fk_flip)


def flash():
    fresh(); fk_animation(); key("ik_hand.L", '["ik"]', 0., 29, 'CONSTANT'); call("switch_ikfk", 30, mode='IK'); call("switch_ikfk", 20, mode='IK')
    h = {}
    for x in (27, 28, 29, 30, 31): frame(x); h[x] = pb("DEF-hand.L").matrix.translation.copy()
    return {"hand_step_mm": {"%d-%d" % (x, x + 1): round((h[x + 1] - h[x]).length * 1000, 1) for x in (27, 28, 29, 30)}}


guarded("one_frame_flash", flash)


def pop_at_end():
    fresh(); fk_animation(); [key("ik_hand.L", '["ik"]', 0., f, 'CONSTANT') for f in (1, 14, 28, 40)]; call("switch_ikfk", 20, mode='IK')
    h = {}
    for x in (26, 27, 28, 29): frame(x); h[x] = pb("DEF-hand.L").matrix.translation.copy()
    return {"hand_step_mm": {"%d-%d" % (x, x + 1): round((h[x + 1] - h[x]).length * 1000, 1) for x in (26, 27, 28)}}


guarded("switch_keyed_with_every_pose_jump", pop_at_end)


class Op:
    def report(self, level, text): self.t = "%s %s" % (list(level)[0], text)


def text(setup, name, F, **kw):
    fresh(); fk_animation(); setup(); keep = O.report_switch; got = []
    def spy(op, *a, **k): o = Op(); r = keep(o, *a, **k); got.append(o.t); return r
    O.report_switch = spy
    try: call(name, F, **kw)
    finally: O.report_switch = keep
    return got


def twist():
    for f in (1, 14, 28, 40): key("fk_forearm.L", "rotation_euler", (.7, 2.2, 0), f)
def every(): [key("ik_hand.L", '["ik"]', 0., f, 'CONSTANT') for f in (1, 14, 28, 40)]
guarded("message_plain", lambda: text(lambda: None, "switch_ikfk", 20, mode='IK'))
guarded("message_forearm_twist", lambda: text(twist, "switch_ikfk", 20, mode='IK'))
guarded("message_keyed_with_every_pose", lambda: text(every, "switch_ikfk", 20, mode='IK'))
def eased():
    pb("ik_hand.L")["ik"] = 1.0
    for fc in curves():
        for k in fc.keyframe_points: k.interpolation = 'SINE'
guarded("message_eased", lambda: text(eased, "switch_ikfk", 20, mode='FK'))


def remap():
    fresh(); fk_animation(); r = bpy.context.scene.render; r.frame_map_old, r.frame_map_new = 100, 50
    return brief(switched("switch_ikfk", 20, mode='IK')[0])


guarded("time_stretching_100_to_50", remap)
def own_hand_key():
    """the animator's own hand key sits on 29; parent switch at 30, then the animator decides to switch at 20 already"""
    fresh(); fk_animation(); pb("ik_hand.L")["ik"] = 1.0; frame(1)
    for f, l in ((1, (0, .1, .1)), (14, (.1, 0, .2)), (29, (0, -.1, .1)), (40, (0, .1, .2))): key("ik_hand.L", "location", l, f); key("ik_hand.L", "rotation_euler", (l[1], l[0], .1), f)
    def at(): 
        o = {}
        for x in (14, 19, 20, 28, 29, 30, 40): frame(x); o[x] = pb("ik_hand.L").matrix.translation.copy()
        return o
    a = at(); call("switch_parent", 30, space='CHEST'); b = at(); r = call("switch_parent", 20, space='CHEST'); c = at()
    return {"hand_moved_mm_first": {x: round((a[x] - b[x]).length * 1000, 2) for x in a}, "after_merge": {x: round((a[x] - c[x]).length * 1000, 2) for x in a}, "converted": r[1].get("converted_frames")}


guarded("merge_over_the_animators_hand_key", own_hand_key)


def pole_and_fk_untouched():
    fresh(); fk_animation(); d = dump_curves(); call("switch_ikfk", 20, mode='IK'); e = dump_curves(); return {"fk_curves_same": all(e[k] == d[k] for k in d)}


def eased_after(op, interp):
    """the switch cuts a segment with this interpolation: how far does the hand go in the first frames after F?"""
    fresh(); fk_animation(); pb("ik_hand.L")["ik"] = 1.0; frame(1)
    for f, l in ((1, (0, .1, .1)), (14, (.1, 0, .2)), (28, (0, -.1, .1)), (40, (0, .1, .2))): key("ik_hand.L", "location", l, f); key("ik_hand.L", "rotation_euler", (l[1], l[0], .1), f)
    for fc in curves():
        if "spine" in fc.data_path: continue
        for k in fc.keyframe_points: k.interpolation = interp
        fc.update()
    n = nkeys(); m0 = measure(); s0 = sample_curves()
    call(op, 20, **({"space": 'CHEST'} if op == "switch_parent" else {"mode": 'FK'})); m = measure()
    h = {}
    for x in range(18, 41): frame(x); h[x] = pb("DEF-hand.L").matrix.translation.copy()
    return {"hand_step_mm": {"%d-%d" % (x, x + 1): round((h[x + 1] - h[x]).length * 1000, 1) for x in (18, 19, 20, 21, 26, 27, 28)}, "keys": [n, nkeys()],
            "before_F-1": diff(m0, m, lambda x: x <= 19)["mm"], "on_28_and_40": diff(m0, m, lambda x: x in (28, 40))["mm"] if op == "switch_parent" else None}


for i in ('BEZIER', 'SINE', 'BOUNCE'):
    for op in ("switch_parent", "switch_ikfk"): guarded("cut_%s_%s" % (i, op), lambda: eased_after(op, i))


def eased_merge_end():
    """an eased segment, the animator's own switch back at 25 in the middle of it: from 25 on nothing may change"""
    fresh(); fk_animation(('SINE',) * 4); pb("ik_hand.L")["ik"] = 1.0
    key("ik_hand.L", '["ik"]', 1., 1, 'CONSTANT'); key("ik_hand.L", '["ik"]', 0., 25, 'CONSTANT'); frame(1)
    return brief(switched("switch_ikfk", 20, mode='FK')[0])


guarded("eased_segment_with_a_later_switch_inside", eased_merge_end)
guarded("switched_from_controls_untouched", pole_and_fk_untouched)
save("r3_more")
