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
