"""V6 pictures, capture part: the evaluated mesh before / after of the picture cases, saved as npz (drawn by draw6.py). Same arguments as t_trunk6.py plus cases=W1,KN,TW"""
import sys, os
exec(open(os.path.dirname(os.path.abspath(__file__)) + "/t_trunk6.py").read().split("rows = {}")[0])
FACES = [None]
def mesh_now():
    dg = bpy.context.evaluated_depsgraph_get(); out = []; tris = []; off = 0
    for n in R.map["meshes"]:
        ob = bpy.data.objects[n].evaluated_get(dg); me = ob.data; k = len(me.vertices); a = np.empty(k * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(bpy.data.objects[n].matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
        if FACES[0] is None: me.calc_loop_triangles(); tris.append(np.array([t.vertices[:] for t in me.loop_triangles], int) + off)
        off += k
    if FACES[0] is None: FACES[0] = np.concatenate(tris)
    return np.concatenate(out)
caps = {}
CASES = OPT.get("cases", "W1,KN,TW").split(",")
def cap(name, X0, X1, P0, P1, extra=None):
    caps[name + "|X0"] = X0.astype(np.float32); caps[name + "|X1"] = X1.astype(np.float32); caps[name + "|P0"] = np.asarray(P0, np.float32); caps[name + "|P1"] = np.asarray(P1, np.float32)
    if extra is not None: caps[name + "|extra"] = np.asarray(extra, np.float32)
if "W1" in CASES:
    reset(); X0 = mesh_now(); P = R.joint_world()[0]; c0 = P[CH]; tg = smooth(c0, c0 + 0.10 * K * FWD, 30)
    sess, P0, D0, P1, D1, fr, res = run(CH, tg, hips_pin()); cap("W1", X0, mesh_now(), P0, P1, [tg[-1]])
if "KN" in CASES:
    reset(); X0 = mesh_now(); P = R.joint_world()[0]; kj = B.j("LeftLeg"); a = P[kj]; tg = smooth(a, a + (0.30 * UP + 0.20 * FWD) * K, 40)
    sess, P0, D0, P1, D1, fr, res = run(kj, tg, [dict(joint=B.n("RightFoot"), kind="both"), dict(joint=B.n("RightToeBase"), kind="loc")]); cap("KN", X0, mesh_now(), P0, P1, [tg[-1]])
if "TW" in CASES and HAS_GRAB:
    for sg in (1, -1):
        reset(); X0 = mesh_now(); pose = R.read_pose()[0]; pt = pose.P[CH] + 0.5 * (pose.P[B.j("Neck")] - pose.P[CH]) + FWD * 0.12 * K; off = R.grab_from_world(pose, CH, R.to_world(pt)); c = pose.P[CH]
        tg = smooth(pt, rz(pt, c, sg * 40), 40); sess, P0, D0, P1, D1, fr, res = run(CH, tg, hips_pin(), grab=off); cap("TW%+d" % (sg * 40), X0, mesh_now(), P0, P1, [pt, tg[-1], R.grab_world(sess.pose, CH, off) * K])
if "SH" in CASES:
    reset(); X0 = mesh_now(); P = R.joint_world()[0]; sh = B.j("RightArm"); a = P[sh]; tg = smooth(a, a - 0.12 * K * FWD, 30); sess, P0, D0, P1, D1, fr, res = run(sh, tg, hips_pin()); cap("SH", X0, mesh_now(), P0, P1, [tg[-1]])
caps["FACES"] = FACES[0]; caps["parent"] = S.parent; caps["K"] = np.array([K])
np.savez_compressed(OUT, **caps); print("DONE", OUT)
