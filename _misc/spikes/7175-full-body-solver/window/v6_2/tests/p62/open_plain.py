"""V62: a saved file opened WITHOUT the add-on (plain Bforartists): does it show the hold? (copy of review/scripts/open61.py) -- <out> <label> <bone> <head|tail> <a> <e>"""
import sys, os, json
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; OUT, LAB, BONE, END, a, e = A[0], A[1], A[2], A[3], int(A[4]), int(A[5])
ob = [o for o in bpy.data.objects if o.type == 'ARMATURE' and BONE in o.pose.bones][0]; sc = bpy.context.scene
def p(f):
    sc.frame_set(int(f), subframe=f - int(f)); pb = ob.pose.bones[BONE]; return np.array(ob.matrix_world @ (pb.tail if END == "tail" else pb.head))
pl = p(a); fr = [a + 0.25 * k for k in range(4 * (e - a) + 1)]
w = max(float(np.linalg.norm(p(f) - pl) * 1e3) for f in fr)
ad = ob.animation_data
res = dict(label=LAB, hold_max_mm=round(w, 3), tracks=[(t.name, t.mute) for t in ad.nla_tracks], blend=ad.action_blend_type, props=[k for k in ob.keys()], handlers=len(bpy.app.handlers.frame_change_post))
print("OPEN61", json.dumps(res)); os.makedirs(OUT, exist_ok=True); json.dump(res, open(os.path.join(OUT, "open_%s.json" % LAB), "w"), indent=1)
