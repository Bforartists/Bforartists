"""Reviewer probe (inside Blender). -- <rigkey> <tag> <pert1> <pert2> ...
Each pert: name=op;op;...   op = rot:<bone>:<axis 0-2>:<rad>  (local, like the measurer's nudge)
                             tra:<bone>:<x>,<y>,<z>        (armature-space translation of the pose bone, world units)
                             reach:<ik bone>:<root bone>:<f> (move the IK bone along root->ik so its distance becomes f * (chain rest length))
                             prop:<bone>:<name>:<value>
'base' = no op. For every pert: apply, run the FROZEN measurer (collect + analyse, default steps), save json + npz, restore the pose.
Nothing is saved to the .blend."""
import bpy, sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import rigload, numpy as np
import measure_frozen as M
from mathutils import Matrix, Quaternion, Vector

OUT = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/review/results"
a = rigload.args(); key, tag = a[0], a[1]; perts = a[2:]
rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
vl = bpy.context.view_layer

def snap():
    s = {}
    for p in rig.pose.bones:
        s[p.name] = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale), {k: p[k] for k in p.keys() if isinstance(p[k], (int, float))})
    return s
def restore(s):
    for p in rig.pose.bones:
        l, q, e, aa, sc, pr = s[p.name]
        p.location = l; p.rotation_quaternion = q; p.rotation_euler = e; p.rotation_axis_angle = aa; p.scale = sc
        for k, v in pr.items(): p[k] = v
    rig.update_tag(); vl.update()

def rot(p, i, d):
    ax = Vector([1.0 if j == i else 0.0 for j in range(3)]); qd = Quaternion(ax, d)
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ qd
    elif p.rotation_mode == 'AXIS_ANGLE': raise RuntimeError("axis angle not handled")
    else:
        e0 = p.rotation_euler; R = e0.to_matrix() @ Matrix.Rotation(d, 3, 'XYZ'[i]); p.rotation_euler = R.to_euler(e0.order, e0)

def tra(p, d):
    vl.update(); m = p.matrix.copy(); m.translation = m.translation + Vector(d) / rig.matrix_world.to_scale()[0]; p.matrix = m; vl.update()

def apply(op):
    k = op.split(":")
    if k[0] == "rot": rot(rig.pose.bones[k[1]], int(k[2]), float(k[3]))
    elif k[0] == "tra": tra(rig.pose.bones[k[1]], [float(x) for x in k[2].split(",")])
    elif k[0] == "prop":
        p = rig.pose.bones[k[1]]; p[k[2]] = type(p[k[2]])(float(k[3]))
    elif k[0] == "reach":
        # reach:<ik bone>:<org upper>:<org lower>:<f>  -> put the IK bone at f * (rest length upper + lower) from the upper bone's head, same direction
        vl.update(); ik = rig.pose.bones[k[1]]; up = rig.pose.bones[k[2]]; lo = rig.pose.bones[k[3]]
        chain_len = up.bone.length + lo.bone.length
        h0 = up.head.copy(); h1 = ik.head.copy(); dv = h1 - h0
        print("reach", k, "rest dist/chain %.3f" % (dv.length / chain_len))
        target = h0 + dv.normalized() * (float(k[4]) * chain_len)
        m = ik.matrix.copy(); m.translation = target; ik.matrix = m; vl.update()
    else: raise RuntimeError(op)
    rig.update_tag(); vl.update()

S0 = snap()
summary = {}
for pert in perts:
    name, _, ops = pert.partition("=")
    if ops:
        for op in ops.split(";"): apply(op)
    meta, arrays = M.collect(rig)
    meta["key"] = key; meta["pert"] = pert
    ana = M.analyse(meta, arrays)
    # live state of the perturbed pose: deform bone heads (to measure bends afterwards)
    np.savez_compressed("%s/%s_%s_%s_resp.npz" % (OUT, tag, name, key), **arrays)
    json.dump(dict(meta=meta, analysis=ana), open("%s/%s_%s_%s.json" % (OUT, tag, name, key), "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
    ik = sorted({(i["ctrl"], i["state"], i["kind"]) for i in ana["ik_candidates"]})
    summary[name] = dict(ik=ik, unchanged=meta["unchanged"], evals=meta["cost"]["evaluations"])
    print("PERT", name, "unchanged", meta["unchanged"], "ik", [x for x in ik if x[2] == "ik_end"], flush=True)
    restore(S0)
json.dump(summary, open("%s/%s_%s_summary.json" % (OUT, tag, key), "w"), indent=1)
print("DONE")
