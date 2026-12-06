"""Review probe: why does native bone heat fail on Mixamo Ch29?
Re-implements the inputs of meshlaplacian.cc heat_set_H (distance to bone segment with the normal factor,
visibility ray to the closest point of the bone, culled on faces whose normal faces the ray) in Python,
then checks per connected shell whether any vertex gets a heat source (H > 0). A shell with no source
makes the Laplacian singular -> the solve fails for the first bone and the loop breaks (all bones lose).
Also counts triangles that cotangent_tri_weight_v3 treats as degenerate (|cross| <= FLT_EPSILON in world units).
args: <fbx> [mode]   mode: probe (default) | ui | dropsilent | droptiny | worldscale:<f>
"""
import bpy, bmesh, sys, os, json, time, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index('--') + 1:]
FBX = a[0]; MODE = a[1] if len(a) > 1 else 'probe'; OUT = a[2] if len(a) > 2 else None
FLT_EPS = 1.1920929e-07
res = dict(file=FBX, mode=MODE, app=bpy.app.version_string, hash=bpy.app.build_hash.decode())

for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.fbx(filepath=FBX)
res['objects'] = [dict(name=o.name, type=o.type, scale=[round(x, 4) for x in o.scale], rot=[round(math.degrees(x), 1) for x in o.rotation_euler],
                       parent=o.parent.name if o.parent else None, dims=[round(x, 3) for x in o.dimensions],
                       verts=len(o.data.vertices) if o.type == 'MESH' else None,
                       mods=[m.type for m in o.modifiers] if o.type == 'MESH' else None) for o in bpy.data.objects]
res['scene_fps'] = bpy.context.scene.render.fps
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
meshes = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda m: -len(m.data.vertices))
body = meshes[0]
if arm.animation_data: arm.animation_data.action = None
bpy.context.view_layer.update()

def weighted_count(ob):
    return sum(1 for v in ob.data.vertices if sum(g.weight for g in v.groups) > 1e-4)

def run_auto(ob, label):
    """UI path: mesh selected, armature active, Ctrl+P > With Automatic Weights."""
    ob.vertex_groups.clear()
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    t = time.perf_counter()
    r = bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    dt = time.perf_counter() - t
    n = weighted_count(ob)
    print("AUTO", label, r, "weighted", n, "of", len(ob.data.vertices), "%.2fs" % dt)
    return dict(label=label, result=list(r), weighted=n, verts=len(ob.data.vertices), secs=dt)

def heat_inputs(ob):
    """returns per-vertex H>0 flag, shells, tiny tris etc. world space like armature_skinning.cc"""
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.data
    mw = ob.matrix_world
    V = np.array([tuple(mw @ v.co) for v in me.vertices], dtype=np.float64)
    me.calc_loop_triangles()
    T = np.array([tuple(t.vertices) for t in me.loop_triangles], dtype=np.int64)
    # tiny triangles (cotangent returns 0)
    c = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    clen = np.linalg.norm(c, axis=1)
    tiny = clen <= FLT_EPS
    # vertex normals as in heat_calc_vnormals: sum of unit face normals
    fn = c / np.maximum(clen[:, None], 1e-30)
    fn[tiny] = 0  # normal_tri_v3 of degenerate -> 0 (approx)
    vn = np.zeros_like(V)
    for k in range(3): np.add.at(vn, T[:, k], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1)[:, None], 1e-30)
    # bones: deform bones, rest, world
    bones = [b for b in arm.data.bones if b.use_deform]
    R = np.array([tuple(arm.matrix_world @ b.head_local) for b in bones]); P = np.array([tuple(arm.matrix_world @ b.tail_local) for b in bones])
    # distance to segments
    D = np.empty((len(V), len(bones)))
    C = np.empty((len(V), len(bones), 3))
    for j in range(len(bones)):
        s = P[j] - R[j]; L2 = max(s @ s, 1e-30)
        t = np.clip(((V - R[j]) @ s) / L2, 0, 1)
        cl = R[j] + t[:, None] * s
        d = V - cl; dist = np.linalg.norm(d, axis=1)
        dn = d / np.maximum(dist[:, None], 1e-30)
        cos = np.sum(dn * vn, axis=1)
        D[:, j] = dist / (0.5 * (cos + 1.001)); C[:, j] = cl
    mind = D.min(axis=1)
    # visibility ray, culled like bvh_callback (hit only faces with n.dot(dir) < -1e-5)
    bvh = BVHTree.FromPolygons([tuple(x) for x in V], [tuple(x) for x in T], all_triangles=True, epsilon=0.0)
    Tn = fn
    def visible(i, j):
        start = Vector(V[i]); end = Vector(C[i, j]); vec = end - start
        start = start + vec * 1e-5; vec = vec * (1 - 2e-5)
        dist = vec.length
        if dist < 1e-12: return True
        d = vec.normalized(); o = start; travelled = 0.0
        for _ in range(64):
            loc, nor, idx, h = bvh.ray_cast(o, d, dist - travelled)
            if loc is None: return True
            if float(Tn[idx] @ np.array(tuple(d))) < -1e-5: return False
            step = (loc - o).length + 1e-7; travelled += step; o = loc + d * 1e-7
            if travelled >= dist: return True
        return True
    has_src = np.zeros(len(V), bool); nclosest = np.zeros(len(V), int)
    for i in range(len(V)):
        for j in np.nonzero(D[i] <= mind[i] * (1 + 1e-4))[0]:
            if visible(i, j): nclosest[i] += 1
        has_src[i] = nclosest[i] > 0
    # shells
    parent = np.arange(len(V))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for e in me.edges:
        a_, b_ = find(e.vertices[0]), find(e.vertices[1])
        if a_ != b_: parent[a_] = b_
    roots = np.array([find(i) for i in range(len(V))])
    shells = {}
    for i, r in enumerate(roots): shells.setdefault(int(r), []).append(i)
    used = np.zeros(len(V), bool); used[T.ravel()] = True
    sh = []
    for r, idx in shells.items():
        idx = np.array(idx)
        sh.append(dict(n=len(idx), with_source=int(has_src[idx].sum()), in_tris=int(used[idx].sum()),
                       zmin=float(V[idx, 2].min()), zmax=float(V[idx, 2].max()), center=[round(float(x), 3) for x in V[idx].mean(0)]))
    sh.sort(key=lambda s: -s['n'])
    loose_verts = int((~used).sum())
    return dict(verts=len(V), tris=len(T), tiny_tris=int(tiny.sum()), tiny_tri_min_clen=float(clen.min()),
                edge_len_median=float(np.median(np.linalg.norm(V[T[:, 1]] - V[T[:, 0]], axis=1))),
                verts_with_source=int(has_src.sum()), verts_without_source=int((~has_src).sum()),
                shells=len(sh), shells_without_source=[s for s in sh if s['with_source'] == 0],
                shells_top=sh[:12], loose_verts_not_in_tris=loose_verts,
                bones=len(bones), bone_len_min=float(np.linalg.norm(P - R, axis=1).min()),
                world_height=float(V[:, 2].max() - V[:, 2].min())), has_src, roots

if MODE == 'probe':
    t = time.perf_counter()
    info, has_src, roots = heat_inputs(body)
    info['secs'] = time.perf_counter() - t
    res['heat_inputs'] = info
    print(json.dumps({k: v for k, v in info.items() if k != 'shells_top'}, indent=1))
    # experiment 1: UI path on the object exactly as imported (still parented, modifier present)
    res['ui_as_imported'] = run_auto(body, 'as imported, UI path')
    # experiment 2: delete only the shells that have no heat source
    bad = [s for s in info['shells_without_source']]
    if bad:
        badroots = set()
        for i, r in enumerate(roots):
            if not has_src[i]: pass
        # identify root ids of source-less shells
        shell_src = {}
        for i, r in enumerate(roots): shell_src[int(r)] = shell_src.get(int(r), False) or bool(has_src[i])
        kill = [i for i, r in enumerate(roots) if not shell_src[int(r)]]
        bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in kill], context='VERTS'); bm.to_mesh(body.data); bm.free()
        res['deleted_sourceless_verts'] = len(kill)
        res['ui_after_deleting_sourceless_shells'] = run_auto(body, 'after deleting %d verts of source-less shells' % len(kill))
elif MODE == 'ui':
    res['ui_as_imported'] = run_auto(body, 'as imported')
elif MODE == 'largest':
    # the first report's t5 step: keep only the largest shell
    info, has_src, roots = heat_inputs(body)
    from collections import Counter
    big = Counter(int(r) for r in roots).most_common(1)[0][0]
    kill = [i for i, r in enumerate(roots) if int(r) != big]
    bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in kill], context='VERTS'); bm.to_mesh(body.data); bm.free()
    info2, has2, roots2 = heat_inputs(body)
    res['largest_only_inputs'] = {k: v for k, v in info2.items() if k != 'shells_top'}
    res['ui_largest_only'] = run_auto(body, 'largest shell only (%d verts)' % len(body.data.vertices))
elif MODE == 'droptiny':
    # dissolve degenerate triangles only, keep all shells
    bm = bmesh.new(); bm.from_mesh(body.data)
    n0 = len(bm.verts); bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges); bm.to_mesh(body.data); bm.free()
    res['dissolve_degenerate_removed_verts'] = n0 - len(body.data.vertices)
    res['ui_after_dissolve_degenerate'] = run_auto(body, 'after dissolve degenerate')
elif MODE == 'eyesonly':
    # remove each source-less shell group one at a time to find the minimal culprit
    info, has_src, roots = heat_inputs(body)
    shell_src = {}
    for i, r in enumerate(roots): shell_src[int(r)] = shell_src.get(int(r), False) or bool(has_src[i])
    bad = sorted({int(r) for r in roots if not shell_src[int(r)]})
    base = body.data.copy(); out = []
    for keep_bad in bad:
        # delete every source-less shell except one: does a single source-less shell break the solve?
        body.data = base.copy()
        kill = [i for i, r in enumerate(roots) if int(r) in bad and int(r) != keep_bad]
        bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in kill], context='VERTS'); bm.to_mesh(body.data); bm.free()
        n_keep = sum(1 for r in roots if int(r) == keep_bad)
        out.append(run_auto(body, 'only one source-less shell kept (%d verts)' % n_keep))
    res['one_sourceless_shell_each'] = out
elif MODE.startswith('scale:'):
    f = float(MODE.split(':')[1])
    arm.scale = arm.scale * f          # mesh is parented: whole character f times larger in world units
    bpy.context.view_layer.update()
    res['world_height_after'] = body.dimensions[:]
    res['ui_scaled'] = run_auto(body, 'whole character scaled x%g' % f)
elif MODE.startswith('scaleprobe:'):
    f = float(MODE.split(':')[1]); arm.scale = arm.scale * f; bpy.context.view_layer.update()
    info, has_src, roots = heat_inputs(body)
    res['heat_inputs_scaled'] = {k: v for k, v in info.items() if k != 'shells_top'}
    print("SCALED", f, "verts_without_source", info['verts_without_source'], "tiny_tris", info['tiny_tris'],
          "sourceless shells", [(s['n'], s['center']) for s in info['shells_without_source']])
elif MODE == 'zerorows':
    # which vertices get an exactly zero Laplacian row? (all incident tris |cross| <= FLT_EPSILON -> cotangent 0)
    info, has_src, roots = heat_inputs(body)
    me = body.data; mw = body.matrix_world
    V = np.array([tuple(mw @ v.co) for v in me.vertices]); T = np.array([tuple(t.vertices) for t in me.loop_triangles])
    clen = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    ok = clen > FLT_EPS
    nz = np.zeros(len(V), int)
    for k in range(3): np.add.at(nz, T[ok, k], 1)
    zero_row = (nz == 0)
    shell_of = {}
    for i, r in enumerate(roots): shell_of.setdefault(int(r), []).append(i)
    rows = []
    for r, idx in shell_of.items():
        idx = np.array(idx)
        rows.append(dict(n=len(idx), sources=int(has_src[idx].sum()), zero_row_verts=int(zero_row[idx].sum()),
                         zero_row_and_no_source=int((zero_row[idx] & ~has_src[idx]).sum()),
                         tris=int(np.isin(T[:, 0], idx).sum()), tiny_tris=int((np.isin(T[:, 0], idx) & ~ok).sum()),
                         clen_median=float(np.median(clen[np.isin(T[:, 0], idx)])), center=[round(float(x), 3) for x in V[idx].mean(0)]))
    rows.sort(key=lambda s: -s['zero_row_and_no_source'])
    res['zero_rows_per_shell'] = rows
    for r in rows[:10]: print("SHELL", r)
if OUT:
    json.dump(res, open(OUT, 'w'), indent=1, default=str)
