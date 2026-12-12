# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7288: shared helpers of the reviewer's headless scripts. The add-on is imported from the builder's folder (read-only), or from
review/code_patched when the environment variable CODE=patched is set. Results go to review/results."""
import sys, os, json, math, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)                       # review folder
W = os.path.dirname(R)                          # the builder's work folder (read-only)
CODE = os.environ.get("CODE", "")
sys.path.insert(0, os.path.join(R, "code_patched") if CODE == "patched" else W)
import bpy
import numpy as np
from mathutils import Vector, Matrix
import bfa_rigging
from bfa_rigging import drop, ops, limb, tube, placement, guess, attach, adjust as A, adjust_ui, build

BLEND = os.path.join(W, "blend")
PARTS = os.path.join(os.path.dirname(bfa_rigging.__file__), "parts.blend")
print("REVIEW add-on from", os.path.dirname(bfa_rigging.__file__))


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def defn(name="Part Arm"):
    return drop.read_definition_from_file(PARTS, name)


def write(name, data):
    p = os.path.join(R, "results", name + ("_patched" if CODE == "patched" else "") + ".json")
    json.dump(data, open(p, "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))
    print("WROTE", p)
    return p


def register_all():
    drop.register(); ops.register(); adjust_ui.register()


class View:
    """an orthographic or perspective view looking along `fwd` at `focus` (ray_at takes a world point and returns the ray through it)"""
    def __init__(self, fwd, up=(0, 0, 1), focus=(0, 0, 0), dist=6.0, persp=False):
        self.fwd = Vector(fwd).normalized(); up = Vector(up)
        self.right = self.fwd.cross(up).normalized(); self.up = self.right.cross(self.fwd).normalized()
        self.focus = Vector(focus); self.eye = self.focus - self.fwd * dist; self.persp = persp

    def ray_to(self, p):
        p = Vector(p)
        if self.persp:
            return self.eye.copy(), (p - self.eye).normalized()
        o = p - self.fwd * ((p - self.eye).dot(self.fwd) + 500.0)
        return o, self.fwd.copy()


def state_at(d, variant, p, view, flip=False, allowed=None):
    dg = bpy.context.evaluated_depsgraph_get()
    o, dr = view.ray_to(p)
    return drop.make_state(dg, bpy.context.scene, d, variant, o, dr, flip=flip, allowed=allowed)


def obj_snapshot(ob):
    """everything the non-destructive rule protects, exactly (floats as repr): vertex groups (name, index, lock), every weight, modifiers (type, name, object, flags, order),
    parent, parent type and bone, parent inverse, world matrix, shape keys, mesh data name and users, vertex positions hash"""
    me = ob.data
    groups = [(g.name, g.index, g.lock_weight) for g in ob.vertex_groups]
    wts = []
    for v in me.vertices:
        wts.append(tuple((g.group, repr(g.weight)) for g in v.groups))
    mods = []
    for m in ob.modifiers:
        mods.append((m.name, m.type, getattr(getattr(m, "object", None), "name", None), m.show_viewport, m.show_render, getattr(m, "levels", None), getattr(m, "use_vertex_groups", None)))
    keys = None
    if me.shape_keys:
        keys = [(k.name, repr(k.value), k.relative_key.name) for k in me.shape_keys.key_blocks]
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
    return dict(groups=groups, weights=wts, mods=mods, parent=(ob.parent.name if ob.parent else None, ob.parent_type, ob.parent_bone),
                parent_inverse=[[repr(x) for x in r] for r in ob.matrix_parent_inverse], world=[[repr(x) for x in r] for r in ob.matrix_world],
                keys=keys, data=(me.name, me.users), co_hash=hash(co.tobytes()), vgroup_names_on_mesh=[g.name for g in ob.vertex_groups])


def diff_snap(a, b):
    out = {}
    for k in a:
        if a[k] != b[k]:
            if k == "weights":
                out[k] = sum(1 for x, y in zip(a[k], b[k]) if x != y)
            else:
                out[k] = dict(before=a[k], after=b[k]) if k not in ("co_hash",) else "changed"
    return out


def bbox_centre(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return sum(pts, Vector()) / 8.0
