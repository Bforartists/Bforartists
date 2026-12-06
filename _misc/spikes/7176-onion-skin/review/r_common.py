"""Review helpers: open a real character copy (never saved), find its parts, key a test motion."""
import bpy, os, sys, json, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
REAL = os.path.join(HERE, "real")
FILES = {"sky": "sky.blend", "cartoon": "cartoon.blend", "bodymech": "bodymech.blend", "rain": "rain.blend"}
GHOST_OFFSETS = [-10, -5, 5, 10, 15]
CUR = 20

def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

def open_char(key):
    path = os.path.join(REAL, FILES[key]); info = dict(file=FILES[key])
    try:
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False); info["opened_via"] = "open_mainfile"
    except Exception as e:
        info["open_error"] = str(e).splitlines()[0][:160]
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        sc = bpy.context.scene
        for o in bpy.data.objects:
            if not o.users_collection:
                try: sc.collection.objects.link(o)
                except RuntimeError: pass
        info["opened_via"] = "libraries.load"
    return info

def find_rig():
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    arms.sort(key=lambda o: (-sum(b.use_deform for b in o.data.bones), -len(o.data.bones)))
    return arms[0]

def obj_refs(o):
    """Objects this object's evaluation reads: parent, modifier object pointers, constraint targets."""
    refs = set()
    if o.parent: refs.add(o.parent)
    for m in getattr(o, "modifiers", []):
        for p in m.bl_rna.properties:
            if p.type == 'POINTER' and getattr(p, "fixed_type", None) and p.fixed_type.identifier == 'Object':
                v = getattr(m, p.identifier, None)
                if v is not None: refs.add(v)
    for c in o.constraints:
        t = getattr(c, "target", None)
        if t is not None: refs.add(t)
    return refs

def deps_of(rig):
    """Objects whose evaluation depends on the rig, transitively (armature modifier, parenting, modifiers that
    read a dependent object such as Mesh Deform / Surface Deform / Data Transfer, constraints)."""
    dep = {rig}
    changed = True
    while changed:
        changed = False
        for o in bpy.data.objects:
            if o in dep: continue
            if obj_refs(o) & dep:
                dep.add(o); changed = True
    dep.discard(rig)
    meshes = sorted([o for o in dep if o.type == 'MESH'], key=lambda o: o.name)
    children = sorted([o for o in dep if o.type != 'MESH'], key=lambda o: o.name)
    return meshes, children

def describe(rig, meshes, children):
    d = dict(rig=rig.name, bones=len(rig.data.bones), deform_bones=sum(b.use_deform for b in rig.data.bones),
             rig_drivers=len(rig.animation_data.drivers) if rig.animation_data else 0,
             rig_constraints=sum(len(p.constraints) for p in rig.pose.bones),
             constraint_targets_outside=sorted({c.target.name for p in rig.pose.bones for c in p.constraints
                                                if getattr(c, "target", None) and c.target is not rig})[:20])
    ms = []
    for o in meshes:
        sk = o.data.shape_keys
        ms.append(dict(name=o.name, verts=len(o.data.vertices), parent_type=o.parent_type if o.parent else None,
                       parent_bone=o.parent_bone or None, mods=[m.type for m in o.modifiers],
                       mod_targets=sorted({getattr(m, a).name for m in o.modifiers for a in ("object", "target", "offset_object", "mirror_object")
                                           if hasattr(m, a) and getattr(m, a) is not None and getattr(m, a) is not rig}),
                       shape_keys=len(sk.key_blocks) if sk else 0,
                       shape_key_drivers=len(sk.animation_data.drivers) if sk and sk.animation_data else 0,
                       obj_drivers=len(o.animation_data.drivers) if o.animation_data else 0,
                       hide_viewport=o.hide_viewport, hide=o.hide_get() if o.name in bpy.context.view_layer.objects else None,
                       in_view_layer=o.name in bpy.context.view_layer.objects))
    d["meshes"] = ms
    d["children_non_mesh"] = [dict(name=o.name, type=o.type, parent_type=o.parent_type, bone=o.parent_bone) for o in children]
    return d

def key_motion(rig, f0=1, f1=41, amp=0.35, seed=1):
    """Keys a test motion on real controls: every visible, non-deform-only bone with unlocked rotation gets a
    sinusoidal rotation (different phase per bone), keys every 5 frames. Deterministic."""
    rng = np.random.default_rng(seed)
    pb_list = []
    vis = {b.name for b in rig.data.bones if any(c.is_visible for c in b.collections) or not b.collections}
    for pb in rig.pose.bones:
        if pb.name not in vis: continue
        if pb.bone.hide: continue
        if all(pb.lock_rotation) and pb.rotation_mode != 'QUATERNION': continue
        pb_list.append(pb)
    if not rig.animation_data: rig.animation_data_create()
    for pb in pb_list:
        pb.rotation_mode = 'XYZ'
    ph = rng.uniform(0, 6.283, (len(pb_list), 3))
    for i in range(0, 9):
        f = f0 + i * (f1 - f0) / 8.0
        for j, pb in enumerate(pb_list):
            for k in range(3):
                if pb.lock_rotation[k]: continue
                pb.rotation_euler[k] = amp * np.sin(6.283 * i / 8.0 + ph[j, k]) * (0.5 if k != 0 else 1.0)
            pb.keyframe_insert("rotation_euler", frame=f)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = f0, f1
    return [pb.name for pb in pb_list]

def world_verts(ob_eval):
    m = ob_eval.to_mesh(); n = len(m.vertices)
    co = np.empty(n * 3, np.float32); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    mw = np.array(ob_eval.matrix_world, np.float64)
    out = (co.astype(np.float64) @ mw[:3, :3].T + mw[:3, 3]).astype(np.float32)
    ob_eval.to_mesh_clear(); return out

def med(a): return float(np.median(a))
