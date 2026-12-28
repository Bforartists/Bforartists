# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers of the sweep tests: import the add-on (ADDON env: "bfa_rigging" or "baseline_bfa_rigging"), views, drops."""
import sys, os, json, math, time, importlib
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Matrix
import headless_views as HV

ADDON = os.environ.get("ADDON", "bfa_rigging")
if ADDON == "bfa_rigging":
    sys.path.insert(0, W)
    A = importlib.import_module("bfa_rigging")
else:                                   # the baseline copy lives in a folder of another name: import it as a package of that name
    sys.path.insert(0, W)
    A = importlib.import_module(ADDON)
drop = importlib.import_module(ADDON + ".drop")
build = importlib.import_module(ADDON + ".build")
limb = importlib.import_module(ADDON + ".limb")


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def register():
    A.register()


def definition(part):
    """the shipped part asset (arm, leg, spine) read from the add-on's parts.blend"""
    path = os.path.join(W, ADDON, "parts.blend")
    with bpy.data.libraries.load(path) as (src, dst):
        names = list(src.objects)
    for n in names:
        if part in n.lower():
            d = drop.read_definition_from_file(path, n)
            return d
    raise KeyError("%s not in %s" % (part, names))


def variant_of(part):
    return {"arm": "arm", "leg": "leg", "spine": "spine"}[part]
