"""Deliberately odd method for the bench review (issue #7356): native, then 30 % of the forearm (or second knuckle) weight handed to the next bone up the same limb"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    A.native_auto.compute_weights(mesh_obj, arm)
    W = A.read(ob, bones); n = [b["name"] for b in bones]
    for i, b in enumerate(bones):
        if ("forearm" in b["name"] or "shin" in b["name"] or ".02." in b["name"]) and b["parent"]:
            d = 0.3 * W[:, i]; W[:, i] -= d; W[:, n.index(b["parent"])] += d
    A.write(ob, arm, bones, W)
    return A.done(t)
