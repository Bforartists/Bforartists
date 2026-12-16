"""REVIEW: open a file saved by r_contact.py WITHOUT the puppet tool and play frames 1-40: does the baked hold survive in the file alone? bforartists -b saved.blend --python r_play.py -- <contact.json> <armature> <bone> <end head|tail>"""
import bpy, sys, json, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; res = json.load(open(A[0])); ob = bpy.data.objects[A[1]]; bn = A[2]; end = A[3]; sc = bpy.context.scene
ad = ob.animation_data; info = dict(nla=[(t.name, bool(t.mute), len(t.strips)) for t in ad.nla_tracks] if ad else [], action=ad.action.name if ad and ad.action else None)
P = {}
for f in range(1, 41):
    sc.frame_set(f); bpy.context.view_layer.update(); pb = ob.pose.bones[bn]; Mw = np.array(ob.matrix_world); h = np.array(pb.tail if end == "tail" else pb.head); P[f] = Mw[:3, :3] @ h + Mw[:3, 3]
slip = max(float(np.linalg.norm(P[f] - P[10]) * 1e3) for f in range(10, 30))
vsA = max(float(np.linalg.norm(P[f] - np.array(res["A_series"][str(f)])) * 1e3) for f in range(1, 41))
out = dict(info=info, file_only_slip_mm=round(slip, 2), file_only_vs_live_max_mm=round(vsA, 2)); print("PLAY", json.dumps(out))
