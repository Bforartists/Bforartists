"""v5.7 review: does a surface drag respect LOCK rotation / LOCK joint of its own section and of other joints? local rotation (joint vs its parent) before / after. bforartists -b <copy> --python a_lock.py -- <code> <kind> <out> <tag>"""
import sys, os, json, math; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S, J, V57, r5 = G["C"], G["R"], G["S"], G["J"], G["V57"], G["r5"]
up = A.unit(R.up); fwd = A.unit(R.fwd); lat = np.cross(up, fwd); res = {}
def ix(k): return S.idx[J[k]]
def local(D, k): j = ix(k); p = S.parent[j]; return D[p].T @ D[j]
for sec, lock, mode, disp, pins in (("chest", "LOCK_ROT", "twist", lat * 0.12, ["foot_L", "foot_R"]), ("chest", "LOCK_ROT", "auto", lat * 0.12, ["foot_L", "foot_R"]), ("elbow_L", "LOCK_ROT", "twist", up * 0.08, ["hips"]),
                                    ("elbow_L", "LOCK_ROT", "auto", up * 0.08, ["hips"]), ("elbow_L", "LOCK_JOINT", "auto", up * 0.08, ["hips"]), ("uarm_R", "LOCK_ROT", "auto", -up * 0.12, ["hips"])):
    for how in ("surface", "joint drag of the child"):
        r5.reset("fk"); C.pins = {}; C.tracks = {}; C.mem = None
        for p in pins: C.toggle(J[p], "PIN_LOC")
        C.toggle(J[sec], lock); cam = A.Cam(yaw=28); pix, hit = A.section_pixel(cam, ix(sec), t_along=0.4)
        P0, D0 = A.rigPD(); end = cam.px(hit["hit"] + disp)[0]; ev = A.px_path(np.array(pix), end, np.random.default_rng(1), overshoot=False)
        if how == "surface": o = A.wdrag(cam, pix, ev, surface=True, mode0=mode)
        else:
            ch = V57.main_child(S, ix(sec)); xy = cam.px(P0[ch])[0]; ev = A.px_path(xy, cam.px(P0[ch] + disp)[0], np.random.default_rng(1), overshoot=False); o = A.wdrag(cam, xy, ev, surface=False)
        P1, D1 = A.rigPD()
        res["%s %s %s %s" % (sec, lock, mode, how)] = dict(plan=o.get("plan_kind"), dj=o.get("dj"), local_rot_change_deg=round(A.rot_deg(local(D0, sec), local(D1, sec)), 2), world_rot_deg=round(A.rot_deg(D0[ix(sec)], D1[ix(sec)]), 2),
                                                          parent_world_rot_deg=round(A.rot_deg(D0[S.parent[ix(sec)]], D1[S.parent[ix(sec)]]), 2), max_moved_mm=o.get("max_moved_mm"), pins=o.get("pin_moved_vs_press_mm"))
        print(TAG, sec, lock, mode, how, json.dumps(res["%s %s %s %s" % (sec, lock, mode, how)]), flush=True)
A.dumpj("a_lock_%s.json" % KIND, res)
