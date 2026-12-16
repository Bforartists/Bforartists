"""claim_two_objects.py - do the methods join shapes that are NOT one shape?  (review, claims check)
Scene: the duck (0.15 m) and the tentacle (1.36 m) loaded into one file, the tentacle moved so the gap between them
is GAP metres; all three methods (and combination b) get both objects in one call, as the tool would if the user
selected two unrelated things.  Prints the number of components of each graph and writes claims/two_objects_<gap>.json
Usage (run_bfa.sh): claim_two_objects.py -- --gap 0.3
"""
import sys, os, json, importlib.util
import bpy
import numpy as np
from mathutils import Matrix
R = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.normpath(os.path.join(R, '..', '..', 'meshes', 'out'))
sys.dont_write_bytecode = True
sys.path.insert(0, R)
import score as S


def load(p):
    spec = importlib.util.spec_from_file_location('mod_' + os.path.basename(os.path.dirname(p)), p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


a = sys.argv[sys.argv.index('--') + 1:]
gap = float(a[a.index('--gap') + 1])
bpy.ops.wm.open_mainfile(filepath=os.path.join(MESH, 'duck_rubber.blend'))
with bpy.data.libraries.load(os.path.join(MESH, 'tentacle.blend')) as (src, dst):
    dst.objects = ['tentacle']
ten = dst.objects[0]
bpy.context.scene.collection.objects.link(ten)
duck = bpy.data.objects['duck_rubber']
# duck spans x -0.043..0.043; tentacle spans about x -0.2..0.2 around 0: move it +X so the gap is `gap`
ten.matrix_world = Matrix.Translation((0.043 + gap + 0.2, 0, 0))
bpy.context.view_layer.update()
out = {}
for lab in ('m1', 'm2', 'm3', 'combo_b'):
    mod = load(os.path.join(R, 'code', lab, 'skeletonize.py'))
    res = mod.skeletonize([duck, ten])
    g = {'nodes': [list(map(float, n)) for n in res['nodes']], 'edges': [list(map(int, e)) for e in res['edges']]}
    x, r, e = S._graph(g)
    comps = S._components(len(x), e)
    out[lab] = {'components': comps, 'nodes': len(x)}
    json.dump(g, open(os.path.join(R, 'claims', 'two_objects_%s_%s.skel.json' % (gap, lab)), 'w'))
    print('TWO gap %.2f %-8s components %d nodes %d' % (gap, lab, comps, len(x)), flush=True)
json.dump(out, open(os.path.join(R, 'claims', 'two_objects_%s.json' % gap), 'w'), indent=1)
