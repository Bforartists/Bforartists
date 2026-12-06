"""Claims 5, 6, 7: keying into a layer on a 4-bone chain, mixed Euler/quaternion, animated base,
two layers, frame between keys, partial channel keys, save/reload, C operators (I key, autokey)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *

F = 13  # between layer keys (1, 40) and between base keys (1, 20, 40)
BONES = ["root", "spine", "arm", "hand"]


def build(top_layer=False):
    reset()
    ob = make_rig()
    ad = ob.animation_data_create()
    cur = {}
    for n in BONES:
        pb = ob.pose.bones[n]
        cur.update(bone_curves(n, "location", [(1, (0, 0, 0)), (20, (0.2, 0.1, -0.1)), (40, (0, 0.3, 0))]))
        if pb.rotation_mode == 'QUATERNION':
            cur.update(bone_curves(n, "rotation_quaternion", [(1, tuple(Quaternion((0, 0, 1), 0.2))),
                                                               (20, tuple(Quaternion((1, 0, 0), 0.9))),
                                                               (40, tuple(Quaternion((0, 1, 0), -0.5)))]))
        else:
            cur.update(bone_curves(n, "rotation_euler", [(1, (0.1, 0, 0)), (20, (0.5, -0.3, 0.2)), (40, (0, 0.2, 0.6))]))
    base, bs = new_action("Base", ob, cur)
    l1c = {}
    l1c.update(bone_curves("spine", "rotation_quaternion", [(1, tuple(Quaternion((0, 0, 1), 0.3))), (40, tuple(Quaternion((1, 1, 0), 0.6)))]))
    l1c.update(bone_curves("arm", "rotation_euler", [(1, (0.0, 0.2, 0.0)), (40, (0.3, 0.0, -0.2))]))
    l1c.update(bone_curves("root", "location", [(1, (0.0, 0.0, 0.1)), (40, (0.1, 0.0, 0.3))]))
    l1, l1s = new_action("L1", ob, l1c)
    l2c = {}
    l2c.update(bone_curves("hand", "rotation_quaternion", [(1, tuple(Quaternion((0, 1, 0), 0.4))), (40, tuple(Quaternion((0, 0, 1), -0.4)))]))
    l2c.update(bone_curves("spine", "rotation_quaternion", [(1, tuple(Quaternion((0, 1, 0), 0.5))), (40, tuple(Quaternion((1, 0, 0), 0.5)))]))
    l2c.update(bone_curves("root", "location", [(1, (0.2, 0.0, 0.0)), (40, (0.0, 0.2, 0.0))]))
    l2, l2s = new_action("L2", ob, l2c)
    tb = add_track(ad, base, bs, "Base", blend='REPLACE')
    t1 = add_track(ad, l1, l1s, "L1", blend='COMBINE', influence=0.7)
    t2 = add_track(ad, l2, l2s, "L2", blend='COMBINE')
    return ob, ad, tb, t1, t2


WANT = {
    "root": ((0.4, -0.2, 0.5), (0.3, 0.6, -0.2), (1, 1, 1)),
    "spine": ((0.1, 0.0, 0.2), tuple(Quaternion((0.3, 1, 0.2), 1.1)), (1, 1, 1)),
    "arm": ((0.0, 0.1, 0.0), (-0.4, 0.9, 0.3), (1, 1, 1)),
    "hand": ((0.05, 0.05, 0.0), tuple(Quaternion((1, 0.2, -0.5), -0.8)), (1, 1, 1)),
}


def set_and_key(ob, want, bones=BONES, attrs=("location", "rot"), index=-1):
    res = []
    for n in bones:
        pb = ob.pose.bones[n]
        l, r, s = want[n]
        for a in attrs:
            if a == "location":
                if index == -1:
                    pb.location = l
                else:
                    pb.location[index] = l[index]
                res.append(pb.keyframe_insert("location", index=index, frame=F))
            else:
                ra = rot_attr(pb)
                if index == -1:
                    setattr(pb, ra, r)
                else:
                    getattr(pb, ra)[index] = r[index]
                res.append(pb.keyframe_insert(ra, index=index, frame=F))
    return res


def enter(ob, ad, tr, st, how):
    select_strip(ad, tr, st)
    if how == 'rna':
        ad.use_tweak_mode = True
    else:
        with ctx('NLA_EDITOR', ob):
            bpy.ops.nla.tweakmode_enter(use_upper_stack_evaluation=(how == 'op_full'))


def leave(ob, ad, how):
    if how == 'rna':
        ad.use_tweak_mode = False
    else:
        with ctx('NLA_EDITOR', ob):
            bpy.ops.nla.tweakmode_exit()


print("== A. full pose keyed into the LOWER layer L1 (L2 above), frame %d" % F)
for how in ('op_full', 'op_lower', 'rna'):
    ob, ad, tb, (t1, s1), t2 = build()
    enter(ob, ad, t1, s1, how)
    r = set_and_key(ob, WANT)
    leave(ob, ad, how)
    ev(F)
    got = channels(ob)
    e = max_err(got, WANT)
    me = mat_err(mats(ob), ref_mats(ob, WANT))
    show("A tweak via %-8s keyed=%s channel max err %.5f, armature-space matrix max err %.5f" % (how, all(r), e, me), e < 1e-3 and me < 1e-3)

print("== A2. RNA setter after the upper-stack flag was primed once by the operator (flag persists on AnimData)")
ob, ad, tb, (t1, s1), t2 = build()
enter(ob, ad, t1, s1, 'op_full'); leave(ob, ad, 'op_full')
enter(ob, ad, t1, s1, 'rna')
ev(F); stack_seen = channels(ob)
r = set_and_key(ob, WANT); leave(ob, ad, 'rna'); ev(F)
e = max_err(channels(ob), WANT)
show("A2 primed RNA tweak: final == wanted, err %.5f, scene.is_nla_tweakmode after=%s" % (e, bpy.context.scene.is_nla_tweakmode), e < 1e-3)

print("== B. partial channel keys into L1 (full-stack operator tweak)")
for label, bones, attrs, index in [
        ("spine rotation_quaternion only", ["spine"], ("rot",), -1),
        ("arm rotation_euler only", ["arm"], ("rot",), -1),
        ("root location[2] only (index=2)", ["root"], ("location",), 2),
        ("spine rotation_quaternion[1] only (index=1)", ["spine"], ("rot",), 1)]:
    ob, ad, tb, (t1, s1), t2 = build()
    ev(F); before = channels(ob)
    enter(ob, ad, t1, s1, 'op_full')
    want = {n: before[n] for n in BONES}
    for n in bones:
        l, r, s = before[n]
        wl, wr, ws = WANT[n]
        if index == -1:
            want[n] = (wl if "location" in attrs else l, wr if "rot" in attrs else r, s)
        else:
            if "location" in attrs:
                l2 = list(l); l2[index] = wl[index]; want[n] = (tuple(l2), r, s)
            else:
                r2 = list(r); r2[index] = wr[index]; want[n] = (l, tuple(r2), s)
    res = set_and_key(ob, want, bones, attrs, index)
    keyed = [(fc.data_path.split('"')[1], fc.data_path.split('.')[-1], fc.array_index) for fc in s1.action.layers[0].strips[0].channelbag(s1.action_slot).fcurves
             if any(abs(k.co[0] - F) < 0.01 for k in fc.keyframe_points)]
    leave(ob, ad, 'op_full'); ev(F)
    got = channels(ob)
    e = max_err(got, want)
    # for single quaternion component: compare normalised quaternion to the normalised wanted vector
    show("B %-45s keyed=%s err %.5f | F-curves that got a key at %d: %s" % (label, res, e, F, keyed), e < 1e-3)

print("== C. claim 6: layer as the ACTIVE action above two NLA layers (no tweak mode)")
ob, ad, tb, t1, t2 = build()
top, tops = new_action("Top", ob, bone_curves("hand", "location", [(1, (0, 0, 0)), (40, (0, 0, 0))]))
ad.action = top; ad.action_slot = tops
ad.action_blend_type = 'COMBINE'; ad.action_influence = 0.6
r = set_and_key(ob, WANT)
ev(F); e = max_err(channels(ob), WANT)
show("C active-action layer keyed=%s err %.5f" % (all(r), e), e < 1e-3)
# outside the scene range (no strip bounds to hit)
bpy.context.scene.frame_end = 50
F_OLD = F
F = 80
r = set_and_key(ob, WANT, ["arm"], ("rot",))
ev(80); e = rot_err_deg(tuple(ob.pose.bones["arm"].rotation_euler), WANT["arm"][1])
show("C key at frame 80 (outside scene range) keyed=%s arm rotation err %.4f deg" % (r, e), e < 0.06)
F = F_OLD
fp = os.path.join(HERE, "p1_active_layer.blend")
bpy.ops.wm.save_as_mainfile(filepath=fp)
ev(F); saved = mats(ob)
bpy.ops.wm.open_mainfile(filepath=fp)
ob = bpy.data.objects["Rig"]; ad = ob.animation_data
ev(F); e = mat_err(mats(ob), saved)
show("C after save+reload pose identical, err %.6f" % e, e < 1e-6,
     "| ad.action=%s slot=%s blend=%s infl=%.2f tracks=%s tweak=%s" % (ad.action.name, ad.action_slot.identifier, ad.action_blend_type, ad.action_influence,
                                                                    [t.name for t in ad.nla_tracks], ad.use_tweak_mode))

print("== D. C operators: I-key insert (anim.keyframe_insert) and autokey through transform, active-action layer")
ob = bpy.data.objects["Rig"]; ad = ob.animation_data
bpy.context.view_layer.objects.active = ob
with ctx('VIEW_3D', ob):
    bpy.ops.object.mode_set(mode='POSE')
pb = ob.pose.bones["arm"]
for p in ob.pose.bones:
    try:
        p.select = (p.name == "arm")
    except AttributeError:
        ob.data.bones[p.name].select = (p.name == "arm")
ob.data.bones.active = ob.data.bones["arm"]
ev(25)
pb.rotation_euler = (0.7, -0.5, 0.1); pb.location = (0.3, 0.3, 0.3)
want_arm = (tuple(pb.location), tuple(pb.rotation_euler))
try:
    with ctx('VIEW_3D', ob):
        r = bpy.ops.anim.keyframe_insert()
    ev(25)
    show("D anim.keyframe_insert (I key) -> %s, arm final loc/rot == set" % r,
         max(abs(a - b) for a, b in zip(pb.location, want_arm[0])) < 1e-3 and rot_err_deg(tuple(pb.rotation_euler), want_arm[1]) < 0.06,
         "| got loc %s rot %s" % ([round(x, 3) for x in pb.location], [round(x, 3) for x in pb.rotation_euler]))
except Exception as ex:
    print("REFUSED anim.keyframe_insert:", str(ex)[:200])
bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
ev(30)
try:
    with ctx('VIEW_3D', ob):
        r = bpy.ops.transform.rotate(value=0.4, orient_axis='Z', orient_type='GLOBAL')
    after = tuple(pb.rotation_euler)
    ev(31); ev(30)
    show("D autokey via transform.rotate -> %s, arm final == transformed" % r, rot_err_deg(tuple(pb.rotation_euler), after) < 0.06,
         "| after transform %s, re-evaluated %s" % ([round(x, 3) for x in after], [round(x, 3) for x in pb.rotation_euler]))
except Exception as ex:
    print("REFUSED transform.rotate:", str(ex)[:200])
