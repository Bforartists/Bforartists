import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 50
rig = new_armature("Rig", 1); pb = rig.pose.bones["b0"]; rig.animation_data_create(); ad = rig.animation_data
P = lambda a: 'pose.bones["b0"].' + a
def stack(base_curves, lay_curves, blend='COMBINE', infl=1.0):
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    ad.action = None
    b, bs = make_action("b", rig, base_curves); l, ls = make_action("l", rig, lay_curves)
    add_strip(ad, b, bs); tr, st = add_strip(ad, l, ls, blend=blend, influence=infl, name="L")
    return tr, st, l, ls
def qc(path, q): return {(path, i): q[i] for i in range(4)}
Qs = lambda ax, a: tuple(Quaternion(ax, a))

print("== 1. quaternion Combine: long-way keys (rotation 6.0 rad = w negative) at influence 0.5")
base = qc(P("rotation_quaternion"), (1,0,0,0))
for ang in (1.0, 6.0):
    stack(base, qc(P("rotation_quaternion"), Qs((1,0,0), ang)), 'COMBINE', 0.5); ev(10)
    got = Quaternion(pb.rotation_quaternion).normalized(); a = 2*math.acos(min(1, abs(got.w))) * (1 if got.x >= 0 else -1)
    print("  layer key %.1f rad (w=%.3f), infl 0.5 -> result angle about X = %.3f rad ; naive half = %.3f ; shortest-path half = %.3f" % (ang, math.cos(ang/2), a, ang/2, (ang-2*math.pi)/2 if ang > math.pi else ang/2))
print("== 1b. same, keyed as the negated quaternion (identical rotation, other sign)")
q = Quaternion((1,0,0), 1.0); stack(base, qc(P("rotation_quaternion"), tuple(-x for x in q)), 'COMBINE', 0.5); ev(10)
got = Quaternion(pb.rotation_quaternion).normalized(); print("  -q key at infl 0.5 -> angle %.3f rad (expected 0.5 if sign were ignored)" % (2*math.acos(min(1, abs(got.w)))))
print("== 1c. Replace between q and -q at 0.5 (same rotation, lerp passes through zero)")
stack(qc(P("rotation_quaternion"), tuple(Quaternion((1,0,0),1.0))), qc(P("rotation_quaternion"), tuple(-x for x in Quaternion((1,0,0),1.0))), 'REPLACE', 0.5); ev(10)
print("  raw quaternion", [round(x,4) for x in pb.rotation_quaternion], " matrix_basis rotation identity? ", round(sum(abs(a-b) for a,b in zip(pb.matrix_basis.to_3x3()[0], (1,0,0))),3))

print("== 2. scale at zero")
tr, st, l, ls = stack(qc(P("scale")[:0] or P("scale"), (1,1,1,0))[:0] if False else {(P("scale"), i): 2.0 for i in range(3)}, {(P("scale"), i): 0.0 for i in range(3)}, 'COMBINE', 0.5); ev(10)
print("  Combine layer scale 0.0 at infl 0.5 over base 2.0 -> %s (formula lower*pow(0/1,0.5)=0)" % [round(x,3) for x in pb.scale])
tr, st, l, ls = stack({(P("scale"), i): 0.0 for i in range(3)}, {(P("scale"), i): 1.0 for i in range(3)}, 'COMBINE', 1.0); ev(10)
print("  base scale 0 + Combine layer 1.0 ->", [round(x,3) for x in pb.scale])
# keying through lower=0
for t in ad.nla_tracks: t.select = False; [setattr(s,'select',False) for s in t.strips]
ad.nla_tracks.active = tr; tr.select = True; st.select = True
ad.use_tweak_mode = True; ev(10); pb.scale = (2.0, 2.0, 2.0)
ok = pb.keyframe_insert("scale", frame=10); ev(10)
print("  tweak, wanted scale 2 while stack-below scale is 0: keyframe_insert ->", ok, "result", [round(x,3) for x in pb.scale], "(no solution: 0 * x = 2)")
ad.use_tweak_mode = False
ad.action = None

print("== 3. rotation mode mismatch: bone in XYZ mode, base keys Euler, layer keys quaternion")
pb.rotation_mode = 'XYZ'
tr, st, l, ls = stack({(P("rotation_euler"), i): v for i, v in enumerate((0.3, 0, 0))}, qc(P("rotation_quaternion"), Qs((0,0,1), 1.0)), 'COMBINE', 1.0); ev(10)
print("  euler", [round(x,3) for x in pb.rotation_euler], "quat", [round(x,3) for x in pb.rotation_quaternion], "| bone matrix Z rotation present?", round(pb.matrix_basis.to_euler().z, 3), "(0.0 = quaternion layer is ignored while mode is XYZ)")
print("  Same layer made in Euler mode would be a different channel; layers must key the bone's current rotation_mode; changing the mode needs both clips converted")
pb.rotation_mode = 'QUATERNION'

print("== 4. 'action in use' states")
tr, st, l, ls = stack({(P("location"), i): 1.0 for i in range(3)}, {(P("location"), i): 0.0 for i in range(3)}, 'COMBINE', 1.0)
attempt("assign an action that is used by an NLA strip as the active action (not tweak)", lambda: (setattr(ad, "action", l), ad.action_slot and None))
print("   ad.action now:", ad.action and ad.action.name, "| strip still there:", [t.strips[0].action.name for t in ad.nla_tracks])
ad.action = None
for t in ad.nla_tracks: t.select = False; [setattr(s,'select',False) for s in t.strips]
ad.nla_tracks.active = tr; tr.select = True; st.select = True
print("  enter tweak:", (setattr(ad, "use_tweak_mode", True), ad.use_tweak_mode)[1], "| ad.action", ad.action and ad.action.name)
other, os_ = make_action("other", rig, {(P("location"), 0): 3.0})
attempt("change ad.action while in tweak mode", lambda: setattr(ad, "action", other))
attempt("remove the tweaked track while tweaking", lambda: ad.nla_tracks.remove(tr))
attempt("remove the tweaked strip while tweaking", lambda: tr.strips.remove(st))
attempt("change strip.action of the tweaked strip", lambda: setattr(st, "action", other))
attempt("blend_type change of tweaked strip", lambda: setattr(st, "blend_type", 'ADD'))
attempt("bpy.data.actions.remove(tweaked action)", lambda: bpy.data.actions.remove(l))
print("  tweak still on:", ad.use_tweak_mode)
ad.use_tweak_mode = False

print("== 5. linked data: link an action from another .blend, use it in a strip, tweak and key")
src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "t8_lib.blend")
libact, libslot = make_action("LibAct", rig, {(P("location"), i): 0.0 for i in range(3)}); libact.use_fake_user = True
bpy.data.libraries.write(src, {libact}, fake_user=True)
bpy.data.actions.remove(libact)
with bpy.data.libraries.load(src, link=True) as (data_from, data_to):
    data_to.actions = ["LibAct"]
la = data_to.actions[0]
print("  linked action:", la.name, "library:", la.library and os.path.basename(la.library.filepath), "is_editable:", la.is_editable)
for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
ad.use_tweak_mode = False
b, bs = make_action("b2", rig, {(P("location"), i): 1.0 for i in range(3)}); add_strip(ad, b, bs)
tr = ad.nla_tracks.new(); ls_ = tr.strips.new("lnk", 1, la)
print("  strip with linked action: slot", ls_.action_slot and ls_.action_slot.identifier)
for t in ad.nla_tracks: t.select = False
ad.nla_tracks.active = tr; tr.select = True; ls_.select = True
try:
    ad.use_tweak_mode = True; print("  tweak mode on linked action ->", ad.use_tweak_mode)
    pb.location = (9, 9, 9); print("  keyframe_insert on linked action ->", pb.keyframe_insert("location", frame=5))
except Exception as e:
    print("REFUSED", repr(str(e))[:200])
ad.use_tweak_mode = False
