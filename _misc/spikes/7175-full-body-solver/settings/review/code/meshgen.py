"""Procedural stand-in character mesh: 8-sided tubes around every DEF- bone, weights by nearest bones. Not run directly."""
import numpy as np, bpy, time

def build_mesh(rig, nverts, name="standin", rigid=False):
    defs = [b for b in rig.data.bones if b.name.startswith("DEF-")]
    H = np.array([list(b.head_local) for b in defs]); T = np.array([list(b.tail_local) for b in defs])
    ln = np.linalg.norm(T - H, axis=1); seg = 8
    rings = np.maximum(2, np.round(nverts / seg * ln / ln.sum()).astype(int))
    V, F, vb = [], [], []
    base = 0
    ang = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    for bi, (h, t, l, r) in enumerate(zip(H, T, ln, rings)):
        d = (t - h) / max(l, 1e-9)
        a = np.cross(d, [0, 0, 1.0]); a = a / np.linalg.norm(a) if np.linalg.norm(a) > 1e-6 else np.array([1.0, 0, 0])
        c = np.cross(d, a)
        rad = float(np.clip(0.12 * l, 0.004, 0.05))
        ts = np.linspace(0, 1, r)
        centers = h[None] + ts[:, None] * (t - h)[None]
        ring = (np.cos(ang)[:, None] * a[None] + np.sin(ang)[:, None] * c[None]) * rad
        V.append((centers[:, None, :] + ring[None]).reshape(-1, 3))
        ii = np.arange(r - 1)[:, None] * seg + np.arange(seg)[None]
        jj = np.arange(r - 1)[:, None] * seg + (np.arange(seg)[None] + 1) % seg
        quad = np.stack([ii, jj, jj + seg, ii + seg], -1).reshape(-1, 4) + base
        F.append(quad); vb.append(np.full(r * seg, bi)); base += r * seg
    V = np.concatenate(V).astype(np.float32); F = np.concatenate(F); vb = np.concatenate(vb)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
    me.loops.add(len(F) * 4); me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(len(F)) * 4)
    me.polygons.foreach_set("loop_total", np.full(len(F), 4)) if hasattr(me.polygons[0], "loop_total") else None
    me.update(calc_edges=True); me.validate()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    # weights: 3 nearest bone segments, inverse-square, quantised to 1/16 for speed
    seg_d = T - H; seg_l2 = np.maximum((seg_d ** 2).sum(1), 1e-12)
    n = len(V); idx3 = np.zeros((n, 3), int); w3 = np.zeros((n, 3))
    for s in range(0, n, 20000):
        p = V[s:s + 20000].astype(float)
        t = np.clip(((p[:, None, :] - H[None]) * seg_d[None]).sum(2) / seg_l2[None], 0, 1)
        q = H[None] + t[..., None] * seg_d[None]
        d = np.linalg.norm(p[:, None, :] - q, axis=2)
        o = np.argsort(d, axis=1)[:, :3]
        dd = np.take_along_axis(d, o, 1)
        w = 1.0 / (dd + 0.01) ** 2; w[:, 2] *= (dd[:, 2] < 0.15)
        idx3[s:s + 20000] = o; w3[s:s + 20000] = w / w.sum(1, keepdims=True)
        if rigid: w3[s:s + 20000] = np.array([1.0, 0.0, 0.0])   # this work: one bone per vertex so the mesh error can be measured against rigid joints
    q = np.round(w3 * 16).astype(int)
    vgs = [ob.vertex_groups.new(name=b.name) for b in defs]
    for rank in range(3):
        for lev in range(1, 17):
            sel = np.where(q[:, rank] == lev)[0]
            if not len(sel): continue
            for g in np.unique(idx3[sel, rank]):
                vs = sel[idx3[sel, rank] == g]
                vgs[g].add(vs.tolist(), lev / 16.0, 'REPLACE' if rank == 0 else 'ADD')
    md = ob.modifiers.new("Armature", 'ARMATURE'); md.object = rig; md.use_vertex_groups = True
    return ob, len(V), len(F), len(defs)
