"""rv_chains.py - point 1 and 2 of the review: bone and chain counts and how far the bone chains leave the centre line.
Args: --code orig|patched --names a,b|all|new --tag TAG [--opts JSON] [--fresh 1]
Runs pipeline.analyse (no armature) per mesh. The raw centre line (slow part) is cached in review/raw/<code>/ per (mesh, shape, detail),
computed by this script itself the first time (never read from the builder's cache).
Bend measure ("dev"): for every chain, every centre-line node it was made from (graph nodes after clean-up) -> distance to the chain's
bone polyline, divided by the node's inside radius. Reported: max and 95 % over all nodes of the mesh, and the same in metres / size.
Writes results/<tag>/<mesh>.json (bones as lists, chains, counts) and prints one line per mesh."""
import sys, os, json, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy

a = rv.args()
code = a.get('code', 'orig')
rv.use_code(code)
from bfa_quick_rig import pipeline as PL
import bfa_quick_rig.chains as _CH
for kv in filter(None, a.get('set', '').split(';')):      # sweep of module constants, e.g. --set "AUTO_GAIN=5;THICK_BONE=2"
    k, v = kv.split('=')
    setattr(_CH, k, float(v))
if a['names'] == 'all38':
    names = [n for _, n in rv.all_names(('orig', 'heldout', 'new', 'new2'))]
elif a['names'] == 'new2':
    names = [n for _, n in rv.all_names(('new2',))]
elif a['names'] == 'all34':
    names = [n for _, n in rv.all_names()]
elif a['names'] == 'all':
    names = [n for _, n in rv.all_names()]
elif a['names'] == 'new':
    names = [n for _, n in rv.all_names(('new',))]
else:
    names = a['names'].split(',')
opts = json.loads(a.get('opts', '{}'))
tag = a['tag']
out = os.path.join(rv.REV, 'results', tag)
os.makedirs(out, exist_ok=True)
rawdir = os.path.join(rv.REV, 'raw', a.get('rawset', code))
os.makedirs(rawdir, exist_ok=True)


def seg_dist(P, A, B):
    """distance of points P (n,3) to polyline A->B segments (m,3 each)."""
    best = np.full(len(P), 1e30)
    for a_, b_ in zip(A, B):
        ab = b_ - a_
        L2 = max(float(ab @ ab), 1e-30)
        t = np.clip((P - a_) @ ab / L2, 0, 1)
        d = np.linalg.norm(P - (a_ + t[:, None] * ab), axis=1)
        best = np.minimum(best, d)
    return best



def truth_exits(tr):
    """for every truth chain with a parent: the point where it LEAVES the parent's volume (first node of the child whose distance to the parent's polyline is at least the
    parent's radius there), and the child's radius at that node. Truth junctions lie on the parent's centre line; this is the surface point the round 2 limb start aims at."""
    nodes = np.array(tr['nodes'])
    byname = {c['name']: c for c in tr['chains']}
    out = []
    for c in tr['chains']:
        if not c.get('parent') or c['parent'] not in byname:
            continue
        P = byname[c['parent']]
        pp = nodes[P['nodes']][:, :3]
        pr = nodes[P['nodes']][:, 3]
        cn = nodes[c['nodes']]
        hit = None
        for k in range(1, len(cn)):
            q = cn[k, :3]
            d = np.linalg.norm(pp[:, None, :] - q[None], axis=2)[:, 0]
            j = int(np.argmin(d))
            # nearest point on the parent polyline (segments)
            best, rr = 1e30, pr[j]
            for m in range(len(pp) - 1):
                ab = pp[m + 1] - pp[m]
                t = min(1.0, max(0.0, float((q - pp[m]) @ ab) / max(float(ab @ ab), 1e-18)))
                dd = float(np.linalg.norm(q - (pp[m] + ab * t)))
                if dd < best:
                    best, rr = dd, pr[m] + (pr[m + 1] - pr[m]) * t
            if best >= rr:
                hit = (q, max(float(cn[k, 3]), 1e-3))
                break
        if hit is None:
            hit = (cn[0, :3], max(float(cn[0, 3]), 1e-3))
        out.append((c['name'], hit[0], hit[1]))
    return out


def start_ratio(R_, c, ch_list):
    """distance of the chain's first joint from the parent chain's polyline, divided by the parent's radius at the nearest point (0 = on the centre line, 1 = on the surface)."""
    par = ch_list[c.parent]
    if len(par.pts) < 2:
        return None
    q = c.pts[0]
    best, rr = 1e30, 1.0
    for m in range(len(par.pts) - 1):
        ab = par.pts[m + 1] - par.pts[m]
        t = min(1.0, max(0.0, float((q - par.pts[m]) @ ab) / max(float(ab @ ab), 1e-18)))
        dd = float(np.linalg.norm(q - (par.pts[m] + ab * t)))
        if dd < best:
            best, rr = dd, par.rad[m] + (par.rad[m + 1] - par.rad[m]) * t
    return best / max(rr, 1e-9)


for n in names:
    s, objs = rv.open_mesh(n)
    o = PL.Options(**opts)
    rawf = os.path.join(rawdir, '%s__%s_%.2f.json' % (n, o.shape, o.detail))
    raw = None
    if os.path.exists(rawf) and not a.get('fresh'):
        j = json.load(open(rawf))
        raw = (j['nodes'], j['edges'], j['info'])
    t0 = time.perf_counter()
    R = PL.analyse(objs, o, cursor=(0, 0, 0), raw=raw)
    dt = time.perf_counter() - t0
    if raw is None and R.raw[0]:
        json.dump({'nodes': R.raw[0], 'edges': R.raw[1], 'info': R.raw[2]}, open(rawf, 'w'), default=rv.jdefault)
    g = R.graph
    diag = float(np.linalg.norm(R.V.max(0) - R.V.min(0)))
    devs, devm = [], []
    chains = []
    for pi, ch in enumerate(R.chains):
        for c in ch:
            ids = c.nodes[1:] if c.parent >= 0 else c.nodes
            ids = [i for i in ids if i < len(g) and g.adj[i] or i == c.nodes[-1]]
            P = np.array([g.P[i] for i in ids]) if ids else np.zeros((0, 3))
            if len(P) and len(c.pts) > 1:
                d = seg_dist(P, c.pts[:-1], c.pts[1:])
                rr = np.array([g.Rin[i] for i in ids])
                r = np.maximum(rr, 0.5 * max(float(np.median(rr)), 1e-9))   # tip nodes have an inside radius near 0: floor at half the chain's median
                devs.extend((d / r).tolist())
                devm.extend((d / diag).tolist())
                dmax = float((d / r).max())
            else:
                dmax = 0.0
            L = float(np.linalg.norm(np.diff(c.pts, axis=0), axis=1).sum()) if len(c.pts) > 1 else 0.0
            chains.append({'piece': pi, 'name': c.name, 'side': c.side, 'parent': c.parent, 'nb': len(c.pts) - 1, 'L': L,
                           'r_mean': float(np.mean(c.rad)), 'dev_max': dmax})
    tr = rv.truth(n)
    sr = [start_ratio(R, c, ch) for ch in R.chains for c in ch if c.parent >= 0]
    sr = [x for x in sr if x is not None]
    starts = np.array([c.pts[0] for ch in R.chains for c in ch if c.parent >= 0]) if sr else np.zeros((0, 3))
    ex_err = []
    if tr and len(starts):
        for nm_, q_, r_ in truth_exits(tr):
            ex_err.append(float(np.linalg.norm(starts - q_, axis=1).min() / r_))
    tb = sum(len(c['nodes']) - 1 for c in tr['chains']) if tr else None
    tc = len(tr['chains']) if tr else None
    devs = np.array(devs) if devs else np.zeros(1)
    devm = np.array(devm) if devm else np.zeros(1)
    res = {'mesh': n, 'set': s, 'code': code, 'opts': opts, 'method': R.info.get('method'), 'nbones': len(R.bones), 'nchains': len(chains),
           'truth_bones': tb, 'truth_chains': tc, 'pieces': len(R.pieces), 'diag': diag,
           'dev_max_r': float(devs.max()), 'dev_p95_r': float(np.quantile(devs, 0.95)), 'dev_max_size': float(devm.max()),
           'chains': chains, 'symmetric': R.info.get('symmetric'), 'sym_pairs': R.info.get('sym_pairs'), 'auto': R.info.get('auto'),
           'bones': [{k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in b.items() if k not in ('jh', 'jt')} for b in R.bones],
           'start_ratio': sr, 'exit_err': ex_err, 'hubs': R.info.get('hubs_merged'), 'roles': R.info.get('roles'), 'time': dt, 'timing': R.timing, 'skel_clean': R.skel_clean, 'rig_graph': PL.bones_to_skel(R.bones), 'roots': [int(p['root']) for p in R.pieces]}
    json.dump(res, open(os.path.join(out, n + '.json'), 'w'), default=rv.jdefault)
    print('RESULT %-20s %-5s bones %4d (truth %s) chains %3d (truth %s) pieces %d devmax %.2f r p95 %.2f r  %.3f size  t %.2f' % (
        n, res['method'], res['nbones'], tb, res['nchains'], tc, res['pieces'], res['dev_max_r'], res['dev_p95_r'], res['dev_max_size'], dt), flush=True)
