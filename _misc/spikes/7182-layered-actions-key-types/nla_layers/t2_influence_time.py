import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
o = new_empty("O"); o.animation_data_create(); ad = o.animation_data

def fresh():
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    o.location = (0,0,0); o.scale=(1,1,1)

base, bslot = make_action("base", o, {("location",0):1.0, ("location",1):2.0, ("location",2):3.0})
ramp, rslot = make_action("ramp", o, {("location",0):[(1,0.0),(21,10.0)]})
print("== A. channels the upper strip does not key (passthrough)")
for mode in ('REPLACE','COMBINE','ADD','SUBTRACT','MULTIPLY'):
    fresh(); add_strip(ad, base, bslot); tr, st = add_strip(ad, ramp, rslot, start=1, blend=mode); ev(11)
    L = list(o.location)
    # x: base 1 with ramp 5 at frame 11 (action frame 11 -> 5.0)
    pred = {'REPLACE':5.0,'COMBINE':6.0,'ADD':6.0,'SUBTRACT':-4.0,'MULTIPLY':5.0}[mode]
    verdict("A passthrough %s (y,z must stay 2,3)" % mode, L, [pred,2.0,3.0])

print("== B. upper strip alone (no lower strip): lower value is the property default")
for kind, path, n, val, pred_by_mode in [
    ("location", "location", 3, [2,2,2], {'ADD':[2,2,2],'COMBINE':[2,2,2],'MULTIPLY':[0,0,0],'REPLACE':[2,2,2]}),
    ("scale", "scale", 3, [2,2,2], {'ADD':[3,3,3],'COMBINE':[2,2,2],'MULTIPLY':[2,2,2],'REPLACE':[2,2,2]}),
]:
    a, s = make_action("only_"+kind, o, {(path,i):val[i] for i in range(n)})
    for mode, pred in pred_by_mode.items():
        fresh(); add_strip(ad, a, s, blend=mode); ev(10)
        verdict("B %s alone %s" % (kind, mode), getattr(o, path), pred)

print("== C. time: strip start/end, scale, repeat, action_frame_start/end (REPLACE alone, ramp action frames 1..21, 0..10)")
fresh(); tr, st = add_strip(ad, ramp, rslot, start=11, blend='REPLACE')
print("   strip frame_start/end", st.frame_start, st.frame_end, "action_frame_start/end", st.action_frame_start, st.action_frame_end)
for f, pred in [(11,0.0),(21,5.0),(31,10.0)]:
    ev(f); verdict("C1 plain frame %d" % f, [o.location[0]], [pred])
st.scale = 2.0
print("   after scale=2: frame_end", st.frame_end)
for f, pred in [(11,0.0),(21,2.5),(51,10.0)]:
    ev(f); verdict("C2 scale=2 frame %d" % f, [o.location[0]], [pred])
st.scale = 1.0; st.repeat = 2.0
print("   after repeat=2: frame_end", st.frame_end)
for f, pred in [(21,5.0),(31,0.0),(41,5.0),(50,9.5)]:
    ev(f); verdict("C3 repeat=2 frame %d" % f, [o.location[0]], [pred])
st.repeat = 1.0
st.action_frame_start = 6; st.action_frame_end = 16
print("   after action frame 6..16: strip", st.frame_start, st.frame_end)
for f, pred in [(st.frame_start,2.5),(st.frame_end,7.5)]:
    ev(f); verdict("C4 action range 6..16 at timeline frame %d" % f, [o.location[0]], [pred])

print("== D. extrapolation (strip 11..31, action 0..10, lower base x=1 strip full range)")
for mode in ('REPLACE','COMBINE'):
    for ex in ('HOLD','HOLD_FORWARD','NOTHING'):
        fresh(); add_strip(ad, base, bslot, blend='REPLACE'); tr, st = add_strip(ad, ramp, rslot, start=11, blend=mode)
        st.extrapolation = ex
        res = []
        for f in (5, 45):
            ev(f); res.append(round(o.location[0], 4))
        # before strip start / after strip end
        def pred(f):
            lowx = 1.0
            if f < 11:
                held = ex == 'HOLD'; u = 0.0
            else:
                held = ex in ('HOLD','HOLD_FORWARD'); u = 10.0
            if not held: return lowx
            return u if mode=='REPLACE' else lowx + u
        verdict("D %s extrapolation=%s x at frames 5 and 45" % (mode, ex), res, [pred(5), pred(45)])

print("== E. blend_in / blend_out / influence F-curve with COMBINE (lower x=1, upper ramp strip 1..21 action 0..10; combine adds ramp)")
fresh(); add_strip(ad, base, bslot); tr, st = add_strip(ad, ramp, rslot, start=1, blend='COMBINE')
st.blend_in = 10.0; st.blend_out = 10.0
print("   blend_in/out", st.blend_in, st.blend_out, "use_animated_influence", st.use_animated_influence)
for f in (1, 6, 11, 16, 21):
    ev(f)
    ramp_v = (f-1)*0.5
    infl = 1.0
    if f <= 11: infl = (f-1)/10.0
    if f >= 11 and f > 21-10: infl = (21-f)/10.0 if f >= 11 else infl
    verdict("E blend_in/out=10 frame %d (infl %.2f)" % (f, infl), [o.location[0]], [1.0 + ramp_v*infl])
print("   animated influence key curve (keys at frame 1: 0.0, frame 21: 1.0)")
fresh(); add_strip(ad, base, bslot); tr, st = add_strip(ad, ramp, rslot, start=1, blend='COMBINE')
st.use_animated_influence = True
fc = st.fcurves[0]
fc.keyframe_points[0].co = (1, 0.0)
k = fc.keyframe_points.insert(21, 1.0); k.interpolation='LINEAR'
fc.keyframe_points[0].interpolation='LINEAR'
fc.update()
for f in (1, 11, 21):
    ev(f); infl=(f-1)/20.0
    verdict("E2 animated influence frame %d" % f, [o.location[0]], [1.0 + (f-1)*0.5*infl])

print("== F. use_auto_blend: two strips same track, overlap by moving frame_start_ui")
fresh()
a1,s1 = make_action("c1", o, {("location",0):[(1,2.0),(40,2.0)]}); a2,s2 = make_action("c2", o, {("location",0):[(1,8.0),(40,8.0)]})
tr = ad.nla_tracks.new(); st1 = tr.strips.new("s1", 1, a1); st1.action_slot = s1
st2 = tr.strips.new("s2", 41, a2); st2.action_slot = s2
print("   slots auto:", st1.action_slot and st1.action_slot.identifier, st2.action_slot and st2.action_slot.identifier)
attempt("move s2 start to 31 (overlap 10 frames)", lambda: setattr(st2, "frame_start_ui", 31.0))
print("   strips", [(s.name, s.frame_start, s.frame_end) for s in tr.strips])
for ab in (False, True):
    st2.use_auto_blend = ab
    print("   use_auto_blend", ab, "blend_in", st2.blend_in, "blend_out(s1)", st1.blend_out)
    for f in (30, 31, 36, 40, 41, 45):
        ev(f); print("     frame", f, "x =", round(o.location[0],4))
