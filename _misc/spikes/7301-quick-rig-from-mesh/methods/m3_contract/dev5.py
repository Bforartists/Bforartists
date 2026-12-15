"""dev5.py - development: score one parameter set over base meshes and the re-triangulated/subdivided variants (npz from run_stability.py).
Usage: python dev5.py key=value ..."""
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import skeletonize as sk
sys.path.insert(0, os.path.join(HERE, '..', '..', 'meshes')); import score as S
M = os.path.join(HERE, '..', '..', 'meshes')
params = {}
for a in sys.argv[1:]:
    k, v = a.split('='); params[k] = float(v) if ('.' in v or 'e' in v) else int(v)
base = ['duck_rubber', 'octopus', 'glove_hand', 'teddy_biped', 'balloon_dog', 'starfish', 'cactus', 'flower_stalk', 'duck_rubber_lowpoly', 'tree_bare', 'tail_fluffy']
jobs = [(n, 'base') for n in base] + [(n, v) for n in ['duck_rubber', 'octopus', 'glove_hand', 'teddy_biped'] for v in ('retri', 'subdiv')]
tot_end = 0; tot_cov = 0
line = []
for n, v in jobs:
    if v == 'base':
        d = np.load(os.path.join(M, 'dump', n + '.npz'))
    else:
        p = os.path.join(HERE, 'tmp', 'stab_meshes', '%s__%s.npz' % (n, v))
        if not os.path.exists(p): continue
        d = np.load(p)
    r = sk.skeletonize_arrays(d['V'].astype(float), d['F'].astype(np.int64), **params)
    t = json.load(open(os.path.join(M, 'out', n + '.skel.json')))
    sc = S.score(t, {'nodes': r['nodes'], 'edges': r['edges']})
    line.append('%s/%s %.2f %+d' % (n[:6], v[:2], sc['chain_coverage']['fraction'], sc['ends']['diff']))
    tot_end += abs(sc['ends']['diff']); tot_cov += sc['chain_coverage']['fraction']
print(sys.argv[1:], 'sum|end|', tot_end, 'sum cover %.2f' % tot_cov, 'n', len(line))
print('  ' + ' | '.join(line))
