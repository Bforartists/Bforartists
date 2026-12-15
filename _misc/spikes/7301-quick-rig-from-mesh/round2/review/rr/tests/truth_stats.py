"""truth_stats.py - per truth chain: length, mean truth radius, bones (nodes-1), L/r. Plain python (no bpy)."""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
QR = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
SETS = [os.path.join(QR, 'meshes', 'out'), os.path.join(QR, 'methods', 'review', 'heldout', 'out')]
rows = []
for s in SETS:
    man = json.load(open(os.path.join(s, 'manifest.json')))
    for n in man:
        t = json.load(open(os.path.join(s, n + '.skel.json')))
        N = np.array(t['nodes'])
        tot = 0
        per = []
        for c in t['chains']:
            ids = c.get('path') or c['nodes']
            P = N[ids, :3]; r = N[ids, 3]
            L = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
            nb = len(c['nodes']) - 1
            tot += nb
            per.append((c['name'], nb, L, float(r.mean()), L / max(r.mean(), 1e-9)))
        rows.append((n, tot, per))
for n, tot, per in rows:
    print('%-20s truth bones %3d chains %2d' % (n, tot, len(per)))
    for name, nb, L, r, q in per[:12]:
        print('    %-16s bones %2d  L %.3f  r %.4f  L/r %6.1f  L/(r*bones) %5.1f' % (name, nb, L, r, q, q / max(nb, 1)))
