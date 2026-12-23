# #7179 final check: the most serious findings of the keyed-switch review, tried again on the joined code with own animations.
import os, sys, time
sys.path.insert(0, os.environ["RF_HERE"])
from rf_lib import *
KIT = A[1]; O.register(); H = "ik_hand.L"; S = [x / 2 for x in range(2, 100)]
FKC = ["fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"]
def new():
    r = start(KIT); r.data.bones.active = r.data.bones[H]; bpy.context.scene.tool_settings.use_keyframe_insert_auto = True; return r
def key(r, b, at, v, f, ip='BEZIER'):
    p = r.pose.bones[b]
    if at[0] == '[': p[at[2:-2]] = v
    else: setattr(p, at, v)
    p.keyframe_insert(at, frame=f, group=b)
    path = p.path_from_id() + ("" if at[0] == '[' else ".") + at
    for l in r.animation_data.action.layers:
        for s in l.strips:
            for cb in s.channelbags:
                for fc in cb.fcurves:
                    for k in fc.keyframe_points:
                        if fc.data_path == path and k.co.x == f: k.interpolation = ip
def ik_anim(r, ip='BEZIER', frames=((2, 0), (18, .12), (33, -.08), (46, .05))):
    for f, a in frames: key(r, H, "location", (a, a / 2, abs(a) * 1.5 + .02), f, ip); key(r, H, "rotation_euler", (a * 3, a, -a * 2), f, ip) if r.pose.bones[H].rotation_mode not in ("QUATERNION", "AXIS_ANGLE") else None
def fk_anim(r, ip='BEZIER'):
    for f, a in ((2, .1), (18, .6), (33, .2), (46, .8)):
        for i, n in enumerate(FKC): key(r, n, "rotation_euler", (0.2 * a, .1 * a, a * (.5 if i == 0 else .9)) , f, ip) if rp(r.pose.bones[n]) == "rotation_euler" else key(r, n, "rotation_quaternion", Quaternion((.3, .2, 1), a * .6), f, ip)
def par(space):
    O.LAST.clear()
    try: return list(bpy.ops.bfa_rig.switch_parent('EXEC_DEFAULT', True, space=space))[0]
    except RuntimeError as e: return "ERROR " + str(e).strip()
def spaces(r):
    r.data.bones.active = r.data.bones[H]
    return [i[0] for i in O._space_items(None, bpy.context)]
def report(name, r, F, a, res):
    b = film(r, S); st = [gap(b[x], b[x + .5])[0] for x in S if x + .5 in b and F - 1 < x < 33]
    print("RFKIT", name, res[:170].replace("\n", " "), "| before (whole frames)", gaps(a, b, lambda x: x <= F - 1 and x == int(x)), "half frames", gaps(a, b, lambda x: x <= F - 1), "F", gaps(a, b, lambda x: x == F), "largest half-frame step after F %.1f" % max(st[2:]))
r = new(); sp = spaces(r); print("spaces", sp, "mode", [r.pose.bones[n].rotation_mode for n in FKC + [H]], "switch", O.switch_info(*O.active_part(bpy.context))[1:])
for ip in ("BOUNCE", "ELASTIC", "SINE"):
    r = new(); switch('IK', keying='NEVER'); ik_anim(r, ip); fr(24); a = film(r, S); report("parent cut " + ip, r, 24, a, par(sp[2]))
    r = new(); switch('FK', keying='NEVER'); fk_anim(r, ip); fr(24); a = film(r, S); report("to IK cut " + ip, r, 24, a, switch('IK'))
    r = new(); switch('IK', keying='NEVER'); ik_anim(r); fk_anim(r, ip)
    sw = O.switch_info(*O.active_part(bpy.context)); sw[0][sw[1][2:-2]] = type(sw[0][sw[1][2:-2]])(sw[3]); up(r)
    fr(24); a = film(r, S); report("to FK cut " + ip, r, 24, a, switch('FK'))
def refused(name, setup, op):
    r = new(); switch('IK', keying='NEVER'); ik_anim(r); fr(24); setup(r); c = curves(r); s = snap(r); res = op()
    print("RFKIT", name, res[:200].replace("\n", " "), "| unchanged", c == curves(r), "%.4f mm" % gap(s, snap(r))[0])
def twin(r): o = r.copy(); bpy.context.collection.objects.link(o)
def near(r):
    key(r, H, "location", (0, 0, .1), 23.004)
def nla(r):
    act = r.animation_data.action; t = r.animation_data.nla_tracks.new(); b = bpy.data.actions.new("other"); 
    p = r.pose.bones["fk_hand.L"]; r.animation_data.action = b; p.keyframe_insert("scale", frame=1); st = t.strips.new("s", 1, b)
    r.animation_data.action = act; r.animation_data.action_slot = act.slots[0]; r.animation_data.action_blend_type = 'ADD'
def stretch(r): bpy.context.scene.render.frame_map_old, bpy.context.scene.render.frame_map_new = 100, 50
for n, f in (("shared slot", twin), ("near key", near), ("NLA add", nla), ("time stretching", stretch)):
    refused(n + " parent", f, lambda: par(sp[2]))
    refused(n + " to FK", f, lambda: switch('FK'))
# merging parent switches with an own hand key on the later F-1
r = new(); switch('IK', keying='NEVER'); ik_anim(r); fr(36); par(sp[2]); a0 = film(r, S)
fr(35); p = r.pose.bones[H]; p.location.x += .1; p.keyframe_insert("location", frame=35)
for f in range(3):
    O.find_curve(r, (p.path_from_id() + ".location", f)).keyframe_points[O.key_index(O.find_curve(r, (p.path_from_id() + ".location", f)), 35)].type = 'KEYFRAME'
fr(24); a = film(r, S); res = par(sp[2]); b = film(r, S)
print("RFKIT merge over own hand key", res, "at 35", gaps(a, b, lambda x: x == 35), "from 36", gaps(a, b, lambda x: x >= 36), "before 24", gaps(a, b, lambda x: x <= 23))
# is the consent for a jump remembered by the next ordinary button press?
r = new(); sw = O.switch_info(*O.active_part(bpy.context)); fk_anim(r); fr(24)
def half(): sw = O.switch_info(*O.active_part(bpy.context)); r.pose.bones[H].location = (.1, 0, .2); sw[0][sw[1][2:-2]] = .5; up(r)
def press(**k): # like a panel button: only the properties the button sets
    O.LAST.clear(); s = snap(r); x = bpy.ops.bfa_rig.switch_ikfk('EXEC_DEFAULT', True, mode='FK', **k); return list(x)[0], O.LAST.get("op"), "arm moved %.1f mm" % gap(s, snap(r))[0]
half(); print("RFKIT half blend, ordinary button:", press()); half(); print("RFKIT half blend, anyway button:", press(allow_jump=True)); half(); print("RFKIT half blend, ordinary button after it:", press())
# dense keys
import cProfile, pstats
for op in ("to IK", "parent"):
  for easy in (False, True):
    r = new(); switch('FK' if op == "to IK" else 'IK', keying='NEVER')
    n = H; q = r.pose.bones[n]; q.keyframe_insert("location", frame=0); q.keyframe_insert("rotation_euler", frame=0) if rp(q) == "rotation_euler" else None
    for fc in [O.find_curve(r, (q.path_from_id() + "." + c, i)) for c in ("location", "rotation_euler") for i in range(3)]:
        if fc:
            fc.keyframe_points.add(4999)
            for i, k in enumerate(fc.keyframe_points): k.co = (i, math.sin(i / 9) * .05); k.interpolation = 'SINE' if i % 2 and easy else 'BEZIER'
            fc.update()
    fr(2500); t = time.time(); pr = cProfile.Profile(); pr.enable(); res = switch('IK') if op == "to IK" else bpy.ops.bfa_rig.switch_parent('EXEC_DEFAULT', True, space=sp[2], convert_later=False)
    print("RFKIT dense", op, "half the keys eased" if easy else "all Bezier", res, "%.2f s" % (time.time() - t)); pr.disable(); pstats.Stats(pr).sort_stats("tottime").print_stats(4)
