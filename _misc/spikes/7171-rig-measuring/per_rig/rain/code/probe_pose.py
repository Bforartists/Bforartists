"""live audit probe: apply one nudge (rotate or translate a control) in a chosen switch state, evaluate, report what the deform bones and meshes do. Restores everything (file is never saved)."""
import bpy, sys, json, time, math
import numpy as np
from mathutils import Matrix, Euler, Quaternion, Vector
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None)
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/out/"
spec = json.load(open(sys.argv[sys.argv.index("--")+1]))
meta = json.load(open("D:/bfa_spikes_work/7171-measure/results/heldF_rain.json"))["meta"]
DEF = [d["name"] for d in meta["deform"]]
pb = rig.pose.bones
vl = bpy.context.view_layer
meshes = [bpy.data.objects[n] for n in spec["meshes"]]
def ev():
    vl.update(); dg = bpy.context.evaluated_depsgraph_get()
    e = rig.evaluated_get(dg); n = len(e.pose.bones); buf = np.empty(n*16, np.float32); e.pose.bones.foreach_get("matrix", buf)
    M = buf.reshape(n,4,4).transpose(0,2,1).astype(np.float64)
    W = np.array(rig.matrix_world)
    idx = [rig.pose.bones.find(nm) for nm in DEF] if False else [list(pb.keys()).index(nm) for nm in DEF]
    Md = M[idx]; H = Md[:,:3,3]@W[:3,:3].T+W[:3,3]; R = Md[:,:3,:3]; R = R/np.maximum(np.linalg.norm(R,axis=1),1e-12)[:,None,:]
    V = []
    for o in meshes:
        oe = o.evaluated_get(dg); me = oe.data; a = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get("co", a); V.append(a.reshape(-1,3).copy())
    return M, H, R, V
def rotang(Ra, Rb):
    Rd = np.einsum('nij,nkj->nik', Ra, Rb); tr = Rd[:,0,0]+Rd[:,1,1]+Rd[:,2,2]; return np.arccos(np.clip((tr-1)/2,-1,1))
def setprops(d):
    old = {}
    for k,v in d.items():
        owner, prop = k.split("|"); old[k] = pb[owner][prop]; pb[owner][prop] = v
    rig.update_tag(); return old
def nudge(bone, kind, axis, amt):
    p = pb[bone]; saved = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle))
    if kind == "rot":
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ Quaternion(Vector([1.0 if j==axis else 0.0 for j in range(3)]), amt)
        elif p.rotation_mode == 'AXIS_ANGLE': raise RuntimeError("axis angle")
        else:
            e0 = p.rotation_euler; R = e0.to_matrix() @ Matrix.Rotation(amt, 3, 'XYZ'[axis]); p.rotation_euler = R.to_euler(e0.order, e0)
    else:
        l = list(p.location); l[axis] += amt; p.location = l
    return saved
def restore(bone, s):
    p = pb[bone]; p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle = s
res = []
t0 = time.time()
for st in spec["states"]:
    old = setprops(st["props"])
    M0, H0, R0, V0 = ev()
    for ex in st["exps"]:
        for ax in ex.get("axes", [0,1,2]):
            s = nudge(ex["bone"], ex["kind"], ax, ex["amt"]); M1, H1, R1, V1 = ev(); restore(ex["bone"], s)
            d = np.linalg.norm(H1-H0, axis=1); a = rotang(R1, R0)
            row = dict(state=st["name"], bone=ex["bone"], kind=ex["kind"], axis=ax, amt=ex["amt"], n_def_moved=int(((d>1e-4)|(a>1e-3)).sum()), n_def=len(DEF),
                       n_all_moved=int((np.abs(M1[:,:3,:]-M0[:,:3,:]).max(axis=(1,2))>1e-4).sum()),
                       watch={w: (round(float(d[DEF.index(w)]),4), round(float(a[DEF.index(w)]/abs(ex["amt"])),3)) for w in spec["watch"] if w in DEF},
                       mesh={})
            if ex["kind"]=="loc": row["n_rigid"]=int((np.abs(d/abs(ex["amt"])/1.0-1)<0.1).sum())
            for o, va, vb in zip(meshes, V0, V1):
                dv = np.linalg.norm(vb-va, axis=1); mv = dv>1e-3
                row["mesh"][o.name] = dict(frac_moved=round(float(mv.mean()),3), max_mm=round(float(dv.max()*1000),1), z_lo=round(float(va[mv,2].min()),2) if mv.any() else None, z_hi=round(float(va[mv,2].max()),2) if mv.any() else None)
            res.append(row)
    for k,v in old.items():
        owner, prop = k.split("|"); pb[owner][prop] = v
    rig.update_tag(); ev()
json.dump(res, open(OUT+spec["out"], "w"), indent=1)
print("done", len(res), "rows", time.time()-t0)
