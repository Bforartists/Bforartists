"""probe: joint names, controls, limb controls per pin joint (v5.5), map limits. bforartists -b <rig> --python probe.py -- <code> <kind> <out>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
G = r5.init(A[0], A[1], A[2]); C, R, S, J = G["C"], G["R"], G["S"], G["J"]
out = dict(code=G["CODE"], map=G["MAP"], names=list(S.names), J=J, CT=G["CT"], missingJ=[k for k in ("hips", "head", "chest", "hand_R", "tip_R", "headtop") if k not in J],
           translate=R.map.get("translate"), switches=[list(x) for x in R.switches], K=R.K, height=R.height_world)
if hasattr(C, "limb_controls"):
    out["limb_controls"] = {jn: C.limb_controls(jn) for jn in S.names}
out["viol_at_start"] = r5.viol_now()[:2]
r5.dumpj("probe_%s.json" % A[1], out)
print(json.dumps({k: v for k, v in out.items() if k != "limb_controls"}, default=str)[:3000])
print("LIMB", json.dumps({k: out.get("limb_controls", {}).get(v) for k, v in J.items()}, default=str))
bpy.ops.wm.quit_blender()
