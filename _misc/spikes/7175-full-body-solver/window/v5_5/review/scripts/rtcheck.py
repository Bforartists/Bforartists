"""Reviewer's proposed map check: WRITE-READ ROUND TRIP IN DEGREES (what check_map.py does not look at).
For each map: (A) the kit's step-4 single-control poses (0.3 rad about x, y, z of each FK joint) but compared by ROTATION of every joint (read vs written), not only by position;
(B) N random combined poses inside the map's limits (every ball joint turned about all three axes, twist included; hinges bent): written with R.fit, read back with
R.joint_world (rotation error per joint, deg) and with R.read_pose(clamp=True) (the press read the tool really uses): the clamped read pose's joint positions vs the rig's ("read clamp loss", mm).
A map passes when (A) and (B) rotation errors are <= 2 deg and the clamp loss is <= 1 mm. Joints over the limit are listed.
bforartists -b <rig> --python rtcheck.py -- <map.json> <out.json> [n=30] [seed=1] [amp=0.5]"""
import sys, os, json, math
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p_ in (CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import numpy as np
import puppet as pp
from puppet import Pose
from skel_gen import rot_angle_deg
A = sys.argv[sys.argv.index("--") + 1:]
MAP, OUT = A[0], A[1]; OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a)
N = int(OPT.get("n", 30)); SEED = int(OPT.get("seed", 1)); AMP = float(OPT.get("amp", 0.5)); MODE = OPT.get("mode", "fk")
R = pp.Rig(MAP, os.environ.get("TEMP", "."))
S = R.S; K = R.K; MM = K * 1e-3
NE = [i for i in range(S.N) if not S.is_end[i]]
TOL_DEG, TOL_MM = 2.0, 1.0
SHARE = OPT.get("share", "1") != "0"     # poses obey the map's share groups exactly (each group's rotation, in rest-aligned axes, set to the group mean), as the solver's share rule asks
GROUPS = [[S.idx[j] for j in g] for g in R.map.get("solver", {}).get("share_groups", [])]


def legal(rv):
    rv = S.clamp(rv)
    if SHARE:
        for g in GROUPS:
            mean = np.mean([S.Q[j] @ rv[j] for j in g], axis=0)
            for j in g: rv[j] = S.Q[j].T @ mean
        rv = S.clamp(rv)
    return rv


def roundtrip(pose):
    R.reset_pose(MODE); R.fit(pose, MODE)
    P, D = R.joint_world()
    ang = np.array([rot_angle_deg(D[i], pose.W[i]) if not S.is_end[i] else 0.0 for i in range(S.N)])
    dist = np.linalg.norm(P - pose.P, axis=1) / MM
    pc = R.read_pose(clamp=True)[0]; pu = R.read_pose(clamp=False)[0]
    loss = np.linalg.norm(pc.P - P, axis=1) / MM
    cl = np.array([rot_angle_deg(pc.W[i], pu.W[i]) if not S.is_end[i] else 0.0 for i in range(S.N)])
    return ang, dist, loss, cl


out = dict(map=MAP, n=N, seed=SEED, amp=AMP, tol_deg=TOL_DEG, tol_mm=TOL_MM, share=SHARE)
# (A) single control, compared by rotation
rowsA = []
for jn, e in R.map["fk"].items():
    j = S.idx[jn]
    if j not in S.dof_joints: continue
    axes = [S.hinge_axis_loc[j]] if S.is_hinge[j] else [np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])]
    for k, ax in enumerate(axes):
        rv = np.zeros((S.N, 3)); rv[j] = ax * 0.3; rv = legal(rv)
        if np.linalg.norm(rv[j]) < 1e-6: continue
        ang, dist, loss, cl = roundtrip(Pose(S, S.P0[0].copy(), rv))
        w = int(np.argmax(ang))
        rowsA.append(dict(joint=jn, axis=("hinge" if S.is_hinge[j] else "xyz"[k]), control=e["control"], rot_err_deg=round(float(ang.max()), 2), rot_worst=S.names[w], pos_err_mm=round(float(dist.max()), 3),
                          clamp_loss_mm=round(float(loss.max()), 2), clamp_worst=S.names[int(np.argmax(loss))]))
out["A_single"] = rowsA
out["A_fail"] = [r for r in rowsA if r["rot_err_deg"] > TOL_DEG or r["clamp_loss_mm"] > TOL_MM]
# (B) random combined poses
rng = np.random.default_rng(SEED); per = {S.names[i]: dict(rot=0.0, loss=0.0, clampdeg=0.0, pos=0.0) for i in NE}; rowsB = []
for t in range(N):
    rv = np.zeros((S.N, 3))
    for j in S.dof_joints:
        if S.is_hinge[j]: rv[j] = S.hinge_axis_loc[j] * rng.uniform(-1.4, 1.4)
        elif j == 0: rv[j] = rng.uniform(-0.15, 0.15, 3)
        else: rv[j] = rng.uniform(-AMP, AMP, 3)
    rv = legal(rv)
    ang, dist, loss, cl = roundtrip(Pose(S, S.P0[0].copy(), rv))
    for i in NE:
        d = per[S.names[i]]; d["rot"] = max(d["rot"], float(ang[i])); d["loss"] = max(d["loss"], float(loss[i])); d["clampdeg"] = max(d["clampdeg"], float(cl[i])); d["pos"] = max(d["pos"], float(dist[i]))
    rowsB.append(dict(pose=t, rot_err_max=round(float(ang.max()), 2), rot_worst=S.names[int(np.argmax(ang))], pos_err_max_mm=round(float(dist.max()), 3), clamp_loss_max_mm=round(float(loss.max()), 2), loss_worst=S.names[int(np.argmax(loss))]))
out["B_poses"] = rowsB
out["B_per_joint"] = {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in per.items()}
out["B_fail_joints"] = {k: v for k, v in out["B_per_joint"].items() if v["rot"] > TOL_DEG}
out["B_clamp_loss_max_mm"] = round(max(r["clamp_loss_max_mm"] for r in rowsB), 2)
out["B_rot_err_max_deg"] = round(max(r["rot_err_max"] for r in rowsB), 2)
out["B_pos_err_max_mm"] = round(max(r["pos_err_max_mm"] for r in rowsB), 3)
out["verdict"] = "FAIL" if (out["A_fail"] or out["B_fail_joints"] or out["B_clamp_loss_max_mm"] > TOL_MM) else "PASS"
R.reset_pose(MODE)
json.dump(out, open(OUT, "w"), indent=1)
print("RTCHECK", os.path.basename(MAP), out["verdict"], "A_fail", [(r["joint"], r["axis"], r["rot_err_deg"], r["rot_worst"], r["clamp_loss_mm"]) for r in out["A_fail"]][:12])
print("RTCHECK B rot max %.2f deg, clamp loss max %.2f mm, pos err max %.3f mm, failing joints %s" % (out["B_rot_err_max_deg"], out["B_clamp_loss_max_mm"], out["B_pos_err_max_mm"], {k: (v["rot"], v["loss"]) for k, v in out["B_fail_joints"].items()}))
