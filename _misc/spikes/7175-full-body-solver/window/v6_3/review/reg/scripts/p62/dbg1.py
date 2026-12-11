import sys, os, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/reg/scripts/rvlib"))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, V60, LAY, PW = G["C"], G["R"], G["S"], G["V60"], G["LAY"], G["PW"]
import puppet_v61_live as LIVE, puppet_v62_edit as EDIT
sc = bpy.context.scene
c0 = C.contacts.holding()[0]; mid = (c0["a"] + c0["e"]) // 2
print("CONTACT", c0["jn"], c0["a"], c0["e"], "mid", mid)
rv.leave(); rv.at(mid); PW.tool_sync(); PW.tool_sync()
print("SHOWN keys", sorted(EDIT.X["shown"])[:5], "keysnap none?", EDIT.X["keysnap"] is None)
ctrl = "t10"
rv.rot_ctrl(ctrl, (1, 0, 0), 15); rv.key_bone(ctrl, mid); R.vl.update()
print("dirty", LIVE.S["dirty"])
PW.tool_sync()
print("EDITS", EDIT.X["edits"], "active", EDIT.X["active"], "last", EDIT.X["last"])
print("breaks", LIVE.S["breaks"], "miss", LIVE.S.get("miss"))
