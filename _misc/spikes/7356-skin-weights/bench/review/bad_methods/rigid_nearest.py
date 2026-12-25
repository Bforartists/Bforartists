"""Deliberately odd method for the bench review (issue #7356): every point 100 % on the nearest bone, no blend"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    W = np.zeros((len(co), len(bones)))
    W[np.arange(len(co)), A.bone_dist(co, bones).argmin(1)] = 1
    A.write(ob, arm, bones, W)
    return A.done(t)
