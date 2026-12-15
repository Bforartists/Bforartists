# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H1: the first guess of Part Edit on the reviewer's four armatures (never seen by the builder), and the validation of that guess. Headless, rv_parts.blend."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import time
from bfa_rigging import contract as C
out = {}
for name in ("rv_finger", "rv_wing", "rv_hindleg", "rv_neck"):
    rig = bpy.data.objects[name]
    t0 = time.perf_counter()
    c = C.guess_from_armature(rig)
    ms = (time.perf_counter() - t0) * 1000
    v = c["variants"][0]
    err, warn = C.validate(c, rig.data)
    out[name] = dict(kind=c["kind"], label=c["label"], name=c["name"], id=c["id"], sides=c["sides"], plug=c["plug"], finder_use=v["finder"].get("use"),
                     joints=[(j["id"], j["bone"], j["end"]) for j in v["joints"]], errors=err, warnings=warn, ms=round(ms, 3))
    print(name, json.dumps(out[name]))
write_json("h1_guess.json", out)
