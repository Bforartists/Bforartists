"""t4_timing.py - R4 time per step per mesh, in Python, one process per mesh, nothing of mine running beside it. Args: --names a,b|all
Steps: gather (world triangles + BVH), centre line (Auto: contraction, and voxel thinning when it runs), inside radii, join, refine, root+tree, junctions, chains, symmetry,
armature (create_armature), weights (numbers), groups (vertex groups, parent, modifier). Writes results/r4/timing_<name>.json"""
import sys, os, json, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import numpy as np
import bpy
from bfa_quick_rig import pipeline as PL, build as B, weights as W

a = K.parse_args()
names = a['names'].split(',') if a['names'] != 'all' else [n for _, n in K.all_meshes()]
out = os.path.join(K.WORK, 'results', 'r4')
os.makedirs(out, exist_ok=True)
for n in names:
    s, objs = K.open_mesh(n)
    K.select(objs)
    t0 = time.perf_counter()
    R = PL.analyse(objs, PL.Options(), cursor=(0, 0, 0))
    t_an = time.perf_counter() - t0
    t0 = time.perf_counter()
    arm = B.create_armature(bpy.context, R.bones, n + ' Rig')
    t_arm = time.perf_counter() - t0
    t_w = 0.0
    for ob in objs:
        V = B.mesh_world_vertices(ob)
        t0 = time.perf_counter()
        idx, w = W.smooth_weights(V, R.bones)
        t_w += time.perf_counter() - t0
    t0 = time.perf_counter()
    B.bind_smooth(objs, arm, R.bones)       # computes the weights again inside; groups time = this call - weights time
    t_bind = time.perf_counter() - t0
    tm = dict(R.timing)
    cl = tm.pop('centre_line_detail', {})
    res = {'mesh': n, 'triangles': int(len(R.F)), 'method': R.info.get('method'), 'bones': len(R.bones), 'analyse_wall': t_an, 'steps': tm,
           'centre_line_detail': cl, 'armature': t_arm, 'weights': t_w, 'groups_parent_modifier': max(t_bind - t_w, 0.0),
           'total': t_an + t_arm + t_w + max(t_bind - t_w, 0.0)}
    json.dump(res, open(os.path.join(out, 'timing_%s.json' % n), 'w'), indent=1)
    print('RESULT %-22s tris %6d %-6s bones %3d  total %.2fs  [centre line %.2f, other analysis %.2f, armature %.2f, weights %.2f, groups %.2f]' % (
        n, len(R.F), R.info.get('method'), len(R.bones), res['total'], tm['centre_line'], t_an - tm['centre_line'], t_arm, t_w, res['groups_parent_modifier']), flush=True)
