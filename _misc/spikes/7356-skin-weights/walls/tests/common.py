# What it is: shared helpers of the walls tests (issue #7356): shapes, armatures, variants.
# Must never: save over or modify any file outside the walls folder.
import json, os, sys, time
import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "methods"))
import volume_heat

# name -> options; the order is the order in tables
CORE = {"solid_rule": "centre", "core": 0.5, "tie": 100.0}
VARIANTS = {
    "core": dict(CORE),
    "core+surf": dict(CORE, surface_walls=True),
    "core+skel": dict(CORE, skeleton_walls=True),
    "core+surf+skel": dict(CORE, surface_walls=True, skeleton_walls=True),
    "wire+surf": {"solid_rule": "centre", "surface_walls": True},
}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(verts, faces, name="m"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def tube(a, b, radius, segments=20, rings=40, caps=True, inward=False):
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
    if inward:
        faces = [f[::-1] for f in faces]
    return verts, faces


def box(lo, hi, cuts=12):
    """Closed box with a grid of points on every side, outward faces."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    verts, faces = [], []
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for side in (0, 1):
            base = len(verts)
            for i in range(cuts + 1):
                for j in range(cuts + 1):
                    p = lo.copy()
                    p[axis] = hi[axis] if side else lo[axis]
                    p[u] = lo[u] + (hi[u] - lo[u]) * i / cuts
                    p[v] = lo[v] + (hi[v] - lo[v]) * j / cuts
                    verts.append(p)
            for i in range(cuts):
                for j in range(cuts):
                    a = base + i * (cuts + 1) + j
                    q = [a, a + cuts + 1, a + cuts + 2, a + 1]
                    faces.append(q if side else q[::-1])
    return verts, faces


def join(parts):
    verts, faces, labels = [], [], []
    for k, (v, f) in enumerate(parts):
        faces += [[i + len(verts) for i in face] for face in f]
        labels += [k] * len(v)
        verts += list(v)
    return verts, faces, np.array(labels)


def turn(points, deg, axis=(0, 0, 1)):
    from mathutils import Matrix, Vector
    m = np.array(Matrix.Rotation(np.radians(deg), 3, Vector(axis).normalized()))
    return [m @ np.array(p, float) for p in points]


def armature(bones, deg=0, axis=(0, 0, 1)):
    """bones: list of (name, head, tail, parent, deform)."""
    arm = bpy.data.armatures.new("Rig")
    ob = bpy.data.objects.new("Rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for n, h, t, parent, deform in bones:
        e = arm.edit_bones.new(n)
        e.head, e.tail = turn([h, t], deg, axis)
        e.use_deform = deform
        if parent:
            e.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def run(verts, faces, bones, h, extra=None, deg=0, axis=(0, 0, 1)):
    """Weights of one shape with cube size h. Returns (result, weights, deform bone names, points)."""
    reset()
    verts = turn(verts, deg, axis)
    ob = mesh(verts, faces)
    arm = armature(bones, deg, axis)
    span = np.ptp(np.array(verts), axis=0).max()
    res = volume_heat.compute_weights(ob, arm, {"resolution": span / h, "keep": True, "write": False,
                                                **(extra or {})})
    d = res["_data"]
    return res, d["weights"], d["names"], np.array(verts)


def save_json(name, data):
    with open(os.path.join(ROOT, "results", name), "w") as f:
        json.dump(data, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
