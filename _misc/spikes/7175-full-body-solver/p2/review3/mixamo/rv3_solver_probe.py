"""Review 3: offline solver probes on the skeleton json written by run_rig.py (numpy only, no bpy).
The write-back is exact (0.0005 mm), so the drag error of the run equals the solver's own error: pose.P[drag joint] vs target.
Run: python rv3_solver_probe.py <skel json> [variant ...]"""
import sys, os, json, math, copy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SP = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))     # spike root
sys.path.insert(0, SP); sys.path.insert(0, os.path.join(SP, "p2"))
from skel import Skel, Pose
from solvers import M2DLS
from drags_gen import make_drag_gen

def run(S, dname, solver_kw=None, clamp_scale=0.10, iters_per_step=1, log_limits=False):
    pins, dj, tgs, info = make_drag_gen(S, dname)
    kw = dict(vec=True, drag_clamp=(clamp_scale * info["drag_scale"]) if clamp_scale else None)
    kw.update(solver_kw or {})
    sol = M2DLS(S, **kw); pose = Pose(S)
    ed, ep, eh = [], [], []; hit = {}
    for k in range(len(tgs)):
        for _ in range(iters_per_step):
            pose = sol.solve(pose, pins, (dj, tgs[k]))
        ed.append(np.linalg.norm(pose.P[dj] - tgs[k]))
        ep.append(max(np.linalg.norm(pose.P[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))))
        hp = [np.linalg.norm(pose.P[j] - p) for j, p in pins if S.names[j].startswith("hand")]
        if hp: eh.append(max(hp))
        if log_limits:
            for j in S.dof_joints:
                n = S.names[j]
                if S.is_hinge[j]:
                    a = pose.rv[j] @ S.hinge_axis_loc[j]
                    if a <= S.hlo[j] + 1e-6 or a >= S.hhi[j] - 1e-6: hit[n] = hit.get(n, 0) + 1
                else:
                    if np.any(pose.rv[j] <= S.lo[j] + 1e-6) or np.any(pose.rv[j] >= S.hi[j] - 1e-6): hit[n] = hit.get(n, 0) + 1
    f = lambda a: (round(float(np.mean(a)) * 1e3, 2), round(float(np.max(a)) * 1e3, 2)) if a else None
    return dict(drag=f(ed), feet=f(ep), hands=f(eh), last=round(float(ed[-1]) * 1e3, 2), limit_hits=hit, pose=pose, info=info, ed=ed)

def unlimited(S):
    S = copy.deepcopy(S)
    S.lo[:] = -3.14; S.hi[:] = 3.14
    for j in range(S.N):
        if S.is_hinge[j]: S.hlo[j] = -3.14; S.hhi[j] = 3.14
    return S

def knees_unlimited_only(S, which=("shin_L", "shin_R")):
    S = copy.deepcopy(S)
    for n in which:
        j = S.idx[n]; S.hlo[j] = -3.14; S.hhi[j] = 3.14
    return S

def prebend(path, deg, joints=("shin_L", "shin_R")):
    """Move the knee joint forward (character front) so the rest leg bends by about `deg`; bone lengths kept, rest frames re-derived as in writer."""
    d = json.load(open(path)); P = np.array(d["P"]); names = d["names"]; ix = {n: i for i, n in enumerate(names)}
    fwd = np.zeros(3)
    for s in "LR":
        v = P[ix["toe_end_" + s]] - P[ix["foot_" + s]]; v[2] = 0; fwd += v
    fwd /= np.linalg.norm(fwd)
    for n in joints:
        s = n[-1]; up, lo = ("thigh_", "foot_") if n.startswith("shin") else ("uarm_", "hand_")
        a, c = P[ix[up + s]], P[ix[lo + s]]; m = P[ix[n]]
        L1, L2 = np.linalg.norm(m - a), np.linalg.norm(c - m); D = np.linalg.norm(c - a)
        ln = (c - a) / D
        # knee bend `deg` with total length kept for both segments: place the foot closer and the knee forward. Simpler: keep a and lengths,
        # rotate the lower segment so the interior angle is 180-deg, then shift the subtree below (foot, toe, toe_end) accordingly.
        side = fwd if n.startswith("shin") else -fwd   # knee forward, elbow backward is the natural bend
        u1 = (m - a) / L1
        ax = np.cross(u1, side); ax /= np.linalg.norm(ax)
        th = math.radians(deg) / 2
        def rot(v, axis, t):
            return v * math.cos(t) + np.cross(axis, v) * math.sin(t) + axis * (axis @ v) * (1 - math.cos(t))
        new_m = a + rot(m - a, ax, th)            # upper segment swings the knee towards `side`
        # lower part (and everything below it): swung back by -th about the new knee, so the interior bend grows by 2*th = deg
        sub = [ix[x + s] for x in ((lo, "toe_", "toe_end_") if n.startswith("shin") else (lo, "hand_end_"))]
        new_sub = {}
        for i in sub:
            new_sub[i] = new_m + rot(P[i] - m, ax, -th)
        P[ix[n]] = new_m
        for i, v in new_sub.items(): P[i] = v
    d["P"] = P.tolist()
    out = path.replace(".json", "_prebend%g.json" % deg)
    json.dump(d, open(out, "w")); return out

def rest_bend_axis(S, s="L"):
    a, b, c = S.P0[S.idx["thigh_" + s]], S.P0[S.idx["shin_" + s]], S.P0[S.idx["foot_" + s]]
    n = np.cross(b - a, c - b); return n / np.linalg.norm(n)

if __name__ == "__main__":
    path = sys.argv[1]
    S = Skel(path)
    print("skeleton", os.path.basename(path), "rest bend deg (shin_L, farm_L):", round(math.degrees(S.bend0[S.idx["shin_L"]]), 2), round(math.degrees(S.bend0[S.idx["farm_L"]]), 3),
          "flex_sign shin/farm", S.flex_sign[S.idx["shin_L"]], S.flex_sign[S.idx["farm_L"]])
    d = json.load(open(path))
    for s in "LR":
        h = np.array(d["hinge"]["shin_" + s]); rb = rest_bend_axis(S, s)
        print("  hinge shin_%s used" % s, np.round(h, 4), "rest-bend normal", np.round(rb, 4), "angle deg", round(math.degrees(math.acos(min(1, abs(h @ rb)))), 2))
        print("  hinge farm_%s used" % s, np.round(d["hinge"]["farm_" + s], 4))
    out = {}
    for dn in ("D3", "D5"):
        print("==", dn)
        cases = [("baseline (spike settings)", S, {}, 0.10, 1),
                 ("no drag clamp", S, {}, None, 1),
                 ("max_iter 100", S, dict(max_iter=100), 0.10, 1),
                 ("5 solves per step", S, {}, 0.10, 5),
                 ("no joint limits at all", unlimited(S), {}, 0.10, 1),
                 ("knee limits off only", knees_unlimited_only(S), {}, 0.10, 1),
                 ("w_drag 30", S, dict(w_drag=30.0), 0.10, 1),
                 ("lam_min 1e-4", S, dict(lam_min=1e-4), 0.10, 1)]
        for deg in (5, 10, 20):
            pb = prebend(path, deg); cases.append(("knees pre-bent +%d deg (rest)" % deg, Skel(pb), {}, 0.10, 1))
        for name, S_, kw, cl, ips in cases:
            r = run(S_, dn, kw, cl, ips, log_limits=(name.startswith("baseline")))
            print("  %-34s drag mean/max %s last %s feet %s hands %s %s" % (name, r["drag"], r["last"], r["feet"], r["hands"], ("limit hits " + str(r["limit_hits"])) if r["limit_hits"] else ""))
            out[dn + " | " + name] = {k: v for k, v in r.items() if k not in ("pose", "ed", "info")}
        # error profile over time (baseline)
        r = run(S, dn); ed = np.array(r["ed"]) * 1e3
        print("  baseline error at 10/25/40/50/60/75/90/100 %% of the drag:", [round(float(ed[min(len(ed) - 1, int(p * len(ed)))]), 1) for p in (.1, .25, .4, .5, .6, .75, .9, 1.0)])
        p = r["pose"]
        for s in "LR":
            j = S.idx["shin_" + s]; print("   end pose: shin_%s flex %.1f deg (limits %.1f..%.1f), thigh_%s rv %s (lo %s hi %s)" % (s, math.degrees(p.rv[j] @ S.hinge_axis_loc[j]), math.degrees(S.hlo[j]), math.degrees(S.hhi[j]),
                  s, np.round(p.rv[S.idx["thigh_" + s]], 3), S.lo[S.idx["thigh_" + s]], S.hi[S.idx["thigh_" + s]]))
        print("   info", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r["info"].items() if k in ("drag_scale", "leg_len", "fwd")})
    json.dump(out, open(os.path.join(HERE, "probe_%s.json" % os.path.basename(path).replace(".json", "")), "w"), indent=1, default=str)
