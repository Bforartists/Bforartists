"""Reviewer's drag harness for the CloudRig light biped (own code). The window call pattern is the one of v5_3/review/scripts/rvw.py (mouse events every 16.7 ms on a real clock,
step() per event unless the last call ended < 4 ms ago, 8 ms timer: pending -> step / settle, quiet >= 30 ms and not tight -> polish, mouse-up: step if unsolved, release(250)).
Every shown frame is measured on the evaluated rig: rig-vs-solver gap (the session's own last_gap_mm), dragged joint to the LIVE mouse, pin slip on the rig, biggest joint jump.
After each release: miss, the READ-BACK at the next press (Rig.read_pose of the rig as it is now: puppet FK of it vs the rig's joints; and vs the solver's last pose), chest twist
(solver vs rig read), unfollowed, overridden.
bforartists -b <blend> --python drg.py -- <map> <out.json> <scen,scen> [mode=keep] [seed=1] [carry=rigid]
"""
import sys, os, json, math, time, bisect
A = sys.argv[sys.argv.index("--") + 1:]
MAP, OUT, SCEN = A[0], A[1], A[2].split(",")
OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a)
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p_ in (CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
from mathutils import Quaternion, Euler
import puppet as pp
import solve_puppet as SP

MODE = OPT.get("mode", "keep")
R = pp.Rig(MAP, os.environ.get("TEMP", ".")); S = R.S; K = R.K; MM = K * 1e-3
SOLV = R.make_solver("puppet")
if OPT.get("carry"): SOLV.carry_mode = OPT["carry"]
FWD, UP = R.fwd, R.up; RIGHT = S.P0[S.idx["uarm_R"]] - S.P0[S.idx["uarm_L"]]; RIGHT = RIGHT - (RIGHT @ UP) * UP; RIGHT /= np.linalg.norm(RIGHT); LEFT = -RIGHT
EV_MS, TICK_MS, QUIET_MS, COAL_MS = 16.7, 8.0, 30.0, 4.0
CHEST = R.map["roles"]["chest"]; IJ = S.idx
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
SEG0 = np.array([np.linalg.norm(S.P0[j] - S.P0[S.parent[j]]) if S.parent[j] >= 0 else 0.0 for j in range(S.N)])
print("CODE", CODE, "MAP", MAP, "MODE", MODE, "switches", {"%s.%s" % (b, p): float(R.pb[b][p]) for b, p in R.switches}, flush=True)


def log(*a): print(*a, flush=True)
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def mmx(a): return float(np.max(a)) / MM if np.size(a) else 0.0


def mesh_world():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for ob in mesh_objs:
        ev = ob.evaluated_get(dg); me = ev.data; n = len(me.vertices); a = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def twist_deg(L, j):
    """twist of a local rotation about the joint's rest bone axis (swing-twist split), degrees"""
    u = S.Q[j][:, 1]; tr = np.trace(L); qw = math.sqrt(max(0.0, 1 + tr)) / 2
    qv = np.array([L[2, 1] - L[1, 2], L[0, 2] - L[2, 0], L[1, 0] - L[0, 1]]) / max(4 * qw, 1e-12)
    return math.degrees(2 * math.atan2(float(qv @ u), qw))


# ------------------------------------------------------------------------------- hand-like paths (as rvw.py)
def minjerk(n): t = np.linspace(0, 1, n + 1)[1:]; return 10 * t ** 3 - 15 * t ** 4 + 6 * t ** 5
def perp_basis(d):
    d = unit(d); a = UP if abs(d @ UP) < 0.9 else FWD; e1 = unit(np.cross(d, a)); return e1, np.cross(d, e1)
def segment(a, b, rng, vpk, noise_mm, bulge=0.0):
    a = np.asarray(a, float); b = np.asarray(b, float); D = float(np.linalg.norm(b - a)) / MM
    if D < 1e-6: return []
    n = max(2, int(math.ceil(1.875 * D / vpk))); s = minjerk(n); e1, e2 = perp_basis(b - a); c = (a + b) / 2 + bulge * D * MM * e1
    pts = ((1 - s) ** 2)[:, None] * a + (2 * s * (1 - s))[:, None] * c + (s ** 2)[:, None] * b
    w = np.cumsum(rng.normal(size=(n, 2)), 0); w -= np.linspace(0, 1, n)[:, None] * w[-1]; w /= max(np.abs(w).max(), 1e-9)
    env = np.sin(np.pi * s)[:, None]; pts = pts + env * noise_mm * MM * (w[:, :1] * e1 + w[:, 1:] * e2); pts += rng.normal(size=pts.shape) * 0.25 * MM * env; pts[-1] = b
    return [p.copy() for p in pts]
def hand_events(a, waypoints, rng, bulge=0.0, hold_ms=300, erratic=False):
    ev = []; cur = np.asarray(a, float)
    for wi, b in enumerate(waypoints):
        b = np.asarray(b, float); D = float(np.linalg.norm(b - cur)) / MM; last = wi == len(waypoints) - 1; vpk = rng.uniform(8.0, 15.0) * (2.0 if erratic else 1.0)
        if D < 1.0: continue
        dirv = unit(b - cur)
        if last:
            o = float(np.clip(rng.uniform(0.05, 0.12) * D, 6.0, 40.0)); e1, e2 = perp_basis(dirv)
            bo = b + (o * dirv + 0.3 * o * (rng.uniform(-1, 1) * e1 + rng.uniform(-1, 1) * e2)) * MM
            ev += [("mv", p) for p in segment(cur, bo, rng, vpk, rng.uniform(0.8, 2.0) * (6 if erratic else 1), bulge)] + [("pause", 120)]
            ev += [("mv", p) for p in segment(bo, b + rng.normal(size=3) * 0.6 * MM, rng, rng.uniform(2.0, 4.0), 0.3)] + [("mv", b.copy()), ("pause", hold_ms)]
        else: ev += [("mv", p) for p in segment(cur, b, rng, vpk, rng.uniform(0.8, 2.0) * (6 if erratic else 1), bulge)]
        cur = b
    return ev


# ------------------------------------------------------------------------------- one drag as the window runs it
def run_drag(dname, events, pins=(), locks=(), mid=None, pinned=None):
    dj = IJ[dname]; pose = R.read_pose()[0]; P0 = R.joint_world()[0]
    sess = pp.DragSession(R, SOLV, MODE, pinned=pinned).press(pose.copy(), dj, pin_specs=[dict(joint=j, kind=k) for j, k in pins], locks=list(locks), authored=False)
    tl = []; t = 0.0
    for k, e in enumerate(events):
        if e[0] == "mv": tl.append((t, k, np.asarray(e[1], float))); t += EV_MS
        else: t += float(e[1])
    t_rel = t; ev_t = [x[0] for x in tl]
    fr = dict(kind=[], ms=[], gap=[], live=[], slip=[], jump=[], stretch=[], pend=[])
    st = dict(clock=0.0, last_end=-1e9, last_start=-1e9, last_mouse=-1e9, mpend=False, latest=None, latest_k=-1, solved_k=-1)
    Pprev = [P0]

    def call(kind):
        t0c = st["clock"]; t0 = time.perf_counter(); ng = len(sess.gaps)
        if kind == "step": sess.step(R.to_world(st["latest"]))
        elif kind == "settle": sess.settle()
        else: sess.polish()
        ms = (time.perf_counter() - t0) * 1e3; st["clock"] += ms; st["last_start"] = t0c; st["last_end"] = st["clock"]
        if kind == "step": st["last_mouse"] = t0c; st["solved_k"] = st["latest_k"]; st["mpend"] = False
        P, _ = R.joint_world(); kl = bisect.bisect_right(ev_t, st["clock"]) - 1; live = tl[kl][2] if kl >= 0 else st["latest"]
        fr["kind"].append(kind); fr["ms"].append(ms); fr["gap"].append(sess.gaps[-1] if len(sess.gaps) > ng else 0.0)
        fr["live"].append(float(np.linalg.norm(P[dj] - live)) / MM)
        fr["slip"].append(max([float(np.linalg.norm((P[q[0]] if len(q) < 3 or q[2] is None else P[q[0]] + q[2][1] * (P[q[2][0]] - P[q[0]])) - q[1])) / MM for q in sess.pins], default=0.0))
        d = np.linalg.norm(P - Pprev[0], axis=1) / MM; d[dj] = 0.0; fr["jump"].append(float(d.max())); Pprev[0] = P
        L = np.array([np.linalg.norm(P[j] - P[S.parent[j]]) if S.parent[j] >= 0 else 0.0 for j in range(S.N)]); fr["stretch"].append(float(np.abs(L - SEG0).max()) / MM)
        fr["pend"].append(bool(sess.pending))

    i = 0; n = len(tl); nt = TICK_MS
    while True:
        te = tl[i][0] if i < n else None
        if te is not None and te <= nt:
            st["clock"] = max(st["clock"], te)
            if mid and tl[i][1] in mid: mid[tl[i][1]](sess)
            st["latest"] = tl[i][2]; st["latest_k"] = i; st["mpend"] = True; i += 1
            if st["clock"] - st["last_end"] > COAL_MS: call("step")
        else:
            if te is None and nt > t_rel: break
            st["clock"] = max(st["clock"], nt); nt = st["clock"] + TICK_MS
            if st["mpend"]: call("step")
            elif st["clock"] - st["last_start"] >= QUIET_MS:
                if sess.pending: call("settle")
                elif not sess.is_tight and st["clock"] - st["last_mouse"] >= QUIET_MS: call("polish")
    if st["mpend"] or st["solved_k"] != st["latest_k"]: call("step")
    rel = sess.release(max_ms=250.0)
    P1, D1 = R.joint_world(); tgt = st["latest"]
    # what the NEXT press reads: puppet FK of the read pose vs the rig, and vs the solver's last pose
    pr = R.read_pose()[0]; pru = R.read_pose(clamp=False)[0]
    sp = sess.pose; jc = IJ[CHEST]
    out = dict(drag=dname, pins=[list(p) for p in pins], events=len(tl), steps=fr["kind"].count("step"),
               miss_mm=round(float(np.linalg.norm(P1[dj] - tgt)) / MM, 1), solver_miss_mm=round(float(np.linalg.norm(sp.P[dj] - tgt)) / MM, 1),
               gap_max_mm=round(max(fr["gap"], default=0.0), 1), gap_med_mm=round(float(np.median(fr["gap"])) if fr["gap"] else 0.0, 1),
               gap_release_mm=round(float(np.linalg.norm(P1 - sp.P, axis=1).max()) / MM, 1),
               readback_mm=round(float(np.linalg.norm(pr.P - P1, axis=1).max()) / MM, 1), readback_noclamp_mm=round(float(np.linalg.norm(pru.P - P1, axis=1).max()) / MM, 1),
               readback_joint=S.names[int(np.argmax(np.linalg.norm(pr.P - P1, axis=1)))],
               next_press_vs_solver_mm=round(float(np.linalg.norm(pr.P - sp.P, axis=1).max()) / MM, 1),
               chest_twist_solver_deg=round(twist_deg(sp.L[jc], jc), 1), chest_twist_read_deg=round(twist_deg(pr.L[jc], jc), 1),
               spine1_twist_solver_deg=round(twist_deg(sp.L[IJ["spine1"]], IJ["spine1"]), 1), spine1_twist_read_deg=round(twist_deg(pr.L[IJ["spine1"]], IJ["spine1"]), 1),
               spine_bend_solver_deg=[round(math.degrees(np.linalg.norm(SP.log_b(sp.L[IJ[n]][None])[0])), 1) for n in ("spine1", CHEST)],
               slip_max_mm=round(max(fr["slip"], default=0.0), 2), jump_max_mm=round(max(fr["jump"], default=0.0), 1), stretch_max_mm=round(max(fr["stretch"], default=0.0), 1),
               live_med_mm=round(float(np.median(fr["live"])) if fr["live"] else 0.0, 1), step_ms_med=round(float(np.median([m for m, k in zip(fr["ms"], fr["kind"]) if k == "step"])) if fr["ms"] else 0, 1),
               step_ms_max=round(max([m for m, k in zip(fr["ms"], fr["kind"]) if k == "step"], default=0), 1),
               unfollowed=rel.get("unfollowed"), overridden=rel.get("overridden"), release=rel.get("release"),
               rounds_mean=round(float(np.mean(sess.rounds)) if sess.rounds else 0, 2), rounds_max=int(max(sess.rounds, default=0)),
               body_moved_mm=round(float(np.linalg.norm(P1 - P0, axis=1).max()) / MM, 1))
    return out, sess


def pt(n): return R.joint_world()[0][IJ[n]]
FEET = []          # the map's default part pins (both feet) are always on in a DragSession unless the foot is dragged
HB = [("hips", "both")]


def scen(name):
    """list of drags: (joint, waypoints fn (called at press time), pins)"""
    m = 1.0 * K
    if name == "TW1": return [("uarm_R", lambda: [pt("uarm_R") + (-0.12 * FWD + 0.04 * LEFT) * m], HB), ("head_end", lambda: [pt("head_end") + (0.08 * RIGHT - 0.06 * FWD) * m], HB),
                              ("uarm_L", lambda: [pt("uarm_L") + 0.10 * FWD * m], HB)]
    if name == "TW2": return [("hand_end_R", lambda: [pt("hips") + (-0.22 * FWD + 0.12 * LEFT + 0.10 * UP) * m], []), ("hand_end_R", lambda: [pt("hips") + (-0.25 * FWD + 0.22 * LEFT + 0.25 * UP) * m], [])]
    if name == "TW3": return [("hand_end_L", lambda: [pt("uarm_R") + (0.30 * RIGHT + 0.30 * FWD) * m], []), ("hand_end_R", lambda: [pt("uarm_R") + (-0.40 * FWD + 0.05 * RIGHT) * m], [])]
    if name == "TW4": return [("uarm_R", lambda: [pt("uarm_R") + 0.15 * FWD * m], HB + [("hand_L", "both"), ("hand_end_L", "loc")]),
                              ("hand_end_R", lambda: [pt("hand_end_R") + (0.20 * UP - 0.25 * FWD) * m], HB + [("hand_L", "both"), ("hand_end_L", "loc")])]
    if name == "SH1": return [(CHEST, lambda: [pt(CHEST) + 0.10 * FWD * m], HB)]
    if name == "SH2": return [(CHEST, lambda: [pt(CHEST) + 0.10 * RIGHT * m], HB)]
    if name == "SH3": return [(CHEST, lambda: [pt(CHEST) + (-0.15 * FWD - 0.05 * UP) * m], []), (CHEST, lambda: [pt(CHEST) + (0.05 * FWD + 0.10 * RIGHT) * m], []),
                              (CHEST, lambda: [pt(CHEST) + (0.30 * FWD - 0.05 * UP) * m], [])]
    if name == "HD": return [("head_end", lambda: [pt("head_end") + (0.10 * FWD - 0.12 * UP) * m], HB), ("head_end", lambda: [pt("head_end") + 0.08 * RIGHT * m], HB)]
    if name == "T02": return [("hand_end_R", lambda: [pt("uarm_R") + FWD * (0.62 + 0.12) * m + 0.08 * UP * m], HB + [("head", "both")]),
                              ("hand_end_R", lambda: [pt("uarm_R") + FWD * (0.62 + 0.30) * m], HB + [("head", "both")]), ("hand_end_R", lambda: [pt("uarm_R") + 0.8 * 0.62 * FWD * m], HB + [("head", "both")])]
    if name == "HP": return [("hand_end_R", lambda: [pt("hand_end_R") + (0.15 * FWD + 0.05 * UP) * m], HB), ("hand_end_L", lambda: [pt("hand_end_L") + (0.10 * FWD + 0.10 * UP) * m], [])]
    raise KeyError(name)


def handmade():
    """a start pose made by hand with the rig's own controls (an animator twisting the torso before using the tool): chest twist 35 deg, hips twist -20 deg, head turned 30 deg"""
    def turn(c, deg, ax=(0, 1, 0)):
        pb = R.pb[c]; q = Quaternion(ax, math.radians(deg))
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
        else: pb.rotation_euler = q.to_euler(pb.rotation_mode)
    stored_ik = float(R.pb["Properties"]["Spine_ik"]) > 0.5
    turn("CHST-Spine" if stored_ik else "FK-Spine", 35.0); turn("HipsLower-Spine", -20.0); turn("FK-Neck", 15.0); turn("FK-Head", 15.0); R.vl.update()
    return "CHST-Spine" if stored_ik else "FK-Spine"


RES = dict(map=MAP, mode=MODE, code=CODE, opt=OPT, scen={})
for sc_name in (SCEN if __name__ == "__main__" else []):
    base = sc_name.split(":")[0]
    R.clear_animation(); R.reset_pose(None); R.vl.update()
    note = None
    if base == "HP": note = handmade()
    P_start = R.joint_world()[0]; rows = []
    pr0 = R.read_pose()[0]; rb0 = round(float(np.linalg.norm(pr0.P - P_start, axis=1).max()) / MM, 1)
    for di, (dn, wp, pins) in enumerate(scen(base)):
        rng = np.random.default_rng(100 * SCEN.index(sc_name) + di + int(OPT.get("seed", 1)))
        a = pt(dn); ev = hand_events(a, wp(), rng, bulge=float(rng.choice([-1, 1]) * rng.uniform(0.1, 0.25)))
        r, sess = run_drag(dn, ev, pins=pins); rows.append(r)
        log("DRAG", sc_name, di, json.dumps({k: v for k, v in r.items() if k not in ("overridden",)}))
    RES["scen"][sc_name] = dict(rows=rows, start_readback_mm=rb0, handmade=note, end_mesh=None)
    log("START_READBACK", sc_name, rb0, note)
if __name__ == "__main__": json.dump(RES, open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
