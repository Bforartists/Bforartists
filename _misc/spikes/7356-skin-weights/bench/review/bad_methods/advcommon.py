"""Helpers for deliberately bad or odd weighting methods (review of the test bench, issue #7356). Not a real method."""
import sys, time
sys.dont_write_bytecode = True
import os
_BENCH = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _BENCH)
sys.path.insert(0, os.path.join(_BENCH, "methods"))
import numpy as np
import native_auto
from benchlib import parts as PT


def setup(mesh_obj, arm):
    ob = mesh_obj[0] if isinstance(mesh_obj, (list, tuple)) else mesh_obj
    bones = [dict(name=b.name, head=list(b.head_local), tail=list(b.tail_local), parent=b.parent.name if b.parent else None)
             for b in arm.data.bones]
    co = np.array([v.co for v in ob.data.vertices], float)
    kind = "hand" if not any("thigh" in b["name"] for b in bones) else "biped"
    edges = np.array([list(e.vertices) for e in ob.data.edges])
    return ob, bones, co, edges, kind


def write(ob, arm, bones, W):
    g = [ob.vertex_groups.get(b["name"]) or ob.vertex_groups.new(name=b["name"]) for b in bones]
    for v, i in zip(*np.nonzero(W)):
        g[i].add([int(v)], float(W[v, i]), 'REPLACE')
    if not any(m.type == 'ARMATURE' for m in ob.modifiers):
        m = ob.modifiers.new("Armature", 'ARMATURE'); m.object = arm


def read(ob, bones):
    idx = {b["name"]: i for i, b in enumerate(bones)}
    W = np.zeros((len(ob.data.vertices), len(bones)))
    for v in ob.data.vertices:
        for g in v.groups:
            n = ob.vertex_groups[g.group].name
            if n in idx: W[v.index, idx[n]] = g.weight
    return W


def bone_dist(co, bones):
    return np.stack([PT.segment_dist(co, np.array(b["head"]), np.array(b["tail"])) for b in bones], 1)


def done(t, ok=True, msg=""):
    return {"ok": ok, "seconds": time.perf_counter() - t, "message": msg}
