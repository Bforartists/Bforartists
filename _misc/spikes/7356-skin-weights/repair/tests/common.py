# Issue #7356 (repair step): shared test helpers (scene building, weight reading, subjects).
# Must never: save over or modify any source file, run scripts stored in files, write outside repair/.
import bpy, bmesh, math, os, sys, json, time
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RIGS = os.environ.get("SKIN_RIGS", "testdata/rigs")
sys.path.insert(0, os.path.join(HERE, "methods"))


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_from(name, verts, faces, edges=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [tuple(e) for e in edges], [tuple(f) for f in faces])
    me.update()
    return link(bpy.data.objects.new(name, me))


def armature_from(bones, name="Arm"):
    """bones: list of (name, head, tail, parent_name or None, segments)."""
    arm = bpy.data.armatures.new(name)
    ob = link(bpy.data.objects.new(name, arm))
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for b in bones:
        eb = arm.edit_bones.new(b[0])
        eb.head, eb.tail = b[1], b[2]
        if len(b) > 4:
            eb.bbone_segments = b[4]
    for b in bones:
        if b[3]:
            arm.edit_bones[b[0]].parent = arm.edit_bones[b[3]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def scale_scene(objs, s):
    """Scale the whole set-up about the origin, as a character built at another size."""
    for o in objs:
        o.matrix_world = Matrix.Scale(s, 4) @ o.matrix_world
    bpy.context.view_layer.update()


def read_weights(obj, names):
    """(verts x bones) matrix of the vertex groups called like the bones."""
    W = np.zeros((len(obj.data.vertices), len(names)))
    idx = {g.index: names.index(g.name) for g in obj.vertex_groups if g.name in names}
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in idx:
                W[v.index, idx[g.group]] = g.weight
    return W


def deform_names(arm):
    return [b.name for b in arm.data.bones if b.use_deform]


def native(mesh_objs, arm):
    """Today's operator on the originals' copies; returns list of weight matrices and seconds."""
    names = deform_names(arm)
    copies = []
    for o in mesh_objs:
        c = o.copy()
        c.data = o.data.copy()
        c.vertex_groups.clear()
        link(c)
        copies.append(c)
    a = arm.copy()
    link(a)
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for c in copies:
        c.select_set(True)
    a.select_set(True)
    bpy.context.view_layer.objects.active = a
    t = time.perf_counter()
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    dt = time.perf_counter() - t
    res = [read_weights(c, names) for c in copies]
    for o in copies + [a]:
        data = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o)
        if data:
            bpy.data.meshes.remove(data)
    return res, dt


def unweighted(W):
    return int((W.sum(axis=1) <= 0.0).sum())


def load_subject(subject, join=False):
    """Meshes of a rigify subject (modifiers removed) and a plain armature of its deform bones."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(RIGS, "rigify__%s.blend" % subject),
                             load_ui=False, use_scripts=False)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith("RIG "))
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("RGF ")]
    rm = rig.matrix_world.copy()
    bones = []
    for b in rig.data.bones:
        if not b.use_deform:
            continue
        p = b.parent
        while p and not p.use_deform:
            p = p.parent
        bones.append((b.name, rm @ b.head_local, rm @ b.tail_local, p.name if p else None,
                      b.bbone_segments))
    datas = []
    for o in meshes:
        datas.append((o.name, [o.matrix_world @ v.co for v in o.data.vertices],
                      [list(p.vertices) for p in o.data.polygons],
                      [list(e.vertices) for e in o.data.edges]))
    clear()
    arm = armature_from(bones, "Deform")
    objs = [mesh_from(n, v, f, e) for n, v, f, e in datas]
    if join and len(objs) > 1:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        objs = [objs[0]]
    bpy.context.view_layer.update()
    return objs, arm


def diff(Wa, Wb):
    """Largest and mean absolute weight difference."""
    d = np.abs(Wa - Wb)
    return float(d.max(initial=0)), float(d.max(axis=1).mean()) if len(d) else 0.0


def save_json(name, obj):
    with open(os.path.join(HERE, "results", name), "w") as f:
        json.dump(obj, f, indent=1)
