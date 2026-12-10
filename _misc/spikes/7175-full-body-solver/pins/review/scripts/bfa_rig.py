"""Rig-level checks (inside Bforartists, headless). The kit's Rig and DragSession on my map; drags are written to the plain biped
(release = the kit's write + fit), then measured on the rig: target miss, pin hold, solver-vs-rig joint difference, my skinning
against the evaluated mesh, and undo by restoring the stored channel values. Claims 1, 2, 7. Writes out/rig_checks.json."""
import sys, os, time, json
sys.dont_write_bytecode = True
KIT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code")
RW = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/review/")
sys.path.insert(0, KIT); sys.path.insert(0, KIT + "/solver"); sys.path.insert(0, RW + "scripts")
import numpy as np
import bpy
import puppet as pp
from rv_map import MyRig
import rv_core as C
from rv_core import mx, UP, FWD, RIGHT, LEFT

R = MyRig(RW + "out/maps/A_lim.json", RW + "tmp")
B = C.Body("lim"); B.S = R.S; B.ix = R.S.idx
R.map["pins"]["parts"] = {k: [mx(n) for n in v] for k, v in C.PARTS.items()}
S = R.S; ix = S.idx; p = lambda n: S.P0[ix[mx(n)]]
allc = [b.name for b in R.bones]
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]


def mesh_now():
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); n = len(ev.data.vertices)
    a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
    Mo = np.array(ob.matrix_world); return a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]


def channels():
    return {c: np.concatenate([np.array(R.pb[c].location), np.array(R.pb[c].rotation_quaternion), np.array(R.pb[c].rotation_euler), np.array(R.pb[c].scale)]) for c in allc}


tip = p("RightHand.tip")
DRAGS = [  # (label, approach, dragged, target, parts, orient)
    ("C2 hips pinned; hand up200+fwd200", "D", "RightHand.tip", tip + 0.2 * UP + 0.2 * FWD, ["hips"], ["Hips"]),
    ("C2 hips pinned; hand fwd300+in150", "D", "RightHand.tip", tip + 0.3 * FWD + 0.15 * LEFT, ["hips"], ["Hips"]),
    ("C2 hips pinned; hand in400", "D", "RightHand.tip", tip + 0.4 * LEFT + 0.1 * FWD, ["hips"], ["Hips"]),
    ("C2 tester T1", "D", "RightHand.tip", tip + 0.3 * UP + 0.3 * FWD, ["hips"], ["Hips"]),
    ("C1 knee R pinned; R foot fwd200+up100", "D", "RightFoot", p("RightFoot") + 0.2 * FWD + 0.1 * UP, ["kneeR"], []),
    ("C1 wrist R pinned; R elbow up150", "D", "RightForeArm", p("RightForeArm") + 0.15 * UP, ["wristR"], []),
    ("C1 neck pinned; R hand fwd400", "D", "RightHand.tip", tip + 0.4 * FWD, ["neck"], []),
    ("C1 ankles pinned; hips down150+back80", "D", "Hips", p("Hips") - 0.15 * UP - 0.08 * FWD, ["ankleL", "ankleR"], []),
    ("C1 5 parts pinned; R foot fwd250", "D", "RightFoot", p("RightFoot") + 0.25 * FWD, ["hips", "head", "handL", "handR", "footL"], ["Hips", "Head", "LeftHand", "RightHand", "LeftFoot"]),
    ("C1 elbows+knees pinned; chest fwd100", "D", "Spine2", p("Spine2") + 0.1 * FWD, ["elbL", "elbR", "kneeL", "kneeR"], []),
    ("C1 feet + L hand pinned; R hand 1 m out of reach", "D", "RightHand.tip", tip + 0.6 * FWD + 0.8 * RIGHT, ["footL", "footR", "handL"], ["LeftFoot", "RightFoot", "LeftHand"]),
    ("HFx1 hips pinned; hand fwd300+in150", "HFx1", "RightHand.tip", tip + 0.3 * FWD + 0.15 * LEFT, ["hips"], ["Hips"]),
    ("HFx1 feet pinned; hand reach low", "HFx1", "RightHand.tip", tip + 0.35 * FWD - 0.70 * UP + 0.25 * LEFT, ["footL", "footR"], ["LeftFoot", "RightFoot"]),
    ("HFx1 nothing pinned; hand T1", "HFx1", "RightHand.tip", tip + 0.3 * UP + 0.3 * FWD, [], []),
    ("HFx1 hands+feet pinned; hips down120", "HFx1", "Hips", p("Hips") - 0.12 * UP, ["handL", "handR", "footL", "footR"], ["LeftHand", "RightHand", "LeftFoot", "RightFoot"]),
]
SEQ = [("SEQ1 nothing pinned; hand T1", "D", "RightHand.tip", lambda P: tip + 0.3 * UP + 0.3 * FWD, []),
       ("SEQ2 shoulders pinned; hand fwd", "D", "RightHand.tip", lambda P: P[ix[mx("RightArm")]] + 0.45 * FWD, ["shR", "shL"]),
       ("SEQ3 elbow pinned; hand up", "D", "RightHand.tip", lambda P: P[ix[mx("RightForeArm")]] + 0.25 * UP, ["elbR"]),
       ("SEQ4 feet pinned; hips down100", "HFx1", "Hips", lambda P: P[0] - 0.1 * UP, ["footL", "footR"])]

out = []


def do(label, appr, dname, tgt, parts, orient, from_rest):
    if from_rest: R.reset_pose(); R.clear_animation()
    snap0 = R.snapshot(allc); ch0 = channels(); P0, _ = R.joint_world(); M0 = mesh_now()
    pose = R.read_pose()[0]
    sol = C.make(B, appr, orient=orient, drag=dname)
    sess = pp.DragSession(R, sol, "fk", pinned=parts).press(pose, ix[mx(dname)])
    pin_j = [j for j, _ in sess.pins]; pin_p = np.array([q for _, q in sess.pins]) if sess.pins else np.zeros((0, 3))
    path = C.path_to(pose.P[ix[mx(dname)]], np.asarray(tgt, float), 40); ms = []; pmax = 0.0
    for k in range(40):
        t0 = time.perf_counter(); sess.move(path[k]); ms.append((time.perf_counter() - t0) * 1e3)
        if pin_j: pmax = max(pmax, float(np.linalg.norm(sess.pose.P[pin_j] - pin_p, axis=1).max()))
    fr = sess.release(); R.clear_base()
    P1, _ = R.joint_world(); M1 = mesh_now()
    dj = ix[mx(dname)]
    sk = B.skin(sess.pose)
    rec = dict(label=label, approach=appr, from_rest=from_rest, miss_rig_mm=float(np.linalg.norm(P1[dj] - tgt) * 1e3), miss_solver_mm=float(np.linalg.norm(sess.pose.P[dj] - tgt) * 1e3),
               pin_rig_end_mm=float(max([np.linalg.norm(P1[j] - P0[j]) for j in pin_j], default=0.0) * 1e3), pin_solver_max_mm=pmax * 1e3,
               rig_vs_solver_joints_mm=float(np.linalg.norm(P1 - sess.pose.P, axis=1).max() * 1e3),
               skin_vs_evaluated_mesh_mm=float(np.linalg.norm(sk - M1, axis=1).max() * 1e3) if from_rest else None,
               head_mm=float(np.linalg.norm(P1[ix[mx("HeadTop_End.tip")]] - P0[ix[mx("HeadTop_End.tip")]]) * 1e3),
               chest_mm=float(np.linalg.norm(P1[ix[mx("Spine2")]] - P0[ix[mx("Spine2")]]) * 1e3),
               handL_mm=float(np.linalg.norm(P1[ix[mx("LeftHand.tip")]] - P0[ix[mx("LeftHand.tip")]]) * 1e3),
               fit_settled=bool(fr["settled"]), ms_move=float(np.mean(ms)), ms_move_max=float(np.max(ms)))
    snap1 = R.snapshot(allc)
    R.restore(snap0)
    P2, _ = R.joint_world(); M2 = mesh_now(); ch2 = channels()
    rec.update(undo_joint_mm=float(np.linalg.norm(P2 - P0, axis=1).max() * 1e3), undo_mesh_mm=float(np.linalg.norm(M2 - M0, axis=1).max() * 1e3),
               undo_channel=float(max(np.abs(ch2[c] - ch0[c]).max() for c in allc)), channels_changed_by_drag=int(sum(np.abs(channels()[c] - ch0[c]).max() > 0 for c in allc)))
    R.restore(snap1)
    ch_after = channels(); rec["channels_changed_by_drag"] = int(sum(np.abs(ch_after[c] - ch0[c]).max() > 1e-9 for c in allc))
    out.append(rec)
    print("%-52s %-5s miss rig %7.2f solver %7.2f | pin rig %5.2f solver %5.2f | rig-solver %.4f | skin-eval %s | head %4.0f chest %4.0f handL %4.0f | undo j %.2e m %.2e ch %.2e | changed %d | %.1f ms" % (
        label, appr, rec["miss_rig_mm"], rec["miss_solver_mm"], rec["pin_rig_end_mm"], rec["pin_solver_max_mm"], rec["rig_vs_solver_joints_mm"],
        "%.4f" % rec["skin_vs_evaluated_mesh_mm"] if rec["skin_vs_evaluated_mesh_mm"] is not None else "-", rec["head_mm"], rec["chest_mm"], rec["handL_mm"],
        rec["undo_joint_mm"], rec["undo_mesh_mm"], rec["undo_channel"], rec["channels_changed_by_drag"], rec["ms_move"]), flush=True)


for d in DRAGS: do(*d, from_rest=True)
R.reset_pose(); R.clear_animation()
for label, appr, dname, tf, parts in SEQ:
    P, _ = R.joint_world()
    do(label, appr, dname, tf(P), parts, [], from_rest=False)
C.dump(RW + "out/rig_checks.json", out)
print("done", len(out))
