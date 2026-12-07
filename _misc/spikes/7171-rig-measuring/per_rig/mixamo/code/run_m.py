"""Mixamo investigator runner (inside Blender). usage: -- <out tag> <fbx path> [options]
options: --module=measure_frozen --extra=<json> --objscale=0.01 --rotz=deg --rotx=deg --frame=N --fbxscale=S --anim (keep imported action; else nothing is removed)
         --noanim (remove animation data after import) --pose (apply a pose before measuring: rotate some bones, to test non-rest-pose)
Writes results/<tag>.json and <tag>_resp.npz in per_rig/mixamo/results."""
import bpy, sys, os, json, time, importlib, math, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from mathutils import Euler
a = sys.argv[sys.argv.index("--") + 1:]
tag, path = a[0], a[1]
opts = {k.split("=")[0]: (k.split("=")[1] if "=" in k else True) for k in a[2:] if k.startswith("--")}
M = importlib.import_module(opts.get("--module", "measure_frozen"))
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
kw = {}
if "--fbxscale" in opts: kw["global_scale"] = float(opts["--fbxscale"])
t0 = time.perf_counter()
bpy.ops.wm.fbx_import(filepath=path, **kw)
bpy.context.view_layer.update()
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
arms.sort(key=lambda o: (-sum(b.use_deform for b in o.data.bones), -len(o.data.bones)))
rig = arms[0]
info = dict(path=path, n_armatures=len(arms), arm=rig.name, n_bones=len(rig.data.bones), n_mesh=len([o for o in bpy.data.objects if o.type == 'MESH']),
            has_action=bool(rig.animation_data and rig.animation_data.action), action=(rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None),
            frame_range=(list(rig.animation_data.action.frame_range) if rig.animation_data and rig.animation_data.action else None), obj_scale=list(rig.scale), obj_rot=[math.degrees(x) for x in rig.rotation_euler], fbxscale=kw.get("global_scale"))
if "--noanim" in opts:
    rig.animation_data_clear()
    for p in rig.pose.bones: p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0)
    info["anim_removed"] = True
if "--objscale" in opts: s = float(opts["--objscale"]); rig.scale = (s, s, s)
if "--rotz" in opts or "--rotx" in opts:
    rig.rotation_mode = 'XYZ'; rig.rotation_euler = (math.radians(float(opts.get("--rotx", 0))), 0, math.radians(float(opts.get("--rotz", 0))))
if "--frame" in opts: bpy.context.scene.frame_set(int(opts["--frame"]))
bpy.context.view_layer.objects.active = rig
bpy.context.view_layer.update()
if "--pose" in opts:
    import random; random.seed(7)
    from mathutils import Quaternion as Q
    for p in rig.pose.bones:
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Q((random.uniform(-1,1), random.uniform(-1,1), random.uniform(-1,1)), math.radians(random.uniform(10, 35)))
        else: p.rotation_euler = [math.radians(random.uniform(-25, 25)) for _ in range(3)]
    bpy.context.view_layer.update(); info["posed"] = "random 10-35 degree rotation on every bone (seed 7)"
def snap():
    """independent unchanged-proof (not the measurer's own hash): action keys with handles, every pose channel, evaluated world matrices, frame, object transform"""
    out = {}
    ad = rig.animation_data
    fcs = M._action_fcurves(ad.action) if ad and ad.action else []
    out["fcurves"] = hashlib.sha256(json.dumps([[fc.data_path, fc.array_index, [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation) for k in fc.keyframe_points]] for fc in fcs], default=repr).encode()).hexdigest()
    out["n_fcurves"] = len(fcs)
    out["pose"] = hashlib.sha256(json.dumps([[p.name, tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.scale)] for p in rig.pose.bones]).encode()).hexdigest()
    bpy.context.view_layer.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out["eval_matrices"] = hashlib.sha256(json.dumps([[round(x, 7) for r in p.matrix for x in r] for p in ev.pose.bones]).encode()).hexdigest()
    out["frame"] = bpy.context.scene.frame_current
    out["obj"] = hashlib.sha256(json.dumps([[round(x, 9) for r in rig.matrix_world for x in r], list(rig.scale)]).encode()).hexdigest()
    return out
S0 = snap()
SUFFIX = ["Hips","Spine","Spine1","Spine2","Neck","Head"] + [s + p for s in ("Left","Right") for p in ("Shoulder","Arm","ForeArm","Hand","UpLeg","Leg","Foot","ToeBase")]
extra = json.load(open(opts["--extra"])) if "--extra" in opts else None
if "--extra-auto" in opts: extra = [b.name for b in rig.data.bones if b.name.split(":")[-1] in SUFFIX]
if "--guess" in opts:
    sys.path.insert(0, "C:/3D_Stuff/bfa_spikes/7175-full-body-solver/p2"); sys.dont_write_bytecode = True
    import guess as G
    gu, ginfo = G.guess(rig)
    gout = dict(skeleton=gu["skeleton"], controls={j: dict(control=c["control"], path=c["path"], kind=c["kind"]) for j, c in gu["controls"].items()}, heads={b.name: [float(x) for x in (rig.matrix_world @ b.head_local)] for b in rig.data.bones},
                switches=gu["switches"], root=gu["root"], notes=gu["notes"])
    json.dump(gout, open("D:/bfa_spikes_work/7171-measure/per_rig/mixamo/results/guess_%s_mixamo.json" % tag, "w"), indent=1, default=str)
    extra = sorted(set((extra or []) + [v["bone"] for v in gu["skeleton"].values() if v]))
meta, arrays = M.collect(rig, extra_bones=extra, log=lambda *x: None)
S1 = snap(); info["snap_before"] = S0; info["snap_after"] = S1; info["snap_equal"] = (S0 == S1)
meta["open_info"] = info; meta["key"] = "mixamo"; meta["module"] = opts.get("--module", "measure_frozen")
ana = M.analyse(meta, arrays)
R = "D:/bfa_spikes_work/7171-measure/per_rig/mixamo/results"
np.savez_compressed("%s/%s_mixamo_resp.npz" % (R, tag), **arrays)
json.dump(dict(meta=meta, analysis=ana), open("%s/%s_mixamo.json" % (R, tag), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
c = meta["cost"]
print("INFO", {k: v for k, v in info.items() if not k.startswith("snap_")}); print("SNAP", S0 == S1, S0["n_fcurves"], "frame", S0["frame"], S1["frame"])
print("DONE", tag, "deform", meta["n_deform_weighted"], "cands", meta["candidate_stats"].get("candidates"), "evals", c["evaluations"], "sec %.1f" % c["total_seconds"], "unchanged", meta["unchanged"], meta["hash_parts_changed"])
