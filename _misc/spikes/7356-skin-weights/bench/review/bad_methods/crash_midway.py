"""Deliberately odd method for the bench review (issue #7356): weights everything to one bone, then raises"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    W = np.zeros((len(co), len(bones))); W[:, 0] = 1
    A.write(ob, arm, bones, W)
    raise RuntimeError("solver blew up")
