import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/v57"))
import numpy as np, bpy, math, json
import v57h as H
from r5 import G
import r5
KIND = sys.argv[sys.argv.index("--") + 2]; OUT = sys.argv[sys.argv.index("--") + 3]
H.init(KIND, OUT)
C, R, S, J = G["C"], G["R"], G["S"], G["J"]
vd = H.view_dir()
print("joints", J)
P = r5.rigP_world()
# chest front point: chest joint to neck midpoint, in front
ch = S.idx[J["chest"]]; nk = S.idx[J["neck"]]
mid = H.section_point(ch, vd)
hit = H.pick_at(mid, vd)
print("hit chest mid", hit["joint"], S.names[hit["joint"]], hit["hit"], hit["w"][hit["joint"]])
# pin hips loc
C.toggle(J["hips"], "PIN_LOC")
Pa = r5.rigP_world(); Da = R.joint_world()[1].copy()
lat = np.cross(R.up, R.fwd)
for mode, dl in (("auto", 0.15), ("auto", 0.05), ("twist", 0.15), ("twist", 0.05), ("trackball", 0.15)):
    r5.reset("fk"); C.pins = {}; C.toggle(J["hips"], "PIN_LOC")
    Pa = r5.rigP_world(); Da = R.joint_world()[1].copy()
    delta = lat * dl
    o = H.surface_drag(mid, delta, vd, mode=mode, n=14)
    if "error" in o: print(mode, o); continue
    Pb = o["P_after"]; Db = o["D_after"]; j = o["J"]
    print(mode, dl, "J", S.names[j], "kind", o["kind"], "angle target", round(o["angles"][-1],1), "chest twist", round(H.twist_deg(j, Da, Db),1), "chest rot", round(H.rot_deg(Da[j], Db[j]),1),
          "hips moved", round(float(np.linalg.norm(Pb[0]-Pa[0])*1e3),2), "neck moved mm", round(float(np.linalg.norm(Pb[nk]-Pa[nk])*1e3),1),
          "spine twists", [round(H.twist_deg(S.idx[J[k]], Da, Db),1) for k in ("spine","spine1","chest")], "hand_R rel chest", [round(float(np.linalg.norm((Db[ch].T@(Pb[S.idx[J[h]]]-Pb[ch])) - (Da[ch].T@(Pa[S.idx[J[h]]]-Pa[ch])))*1e3),1) for h in ("hand_R","hand_L")],
          "ms", round(float(np.median(o["step_ms"])),1), round(max(o["step_ms"]),1))
