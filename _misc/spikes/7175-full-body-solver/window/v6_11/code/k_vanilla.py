"""k_vanilla.py (V611 pfix_keys): run in a BACKGROUND Bforartists WITHOUT the tool (--factory-startup, no add-on, no handler): how does a saved shot play in plain Blender?
  bforartists -b <file.blend> --python k_vanilla.py -- <map.json> <out.json> <a-b> <ctrls.json (list of control bone names)> [mute]
Writes json: samples {frame: world position of every joint of the map}, ctrl {frame: {bone: [location(3), quaternion(4), euler(3), scale(3)]}}, obprops {name: value} (the custom properties of the armature object),
layer {action name: last key frame}. Same joint reading as anim_measure.py (puppet.Rig on the map); nothing is written to the file."""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]; MAP, OUTP = A[0], A[1]
a_, b_ = (int(x) for x in A[2].split("-")); CT = json.load(open(A[3])) if len(A) > 3 else []
if len(A) > 4 and A[4] == "mute":   # as anim_measure.py: the mixamo test file's skeleton is driven by COPY_TRANSFORMS constraints that the tool mutes while it runs; plain Blender would show the constraints, not the keys
    for pbm_ in [o_ for o_ in bpy.data.objects if o_.type == "ARMATURE"][0].pose.bones:
        for cm_ in pbm_.constraints: cm_.mute = True
R = pp.Rig(MAP, os.path.join(os.path.dirname(OUTP), "tmp_measure")); sc = bpy.context.scene; ob = R.ob
S = {}; C = {}
for f in range(a_, b_ + 1):
    sc.frame_set(f); bpy.context.view_layer.update(); R.rebind(); S[f] = R.to_world(R.joint_world()[0]).tolist()
    C[f] = {b: list(ob.pose.bones[b].location) + list(ob.pose.bones[b].rotation_quaternion) + list(ob.pose.bones[b].rotation_euler) + list(ob.pose.bones[b].scale) for b in CT if b in ob.pose.bones}
props = {k: (ob[k] if isinstance(ob[k], (int, float, str)) else str(ob[k])) for k in ob.keys()}
lay = {}
for t in (ob.animation_data.nla_tracks if ob.animation_data else []):
    for s in t.strips:
        mx = None; n = 0
        try:
            for l in s.action.layers:
                for st in l.strips:
                    for cb in st.channelbags:
                        for fc in cb.fcurves:
                            for k in fc.keyframe_points: mx = k.co.x if mx is None else max(mx, k.co.x); n += 1
        except Exception: pass
        lay[t.name] = dict(last_key=mx, keys=n, muted=bool(t.mute))
json.dump(dict(names=list(R.S.names), samples=S, ctrl=C, obprops=props, layer=lay), open(OUTP, "w"), default=str)
print("KVANILLA| done", a_, b_, len(S), "frames", flush=True)
