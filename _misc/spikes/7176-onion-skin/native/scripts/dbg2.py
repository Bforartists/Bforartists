import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
info, rig, targets, keyed = load_real(sys.argv[sys.argv.index("--")+1])
R = rig.name
op("BUILD", object=R)
for cap in (-1, 0, 0, -1, 0):
    r = op("FILL", object=R, mode="MESH", subdiv_cap=cap, reps=2)
    print("DBG cap", cap, {k: r.get(k) for k in ("dbg_cap_after_apply","dbg_cap_after_eval","private_scene_simplify","private_scene_simplify_subsurf","verts_per_frame")}, [round(x,1) for x in r["total_ms"]])
