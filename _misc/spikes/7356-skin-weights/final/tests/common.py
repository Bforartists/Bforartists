# What it is: shared helpers for the Volume Weights tests (issue #7356): test shapes, today's weights, metrics, env.
# Must never: save over or modify any file outside the volume folder.
import json, os, sys, time
import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLIT = os.path.dirname(os.path.normpath(os.environ.get("SKIN_RIGS", "testdata/rigs")))
sys.path.insert(0, os.path.join(ROOT, "methods"))
sys.path.insert(1, os.path.dirname(os.path.abspath(__file__)))
import volume_heat
import ring_heat      # shim onto the merged method (tests/ring_heat.py)
import vh_ring


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def tube(a, b, radius, segments=16, rings=40, caps=True, offset=0):
    """Closed tube from a to b, outward faces. Returns (verts, faces)."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    ang = np.arange(segments) * 2 * np.pi / segments
    ring = radius * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v)
    verts = [a + (b - a) * t + p for t in np.linspace(0, 1, rings + 1) for p in ring]
    faces = []
    for r in range(rings):
        for s in range(segments):
            p, q = r * segments + s, r * segments + (s + 1) % segments
            faces.append([p, q, q + segments, p + segments])
    if caps:
        faces.append(list(range(segments))[::-1])
        faces.append([rings * segments + s for s in range(segments)])
    return verts, [[i + offset for i in f] for f in faces]


def join(*parts):
    verts, faces = [], []
    for v, f in parts:
        faces += [[i + len(verts) for i in face] for face in f]
        verts += list(v)
    return verts, faces


def armature(bones, name="Rig"):
    """bones: list of (name, head, tail)."""
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n, h, t in bones:
        e = arm.edit_bones.new(n)
        e.head, e.tail = h, t
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def auto_weights(meshes, arm):
    """Today's "With Automatic Weights". Returns seconds."""
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    t = time.perf_counter()
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    return time.perf_counter() - t


def read_weights(meshes, names):
    rows = []
    for ob in meshes:
        idx = {g.index: names.index(g.name) for g in ob.vertex_groups if g.name in names}
        w = np.zeros((len(ob.data.vertices), len(names)))
        for v in ob.data.vertices:
            for g in v.groups:
                if g.group in idx:
                    w[v.index, idx[g.group]] = g.weight
        rows.append(w)
    return np.concatenate(rows)


def normalised(w):
    return w / np.maximum(w.sum(1, keepdims=True), 1e-20)


def strip(meshes):
    """Forget rig, weights and modifiers of an already rigged test mesh (in memory only)."""
    for ob in meshes:
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        ob.vertex_groups.clear()
        ob.modifiers.clear()
    bpy.context.view_layer.update()


def save_json(name, data):
    path = os.path.join(ROOT, "out", name)
    with open(path, "w") as f:
        json.dump(data, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))


def brief(res):
    return {k: v for k, v in res.items() if k not in ("_data", "iterations", "bones_partly_outside", "levels")}
