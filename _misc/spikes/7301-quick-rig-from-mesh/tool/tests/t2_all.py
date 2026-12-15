"""t2_all.py - analysis of test meshes without building the rig (R1, R2 data). Args: --names a,b (or all) --tag TAG [--opts JSON]
[--rawcache DIR] Writes results/<tag>/<name>.json: bones, centre-line graphs (joined, cleaned), rig graph, timing, info.
The raw centre line (the slow part) is cached per (shape, mesh) in rawcache so settings of later steps can be compared on the same input."""
import sys, os, json, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import numpy as np
import bpy

a = K.parse_args()
names = a['names'].split(',') if a['names'] != 'all' else [n for _, n in K.all_meshes()]
tag = a['tag']
opts = json.loads(a.get('opts', '{}'))
rawdir = a.get('rawcache', os.path.join(K.WORK, 'results', 'raw'))
out = os.path.join(K.WORK, 'results', tag)
os.makedirs(out, exist_ok=True)
os.makedirs(rawdir, exist_ok=True)
from bfa_quick_rig import pipeline as PL, graph as G


def tolist(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


for n in names:
    s, objs = K.open_mesh(n)
    o = PL.Options(**opts)
    rawf = os.path.join(rawdir, '%s__%s_%.2f.json' % (n, o.shape, o.detail))
    raw = None
    if os.path.exists(rawf) and not a.get('fresh'):
        j = json.load(open(rawf))
        raw = (j['nodes'], j['edges'], j['info'])
    t0 = time.perf_counter()
    R = PL.analyse(objs, o, cursor=(0, 0, 0), raw=raw)
    dt = time.perf_counter() - t0
    if raw is None:
        json.dump({'nodes': R.raw[0], 'edges': R.raw[1], 'info': R.raw[2]}, open(rawf, 'w'), default=tolist)
    res = {'mesh': n, 'set': s, 'bones': [{k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in b.items() if k not in ('jh', 'jt')} for b in R.bones],
           'timing': R.timing, 'info': {k: v for k, v in R.info.items() if k not in ('junction_moves',)},
           'moves': R.info.get('junction_moves', []), 'skel_joined': R.skel_joined, 'skel_clean': R.skel_clean,
           'rig_graph': PL.bones_to_skel(R.bones), 'chains': [[{'name': c.name, 'parent': c.parent, 'nb': len(c.pts) - 1, 'side': c.side,
                                                              'attach': [float(x) for x in (R.graph.P[c.attach] if c.attach >= 0 and c.attach < len(R.graph) else [0, 0, 0])]} for c in ch] for ch in R.chains],
           'wall': dt}
    json.dump(res, open(os.path.join(out, n + '.json'), 'w'), default=tolist)
    if raw is None:
        # recompute raw via the cached steps: analyse() does not return it, so save through a second call is avoided: re-run centre_line is costly
        pass
    print('RESULT %-22s bones %3d chains %s pieces %d method %s time %.2f (centre line %.2f) sym %s pairs %s' % (
        n, len(R.bones), [len(c) for c in R.chains], len(R.pieces), R.info.get('method'), dt, R.timing['centre_line'],
        R.info.get('symmetric'), R.info.get('sym_pairs')), flush=True)
