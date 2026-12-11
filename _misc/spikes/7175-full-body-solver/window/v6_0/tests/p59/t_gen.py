"""a generated key the animator edits becomes his key (and stays through the next refresh). -- <out>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p59")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h59, json, numpy as np, bpy
import tentacle_wall as TW
from h59 import G, at, mm
G.update(h59.init("tube", sys.argv[sys.argv.index("--") + 1])); C, R, E, V57 = G["C"], G["R"], G["E"], G["V57"]; TW.build(G)
fc = [fc for fc, _ in V57.all_fcurves(R.ob) if fc.data_path == 'pose.bones["t08"].rotation_quaternion' and fc.array_index == 2][0]
k = [k for k in fc.keyframe_points if k.type == 'GENERATED' and abs(k.co.x - 31) < 1e-3][0]; v0 = k.co.y; k.co.y = v0 + 0.02; fc.update()
n0 = h59.counts(); sc_ = E.scan(); print("GEN scan converted", sc_["converted"], "note", sc_.get("note"), "dirty frames", len(sc_["D"]))
r = E.refresh_now(budget_ms=30.0); fc = [fc for fc, _ in V57.all_fcurves(R.ob) if fc.data_path == 'pose.bones["t08"].rotation_quaternion' and fc.array_index == 2][0]
k = [k for k in fc.keyframe_points if abs(k.co.x - 31) < 1e-3][0]
print("GEN after refresh: key type", k.type, "value kept", round(k.co.y - v0, 4), "counts", n0, "->", h59.counts(), "adjusted msgs", [m for m in C.contact_msgs][:2])
c = E.list()[0]; pl = E.plants[c.key()]["loc"]; print("GEN tip hold max mm", round(max(mm(R.to_world(R.joint_world()[0][h59.jidx("t12.tip")]), R.to_world(pl)) for f in range(15, 41) if (at(f) or True)), 3))
