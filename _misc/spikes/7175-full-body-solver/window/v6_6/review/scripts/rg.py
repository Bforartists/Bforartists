"""L1 (item 1): generic-rig grab test (Mixamo, quadruped, any map): drags the limb ROOT joint (thigh / clavicle) and the next joint (upper arm / hip bone) by a skin grab at half the bone, in three directions, free and with the other limb ends pinned, and
reports whether the body gives and how smoothly. Solver level only (DragSession.step + settle, no window clock). bforartists -b --factory-startup <blend> --python rg.py -- <map> <out.json> <label> [mode=fk|keep]
Env as for the other harness: PUPPET_CODE, PUPPET_TUNING / PUPPET_PRIORITY / PUPPET_SOFT_LIMITS / PUPPET_L1_ROOT."""
import sys, os, json, math
CODE = os.environ["PUPPET_CODE"].replace("\\", "/")
for p_ in (CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; MAP, OUT, LAB = A[0], A[1], A[2]; MODE = (A[3].split("=", 1)[1] if len(A) > 3 else "fk")
import puppet as pp, puppet_v57 as V57
import solve_puppet as SPm
K1N = [0]
try:
    import solve_priority as K1P; _l0 = K1P.level_solve
    def _l(*a, **k): K1N[0] += 1; return _l0(*a, **k)
    K1P.level_solve = _l
except ImportError: K1P = None
R = pp.Rig(MAP, os.environ.get("TEMP", ".")); S = R.S; SOLV = R.make_solver("puppet"); MM = R.K * 1e-3
def reset(): R.clear_animation(); R.reset_pose(MODE); R.vl.update()
limbs = SOLV.limb_chains; res = []
FWD = np.asarray(R.fwd, float); UP = np.asarray(R.up, float); LAT = np.cross(UP, FWD); LAT = LAT / np.linalg.norm(LAT)
def unit(v): return np.asarray(v, float) / np.linalg.norm(v)
def run(label, dj, frac, d, arc, line, pin_ends):
    reset(); P0 = R.joint_world()[0].copy(); mc = V57.main_child(S, dj); a = P0[dj] + frac * (P0[mc] - P0[dj])
    r = a - P0[dj]; rn = np.linalg.norm(r); ax = np.cross(r, d); ax = ax / np.linalg.norm(ax); pts = []; th_end = math.radians(arc); n = max(1, int(rn / MM * th_end / 10.0))
    rot = lambda v, th: v * math.cos(th) + np.cross(ax, v) * math.sin(th) + ax * (ax @ v) * (1 - math.cos(th))
    for k in range(1, n + 1): pts.append(P0[dj] + rot(r, th_end * k / n))
    tang = np.cross(ax, rot(r, th_end)); tang = tang / np.linalg.norm(tang)
    for k in range(1, int(line / 10.0) + 1): pts.append(pts[-1] + tang * 10.0 * MM)
    pose = R.read_pose()[0]; goff = S.Q[dj].T @ (pose.W[dj].T @ (a - pose.P[dj]))
    specs = [dict(joint=S.names[e], kind="loc") for e in pin_ends]
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=specs, locks=[], authored=False, grab=goff)
    K1N[0] = 0; Pm = [P0.copy()]; G = [a.copy()]; sl = []
    for q in pts:
        sess.step(R.to_world(q)); k = 0
        while getattr(sess, "pending", False) and k < 6: sess.settle(); k += 1
        Pm.append(np.asarray(sess.pose.P, float).copy()); G.append(sess.pose.P[dj] + sess.pose.W[dj] @ (S.Q[dj] @ goff))
        sl.append(max([float(np.linalg.norm(sess.pose.P[p[0]] - p[1]) / MM) for p in sess.pins], default=0.0))
    try: sess.release(max_ms=250.0)
    except Exception: pass
    Pm = np.array(Pm) / MM; G = np.array(G) / MM; T = np.array([a] + pts) / MM
    miss = np.linalg.norm(G - T, axis=1); lim = set(int(x) for x in range(S.N) if x == dj or S.anc[x, dj]); pinned = set(pin_ends) | {int(x) for e in pin_ends for x in range(S.N) if S.anc[x, e]}
    free = [j for j in range(S.N) if j not in lim and j not in pinned and j != 0]
    st = np.linalg.norm(Pm[1:] - Pm[:-1], axis=2); stf = st[:, free].max(1) if free else np.zeros(len(st))
    disp = np.linalg.norm(Pm[:, free] - Pm[0:1, free], axis=2).max(1) if free else np.zeros(len(Pm))
    lx = 0.0
    rv = np.asarray(sess.pose.rv, float)
    for j in S.dof_joints:
        if S.is_hinge[j]: a_ = float(rv[j] @ S.hinge_axis_loc[j]); e = max(0.0, a_ - S.hhi[j], S.hlo[j] - a_)
        else: e = float(np.max(np.maximum(rv[j] - S.hi[j], S.lo[j] - rv[j]).clip(0.0)))
        lx = max(lx, math.degrees(e))
    out = dict(label=label, steps=len(pts), k1_calls=K1N[0], miss_end=float(miss[-1]), miss_max=float(miss.max()), body_disp_end=float(disp[-1]), body_step_max=float(stf.max()), body_step_over50=int((stf > 50).sum()), slip_max=float(max(sl, default=0.0)), limx_deg=lx, body_disp_20_after_miss=None)
    L = next((i for i, m in enumerate(miss) if m > 3.0), None)
    if L is not None: out["limit_step"] = L; out["body_disp_L20"] = float(disp[min(L + 20, len(disp) - 1)]); out["body_step_after_limit_max"] = float(stf[L:].max())
    return out
names = S.names
for (r_, m_, e_, L_) in limbs:
    other_ends = [e2 for (r2, m2, e2, L2) in limbs if r2 != r_]
    mc_ = V57.main_child(S, r_); pos = R.joint_world()[0][r_]; bodyc = R.joint_world()[0][0]
    out_dir = unit((pos - bodyc) - ((pos - bodyc) @ UP) * UP) if np.linalg.norm((pos - bodyc) - ((pos - bodyc) @ UP) * UP) > 1e-9 else LAT
    for nm, dj in (("root", r_), ("mid", m_)):
        for dn, dd in (("out", out_dir), ("fwd", FWD), ("up", UP)):
            bone = R.joint_world()[0][V57.main_child(S, dj)] - R.joint_world()[0][dj]
            d_ = dd - (dd @ unit(bone)) * unit(bone)
            if np.linalg.norm(d_) < 0.2: continue
            for pn, pins in (("free", []), ("pinned", other_ends)):
                try: res.append(dict(limb=names[r_], dragged=nm + ":" + names[dj], dir=dn, pins=pn, **run("%s %s %s %s" % (names[r_], nm, dn, pn), dj, 0.5, unit(d_), 150, 400, pins)))
                except Exception as ex:
                    import traceback; traceback.print_exc(); res.append(dict(limb=names[r_], dragged=nm + ":" + names[dj], dir=dn, pins=pn, error=repr(ex)))
json.dump(dict(label=LAB, map=MAP, env={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")}, results=res), open(OUT, "w"), indent=1)
print("RG DONE", len(res))
