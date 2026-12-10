"""Repeated use. (1) 50 cycles of out-and-back real drags (hand, hips, chest, foot in turn; 100 drags) from several starts, the press pose either re-read
from the rig every press or taken from memory as the operator does (state key). (2) 200 touches on one frame (all grabs in turn), keyed or not."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST
import t_family_starts as TF

F_, U_ = R.fwd, R.up
ROLES = [(J["hand_L"], (0.06 * F_ + 0.02 * U_) * H), (J["hips"], (-0.04 * U_ + 0.01 * F_) * H), (J["spine3"], (0.05 * F_) * H), (J["foot_L"], (0.04 * U_ + 0.03 * F_) * H)]


class Op:
    """press pose as the operator gets it"""
    def __init__(self, memory): self.memory = memory; self.mem = None; self.used = 0
    def pose(self, controls):
        if self.memory and self.mem is not None:
            key = R.state_key(controls)
            if self.mem[1].shape == key.shape and np.abs(self.mem[1] - key).max() < 1e-9: self.used += 1; return self.mem[0].copy()
        return R.read_pose()[0]
    def done(self, sess): self.mem = (sess.pose.copy(), sess.key_end)


def setup(name):
    R.clear_animation(); zero(); sc.frame_set(1)
    if name in ST.STATIC: ST.STATIC[name]()
    else: TF.FAM[name]()
    R.vl.update()


def cycles(name, memory, n=50):
    setup(name); P0, D0 = joints(); M0 = mesh(); op = Op(memory); ctr = [it[0] for it in R.plan("keep")]
    hist = []
    for i in range(n):
        g, d = ROLES[i % 4]
        for sgn in (1, -1):
            pose = op.pose(ctr); Pr, _ = joints()
            gap_anchor = float(np.linalg.norm(Pr[J["spine2"]] - pose.P[J["spine2"]]) * 1e3)
            gap_all = float(np.linalg.norm(Pr - pose.P, axis=1).max() * 1e3)
            sess = drag(g, sgn * d, pinned=pins_for(g), pose=pose); op.done(sess)
        P1, D1 = joints()
        feet = max(float(np.linalg.norm(P1[J[j]] - P0[J[j]]) * 1e3) for j in ("foot_L", "foot_R", "toe_L", "toe_R"))
        hist.append(dict(cycle=i + 1, joints_from_start_mm=float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), hand_from_start_mm=float(np.linalg.norm(P1[J["hand_L"]] - P0[J["hand_L"]]) * 1e3),
                         hips_from_start_mm=float(np.linalg.norm(P1[J["hips"]] - P0[J["hips"]]) * 1e3), feet_from_start_mm=feet,
                         press_gap_anchor_mm=gap_anchor, press_gap_all_mm=gap_all))
    h = hist
    log("CYCLES %-30s memory %-5s used %3d | after 1 / 10 / 50 cycles: joints %.1f / %.1f / %.1f mm, hips %.1f / %.1f / %.1f, feet %.2f / %.2f / %.2f | press gap rig-puppet anchor first %.2f last %.2f max %.2f, all joints last %.2f" % (
        name, memory, op.used, h[0]["joints_from_start_mm"], h[9]["joints_from_start_mm"], h[-1]["joints_from_start_mm"], h[0]["hips_from_start_mm"], h[9]["hips_from_start_mm"], h[-1]["hips_from_start_mm"],
        h[0]["feet_from_start_mm"], h[9]["feet_from_start_mm"], h[-1]["feet_from_start_mm"], h[0]["press_gap_anchor_mm"], h[-1]["press_gap_anchor_mm"], max(x["press_gap_anchor_mm"] for x in h), h[-1]["press_gap_all_mm"]))
    return dict(start=name, memory=memory, memory_used=op.used, hist=hist)


def touches(name, memory, n=200, keyed_frame=None):
    if keyed_frame is None: setup(name)
    else: ST.apply_keyed(name); sc.frame_set(keyed_frame)
    M0 = mesh(); B0 = basis_all(); op = Op(memory); ctr = [it[0] for it in R.plan("keep")]; out = {}
    A = None
    if keyed_frame is not None:
        A = {f: (sc.frame_set(f), mesh())[1] for f in ST.FRAMES}; sc.frame_set(keyed_frame)
    for i in range(n):
        g = GRABS[i % len(GRABS)]
        pose = op.pose(ctr); sess = touch(g, key=keyed_frame is not None, pose=pose); op.done(sess)
        if i + 1 in (1, 10, 50, 100, 200):
            d = mm(M0, mesh()); wl = max(basis_rot_change_deg(B0[c], np.array(PB[c].matrix_basis))[1] for c in B0); wr = max(basis_rot_change_deg(B0[c], np.array(PB[c].matrix_basis))[0] for c in B0)
            e = dict(mesh_mm=d, channel_loc_mm=wl, channel_turn_deg=wr)
            if A is not None:
                fr = sc.frame_current; e["other_frames_mm"] = max(mm(A[f], (sc.frame_set(f), mesh())[1]) for f in ST.FRAMES); sc.frame_set(fr)
            out[i + 1] = e
    log("TOUCHES %-26s memory %-5s used %3d | " % (name + ("@%d" % keyed_frame if keyed_frame else ""), memory, op.used) + " | ".join("%d: mesh %.4f loc %.4f turn %.4f%s" % (
        k, v["mesh_mm"], v["channel_loc_mm"], v["channel_turn_deg"], (" other frames %.3f" % v["other_frames_mm"]) if "other_frames_mm" in v else "") for k, v in out.items()))
    return dict(start=name, memory=memory, keyed_frame=keyed_frame, memory_used=op.used, after=out)


args = sys.argv[sys.argv.index("--") + 1:]
part = args[0]
res = []
if part == "cycles":
    for name in ("rest_fk", "clean_ik", "L1_spinefk001_loc_turned_body", "L3_uarm_loc_fk", "S1_torso_scale_fk", "L8_A_body_and_spine", "A_fk_mixed", "W2_hipsfk200"):
        for memory in (False, True): res.append(cycles(name, memory))
elif part == "touches":
    for name in ("A_fk_mixed", "S1_torso_scale_fk", "L3_uarm_loc_fk", "W2_hipsfk200", "B_ik_mixed"):
        for memory in (False, True): res.append(touches(name, memory))
    for name, f in (("K_quat_spin", 21), ("K_euler_spin", 21), ("K_mixed_fk", 13)):
        res.append(touches(name, False, keyed_frame=f))
dump("repeat_%s_%s.json" % (part, VERD), dict(rows=res))
