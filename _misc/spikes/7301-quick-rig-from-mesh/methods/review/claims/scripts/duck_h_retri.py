import sys, os, json, importlib.util, math
import bpy, bmesh
import numpy as np
R = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/methods/review'
sys.argv = ['x', '--', '--names', 'none']
spec = importlib.util.spec_from_file_location('rt', R + '/retri_test.py')
src = open(R + '/retri_test.py').read().split("a = sys.argv")[0]
exec(compile(src, 'rt', 'exec'))
R = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/methods/review'
m1 = load(R + '/code/m1/skeletonize.py')
for seed in (5, 6, 7):
    for do in (False, True):
        bpy.ops.wm.open_mainfile(filepath='" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes/out/duck_rubber.blend')
        ob = bpy.data.objects['duck_rubber']
        if do:
            retri(ob, seed)
        res = m1.skeletonize([ob])
        st = res['meta']['stats']
        deg = {}
        for a, b in res['edges']:
            deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
        print('DUCK seed %d retri %s h %.5f thin %.5f ends %d' % (seed, do, st['h'], st['thin_thickness'], sum(1 for v in deg.values() if v == 1)), flush=True)
