# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers of the review's tests. The add-on is taken from the folder in the environment variable RV_ADDON (a folder that holds bfa_rigging/), default the copy
of the study's final code in ../repro."""
import sys, os, json, math, time, traceback
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(H)
ADDON = os.environ.get("RV_ADDON") or os.path.join(R, "repro")
sys.path[:0] = [H, ADDON]
import bpy
import numpy as np
from mathutils import Vector, Matrix
import make_hard as MH
import bfa_rigging
from bfa_rigging import drop, adjust as A
FLAT = os.path.exists(os.path.join(os.path.dirname(bfa_rigging.__file__), "flat.py"))
if FLAT:
    from bfa_rigging import flat
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PARTS = os.path.join(ADDON, "bfa_rigging", "parts.blend")
NAMES = dict(arm=("upper_arm", "forearm", "hand"), leg=("thigh", "shin", "foot"))
RES = os.path.join(R, "results"); os.makedirs(RES, exist_ok=True)


def register():
    bfa_rigging.register()


def defn(part):
    drop._defs.clear()
    return drop.read_definition_from_file(PARTS, part)


def open_case(case):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(H, "blend", case + ".blend"))
    if FLAT:
        flat.clear()
    drop._caches.clear(); drop._guess_memo.clear(); drop._highlights.clear()
    T = json.load(open(os.path.join(H, "blend", case + ".json")))
    bpy.context.view_layer.update()
    return T


def ray(p, n, T):
    n = Vector(n)
    return Vector(p) + n * 20.0 * max(1.0, T["size"]), -n


def state(d, variant, o, dr, **kw):
    return drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, d, variant, o, dr, **kw)


def errors(st, T, limb):
    J = {n: Vector(p) for n, p, _s in ((st.get("tube") or {}).get("joints") or [])}
    tr = {k: Vector(v) for k, v in T["joints"][limb].items()}
    ks = list(tr)
    L = sum((tr[b] - tr[a]).length for a, b in zip(ks, ks[1:]))
    n = Vector(T["normal"])
    out = {}
    for k in ks:
        if k in J:
            d = J[k] - tr[k]
            out[k] = (d - n * d.dot(n)).length / T["size"] * 1000          # mm on a 1.7 m character
    return out, L / T["size"] * 1000


def points():
    """{piece: Nx3 world points as shown}: meshes by object, Grease Pencil by layer#stroke, at the current frame"""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.users_collection:
            ev = ob.evaluated_get(dg); me = ev.to_mesh()
            out[ob.name] = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
        elif ob.type == 'GREASEPENCIL':
            ev = ob.evaluated_get(dg)
            for l in ev.data.layers:
                M = ev.matrix_world @ l.matrix_local
                if l.parent is not None:
                    q = l.parent.evaluated_get(dg)
                    W = q.matrix_world @ q.pose.bones[l.parent_bone].matrix if l.parent_bone else q.matrix_world
                    M = W @ l.matrix_parent_inverse @ l.matrix_local
                fr = [f for f in l.frames if f.frame_number <= bpy.context.scene.frame_current]
                if fr:
                    for i, s in enumerate(max(fr, key=lambda f: f.frame_number).drawing.strokes):
                        out["%s#%d" % (l.name, i)] = np.array([tuple(M @ Vector(p.position)) for p in s.points])
    return out


def build(st, d):
    A.begin_drop(bpy.context, st, d)
    A.apply_session(bpy.context)
    rep = A.ADJ["last_report"]
    A.end_session(bpy.context)
    return rep, bpy.data.objects[rep["armature"]]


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


def dump(name, x):
    name = name.replace(".json", os.environ.get("RV_TAG", "") + ".json")
    json.dump(x, open(os.path.join(RES, name), "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))
