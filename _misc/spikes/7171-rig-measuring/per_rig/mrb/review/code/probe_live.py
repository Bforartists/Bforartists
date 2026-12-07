"""Reviewer live probes on MrBHead (headless). usage: -- <section> ; sections: couple, stale, handik, endstate
Writes review/results/live_<section>.json and prints a readable log."""
import bpy, sys, os, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from mathutils import Quaternion, Vector, Matrix
import rigload, measure_frozen as MF

SEC = rigload.args()[0]
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/mrb/review/results/live_%s.json" % SEC
EXTRA = json.load(open("D:/bfa_spikes_work/7171-measure/tmp/extra_mrb.json"))
info = rigload.open_rig("mrb"); rig = rigload.find_armature(); bpy.context.view_layer.objects.active = rig
print("rig", rig.name, info)
res = dict(info=info)

def evmats():
    bpy.context.view_layer.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {pb.name: np.array(pb.matrix) for pb in ev.pose.bones}

def rot_of(M):
    R = M[:3, :3]; return R / np.linalg.norm(R, axis=0)[None, :]

def ang(Ra, Rb):
    Rd = Ra @ Rb.T; c = (np.trace(Rd) - 1) / 2
    v = np.array([Rd[2, 1] - Rd[1, 2], Rd[0, 2] - Rd[2, 0], Rd[1, 0] - Rd[0, 1]]) / 2
    a = math.atan2(np.linalg.norm(v), c); return a, (v / max(np.linalg.norm(v), 1e-15)) * a

def rel(Ms, b):
    p = rig.data.bones[b].parent
    if p is None: return rot_of(Ms[b])
    return rot_of(Ms[p.name]).T @ rot_of(Ms[b])

def set_rot(pb, axis, a):
    s = MF.Measurer._save(None, pb)
    pb.rotation_quaternion = Quaternion(pb.rotation_quaternion) @ Quaternion(MF._rot_axis(axis), a)
    return s

def restore(pb, s): MF.Measurer._restore(None, pb, s)

if SEC == "couple":
    import truth as TR
    truth, body = TR.load("mrb")
    M0 = evmats()
    joints = []
    for j in TR.JOINTS:
        t = truth[j]; b = t["bone"]; c = t["ctrl"]
        pb = rig.pose.bones[c] if c else None
        row = dict(joint=j, bone=b, ctrl=c, parent=rig.data.bones[b].parent.name if rig.data.bones[b].parent else None)
        if pb:
            bb = pb.bone
            row.update(hide=bb.hide, colls=[(cl.name, cl.is_visible) for cl in bb.collections], shape=pb.custom_shape is not None, lock_rot=list(pb.lock_rotation), rmode=pb.rotation_mode)
            tests = []
            for ax in range(3):
                if pb.lock_rotation[ax]: continue
                for a in (0.05, 0.3, 0.8):
                    s = set_rot(pb, ax, a); M = evmats(); restore(pb, s)
                    wa, wv = ang(rot_of(M[b]), rot_of(M0[b])); ra, rv = ang(rel(M, b), rel(M0, b))
                    dh = np.linalg.norm(M[b][:3, 3] - M0[b][:3, 3]); piv = dh / max(2 * math.sin(wa / 2), 1e-12)
                    nmov = sum(1 for n in M if ang(rot_of(M[n]), rot_of(M0[n]))[0] > 1e-4 or np.linalg.norm(M[n][:3, 3] - M0[n][:3, 3]) > 1e-5)
                    tests.append(dict(axis=ax, amp=a, world_gain=wa / a, rel_gain=ra / a, pivot_mm=1000 * piv if wa > 1e-6 else None, n_pose_bones_moved=nmov))
            evmats()
            row["tests"] = tests
        joints.append(row)
        if pb:
            g = [(x["axis"], x["amp"], round(x["world_gain"], 3), round(x["rel_gain"], 3), None if x["pivot_mm"] is None else round(x["pivot_mm"], 1)) for x in row["tests"]]
            print("JOINT %-8s bone %-12s ctrl %-12s hide=%s colls=%s shape=%s lock=%s" % (j, b, c, row["hide"], row["colls"], row["shape"], row["lock_rot"]))
            print("     (axis, amp, world gain, rel gain, pivot mm):", g)
        else: print("JOINT %-8s bone %-12s ctrl None" % (j, b))
    res["joints"] = joints
    # coupling matrix
    bones = ["lowerSpine", "upperSpine", "lowerNeck", "upperNeck", "head"]
    cm = []
    for c in ("lowerSpine", "lowerNeck", "head", "root", "bodyRoot", "characterRoot"):
        pb = rig.pose.bones[c]
        for ax in range(3):
            if pb.lock_rotation[ax]: continue
            for a in (0.05, 0.3, 0.8):
                s = set_rot(pb, ax, a); M = evmats(); restore(pb, s)
                row = dict(ctrl=c, axis=ax, amp=a, world={b: ang(rot_of(M[b]), rot_of(M0[b]))[0] / a for b in bones}, rel={b: ang(rel(M, b), rel(M0, b))[0] / a for b in bones})
                cm.append(row)
                print("CPL %-13s ax%d amp %.2f  world %s  rel %s" % (c, ax, a, {k: round(v, 3) for k, v in row["world"].items()}, {k: round(v, 3) for k, v in row["rel"].items()}))
    evmats(); res["coupling"] = cm
    # combined rotations: is the tie exact (same local rotation) and is the head a fixed gain?
    comb = []
    ls = rig.pose.bones["lowerSpine"]; s = ls.rotation_quaternion.copy()
    ls.rotation_quaternion = Quaternion((1, 0, 0), 0.4) @ Quaternion((0, 0, 1), 0.3) @ Quaternion((0, 1, 0), 0.2); M = evmats(); ls.rotation_quaternion = s
    ra1, rv1 = ang(rel(M, "lowerSpine"), rel(M0, "lowerSpine")); ra2, rv2 = ang(rel(M, "upperSpine"), rel(M0, "upperSpine"))
    # local rotation of each bone relative to its rest-in-parent: compare as quaternions in their own bone frames
    def local_q(Ms, Mr, b):
        Rb = rel(Ms, b); Rr = rel(Mr, b); return Rr.T @ Rb     # rotation in the bone's own frame
    q1 = local_q(M, M0, "lowerSpine"); q2 = local_q(M, M0, "upperSpine")
    d_local = ang(q1, q2)[0]
    comb.append(dict(test="lowerSpine X.4 Z.3 Y.2", lowerSpine_rel_angle=ra1, upperSpine_rel_angle=ra2, local_rotation_difference_rad=d_local,
                     world_axis_angle_between_rel_rotations_deg=math.degrees(math.acos(max(-1, min(1, float(np.dot(rv1, rv2) / (np.linalg.norm(rv1) * np.linalg.norm(rv2)))))))))
    print("COMB spine", comb[-1])
    hd = rig.pose.bones["head"]; ln = rig.pose.bones["lowerNeck"]; sh = hd.rotation_quaternion.copy(); sn = ln.rotation_quaternion.copy()
    for (ha, hax, na, nax) in ((0.8, 0, 0.0, 0), (1.5, 0, 0.0, 0), (0.5, 0, 0.4, 2), (0.6, 2, 0.5, 0)):
        qh = Quaternion(MF._rot_axis(hax), ha); qn = Quaternion(MF._rot_axis(nax), na)
        hd.rotation_quaternion = sh @ qh; ln.rotation_quaternion = sn @ qn; M = evmats(); hd.rotation_quaternion = sh; ln.rotation_quaternion = sn
        qloc = local_q(M, M0, "head")
        # prediction of Copy Rotation local/replace/influence 0.5: slerp(own, target-local, 0.5); target = upperNeck local = lowerNeck local (copied)
        pred = qh.slerp(qn, 0.5).to_matrix()
        pred_lin = (Quaternion(MF._rot_axis(hax), ha / 2)).to_matrix()
        err = ang(qloc, np.array(pred))[0]; err_gain = ang(qloc, np.array(pred_lin))[0]
        comb.append(dict(test="head ax%d %.2f + lowerNeck ax%d %.2f" % (hax, ha, nax, na), head_local_angle=ang(qloc, np.eye(3))[0], err_vs_slerp_half=err, err_vs_head_gain_half_only=err_gain))
        print("COMB head", comb[-1])
    evmats(); res["combined"] = comb

elif SEC in ("stale", "endstate", "handik"):
    m = MF.Measurer(rig); m.setup(EXTRA); cands, cst = m.candidates(); m.hide_on()
    R0, H0 = m.baseline(); height, _, _ = m.height(H0); names = m.deform_names
    m.eps_r = max(2e-5, 20 * m.noise_rot); m.eps_t = max(1e-6 * height, 20 * m.noise_pos)
    loc_step = 0.01 * height / m.Wscale
    CONS = [(b, "Copy Rotation") for b in ("L_thigh", "L_shin", "L_foot", "L_toe", "R_thigh", "R_shin", "R_foot", "R_toe", "L_arm", "L_forearm", "L_hand")]
    def snap(label, M=None):
        if M is None: M = m.evaluate()
        R, H = m.pose_of(M); rv = MF.rotvecs(R, R0); a = np.linalg.norm(rv, axis=1)
        ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        inf_ev = {b: ev.pose.bones[b].constraints[c].influence for b, c in CONS}
        inf_or = {b: rig.pose.bones[b].constraints[c].influence for b, c in CONS}
        sw = ev.pose.bones["L_legIK_FKSwitch"]
        loc_local = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).convert_space(pose_bone=sw, matrix=sw.matrix, from_space='POSE', to_space='LOCAL').to_translation()
        moved = {names[i]: float(a[i]) for i in np.where(a > 2e-5)[0]}
        d = dict(label=label, max_dev=float(a.max()), moved=moved, infl_eval={k: v for k, v in inf_ev.items() if abs(v) > 1e-7}, infl_orig={k: v for k, v in inf_or.items() if abs(v) > 1e-7},
                 L_switch_loc_input=list(rig.pose.bones["L_legIK_FKSwitch"].location), L_switch_local_eval=list(loc_local))
        print("SNAP %-58s maxdev %.2e moved %s infl_eval %s infl_orig %s sw_local_eval %s" % (label, d["max_dev"], {k: round(v, 6) for k, v in moved.items()}, {k: round(v, 6) for k, v in d["infl_eval"].items()}, {k: round(v, 6) for k, v in d["infl_orig"].items()}, [round(x, 6) for x in loc_local]))
        return d
    def nudge_snap(ctrl, kind, ax, step, sign, label):
        p = m.pb[ctrl]; s = m._save(p); m._apply(p, kind, ax, sign * step); M = m.evaluate(); d = snap(label + " [during]", M); m._restore(p, s); return d
    if SEC == "stale":
        seqs = {}
        L = []; L.append(snap("S1 baseline"))
        L.append(nudge_snap("L_legIK_FKSwitch", "loc", 0, loc_step, +1, "S1 switch +step (clamped by limit)"))
        L.append(snap("S1 eval after restore #1 (restore tagged by RNA)"))
        L.append(snap("S1 eval again, nothing tagged"))
        L.append(nudge_snap("L_legIK_FKSwitch", "loc", 0, loc_step, -1, "S1 switch -step"))
        L.append(snap("S1 eval after restore #1"))
        L.append(snap("S1 eval again, nothing tagged"))
        rig.update_tag(); L.append(snap("S1 after update_tag #1"))
        rig.update_tag(); L.append(snap("S1 after update_tag #2"))
        seqs["S1"] = L
        # S2: the frozen order: switch(+), switch(-), then R_thigh X, R_thigh Y
        for name, after in (("S2 frozen order", None), ("S3 update_tag after restore (fixtag)", "tag"), ("S4 settle: tag+eval twice after restore", "settle"), ("S6 unrelated bone between", "other")):
            rig.update_tag(); m.evaluate(); rig.update_tag(); m.evaluate()
            L = [snap(name + " start")]
            for sg in (+1, -1):
                L.append(nudge_snap("L_legIK_FKSwitch", "loc", 0, loc_step, sg, name + " switch %+d" % sg))
                if after == "tag": rig.update_tag()
                if after == "settle": rig.update_tag(); m.evaluate(); rig.update_tag(); m.evaluate()
            if after == "other": L.append(nudge_snap("breath", "loc", 2, loc_step, +1, name + " breath loc Z (no bone of the legs)"))
            L.append(nudge_snap("R_thigh", "rot", 0, 0.05, +1, name + " R_thigh rot X"))
            L.append(nudge_snap("R_thigh", "rot", 1, 0.05, +1, name + " R_thigh rot Y"))
            seqs[name] = L
        rig.update_tag(); m.evaluate(); rig.update_tag(); m.evaluate()
        seqs["S5 R_thigh alone"] = [nudge_snap("R_thigh", "rot", 0, 0.05, +1, "S5 R_thigh rot X alone")]
        # S7: arm switch and the arm (stale arm offset reported 7e-4)
        rig.update_tag(); m.evaluate(); rig.update_tag(); m.evaluate()
        L = [nudge_snap("L_armIK_FKSwitch", "loc", 2, loc_step, +1, "S7 arm switch +step"), snap("S7 eval after restore #1"), snap("S7 eval again"), nudge_snap("hips", "rot", 0, 0.05, +1, "S7 next nudge: hips rot X"), nudge_snap("hips", "rot", 1, 0.05, +1, "S7 next: hips rot Y")]
        seqs["S7 arm"] = L
        res["seqs"] = seqs
    elif SEC == "handik":
        # put the arms in IK (switch at the far end), then nudge L_handIK in both directions on all axes and run the frozen IK test
        sw = rig.pose.bones["L_armIK_FKSwitch"]; s = tuple(sw.location); sw.location = (s[0], s[1], 0.1); rig.update_tag(); m.evaluate(); rig.update_tag()
        R1, H1 = m.pose_of(m.evaluate())
        out = []
        dpar = m.dparent
        for ax in range(3):
            for sg in (+1, -1):
                rv, dp = m.nudge("L_handIK", "loc", ax, R1, H1, loc_step, sg); rig.update_tag(); m.evaluate(); rig.update_tag(); m.evaluate()
                rv = rv.astype(float); dp = dp.astype(float); a = np.linalg.norm(rv, axis=1); disp = np.linalg.norm(dp, axis=1); ratio = disp / (loc_step * m.Wscale)
                e = names.index("L_hand"); chain = []; p = dpar[e]
                while p >= 0 and a[p] > m.eps_r * 5 and len(chain) < 6: chain.append(p); p = dpar[p]
                row = dict(axis=ax, sign=sg, hand_ratio=float(ratio[e]), chain=[names[c] for c in chain])
                if len(chain) >= 2:
                    v = rv[chain]; pa = np.linalg.svd(v, full_matrices=False)[2][0]; proj = v @ pa; big = np.abs(proj) > 0.2 * np.abs(proj).max()
                    row.update(proj=proj.tolist(), opposite=bool(proj[big].max() > 0 > proj[big].min()), root_ratio=float(ratio[chain[-1]]))
                    row["frozen_ik_end"] = bool(row["hand_ratio"] >= 0.5 and row["root_ratio"] < 0.2 and row["opposite"])
                    # relative (elbow) rotation: does the elbow bend?
                    row["elbow_rel_rot"] = float(np.linalg.norm(rv[chain[0]] - rv[chain[1]]))
                out.append(row); print("HANDIK", row)
        sw.location = s; rig.update_tag(); m.evaluate()
        res["handik"] = out
    elif SEC == "endstate":
        def full():
            bpy.context.view_layer.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
            return {pb.name: np.array(pb.matrix) for pb in ev.pose.bones}, {(pb.name, c.name): c.influence for pb in ev.pose.bones for c in pb.constraints}, {(pb.name, c.name): c.influence for pb in rig.pose.bones for c in pb.constraints}
        m.hide_off()
        A0, I0e, I0o = full()
        meta, arrays = MF.collect(rig, extra_bones=EXTRA)
        A1, I1e, I1o = full()
        rig.update_tag(); A2, I2e, I2o = full()
        def mdiff(A, B): return max(float(np.abs(A[k] - B[k]).max()) for k in A)
        def idiff(A, B): return max(abs(A[k] - B[k]) for k in A)
        r = dict(unchanged_flag=meta["unchanged"], hash_parts_changed=meta["hash_parts_changed"], evals=meta["cost"]["evaluations"],
                 pose_before_vs_after_collect=mdiff(A0, A1), pose_after_vs_after_update_tag=mdiff(A1, A2), infl_eval_before_vs_after=idiff(I0e, I1e), infl_orig_before_vs_after=idiff(I0o, I1o),
                 last_response=meta["responses"][-1]["ctrl"] if meta["responses"] else None)
        same = float(np.abs(arrays["rot"] - np.load("D:/bfa_spikes_work/7171-measure/results/heldF_mrb_resp.npz")["rot"]).max())
        r["max_rot_diff_vs_saved_heldF"] = same
        print("ENDSTATE", r); res["endstate"] = r
    m.hide_off()

json.dump(res, open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
print("WROTE", OUT)
