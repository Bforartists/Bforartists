"""Reviewer probe: does the 'IK end' verdict on chest/head follow the spine's curvature?
-- <rigkey> <out json> <pose bone> <axis> <a0> <a1> <n> [<pose bone2> <axis2> ...]
For each angle a in linspace(a0, a1, n): rotate <pose bone> by a about its local <axis> (state = file default, no switch states),
collect the frozen measurer's responses for chest and head only (default steps), run its analyse(), record:
 - is chest / head an ik_end, the chain projections used by the detector,
 - spine pitch (lean of each DEF-spine bone in the Y/Z plane, deg) in that pose.
Nothing saved."""
import bpy, sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import rigload, numpy as np
import measure_frozen as M
from mathutils import Quaternion, Vector, Matrix

a = rigload.args(); key, outp = a[0], a[1]; specs = a[2:]
rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
vl = bpy.context.view_layer
SP = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005", "DEF-spine.006"]

def pitch():
    vl.update(); out = []
    for n in SP:
        p = rig.pose.bones[n]; v = (p.tail - p.head).normalized(); out.append(round(math.degrees(math.atan2(v.y, v.z)), 2))
    return out

def chain_info(meta, arrays, ana, ctrl):
    """recompute the detector's chain projection for every loc response of ctrl (own code, same rule as frozen lines 576-593)"""
    D = meta["deform"]; names = [d["name"] for d in D]; dparent = [d["parent"] for d in D]; eps_r, eps_t = meta["eps_r"], meta["eps_t"]
    res = []
    for ri, r in enumerate(meta["responses"]):
        if r["ctrl"] != ctrl or r["kind"] != "loc": continue
        rot = arrays["rot"][ri].astype(float); dp = arrays["dpos"][ri].astype(float); ang = np.linalg.norm(rot, axis=1); disp = np.linalg.norm(dp, axis=1)
        ratio = disp / (r["step"] * meta["rig_scale"]); moved = (ang > eps_r) | (disp > eps_t)
        best = None
        for e in np.where(moved)[0]:
            chain = []; p = dparent[e]
            while p >= 0 and ang[p] > eps_r * 5 and len(chain) < 6: chain.append(p); p = dparent[p]
            if len(chain) < 2: continue
            if not (ratio[e] >= 0.5 and ratio[chain[-1]] < 0.2): continue
            rv = rot[chain]; pa = np.linalg.svd(rv, full_matrices=False)[2][0]; proj = rv @ pa
            big = np.abs(proj) > 0.2 * np.abs(proj).max(); opp = bool(proj[big].max() > 0 > proj[big].min())
            if best is None or len(chain) > len(best["chain"]):
                best = dict(axis=r["axis"], end=names[e], chain=[names[c] for c in chain], proj=[round(float(x), 4) for x in proj], opposite=opp)
        res.append(best)
    return res

S = {p.name: (tuple(p.rotation_quaternion), tuple(p.rotation_euler)) for p in rig.pose.bones}
out = []
i = 0
while i < len(specs):
    bone, axis, a0, a1, n = specs[i], int(specs[i + 1]), float(specs[i + 2]), float(specs[i + 3]), int(specs[i + 4]); i += 5
    for ang in np.linspace(a0, a1, n):
        p = rig.pose.bones[bone]
        q = Quaternion(Vector([1.0 if j == axis else 0.0 for j in range(3)]), float(ang))
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(S[bone][0]) @ q
        else: p.rotation_euler = (Matrix.Rotation(0, 3, 'X') @ p.rotation_euler.to_matrix() @ q.to_matrix()).to_euler(p.rotation_euler.order)
        rig.update_tag(); vl.update()
        pt = pitch()
        meta, arrays = M.collect(rig, do_switch_states=False, only_controls={"chest", "head"}, log=lambda *x: None)
        ana = M.analyse(meta, arrays)
        ikc = sorted({x["ctrl"] for x in ana["ik_candidates"] if x["kind"] == "ik_end"})
        rec = dict(bone=bone, axis=axis, angle=round(float(ang), 4), pitch=pt, ik_end=ikc, chest=chain_info(meta, arrays, ana, "chest"), head=chain_info(meta, arrays, ana, "head"), unchanged=meta["unchanged"])
        out.append(rec)
        print("SWEEP", bone, axis, "%.3f" % ang, "ik_end", ikc, "pitch", pt, flush=True)
        p.rotation_quaternion = S[bone][0]; p.rotation_euler = S[bone][1]; rig.update_tag(); vl.update()
json.dump(out, open(outp, "w"), indent=1)
print("DONE")
