# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers of the headless tests of round 3 (#7178): the module path, subjects, references, views, result files."""
import sys, os, json, math, time, statistics
sys.dont_write_bytecode = True      # Blender ignores PYTHONDONTWRITEBYTECODE: keep caches out of the add-on folder
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, W)
import bpy
from mathutils import Vector, Matrix
import headless_views as HV

SUBJECTS = {
    "light": dict(blend="mesh__biped_light.blend", obj="BIPED Light", ref="ref_light.json"),
    "heavy": dict(blend="mesh__biped_heavy.blend", obj="BIPED Heavy", ref="ref_heavy.json"),
    "female": dict(blend="mesh__body_female_stylized.blend", obj="GEO-body_female_stylized", ref="ref_body_female_stylized.json"),
    "male": dict(blend="mesh__body_male_stylized.blend", obj="GEO-body_male_stylized", ref="ref_body_male_stylized.json"),
}


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def write_json(name, data):
    p = os.path.join(W, "results", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))
    return p


def refs(subject, obj):
    R = json.load(open(os.path.join(W, "blend", SUBJECTS[subject]["ref"])))
    MB = obj.matrix_world
    return {s: {k: MB @ Vector(v) for k, v in R[s].items() if v} for s in "LR"}


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def tear_probe(meshes, rig, label, rot):
    """Round 4's edge-stretch measure on one or several meshes: pose the pose bones named in `rot` ({name: euler}), count the edges stretched over 2x and 4x (posed length / rest length) and the
    largest stretch; the pose is put back. Evaluated meshes (modifiers applied), numpy."""
    import numpy as np
    out = dict(pose=label, edges_over_2x=0, edges_over_4x=0, max_stretch=0.0, edges=0)
    bpy.context.view_layer.objects.active = rig
    if rig.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    rest = {}
    for m in meshes:
        ev = m.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
        n = len(me.vertices); c0 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c0)
        ne = len(me.edges); ed = np.empty(ne * 2, np.int32); me.edges.foreach_get("vertices", ed)
        ev.to_mesh_clear()
        c0 = c0.reshape(n, 3).astype(np.float64); ed = ed.reshape(ne, 2)
        rest[m.name] = (c0, ed, np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1))
    pb = rig.pose.bones
    for k, e in rot.items():
        pb[k].rotation_mode = 'XYZ'; pb[k].rotation_euler = e
    rig.update_tag(); bpy.context.view_layer.update()
    for m in meshes:
        ev = m.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
        n = len(me.vertices); c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1)
        ev.to_mesh_clear()
        c1 = c1.reshape(n, 3).astype(np.float64)
        c0, ed, l0 = rest[m.name]
        r = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1) / np.maximum(l0, 1e-9)
        out["edges_over_2x"] += int((r > 2).sum()); out["edges_over_4x"] += int((r > 4).sum()); out["max_stretch"] = max(out["max_stretch"], round(float(r.max()), 1)); out["edges"] += len(ed)
    for b in pb:
        b.rotation_euler = (0, 0, 0)
    rig.update_tag(); bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    return out


def fcurves_of(act):
    """the F-curves of an action in the layered action API of Blender 5 (every channelbag of every strip of every layer)"""
    out = []
    if act is None:
        return out
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out
