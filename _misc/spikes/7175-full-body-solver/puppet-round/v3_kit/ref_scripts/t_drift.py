"""Drift and return magnet, my own loops (the frozen DragSession, solver and HomeMemory are the things under test).
args: repro | magnet"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp

A = rvc.args(); what = A[0] if (A and __name__ == "__main__") else "import"
R = rvc.rig(); S = R.S; H = R.height; fwd, up = R.fwd, R.up


def solve_path(slv, pose, dj, pinned, targets, memory=None):
    sess = pp.DragSession(R, slv, "fk", pinned=pinned, memory=memory).press(pose, dj)
    for t in targets: sess.move(t)
    if memory is not None: memory.commit(dj, sess)
    return sess


def start_pose(name):
    pose = R.rest_pose()
    if name == "rest": return pose
    slv = R.make_solver("press")
    for part in name.split("+"):
        sc_name, size = part.split(":"); sc = R.scenario(sc_name, float(size), start=pose)
        pose = solve_path(slv, pose, sc["drag_joint"], sc["pinned"], sc["targets"]).pose
    return pose


def job(role):
    j = R.role(role); pins = list(R.map["pins"]["default"])
    if role == "hand": return j, pins, fwd * 0.06 * H
    if role == "hips": return j, pins, -up * 0.04 * H
    if role == "chest": return j, pins, (fwd * 0.05 - up * 0.02) * H
    if role == "foot": return j, [p for p in pins if p != R.part_of(S.names[j])], (fwd * 0.06 + up * 0.02) * H


def leg(slv, pose, dj, pinned, tgt, steps=6, memory=None):
    t0 = pose.P[dj].copy()
    return solve_path(slv, pose, dj, pinned, [t0 + (tgt - t0) * k for k in np.linspace(0, 1, steps + 1)[1:]], memory)


def dev(a, b): return float(np.linalg.norm(a.P - b.P, axis=1).max() * 1e3)


def pin_err(sess): return max(float(np.linalg.norm(sess.pose.P[j] - p) * 1e3) for j, p in sess.pins) if sess.pins else 0.0


out = {}
if what == "repro":
    slv = R.make_solver()
    for st in ("rest", "crouch:0.4", "reach:0.4+crouch:0.3"):
        p0 = start_pose(st)
        for role in ("hand", "hips", "foot", "chest"):
            dj, pinned, disp = job(role); base = p0.P[dj].copy(); pose = p0.copy(); rows = {}
            for c in range(1, 201):
                pose = leg(slv, pose, dj, pinned, base + disp).pose
                pose = leg(slv, pose, dj, pinned, base).pose
                if c in (1, 50, 200): rows[c] = dev(pose, p0)
            out["%s|%s" % (st, role)] = rows
            print("DRIFT press_e %-22s %-5s c1 %.1f c50 %.1f c200 %.1f mm" % (st, role, rows[1], rows[50], rows[200]), flush=True)
    rvc.dump("drift_repro.json", out)

elif what == "magnet":
    slv = R.make_solver(); p0 = start_pose("crouch:0.4")
    # (1) exact return: is the 0.0 the stored pose?
    for role in ("hand", "foot"):
        dj, pinned, disp = job(role); base = p0.P[dj].copy(); home = pp.HomeMemory(R); pose = p0.copy()
        for c in range(50):
            s_out = leg(slv, pose, dj, pinned, base + disp, memory=home); s_back = leg(slv, s_out.pose, dj, pinned, base, memory=home); pose = home.last_end
        e, d = home.nearest(base)
        ident = bool(np.array_equal(pose.rv, p0.rv) and np.array_equal(pose.root, p0.root))
        # what the solver itself returns on the last back leg (before the magnet's replacement)
        s_raw = leg(slv, s_out.pose, dj, pinned, base)
        out["exact|" + role] = dict(drift_mm=dev(pose, p0), pose_is_bitwise_the_stored_start=ident, solver_alone_on_last_back_leg_mm=dev(s_raw.pose, p0), trail=len(home.trail))
        print("MAGNET exact %-5s drift %.4f mm, identical to stored start: %s, the solver's own answer on that leg %.1f mm" % (role, dev(pose, p0), ident, dev(s_raw.pose, p0)), flush=True)
    # (2) near returns: back target offset by o mm (inside r_in = 5.4 mm, blend zone up to 26.8 mm, outside)
    dj, pinned, disp = job("hand"); base = p0.P[dj].copy()
    side = np.cross(up, fwd)
    for o in (3.0, 10.0, 15.0, 20.0, 30.0):
        home = pp.HomeMemory(R); pose = p0.copy(); worst_pin = 0.0; worst_miss = 0.0; last_miss = 0.0
        for c in range(200):
            s1 = leg(slv, pose, dj, pinned, base + disp, memory=home); worst_pin = max(worst_pin, pin_err(s1))
            tgt = base + side * (o * 1e-3)
            s2 = leg(slv, s1.pose, dj, pinned, tgt, memory=home); worst_pin = max(worst_pin, pin_err(s2))
            last_miss = float(np.linalg.norm(s2.pose.P[dj] - tgt) * 1e3); worst_miss = max(worst_miss, last_miss)
            pose = home.last_end
        out["offset|%g" % o] = dict(drift_mm=dev(pose, p0), back_target_miss_mm_max=worst_miss, pins_err_mm_max=worst_pin)
        print("MAGNET back target %4.0f mm off the stored place: drift %.1f mm, target miss max %.2f mm, pin error max %.3f mm" % (o, dev(pose, p0), worst_miss, worst_pin), flush=True)
    # (3) engaging: one long drag (200 moves) from 60 mm away straight onto a stored place: steps, pin error, miss
    for role in ("hand", "chest"):
        dj, pinned, disp = job(role); base = p0.P[dj].copy()
        for mg in (False, True):
            home = pp.HomeMemory(R) if mg else None; pose = p0.copy()
            for c in range(30):     # build some drift and a trail
                s1 = leg(slv, pose, dj, pinned, base + disp, memory=home); s2 = leg(slv, s1.pose, dj, pinned, base, memory=home)
                pose = home.last_end if mg else s2.pose
                s3 = leg(slv, pose, dj, pinned, base + disp * 0.5 + side * 0.02 * H, memory=home); s4 = leg(slv, s3.pose, dj, pinned, base, memory=home)
                pose = home.last_end if mg else s4.pose
            far = base + disp * 1.0
            s = leg(slv, pose, dj, pinned, far, memory=home); pose = home.last_end if mg else s.pose
            sess = pp.DragSession(R, slv, "fk", pinned=pinned, memory=home).press(pose, dj)
            prev = pose.P.copy(); steps = []; pins = []; miss = []
            for k in np.linspace(0, 1, 201)[1:]:
                t = far + (base - far) * k; p = sess.move(t)
                steps.append(float(np.linalg.norm(p.P - prev, axis=1).max() * 1e3)); prev = p.P.copy()
                pins.append(pin_err(sess)); miss.append(float(np.linalg.norm(p.P[dj] - t) * 1e3))
            st = np.array(steps)
            out["engage|%s|%s" % (role, mg)] = dict(step_median=float(np.median(st)), step_max=float(st.max()), pin_err_max=max(pins), miss_max=max(miss), miss_last=miss[-1])
            print("MAGNET engage %-5s magnet=%-5s step median %.2f max %.2f mm | pins max %.2f mm | target miss max %.2f mm, at the end %.2f mm" % (role, mg, np.median(st), st.max(), max(pins), max(miss), miss[-1]), flush=True)
    # (4) tour with the trail cap (24) and without: is the tour residual the eviction of the base place?
    for role in ("hand", "chest"):
        dj, pinned, _ = job(role); base = p0.P[dj].copy()
        for cap in (24, 100000):
            rng = np.random.RandomState(1); home = pp.HomeMemory(R, max_trail=cap); pose = p0.copy(); first_nonzero = None; nret = 0; last = 0.0
            for i in range(200):
                if i % 2: tgt = base
                else:
                    v = rng.randn(3); v = v / np.linalg.norm(v) * 0.05 * H * rng.uniform(0.3, 1.0); tgt = base + v
                leg(slv, pose, dj, pinned, tgt, memory=home); pose = home.last_end
                if i % 2:
                    nret += 1; last = dev(pose, p0)
                    if first_nonzero is None and last > 1e-6: first_nonzero = nret
            out["tour|%s|cap%d" % (role, cap)] = dict(after_100_returns_mm=last, first_nonzero_return=first_nonzero)
            print("MAGNET tour %-5s trail cap %6d: after 100 returns %.2f mm, first return off the start: %s" % (role, cap, last, first_nonzero), flush=True)
    rvc.dump("magnet.json", out)
