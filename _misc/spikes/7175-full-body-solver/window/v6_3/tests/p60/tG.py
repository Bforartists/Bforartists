"""v6.0b: hold toggle, merge, rebuild policy ALWAYS (debounced timer emulated by calling it), on the tentacle with method L"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/scenes"))
import h60, json, numpy as np, bpy
import tentacle_wall as TW, puppet_v60 as V60, puppet_v60_layer as LAY
from h60 import G, at, mm
OUT = sys.argv[sys.argv.index("--")+1]; G.update(h60.init("tube", OUT)); C, R, E, V57 = G["C"], G["R"], G["E"], G["V57"]; sc = h60.sc(); RES = {}
TW.build(G, method="LAYER"); c0 = E.read()[0]; pl0 = E.plant_of(c0)["loc"].copy(); jt = h60.jidx("t12.tip")
def hold(c, pl): 
    out = []
    for f in range(c["a"], c["e"] + 1): sc.frame_set(f); R.rebind(); R.vl.update(); out.append(mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl)))
    return round(max(out), 3)
RES["start_hold"] = hold(c0, pl0); LAY.set_hold(C, False); RES["hold_off_tip_drift_mm"] = hold(c0, pl0); LAY.set_hold(C, True); RES["hold_on_again"] = hold(c0, pl0)
# policy ALWAYS: edit in normal mode, let the timer function run (it needs two quiet ticks)
V60.set_policy(C, "ALWAYS"); h60.autokey(False)
def rot_bd():
    at(28); h60.rot_ctrl("t06", (0, 1, 0), 15.0); R.pb["t06"].keyframe_insert("rotation_quaternion", frame=28, group="t06", keytype='BREAKDOWN'); R.vl.update()
rot_bd(); RES["after_breakdown_before_tick"] = hold(c0, pl0); d0 = h60.curve_dump()
ticks = []
for i in range(6): ticks.append(V60._timer_always())
RES["tick_returns"] = ticks; RES["after_ticks_hold"] = hold(E.read()[0], pl0); RES["animator_curves_changed_by_ticks"] = h60.curve_diff(d0, h60.curve_dump())
V60.set_policy(C, "ENTER")
# merge
r = LAY.merge(C); RES["merge"] = {k: v for k, v in r.items() if k in ("merged", "keys", "dense_keys_whole", "n_frames", "iterations")}
cl = E.read(); RES["after_merge_hold"] = hold(cl[0], pl0) if cl else None; RES["layer_left"] = LAY.layer_parts(C)[0] is not None; RES["counts"] = h60.counts()
h60.dump("tG.json", RES); print("TG DONE", json.dumps(RES))
