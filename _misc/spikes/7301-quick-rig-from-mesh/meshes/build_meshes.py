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


# ---- duck -------------------------------------------------------------------
def duck_parts():
    P = []
    ax = ml.unit((0, 1, 0.18))
    c = np.array([0, 0.005, 0.034])
    P.append(ml.ellipsoid(c, (0.05, 0.036, 0.033), ml.frame_from_dir(ax)))
    P.append(ml.ellipsoid((0, -0.032, 0.078), (0.025, 0.025, 0.025)))
    P.append(ml.tube([(0, -0.022, 0.05), (0, -0.027, 0.062), (0, -0.031, 0.074)], [0.022, 0.021, 0.021],
                     sides=20, cap0='round', cap1='round'))
    P.append(ml.ellipsoid((0, -0.062, 0.072), (0.018, 0.0145, 0.0062), ml.frame_from_dir((0, -1, -0.12))))
    P.append(ml.tube([(0, 0.04, 0.04), (0, 0.055, 0.05), (0, 0.065, 0.066)], [0.015, 0.0095, 0.0045],
                     sides=14))
    for sx in (-1, 1):
        d = ml.unit((sx * 0.12, 1, 0.22))
        P.append(ml.ellipsoid((sx * 0.034, 0.01, 0.04), (0.03, 0.0085, 0.018), ml.frame_from_dir(d)))
    return P


def duck_skel():
    sk = ml.Skel('duck_rubber')
    sk.add_chain('body', [(0, 0.0395, 0.0402), (0, 0.005, 0.034), (0, -0.02, 0.036)], [0.0165, 0.033, 0.028],
                 spacing=0.008, bones=2)
    sk.add_chain('neck', [(0, -0.02, 0.036), (0, -0.026, 0.055), (0, -0.031, 0.076)], [0.027, 0.022, 0.024],
                 parent='body', at=1.0, spacing=0.008, bones=1)
    sk.add_chain('head', [(0, -0.031, 0.076), (0, -0.045, 0.074), (0, -0.07, 0.072)], [0.024, 0.018, 0.0062],
                 parent='neck', at=1.0, spacing=0.008, bones=2)
    sk.add_chain('tail', [(0, 0.0395, 0.0402), (0, 0.047, 0.045), (0, 0.055, 0.052), (0, 0.064, 0.064)],
                 [0.0165, 0.0125, 0.0085, 0.004],
                 parent='body', at=0.0, spacing=0.006, bones=1)
    for nm, sx in (('wing_L', 1), ('wing_R', -1)):
        sk.add_chain(nm, [(0, 0.005, 0.034), (sx * 0.034, 0.008, 0.038), (sx * 0.037, 0.03, 0.046)],
                     [0.033, 0.012, 0.007], parent='body', at=0.45, spacing=0.008, bones=1)
        for i in sk.chains[-1]['path'][1:]:
            sk.skip_radius_check.add(i)
    return sk


def build_duck():
    log('duck_rubber')
    parts = duck_parts()
    V, F = blob(parts, 8000, rmin=0.0062, vmax=0.0022)
    sk = duck_skel()
    register('duck_rubber', {'duck_rubber': (V, F)}, sk,
             'Blob test: centre-line methods that over-branch; a rig with body, neck, head, tail and two wings.',
             'It is a blob: no tube shapes; the head, body and wings are all fat and merge.',
             'six ellipsoids + two tubes, voxel remesh 2.2 mm, smoothed, decimated', sharp=60)
    # low poly
    V2, F2 = decimate(V, F, 400)
    log('   lowpoly %d tris' % len(F2))
    sk2 = duck_skel()
    register('duck_rubber_lowpoly', {'duck_rubber_lowpoly': (V2, F2)}, sk2,
             'The same duck at about 400 triangles: does the method still find the shape on a coarse mesh?',
             'Coarse faces, so the surface distance is noisy and features such as the beak are a few triangles.',
             'the duck decimated (collapse) to 400 triangles', sharp=60)


# ---- trees ------------------------------------------------------------------
def build_tree_skel(spacing, seed=7, name='tree_bare'):
    rng = np.random.RandomState(seed)
    sk = ml.Skel(name)
    sk.add_chain('trunk', [(0, 0, 0), (0.03, 0.02, 0.7), (-0.02, 0.03, 1.4), (0.02, -0.02, 2.1),
                           (0.0, 0.0, 2.8), (0.03, 0.02, 3.4), (0, 0, 3.85)],
                 [0.16, 0.125, 0.10, 0.085, 0.065, 0.04, 0.012], spacing=spacing, bones=6)

    def grow(p, d, L, n, bend, up):
        pts = [np.array(p, float)]
        step = L / n
        for _ in range(n):
            d = ml.unit(d + rng.normal(0, bend, 3) + np.array([0, 0, up]))
            pts.append(pts[-1] + d * step)
        return np.array(pts)

    def radii(r0, rtip, n):
        i = np.arange(n + 1) / n
        return rtip + (r0 - rtip) * (1 - i) ** 1.2

    az0 = rng.uniform(0, 2 * np.pi)
    for k, f in enumerate([0.42, 0.50, 0.58, 0.66, 0.74]):
        pos, tan, r_par, _ = sk.point_on('trunk', f)
        az = az0 + k * 2 * np.pi / 5 + rng.uniform(-0.25, 0.25)
        al = np.deg2rad(rng.uniform(42, 66))
        d = np.array([math.sin(al) * math.cos(az), math.sin(al) * math.sin(az), math.cos(al)])
        L = rng.uniform(1.3, 1.8) - 0.1 * k
        n = 5
        ctrl = grow(pos, d, L, n, 0.18, 0.12)
        nm = 'limb_%d' % k
        r0 = r_par * 0.55
        sk.add_chain(nm, ctrl, radii(r0, 0.012, n), parent='trunk', at=f, spacing=spacing, bones=4)
        for j, f2 in enumerate([rng.uniform(0.3, 0.45), rng.uniform(0.62, 0.8)]):
            p2, t2, r2, _ = sk.point_on(nm, f2)
            perp = np.cross(t2, rng.normal(size=3))
            be = np.deg2rad(rng.uniform(32, 55))
            d2 = rodrigues(t2, perp, be)
            nm2 = '%s_b%d' % (nm, j)
            n2 = 4
            c2 = grow(p2, d2, rng.uniform(0.6, 0.9), n2, 0.2, 0.15)
            sk.add_chain(nm2, c2, radii(r2 * 0.6, 0.005, n2), parent=nm, at=f2, spacing=spacing, bones=3)
            for m in range(rng.randint(1, 3)):
                f3 = rng.uniform(0.45, 0.85) if m else rng.uniform(0.25, 0.45)
                p3, t3, r3, _ = sk.point_on(nm2, f3)
                perp3 = np.cross(t3, rng.normal(size=3))
                d3 = rodrigues(t3, perp3, np.deg2rad(rng.uniform(30, 55)))
                nm3 = '%s_t%d' % (nm2, m)
                c3 = grow(p3, d3, rng.uniform(0.3, 0.45), 3, 0.25, 0.2)
                sk.add_chain(nm3, c3, radii(r3 * 0.6, 0.0025, 3), parent=nm2, at=f3, spacing=spacing, bones=2)
    return sk


def tree_tubes(sk, sides, cap0='round'):
    parts = []
    for c in sk.chains:
        info = sk.paths[c['name']]
        base = 'round' if (c['parent'] is None or cap0 == 'round') else 'open'
        parts.append(ml.tube(info['pos'], info['rad'], sides=sides, cap0=base, cap1='round', cap_rings=3))
    return parts


def build_trees():
    log('tree_bare')
    t0 = time.time()
    sk = build_tree_skel(0.03)
    tips = sum(1 for n in range(len(sk.nodes)) if sum(n in e for e in sk.edges) == 1)
    log('   tips (incl. root end):', tips, 'chains', len(sk.chains), 'nodes', len(sk.nodes))
    mesh = boolean_union(tree_tubes(sk, 16))
    log('   boolean union %.0fs -> %d tris' % (time.time() - t0, len(mesh[1])))
    register('tree_bare', {'tree_bare': mesh}, sk,
             'Branching test: leafless tree, 3 levels of branching, thin twigs. Compare centre-line graphs.',
             'Thin twigs (5 mm) next to a thick trunk; many branch points; slight bends.',
             'one swept tube per branch (16 sides, 3 cm rings), exact boolean union into one shell', sharp=80)
    sk2 = build_tree_skel(0.03)
    parts = tree_tubes(sk2, 12, cap0='open')
    objs = {}
    for c, p in zip(sk2.chains, parts):
        objs['tree_bare_shells_' + c['name']] = p
    register('tree_bare_shells', objs, sk2,
             'The same tree the way tree assets usually come: one tube per branch, not joined, intersecting.',
             'Many shells; open ends inside the parent; no watertight volume as a whole.',
             'one swept tube per chain (12 sides), branch base ends open, trunk base and all tips capped (round)',
             sharp=80)
    log('tree_bare_dense')
    t0 = time.time()
    sk3 = build_tree_skel(0.009)
    mesh3 = boolean_union(tree_tubes(sk3, 44))
    log('   boolean union %.0fs -> %d tris' % (time.time() - t0, len(mesh3[1])))
    register('tree_bare_dense', {'tree_bare_dense': mesh3}, sk3,
             'Speed test: the same tree at about 250k triangles.',
             'Size: slow methods that sample every vertex get 8 times the work.',
             'as tree_bare with 44 sides and 9 mm rings, exact boolean union', sharp=80)


# ---- group B ------------------------------------------------------------------
def tentacle_data():
    s = np.linspace(0, 1, 8)
    ctrl = np.stack([0.17 * np.sin(2 * np.pi * s), 0.03 * np.sin(np.pi * s), 1.3 * s], 1)
    rad = [0.055, 0.05, 0.042, 0.034, 0.026, 0.018, 0.01, 0.004]
    sk = ml.Skel('tentacle')
    sk.add_chain('tentacle', ctrl, rad, spacing=0.014, bones=6)
    info = sk.paths['tentacle']
    mesh = ml.tube(info['pos'], info['rad'], sides=20, cap0='round', cap1='round', cap_rings=4)
    return mesh, sk


def build_tentacle():
    log('tentacle')
    (V, F), sk = tentacle_data()
    log('   path length %.3f m' % sk.paths['tentacle']['length'])
    register('tentacle', {'tentacle': (V, F)}, sk,
             'Single chain: bendy bones along a curved tube; the base for Quick Bendy Bone.',
             'Strong taper (11 to 1 mm radius); S bend.',
             'one swept tube, 20 sides, round caps', sharp=80)
    log('tentacle_open')
    (V, F), sk = tentacle_data()
    side = 20
    capn = 1 + 5 * side
    F = F[~np.all(F < capn, axis=1)]            # base cap removed
    rng = np.random.RandomState(3)
    cent = V[F].mean(1)
    keep = np.ones(len(F), bool)
    zs = V[:, 2]
    for z in (0.3, 0.55, 0.8, 1.05):            # four holes on random sides
        i = np.argmin(np.abs(cent[:, 2] - z) + rng.uniform(0, 0.2, len(F)))
        keep &= np.linalg.norm(cent - cent[i], axis=1) > 0.028 * (1 - z / 1.6)
    F = F[keep]
    V, F = compact(V, F)
    register('tentacle_open', {'tentacle_open': (V, F)}, sk,
             'The tentacle with the base cap removed and four holes: methods that need a watertight mesh.',
             'Not watertight: inside/outside tests and volume methods break; surface methods still work.',
             'the tentacle with base cap and four face patches deleted', sharp=80)


def build_snake():
    log('snake_coiled')
    turns = 2.3
    th = np.linspace(0, turns * 2 * np.pi, 44)
    s = th / th[-1]
    r = 0.11 + 0.085 * th / (2 * np.pi)
    rad = np.interp(s, [0, 0.12, 0.3, 0.8, 0.93, 0.97, 1.0], [0.005, 0.014, 0.019, 0.022, 0.0215, 0.0235, 0.016])
    z = rad + 0.08 * np.clip((s - 0.9) / 0.1, 0, 1) ** 2 * (3 - 2 * np.clip((s - 0.9) / 0.1, 0, 1))
    ctrl = np.stack([r * np.cos(th), r * np.sin(th), z], 1)
    sk = ml.Skel('snake_coiled')
    sk.add_chain('snake', ctrl, rad, spacing=0.012, bones=14)
    info = sk.paths['snake']
    log('   length %.3f m' % info['length'])
    mesh = ml.tube(info['pos'], info['rad'], sides=14, cap0='round', cap1='round', cap_rings=3)
    register('snake_coiled', {'snake_coiled': mesh}, sk,
             'Long chain that coils: needs many bones along one path; passes must not merge.',
             'Neighbouring passes lie about one diameter apart (surface gap about 4 cm) and a method that smooths or '
             'thins by distance may bridge them.',
             'one swept tube along a spiral, 14 sides', sharp=80)


def build_tail():
    log('tail_fluffy')
    ctrl = [(0, 0, 0), (0, 0.04, 0.15), (0, 0.12, 0.28), (0, 0.24, 0.36), (0, 0.36, 0.37), (0, 0.46, 0.34),
            (0, 0.52, 0.3)]
    rad = [0.018, 0.04, 0.074, 0.085, 0.07, 0.035, 0.004]
    sk = ml.Skel('tail_fluffy')
    sk.add_chain('tail', ctrl, rad, spacing=0.008, bones=5)
    info = sk.paths['tail']
    r2 = np.stack([info['rad'], info['rad'] * 0.88], 1)
    mesh = ml.tube(info['pos'], r2, sides=28, cap0='round', cap1='round', ref_up=(1, 0, 0), cap_rings=5)
    register('tail_fluffy', {'tail_fluffy': mesh}, sk,
             'Chain with a fat middle and thin ends; Bendy Bone width and envelope test.',
             'Radius changes by a factor of 20 along the chain; cross-section is slightly oval.',
             'one swept tube with an oval section (width radius = truth radius, thickness 88 %)', sharp=80)


def build_hose():
    log('hose_loop')
    th = np.linspace(0, 2 * np.pi, 18, endpoint=False)
    R = 0.3 + 0.015 * np.sin(2 * th + 0.5)
    ctrl = np.stack([R * np.cos(th), R * np.sin(th), 0.05 * np.sin(3 * th)], 1)
    sk = ml.Skel('hose_loop')
    sk.add_chain('hose', ctrl, np.full(18, 0.02), spacing=0.012, bones=8, closed=True)
    info = sk.paths['hose']
    mesh = ml.tube(info['pos'], info['rad'], sides=16, closed=True)
    register('hose_loop', {'hose_loop': mesh}, sk,
             'A closed loop: a cycle has no ends, so end-based logic fails; a rig needs a break point.',
             'Zero end points and zero branch points; the graph is one cycle.',
             'one closed swept tube (torus-like, wavy in Z)', sharp=80)


# ---- group C --------------------------------------------------------------------
def tube_from(sk, name, **kw):
    info = sk.paths[name]
    return ml.tube(info['pos'], info['rad'], **kw)


def build_octopus():
    log('octopus')
    sk = ml.Skel('octopus')
    sk.add_chain('head', [(0, 0, 0.10), (0, 0, 0.15), (0, 0, 0.19)], [0.06, 0.073, 0.064], spacing=0.015, bones=1)
    parts = [ml.ellipsoid((0, 0, 0.15), (0.075, 0.075, 0.085), nlat=24, nlon=40)]
    for sx in (-1, 1):
        parts.append(ml.ellipsoid((sx * 0.032, -0.062, 0.172), (0.016, 0.012, 0.016)))
    arm_rad = [0.03, 0.022, 0.016, 0.011, 0.007, 0.0045]
    for k in range(8):
        a = np.deg2rad(k * 45 + 10)
        dr = np.array([math.cos(a), math.sin(a), 0])
        tg = np.array([-math.sin(a), math.cos(a), 0])
        ctrl = [(0, 0, .10),
                dr * 0.05 + tg * 0.0 + [0, 0, 0.085],
                dr * 0.10 + tg * 0.012 + [0, 0, 0.05],
                dr * 0.155 + tg * 0.04 + [0, 0, 0.026],
                dr * 0.20 + tg * 0.085 + [0, 0, 0.03],
                dr * 0.225 + tg * 0.13 + [0, 0, 0.055]]
        nm = 'arm_%d' % k
        sk.add_chain(nm, ctrl, arm_rad, parent='head', at=0.0, spacing=0.012, bones=4)
        parts.append(tube_from(sk, nm, sides=14, cap0='round', cap1='round'))
    V, F = blob(parts, 14000, rmin=0.0045, vmax=0.0016)
    register('octopus', {'octopus': (V, F)}, sk,
             'Radial branching: eight arms leave one head; test of a many-way branch point.',
             'Eight branches meet at the head; arms curl and nearly touch the ground; thin tips.',
             'ellipsoid head + eight swept tubes, voxel remesh 1.6 mm, smoothed, decimated', sharp=60)


def build_starfish():
    log('starfish')
    sk = ml.Skel('starfish')
    parts = [ml.ellipsoid((0, 0, 0.0), (0.04, 0.04, 0.0145))]
    for k in range(5):
        a = np.deg2rad(90 + 72 * k)
        dr = np.array([math.cos(a), math.sin(a), 0])
        tg = np.array([-math.sin(a), math.cos(a), 0])
        ctrl = [(0, 0, 0.004)]
        for t, lat in zip([0.035, 0.075, 0.115, 0.15], [0, 0.006, 0.01, 0.006]):
            ctrl.append(dr * t + tg * lat + [0, 0, 0.004 * (1 - t / 0.15)])
        rad = [0.032, 0.026, 0.018, 0.0105, 0.0045]
        nm = 'arm_%d' % k
        if k == 0:
            sk.add_chain(nm, ctrl, rad, spacing=0.01, bones=3, flat=True)
        else:
            sk.add_chain(nm, ctrl, rad, parent='arm_0', at=0.0, spacing=0.01, bones=3, flat=True)
        info = sk.paths[nm]
        r2 = np.stack([info['rad'], info['rad'] * 0.5], 1)
        parts.append(ml.tube(info['pos'], r2, sides=14, ref_up=(0, 0, 1), cap_rings=3))
    V, F = blob(parts, 9000, voxel=0.0016)
    sk.skip_radius_check = set(sk.flat_nodes)
    register('starfish', {'starfish': (V, F)}, sk,
             'Flat radial shape: five arms in a plane, thin in Z; thickness is not the width.',
             'Thin sheet: surface distance measures half thickness, not half width; truth radius is the in-plane width.',
             'central lens + five flattened tubes, voxel remesh 1.6 mm, smoothed, decimated', sharp=60)


def build_glove():
    log('glove_hand')
    sk = ml.Skel('glove_hand')
    sk.add_chain('palm', [(0, 0, 0.01), (0, 0, 0.06), (0, 0, 0.105)], [0.02, 0.02, 0.02], spacing=0.01, bones=2,
                 flat=True)
    parts = []
    parts.append(ml.ellipsoid((0, 0, 0.07), (0.046, 0.018, 0.052), nlat=24, nlon=40))
    parts.append(ml.tube([(0, 0, 0), (0, 0, 0.025), (0, 0, 0.055)], [(0.037, 0.022), (0.033, 0.02), (0.036, 0.021)],
                         sides=28, cap0='flat', cap1='round', ref_up=(0, 1, 0)))
    fingers = [('pinky', -0.0325, -14, 0.062, 0.0092), ('ring', -0.011, -6, 0.078, 0.0098),
               ('middle', 0.0105, 2, 0.088, 0.0100), ('index', 0.032, 10, 0.075, 0.0098)]
    for nm, x0, ang, L, r in fingers:
        a = np.deg2rad(ang)
        d = np.array([math.sin(a), 0, math.cos(a)])
        base = np.array([x0, 0, 0.098])
        pts = [base, base + d * L * 0.4 + [0, -0.002, 0], base + d * L * 0.75 + [0, -0.004, 0],
               base + d * L + [0, -0.005, 0]]
        rr = [r, r, r * 0.97, r * 0.85]
        parts.append(ml.tube(pts, [(q, q * 0.85) for q in rr], sides=16, ref_up=(0, 1, 0), cap_rings=4))
        sk.add_chain(nm, [(0, 0, 0.105)] + [list(p) for p in pts], [0.02] + rr, parent='palm', at=1.0,
                     spacing=0.008, bones=4)
    # thumb
    a = np.deg2rad(58)
    d = np.array([math.sin(a), 0, math.cos(a)])
    base = np.array([0.036, 0.0, 0.066])
    pts = [base, base + d * 0.022 + [0, -0.003, 0], base + d * 0.045 + [0, -0.006, 0],
           base + d * 0.062 + [0, -0.008, 0]]
    rr = [0.0125, 0.0118, 0.0105, 0.009]
    parts.append(ml.tube(pts, [(q, q * 0.9) for q in rr], sides=16, ref_up=(0, 1, 0), cap_rings=4))
    sk.add_chain('thumb', [(0, 0, 0.07)] + [list(p) for p in pts], [0.02] + rr, parent='palm', at=0.6,
                 spacing=0.008, bones=3)
    V, F = blob(parts, 10000, vmax=0.0018, rmin=0.008)
    sk.skip_radius_check = set(sk.flat_nodes)
    for c in sk.chains[1:]:
        for i in c['path'][:3]:
            sk.skip_radius_check.add(i)   # the first links run through the palm
    register('glove_hand', {'glove_hand': (V, F)}, sk,
             'Flat palm with five fingers: finger chains joined to a flat palm; the palm has no tube centre line.',
             'The palm is a flat slab (thickness 3.6 cm, width 9 cm); fingers are thin and touch at the base.',
             'flattened ellipsoid palm + cuff + five tubes, voxel remesh 1.8 mm, smoothed, decimated', sharp=60)


def build_cactus():
    log('cactus')
    sk = ml.Skel('cactus')
    sk.add_chain('trunk', [(0, 0, 0), (0, 0, 0.35), (0, 0, 0.7), (0, 0, 1.0), (0, 0, 1.12)],
                 [0.08, 0.09, 0.09, 0.082, 0.05], spacing=0.04, bones=4)
    sk.add_chain('arm_L', [(0, 0, .45), (-.1, 0, .47), (-.22, 0, .52), (-.29, 0, .62), (-.3, 0, .8), (-.3, 0, .93)],
                 [0.05, 0.05, 0.048, 0.046, 0.044, 0.032], parent='trunk', at=0.40, spacing=0.03, bones=3)
    sk.add_chain('arm_R', [(0, 0, .65), (.1, 0, .67), (.2, 0, .71), (.27, 0, .8), (.28, 0, .92), (.28, 0, 1.0)],
                 [0.05, 0.05, 0.048, 0.046, 0.044, 0.03], parent='trunk', at=0.58, spacing=0.03, bones=3)
    parts = [tube_from(sk, 'trunk', sides=40, ribs=(8, 0.05), cap_rings=6)]
    for nm in ('arm_L', 'arm_R'):
        parts.append(tube_from(sk, nm, sides=28, ribs=(6, 0.05), cap_rings=5))
    V, F = blob(parts, 16000, vmax=0.004)
    register('cactus', {'cactus': (V, F)}, sk,
             'Thick trunk with two thick arms that bend up: thick limbs with few branches.',
             'Thick tubes: a method that thins to a skeleton by erosion sees a fat blob; ribbed surface.',
             'one trunk tube + two arm tubes with 8/6 ribs, voxel remesh 4 mm, smoothed, decimated', sharp=60)


def build_teddy():
    log('teddy_biped')
    sk = ml.Skel('teddy_biped')
    sk.add_chain('spine', [(0, 0, 0.13), (0, 0, 0.2), (0, 0, 0.28)], [0.05, 0.07, 0.05], spacing=0.015, bones=2)
    sk.add_chain('head', [(0, 0, 0.28), (0, -0.004, 0.335), (0, -0.004, 0.375)], [0.045, 0.068, 0.058],
                 parent='spine', at=1.0, spacing=0.012, bones=1)
    P = [ml.ellipsoid((0, 0, 0.2), (0.085, 0.07, 0.105), nlat=24, nlon=36),
         ml.ellipsoid((0, -0.004, 0.335), (0.075, 0.07, 0.068), nlat=24, nlon=36),
         ml.ellipsoid((0, -0.062, 0.322), (0.03, 0.03, 0.024)),
         ml.ellipsoid((0, -0.09, 0.332), (0.012, 0.01, 0.009)),
         ml.ellipsoid((-0.027, -0.066, 0.352), (0.008, 0.008, 0.008)),
         ml.ellipsoid((0.027, -0.066, 0.352), (0.008, 0.008, 0.008))]
    for nm, sx in (('L', 1), ('R', -1)):
        P.append(ml.ellipsoid((sx * 0.058, 0, 0.385), (0.028, 0.018, 0.028)))
        sk.add_chain('ear_' + nm, [(0, -0.004, 0.335), (sx * 0.05, 0, 0.375), (sx * 0.058, 0, 0.388)],
                     [0.068, 0.02, 0.018], parent='head', at=0.5, spacing=0.01, bones=1)
        # arm
        arm = [(0, 0, .27), (sx * .07, 0, .262), (sx * .11, -.005, .22), (sx * .16, -.012, .17)]
        sk.add_chain('arm_' + nm, arm, [0.05, 0.036, 0.033, 0.03], parent='spine', at=0.95, spacing=0.012, bones=3)
        P.append(tube_from(sk, 'arm_' + nm, sides=18))
        P.append(ml.ellipsoid((sx * 0.17, -0.014, 0.16), (0.032, 0.032, 0.032)))
        leg = [(0, 0, .13), (sx * .045, 0, .13), (sx * .058, -.005, .075), (sx * .063, -.015, .03)]
        sk.add_chain('leg_' + nm, leg, [0.05, 0.045, 0.042, 0.04], parent='spine', at=0.0, spacing=0.012, bones=3)
        P.append(tube_from(sk, 'leg_' + nm, sides=18))
        P.append(ml.ellipsoid((sx * 0.062, -0.03, 0.028), (0.034, 0.05, 0.028)))
    for i in sk.paths['spine']['idx'][:1]:
        sk.skip_radius_check.add(i)
    V, F = blob(P, 12000, vmax=0.0032)
    register('teddy_biped', {'teddy_biped': (V, F)}, sk,
             'A biped for the Puppet Pose pairing: body, head, two ears, two arms, two legs; A-pose.',
             'Fat limbs that touch the body; ears and head close together; the arms hang close to the torso.',
             'ellipsoids + four swept tubes, voxel remesh 3.2 mm, smoothed, decimated', sharp=60)


def lobe_inscribed(p, lobes):
    """radius of the largest sphere around p that fits inside the best lobe (prolate ellipsoid) containing p.
    Computed from the construction data: distance in the (axial, radial) plane to the ellipse profile."""
    best = 0.0
    phi = np.linspace(0, np.pi, 600)
    for p0, p1, r in lobes:
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        c, a = (p0 + p1) / 2, p1 - p0
        L = np.linalg.norm(a)
        ax, A = a / L, L / 2
        q = np.asarray(p, float) - c
        x = float(np.dot(q, ax))
        rad = float(np.linalg.norm(q - ax * x))
        if (x / A) ** 2 + (rad / r) ** 2 >= 1:
            continue
        d = float(np.min(np.hypot(A * np.cos(phi) - x, r * np.sin(phi) - rad)))
        best = max(best, d)
    return best


def in_lobe(Q, p0, p1, r):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    c, a = (p0 + p1) / 2, p1 - p0
    L = np.linalg.norm(a)
    ax, A = a / L, L / 2
    q = Q - c
    x = q @ ax
    rad = np.linalg.norm(q - np.outer(x, ax), axis=1)
    return (x / A) ** 2 + (rad / r) ** 2 < 0.999


def build_balloon_dog():
    log('balloon_dog')
    sk = ml.Skel('balloon_dog')
    sk.add_chain('body', [(0, .10, .145), (0, .03, .15), (0, -.05, .155)], [0.032, 0.042, 0.034], spacing=0.012,
                 bones=2)
    sk.add_chain('neck', [(0, -.05, .155), (0, -.09, .19), (0, -.108, .222)], [0.034, 0.03, 0.026], parent='body',
                 at=1.0, spacing=0.01, bones=1)
    sk.add_chain('head', [(0, -.108, .222), (0, -.15, .205), (0, -.2, .19)], [0.03, 0.034, 0.025], parent='neck',
                 at=1.0, spacing=0.01, bones=2)
    sk.add_chain('tail', [(0, .10, .145), (0, .15, .16), (0, .17, .2), (0, .16, .24)], [0.03, 0.013, 0.011, 0.008],
                 parent='body', at=0.0, spacing=0.008, bones=2)
    lobes = [((0, .115, .14), (0, .02, .15), .042), ((0, .03, .15), (0, -.07, .155), .038),
             ((0, -.06, .16), (0, -.115, .225), .03), ((0, -.105, .215), (0, -.2, .19), .034),
             ((0, -.195, .19), (0, -.228, .18), .018)]
    for nm, sx in (('L', 1), ('R', -1)):
        sk.add_chain('ear_' + nm, [(0, -.108, .222), (sx * .04, -.118, .255), (sx * .048, -.12, .272)],
                     [0.03, 0.016, 0.012], parent='head', at=0.0, spacing=0.008, bones=1)
        lobes.append(((sx * .022, -.115, .225), (sx * .05, -.12, .288), .017))
        for tag, yb, at in (('F', -.045, 0.95), ('B', .09, 0.06)):
            sk.add_chain('leg_%s%s' % (tag, nm), [(0, yb, .15), (sx * .03, yb, .12), (sx * .03, yb, .06),
                                                 (sx * .03, yb, .02)], [0.038, 0.022, 0.022, 0.02],
                         parent='body', at=at, spacing=0.01, bones=2)
            lobes.append(((sx * .03, yb - .005, .15), (sx * .03, yb, .0), .022))
    P = [ml.lobe(a, b, r) for a, b, r in lobes]
    P.append(tube_from(sk, 'tail', sides=14, cap_rings=3))
    # truth radius = inscribed radius of the UNION of the lobes, from the construction data: distance from the
    # node to the nearest surface point of any lobe that is not inside another lobe. The tail is a tube.
    surf = []
    for a_, b_, r_ in lobes:
        Vl, _ = ml.lobe(a_, b_, r_, nlat=48, nlon=72)
        keep = np.ones(len(Vl), bool)
        for a2, b2, r2 in lobes:
            if (a2, b2, r2) != (a_, b_, r_):
                keep &= ~in_lobe(Vl, a2, b2, r2)
        surf.append(Vl[keep])
    surf = np.vstack(surf)
    for c in sk.chains:
        if c['name'] == 'tail':
            continue
        for i in c['path']:
            q = np.array(sk.nodes[i][:3])
            if any(in_lobe(q[None], a_, b_, r_)[0] for a_, b_, r_ in lobes):
                sk.nodes[i][3] = float(np.linalg.norm(surf - q, axis=1).min())
    V, F = blob(P, 9000, vmax=0.003)
    sk.skip_radius_check = set(i for c in sk.chains if c['name'] == 'tail' for i in c['path'][:2])
    register('balloon_dog', {'balloon_dog': (V, F)}, sk,
             'Quadruped made of tube segments with pinched joints; the radius changes at the pinches.',
             'Pinched twists are thin necks where a distance-based method may cut the chain; four legs close together.',
             'prolate ellipsoid lobes (pinched where they overlap) + tail tube, voxel remesh 3 mm, smoothed, decimated',
             sharp=60)


def build_flower():
    log('flower_stalk')
    sk = ml.Skel('flower_stalk')
    sk.add_chain('stem', [(0, 0, 0), (0.005, 0, 0.15), (0, 0.008, 0.3), (-0.006, 0, 0.42), (0, -0.01, 0.5)],
                 [0.005, 0.0045, 0.004, 0.0035, 0.003], spacing=0.015, bones=4)
    parts = [tube_from(sk, 'stem', sides=10, cap_rings=2)]
    for nm, sx, f in (('side_L', 1, 0.42), ('side_R', -1, 0.62)):
        p, t, r, _ = sk.point_on('stem', f)
        ctrl = [p, p + [sx * 0.035, 0.0, 0.035], p + [sx * 0.075, 0.01, 0.085], p + [sx * 0.1, 0.0, 0.15]]
        sk.add_chain(nm, ctrl, [0.0035, 0.003, 0.0027, 0.0025], parent='stem', at=f, spacing=0.012, bones=2)
        parts.append(tube_from(sk, nm, sides=8, cap_rings=2))
    leaves = [('leaf_1', 0.14, (-1, -0.25, 0.45), 0.16, 0.03), ('leaf_2', 0.27, (1, 0.3, 0.4), 0.16, 0.03),
              ('leaf_3', 0.46, (-0.4, 1, 0.5), 0.12, 0.024)]
    for nm, f, d, L, w in leaves:
        p, t, r, _ = sk.point_on('stem', f)
        d = ml.unit(d)
        ctrl = [p, p + d * L * 0.5, p + d * L * 0.94]
        sk.add_chain(nm, ctrl, [w, w, w * 0.4], parent='stem', at=f, spacing=0.012, bones=1, flat=True)
        c = p + d * (L / 2 - 0.004)
        parts.append(ml.ellipsoid(c, (L / 2 + 0.004, w, 0.0016), ml.frame_from_dir(d), nlat=16, nlon=24))
    top = np.array(sk.nodes[sk.paths['stem']['idx'][-1]][:3])
    nrm = ml.unit((0, -0.8, 0.6))
    sk.add_chain('flower_head', [top, top + nrm * 0.004], [0.04, 0.04], parent='stem', at=1.0, spacing=0.006,
                 bones=1, flat=True)
    parts.append(ml.petal_disc(top + nrm * 0.004, nrm, 0.04, 0.006, petals=10, amp=0.16))
    V, F = blob(parts, 30000, voxel=0.0011)
    sk.skip_radius_check = set(sk.flat_nodes)
    register('flower_stalk', {'flower_stalk': (V, F)}, sk,
             'Thin tubes plus flat sheets: stem and side stems are tubes, leaves and head are thin sheets (3 mm).',
             'Mixed: 5 mm tubes and 3 mm sheets in one shell; sheets have no tube centre line.',
             'tubes + flattened ellipsoids + a petal disc, voxel remesh 1.1 mm, smoothed, decimated', sharp=60)


# ---- group D ---------------------------------------------------------------
def build_lamp():
    log('lamp_desk')
    sk = ml.Skel('lamp_desk')
    sk.add_chain('base', [(0, 0, 0.01), (0, 0, 0.04)], [0.01, 0.012], spacing=0.01, bones=1, flat=True)
    h1, h2, h3 = np.array([0, 0, 0.045]), np.array([0, 0.10, 0.34]), np.array([0, -0.12, 0.48])
    lerp = lambda a, b, t: a + (b - a) * t
    sk.add_chain('lower_arm', [(0, 0, 0.04), lerp(h1, h2, 1 / 3), lerp(h1, h2, 2 / 3), h2],
                 [0.012, 0.007, 0.007, 0.014], parent='base', at=1.0, spacing=0.012, bones=1)
    sk.add_chain('upper_arm', [h2, lerp(h2, h3, 1 / 3), lerp(h2, h3, 2 / 3), h3], [0.014, 0.007, 0.007, 0.014],
                 parent='lower_arm', at=1.0, spacing=0.012, bones=1)
    dd = ml.unit((0, -0.45, -0.89))
    sk.add_chain('head', [h3, h3 + dd * 0.03, h3 + dd * 0.066], [0.014, 0.025, 0.04], parent='upper_arm', at=1.0,
                 spacing=0.01, bones=1)
    sk.skip_radius_check = set(sk.paths['head']['idx'][1:]) | set(sk.paths['base']['idx'])
    # rod nodes 7 mm, hinge centre nodes 14 mm (the hinge cylinder is the larger shell there)
    for nm in ('lower_arm', 'upper_arm'):
        for i in sk.paths[nm]['idx']:
            q = np.array(sk.nodes[i][:3])
            near = min(np.linalg.norm(q - h) for h in (h1, h2, h3))
            sk.nodes[i][3] = 0.014 if near < 0.007 else 0.007
    objs = {}
    objs['lamp_base'] = ml.tube([(0, 0, 0), (0, 0, 0.02), (0, 0, 0.0201), (0, 0, 0.04)],
                                [0.09, 0.09, 0.012, 0.012], sides=48, cap0='flat', cap1='flat', ref_up=(1, 0, 0))
    def hinge(c):
        c = np.asarray(c)
        return ml.tube([c + [-0.016, 0, 0], c + [0.016, 0, 0]], [0.014, 0.014], sides=28, cap0='flat',
                       cap1='flat', ref_up=(0, 0, 1))
    objs['lamp_hinge_base'] = hinge(h1)
    objs['lamp_hinge_mid'] = hinge(h2)
    objs['lamp_hinge_head'] = hinge(h3)
    objs['lamp_arm_lower'] = ml.tube([h1, h2], [0.007, 0.007], sides=16, cap0='flat', cap1='flat')
    objs['lamp_arm_upper'] = ml.tube([h2, h3], [0.007, 0.007], sides=16, cap0='flat', cap1='flat')
    shade = ml.tube([h3 - dd * 0.0, h3 + dd * 0.07], [0.012, 0.055], sides=40, cap0='round', cap1='flat')
    bulb = ml.ellipsoid(h3 + dd * 0.07, (0.02, 0.02, 0.02))
    objs['lamp_head'] = ml.join([shade, bulb])
    register('lamp_desk', objs, sk,
             'Rigid parts: the rig is a hinge chain, each part moves rigidly; skinning by object.',
             'Several objects (7), overlapping at the hinges; parts are not one surface.',
             'tubes (discs, rods, hinge cylinders, shade) as separate objects; the head object has two shells',
             sharp=45)


def build_scarf():
    log('scarf_ribbon')
    x = np.linspace(-0.75, 0.75, 14)
    ctrl = np.stack([x, 0.12 * np.sin(2 * np.pi * x / 0.8), 0.04 * np.sin(2 * np.pi * x / 0.55 + 0.8) + 0.05], 1)
    sk = ml.Skel('scarf_ribbon')
    sk.add_chain('scarf', ctrl, np.full(14, 0.05), spacing=0.012, bones=10, flat=True)
    sk.skip_radius_check = set(sk.flat_nodes)
    info = sk.paths['scarf']
    rad = np.stack([info['rad'], np.full(len(info['rad']), 0.0025)], 1)
    # the mesh runs 1 cm past both truth end nodes so they lie inside the mesh, not on the flat end face
    pos = info['pos']
    t0, t1 = ml.unit(pos[1] - pos[0]), ml.unit(pos[-1] - pos[-2])
    pos = np.vstack([pos[0] - t0 * 0.01, pos, pos[-1] + t1 * 0.01])
    rad = np.vstack([rad[:1], rad, rad[-1:]])
    mesh = ml.tube(pos, rad, sides=32, exponent=8, cap0='flat', cap1='flat', ref_up=(0, 0, 1))
    register('scarf_ribbon', {'scarf_ribbon': mesh}, sk,
             'A sheet, not a tube: long flat ribbon, 10 cm wide and 5 mm thick; chain along the middle.',
             'The thickness is 5 mm: distance to the surface measures 2.5 mm, not the 5 cm half-width.',
             'one swept rounded-box section (10 cm x 5 mm, exponent 8) along a wavy path', sharp=60)


def build_robot_arm():
    log('robot_arm_blocks')
    gap = 0.03
    p0 = np.array([0, 0, 0.0])
    d1 = np.array([0, 0, 1.0])
    L1 = 0.25
    e1 = p0 + d1 * L1
    d2 = ml.unit((0, -0.82, 0.57))
    s2 = e1 + d2 * gap
    L2 = 0.21
    e2 = s2 + d2 * L2
    d3 = ml.unit((0, -1.0, -0.15))
    s3 = e2 + d3 * gap
    L3 = 0.10
    e3 = s3 + d3 * L3
    boxes = [(p0, e1, (0.04, 0.035)), (s2, e2, (0.032, 0.03)), (s3, e3, (0.04, 0.02))]
    parts = [ml.tube([a, b], [r, r], sides=40, exponent=8, cap0='flat', cap1='flat', ref_up=(0, 0, 1))
             for a, b, r in boxes]
    mesh = ml.join(parts)
    sk = ml.Skel('robot_arm_blocks')
    ins = 0.012
    sk.add_chain('upper', [p0 + d1 * ins, p0 + d1 * L1 / 2, e1 - d1 * ins], [0.035, 0.035, 0.035], spacing=0.02,
                 bones=1)
    sk.add_chain('forearm', [e1 - d1 * ins, s2 + d2 * ins, (s2 + e2) / 2, e2 - d2 * ins], [0.035, 0.03, 0.03, 0.03],
                 parent='upper', at=1.0, spacing=0.02, bones=2)
    sk.add_chain('hand', [e2 - d2 * ins, s3 + d3 * ins, (s3 + e3) / 2, e3 - d3 * ins], [0.03, 0.02, 0.02, 0.02],
                 parent='forearm', at=1.0, spacing=0.02, bones=2)
    for c in sk.chains:
        for i in c['path']:
            n = np.array(sk.nodes[i][:3])
            # nodes in the gaps are not inside any block by design: the graph is connected across them
            for a, b, r in boxes:
                pass
    # gap nodes: any node whose nearest block-end is in the gap region
    gapnodes = set()
    for c in sk.chains:
        for i in c['path']:
            n = np.array(sk.nodes[i][:3])
            inside_any = False
            for a, b, r in boxes:
                ax = ml.unit(b - a)
                t = np.dot(n - a, ax)
                if 0 <= t <= np.linalg.norm(b - a):
                    inside_any = True
            if not inside_any:
                gapnodes.add(i)
    sk.skip_inside_check |= gapnodes
    sk.skip_radius_check |= gapnodes
    # end nodes of blocks are 1.2 cm from an end face, the radius check does not apply
    for c in sk.chains:
        sk.skip_radius_check |= {c['path'][0], c['path'][-1]}
    for c in sk.chains:
        p = c['path']
        sk.skip_radius_check |= set(p[:2]) | set(p[-2:])
    for c in sk.chains:
        for i in c['path']:
            n = np.array(sk.nodes[i][:3])
            for a, b, r in boxes:
                ax = ml.unit(b - a)
                t = np.dot(n - a, ax)
                if -0.02 <= t <= 0.02 or np.linalg.norm(b - a) - 0.02 <= t <= np.linalg.norm(b - a) + 0.02:
                    sk.skip_radius_check.add(i)
    register('robot_arm_blocks', {'robot_arm_blocks': mesh}, sk,
             'An arm of three boxes with gaps: one object, three shells; the rig must bridge the gaps.',
             'Three disconnected shells (gaps of 3 cm) in one object; a method that follows the surface finds three '
             'components while the artist wants one chain.',
             'three rounded boxes (exponent 8) in one object; the truth graph is connected across the gaps', sharp=40)


# ----------------------------------------------------------------------------
# checks
# ----------------------------------------------------------------------------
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


def main():
    t0 = time.time()
    steps = [('duck_rubber', build_duck), ('tentacle', build_tentacle), ('snake_coiled', build_snake),
             ('tail_fluffy', build_tail), ('hose_loop', build_hose), ('octopus', build_octopus),
             ('starfish', build_starfish), ('glove_hand', build_glove), ('cactus', build_cactus),
             ('teddy_biped', build_teddy), ('balloon_dog', build_balloon_dog), ('flower_stalk', build_flower),
             ('lamp_desk', build_lamp), ('scarf_ribbon', build_scarf), ('robot_arm_blocks', build_robot_arm),
             ('tree_bare', build_trees)]
    for nm, fn in steps:
        if ONLY is None or any(o.startswith(nm.split('_')[0]) for o in ONLY):
            fn()
        log('   t=%.0fs' % (time.time() - t0))
    ORDER = ['duck_rubber', 'tree_bare', 'tree_bare_shells', 'tree_bare_dense', 'tentacle', 'snake_coiled',
             'tail_fluffy', 'hose_loop', 'octopus', 'starfish', 'glove_hand', 'cactus', 'teddy_biped',
             'balloon_dog', 'flower_stalk', 'lamp_desk', 'scarf_ribbon', 'duck_rubber_lowpoly', 'tentacle_open',
             'robot_arm_blocks']
    names = [n for n in ORDER if n in MESHES]
    # checks
    checks = {}
    for nm in names:
        checks[nm] = run_checks(nm, MESHES[nm])
        c = checks[nm]
        log('check %-22s tris %7d shells %3d wt %s inside_fail %d/%d radius_fail %d/%d median %s' % (
            nm, c['triangles'], c['shells'], c['watertight'], c['inside_fail'], c['inside_checked'],
            c['radius_fail'], c['radius_checked'],
            None if c['radius_ratio_median'] is None else round(c['radius_ratio_median'], 3)))
    counts = {nm: {'vertices': checks[nm]['vertices'], 'triangles': checks[nm]['triangles'],
                   'hash': mesh_hash(MESHES[nm])} for nm in names}
    if VERIFY:
        prev = json.load(open(os.path.join(OUT, 'counts.json')))
        same = {nm: (prev.get(nm, {}).get('vertices') == counts[nm]['vertices']
                     and prev.get(nm, {}).get('triangles') == counts[nm]['triangles']) for nm in names}
        samehash = {nm: prev.get(nm, {}).get('hash') == counts[nm]['hash'] for nm in names}
        json.dump({'identical_counts': same, 'identical_geometry_hash': samehash,
                   'all_counts_identical': all(same.values()), 'all_hashes_identical': all(samehash.values())},
                  open(os.path.join(OUT, 'determinism.json'), 'w'), indent=1)
        log('determinism: counts identical %s, geometry hash identical %s' % (all(same.values()),
                                                                           all(samehash.values())))
        return
    json.dump(counts, open(os.path.join(OUT, 'counts.json'), 'w'), indent=1)
    json.dump(checks, open(os.path.join(OUT, 'checks.json'), 'w'), indent=1)
    # skeletons + manifest
    manifest = {}
    for nm in names:
        m = MESHES[nm]
        m['skel'].to_json(os.path.join(OUT, nm + '.skel.json'))
        c = checks[nm]
        manifest[nm] = {'objects': list(m['objs'].keys()), 'vertices': c['vertices'], 'triangles': c['triangles'],
                        'bbox_min': c['bbox_min'], 'bbox_max': c['bbox_max'], 'size_m': c['size'],
                        'watertight': c['watertight'], 'shells': c['shells'],
                        'truth_nodes': len(m['skel'].nodes), 'truth_chains': len(m['skel'].chains),
                        'intended_use': m['intended'], 'what_makes_it_hard': m['hard'], 'built_with': m['method']}
    json.dump(manifest, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1)
    dump_all()
    # blend files: the test dump above is needed before the scene reset
    if ONLY is None:
        write_scene(os.path.join(OUT, 'testmeshes.blend'), names)
    for nm in names:
        write_scene(os.path.join(OUT, nm + '.blend'), [nm])
    open(os.path.join(OUT, 'build_log.txt'), 'w').write('\n'.join(LOG))
    log('done in %.0fs' % (time.time() - t0))


main()
