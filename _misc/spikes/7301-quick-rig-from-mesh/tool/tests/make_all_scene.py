"""make_all_scene.py - blend/all_meshes.blend: the test meshes laid out in a 5 x 4 grid (one collection per mesh, name = mesh name), scaled so the
largest side is 1.5 m, standing on the ground (z = 0), transforms applied. The 241k-triangle dense tree is left out (it is the same tree as tree_bare).
Run: run_bfa.sh tests/make_all_scene.py"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import bpy
import numpy as np
from mathutils import Matrix

names = [n for n in K.manifest('orig') if n != 'tree_bare_dense']
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
SP = 2.2
for k, n in enumerate(names):
    src = os.path.join(K.SETS['orig'], n + '.blend')
    man = K.manifest('orig')[n]
    with bpy.data.libraries.load(src, link=False) as (dfrom, dto):
        dto.objects = [o for o in dfrom.objects if o in man['objects']]
    coll = bpy.data.collections.new(n)
    scene.collection.children.link(coll)
    objs = [o for o in dto.objects if o is not None]
    for o in objs:
        coll.objects.link(o)
    # combined box in world space
    pts = []
    for o in objs:
        for v in o.data.vertices:
            pts.append(o.matrix_world @ v.co)
    P = np.array([[p.x, p.y, p.z] for p in pts])
    lo, hi = P.min(0), P.max(0)
    s = 1.5 / float((hi - lo).max())
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    row, col = divmod(k, 5)
    gx, gy = (col - 2) * SP, -row * SP
    for o in objs:
        M = Matrix.Translation((gx, gy, 0)) @ Matrix.Scale(s, 4) @ Matrix.Translation((-cx, -cy, -lo[2])) @ o.matrix_world
        o.data.transform(M)
        o.matrix_world = Matrix.Identity(4)
        o.name = o.name if o.name.startswith(n) else n + '.' + o.name
    print('placed', n, len(objs), 'objects, scale %.3f' % s)
out = os.path.join(K.WORK, 'blend', 'all_meshes.blend')
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('SAVED', out, os.path.getsize(out))
