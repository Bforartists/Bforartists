"""Deliberately odd method for the bench review (issue #7356): every point 100 % on the FIRST bone of its body part: elbows, knees and knuckles never bend"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    home, names = PT_label(co, edges, bones, kind)
    parts = [A.PT.part_of(b["name"], kind) for b in bones]
    W = np.zeros((len(co), len(bones)))
    W[np.arange(len(co)), [parts.index(names[h]) for h in home]] = 1
    A.write(ob, arm, bones, W)
    return A.done(t)


PT_label = A.PT.label
