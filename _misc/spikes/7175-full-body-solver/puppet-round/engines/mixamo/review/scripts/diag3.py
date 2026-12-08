"""The kit's own combined and keyed starts (rig_tests.py executed in memory with its last line disabled; no file changed): gaps, clamps per joint,
hips drag as frozen and with the absolute IK target where the end is off target."""
import sys, os
RV = "<work>/engines/mixamo/review"
MAPF = sys.argv[sys.argv.index("--") + 1]
sys.argv = [sys.argv[0], "--", "none", MAPF, RV + "/out/diag3_res", RV + "/tmp"]
src = open(RV + "/frozen/rig_tests.py").read().replace("    TESTS[test]()", "    pass")
ns = dict(__file__=RV + "/frozen/rig_tests.py", __name__="rt_mem")
exec(compile(src, "rig_tests_in_memory", "exec"), ns)
import numpy as np, math
R = ns["R"]; S = R.S; pp = ns["pp"]; rt = ns["rt"]; SLV = ns["SLV"]; H = ns["H"]


def hw(n): M = np.array(R.ob.matrix_world); return M[:3, :3] @ np.array(R.ob.pose.bones[n].head) + M[:3, 3]


def hook_abs(sess):
    for Sd in ("Left", "Right"):
        c = "Ctrl_Foot_IK_" + Sd
        if c in R.base["M"] and np.linalg.norm(hw("mixamorig:%sFoot" % Sd) - hw("Foot_IK_target_" + Sd)) > 1e-3: del R.base["M"][c]


def hips(hook=None):
    snap = rt.snap_all(R); pose = R.read_pose()[0]; P0, _ = R.joint_world(); j = R.role("hips"); disp = -R.up * 0.05 * H
    s = pp.DragSession(R, SLV, "keep").press(pose.copy(), j)
    if hook: hook(s)
    t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, 21)[1:]: s.move(t0 + disp * k); s.write_step()
    s.release(); P1, _ = R.joint_world()
    pin = max(float(np.linalg.norm(P1[S.idx[n]] - P0[S.idx[n]]) * 1e3) for n in ("foot_L", "foot_R"))
    out = (pin, float(np.linalg.norm(P1[j] - (P0[j] + disp)) * 1e3), float(np.linalg.norm(s.pose.P[j] - (pose.P[j] + disp)) * 1e3))
    rt.restore_all(R, snap); return out


for st in ns["STARTS"]:
    if st["group"] not in ("combined", "keyed"): continue
    ns["apply_start"](st)
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]; cl = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1))
    gaps = {Sd: round(float(np.linalg.norm(hw("mixamorig:%sFoot" % Sd) - hw("Foot_IK_target_" + Sd)) * 1e3), 1) for Sd in ("Left", "Right")}
    a = hips(); b = hips(hook_abs)
    print("DIAG3 %-14s %s | leg gaps %s | clamps %s | hips frozen pin %.2f miss %.2f skel %.2f | absolute target where off: pin %.2f miss %.2f" % (
        st["name"], os.path.basename(MAPF), gaps, {S.names[i]: round(float(cl[i]), 1) for i in range(S.N) if cl[i] > 0.5}, a[0], a[1], a[2], b[0], b[1]), flush=True)
