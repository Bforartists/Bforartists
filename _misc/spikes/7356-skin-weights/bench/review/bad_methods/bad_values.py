"""Deliberately odd method for the bench review (issue #7356): native, then NaN on 5 % of points, and a sum of 0.02 on another 5 %"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    A.native_auto.compute_weights(mesh_obj, arm)
    W = A.read(ob, bones); k = np.random.default_rng(5).permutation(len(co)); m = len(co) // 20
    W[k[m:2 * m]] *= 0.02
    A.write(ob, arm, bones, W)
    for v in k[:m]: ob.vertex_groups[bones[0]["name"]].add([int(v)], float("nan"), 'REPLACE')
    return A.done(t)
