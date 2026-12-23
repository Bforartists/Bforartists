# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers of the flat rigs study (headless)."""
import sys, os, json, math, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, W)
import bpy
from mathutils import Vector
import headless_views as HV

PARTS = os.path.join(W, "bfa_rigging", "parts.blend")
ARM_JOINTS = ["shoulder", "elbow", "wrist", "hand_tip"]
LEG_JOINTS = ["hip", "knee", "ankle", "toe_tip"]
# where the artist would let go: fraction along a segment of the ground truth
DROPS = dict(arm=[("upper arm", "shoulder", "elbow", 0.5), ("forearm", "elbow", "wrist", 0.5), ("hand", "wrist", "hand_tip", 0.5)],
             leg=[("thigh", "hip", "knee", 0.5), ("shin", "knee", "ankle", 0.5)])


def truth_of(name):
    return json.load(open(os.path.join(W, "blend", name + ".json")))


def open_file(name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", name + ".blend"))


def definition(part):
    from bfa_rigging import drop
    drop._defs.clear()
    return drop.read_definition_from_file(PARTS, part)


def point_between(truth, limb, a, b, f):
    A, B = Vector(truth["joints"][limb][a]), Vector(truth["joints"][limb][b])
    return A.lerp(B, f)


def front_ray(p):
    """a front orthographic ray (looking along +Y) through the point p"""
    return Vector((p.x, p.y - 20.0, p.z)), Vector((0, 1, 0))


def joint_errors(joints, truth, limb):
    """in-plane (x, z) distance of each placed joint from the ground truth, mm, and share of the limb length; the depth (y) is reported apart"""
    T = truth["joints"][limb]
    names = list(T.keys())
    L = sum((Vector(T[b]) - Vector(T[a])).length for a, b in zip(names, names[1:]))
    out = {}
    for n in names:
        if n not in joints:
            continue
        d = Vector(joints[n]) - Vector(T[n])
        e = math.hypot(d.x, d.z) * 1000
        out[n] = dict(mm=round(e, 1), pct=round(e / (L * 10), 1), depth_mm=round(joints[n][1] * 1000, 1))
    return out


def max_err(errs):
    return max((e["mm"] for e in errs.values()), default=None)


def save(name, data):
    p = os.path.join(W, "results", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))
    print("wrote", p)


def ensure_addon():
    import bfa_rigging
    bfa_rigging.register()
    from bfa_rigging import adjust_ui
    return bfa_rigging
