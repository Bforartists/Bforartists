import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
subject = "female"
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
drop.register(); ops.register()
body = bpy.data.objects[S["obj"]]
defn = definition()
R = refs(subject, body)
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), True)
for side in "LR":
    dg = bpy.context.evaluated_depsgraph_get()
    pt = (R[side]["shoulder"] + R[side]["elbow"]) / 2
    o, d = view.ray_at(view.project(pt))
    st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d)
    print("ST", side, st["kind"], (st.get("guess") or {}).get("kind"), (st.get("guess") or {}).get("text"), st.get("needs_adjust"), st.get("reason"), st["tube"].get("finder"), st.get("targets"), bool(st.get("attach")))
    if st["kind"] == "ok":
        rep = drop.build_from_state(bpy.context, st, defn)
        print("REP", list(rep.keys())[:20], rep.get("bind_extra"), (rep.get("bind") or {}).get("mode"))
