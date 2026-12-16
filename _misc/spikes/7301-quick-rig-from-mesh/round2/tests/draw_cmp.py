"""draw_cmp.py OUT.png TAG_BEFORE TAG_AFTER mesh1 mesh2 ...: one row per mesh: before front, after front, after side (Mesh grey, bones blue, joints green, root orange, unconnected parent link dotted orange)."""
import os, sys, json
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location('dr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'draw_rigs.py'))
src = open(spec.origin).read().replace('\nmain()\n', '\n')
ns = {'__file__': spec.origin}
exec(compile(src, 'draw_rigs', 'exec'), ns)
REV = ns['REV']; panel = ns['panel']; VIEWS = ns['VIEWS']; W = ns['W']; H = ns['H']
out, tb, ta = sys.argv[1], sys.argv[2], sys.argv[3]
names = sys.argv[4:]
sheet = Image.new('RGB', (W * 3, H * len(names)), '#2b2b2b')
for r, m in enumerate(names):
    z = np.load(os.path.join(REV, 'dump', m + '.npz'))
    mesh = {'V': z['V'].astype(float), 'E': z['E']}
    def load(t):
        f = os.path.join(REV, 'results', t, m + '.json')
        return json.load(open(f)) if os.path.exists(f) else None
    rb, ra = load(tb), load(ta)
    for c, (res, v, t) in enumerate([(rb, VIEWS[0], tb), (ra, VIEWS[0], ta), (ra, VIEWS[1], ta)]):
        ttl = '%s %s %s: %s bones' % (t, m, v[0], res and res['nbones'])
        sheet.paste(panel(mesh, res, v, ttl), (c * W, r * H))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
sheet.save(out)
print('saved', out)
