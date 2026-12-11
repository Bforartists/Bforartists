"""v5.7 review: data for the picture 'chest twist by skin grab': mesh before / after a chest skin drag (window clock), the chest section weights, joints, grab point, mouse end. bforartists -b <copy> --python a_pic.py -- <code> <kind> <out> <tag>"""
import sys, os, json; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S, J, V57, r5 = G["C"], G["R"], G["S"], G["J"], G["V57"], G["r5"]
up = A.unit(R.up); fwd = A.unit(R.fwd); lat = np.cross(up, fwd)
r5.reset("fk"); C.pins = {}; C.tracks = {}
for k in ("foot_L", "foot_R"): C.toggle(J[k], "PIN_LOC"); C.toggle(J[k], "PIN_ROT")
cam = A.Cam(yaw=28); jc = S.idx[J["chest"]]; pix, hit = A.section_pixel(cam, jc)
sk = C.skin; sk.refresh(force=True); it = sk.items[0]; X0 = it["world"].copy(); tri = it["tri"].copy(); w = it["Wj"][:, jc].copy(); P0 = A.rigP()
end = cam.px(hit["hit"] + lat * 0.15)[0]; ev = A.px_path(np.array(pix), end, np.random.default_rng(1))
o = A.wdrag(cam, pix, ev, surface=True)
sk.invalidate(); sk.refresh(force=True); X1 = sk.items[0]["world"].copy(); P1 = A.rigP()
par = [int(p) for p in S.parent]
json.dump(dict(kind=KIND, code=CODE, X0=X0.round(4).tolist(), X1=X1.round(4).tolist(), tri=tri.tolist(), w=w.round(3).tolist(), P0=P0.round(4).tolist(), P1=P1.round(4).tolist(), parent=par, hit=hit["hit"].round(4).tolist(),
               target=(hit["hit"] + lat * 0.15).round(4).tolist(), up=up.tolist(), fwd=fwd.tolist(), lat=lat.tolist(), plan=o.get("plan_kind"), section=o.get("section"), twist={k: round(A.twist_deg(S.idx[J[k]], o["_D0"], o["_D1"]), 1) for k in ("spine", "spine1", "chest")},
               feet_moved=o["pin_moved_vs_press_mm"], hands_vs_chest_mm=None), open(os.path.join(OUT, "a_pic_%s.json" % TAG), "w"))
print("DONE", TAG, o.get("plan_kind"))
