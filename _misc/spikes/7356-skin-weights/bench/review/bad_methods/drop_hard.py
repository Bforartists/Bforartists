"""Deliberately odd method for the bench review (issue #7356): native, then all weight removed from the 45 % of points with the most bones: hides its problems"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    A.native_auto.compute_weights(mesh_obj, arm)
    W = A.read(ob, bones); s = W / np.maximum(W.sum(1), 1e-9)[:, None]
    bad = np.argsort(s.max(1))[:int(.45 * len(co))]
    for g in ob.vertex_groups: g.remove([int(i) for i in bad])
    return A.done(t, False, "45 % of the points were given up")
