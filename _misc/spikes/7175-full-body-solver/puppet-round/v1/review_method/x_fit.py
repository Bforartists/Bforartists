"""Review X1: claims 1 (FK fit 0.00 mm, 6.9 deg), 6 (mesh), 10 (ankle limit). Headless.
args: <out json> [sizes comma] """
import os, sys, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import rv
from rv import pp, stat, rot_angle_deg
from skel import log_b

A = sys.argv[sys.argv.index("--") + 1:]
OUT = A[0]; SIZES = [float(s) for s in (A[1].split(",") if len(A) > 1 else ["0.5", "1.0"])]
TMP = os.path.join(HERE, "tmp")
R = pp.Rig(rv.MAP, TMP); S = R.S
solver = R.make_solver()
probe = pp.MeshProbe(R); R.reset_pose("ik"); probe.set_rest()
x0s = probe.x0
lbs_items = rv.lbs_setup(R)
spine1 = S.idx["spine1"]

def mesh_err(a_list, b_list, oks=None):
    d = np.concatenate([np.linalg.norm(a - b, axis=1) for a, b in zip(a_list, b_list)]) * 1e3
    return d

def lbs_vs_rig(pose):
    L = rv.lbs_coords(R, lbs_items, x0s, pose); X = probe.coords()
    d = np.concatenate([np.linalg.norm(y[ok] - x[ok], axis=1) for (y, ok), x in zip(L, X)]) * 1e3
    # by dominant joint
    dom = np.concatenate([it["dom_j"][it["dom_j"] >= 0] for it in probe.items])
    okall = np.concatenate([ok for (y, ok) in L])
    dd = np.concatenate([np.linalg.norm(y - x, axis=1) for (y, ok), x in zip(L, X)]) * 1e3
    by = {}
    for it, (y, ok), x in zip(probe.items, L, X):
        e = np.linalg.norm(y - x, axis=1) * 1e3
        for j in set(it["dom_j"][it["dom_j"] >= 0].tolist()):
            m = (it["dom_j"] == j) & ok
            if m.any(): by[S.names[j]] = max(by.get(S.names[j], 0.0), float(e[m].max()))
    top = sorted(by.items(), key=lambda kv: -kv[1])[:4]
    return dict(max=float(d.max()), p95=float(np.percentile(d, 95)), median=float(np.median(d)), worst_regions=[(k, round(v, 1)) for k, v in top])

def angle_detail(pose):
    P, D = R.joint_world(); out = []
    for i in range(S.N):
        if S.is_end[i]: continue
        Rd = pose.W[i] @ D[i].T
        ang = rot_angle_deg(D[i], pose.W[i])
        if ang < 0.5: continue
        b = R.org[i]; y0 = R.Rn @ R.R3[b][:, 1]; axis = D[i] @ y0
        tw, sw = rv.twist_swing_deg(Rd, axis)
        out.append(dict(joint=S.names[i], bone=b, angle=round(ang, 2), twist_about_bone=round(tw, 2), swing=round(sw, 2)))
    return out

def bbone_segments(pose, i):
    """world rotation delta of each B-bone segment of joint i's deform bone vs the puppet joint rotation"""
    b = R.org[i]; pb = R.pb[b]; bone = R.bones[b]
    n = bone.bbone_segments; res = []
    for k in range(n + 1):
        try:
            seg = np.array(pb.bbone_segment_matrix(k, rest=False)); segr = np.array(pb.bbone_segment_matrix(k, rest=True))
        except Exception as e:
            return str(e)
        M = np.array(pb.matrix) @ seg; Mr = np.array(bone.matrix_local) @ segr
        cm = M[:3, :3] / np.linalg.norm(M[:3, :3], axis=0); cr = Mr[:3, :3] / np.linalg.norm(Mr[:3, :3], axis=0)
        Dk = R.Rn @ (cm @ cr.T) @ R.Rn.T
        res.append(round(rot_angle_deg(Dk, pose.W[i]), 2))
    return res

def ankle_state(pose):
    out = {}
    for s in "LR":
        j = S.idx["foot_" + s]
        if j not in S.rules: continue
        Am, lo, hi, act, info = S.rules[j]
        comp = Am @ (S.Q[j] @ pose.rv[j])
        out["foot_" + s] = dict(flex_deg=round(math.degrees(comp[0]), 2), lo_deg=round(math.degrees(lo[0]), 2), hi_deg=round(math.degrees(hi[0]), 2),
                                dorsi_anatomical_deg=round(math.degrees(comp[0]) + info["rest_flex_deg"], 2))
    return out

rows = []
for name in ["reach", "crouch", "step", "twist", "knee"]:
    for size in SIZES:
        for mode in ("fk", "ik"):
            R.reset_pose(mode)
            sc = pp.scenario(R, name, size)
            pose, pins, ms, plist = pp.solve_drag(R, solver, sc, collect=True)
            # replay as the window does (variant a), with the lag per move: mesh after one update vs settled for that move
            R.reset_pose(mode); items = R.plan(mode); corr = {}
            controls = [it[0] for it in items]
            lag = []; lag_joint = []
            for k, p_ in enumerate(plist):
                R.step(p_, items, corr)
                if k % 4 == 3 or k == len(plist) - 1:
                    x1 = probe.coords(); P1, _ = R.joint_world()
                    snap = R.snapshot(controls); corr_s = {kk: (vv.copy() if hasattr(vv, "copy") else vv) for kk, vv in corr.items()}
                    R.fit(p_, mode, items=items, corr=dict(corr_s))
                    x2 = probe.coords(); P2, _ = R.joint_world()
                    lag.append(float(mesh_err(x1, x2).max())); lag_joint.append(float(np.linalg.norm(P1 - P2, axis=1).max() * 1e3))
                    R.restore(snap)
            x_rel = probe.coords()
            fit = R.fit(pose, mode, items=items, corr=corr)
            x_end = probe.coords()
            dist, ang = R.shift(pose)
            row = dict(pose=name, size=size, mode=mode,
                       joint_max_mm=float(dist.max() * 1e3), angle_max=float(max(ang[i] for i in range(S.N) if not S.is_end[i])),
                       angles=angle_detail(pose),
                       spine1_bbone_segment_angles=bbone_segments(pose, spine1) if mode == "fk" else None,
                       mesh_probe=probe.measure(pose),
                       mesh_lbs_puppet_vs_rig=lbs_vs_rig(pose),
                       snap_release_mm=float(mesh_err(x_rel, x_end).max()),
                       lag_during_drag_mesh_mm_max=float(max(lag)), lag_during_drag_joint_mm_max=float(max(lag_joint)),
                       ankle=ankle_state(pose), pin_err_mm=pp.solver_report(R, pose, pins, sc)["pin_err_mm_max"])
            rows.append(row)
            print("X1 %-6s %.2f %s joint %.2f ang %.1f | lbs max %.1f p95 %.1f %s | probe %.1f floor %.1f | snap %.2f lag %.1f | ankle %s" % (
                name, size, mode, row["joint_max_mm"], row["angle_max"], row["mesh_lbs_puppet_vs_rig"]["max"], row["mesh_lbs_puppet_vs_rig"]["p95"], row["mesh_lbs_puppet_vs_rig"]["worst_regions"][:2],
                row["mesh_probe"]["puppet_vs_rig"]["max"], row["mesh_probe"]["bone_rigid_vs_rig"]["max"], row["snap_release_mm"], row["lag_during_drag_mesh_mm_max"],
                {k: v["dorsi_anatomical_deg"] for k, v in row["ankle"].items()}), flush=True)
            if mode == "fk" and row["angles"]: print("    angles", row["angles"][:3], "spine1 segs", row["spine1_bbone_segment_angles"], flush=True)

# claim 10: crouch at size 1.0 and 1.5 with hard ankle dorsiflexion 50 (as tested), 40 and 35 (where the study's soft penalty begins)
ank = []
for dorsi in (50.0, 40.0, 35.0, 20.0):
    S.set_mode("anat_ankle", dorsi)
    slv = R.make_solver()
    for name, size in (("crouch", 1.0), ("crouch", 1.5), ("knee", 1.0), ("step", 1.0)):
        R.reset_pose("fk"); sc = pp.scenario(R, name, size)
        pose, pins, ms, _ = pp.solve_drag(R, slv, sc)
        rep = pp.solver_report(R, pose, pins, sc)
        ank.append(dict(dorsi_limit=dorsi, pose=name, size=size, ankle=ankle_state(pose), drag_miss_mm=rep["drag_miss_mm"], pin_err_mm=rep["pin_err_mm_max"], foot_rot_deg=rep["pinned_foot_rot_deg_max"], hips_P=pose.P[0].tolist()))
        print("ANKLE dorsi<=%.0f %s %.1f | ankle %s | miss %.1f mm pin %.3f mm footrot %.2f" % (dorsi, name, size, {k: v["dorsi_anatomical_deg"] for k, v in ank[-1]["ankle"].items()}, rep["drag_miss_mm"], rep["pin_err_mm_max"], rep["pinned_foot_rot_deg_max"]), flush=True)
S.set_mode("anat_ankle", pp.DEFAULTS["ankle_dorsi"])
rv.dump(OUT, dict(rows=rows, ankle=ank, info=dict(build=bpy.app.version_string)))
