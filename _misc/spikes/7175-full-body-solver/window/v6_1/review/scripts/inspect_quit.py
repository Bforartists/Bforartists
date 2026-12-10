"""REVIEW v6.1, round trip: what the animator's v6.0 tentacle session left (quit.blend, a copy). No add-on. -- <out> <label>"""
import sys, os, json, math
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; OUT, LAB = A[0], A[1]; os.makedirs(OUT, exist_ok=True)
ob = bpy.data.objects["PLAIN ARMATURE T12"]; ad = ob.animation_data; sc = bpy.context.scene
info = dict(label=LAB, action=ad.action.name if ad.action else None, blend=ad.action_blend_type, influence=ad.action_influence,
            tracks=[dict(name=t.name, mute=t.mute, solo=t.is_solo, lock=t.lock, strips=[dict(name=s.name, action=s.action.name if s.action else None, a=s.frame_start, b=s.frame_end, blend=s.blend_type, extra=s.extrapolation, infl=s.influence, mute=s.mute) for s in t.strips]) for t in ad.nla_tracks],
            props={k: (str(ob[k])[:400]) for k in ob.keys()}, frame=sc.frame_current, range=(sc.frame_start, sc.frame_end))
def fcs(act):
    out = []
    for lay in act.layers:
        for st in lay.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out
keys = {}
for fc in fcs(ad.action):
    k = "%s[%d]" % (fc.data_path, fc.array_index); keys[k] = [(round(p.co.x, 2), round(p.co.y, 4), p.type) for p in fc.keyframe_points]
info["animator_keys"] = {k: v for k, v in keys.items() if "rotation" in k or "contact" in k or "location" in k}
fr_all = sorted({f for v in keys.values() for f, _, _ in v})
info["animator_key_frames"] = fr_all
info["key_types"] = {}
for v in keys.values():
    for f, _, t in v: info["key_types"][t] = info["key_types"].get(t, 0) + 1
lay = [t for t in ad.nla_tracks if "Puppet" in t.name]
if lay and lay[0].strips and lay[0].strips[0].action:
    la = lay[0].strips[0].action; lk = {}
    for fc in fcs(la): lk["%s[%d]" % (fc.data_path, fc.array_index)] = [(round(p.co.x, 2), round(p.co.y, 4)) for p in fc.keyframe_points]
    info["layer_curves"] = len(lk); info["layer_frames"] = sorted({f for v in lk.values() for f, _ in v})
    nonneutral_end = 0
    for k, v in lk.items():
        neutral = 1.0 if ("rotation_quaternion[0]" in k or "scale" in k) else 0.0
        if v and abs(v[-1][1] - neutral) > 1e-4: nonneutral_end += 1
    info["layer_curves_ending_off_neutral"] = nonneutral_end
def tips():
    bpy.context.view_layer.update(); M = np.array(ob.matrix_world)
    return np.array([(M @ np.append(np.array(pb.tail), 1))[:3] for pb in ob.pose.bones if pb.name.startswith("t")])
rows = []
frames = [f / 4 for f in range(4, 61 * 4)]
def series():
    out = []
    for f in frames: sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f)); out.append(tips())
    return np.array(out)
S_on = series()
for t in lay: t.mute = True
S_off = series()
for t in lay: t.mute = False
d = np.linalg.norm(S_on - S_off, axis=2).max(1) * 1e3
info["layer_effect_mm_per_frame"] = {str(f): round(float(x), 1) for f, x in zip(frames, d) if x > 0.5}
# jumps between neighbouring quarter frames (what a scrub shows), with the layer as stored
st = np.linalg.norm(np.diff(S_on, axis=0), axis=2).max(1) * 1e3; st0 = np.linalg.norm(np.diff(S_off, axis=0), axis=2).max(1) * 1e3
info["largest_quarter_frame_steps_with_layer"] = sorted([(round(float(x), 1), frames[i], frames[i + 1], round(float(st0[i]), 1)) for i, x in enumerate(st)], reverse=True)[:12]
json.dump(info, open(os.path.join(OUT, "quit_%s.json" % LAB), "w"), indent=1, default=str)
print("QUIT", LAB, json.dumps({k: info[k] for k in ("action", "blend", "tracks", "key_types", "animator_key_frames")}, default=str))
print("QUIT layer", info.get("layer_curves"), info.get("layer_frames"), "off-neutral ends", info.get("layer_curves_ending_off_neutral"))
print("QUIT layer effect", info["layer_effect_mm_per_frame"])
print("QUIT steps", info["largest_quarter_frame_steps_with_layer"])
print("QUIT contact", {k: v for k, v in keys.items() if "contact" in k})
