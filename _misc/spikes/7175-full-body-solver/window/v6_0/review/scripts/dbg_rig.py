import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, numpy as np, bpy
G = rv.init("rigify", sys.argv[sys.argv.index("--") + 1]); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
sc = rv.sc(); sc.frame_start = 1; sc.frame_end = 24
for f in (1, 24): rv.at(f); rv.key_all(f)
print("RV blend", rv.arm().animation_data.action_blend_type, "tracks", [t.name for t in rv.arm().animation_data.nla_tracks], "blocked", LAY.blocked(C), "foreign", LAY.foreign(C))
rv.autokey(True); rv.at(5); print("RV on", rv.toggle("toe_end_L")); print("RV msg", C.msg, "report", {k: v for k, v in (C.contact_report or {}).items() if k in ("scope", "methods", "ms")})
print("RV layer", rv.layer_state(), "methods", E.methods)
