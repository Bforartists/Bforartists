"""Checks on the reviewer's digitigrade leg (built from data only): rest, knee in the pole plane, paw on its control,
hock control, and the generic snap in both directions.
  bforartists -b --factory-startup dleg.blend --python dleg_probe.py -- <out.json>
"""
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr import R, knee_metrics
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1]
r = R("own2r dleg")
res = {}
DEF = ["DEF-thigh", "DEF-shin", "DEF-tarsus", "DEF-toe"]


def settle(ik=1.0):
    r.reset()
    r.pb["ik_foot"]["ik"] = ik
    r.upd()


settle()
res["rest_error_mm"] = round(max(max((r.head(n) - r.bones[n].head_local).length, (r.tail(n) - r.bones[n].tail_local).length) for n in DEF) * 1000, 4)
rows = {}
for name, off, heel_deg in (("up0.10", (0, 0, 0.10), 0), ("fwd0.15", (0, -0.15, 0.05), 0), ("side0.10", (0.10, 0, 0.05), 0),
                            ("back0.10", (0, 0.10, 0.05), 0), ("heel_up20", (0, 0, 0), 20), ("heel_down20", (0, 0, 0), -20),
                            ("up0.2_heel_up30", (0, 0, 0.2), 30)):
    settle()
    r.move("ik_foot", off)
    if heel_deg:
        r.local_rot("ik_heel", 0, heel_deg)
        r.upd()
    off_mm, ang, pa = knee_metrics(r, "DEF-thigh", "DEF-shin", "DEF-tarsus", "ik_leg_pole")
    rows[name] = {"knee_off_pole_plane_mm": None if off_mm is None else round(off_mm, 3),
                  "paw_to_control_mm": round((r.head("DEF-toe") - r.head("ik_foot")).length * 1000, 3),
                  "hock_to_target_mm": round((r.head("DEF-tarsus") - r.head("ik_hock")).length * 1000, 3),
                  "tarsus_length_ratio": round((r.tail("DEF-tarsus") - r.head("DEF-tarsus")).length / r.bones["DEF-tarsus"].length, 4)}
res["moves"] = rows
print("DLEG", json.dumps(res))
json.dump(res, open(OUT, "w"), indent=1)
