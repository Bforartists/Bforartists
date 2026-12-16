"""RV66 reviewer: after End on frame f (P inside a contact, Auto key on), is the joint still listed as pinned on f (sidebar checkbox / [PIN loc] label)? and after a frame change and back?
bforartists -b T12.blend --python d_pinstate.py -- <out dir>"""
import sys, os, json
K = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/review/kit")
for p in (K + "/tests/p60", K + "/tests/p66"):
    if p not in sys.path: sys.path.insert(0, p)
OUT = sys.argv[sys.argv.index("--") + 1:][0]
import numpy as np, bpy, h60
h60.init("tube", OUT)
import oct as O, puppet_v61_live as LIVE
G = h60.G; G["LIVE"] = LIVE; C = G["C"]; sc = bpy.context.scene; sc.frame_end = 40
h60.autokey(True); C.pins = {}; h60.at(1); h60.key_all(1); O.drag("t09", np.array([0.0, 0.3, 0.1]), 20); O.sync()
O.op_toggle("t09", 10); O.sync(); r = {}
r["at_14_before_end"] = "t09" in C.pins
O.op_toggle("t09", 14); O.sync(); r["at_14_after_end"] = ("t09" in C.pins, C.pins.get("t09", {}).get("loc") is not None if "t09" in C.pins else None)
h60.at(15); O.sync(); h60.at(14); O.sync(); r["at_14_after_frame_change"] = "t09" in C.pins
h60.at(12); O.sync(); r["at_12_inside"] = "t09" in C.pins
print("RV66P", json.dumps(r))
