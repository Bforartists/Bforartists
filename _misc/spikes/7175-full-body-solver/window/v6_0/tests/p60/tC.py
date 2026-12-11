"""v6.0 table C + item 8: re-entry, retime +6, breakdown, loose-by, pin matrix, locks. One method per process on the tentacle wall. Usage: -- <out> <method> """
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h60, json, math, time, numpy as np, bpy
import tentacle_wall as TW, puppet_v60 as V60, puppet_v60_build as B, puppet_v60_layer as LAY, puppet_v60_ik as IKM
from h60 import G, at, mm
A_ = sys.argv[sys.argv.index("--") + 1:]; OUT = A_[0]; METHOD = A_[1]; RES = dict(method=METHOD)
G.update(h60.init("tube", OUT)); C, R, S, E, V57 = G["C"], G["R"], G["S"], G["E"], G["V57"]; V60.set_force(METHOD); sc = h60.sc(); TIP = "t12.tip"; jt = h60.jidx(TIP)
TW.build(G, method=METHOD); c0 = E.read()[0]; plant0 = E.plant_of(c0)["loc"].copy(); a0, e0 = c0["a"], c0["e"]
def tipd(f, pl, sub=0.0): sc.frame_set(f, subframe=sub); R.rebind(); R.vl.update(); return mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl))
def hold(c, pl): return round(max(tipd(f, pl) for f in range(c["a"], c["e"] + 1)), 3)
RES["start"] = dict(contact=(a0, c0["b"]), hold_mm=hold(c0, plant0), counts=h60.counts())
# ---- item 8 (i): retime. select the animator's keys of frames 15..40 (all curves of the rig's action: pose keys, contact keys, influence keys) and move them +6 (a Dope Sheet transform)
def retime(lo, hi, d):
    n = 0
    for fc, _ in V57.all_fcurves(R.ob):
        for k in fc.keyframe_points:
            if lo - 1e-6 <= k.co.x <= hi + 1e-6: k.co.x += d; k.handle_left.x += d; k.handle_right.x += d; n += 1
        fc.update()
    return n
orig_after = V60.__dict__["after_action"]
V60.after_action = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("write-down from normal mode"))
n = retime(15, 40, 6); RES["retime_keys_moved"] = n
cl = E.read(); c1 = cl[0]; RES["after_retime_contact"] = (c1["a"], c1["b"], c1["e"])
RES["retime_hold_vs_old_plant_new_frames_mm_before_reentry"] = hold(c1, plant0)
# the layer is at the old frames: what is visible at the old / new frames
V60.after_action = orig_after
cons = V60.reenter(C)
RES["reentry_msgs"] = [str(x) for x in E.msgs][:2]; c2 = E.read()[0]; pl2 = E.plants.get(c2.key(), {}).get("loc"); RES["plant_moved_mm"] = round(mm(R.to_world(pl2), R.to_world(plant0)), 2) if pl2 is not None else None
RES["after_reentry_hold_mm_vs_reread_plant"] = hold(c2, pl2); RES["after_reentry_hold_by_frame"] = {f: round(tipd(f, pl2), 2) for f in range(c2["a"], c2["e"] + 1) if tipd(f, pl2) > 0.5}
# markers: the pin the tool draws at the plant of the contact vs the joint at the first frame
at(c2["a"]); C.pins = {}; C.contact_pinned = set(); V60.apply_frame(C, c2["a"]); mk = C.pins.get(TIP, {}).get("loc"); RES["marker_vs_joint_at_first_frame_mm"] = round(mm(R.to_world(mk), R.to_world(R.joint_world()[0][jt])), 4) if mk is not None else None
RES["loose_note"] = {str(k): v for k, v in E.loose.items()}
RES["enter_rebuild"] = bool(getattr(E, "last_enter_rebuild", None))
RES["after_reentry_counts"] = h60.counts()
# ---- a puppet action afterwards
h60.autokey(True); at(34); h60.drag("t07", (0.0, 0.01, 0.0)); c3 = E.read()[0]; pl3 = E.plants.get(c3.key(), {}).get("loc") if E.plants.get(c3.key()) is not None else E.plant_of(c3)["loc"]; RES["after_next_puppet_action_hold_mm"] = hold(c3, pl3)
# ---- item 8 (ii): breakdown: a key on one mid bone inside the contact with a changed rotation, normal mode
h60.autokey(False); V60.after_action = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("write-down from normal mode"))
b0 = h60.eval_series(range(c3["a"], c3["e"] + 1)); plant_now = pl3
at(28); h60.rot_ctrl("t06", (0, 1, 0), 15.0); pb = R.pb["t06"]; pb.keyframe_insert("rotation_quaternion", frame=28, group="t06", keytype='BREAKDOWN'); R.vl.update()
b1 = h60.eval_series(range(c3["a"], c3["e"] + 1)); RES["breakdown_hold_mm"] = hold(c3, plant_now); RES["breakdown_joint_change_max_mm"] = round(max(float(np.linalg.norm(b1[f] - b0[f], axis=1).max() * 1e3) for f in b0), 1)
V60.after_action = orig_after; V60.reenter(C); RES["breakdown_loose_after_reentry"] = {str(k): (round(v[0], 1), v[1]) for k, v in E.loose.items()}
# ---- decimate / clean on the animator's curves of one bone: Blender's own operator through a temp override if possible
RES["keys_per_bone_t06"] = sum(len(fc.keyframe_points) for fc, _ in V57.all_fcurves(R.ob) if 'bones["t06"]' in fc.data_path)
RES["keys_per_bone_t12_generated"] = sum(sum(1 for k in fc.keyframe_points if k.type == 'GENERATED') for fc, _ in V57.all_fcurves(R.ob) if 'bones["t12"]' in fc.data_path)
h60.dump("tC_%s.json" % METHOD, RES); print("TC DONE", METHOD)
