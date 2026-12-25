"""Deliberately odd method for the bench review (issue #7356): native times random noise per point and bone (factor 0.4 to 1.6)"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    A.native_auto.compute_weights(mesh_obj, arm)
    W = A.read(ob, bones) * np.random.default_rng(3).uniform(.4, 1.6, (len(co), len(bones)))
    A.write(ob, arm, bones, W)
    return A.done(t)
