import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_8/tests/v57"))
import numpy as np, bpy, math, json
import v57h as H
from r5 import G
import r5
KIND = sys.argv[sys.argv.index("--") + 2]; OUT = sys.argv[sys.argv.index("--") + 3]
H.init(KIND, OUT, register=True)
C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
sc = bpy.context.scene; sc.tool_settings.use_keyframe_insert_auto = True
lat = np.cross(R.up, R.fwd)
body = CT["body"]
# key hips: frame 1 at rest, frame 24 moved 300 mm sideways and 150 mm down
sc.frame_set(1); r5.reset("fk"); 
C.restore_all(C.init_snap)
pb = R.pb[body]
for dp in ("location", "rotation_quaternion", "rotation_euler"): pb.keyframe_insert(data_path=dp, frame=1)
sc.frame_set(24); r5.move(body, lat * 0.30 - R.up * 0.15)
for dp in ("location", "rotation_quaternion", "rotation_euler"): pb.keyframe_insert(data_path=dp, frame=24)
sc.frame_set(1)
for k in ("foot_L", "foot_R"): C.toggle(J[k], "PIN_LOC")
print("tracks", {k: [(r["a"], r["b"]) for r in v] for k, v in C.tracks.items()})
print("props", [k for k in R.ob.keys() if k.startswith("puppet_pin")], V57.keys_of(R.ob, J["foot_L"]))
res = V57.bake_pins(C, 1, 24, 1); print({k: v for k, v in res.items() if k not in ("frames", "controls")}, res["controls"])
