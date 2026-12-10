"""v5.7 test harness (on top of rv/r5.py): emulated mouse rays for the surface drag, measurements. Used by the acceptance scripts in this folder."""
import sys, os, json, math, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/rv"))
import numpy as np, bpy
import r5
from r5 import G


def init(kind, out, register=False):
    A = sys.argv[sys.argv.index("--") + 1:]
    code = A[0]; g = r5.init(code, kind, out, register=register)
    import puppet_v57 as V57
    g["V57"] = V57
    return g


def view_dir(yaw_deg=28.0, pitch_deg=6.0):
    """ray direction of the window's default view (camera in front of the character, a little to the side): from the camera to the character"""
    R = G["R"]; fwd = np.array(R.fwd, float); up = np.array(R.up, float); lat = np.cross(up, fwd)
    y = math.radians(yaw_deg); p = math.radians(pitch_deg)
    d = fwd * math.cos(y) + lat * math.sin(y); d = d * math.cos(p) + up * math.sin(p); d = d / np.linalg.norm(d)
    return -d


def ray_at(point, vdir, dist=4.0):
    """emulated mouse ray that passes through `point` (scene units)"""
    return np.asarray(point, float) - vdir * dist, np.asarray(vdir, float)


def joint_world_pos(j, rig=True):
    P = r5.rigP_world(); return P[j]


def pick_at(point, vdir):
    C = G["C"]; o, v = ray_at(point, vdir); return C.skin_ray(o, v)


def surface_drag(J_hit_point, delta, vdir, mode="auto", n=16, finish=True, cancel=False, autokey=False, ctrl_mode=None, rest_it=True, mesh=False, grab_J=None, mode_fn=None, plan_mode=None):
    """press at the skin point near `J_hit_point` (the ray through it is cast against the mesh), drag by `delta` (scene units, in the view plane) in n smooth moves. Returns dict like r5.drag + grab info"""
    C = G["C"]; R = G["R"]; S = G["S"]; V57 = G["V57"]
    hit = pick_at(J_hit_point, vdir)
    if hit is None or hit["joint"] is None: return dict(error="no hit", hit=hit)
    J = hit["joint"] if grab_J is None else grab_J
    plan = V57.plan_surface(S, r5.rigP_world(), J, hit["hit"], plan_mode or ("twist" if mode != "auto" else "auto"), grab_ok=True); jd = plan["dj"]  # V58
    P_before = r5.rigP_world(); Dbefore = G["R"].joint_world()[1].copy()
    d = C.begin_drag(jd, surf=dict(J=J, hit=hit["hit"], view=vdir, plan=plan, mode=(mode_fn(0) if mode_fn else mode)))  # V58
    off = R.to_world(d.offP[J]); P0r = np.asarray(hit["hit"], float)
    frames = [P_before]; ms = []; angs = []
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); T = P0r + delta * t + off
        t0 = time.perf_counter(); res, _ = d.surface_move(T, mode_fn(k) if mode_fn else mode); ms.append((time.perf_counter() - t0) * 1e3); angs.append(res["angle_deg"])
        frames.append(r5.rigP_world())
    if cancel: d.cancel(); r = None
    else:
        if rest_it: r5.rest(d)
        frames.append(r5.rigP_world()); r = d.finish(autokey, bpy.context.scene.frame_current) if finish else None
    C.end_drag()
    P_after = r5.rigP_world(); Dafter = G["R"].joint_world()[1].copy()
    F = np.array(frames); steps = np.linalg.norm(np.diff(F, axis=0), axis=2) * 1e3
    return dict(d=d, hit=hit, J=J, jd=jd, P_before=P_before, P_after=P_after, D_before=Dbefore, D_after=Dafter, frames=F, steps=steps, step_ms=ms, angles=angs, result=r, kind=d.surf.kind)


def pops(frames, joints, thr=15.0, ratio=3.0):
    """a pop = a joint's step in one mouse move that is more than `ratio` times the larger of the steps before and after it (at least 3 mm) and more than thr mm. Smooth fast motion (a hand swinging with a twisting chest) is not a pop"""
    st = np.linalg.norm(np.diff(frames, axis=0), axis=2) * 1e3; n = 0
    for k in range(1, st.shape[0] - 1):
        for j in joints:
            nb = max(st[k - 1, j], st[k + 1, j], 3.0)
            if st[k, j] > thr and st[k, j] > ratio * nb: n += 1
    return n


def twist_deg(J, Da, Db):
    V57 = G["V57"]; S = G["S"]
    return V57.twist_about_axis_deg(S, Da[J], Db[J], J)


def rot_deg(Da, Db):
    Rm = Db @ Da.T; return math.degrees(math.acos(max(-1, min(1, (np.trace(Rm) - 1) / 2))))


def section_point(J, vdir, wmin=0.4, t_along=0.4, skip=0):
    """a skin point of the section of joint J that the camera sees, about t_along of the way from J along its bone: candidates are the front-facing vertices of J's section (argmax weight = J) nearest that height;
    the first whose ray really hits a face dominated by J wins"""
    C = G["C"]; R = G["R"]; S = G["S"]; sk = C.skin; sk.refresh(force=True); cands = []
    Pj = r5.rigP_world(); m_ = G["V57"].main_child(S, J); a = Pj[J]; b = Pj[m_] if m_ is not None else Pj[J] + R.up * 0.1; L = b - a; ll = float(L @ L)
    for it in sk.items:
        w = it["Wj"][:, J]; m = (w > wmin) & (it["Wj"].argmax(1) == J)
        if not m.any(): continue
        ix = np.nonzero(m)[0]; X = sk.world_pts(it, ix); N = sk.world_nrm(it, ix); face = N @ (-vdir); t = ((X - a) @ L) / ll
        score = face - 3.0 * np.abs(t - t_along)
        for k in np.argsort(-score)[:60]: cands.append((X[k] + N[k] * 0.003))
    n = 0
    for p in cands:
        h = pick_at(p, vdir)
        if h is not None and h["joint"] == J:
            if n >= skip: return h["hit"]
            n += 1
    return None
