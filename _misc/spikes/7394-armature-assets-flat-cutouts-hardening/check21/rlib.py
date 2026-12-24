# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers of the second check's headless tests. Add-on: RV_ADDON (folder that holds bfa_rigging), else the build round's."""
import sys, os, json, math, time, traceback
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.dirname(HERE)
W = os.path.dirname(REV)
ADDON = os.environ.get("RV_ADDON") or W
sys.path[:0] = [HERE, ADDON]
import bpy
import numpy as np
from mathutils import Vector, Matrix
import bfa_rigging
from bfa_rigging import drop, adjust as A
try:
    from bfa_rigging import flat, flat_chain as FC, flat_ui as FU, flat_attach as FA
except ImportError:
    flat = None
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PARTS = os.path.join(ADDON, "bfa_rigging", "parts.blend")
RES = os.path.join(HERE, "results" + os.environ.get("RV_TAG", ""))
os.makedirs(RES, exist_ok=True)
PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")
bfa_rigging.register()


def defn(kind):
    drop._defs.clear()
    return drop.read_definition_from_file(PARTS, PART[kind])


def fresh():
    drop._caches.clear(); drop._guess_memo.clear(); drop._highlights.clear(); drop._skin_memo.clear(); drop.LAST_BUILT.clear()
    if flat:
        flat.clear()
    bpy.context.view_layer.update()


def open_file(path):
    if A.active():
        A.end_session(bpy.context)
    bpy.ops.wm.open_mainfile(filepath=path)
    fresh()


def open_case(case):
    open_file(os.path.join(HERE, "blend", case + ".blend"))
    return json.load(open(os.path.join(HERE, "blend", case + ".json")))


def ray(p, T):
    n = Vector(T["normal"])
    return Vector(p) + n * 20.0 * max(1.0, T["size"]), -n


def state(kind, o, d, **kw):
    return drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn(kind), kind, o, d, **kw)


def llen(T, limb):
    v = [Vector(p) for p in T["joints"][limb].values()]
    return sum((b - a).length for a, b in zip(v, v[1:]))


def errors(points, T, limb):
    """{joint: share of the limb length} in the character's plane"""
    n = Vector(T["normal"])
    L = llen(T, limb)
    out = {}
    for (k, t), p in zip(T["joints"][limb].items(), points):
        d = Vector(p) - Vector(t)
        out[k] = (d - n * d.dot(n)).length / L
    return out


def points():
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH':
            ev = ob.evaluated_get(dg); me = ev.to_mesh()
            out[ob.name] = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
    return out


def parents():
    bpy.context.view_layer.update()
    return {o.name: (o.parent.name if o.parent else None, o.parent_type, o.parent_bone, tuple(tuple(r) for r in o.matrix_parent_inverse), tuple(tuple(r) for r in o.matrix_basis), o.data.name,
                     tuple(g.name for g in o.vertex_groups), tuple(m.name for m in o.modifiers), tuple(c.name for c in o.constraints), o.data.use_fake_user, len(o.data.vertices))
            for o in bpy.context.scene.objects if o.type == 'MESH'}


def far(a, b):
    return max((float(np.linalg.norm(a[n] - b[n], axis=1).max()) if len(a[n]) == len(b[n]) else 1e9) for n in a if n in b)


def build(st, kind, replace=True, T=None, limb=None):
    """the adjust mode's Build; asked joints are placed on the truth"""
    A.begin_drop(bpy.context, st, defn(kind))
    A.ADJ["replace_parents"] = replace
    m = FU.model()
    if m is not None and limb in (T or {}).get("joints", {}):
        tr = list(T["joints"][limb].values())
        for k in FU.pending():
            FC.click_joint(m, k, m["F"].q_of(tr[k]))
            FU.update_part()
    try:
        A.apply_session(bpy.context)
        rep = A.ADJ["last_report"]
    finally:
        A.end_session(bpy.context)
    return rep, bpy.data.objects[rep["armature"]]


def set_ik(rig, v):
    for pb in rig.pose.bones:
        if "ik" in pb.keys():
            pb["ik"] = float(v)
    rig.update_tag(); bpy.context.scene.frame_set(bpy.context.scene.frame_current); bpy.context.view_layer.update()


def dump(name, x):
    json.dump(x, open(os.path.join(RES, name), "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))


def say(*a):
    print("RES", *a, flush=True)
