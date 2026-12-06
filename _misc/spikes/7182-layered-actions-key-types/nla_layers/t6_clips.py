import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 50
rig = new_armature("Rig", 4, chain=False)   # b0 spine, b1 arm, b2 hand, b3 leg
rig.animation_data_create(); ad = rig.animation_data
Pq = lambda b: 'pose.bones["%s"].rotation_quaternion' % b
Pl = lambda b: 'pose.bones["%s"].location' % b
Ps = lambda b: 'pose.bones["%s"].scale' % b
Q = lambda ax, a: tuple(Quaternion(ax, a))
def curves(spec):
    """spec {bone: dict(q=[(f,quat)..], l=[(f,loc)..], s=[(f,scale)...])}"""
    d = {}
    for b, s in spec.items():
        for key, path, n in (('q', Pq, 4), ('l', Pl, 3), ('s', Ps, 3)):
            if key in s:
                for i in range(n):
                    d[(path(b), i)] = [(f, v[i]) for f, v in s[key]]
    return d
def pose(b):  return rig.pose.bones[b]
def qd(a, b): return abs(Quaternion(a).normalized().dot(Quaternion(b).normalized()))
def angle(q): return 2*math.acos(min(1.0, abs(Quaternion(q).normalized().w)))

# --- base walk: full pose on all 4 bones (constant over time to keep math readable)
walk = {'b0': dict(q=[(1,Q((0,0,1),0.2)),(50,Q((0,0,1),0.2))], l=[(1,(0,0.5,0)),(50,(0,0.5,0))], s=[(1,(1,1,1)),(50,(1,1,1))]),
        'b1': dict(q=[(1,Q((0,0,1),0.5)),(50,Q((0,0,1),0.5))]),
        'b2': dict(q=[(1,Q((0,1,0),0.3)),(50,Q((0,1,0),0.3))]),
        'b3': dict(q=[(1,Q((1,0,0),0.7)),(50,Q((1,0,0),0.7))])}
walk_act, wslot = make_action("walk", rig, curves(walk))
# --- wave clip authored from REST (identity) on arm + hand only
wave = {'b1': dict(q=[(1,Q((1,0,0),1.2)),(50,Q((1,0,0),1.2))]), 'b2': dict(q=[(1,Q((0,0,1),0.4)),(50,Q((0,0,1),0.4))])}
wave_act, vslot = make_action("wave_from_rest", rig, curves(wave))
# --- wave clip authored OVER the walk pose: values already contain walk @ wave (full pose with base baked in)
over = {'b1': dict(q=[(1,tuple(Quaternion((0,0,1),0.5) @ Quaternion((1,0,0),1.2))),(50,tuple(Quaternion((0,0,1),0.5) @ Quaternion((1,0,0),1.2)))]),
        'b2': dict(q=[(1,tuple(Quaternion((0,1,0),0.3) @ Quaternion((0,0,1),0.4))),(50,tuple(Quaternion((0,1,0),0.3) @ Quaternion((0,0,1),0.4)))])}
over_act, oslot = make_action("wave_over_walk", rig, curves(over))
# --- full body clip: all four bones keyed (a salute); only arm should override
full = {'b0': dict(q=[(1,Q((0,0,1),-0.4)),(50,Q((0,0,1),-0.4))]), 'b1': dict(q=[(1,Q((1,0,0),1.5)),(50,Q((1,0,0),1.5))]),
        'b2': dict(q=[(1,Q((1,0,0),0.1)),(50,Q((1,0,0),0.1))]), 'b3': dict(q=[(1,Q((0,1,0),0.9)),(50,Q((0,1,0),0.9))])}
full_act, fslot = make_action("full_body", rig, curves(full))

def setup(clip, cslot, blend, infl=1.0):
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    add_strip(ad, walk_act, wslot, blend='REPLACE')
    return add_strip(ad, clip, cslot, blend=blend, influence=infl, name="clip")
def report(label, ok_b, expected_note):
    pass

print("== (a) clip keys only some bones (wave authored from rest on arm+hand), over the walk")
for blend in ('REPLACE','COMBINE','ADD'):
    setup(wave_act, vslot, blend); ev(10)
    arm = tuple(pose('b1').rotation_quaternion); hand = tuple(pose('b2').rotation_quaternion)
    want_arm = tuple(Quaternion((0,0,1),0.5) @ Quaternion((1,0,0),1.2))
    print("  %-8s arm |q|=%.3f angle-error vs walk@wave=%s | untouched spine/leg stay walk: %s %s" % (blend, Quaternion(arm).magnitude,
        round(math.degrees(2*math.acos(min(1,qd(arm, want_arm)))),2),
        qd(pose('b0').rotation_quaternion, Q((0,0,1),0.2)) > 0.9999, qd(pose('b3').rotation_quaternion, Q((1,0,0),0.7)) > 0.9999),
        "| arm quat", [round(x,3) for x in arm])
print("   (wave on top of walk wanted = walk @ wave. REPLACE drops the walk arm swing, ADD adds raw components so |q|!=1)")

print("== (a2) the clip made OVER the walk (values contain walk) put on top")
for blend in ('REPLACE','COMBINE','ADD'):
    setup(over_act, oslot, blend); ev(10)
    want = Quaternion((0,0,1),0.5) @ Quaternion((1,0,0),1.2)
    arm = pose('b1').rotation_quaternion
    print("  %-8s arm angle-error vs intended (walk@wave) = %.2f deg  (COMBINE doubles the walk part)" % (blend, math.degrees(2*math.acos(min(1,qd(arm, want))))))

print("== (b) full-body clip should override only the arm")
for blend in ('REPLACE',):
    setup(full_act, fslot, blend); ev(10)
    print("  REPLACE, whole clip: spine moved?", qd(pose('b0').rotation_quaternion, Q((0,0,1),0.2)) < 0.9999, "leg moved?", qd(pose('b3').rotation_quaternion, Q((1,0,0),0.7)) < 0.9999, "(whole body is replaced)")
    # mask by muting F-curves of the bones to leave out
    cb = full_act.layers[0].strips[0].channelbag(fslot)
    for fc in cb.fcurves:
        fc.mute = not (fc.data_path.startswith('pose.bones["b1"]'))
    ev(11); ev(10)
    print("  REPLACE with F-Curves of b0,b2,b3 muted (mask): spine stays walk:", qd(pose('b0').rotation_quaternion, Q((0,0,1),0.2)) > 0.9999,
          "leg stays walk:", qd(pose('b3').rotation_quaternion, Q((1,0,0),0.7)) > 0.9999, "arm == clip:", qd(pose('b1').rotation_quaternion, Q((1,0,0),1.5)) > 0.9999)
    for fc in cb.fcurves: fc.mute = False
    for infl in (0.5,):
        set_influence(ad.nla_tracks[1].strips[0], infl); ev(11); ev(10)
        a = pose('b1').rotation_quaternion
        print("  REPLACE infl=0.5 arm quat", [round(x,3) for x in a], "|q|=%.3f" % Quaternion(a).magnitude, "(component lerp, not slerp; |q|<1 until the pose evaluation normalises)")

print("== (c) additive offset clip (breathing: small offsets from rest, quaternion + location + scale ratio)")
breath = {'b0': dict(q=[(1,Q((1,0,0),0.05)),(50,Q((1,0,0),0.05))], l=[(1,(0,0,0.02)),(50,(0,0,0.02))], s=[(1,(1.05,1.05,1.05)),(50,(1.05,1.05,1.05))])}
bact, bslot = make_action("breath", rig, curves(breath))
for blend in ('COMBINE','ADD'):
    setup(bact, bslot, blend); ev(10)
    p = pose('b0')
    print("  %-8s b0 loc %s (walk 0,0.5,0 + 0,0,0.02)  scale %s (walk 1 * 1.05 = 1.05)  quat |q|=%.3f angle-err %.3f deg" % (blend, [round(x,3) for x in p.location], [round(x,3) for x in p.scale],
        Quaternion(p.rotation_quaternion).magnitude, math.degrees(2*math.acos(min(1, qd(p.rotation_quaternion, Quaternion((0,0,1),0.2) @ Quaternion((1,0,0),0.05)))))))

print("== (d) convert a full-pose clip (authored over a reference pose R) into an offset clip, in plain Python")
R = {'b1': Quaternion((0,0,1),0.9)}; C = {'b1': Quaternion((0,0,1),0.9) @ Quaternion((1,0,0),0.8)}   # clip frame value, authored over R
ref_act, rslot = make_action("ref", rig, curves({'b1': dict(q=[(1,tuple(R['b1'])),(50,tuple(R['b1']))])}))
clip_act, cslot = make_action("clip_full", rig, curves({'b1': dict(q=[(1,tuple(C['b1'])),(50,tuple(C['b1']))])}))
def make_offset_action(clip, slot, refvals):   # refvals {bone: Quaternion}
    off = bpy.data.actions.new(clip.name + "_offset"); s = off.slots.new(rig.id_type, rig.name)
    st = off.layers.new("L").strips.new(type='KEYFRAME'); cb = st.channelbag(s, ensure=True)
    src = clip.layers[0].strips[0].channelbag(slot)
    for bn, rq in refvals.items():
        fcs = [src.fcurves.find(Pq(bn), index=i) for i in range(4)]
        frames = sorted({int(k.co[0]) for fc in fcs for k in fc.keyframe_points})
        for f in frames:
            q = Quaternion([fc.evaluate(f) for fc in fcs]); o = rq.inverted() @ q
            for i in range(4):
                cb.fcurves.new(Pq(bn), index=i) if st.channelbag(s).fcurves.find(Pq(bn), index=i) is None else None
                st.channelbag(s).fcurves.find(Pq(bn), index=i).keyframe_points.insert(f, o[i]).interpolation = 'LINEAR'
    return off, s
off_act, off_slot = make_offset_action(clip_act, cslot, R)
for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
add_strip(ad, ref_act, rslot, blend='REPLACE'); add_strip(ad, off_act, off_slot, blend='COMBINE', name="offset")
ev(10); got = pose('b1').rotation_quaternion
print("  %s offset clip as COMBINE over R reproduces the full-pose clip: dot=%.6f" % ("PASS" if qd(got, C['b1']) > 0.99999 else "FAIL", qd(got, C['b1'])))
print("  Is there such a converter in the build? grep of scripts/ and source/ found none (see FINDINGS); the above is user Python.")
