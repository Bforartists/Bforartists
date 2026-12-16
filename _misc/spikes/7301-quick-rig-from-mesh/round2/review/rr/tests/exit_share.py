"""exit_share.py - review: for every OFFSET limb (a child chain that starts at its exit point), the share of the limb's centre-line length that lies beyond the exit
point, and the exit distance in parent radii. Uses the raw centre lines cached by rv_chains.py (raw/r2). Args: --code r2|patched --names all38|a,b [--opts JSON]"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
import numpy as np
import bpy
a = rv.args()
rv.use_code(a.get('code', 'r2'))
from bfa_quick_rig import pipeline as PL
names = [n for _, n in rv.all_names(('orig', 'heldout', 'new', 'new2'))] if a['names'] == 'all38' else a['names'].split(',')
opts = json.loads(a.get('opts', '{}'))
rawdir = os.path.join(rv.REV, 'raw', a.get('rawset', 'r2'))
for n in names:
    s, objs = rv.open_mesh(n)
    o = PL.Options(**opts)
    rawf = os.path.join(rawdir, '%s__%s_%.2f.json' % (n, o.shape, o.detail))
    raw = None
    if os.path.exists(rawf):
        j = json.load(open(rawf)); raw = (j['nodes'], j['edges'], j['info'])
    R = PL.analyse(objs, o, cursor=(0, 0, 0), raw=raw)
    g = R.graph
    rows = []
    for pi, chs in enumerate(R.chains):
        for ci, ch in enumerate(chs):
            if ch.parent < 0 or not ch.exit_ok:
                continue
            P = np.array([g.P[k] for k in ch.nodes])
            seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
            Lf, Lb = float(seg.sum()), float(seg[1:].sum())
            rows.append((ch.name + ('.' + ch.side if ch.side else ''), ch.link_mode, round(Lb / max(Lf, 1e-12), 3), round(Lf, 4), round(float(seg[0]) / max(g.Rin[ch.attach], 1e-9), 2), len(ch.pts) - 1, round(Lf / max(float(np.mean([g.Rin[k] for k in ch.nodes[1:]])), 1e-9), 2)))
    print('SHARE %-20s' % n, json.dumps(rows), flush=True)
