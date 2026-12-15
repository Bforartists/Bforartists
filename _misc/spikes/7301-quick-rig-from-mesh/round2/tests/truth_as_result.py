"""truth_as_result.py SET OUTTAG - the truth chains of a mesh set as a results/<OUTTAG>/<mesh>.json (bones = truth chain segments), for pictures."""
import json, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
REV = os.path.normpath(os.path.join(H, '..'))
SETS = {'new': os.path.join(REV, 'newshapes', 'out'), 'orig': os.path.join(REV, '..', '..', 'meshes', 'out'),
        'heldout': os.path.join(REV, '..', '..', 'methods', 'review', 'heldout', 'out')}
d = SETS[sys.argv[1]]; out = os.path.join(REV, 'results', sys.argv[2]); os.makedirs(out, exist_ok=True)
for n in json.load(open(os.path.join(d, 'manifest.json'))):
    t = json.load(open(os.path.join(d, n + '.skel.json'))); N = np.array(t['nodes'])
    bones = [{'head': N[a, :3].tolist(), 'tail': N[b, :3].tolist()} for c in t['chains'] for a, b in zip(c['nodes'][:-1], c['nodes'][1:])]
    nb = len(bones)
    json.dump({'mesh': n, 'bones': bones, 'nbones': nb, 'nchains': len(t['chains']), 'truth_bones': nb, 'truth_chains': len(t['chains'])}, open(os.path.join(out, n + '.json'), 'w'))
print('ok')
