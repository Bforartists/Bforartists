# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Shared helpers of the rigging kit's headless tests (#7201): checks grouped in sections, one summary line, exit code 1
on any failure, and the test body.

Environment:
    BFA_RIG_TEST_VERBOSE   1: show what the add-on prints and every check
    BFA_RIG_ADDON          the folder that holds bfa_rigging (default: the one this tests folder is part of)

Arguments after "--" name the sections to run; without them all run.
"""

import math
import os
import shutil
import sys
import tempfile
import traceback

sys.dont_write_bytecode = True          # no __pycache__ beside the sources

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.environ.get("BFA_RIG_ADDON") or os.path.dirname(os.path.dirname(HERE)))
DATA = os.path.join(HERE, "data")
VERBOSE = os.environ.get("BFA_RIG_TEST_VERBOSE") == "1"
sys.path.insert(0, ADDON)

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import bfa_rigging

if not os.path.normcase(os.path.abspath(bfa_rigging.__file__)).startswith(os.path.normcase(ADDON) + os.sep):
    raise RuntimeError("bfa_rigging was loaded from %s, not from %s" % (bfa_rigging.__file__, ADDON))

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CHECKS = []
SKIPPED = []          # what this build could not run, named in the summary line
_SECTIONS = []


def check(name, ok, **kw):
    CHECKS.append((name, bool(ok), kw))
    if VERBOSE:
        print("PASS" if ok else "FAILED", name, kw or "", flush=True)
    return bool(ok)


def section(fn):
    _SECTIONS.append(fn)
    return fn


def main(title):
    """registers the add-on, runs the sections, prints one summary line; exit code 1 when anything failed"""
    tmp = tempfile.mkdtemp(prefix="bfa_rig_test_")
    saved = None
    if not VERBOSE:          # the add-on and Blender report on stdout: kept quiet, so that a passing test says one line
        sys.stdout.flush()
        sys.stderr.flush()
        saved = os.dup(1), os.dup(2)
        sink = os.open(os.path.join(tmp, "output.txt"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
        os.dup2(sink, 1)
        os.dup2(sink, 2)
        os.close(sink)
    try:
        bfa_rigging.register()
        for fn in _SECTIONS:
            if ARGS and fn.__name__ not in ARGS:
                continue
            try:
                fn()
            except Exception as ex:
                check(fn.__name__ + " raised", False, err=repr(ex), trace=traceback.format_exc()[-900:])
    except Exception as ex:
        check("register", False, err=repr(ex))
    finally:
        if saved is not None:
            sys.stdout.flush()
            sys.stderr.flush()
            os.dup2(saved[0], 1)
            os.dup2(saved[1], 2)
    failed = [c for c in CHECKS if not c[1]]
    for name, _ok, kw in failed:
        print("FAIL", name, str(kw)[:1500] if kw else "")
    note = " (%s)" % "; ".join(SKIPPED) if SKIPPED else ""
    print("%s: %d of %d checks passed%s" % (title, len(CHECKS) - len(failed), len(CHECKS), note), flush=True)
    shutil.rmtree(tmp, ignore_errors=True)
    if failed or not CHECKS:
        sys.exit(1)


# --------------------------------------------------------------------------------------------- the test body
def open_body3d():
    """
    An empty scene with the test body standing in the world's middle -> its object. data/body3d.blend holds the mesh
    object only: a 1.8 m figure in a T pose, facing -Y.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(os.path.join(DATA, "body3d.blend")) as (src, dst):
        dst.objects = src.objects
    body = dst.objects[0]
    bpy.context.scene.collection.objects.link(body)
    body.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    return body


def box_bar(name, a, b, width, segs=1, caps=True, triangles=False, bevel=0.0, sides=4):
    """
    A straight bar from a to b, its section `width` wide with `sides` faces (four: a box arm), cut `segs` times along,
    linked into the scene as an object of its own
    """
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    r = width / 2 / math.cos(math.pi / sides)
    angles = [2 * math.pi * (k + 0.5) / sides for k in range(sides)]
    verts = [a.lerp(b, i / segs) + (u * math.cos(w) + v * math.sin(w)) * r for i in range(segs + 1) for w in angles]
    faces = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k)
             for i in range(segs) for k in range(sides)]
    if caps:
        faces += [tuple(range(sides))[::-1], tuple(range(segs * sides, (segs + 1) * sides))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if bevel or triangles:
        bm = bmesh.new()
        bm.from_mesh(me)
        if bevel:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect='EDGES', profile=0.5)
        if triangles:
            bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return o


def body_points(body):
    return np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
