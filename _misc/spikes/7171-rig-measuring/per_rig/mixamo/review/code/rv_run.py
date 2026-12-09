"""Reviewer runner (inside Blender). usage: -- <tag> <fbx path> [options]
Imports an FBX, applies one or more perturbations, runs the FROZEN measurer (copy in this folder, sha checked by the caller),
takes a wide before/after snapshot that is independent of the measurer's own hash, writes review/results/<tag>_mixamo.json (+ _resp.npz).
Options (all optional, combinable):
 --objscale3=sx,sy,sz      object scale (non-uniform allowed)
 --rotx=deg --rotz=deg     object rotation (Euler XYZ)
 --frame=N                 scene frame
 --rotmode=M               set every pose bone's rotation mode to M (XYZ, ZXY, YXZ, AXIS_ANGLE, QUATERNION) keeping the pose; 'mixed' = alternate modes
 --bigpose=seed            random rotation 60..170 degrees on every bone
 --crouch                  a hand-made far pose: arms down 80 deg, elbows 100, knees 120, hips 90, spine bent 30, head turned 60
 --posescale=bone:sx,sy,sz pose-bone scale on one bone (squash/stretch)
 --unkeyed                 (animated files) change 3 pose bones by 20 deg without keying, after the frame is set
 --partialkeys             (animated files) delete every F-curve except the rotation curves of the arms and the Hips location
 --nla                     (animated files) push the action into an NLA strip (no active action)
 --copyrot                 Copy Rotation on Spine1 from Spine (mix add, local space)
 --limitknee               Limit Rotation on both Leg (knee) bones: only X 0..150 deg, Y and Z 0
 --ikarm                   IK constraint on LeftForeArm, chain 2, target an Empty at the hand
 --childobj                an Empty parented to RightHand (bone parent) and a cube parented to the rig object
 --second                  a second armature (full copy of the rig object and data) 1 m beside, with Copy Rotation from the first on every bone
 --driver                  a driver on Spine2 rotation X reading Spine1 rotation X (spine follow)
 --select                  select some bones and the rig, make a bone active (to test that selection survives)
"""
import bpy, sys, os, json, math, hashlib, importlib, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import numpy as np
from mathutils import Euler, Quaternion, Vector, Matrix
a = sys.argv[sys.argv.index("--") + 1:]
tag, path = a[0], a[1]
opts = {k.split("=")[0]: (k.split("=", 1)[1] if "=" in k else True) for k in a[2:] if k.startswith("--")}
M = importlib.import_module("measure_frozen")
RES = "D:/bfa_spikes_work/7171-measure/per_rig/mixamo/review/results"
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.wm.fbx_import(filepath=path)
bpy.context.view_layer.update()
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
rig = arms[0]
P = lambda s: [p for p in rig.pose.bones if p.name.split(":")[-1] == s][0]
scene = bpy.context.scene
info = dict(path=path, opts={k: v for k, v in opts.items()}, rotation_modes=sorted({p.rotation_mode for p in rig.pose.bones}),
            has_action=bool(rig.animation_data and rig.animation_data.action))
# ---------------- perturbations
if "--objscale3" in opts: rig.scale = [float(x) for x in opts["--objscale3"].split(",")]
if "--rotx" in opts or "--rotz" in opts:
    rig.rotation_mode = 'XYZ'; rig.rotation_euler = (math.radians(float(opts.get("--rotx", 90))), 0, math.radians(float(opts.get("--rotz", 0))))
if "--partialkeys" in opts and rig.animation_data and rig.animation_data.action:
    keep = lambda fc: ("Arm" in fc.data_path and "rotation" in fc.data_path) or ("Hips" in fc.data_path and "location" in fc.data_path)
    act = rig.animation_data.action; n0 = 0; n1 = 0
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in list(bag.fcurves):
                    n0 += 1
                    if not keep(fc): bag.fcurves.remove(fc)
                    else: n1 += 1
    for p in rig.pose.bones: p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0)
    info["partialkeys"] = "%d of %d fcurves kept" % (n1, n0)
if "--nla" in opts and rig.animation_data and rig.animation_data.action:
    ad = rig.animation_data; act = ad.action; tr = ad.nla_tracks.new(); st = tr.strips.new(act.name, int(act.frame_range[0]), act)
    try: st.action_slot = ad.action_slot
    except Exception as e: info["nla_slot_err"] = repr(e)
    ad.action = None; info["nla"] = "action moved to NLA strip %s" % st.name
if "--frame" in opts: scene.frame_set(int(opts["--frame"]))
if "--rotmode" in opts:
    modes = ["XYZ", "ZXY", "AXIS_ANGLE", "QUATERNION", "YXZ"]
    for k, p in enumerate(rig.pose.bones):
        m = opts["--rotmode"] if opts["--rotmode"] != "mixed" else modes[k % len(modes)]
        q = p.matrix_basis.to_quaternion()
        p.rotation_mode = m
        if m == 'QUATERNION': p.rotation_quaternion = q
        elif m == 'AXIS_ANGLE': ax, an = q.to_axis_angle(); p.rotation_axis_angle = (an, ax[0], ax[1], ax[2])
        else: p.rotation_euler = q.to_euler(m)
if "--bigpose" in opts:
    random.seed(int(opts["--bigpose"]))
    for p in rig.pose.bones:
        q = Quaternion(Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized(), math.radians(random.uniform(60, 170)))
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = q
        elif p.rotation_mode == 'AXIS_ANGLE': ax, an = q.to_axis_angle(); p.rotation_axis_angle = (an, ax[0], ax[1], ax[2])
        else: p.rotation_euler = q.to_euler(p.rotation_mode)
if "--crouch" in opts:
    def rot(s, axis, deg):
        p = P(s); q = Quaternion(axis, math.radians(deg))
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = q @ Quaternion(p.rotation_quaternion)
        else: p.rotation_euler = (q @ p.rotation_euler.to_quaternion()).to_euler(p.rotation_mode)
    for s, sg in (("Left", 1), ("Right", -1)):
        rot(s + "Arm", (0, 0, 1), -80 * sg); rot(s + "ForeArm", (0, 0, 1), -100 * sg); rot(s + "UpLeg", (1, 0, 0), -90); rot(s + "Leg", (1, 0, 0), 120); rot(s + "Foot", (1, 0, 0), -30)
    rot("Spine", (1, 0, 0), 15); rot("Spine1", (1, 0, 0), 15); rot("Head", (0, 1, 0), 60)
if "--posescale" in opts:
    b, s = opts["--posescale"].split(":"); P(b).scale = [float(x) for x in s.split(",")]
if "--copyrot" in opts:
    c = P("Spine1").constraints.new('COPY_ROTATION'); c.target = rig; c.subtarget = P("Spine").name; c.mix_mode = 'ADD'; c.owner_space = 'LOCAL'; c.target_space = 'LOCAL'
if "--limitknee" in opts:
    for s in ("Left", "Right"):
        c = P(s + "Leg").constraints.new('LIMIT_ROTATION'); c.use_limit_x = c.use_limit_y = c.use_limit_z = True; c.min_x = 0; c.max_x = math.radians(150); c.owner_space = 'LOCAL'
if "--ikarm" in opts:
    e = bpy.data.objects.new("IKtarget", None); scene.collection.objects.link(e); bpy.context.view_layer.update()
    e.matrix_world = rig.matrix_world @ P("LeftHand").matrix
    c = P("LeftForeArm").constraints.new('IK'); c.target = e; c.chain_count = 2
if "--childobj" in opts:
    e = bpy.data.objects.new("Prop", None); scene.collection.objects.link(e); e.parent = rig; e.parent_type = 'BONE'; e.parent_bone = P("RightHand").name
    me = bpy.data.meshes.new("cube"); me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)]); cu = bpy.data.objects.new("ChildMesh", me); scene.collection.objects.link(cu); cu.parent = rig
if "--second" in opts:
    r2 = rig.copy(); r2.data = rig.data.copy(); r2.animation_data_clear() if r2.animation_data else None; r2.name = "Armature_copy"; scene.collection.objects.link(r2); r2.location.x += 1.0
    for p in r2.pose.bones:
        c = p.constraints.new('COPY_ROTATION'); c.target = rig; c.subtarget = p.name; c.owner_space = 'LOCAL'; c.target_space = 'LOCAL'
if "--driver" in opts:
    p = P("Spine2"); p.rotation_mode = 'XYZ'
    fc = p.driver_add("rotation_euler", 0); d = fc.driver; d.type = 'AVERAGE'; v = d.variables.new(); v.type = 'TRANSFORMS'
    v.targets[0].id = rig; v.targets[0].bone_target = P("Spine1").name; v.targets[0].transform_type = 'ROT_X'; v.targets[0].transform_space = 'LOCAL_SPACE'
if "--select" in opts:
    for o in bpy.data.objects: o.select_set(False)
    rig.select_set(True)
    for k, p in enumerate(rig.pose.bones):
        if hasattr(p, "select"): p.select = (k % 3 == 0)
        elif hasattr(p.bone, "select"): p.bone.select = (k % 3 == 0)
    rig.data.bones.active = rig.data.bones[5]
bpy.context.view_layer.objects.active = rig
bpy.context.view_layer.update()
UNK = {}
if "--unkeyed" in opts:
    for s in ("LeftArm", "Spine1", "RightUpLeg"):
        p = P(s); q = Quaternion((1, 0, 0), math.radians(20)) @ Quaternion(p.rotation_quaternion); p.rotation_quaternion = q; UNK[p.name] = tuple(q)
    bpy.context.view_layer.update()

# ---------------- wide snapshot (independent of the measurer's hash)
def rna_dump(st, depth=0):
    out = {}
    for pr in st.bl_rna.properties:
        k = pr.identifier
        if k in ("rna_type",): continue
        try: v = getattr(st, k)
        except Exception: continue
        if pr.type in ('BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM'):
            try: out[k] = list(v) if hasattr(v, "__len__") and not isinstance(v, str) else (sorted(v) if isinstance(v, set) else v)
            except Exception: out[k] = repr(v)
        elif pr.type == 'POINTER':
            out[k] = getattr(v, "name", None) if v is not None and hasattr(v, "name") else (None if v is None else "ptr")
    return out
def all_fcurves():
    out = []
    for act in bpy.data.actions:
        for fc in M._action_fcurves(act):
            out.append([act.name, fc.data_path, fc.array_index, fc.mute, fc.extrapolation, len(fc.modifiers), fc.group.name if fc.group else None, fc.select, fc.hide, fc.lock,
                        [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation, k.handle_left_type, k.handle_right_type, k.select_control_point) for k in fc.keyframe_points]])
    return out
def snap():
    s = {}
    s["frame"] = [scene.frame_current, scene.frame_subframe, scene.frame_start, scene.frame_end]
    s["mode"] = [o.mode for o in bpy.data.objects]
    s["active_object"] = bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None
    s["selected_objects"] = sorted(o.name for o in bpy.data.objects if o.select_get())
    s["data_counts"] = {k: len(getattr(bpy.data, k)) for k in ("objects", "actions", "meshes", "armatures", "materials", "collections", "texts", "node_groups")}
    s["actions_fcurves"] = all_fcurves()
    s["actions_meta"] = [[a.name, a.users, a.use_fake_user, list(a.frame_range), [sl.identifier for sl in getattr(a, "slots", [])]] for a in bpy.data.actions]
    for ob in bpy.data.objects:
        k = "obj:" + ob.name
        ad = ob.animation_data
        s[k] = dict(mw=[list(r) for r in ob.matrix_world], mb=[list(r) for r in ob.matrix_basis], hide=[ob.hide_viewport, ob.hide_render, ob.hide_select, ob.hide_get()], props=M._props(ob), parent=[ob.parent.name if ob.parent else None, ob.parent_type, ob.parent_bone],
                    anim=None if ad is None else dict(action=ad.action.name if ad.action else None, slot=getattr(getattr(ad, "action_slot", None), "identifier", None), blend=ad.action_blend_type, infl=ad.action_influence,
                                                      nla=[[t.name, t.mute, t.is_solo, [rna_dump(x) for x in t.strips]] for t in ad.nla_tracks],
                                                      drivers=[[fc.data_path, fc.array_index, fc.mute, rna_dump(fc.driver), [[v.name, v.type, [rna_dump(t) for t in v.targets]] for v in fc.driver.variables], [tuple(kp.co) for kp in fc.keyframe_points], len(fc.modifiers)] for fc in ad.drivers]))
        if ob.type == 'ARMATURE':
            s[k]["pose"] = [[p.name, p.rotation_mode, tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale), tuple(p.lock_location), tuple(p.lock_rotation), tuple(p.lock_scale), p.lock_rotation_w,
                             getattr(p, "select", None), getattr(p.bone, "select", None), p.bone.hide, M._props(p), [rna_dump(c) for c in p.constraints]] for p in ob.pose.bones]
            s[k]["arm"] = [ob.data.pose_position, ob.data.bones.active.name if ob.data.bones.active else None, M._props(ob.data)]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = {}
    for ob in bpy.data.objects:
        e = ob.evaluated_get(dg)
        ev["mw:" + ob.name] = np.array(e.matrix_world, dtype=np.float64)
        if ob.type == 'ARMATURE': ev["pose:" + ob.name] = np.array([np.array(p.matrix) for p in e.pose.bones])
        if ob.type == 'MESH' and len(e.data.vertices) < 200000:
            co = np.empty(len(e.data.vertices) * 3, np.float32); e.data.vertices.foreach_get("co", co); ev["mesh:" + ob.name] = co
    return s, ev
def cmp(A, B):
    (s0, e0), (s1, e1) = A, B
    diff_keys = [k for k in set(s0) | set(s1) if json.dumps(s0.get(k), sort_keys=True, default=repr) != json.dumps(s1.get(k), sort_keys=True, default=repr)]
    ediff = {k: float(np.abs(e0[k] - e1[k]).max()) if k in e1 and e0[k].shape == e1[k].shape else "shape" for k in e0}
    return sorted(diff_keys), {k: v for k, v in ediff.items() if v != 0.0}
S0 = snap()
SUFFIX = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"] + [s + p for s in ("Left", "Right") for p in ("Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot", "ToeBase")]
extra = [b.name for b in rig.data.bones if b.name.split(":")[-1] in SUFFIX]
meta, arrays = M.collect(rig, extra_bones=extra, log=lambda *x: None)
S1 = snap()
dk, de = cmp(S0, S1)
info["snapshot_changed_keys"] = dk; info["snapshot_eval_maxdiff_nonzero"] = de; info["snapshot_equal"] = (not dk and not de)
if UNK: info["unkeyed_survived"] = {n: (tuple(rig.pose.bones[n].rotation_quaternion) == q) for n, q in UNK.items()}
info["pose_sample_after"] = {p.name: [round(x, 5) for x in (p.rotation_quaternion if p.rotation_mode == 'QUATERNION' else p.rotation_euler)] for p in list(rig.pose.bones)[:3]}
meta["open_info"] = info; meta["key"] = "mixamo"; meta["module"] = "measure_frozen"
ana = M.analyse(meta, arrays)
np.savez_compressed("%s/%s_mixamo_resp.npz" % (RES, tag), **arrays)
json.dump(dict(meta=meta, analysis=ana), open("%s/%s_mixamo.json" % (RES, tag), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
print("RV", tag, "unchanged(hash)", meta["unchanged"], meta["hash_parts_changed"], "snapshot_equal", info["snapshot_equal"], dk, de, "unkeyed", info.get("unkeyed_survived"), "evals", meta["cost"]["evaluations"], "modes", info["rotation_modes"])
