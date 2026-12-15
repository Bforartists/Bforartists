# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7324: shared helpers of the reviewer's headless tests. The add-on is imported from the builder's work folder (read only), or from review/code_patched
when the environment variable CODE is 'patched'. Results go to review/results."""
import sys, os, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)                         # the review folder
W = os.path.dirname(R)                            # the builder's work folder (read only)
CODE = os.environ.get("CODE", "")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(R, "code_patched") if CODE == "patched" else W)
import bpy
from mathutils import Vector, Matrix


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def write_json(name, data):
    if CODE == "patched":
        name = name.replace(".json", "_patched.json")
    p = os.path.join(R, "results", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(data, open(p, "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))
    print("WROTE", p)
    return p


def blend(name):
    return os.path.join(R, "blend", name)


def wblend(name):
    return os.path.join(W, "blend", name)
