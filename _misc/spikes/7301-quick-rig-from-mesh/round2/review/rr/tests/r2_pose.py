"""r2_pose.py - R3 of round 2: the limb pose test, name independent (it works from the Result's chains, not from bone names).
Args: --code r1|r2 --names a,b|all34 --weights AUTO|SMOOTH|RIGID --tag TAG [--opts JSON]
Per mesh: rig as the operator makes it (pipeline + build, Automatic weights with the Smooth fall-back), every vertex weight sum checked, then the first bone of every
child chain (limb) is rotated by 30 degrees about its local X and measured against the TRUTH chains of the test mesh:
  follow   share of the limb's truth vertices that move at least half of the displacement a rigid rotation about the bone head would give
  stay     share of the rest of the mesh that moves less than 1 % of the limb length (vertices within 2 truth radii of the limb start are skipped)
  stretch  largest ratio of an edge length after / before (and the 99.9 % value)
A found chain is matched to the truth chain whose tip is nearest to the found tip (within max(3 tip radii, 0.1 of the truth chain length)); the others are unmatched.
Writes results/<tag>_<weights>/<mesh>.pose.json (derived from the round 1 script t3_pose.py)."""
import sys, os, json, time, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
from mathutils import Vector, Matrix

a = rv.args()
rv.use_code(a.get('code', 'r2'))
names = a['names'].split(',') if a['names'] != 'all34' else [n for _, n in rv.all_names()]
wmode = a.get('weights', 'AUTO')
tag = a.get('tag', 'pose')
opts = json.loads(a.get('opts', '{}'))
out = os.path.join(rv.REV, 'results', '%s_%s' % (tag, wmode))
os.makedirs(out, exist_ok=True)
from bfa_quick_rig import pipeline as PL, build as B
if a.get('wv1'):
    # the first version of the smooth weights (joint-blend along the bone), kept in code_ref for the before/after numbers
    sys.path.insert(0, os.path.join(K.WORK, 'code_ref'))
    import weights_v1_joint_blend as WV1
    B.W.smooth_weights = WV1.smooth_weights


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


def truth_owner(truth):
    nodes = np.array(truth['nodes'])[:, :3]
    rad = np.array(truth['nodes'])[:, 3]
    ch = truth['chains']
    idx = {c['name']: i for i, c in enumerate(ch)}
    owner = -np.ones(len(nodes), int)
    for i, c in enumerate(ch):
        path = c.get('path') or c['nodes']
        for k, nd in enumerate(path):
            if k == 0 and c.get('parent') is not None:
                continue
            owner[nd] = i
    for nd in range(len(nodes)):
        if owner[nd] < 0:
            # nodes not on any path: nearest owned node
            d = np.linalg.norm(nodes - nodes[nd], axis=1)
            d[owner < 0] = 1e30
            owner[nd] = owner[int(np.argmin(d))]
    par = [idx.get(c.get('parent'), -1) if c.get('parent') else -1 for c in ch]
    return nodes, rad, owner, par


def subtree(par, i):
    s = {i}
    ch = True
    while ch:
        ch = False
        for j, p in enumerate(par):
            if p in s and j not in s:
                s.add(j)
                ch = True
    return s


def chain_key(name):
    base = name
    suffix = ''
    if base.endswith('.L') or base.endswith('.R'):
        suffix = base[-2:]
        base = base[:-2]
    parts = base.split('.')
    if len(parts) > 1 and parts[-1].isdigit():
        parts = parts[:-1]
    k = '.'.join(parts)
    if k == 'root':
        k = 'spine'
    elif k.startswith(tuple('ABCDEFGHIJKLMNOPQRSTUVWXYZ')) and False:
        pass
    return k + suffix


for n in names:
    s, objs = rv.open_mesh(n)
    truth = rv.truth(n)
    o = PL.Options(**opts)
    ctx = bpy.context
    rv.select(objs)
    t0 = time.perf_counter()
    R = PL.analyse(objs, o, cursor=(0, 0, 0))
    t_an = time.perf_counter() - t0
    arm = B.create_armature(ctx, R.bones, n + ' Rig')
    t0 = time.perf_counter()
    fallback = []
    if R.info.get('method') == 'PIECES' and wmode in ('AUTO', 'RIGID'):
        B.bind_pieces(objs, arm, R.bones, R.vertex_bone)
    elif wmode == 'SMOOTH':
        B.bind_smooth(objs, arm, R.bones)
    elif wmode == 'RIGID':
        B.bind_rigid(objs, arm, R.bones)
    elif wmode == 'AUTO':
        failed = B.bind_automatic(ctx, objs, arm, R.bones)
        fallback = [f.name for f in failed]
        if failed:
            B.bind_smooth(failed, arm, R.bones)
    t_w = time.perf_counter() - t0
    # weight check
    bad_sum, nverts, nzero = 0, 0, 0
    for ob in objs:
        sums = B.group_weight_sums(ob)
        nverts += len(sums)
        nzero += int((sums <= 1e-6).sum())
        bad_sum += int((np.abs(sums - 1.0) > 1e-3).sum())
    V0, E = eval_verts(objs)
    tn, tr, owner, tpar = truth_owner(truth)
    # nearest truth node per vertex
    own_v = np.empty(len(V0), int)
    near_node = np.empty(len(V0), int)
    for s0 in range(0, len(V0), 4000):
        d = np.linalg.norm(V0[s0:s0 + 4000, None, :] - tn[None], axis=2)
        j = d.argmin(1)
        near_node[s0:s0 + 4000] = j
        own_v[s0:s0 + 4000] = owner[j]
    # found chains and their first bones
    bones = arm.data.bones
    keys = {}
    def M_head(nm):
        return float(np.linalg.norm(np.array(arm.matrix_world @ bones[nm].head_local) - np.array(arm.matrix_world @ bones[0].head_local)))
    chains_found = []
    for bi, b in enumerate(R.bones):
        if b is None or b.get('chain', -1) < 0:
            continue
        keys.setdefault((b.get('piece', 0), b['chain']), []).append(b['name'])
    for (pi, ci), lst in (keys.items() if R.info.get('method') != 'PIECES' else []):
        ch = R.chains[pi][ci]
        if ch.parent < 0:
            continue
        # CONNECTOR limbs: the animator poses the joint at the surface (the limb proper, the bone after the short connector); the connector is the girdle
        first = lst[1] if (getattr(ch, 'link_mode', '') == 'CONNECTOR' and len(lst) > 1) else lst[0]
        chains_found.append((ch.name + ('.' + ch.side if ch.side else ''), first, lst[-1]))
    keys = {'spine': [b['name'] for b in R.bones if b is not None and b.get('chain', -1) == 0]}
    if R.info.get('method') == 'PIECES':          # round 2 assemblies: every part's bone except the root bone is one 'chain'
        chains_found = [(b['name'], b['name'], b['name']) for b in R.bones if b['parent'] >= 0 and b['name'] != 'root']
    tch = truth['chains']
    tips = np.array([tn[c['nodes'][-1]] for c in tch])
    per = []
    worst_stretch = 1.0
    worst_p999 = 1.0
    El = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1)
    okE = El > 1e-9
    M = np.array(arm.matrix_world)
    nun = 0
    t_pose = time.perf_counter()
    for key, fb, lb in chains_found:
        tipF = M @ np.array(list(bones[lb].tail_local) + [1.0])
        d = np.linalg.norm(tips - tipF[:3], axis=1)
        ci = int(d.argmin())
        c = tch[ci]
        path = c.get('path') or c['nodes']
        Lc = float(np.linalg.norm(np.diff(tn[path], axis=0), axis=1).sum())
        if ci == 0 or tpar[ci] == -1 or d[ci] > max(3 * tr[c['nodes'][-1]], 0.1 * Lc):
            nun += 1
            per.append({'chain': key, 'matched': None})
            continue
        sub = subtree(tpar, ci)
        in_limb = np.isin(own_v, list(sub))
        start = tn[c['nodes'][0]]
        rs = max(tr[c['nodes'][0]], tr[c['nodes'][1]])
        near_start = np.linalg.norm(V0 - start, axis=1) < 2 * rs
        pb = arm.pose.bones[fb]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (math.radians(30), 0, 0)
        bpy.context.view_layer.update()
        Vp, _E = eval_verts(objs)
        pb.rotation_euler = (0, 0, 0)
        bpy.context.view_layer.update()
        Hh = (arm.matrix_world @ Vector(bones[fb].head_local))
        ax = (arm.matrix_world.to_3x3() @ bones[fb].matrix_local.to_3x3() @ Vector((1, 0, 0))).normalized()
        Rm = Matrix.Rotation(math.radians(30), 3, ax)
        Hn = np.array(Hh)
        Ve = (np.array(Rm) @ (V0 - Hn).T).T + Hn
        de = Ve - V0
        dp = Vp - V0
        ne = np.linalg.norm(de, axis=1)
        use = in_limb & (ne > 0.01 * Lc)
        sproj = (dp * de).sum(1) / np.maximum(ne ** 2, 1e-30)
        follow = float((sproj[use] >= 0.5).mean()) if use.any() else None
        # REVIEW: the same share over the limb vertices OUTSIDE the parent's volume only (the vertex's nearest truth node lies at least one parent radius from
        # the parent's truth polyline). The truth limb starts on the parent's centre line, so `follow` also counts body vertices between the centre line and the
        # surface: a joint at the surface (round 2) is right not to carry them rigidly, and `follow` scores that as a miss.
        pc = tch[tpar[ci]]
        ppath = pc.get('path') or pc['nodes']
        PP, PR = tn[ppath], tr[ppath]
        nd = np.unique(near_node[use])
        dpar = np.full(len(tn), 0.0)
        for q in nd:
            dd = np.linalg.norm(PP - tn[q], axis=1)
            dpar[q] = float(dd.min() / max(PR[int(dd.argmin())], 1e-9))
        out_mask = use & (dpar[near_node] >= 1.0)
        follow_out = float((sproj[out_mask] >= 0.5).mean()) if out_mask.any() else None
        rest = ~in_limb & ~near_start
        stay = float((np.linalg.norm(dp[rest], axis=1) < 0.01 * Lc).mean()) if rest.any() else None
        Lp = np.linalg.norm(Vp[E[:, 0]] - Vp[E[:, 1]], axis=1)
        ratio = np.where(okE, Lp / np.maximum(El, 1e-9), 1.0)
        worst_stretch = max(worst_stretch, float(ratio.max()))
        worst_p999 = max(worst_p999, float(np.quantile(ratio, 0.999)))
        per.append({'chain': key, 'truth_chain': c['name'], 'limb_vertices': int(use.sum()), 'follow': follow, 'follow_out': follow_out, 'out_vertices': int(out_mask.sum()), 'stay': stay, 'stretch_max': float(ratio.max())})
    if not any(p.get('follow') is not None for p in per) and any(k == 'spine' for k in keys) and len(keys['spine']) >= 3:
        # a mesh with a single chain (tentacle, tail, scarf, hose): rotate a bone a third of the way along the spine and measure the part beyond it
        lst = sorted(keys['spine'], key=lambda x: M_head(x))
        fb = lst[max(1, len(lst) // 3)]
        path = tch[0].get('path') or tch[0]['nodes']
        pos = -np.ones(len(tn), int)
        for k_, nd in enumerate(path):
            pos[nd] = k_
        Hh = arm.matrix_world @ Vector(bones[fb].head_local)
        dh = np.linalg.norm(tn[path] - np.array(Hh), axis=1)
        ph = int(dh.argmin())
        Lc = float(np.linalg.norm(np.diff(tn[path], axis=0), axis=1).sum())
        vp = pos[near_node]
        in_limb = vp > ph + 1
        rs = tr[path[ph]]
        near_start = np.linalg.norm(V0 - np.array(Hh), axis=1) < 2 * rs
        pb = arm.pose.bones[fb]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (math.radians(30), 0, 0)
        bpy.context.view_layer.update()
        Vp, _E = eval_verts(objs)
        pb.rotation_euler = (0, 0, 0)
        bpy.context.view_layer.update()
        ax = (arm.matrix_world.to_3x3() @ bones[fb].matrix_local.to_3x3() @ Vector((1, 0, 0))).normalized()
        Rm = Matrix.Rotation(math.radians(30), 3, ax)
        Hn = np.array(Hh)
        Ve = (np.array(Rm) @ (V0 - Hn).T).T + Hn
        de, dp = Ve - V0, Vp - V0
        ne = np.linalg.norm(de, axis=1)
        use = in_limb & (ne > 0.01 * Lc)
        sproj = (dp * de).sum(1) / np.maximum(ne ** 2, 1e-30)
        follow = float((sproj[use] >= 0.5).mean()) if use.any() else None
        rest = (vp < ph - 1) & ~near_start
        stay = float((np.linalg.norm(dp[rest], axis=1) < 0.01 * Lc).mean()) if rest.any() else None
        Lp = np.linalg.norm(Vp[E[:, 0]] - Vp[E[:, 1]], axis=1)
        ratio = np.where(okE, Lp / np.maximum(El, 1e-9), 1.0)
        worst_stretch = max(worst_stretch, float(ratio.max()))
        worst_p999 = max(worst_p999, float(np.quantile(ratio, 0.999)))
        per.append({'chain': 'spine (bone %s, a third of the way)' % fb, 'truth_chain': tch[0]['name'], 'limb_vertices': int(use.sum()), 'follow': follow, 'stay': stay, 'stretch_max': float(ratio.max())})
    t_pose = time.perf_counter() - t_pose
    fol = [p['follow'] for p in per if p.get('follow') is not None]
    folo = [p['follow_out'] for p in per if p.get('follow_out') is not None]
    sta = [p['stay'] for p in per if p.get('stay') is not None]
    res = {'mesh': n, 'weights': wmode, 'fallback': fallback, 'vertices': nverts, 'zero_weight': nzero, 'bad_sum': bad_sum,
           'chains_found': len(chains_found), 'matched': len(fol), 'unmatched': nun,
           'follow_median': float(np.median(fol)) if fol else None, 'follow_min': float(min(fol)) if fol else None,
           'stay_median': float(np.median(sta)) if sta else None, 'stay_min': float(min(sta)) if sta else None,
           'follow_out_median': float(np.median(folo)) if folo else None, 'follow_out_min': float(min(folo)) if folo else None,
           'stretch_max': worst_stretch, 'stretch_p999': worst_p999, 'time_analyse': t_an, 'time_weights': t_w, 'per': per}
    json.dump(res, open(os.path.join(out, n + '.pose.json'), 'w'), indent=1)
    print('RESULT %-20s %-6s verts %6d zero %d badsum %d fallback %s chains %d matched %d follow med %s min %s stay med %s min %s stretch %.2f p99.9 %.2f  (w %.2fs)' % (
        n, wmode, nverts, nzero, bad_sum, fallback, len(chains_found), len(fol), None if not fol else round(res['follow_median'], 2),
        None if not fol else round(res['follow_min'], 2), None if not sta else round(res['stay_median'], 3), None if not sta else round(res['stay_min'], 3),
        worst_stretch, worst_p999, t_w), flush=True)
