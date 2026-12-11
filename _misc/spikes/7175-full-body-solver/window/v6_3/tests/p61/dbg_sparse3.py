import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
OUT = sys.argv[sys.argv.index("--") + 1]
G = scn61.open_scene("sparse_plain", OUT); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
import puppet_v61_live as LIVE
rv.autokey(False); fm = 9
def mats(f): rv.at(f); return {pb.name: np.array(pb.matrix) for pb in rv.arm().pose.bones}
def md(a, b): return max(float(np.abs(a[k] - b[k]).max()) for k in a) * 1e3
LIVE.S["on"] = False; st0 = rv.static_channels(); LIVE.S["on"] = True; LIVE.mark_dirty()
rv.at(1); S0 = {k: v.tolist() for k, v in rv.static_channels().items()}; M0 = mats(fm); rv.log("U", "lw", len(LIVE.S["lw"]), "persisted", len(LIVE.S["persisted"] or ()), "prop", list(rv.arm().get("_puppet_live", "{}"))[:0], len(rv.arm().get("_puppet_live", "")))
bpy.ops.ed.undo_push(message="before"); rv.key_bone(C.R.pb[0].name, fm); bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="key")
bpy.ops.ed.undo()
rv.log("U", "after undo: loaded", LIVE.S["loaded"], "dirty", LIVE.S["dirty"], "state", LIVE.S["state"], "prop len", len(rv.arm().get("_puppet_live", "")))
C.R.rebind(); LIVE.sync(C); rv.log("U", "after sync: loaded", LIVE.S["loaded"], "dirty", LIVE.S["dirty"], "state", LIVE.S["state"], "hold", len(LIVE.S["hold"]), "plants", len(E.plants))
M1 = mats(fm); rv.log("U", "pose diff at fm after undo", round(md(M0, M1), 3))
for f in (1, fm): rv.at(f); rv.log("U", f, "joint", np.round(rv.Pw()[rv.jidx("mixamorig:LeftFoot")], 4).tolist())
act = rv.action(); rv.log("U", "keys of hips at", sorted({round(k.co.x) for fc in rv.fcurves_of(act) if fc.data_path.startswith('pose.bones["mixamorig:Hips"]') for k in fc.keyframe_points}))

rv.at(1); S1 = {k: v.tolist() for k, v in rv.static_channels().items()}
bad = [(k, np.round(np.array(S1[k]) - np.array(S0[k]), 5).tolist()) for k in S0 if S0[k] != S1.get(k)]
rv.log("U", "static diff after undo", len(bad), bad[:2]); import json
rv.log("U", "prop keys", sorted(json.loads(rv.arm().get("_puppet_live", "{}"))), "S persisted", sorted(LIVE.S["persisted"] or ()), "static keys", len(LIVE.S["static"]))
