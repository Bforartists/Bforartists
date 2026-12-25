"""Deliberately odd method for the bench review (issue #7356): native, then 30 % of every middle finger weight handed to the ring finger"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    A.native_auto.compute_weights(mesh_obj, arm)
    W = A.read(ob, bones); n = [b["name"] for b in bones]
    for k in "123":
        for s in "LR":
            a, b = "DEF-f_middle.0%s.%s" % (k, s), "DEF-f_ring.0%s.%s" % (k, s)
            if a in n:
                d = 0.3 * W[:, n.index(a)]; W[:, n.index(a)] -= d; W[:, n.index(b)] += d
    A.write(ob, arm, bones, W)
    return A.done(t)
