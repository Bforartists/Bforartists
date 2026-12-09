import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
info, rig, targets, keyed = load_standin("M")
R = rig.name
op("BUILD", object=R)
for cap in (-1, -1, 0, 0, 0, -1, -1, 0, 0):
    r = op("FILL", object=R, mode="MESH", subdiv_cap=cap, reps=1)
    print("DBG cap", cap, "total %.1f eval %.1f extract %.1f verts %s lost %s" % (r["total_ms"][0], r["evaluate_ms"][0], r["extract_ms"][0], r["verts_per_frame"], r["dbg_cap_after_eval"]))
