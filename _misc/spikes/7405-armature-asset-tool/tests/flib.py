# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers of the flat rigs tests (headless). The add-on is this work folder's bfa_rigging, or the folder in RV_ADDON."""
import sys, os, json, math, time, traceback
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(H)
ADDON = os.environ.get("RV_ADDON") or W
sys.path[:0] = [H, os.path.join(W, "tools"), ADDON]
import bpy
import numpy as np
from mathutils import Vector, Matrix
import bfa_rigging
from bfa_rigging import drop, adjust as A
FLAT = os.path.exists(os.path.join(os.path.dirname(bfa_rigging.__file__), "flat.py"))
if FLAT:
    from bfa_rigging import flat
    FC = sys.modules.get("bfa_rigging.flat_chain")
    FU = sys.modules.get("bfa_rigging.flat_ui")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PARTS = os.path.join(ADDON, "bfa_rigging", "parts.blend")
RES = os.path.join(W, "results")
os.makedirs(RES, exist_ok=True)
NAMES = dict(arm=("shoulder", "elbow", "wrist", "hand_tip"), leg=("hip", "knee", "ankle", "toe_tip"))


def register():
    bfa_rigging.register()


def defn(part):
    drop._defs.clear()
    return drop.read_definition_from_file(PARTS, part)


def open_blend(path):
    bpy.ops.wm.open_mainfile(filepath=path)
    drop._caches.clear(); drop._guess_memo.clear(); drop._highlights.clear(); drop._skin_memo.clear()
    drop.LAST_BUILT.clear()
    if FLAT and hasattr(flat, "clear"):
        flat.clear()
    bpy.context.view_layer.update()


def open_case(folder, case):
    open_blend(os.path.join(W, "blend", folder, case + ".blend"))
    T = json.load(open(os.path.join(W, "blend", folder, case + ".json")))
    T.setdefault("normal", [0, -1, 0])
    T.setdefault("size", 1.0)
    return T


def ray(p, n, T):
    n = Vector(n)
    return Vector(p) + n * 20.0 * max(1.0, T["size"]), -n


def state(d, variant, o, dr, **kw):
    return drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, d, variant, o, dr, **kw)


def limb_len(T, limb):
    tr = [Vector(v) for v in T["joints"][limb].values()]
    return sum((b - a).length for a, b in zip(tr, tr[1:]))


def errors_of(points, T, limb):
    """{joint: mm on a 1.7 m character} in the plane of the character"""
    tr = {k: Vector(v) for k, v in T["joints"][limb].items()}
    n = Vector(T["normal"])
    out = {}
    for k, p in zip(tr, points):
        d = Vector(p) - tr[k]
        out[k] = (d - n * d.dot(n)).length / T["size"] * 1000
    return out


def model_points(m):
    return FU.world_joints(m)


def set_ik(rig, v):
    for pb in rig.pose.bones:
        if "ik" in pb.keys():
            pb["ik"] = float(v)
    rig.update_tag(); bpy.context.scene.frame_set(bpy.context.scene.frame_current); bpy.context.view_layer.update()


def turn(rig, name, deg, axis):
    pb = rig.pose.bones[name]
    h = rig.matrix_world @ pb.head
    M = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ Matrix.Translation(-h)
    pb.matrix = rig.matrix_world.inverted() @ M @ rig.matrix_world @ pb.matrix
    bpy.context.view_layer.update()


def points():
    """{object: Nx3 world points as shown}"""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH':
            ev = ob.evaluated_get(dg); me = ev.to_mesh()
            out[ob.name] = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
    return out


def build(st, d, parents='REPLACE', edit_rig=None):
    """the adjust mode's Build without a window"""
    A.begin_drop(bpy.context, st, d)
    A.ADJ["replace_parents"] = parents == 'REPLACE'
    A.apply_session(bpy.context)
    rep = A.ADJ["last_report"]
    A.end_session(bpy.context)
    return rep, bpy.data.objects[rep["armature"]]


def dump(name, x):
    json.dump(x, open(os.path.join(RES, name), "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))
