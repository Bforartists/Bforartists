"""face_bendy_probe helpers (own code, CC0): tube meshes, distance based skin weights, armature modifier. Used inside bforartists -b only."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix


def seg_dist(p, a, b):
    ab = b - a; t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-12), 0, 1); q = a + t * ab; return np.linalg.norm(p - q, axis=-1)


def tube_mesh(name, path_pts, radius, ring_step=0.02, nside=12, radius_fn=None):
    """a tube along a polyline of world points (list of 3-tuples); rings every ring_step m; capped. returns the object"""
    pts = [np.array(p, float) for p in path_pts]
    # resample
    L = [0.0]
    for a, b in zip(pts[:-1], pts[1:]): L.append(L[-1] + np.linalg.norm(b - a))
    n = max(2, int(L[-1] / ring_step)); rings = []
    for i in range(n + 1):
        s = L[-1] * i / n; k = min(max(np.searchsorted(L, s) - 1, 0), len(pts) - 2); t = (s - L[k]) / max(L[k + 1] - L[k], 1e-12)
        c = pts[k] * (1 - t) + pts[k + 1] * t; tg = pts[k + 1] - pts[k]; tg /= np.linalg.norm(tg)
        a = np.array([0, 0, 1.0]) if abs(tg[2]) < 0.9 else np.array([1.0, 0, 0]); e1 = np.cross(tg, a); e1 /= np.linalg.norm(e1); e2 = np.cross(tg, e1)
        r = radius if radius_fn is None else radius_fn(s / L[-1])
        rings.append([c + r * (math.cos(2 * math.pi * j / nside) * e1 + math.sin(2 * math.pi * j / nside) * e2) for j in range(nside)])
    bm = bmesh.new(); vs = [[bm.verts.new(tuple(p)) for p in ring] for ring in rings]
    for i in range(n):
        for j in range(nside): bm.faces.new((vs[i][j], vs[i][(j + 1) % nside], vs[i + 1][(j + 1) % nside], vs[i + 1][j]))
    bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob


def ellipsoid_mesh(name, center, radii, nu=48, nv=32):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=nu, v_segments=nv, radius=1.0)
    for v in bm.verts: v.co = Vector((center[0] + v.co.x * radii[0], center[1] + v.co.y * radii[1], center[2] + v.co.z * radii[2]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob


def bone_segments(arm, names):
    Mw = np.array(arm.matrix_world); out = {}
    for n in names:
        b = arm.data.bones[n]; out[n] = (Mw[:3, :3] @ np.array(b.head_local) + Mw[:3, 3], Mw[:3, :3] @ np.array(b.tail_local) + Mw[:3, 3])
    return out


def skin(mesh_ob, arm, deform_names, k=2, power=3.0, only=None):
    """vertex groups by inverse distance^power to the straight bone segments (k nearest bones), normalised; armature modifier. only = bone names allowed for these vertices (list) or None"""
    segs = bone_segments(arm, deform_names); names = list(segs)
    for n in names:
        if n not in mesh_ob.vertex_groups: mesh_ob.vertex_groups.new(name=n)
    Mo = np.array(mesh_ob.matrix_world); me = mesh_ob.data
    for v in me.vertices:
        p = Mo[:3, :3] @ np.array(v.co) + Mo[:3, 3]
        d = np.array([seg_dist(p, *segs[n]) for n in names]); o = np.argsort(d)[:k]
        w = 1.0 / np.maximum(d[o], 1e-4) ** power; w /= w.sum()
        for i, ww in zip(o, w):
            if ww > 0.01: mesh_ob.vertex_groups[names[i]].add([v.index], float(ww), 'REPLACE')
    md = mesh_ob.modifiers.new("Armature", 'ARMATURE'); md.object = arm; mesh_ob.parent = arm


def new_armature(name, bones, deform=None):
    """bones: list of dict(name, head, tail, parent=None, connect=False, deform=True, roll=0, **bbone props). returns object. Needs object mode."""
    ad = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, ad); bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    for d in bones:
        e = ad.edit_bones.new(d["name"]); e.head = d["head"]; e.tail = d["tail"]; e.roll = d.get("roll", 0.0); e.use_deform = d.get("deform", True); eb[d["name"]] = e
    for d in bones:
        e = eb[d["name"]]
        if d.get("parent"): e.parent = eb[d["parent"]]; e.use_connect = d.get("connect", False)
        for k, v in d.items():
            if k.startswith("bbone_") and k not in ("bbone_custom_handle_start", "bbone_custom_handle_end"): setattr(e, k, v)
        if "bbone_custom_handle_start" in d: e.bbone_custom_handle_start = eb[d["bbone_custom_handle_start"]]
        if "bbone_custom_handle_end" in d: e.bbone_custom_handle_end = eb[d["bbone_custom_handle_end"]]
    bpy.ops.object.mode_set(mode='OBJECT'); return ob
