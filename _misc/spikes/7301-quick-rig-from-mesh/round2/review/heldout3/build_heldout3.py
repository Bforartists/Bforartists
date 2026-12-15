# REVIEW OF ROUND 2 COPY (#7301): helpers copied unchanged from ../../newshapes2/build_new2.py (themselves copies of meshes/build_meshes.py); seven held-out shapes at the end.
"""build_meshes.py - builds every test mesh and its ground-truth centre-line graph.

Purpose
    Quick Rig from Mesh (#7301) and Quick Bendy Bone (#7292) need meshes whose true centre lines are
    known. Every mesh here is built FROM a skeleton (meshlib.Skel), and that skeleton is saved as the
    ground truth: out/<name>.skel.json. Nothing is measured from the mesh to make the truth.

Run (headless, from this folder):  run_bfa.sh build_meshes.py            -> builds everything
                                   run_bfa.sh build_meshes.py --verify   -> rebuilds, compares counts/hash
Outputs (all in out/):
    testmeshes.blend, <name>.blend, <name>.skel.json, manifest.json, checks.json, counts.json
    and dump/<name>.npz (vertices + triangles for draw_pics.py, which uses system Python).

How the meshes are made
    tube()/ellipsoid() in meshlib make closed shells. Blobs and creatures are unioned with the voxel
    remesh operator, smoothed (Taubin) and decimated to the target triangle count. Trees use the skin
    modifier on the skeleton graph (so branches join without booleans). Shell variants keep the raw
    separate tubes. Radius of the skin output is calibrated once per tree so mesh and truth radii agree.

Limits
    Needs bpy (Bforartists 5.x), numpy. Fixed seeds, no time or machine dependence.
    Everything is in metres, Z up, facing -Y, standing on Z = 0 (the build shifts mesh and truth together).
"""
import sys
sys.dont_write_bytecode = True
import os
import json
import math
import hashlib
import time

import numpy as np
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import meshlib as ml  # noqa: E402

OUT = os.path.join(HERE, 'out')
DUMP = os.path.join(HERE, 'dump')
os.makedirs(OUT, exist_ok=True)
os.makedirs(DUMP, exist_ok=True)
VERIFY = '--verify' in sys.argv
SKIN_EXT_R = float(os.environ.get('SKIN_EXT_R', '0.45'))
SKIN_EXT_L = float(os.environ.get('SKIN_EXT_L', '2.2'))
SKIN_SMOOTH = float(os.environ.get('SKIN_SMOOTH', '0.3'))
SKIN_CLEAN = os.environ.get('SKIN_CLEAN', '1') == '1'
ONLY = None
for a in sys.argv:
    if a.startswith('--only='):
        ONLY = a.split('=')[1].split(',')

MESHES = {}   # name -> dict(objs={objname: (V,F)}, skel=Skel, info=..., sharp=deg)
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


# ----------------------------------------------------------------------------
# bpy helpers (voxel union, decimate, skin)
# ----------------------------------------------------------------------------
def bl_mesh(V, F, name='tmp'):
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    me.update()
    return me


def bl_to_np(me):
    n = len(me.vertices)
    V = np.empty(n * 3)
    me.vertices.foreach_get('co', V)
    V = V.reshape(n, 3)
    me.calc_loop_triangles()
    m = len(me.loop_triangles)
    T = np.empty(m * 3, dtype=np.int32)
    me.loop_triangles.foreach_get('vertices', T)
    return V, T.reshape(m, 3).astype(np.int64)


def compact(V, F):
    used = np.unique(F)
    remap = -np.ones(len(V), np.int64)
    remap[used] = np.arange(len(used))
    return V[used], remap[F]


def _activate(ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def voxel_remesh(V, F, voxel):
    me = bl_mesh(V, F)
    ob = bpy.data.objects.new('tmp_vox', me)
    bpy.context.scene.collection.objects.link(ob)
    _activate(ob)
    me.remesh_voxel_size = voxel
    bpy.ops.object.voxel_remesh()
    V2, F2 = bl_to_np(me)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return ml.fix_orientation(compact(V2, F2))


def decimate(V, F, target):
    if len(F) <= target:
        return V, F
    me = bl_mesh(V, F)
    ob = bpy.data.objects.new('tmp_dec', me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('Dec', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'
    md.ratio = float(target) / len(F)
    md.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    V2, F2 = bl_to_np(me2)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(me2)
    return ml.fix_orientation(compact(V2, F2))


def blob(parts, target, voxel=None, rmin=None, smooth=6, vmax=None):
    """Union of closed parts by voxel remesh -> Taubin smooth -> decimate to ~target triangles.
    The remesh runs at about twice the target density; `rmin` (smallest radius to keep) caps the voxel size."""
    V, F = ml.join(parts)
    if voxel is None:
        area = ml.surface_area((V, F))
        voxel = math.sqrt(2 * area / (2.0 * target))
    if rmin:
        voxel = min(voxel, rmin / 2.5)
    if vmax:
        voxel = min(voxel, vmax)
    V, F = voxel_remesh(V, F, voxel)
    if smooth:
        V = ml.taubin(V, F, iters=smooth)
    V, F = decimate(V, F, target)
    V, F = drop_small_shells(V, F)
    log('   blob voxel %.4f -> %d tris' % (voxel, len(F)))
    return V, F


def clean_mesh(V, F):
    """weld duplicate vertices and make the winding consistent (bmesh), then outward by volume"""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V.tolist()]
    bm.verts.ensure_lookup_table()
    for f in F.tolist():
        try:
            bm.faces.new([vs[f[0]], vs[f[1]], vs[f[2]]])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    V2 = np.array([v.co[:] for v in bm.verts])
    idx = {v.index: i for i, v in enumerate(bm.verts)}
    F2 = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64)
    bm.free()
    return ml.fix_orientation(compact(V2, F2))


def drop_small_shells(V, F, min_tris=60):
    lab, k = ml.components(F, len(V))
    fl = lab[F[:, 0]]
    cnt = np.bincount(fl, minlength=k)
    keep = cnt[fl] >= min_tris
    if keep.all():
        return V, F
    log('   dropped %d tiny shells' % int((cnt < min_tris).sum()))
    return compact(V, F[keep])


def boolean_union(parts):
    """Exact boolean union of many closed, intersecting shells (one modifier, collection operand)."""
    sc = bpy.context.scene
    coll = bpy.data.collections.new('tmp_bool')
    sc.collection.children.link(coll)
    objs = []
    for i, (V, F) in enumerate(parts):
        me = bl_mesh(V, F, 'tb%d' % i)
        ob = bpy.data.objects.new('tb%d' % i, me)
        (sc.collection if i == 0 else coll).objects.link(ob)
        objs.append(ob)
    md = objs[0].modifiers.new('B', 'BOOLEAN')
    md.operation = 'UNION'
    md.solver = 'EXACT'
    md.operand_type = 'COLLECTION'
    md.collection = coll
    md.use_self = True
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(objs[0].evaluated_get(dg))
    V2, F2 = bl_to_np(me2)
    for ob in objs:
        m = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(m)
    bpy.data.collections.remove(coll)
    bpy.data.meshes.remove(me2)
    return clean_mesh(V2, F2)


def skin_mesh(sk, k, levels, spacing_note=''):
    """Skin modifier on the skeleton graph (node radius * k), subsurf `levels`, triangulated."""
    nodes = np.array(sk.nodes)
    edges = [tuple(e) for e in sk.edges]
    # The skin modifier ends a limb flat at its last vertex. Add one vertex beyond every leaf (about one
    # radius further, thinner) so the tip is a blunt cap and the truth end node lies inside the mesh.
    deg = np.zeros(len(nodes), int)
    nbr = {}
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
        nbr.setdefault(a, b)
        nbr.setdefault(b, a)
    ext_pos, ext_r = [], []
    for i in np.where(deg == 1)[0]:
        if i == 0:
            continue   # the trunk base stands on the ground: no extension, flat bottom
        dvec = ml.unit(nodes[i, :3] - nodes[nbr[i], :3])
        ext_pos.append(nodes[i, :3] + dvec * nodes[i, 3] * k * SKIN_EXT_L)
        ext_r.append(nodes[i, 3] * SKIN_EXT_R)
        edges.append((int(i), len(nodes) + len(ext_pos) - 1))
    allpos = np.vstack([nodes[:, :3]] + ([np.array(ext_pos)] if ext_pos else []))
    allr = np.concatenate([nodes[:, 3], np.array(ext_r)])
    nodes = np.hstack([allpos, allr[:, None]])
    me = bpy.data.meshes.new('skin_tmp')
    me.from_pydata(nodes[:, :3].tolist(), edges, [])
    ob = bpy.data.objects.new('skin_tmp', me)
    bpy.context.scene.collection.objects.link(ob)
    _activate(ob)
    bpy.ops.mesh.customdata_skin_add()
    for i, d in enumerate(me.skin_vertices[0].data):
        r = float(nodes[i, 3] * k)
        d.radius = (r, r)
    me.skin_vertices[0].data[0].use_root = True
    m = ob.modifiers.new('Skin', 'SKIN')
    m.use_x_symmetry = m.use_y_symmetry = m.use_z_symmetry = False
    m.branch_smoothing = SKIN_SMOOTH
    s = ob.modifiers.new('Sub', 'SUBSURF')
    s.levels = levels
    s.subdivision_type = 'CATMULL_CLARK'
    ob.modifiers.new('Tri', 'TRIANGULATE')
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    V, F = bl_to_np(me2)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(me2)
    return clean_mesh(V, F) if SKIN_CLEAN else ml.fix_orientation(compact(V, F))


def node_ratio(mesh, sk, skip=()):
    """median of (distance to surface / design radius) over the skeleton nodes of a single-shell mesh"""
    V, F = mesh
    bvh = BVHTree.FromPolygons([tuple(v) for v in V.tolist()], [tuple(f) for f in F.tolist()])
    rs = []
    for i, n in enumerate(sk.nodes):
        loc, nrm, idx, dist = bvh.find_nearest(Vector(n[:3]))
        if loc is None:
            continue
        rs.append(dist / n[3])
    return float(np.median(rs))


def skin_calibrated(sk, levels, k0=1.1):
    k = k0
    for _ in range(2):
        mesh = skin_mesh(sk, k, levels)
        ratio = node_ratio(mesh, sk)
        log('   skin k=%.3f median measured/design radius = %.3f' % (k, ratio))
        k = k / ratio
    mesh = skin_mesh(sk, k, levels)
    log('   skin k=%.3f final, median ratio %.3f' % (k, node_ratio(mesh, sk)))
    return mesh, k


# ----------------------------------------------------------------------------
# registration / ground shift
# ----------------------------------------------------------------------------
def register(name, objs, sk, intended, hard, method, sharp=50, extra=None):
    """Fix orientation, shift to stand on Z=0 centred on XY, store."""
    fixed = {}
    for k, (v, f) in objs.items():
        e = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
        _, cnt = np.unique(e[:, 0] * len(v) + e[:, 1], return_counts=True)
        # closed objects: make every shell point outward (open ones keep the winding they were built with)
        fixed[k] = ml.fix_orientation((v, f)) if (cnt == 2).all() else (v, f)
    objs = fixed
    allV = np.vstack([v for v, f in objs.values()])
    lo, hi = allV.min(0), allV.max(0)
    d = np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    new = {}
    for k, (v, f) in objs.items():
        new[k] = (v + d, f)
    sk.shift(d)
    MESHES[name] = dict(objs=new, skel=sk, intended=intended, hard=hard, method=method, sharp=sharp,
                        extra=extra or {})
    tri = sum(len(f) for v, f in new.values())
    log('built %-22s tris %7d  verts %7d  bbox %s' % (
        name, tri, sum(len(v) for v, f in new.values()),
        np.round(hi - lo, 3).tolist()))


def wanted(name):
    return ONLY is None or name in ONLY


# ----------------------------------------------------------------------------
# meshes
# ----------------------------------------------------------------------------
def rodrigues(v, axis, ang):
    axis = ml.unit(axis)
    return (v * math.cos(ang) + np.cross(axis, v) * math.sin(ang)
            + axis * np.dot(axis, v) * (1 - math.cos(ang)))

def tube_from(sk, name, **kw):
    info = sk.paths[name]
    return ml.tube(info['pos'], info['rad'], **kw)


def poly_lists(V, F):
    return [tuple(v) for v in V.tolist()], [tuple(f) for f in F.tolist()]


def run_checks(name, m):
    """counts, shells, watertight, orientation, zero-area faces, bbox, truth inside/radius checks"""
    objs = m['objs']
    sk = m['skel']
    res = {}
    allV = np.vstack([v for v, f in objs.values()])
    res['vertices'] = int(sum(len(v) for v, f in objs.values()))
    res['triangles'] = int(sum(len(f) for v, f in objs.values()))
    shells = 0
    watertight = True
    open_edges = 0
    nonmanifold_edges = 0
    min_vol = 1e9
    zero_area = 0
    flipped = 0
    for oname, (V, F) in objs.items():
        lab, k = ml.components(F, len(V))
        shells += k
        e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        key = np.sort(e, axis=1)
        u, cnt = np.unique(key[:, 0] * len(V) + key[:, 1], return_counts=True)
        open_edges += int((cnt == 1).sum())
        nonmanifold_edges += int((cnt > 2).sum())
        if (cnt != 2).any():
            watertight = False
        # directed edges used twice mean inconsistent winding
        dkey = e[:, 0] * len(V) + e[:, 1]
        _, dc = np.unique(dkey, return_counts=True)
        flipped += int((dc > 1).sum())
        vols, _ = ml.signed_volumes(V, F)
        min_vol = min(min_vol, float(vols.min()))
        a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        zero_area += int((area < 1e-10).sum())
    res.update(shells=int(shells), watertight=bool(watertight), open_edges=open_edges,
               nonmanifold_edges=nonmanifold_edges, inconsistent_winding_edges=flipped,
               min_shell_signed_volume=min_vol, zero_area_faces=zero_area,
               bbox_min=np.round(allV.min(0), 4).tolist(), bbox_max=np.round(allV.max(0), 4).tolist(),
               size=np.round(allV.max(0) - allV.min(0), 4).tolist())
    # truth inside / radius
    # one BVH per shell: the inside test (nearest face normal) is only reliable on one closed shell at a time
    bvhs = []
    for V, F in objs.values():
        lab, k = ml.components(F, len(V))
        fl = lab[F[:, 0]]
        if k == 1:
            bvhs.append(BVHTree.FromPolygons(*poly_lists(V, F)))
        else:
            for c in range(k):
                bvhs.append(BVHTree.FromPolygons(*poly_lists(*compact(V, F[fl == c]))))
    inside_fail, rad_fail, rad_checked, inside_checked = [], [], 0, 0
    ratios = []
    end_effect = []
    degs = np.zeros(len(sk.nodes), int)
    for a, b in sk.edges:
        degs[a] += 1
        degs[b] += 1
    leaves = [int(i) for i in np.where(degs == 1)[0]]
    for i, n in enumerate(sk.nodes):
        p = Vector(n[:3])
        ins = False
        best = 0.0
        for b in bvhs:
            loc, nrm, idx, dist = b.find_nearest(p)
            if loc is None:
                continue
            if (p - loc).dot(nrm) < 0:
                ins = True
                # an inside test on an open shell can be fooled far from the shell: only shells within
                # three design radii count for the radius comparison
                if dist <= 3.0 * n[3]:
                    best = max(best, dist)
        if i not in sk.skip_inside_check:
            inside_checked += 1
            if not ins:
                inside_fail.append(i)
        if i not in sk.skip_radius_check and i not in sk.skip_inside_check and ins and best > 0:
            rad_checked += 1
            ratios.append(best / n[3])
            if abs(best - n[3]) > 0.25 * n[3]:
                # a node close to a leaf of the graph: the nearest surface is the end cap, not the side
                near_leaf = any(np.linalg.norm(np.array(sk.nodes[l][:3]) - np.array(n[:3])) < 1.6 * n[3]
                                for l in leaves)
                if near_leaf and best < n[3]:
                    end_effect.append(i)
                else:
                    rad_fail.append((i, round(best, 5), round(n[3], 5)))
    owner = {}
    for c in sk.chains:
        for i in c['path']:
            owner.setdefault(i, c['name'])
    res['inside_fail_by_chain'] = {}
    for i in inside_fail:
        res['inside_fail_by_chain'][owner[i]] = res['inside_fail_by_chain'].get(owner[i], 0) + 1
    res['radius_fail_by_chain'] = {}
    res['radius_ratio_by_chain'] = {}
    for i, b, r in rad_fail:
        res['radius_fail_by_chain'][owner[i]] = res['radius_fail_by_chain'].get(owner[i], 0) + 1
    res['truth_nodes'] = len(sk.nodes)
    res['inside_checked'] = inside_checked
    res['inside_fail'] = len(inside_fail)
    res['inside_fail_ids'] = inside_fail[:20]
    res['radius_checked'] = rad_checked
    res['radius_fail'] = len(rad_fail)
    res['radius_fail_end_effect'] = len(end_effect)
    res['radius_fail_examples'] = rad_fail[:8]
    res['radius_ratio_median'] = float(np.median(ratios)) if ratios else None
    res['radius_ratio_p5_p95'] = [float(np.percentile(ratios, 5)), float(np.percentile(ratios, 95))] if ratios else None
    res['skipped_radius_nodes'] = len(sk.skip_radius_check)
    return res


# ----------------------------------------------------------------------------
# scene writing
# ----------------------------------------------------------------------------
def make_object(name, V, F, coll, sharp_deg):
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(sharp_deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) <= lim
        else:
            e.smooth = True
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def write_scene(path, names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    x0 = 0.0
    for nm in names:
        m = MESHES[nm]
        coll = bpy.data.collections.new(nm)
        sc.collection.children.link(coll)
        for oname, (V, F) in m['objs'].items():
            make_object(oname, V, F, coll, m['sharp'])
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)


def dump_all():
    for nm, m in MESHES.items():
        Vs, Fs, ids, off = [], [], [], 0
        for k, (oname, (V, F)) in enumerate(m['objs'].items()):
            Vs.append(V)
            Fs.append(F + off)
            ids.append(np.full(len(F), k))
            off += len(V)
        np.savez_compressed(os.path.join(DUMP, nm + '.npz'), V=np.vstack(Vs).astype(np.float32),
                            F=np.vstack(Fs).astype(np.int32), obj=np.concatenate(ids).astype(np.int16))


def mesh_hash(m):
    h = hashlib.md5()
    for oname, (V, F) in m['objs'].items():
        h.update(np.round(V, 5).astype(np.float64).tobytes())
        h.update(F.astype(np.int64).tobytes())
    return h.hexdigest()




# =====================================================================================================
# HELD-OUT SHAPES (review).  Everything above this line is copied unchanged from ../../../meshes/build_meshes.py
# (helpers, register, checks, scene writing).  Below: eight new shapes none of the method builders saw.
# Truth is written from the construction data, as in the original builder.
# =====================================================================================================
def solid_sheet(poly, thick, rings=6):
    """closed thin slab over a (roughly planar) polygon: fan from the centroid, `rings` concentric rings,
    offset +-thick/2 along the polygon's mean normal, side wall along the outline. Outward winding fixed after."""
    P = np.asarray(poly, float)
    c = P.mean(0)
    n = np.zeros(3)
    for i in range(len(P)):
        n += np.cross(P[i] - c, P[(i + 1) % len(P)] - c)
    n = ml.unit(n)
    k = len(P)
    lay = []
    for s in np.linspace(1.0 / rings, 1.0, rings):
        lay.append(c + s * (P - c))
    verts, faces = [], []

    def side(sign):
        off = n * thick / 2 * sign
        base = len(verts_flat)
        verts_flat.append(c + off)
        for L in lay:
            for p in L:
                verts_flat.append(p + off)
        fs = []
        for j in range(k):
            j1 = (j + 1) % k
            fs.append((base, base + 1 + j, base + 1 + j1))
        for r in range(rings - 1):
            a0 = base + 1 + r * k
            b0 = a0 + k
            for j in range(k):
                j1 = (j + 1) % k
                fs.append((a0 + j, b0 + j, b0 + j1))
                fs.append((a0 + j, b0 + j1, a0 + j1))
        return base, fs
    verts_flat = []
    bt, ft = side(1)
    bb, fb = side(-1)
    fb = [(a, cc, b) for a, b, cc in fb]
    # side wall between the outer rings
    ot = bt + 1 + (rings - 1) * k
    ob = bb + 1 + (rings - 1) * k
    fw = []
    for j in range(k):
        j1 = (j + 1) % k
        fw.append((ot + j, ob + j, ob + j1))
        fw.append((ot + j, ob + j1, ot + j1))
    V = np.array(verts_flat)
    F = np.array(ft + fb + fw, dtype=np.int64)
    return ml.fix_orientation((V, F))


def close_chain_to(sk, end_idx):
    """make the last chain end on an existing node (closes a cycle): the chain's own last node is removed."""
    c = sk.chains[-1]
    last = c['path'][-1]
    assert last == len(sk.nodes) - 1
    sk.nodes.pop()
    sk.edges = [[end_idx if a == last else a, end_idx if b == last else b] for a, b in sk.edges]
    c['path'][-1] = end_idx
    c['nodes'][-1] = end_idx
    sk.paths[c['name']]['idx'][-1] = end_idx


# ----------------------------------------------------------------------------
# REVIEW OF ROUND 2: seven held-out shapes, built by the reviewer AFTER round 2 was finished, so no threshold of round 2 was fitted on them.
# None of them is in meshes/out, methods/review/heldout, 7301_quick_rig/review/newshapes or 7301_round2/newshapes2.
# Truth chains are what a rigger would place: chains start on the parent's centre line (as in every other truth file), `bones` is the bone
# count a rigger would give the chain. Limbs are built as tubes that start inside the body (round cap) and are unioned by voxel remesh.
# ----------------------------------------------------------------------------
def limb_tube(sk, name, parent_r, sides=10, flat=None, ref_up=None, rmax=None):
    """tube of a child chain from where it leaves the parent (nodes closer than 0.6 x parent radius to the start are left out, the round cap
    then sits inside the body); nodes within 1.5 parent radii of the start are not radius-checked (their design radius blends into the parent)."""
    info = sk.paths[name]
    pos, rad = info['pos'], info['rad'].copy()
    d = np.linalg.norm(pos - pos[0], axis=1)
    i0 = max(1, int(np.argmax(d > 0.6 * parent_r)) - 1)
    sk.skip_radius_check |= set(int(info['idx'][i]) for i in range(len(pos)) if d[i] < 1.5 * parent_r)
    r = rad[i0:]
    if rmax is not None:
        r = np.minimum(r, rmax)
    if flat is not None:                      # flat cross-section: (width semi-axis, thickness semi-axis) per node
        r = np.stack([np.maximum(r * flat, r), r], axis=1)
    return ml.tube(pos[i0:], r, sides=sides, ref_up=ref_up)


def build_frog():
    """a squat frog: fat body, short front legs, long folded hind legs (Z shape), no neck."""
    log('frog')
    sk = ml.Skel('frog')
    sk.add_chain('spine', [(0, 0.045, 0.035), (0, 0.0, 0.042), (0, -0.04, 0.046), (0, -0.068, 0.045)], [0.028, 0.034, 0.03, 0.018], spacing=0.006, bones=3)
    parts = [tube_from(sk, 'spine', sides=20)]
    for side, sx in (('L', 1), ('R', -1)):
        sk.add_chain('arm.' + side, [(0, 0, 0), (sx * 0.03, -0.035, 0.028), (sx * 0.042, -0.045, 0.012), (sx * 0.05, -0.058, 0.003)], [0.03, 0.008, 0.007, 0.006],
                     parent='spine', at=0.68, spacing=0.004, bones=2)
        parts.append(limb_tube(sk, 'arm.' + side, 0.03))
        sk.add_chain('leg.' + side, [(0, 0, 0), (sx * 0.04, 0.035, 0.03), (sx * 0.066, -0.004, 0.022), (sx * 0.062, 0.036, 0.009), (sx * 0.075, 0.0, 0.003)],
                     [0.03, 0.012, 0.009, 0.007, 0.006], parent='spine', at=0.12, spacing=0.004, bones=4)
        parts.append(limb_tube(sk, 'leg.' + side, 0.03))
    V, F = blob(parts, 14000, vmax=0.0012)
    register('frog', {'frog': (V, F)}, sk, 'Review of round 2: a squat frog.', 'Fat body, long folded hind legs leaving the body sideways.', 'tubes, voxel union', sharp=60)


def build_lizard():
    """a lizard: long low body, long tapering tail, four legs splayed sideways, head on a short neck."""
    log('lizard')
    sk = ml.Skel('lizard')
    sk.add_chain('spine', [(0, 0.05, 0.03), (0, -0.05, 0.033), (0, -0.13, 0.034), (0, -0.2, 0.034)], [0.022, 0.026, 0.016, 0.017], spacing=0.008, bones=4)
    sk.add_chain('tail', [(0, 0, 0), (0, 0.12, 0.024), (0.02, 0.2, 0.014), (0.05, 0.28, 0.006)], [0.022, 0.015, 0.009, 0.004], parent='spine', at=0.0, spacing=0.008, bones=4)
    parts = [tube_from(sk, 'spine', sides=18), limb_tube(sk, 'tail', 0.02, sides=14)]
    for side, sx in (('L', 1), ('R', -1)):
        for nm, at in (('arm', 0.62), ('leg', 0.06)):
            y0 = float(sk.point_on('spine', at)[0][1])      # the legs leave the body sideways at the attach point
            sk.add_chain('%s.%s' % (nm, side), [(0, 0, 0), (sx * 0.05, y0, 0.032), (sx * 0.08, y0 - 0.01, 0.016), (sx * 0.095, y0 - 0.03, 0.002)], [0.024, 0.008, 0.007, 0.005],
                         parent='spine', at=at, spacing=0.006, bones=3)
            parts.append(limb_tube(sk, '%s.%s' % (nm, side), 0.024))
    V, F = blob(parts, 16000, vmax=0.0018)
    register('lizard', {'lizard': (V, F)}, sk, 'Review of round 2: a lizard.', 'Legs leave a low body sideways; a long tail from the hips.', 'tubes, voxel union', sharp=60)


def build_mannequin():
    """a plain human figure in an A pose: torso, neck, head, arms with elbows, legs with knees and feet."""
    log('mannequin')
    sk = ml.Skel('mannequin')
    sk.add_chain('spine', [(0, 0, 0.95), (0, 0.01, 1.14), (0, 0, 1.32), (0, 0, 1.46), (0, 0, 1.62)], [0.13, 0.12, 0.14, 0.05, 0.095], spacing=0.02, bones=4)
    parts = [tube_from(sk, 'spine', sides=24), ml.ellipsoid((0, -0.01, 1.62), (0.085, 0.1, 0.115), nlat=16, nlon=24)]
    for side, sx in (('L', 1), ('R', -1)):
        sk.add_chain('arm.' + side, [(0, 0, 0), (sx * 0.19, 0.0, 1.40), (sx * 0.33, 0.02, 1.17), (sx * 0.44, -0.02, 0.97), (sx * 0.49, -0.03, 0.88)],
                     [0.13, 0.05, 0.04, 0.03, 0.025], parent='spine', at=0.72, spacing=0.02, bones=4)
        parts.append(limb_tube(sk, 'arm.' + side, 0.13, sides=14))
        sk.add_chain('leg.' + side, [(0, 0, 0), (sx * 0.1, 0.0, 0.88), (sx * 0.11, -0.02, 0.5), (sx * 0.11, 0.01, 0.08), (sx * 0.11, -0.13, 0.025)],
                     [0.13, 0.08, 0.055, 0.04, 0.03], parent='spine', at=0.0, spacing=0.02, bones=4)
        parts.append(limb_tube(sk, 'leg.' + side, 0.13, sides=14))
    V, F = blob(parts, 18000, vmax=0.012)
    register('mannequin', {'mannequin': (V, F)}, sk, 'Review of round 2: a plain human figure.', 'The case an animator cares most about: shoulders, hips, elbows, knees.', 'tubes, voxel union', sharp=60)


def build_elephant():
    """an elephant: big body, four thick legs, a long trunk from the head, two flat ears, a thin tail."""
    log('elephant')
    sk = ml.Skel('elephant')
    sk.add_chain('spine', [(0, 0.38, 0.72), (0, 0.1, 0.74), (0, -0.2, 0.74), (0, -0.45, 0.8), (0, -0.62, 0.82)], [0.26, 0.31, 0.29, 0.2, 0.17], spacing=0.03, bones=4)
    parts = [tube_from(sk, 'spine', sides=24), ml.ellipsoid((0, -0.58, 0.82), (0.17, 0.16, 0.2), nlat=16, nlon=24)]
    sk.add_chain('trunk', [(0, 0, 0), (0, -0.76, 0.7), (0, -0.8, 0.45), (0, -0.74, 0.2)], [0.17, 0.07, 0.05, 0.035], parent='spine', at=1.0, spacing=0.02, bones=4)
    parts.append(limb_tube(sk, 'trunk', 0.17, sides=14))
    sk.add_chain('tail', [(0, 0, 0), (0, 0.5, 0.62), (0, 0.53, 0.42)], [0.26, 0.02, 0.015], parent='spine', at=0.0, spacing=0.02, bones=2)
    parts.append(limb_tube(sk, 'tail', 0.26, sides=8, rmax=0.02))
    for side, sx in (('L', 1), ('R', -1)):
        sk.add_chain('ear.' + side, [(0, 0, 0), (sx * 0.2, -0.5, 0.86), (sx * 0.36, -0.47, 0.8)], [0.17, 0.03, 0.02], parent='spine', at=0.93, spacing=0.02, bones=1, flat=True)
        parts.append(limb_tube(sk, 'ear.' + side, 0.17, sides=12, flat=5.0, ref_up=(0, 1, 0)))
        for nm, at, y in (('arm', 0.55, -0.22), ('leg', 0.12, 0.28)):
            sk.add_chain('%s.%s' % (nm, side), [(0, 0, 0), (sx * 0.17, y, 0.45), (sx * 0.19, y, 0.2), (sx * 0.19, y - 0.03, 0.0)], [0.28, 0.1, 0.09, 0.09],
                         parent='spine', at=at, spacing=0.02, bones=3)
            parts.append(limb_tube(sk, '%s.%s' % (nm, side), 0.28, sides=14))
    V, F = blob(parts, 20000, vmax=0.012)
    register('elephant', {'elephant': (V, F)}, sk, 'Review of round 2: an elephant.', 'Thick short legs, a trunk carrying more length than the head, flat ears.', 'tubes, voxel union', sharp=60)


def build_seal():
    """a seal lying on the ground: a long tapering body, two flat front flippers, two flat hind flippers at the tail end."""
    log('seal')
    sk = ml.Skel('seal')
    sk.add_chain('spine', [(0, 0.42, 0.06), (0, 0.2, 0.13), (0, -0.1, 0.17), (0, -0.35, 0.18), (0, -0.52, 0.17)], [0.05, 0.12, 0.16, 0.1, 0.075], spacing=0.02, bones=5)
    parts = [tube_from(sk, 'spine', sides=22)]
    for side, sx in (('L', 1), ('R', -1)):
        sk.add_chain('flipper.' + side, [(0, 0, 0), (sx * 0.17, -0.2, 0.07), (sx * 0.3, -0.13, 0.02)], [0.16, 0.016, 0.012], parent='spine', at=0.58, spacing=0.012, bones=2, flat=True)
        parts.append(limb_tube(sk, 'flipper.' + side, 0.16, sides=12, flat=3.5, ref_up=(0, 0, 1)))
        sk.add_chain('hind.' + side, [(0, 0, 0), (sx * 0.06, 0.52, 0.05), (sx * 0.12, 0.62, 0.035)], [0.05, 0.014, 0.01], parent='spine', at=0.0, spacing=0.01, bones=1, flat=True)
        parts.append(limb_tube(sk, 'hind.' + side, 0.05, sides=12, flat=3.5, ref_up=(0, 0, 1)))
    V, F = blob(parts, 16000, vmax=0.006)
    register('seal', {'seal': (V, F)}, sk, 'Review of round 2: a seal.', 'Flat flippers from a fat tapering body; two pairs, one at the tail end.', 'tubes, voxel union', sharp=60)


def build_eagle():
    """an eagle in flight: body, head, a flat tail fan, two long flat wings of three segments."""
    log('eagle')
    sk = ml.Skel('eagle')
    sk.add_chain('spine', [(0, 0.22, 0.3), (0, 0.05, 0.3), (0, -0.12, 0.31), (0, -0.25, 0.34)], [0.04, 0.07, 0.06, 0.04], spacing=0.015, bones=3)
    parts = [tube_from(sk, 'spine', sides=20)]
    sk.add_chain('tail', [(0, 0, 0), (0, 0.32, 0.3), (0, 0.43, 0.3)], [0.04, 0.012, 0.01], parent='spine', at=0.0, spacing=0.012, bones=1, flat=True)
    parts.append(limb_tube(sk, 'tail', 0.04, sides=12, flat=6.0, ref_up=(0, 0, 1)))
    for side, sx in (('L', 1), ('R', -1)):
        sk.add_chain('wing.' + side, [(0, 0, 0), (sx * 0.15, 0.0, 0.32), (sx * 0.32, 0.02, 0.335), (sx * 0.5, 0.06, 0.31)], [0.07, 0.016, 0.013, 0.008],
                     parent='spine', at=0.45, spacing=0.015, bones=3, flat=True)
        parts.append(limb_tube(sk, 'wing.' + side, 0.07, sides=12, flat=5.0, ref_up=(0, 0, 1)))
    V, F = blob(parts, 18000, vmax=0.004)
    register('eagle', {'eagle': (V, F)}, sk, 'Review of round 2: an eagle in flight.', 'Long flat wings and a flat tail fan from a small body.', 'tubes, voxel union', sharp=60)


def build_ant():
    """an ant: abdomen, thorax and head in a row, six thin legs from the thorax, two antennae from the head."""
    log('ant')
    sk = ml.Skel('ant')
    sk.add_chain('spine', [(0, 0.045, 0.02), (0, 0.022, 0.019), (0, 0.0, 0.017), (0, -0.022, 0.018), (0, -0.038, 0.02)], [0.009, 0.012, 0.005, 0.005, 0.008], spacing=0.002, bones=3)
    parts = [ml.ellipsoid((0, 0.028, 0.02), (0.011, 0.016, 0.011), nlat=14, nlon=20), ml.ellipsoid((0, -0.002, 0.017), (0.005, 0.012, 0.005), nlat=12, nlon=16),
             ml.ellipsoid((0, -0.03, 0.019), (0.007, 0.008, 0.007), nlat=12, nlon=16), tube_from(sk, 'spine', sides=10)]
    for k, (at, dy) in enumerate([(0.42, -0.012), (0.5, 0.0), (0.58, 0.014)]):
        for side, sx in (('L', 1), ('R', -1)):
            nm = 'leg_%d.%s' % (k, side)
            sk.add_chain(nm, [(0, 0, 0), (sx * 0.012, dy * 0.6, 0.026), (sx * 0.026, dy * 1.3, 0.014), (sx * 0.033, dy * 1.8, 0.0006)], [0.005, 0.0012, 0.001, 0.0008],
                         parent='spine', at=at, spacing=0.0015, bones=3)
            parts.append(limb_tube(sk, nm, 0.005, sides=8))
    for side, sx in (('L', 1), ('R', -1)):
        nm = 'antenna.' + side
        sk.add_chain(nm, [(0, 0, 0), (sx * 0.005, -0.048, 0.03), (sx * 0.012, -0.062, 0.027)], [0.008, 0.0009, 0.0008], parent='spine', at=1.0, spacing=0.0015, bones=2)
        parts.append(limb_tube(sk, nm, 0.008, sides=8))
    V, F = blob(parts, 20000, vmax=0.0004)
    register('ant', {'ant': (V, F)}, sk, 'Review of round 2: an ant.', 'Three pairs of thin legs from one short body part, antennae on the head.', 'ellipsoids + tubes, voxel union', sharp=60)


def main():
    t0 = time.time()
    steps = [build_frog, build_lizard, build_mannequin, build_elephant, build_seal, build_eagle, build_ant]
    for fn in steps:
        if ONLY is None or fn.__name__[6:] in ONLY:
            fn()
        log('   t=%.0fs' % (time.time() - t0))
    names = list(MESHES.keys())
    checks = {}
    for nm in names:
        checks[nm] = run_checks(nm, MESHES[nm])
        c = checks[nm]
        log('check %-22s tris %7d shells %3d wt %s inside_fail %d/%d radius_fail %d/%d median %s' % (
            nm, c['triangles'], c['shells'], c['watertight'], c['inside_fail'], c['inside_checked'],
            c['radius_fail'], c['radius_checked'],
            None if c['radius_ratio_median'] is None else round(c['radius_ratio_median'], 3)))
    json.dump(checks, open(os.path.join(OUT, 'checks.json'), 'w'), indent=1)
    manifest = {}
    for nm in names:
        m = MESHES[nm]
        m['skel'].to_json(os.path.join(OUT, nm + '.skel.json'))
        c = checks[nm]
        manifest[nm] = {'objects': list(m['objs'].keys()), 'vertices': c['vertices'], 'triangles': c['triangles'],
                        'size_m': c['size'], 'watertight': c['watertight'], 'shells': c['shells'],
                        'truth_nodes': len(m['skel'].nodes), 'truth_chains': len(m['skel'].chains),
                        'intended_use': m['intended'], 'what_makes_it_hard': m['hard'], 'built_with': m['method']}
    json.dump(manifest, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1)
    dump_all()
    for nm in names:
        write_scene(os.path.join(OUT, nm + '.blend'), [nm])
    open(os.path.join(OUT, 'build_log.txt'), 'w').write('\n'.join(LOG))
    log('done in %.0fs' % (time.time() - t0))


main()
