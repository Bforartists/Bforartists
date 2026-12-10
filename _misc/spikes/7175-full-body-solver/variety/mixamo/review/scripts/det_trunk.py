"""deterministic trunk study (no clock: DragSession.move, tight solves, nothing written until the end): bow (X05), chest sideways with hips pinned (X06), head down with hips pinned (T12), chest forward (T11 3rd drag).
per case: miss, hips moved, where the bend went (spine joints vs neck+head, deg), chest tilt, worst per-step jump of an untouched joint (mm) along a 10 mm-step straight path. usage: -- <map> <label>"""
import sys, os, json, math
CODE = os.environ["PUPPET_CODE"]
for p in (CODE + "/solver", CODE): sys.path.insert(0, p)
import numpy as np, puppet as pp
mp, lab = sys.argv[sys.argv.index("--") + 1:][:2]
R = pp.Rig(mp, os.environ["TEMP"]); S = R.S; SOLV = R.make_solver("puppet"); ix = S.idx
F = np.array(R.fwd, float); U = np.array(R.up, float); RT = np.cross(F, U)
def ang(a, b, c, P): u = P[b] - P[a]; v = P[c] - P[b]; return math.degrees(math.acos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1)))
def pins(names): return [dict(joint=n, kind="both") for n in names]
feet = ["foot_L", "toe_L", "foot_R", "toe_R"]
P0 = R.joint_world()[0].copy()
cases = [("X05 bow head fwd350 down300, feet pinned", "head_end", feet, 0.35 * F - 0.30 * U),
         ("X05b deep bow head fwd500 down700, feet pinned", "head_end", feet, 0.50 * F - 0.70 * U),
         ("X06 chest sideways 150, feet+hips pinned", "spine3", feet + ["hips"], 0.15 * RT),
         ("T12 head down fwd100 down120, feet+hips pinned", "head_end", feet + ["hips"], 0.10 * F - 0.12 * U),
         ("T11c chest forward 200, feet pinned", "spine3", feet, 0.20 * F - 0.05 * U),
         ("TW twist: L shoulder back 150, feet+hips pinned", "uarm_L", feet + ["hips"], -0.15 * F)]
out = []
for name, dn, pn, off in cases:
    R.clear_animation(); R.reset_pose("fk"); R.vl.update()
    pose = R.read_pose()[0]; Pst = R.joint_world()[0].copy(); dj = ix[dn]; a = Pst[dj]; tgt = a + off
    sess = pp.DragSession(R, SOLV, "fk", pinned=[]).press(pose.copy(), dj, pin_specs=pins(pn), locks=[], authored=False)
    n = max(5, int(np.linalg.norm(off) / 0.01)); Pp = np.asarray(sess.pose.P, float).copy(); worst = (0.0, "")
    for k in range(n):
        sess.move(R.to_world(a + off * (k + 1) / n)); P = np.asarray(sess.pose.P, float)
        d = np.linalg.norm(P - Pp, axis=1); d[dj] = 0; i = int(np.argmax(d))
        if d[i] > worst[0]: worst = (float(d[i]) * 1e3, S.names[i])
        Pp = P.copy()
    P = np.asarray(sess.pose.P, float); sess.release() if hasattr(sess, "release") else None
    sp = sum(ang(*[ix[x] for x in t], P) - ang(*[ix[x] for x in t], Pst) for t in (("hips", "spine1", "spine2"), ("spine1", "spine2", "spine3"), ("spine2", "spine3", "neck")))
    nk = sum(ang(*[ix[x] for x in t], P) - ang(*[ix[x] for x in t], Pst) for t in (("spine3", "neck", "head"), ("neck", "head", "head_end")))
    def tilt(i0, i1, Q): v = Q[ix[i1]] - Q[ix[i0]]; return v / np.linalg.norm(v)
    chest = math.degrees(math.acos(np.clip(tilt("hips", "spine3", P) @ tilt("hips", "spine3", Pst), -1, 1)))
    pelvis = math.degrees(math.acos(np.clip(tilt("hips", "spine1", P) @ tilt("hips", "spine1", Pst), -1, 1)))
    row = dict(map=lab, case=name, miss_mm=round(float(np.linalg.norm(P[dj] - tgt)) * 1e3, 1), hips_moved_mm=round(float(np.linalg.norm(P[ix["hips"]] - Pst[ix["hips"]])) * 1e3, 1),
               spine_bend_deg=round(sp, 1), neck_head_bend_deg=round(nk, 1), chest_line_tilt_deg=round(chest, 1), pelvis_tilt_deg=round(pelvis, 1), worst_step_jump_mm=round(worst[0], 1), worst_joint=worst[1],
               hands_moved_mm=round(float(max(np.linalg.norm(P[ix[h]] - Pst[ix[h]]) for h in ("hand_L", "hand_R"))) * 1e3, 1))
    out.append(row); print("ROW", json.dumps(row))
json.dump(out, open(os.environ["RVW_OUT"], "w"), indent=1)
