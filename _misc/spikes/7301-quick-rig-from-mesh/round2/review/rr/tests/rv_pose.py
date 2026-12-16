"""rv_pose.py - point 3 of the review: weights under a real pose.
Args: --code orig|patched --names a,b --weights AUTO,SMOOTH[,...] --tag TAG [--opts JSON] [--deg 20] [--post NAME]
Per mesh and weight mode: rig with pipeline + build (as the operator does, including the Automatic fall-back), then pose EVERY bone except
the root bones by --deg degrees about its local X (cumulative along each chain), evaluate the mesh and measure:
  stretch   edge length posed / rest: max, 99.9 %, share of edges above 2 and above 3, share below 0.33 (crushed)
  follow    per vertex, the position its nearest bone (capsule distance) would give it if it were rigid to that bone, against the
            real posed position; error in units of that bone's radius: median, 95 %, share above 1 radius. Vertices within 1.5 radii of
            a joint are skipped (they are meant to blend).
--post: an optional weight post-process applied after binding (see post_* below) to test a fix.
Writes results/<tag>/<mesh>_<weights>.json and the posed vertices to results/<tag>/<mesh>_<weights>.npz for pictures."""
import sys, os, json, math, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
from mathutils import Vector

a = rv.args()
code = a.get('code', 'orig')
rv.use_code(code)
from bfa_quick_rig import pipeline as PL, build as B
names = a['names'].split(',')
modes = a.get('weights', 'AUTO,SMOOTH').split(',')
deg = float(a.get('deg', 20))
opts = json.loads(a.get('opts', '{}'))
post = a.get('post', '')
out = os.path.join(rv.REV, 'results', a['tag'])
os.makedirs(out, exist_ok=True)
rawdir = os.path.join(rv.REV, 'raw', code)


def eval_verts(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    res, edges, off = [], [], 0
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        M = np.array(o.matrix_world)
        res.append(co.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3])
        e = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get('vertices', e)
        edges.append(e.reshape(-1, 2) + off)
        off += len(me.vertices)
        ev.to_mesh_clear()
    return np.vstack(res), np.vstack(edges)


def nearest_bone(V, bones):
    H = np.array([b['head'] for b in bones]); T = np.array([b['tail'] for b in bones])
    rh = np.array([b.get('rh_w', b['rh']) for b in bones]); rt = np.array([b['rt'] for b in bones])
    D = T - H; L2 = np.maximum((D * D).sum(1), 1e-18)
    best = np.full(len(V), 1e30); bi = np.zeros(len(V), int); rad = np.ones(len(V))
    for k in range(len(bones)):
        t = np.clip(((V - H[k]) @ D[k]) / L2[k], 0, 1)
        d = np.linalg.norm(V - (H[k] + t[:, None] * D[k]), axis=1)
        r = rh[k] + (rt[k] - rh[k]) * t
        s = d - r
        m = s < best
        best[m] = s[m]; bi[m] = k; rad[m] = np.maximum(r[m], 1e-6)
    return bi, rad


def post_branch_limit(objs, arm, bones):
    """fix candidate: a vertex keeps only weights of its nearest bone's chain, that chain's parent chain and its child chains
    (Automatic weights leak to bones of other branches that are close in space but far along the rig), then renormalise."""
    chain_of = [b['chain'] if b.get('piece', 0) in (0, -1) else (b.get('piece', 0), b['chain']) for b in bones]
    parent_chain = {}
    for i, b in enumerate(bones):
        p = b['parent']
        if p >= 0 and chain_of[p] != chain_of[i]:
            parent_chain[chain_of[i]] = chain_of[p]
    name_idx = {b['name']: i for i, b in enumerate(bones)}
    for ob in objs:
        V = B.mesh_world_vertices(ob)
        bi, _ = nearest_bone(V, bones)
        gi = {g.index: name_idx.get(g.name, -1) for g in ob.vertex_groups}
        for v in ob.data.vertices:
            c = chain_of[bi[v.index]]
            ok = {c, parent_chain.get(c, None)} | {k for k, p in parent_chain.items() if p == c}
            gs = [(g.group, g.weight) for g in v.groups if gi.get(g.group, -1) >= 0]
            keep = [(gidx, w) for gidx, w in gs if chain_of[gi[gidx]] in ok]
            if not keep or sum(w for _, w in keep) <= 1e-6:
                continue
            tot = sum(w for _, w in keep)
            for gidx, w in gs:
                g = ob.vertex_groups[gidx]
                nw = (w / tot) if any(gidx == k for k, _ in keep) else 0.0
                if nw <= 0:
                    g.remove([v.index])
                else:
                    g.add([v.index], nw, 'REPLACE')


def post_smooth(objs, arm, bones, iters=4):
    """fix candidate: smooth the bone weights over the mesh edges (vertex_group_smooth, as the user would in Weight Paint)."""
    for ob in objs:
        bpy.context.view_layer.objects.active = ob
        with bpy.context.temp_override(active_object=ob, object=ob):
            bpy.ops.object.vertex_group_smooth(group_select_mode='BONE_DEFORM', factor=0.5, repeat=iters)
            bpy.ops.object.vertex_group_normalize_all(group_select_mode='BONE_DEFORM', lock_active=False)


for n in names:
    for mode in modes:
        s, objs = rv.open_mesh(n)
        rv.select(objs)
        o = PL.Options(**opts)
        rawf = os.path.join(rawdir, '%s__%s_%.2f.json' % (n, o.shape, o.detail))
        raw = None
        if os.path.exists(rawf):
            j = json.load(open(rawf)); raw = (j['nodes'], j['edges'], j['info'])
        R = PL.analyse(objs, o, cursor=(0, 0, 0), raw=raw)
        ctx = bpy.context
        arm = B.create_armature(ctx, R.bones, n + ' Rig')
        fallback = []
        t0 = time.perf_counter()
        if mode == 'AUTO':
            failed = B.bind_automatic(ctx, objs, arm, R.bones)
            fallback = [f.name for f in failed]
            if failed:
                B.bind_smooth(failed, arm, R.bones)
        elif mode == 'SMOOTH':
            B.bind_smooth(objs, arm, R.bones)
        elif mode == 'RIGID':
            B.bind_rigid(objs, arm, R.bones)
        if post == 'branch':
            post_branch_limit(objs, arm, R.bones)
        elif post == 'smooth':
            post_smooth(objs, arm, R.bones)
        elif post == 'both':
            post_branch_limit(objs, arm, R.bones); post_smooth(objs, arm, R.bones)
        tw = time.perf_counter() - t0
        V0, E = eval_verts(objs)
        bi, brad = nearest_bone(V0, R.bones)
        # pose: every bone except root bones by deg about local X
        posed = 0
        for pb in arm.pose.bones:
            if pb.name.endswith('root') or pb.name == 'root':
                continue
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (math.radians(deg), 0, 0)
            posed += 1
        ctx.view_layer.update()
        Vp, _ = eval_verts(objs)
        # rigid prediction per vertex from its nearest bone's pose matrix
        Mw = np.array(arm.matrix_world)
        pred = np.empty_like(V0)
        mats = []
        for k, b in enumerate(R.bones):
            pbn = arm.pose.bones[b['name']]
            rest = np.array(arm.data.bones[b['name']].matrix_local)
            mats.append(Mw @ np.array(pbn.matrix) @ np.linalg.inv(rest) @ np.linalg.inv(Mw))
        mats = np.array(mats)
        Vh = np.c_[V0, np.ones(len(V0))]
        pred = np.einsum('nij,nj->ni', mats[bi], Vh)[:, :3]
        err = np.linalg.norm(Vp - pred, axis=1) / brad
        # skip vertices near a joint
        J = np.array([b['head'] for b in R.bones] + [b['tail'] for b in R.bones])
        Jr = np.array([b['rh'] for b in R.bones] + [b['rt'] for b in R.bones])
        nearj = np.zeros(len(V0), bool)
        for jp, jr in zip(J, Jr):
            nearj |= np.linalg.norm(V0 - jp, axis=1) < 1.5 * max(jr, 1e-6)
        use = ~nearj
        El = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1)
        okE = El > 1e-9
        Lp = np.linalg.norm(Vp[E[:, 0]] - Vp[E[:, 1]], axis=1)
        ratio = (Lp / np.maximum(El, 1e-12))[okE]
        res = {'mesh': n, 'code': code, 'weights': mode, 'post': post, 'deg': deg, 'bones': len(R.bones), 'posed': posed, 'fallback': fallback,
               'stretch_max': float(ratio.max()), 'stretch_p999': float(np.quantile(ratio, 0.999)),
               'share_gt2': float((ratio > 2).mean()), 'share_gt3': float((ratio > 3).mean()), 'share_lt033': float((ratio < 1 / 3).mean()),
               'follow_med': float(np.median(err[use])) if use.any() else None, 'follow_p95': float(np.quantile(err[use], 0.95)) if use.any() else None,
               'follow_gt1': float((err[use] > 1).mean()) if use.any() else None, 'verts_used': int(use.sum()), 'verts': len(V0), 'time_weights': tw}
        json.dump(res, open(os.path.join(out, '%s_%s%s.json' % (n, mode, ('_' + post) if post else '')), 'w'), indent=1)
        np.savez_compressed(os.path.join(out, '%s_%s%s.npz' % (n, mode, ('_' + post) if post else '')), V0=V0.astype(np.float32), Vp=Vp.astype(np.float32), E=E,
                            err=err.astype(np.float32), ratio=np.where(okE, Lp / np.maximum(El, 1e-12), 1).astype(np.float32))
        print('RESULT %-14s %-6s %-6s bones %3d stretch max %8.2f p99.9 %5.2f >2 %.4f >3 %.4f <1/3 %.4f | follow err med %.2f p95 %.2f >1r %.3f | fb %s' % (
            n, mode, post or '-', len(R.bones), res['stretch_max'], res['stretch_p999'], res['share_gt2'], res['share_gt3'], res['share_lt033'],
            res['follow_med'], res['follow_p95'], res['follow_gt1'], fallback), flush=True)
