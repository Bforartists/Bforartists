"""Independent review harness for puppet kit v5.1 (inside Bforartists, headless). Own code. Imports the kit under test (PUPPET_CODE, default v5_1/code, read only) and the
builder's scenario names (v5_1/scripts/scen5.py, plain5.py) only for joint names and the plain auto map. Every number is measured on the evaluated rig (joint_world, after the
move's write_step, i.e. what a window would draw) unless it says "solver".

bforartists -b --factory-startup <copy.blend> --python rv51.py -- <plain|rigify> <out dir> <test[,test]> [k=v ...]
tests: feel, valley, path, rebase, stress, reach, carry, change, touch, oldeq, s8n6, pics
"""
import sys, os, json, math, time
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2")  # V52: harness and scenario helpers live in v5_2/scripts
CODE = os.environ.get("PUPPET_CODE", W + "/code").replace("\\", "/")
for p_ in (W + "/scripts", CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
import puppet as pp
import scen5 as SC
from skel_gen import rot_angle_deg

A = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT, TESTS = A[0], A[1], A[2].split(",")
OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a)
os.makedirs(OUT, exist_ok=True)
TMP = os.environ.get("TEMP", OUT)
TAG = OPT.get("tag", "_".join(TESTS))
SO = OPT.get("so") == "1"          # V52: solver only (no rig write): the poses are the solver's, much faster, for tuning
API = OPT.get("api", "move")       # V52: move = move() + write_step() (as the review ran it); step = the window API step() (anytime on v5.2)
ONLY = OPT.get("only")          # comma list of case labels (prefix match) to run


def log(*a): print(*a, flush=True)


if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = plain5.auto_map(arm, meshes)
    mp = OUT + "/map_plain_%d.json" % os.getpid(); json.dump(m, open(mp, "w"), indent=1)
else:
    mp = CODE + "/maps/rigify__biped_light.json"
R = pp.Rig(mp, TMP); S = R.S; K = R.K
B = SC.Subject(KIND, S, R.fwd, R.up)
FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
SOL = {"puppet": R.make_solver("puppet", **({"carry": False} if OPT.get("carry") == "0" else {}))}
if "old" in OPT.get("solvers", "puppet") or "oldeq" in TESTS or "s8n6" in TESTS or "knee" in TESTS: SOL["old"] = R.make_solver("press_e+")
if "knee" in TESTS: SOL["nocarry"] = R.make_solver("puppet", carry=False)
MODE = "fk"
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
RES = dict(kind=KIND, K=K, height_m=R.height / K, code=CODE, V51_env=os.environ.get("PUPPET_V51", "(unset)"),
           puppet_sha=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest()[:16])
FACES = None
CAPS = {}
RAW = {}   # V52: per move arrays of every feel / long run (mouse, jump, deg, slip, gap, ms, miss), for distributions over many runs
if os.path.exists(os.path.join(OUT, "caps_%s_%s.npz" % (KIND, TAG))): pass


def mesh_world():
    global FACES
    dg = bpy.context.evaluated_depsgraph_get(); out = []; tris = []; off = 0
    for ob in mesh_objs:
        ev = ob.evaluated_get(dg); me = ev.data; n = len(me.vertices); a = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
        if FACES is None:
            me.calc_loop_triangles(); tris.append(np.array([t.vertices[:] for t in me.loop_triangles], int) + off)
        off += n
    if FACES is None: FACES = np.concatenate(tris)
    return np.concatenate(out)


def mmax(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)
def jmax(P1, P0): return float(np.linalg.norm(P1 - P0, axis=1).max() / K * 1e3)
def reset(): R.clear_animation(); R.reset_pose(MODE); R.vl.update()
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


def pins_of(parts, orient=None, dj=-1):
    """parts (scen5 part ids) -> pin specs; the part's orient joint is pinned 'both' if listed in orient (default: feet/hands/hips/head/chest orient joints of the listed parts)"""
    specs = {}
    for pid in parts:
        for sn in SC.PARTS[pid]:
            if B.j(sn) == dj: continue
            o = SC.ORIENT_J.get(pid) == sn and (orient is None or sn in orient)
            kind = "both" if o else "loc"
            if specs.get(sn) != "both": specs[sn] = kind
    return [dict(joint=B.n(sn), kind=k) for sn, k in specs.items()]


def pin_pt(P, pn): return P[pn[0]] if len(pn) < 3 or pn[2] is None else P[pn[0]] + pn[2][1] * (P[pn[2][0]] - P[pn[0]])


def smooth_path(a, b, n):
    t = np.linspace(0, 1, n + 1)[1:]; s = t * t * (3 - 2 * t)
    return [a + x * (b - a) for x in s]


def lin(a, b, n): return [a + t * (b - a) for t in np.linspace(0, 1, n + 1)[1:]]


def pct(v, q):
    v = np.asarray(v, float); return float(np.percentile(v, q)) if v.size else 0.0


def dist(v):
    v = np.asarray(v, float)
    return dict(median=round(pct(v, 50), 3), p95=round(pct(v, 95), 3), max=round(float(v.max()) if v.size else 0.0, 3), n=int(v.size))


NOT_END = np.array([not S.is_end[i] for i in range(S.N)])


def drag(dname, path, pins=(), locks=(), events=None, sol="puppet", release=True, keepP=False, labels=None, cap=None, cap_moves=(), sess_out=None, converge=None, tw=False):
    """one drag through the rig, per-move monitor. path: absolute targets in K units (tw=True: targets are world and step() is used). Returns a record."""
    tw = tw or (API == "step")  # V52
    dj = B.j(dname); pose = R.read_pose()[0]; P0, D0 = (pose.P.copy(), pose.W.copy()) if SO else R.joint_world()
    sess = pp.DragSession(R, SOL[sol], MODE, pinned=[], **({} if converge is None else dict(converge=converge))).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False)
    if sess_out is not None: sess_out.append(sess)
    Pprev, Dprev = P0, D0; tprev = pose.P[dj].copy()
    rec = dict(mouse=[], jump=[], jumpj=[], deg=[], degj=[], slip=[], gap=[], gap_sol=[], ms=[], rounds=[], stage=[], part=[], miss=[], miss_sol=[], seg=[])
    Pl = []; Psol = []; capt = {}
    for k, t in enumerate(path):
        if events and k in events: events[k](sess)
        t = np.asarray(t, float)
        t0 = time.perf_counter()
        if SO: sess.move(t)
        elif tw: sess.step(R.to_world(t))
        elif not hasattr(sess, "step"): sess.move(t); sess.write_step()
        else: sess.move(t); sess.write_step()
        ms = (time.perf_counter() - t0) * 1e3
        try:
            import solve_puppet as _SPm
            if _SPm.DEBUG_LOG is not None: rec.setdefault("dl", []).append(len(_SPm.DEBUG_LOG))
        except Exception: pass
        P, D = (sess.pose.P.copy(), sess.pose.W.copy()) if SO else R.joint_world()
        d = np.linalg.norm(P - Pprev, axis=1) / K * 1e3; d[dj] = 0.0
        ang = np.array([rot_angle_deg(D[i], Dprev[i]) if NOT_END[i] else 0.0 for i in range(S.N)])
        rec["mouse"].append(float(np.linalg.norm(t - tprev) / K * 1e3)); tprev = t
        rec["jump"].append(float(d.max())); rec["jumpj"].append(S.names[int(np.argmax(d))]); rec["deg"].append(float(ang.max())); rec["degj"].append(S.names[int(np.argmax(ang))])
        rec["slip"].append(max([float(np.linalg.norm(pin_pt(P, pn) - pn[1]) / K * 1e3) for pn in sess.pins], default=0.0))
        rec["gap"].append(jmax(P, sess.pose.P)); rec["ms"].append(ms); rec["rounds"].append(sess.rounds[-1] if getattr(sess, "rounds", None) else 1)
        lst = getattr(SOL[sol], "last", {}) or {}
        rec["stage"].append(int(lst.get("stage", 0))); rec["part"].append([round(float(c), 3) for c in lst.get("participation", [])])
        rec["miss"].append(float(np.linalg.norm(P[dj] - t) / K * 1e3)); rec["miss_sol"].append(float(np.linalg.norm(sess.pose.P[dj] - t) / K * 1e3))
        rec["slip_sol"] = None
        if labels is not None: rec["seg"].append(labels[k])
        if keepP: Pl.append(P.copy()); Psol.append(sess.pose.P.copy())
        if k in cap_moves: capt[k] = (mesh_world(), P / K)
        Pprev, Dprev = P, D
    Xlast = mesh_world() if cap else None; Plast = sess.pose.P.copy() if SO else R.joint_world()[0]
    if release and not SO:
        fr = sess.release(); rec["release"] = dict(updates=fr["updates"], touch=fr.get("session", {}).get("touch"), unfollowed=fr.get("unfollowed"))
    P1 = Plast if SO else R.joint_world()[0]
    rec["release_jump_joints_mm"] = jmax(P1, Plast)
    rec["_P0"] = P0; rec["_P1"] = P1; rec["_Plast"] = Plast; rec["_Pl"] = Pl; rec["_Psol"] = Psol; rec["_sess"] = sess; rec["_capt"] = capt; rec["_dj"] = dj; rec["_Xlast"] = Xlast
    return rec


def pops(rec, start=0):
    """moves with a visible pop: (mouse <= 50 mm and non-dragged joint change > 5 x mouse and > 2 mm) or (mouse <= 10 mm and a joint turns > 4 deg)"""
    out = []
    for k in range(start, len(rec["mouse"])):
        m = rec["mouse"][k]; j = rec["jump"][k]; dg = rec["deg"][k]
        if (m <= 50 and j > 5 * m and j > 2.0) or (m <= 10 and dg > 4.0):
            out.append(dict(move=k, seg=(rec["seg"][k] if rec["seg"] else None), mouse_mm=round(m, 3), jump_mm=round(j, 2), joint=rec["jumpj"][k], deg=round(dg, 2), deg_joint=rec["degj"][k],
                            stage=rec["stage"][k], part=rec["part"][k], miss_mm=round(rec["miss"][k], 1)))
    return out


def summary(rec, start=0):
    m = np.array(rec["mouse"][start:]); j = np.array(rec["jump"][start:]); mv = m > 0.05
    ratio = j[mv] / m[mv]; small = m <= 10
    still = j[m < 1e-9]
    return dict(moves=len(m), mouse=dist(m), ratio_moving=dist(ratio), ratio_small_steps=dist(j[mv & small] / m[mv & small]) if (mv & small).any() else None,
                jump_mm=dist(j), deg_small_steps=dist(np.array(rec["deg"][start:])[small]) if small.any() else None, deg_all=dist(rec["deg"][start:]),
                still_change_mm=dist(still) if still.size else None, slip_mm=dist(rec["slip"][start:]), rig_vs_solver_mm=dist(rec["gap"][start:]), step_ms=dist(rec["ms"][start:]),
                rounds=dist(rec["rounds"][start:]), miss_mm=dist(rec["miss"][start:]), pops=pops(rec, start), n_pops=len(pops(rec, start)))


# ---------------------------------------------------------------------------------------------------- paths (K units; a = start)
def p_erratic(a, rng, n, box, jump_p=0.03, rev_p=0.08, step_med=4.0):
    pts = []; labs = []; p = a.copy(); v = unit(rng.normal(size=3)); box = box * K
    for k in range(n):
        r = rng.random()
        if r < jump_p:
            L = rng.uniform(0.10, 0.40) * K; dd = unit(rng.normal(size=3)); q = p + dd * L
            if np.linalg.norm(q - a) > 1.3 * box: q = p - dd * L
            p = q; labs.append("jump")
        else:
            if r < jump_p + rev_p: v = -v; lab = "reverse"
            else: v = unit(v + 0.5 * rng.normal(size=3)); lab = "walk"
            if np.linalg.norm(p - a) > box: v = unit(a - p + 0.2 * box * unit(rng.normal(size=3)))
            st = float(np.clip(rng.lognormal(math.log(step_med), 0.8), 0.2, 40.0)) * 1e-3 * K
            p = p + v * st; labs.append(lab)
        pts.append(p.copy())
    return pts, labs


def feel_paths(a, box, dirv, seed):
    """the paths of one feel case. Returns list of (name, path, labels, revisit pairs)"""
    rng = np.random.default_rng(seed); out = []
    # (1) erratic: random walk with reversals and 100-400 mm jumps; every 100 moves back to the point of move 20 (15-move line)
    pts, labs = p_erratic(a, rng, 100, box); pairs = []
    for blk in range(3):
        q, l2 = p_erratic(pts[-1], rng, 85, box); pts += q; labs += l2
        back = lin(pts[-1], pts[20], 15); pts += back; labs += ["back"] * 15; pairs.append((20, len(pts) - 1))
    out.append(("erratic", pts, labs, pairs))
    # (2) flick: 10 slow moves to b (30 mm), out 400 mm in 4 moves, back to b in 4 moves, hold 10
    b = a + 0.03 * K * dirv; f = b + 0.40 * K * dirv
    pts = lin(a, b, 10) + lin(b, f, 4) + lin(f, b, 4) + [b] * 10; labs = ["slow"] * 10 + ["flick out"] * 4 + ["flick back"] * 4 + ["hold"] * 10
    out.append(("flick", pts, labs, [(9, 17), (9, 27)]))
    # (3) jumps: 24 jumps of 100-400 mm, back to the point of move 0 every 6 jumps
    p0 = a + 0.02 * K * dirv; pts = [p0]; labs = ["start"]; pairs = []
    for k in range(24):
        if k % 6 == 5: pts.append(p0.copy()); labs.append("jump back"); pairs.append((0, len(pts) - 1)); continue
        L = rng.uniform(0.10, 0.40) * K; dd = unit(rng.normal(size=3)); q = pts[-1] + dd * L
        if np.linalg.norm(q - a) > 1.3 * box * K: q = pts[-1] - dd * L
        pts.append(q); labs.append("jump")
    out.append(("jumps", pts, labs, pairs))
    # (4) slow: 0.2 mm steps for 50 mm, hold 30, back 0.2 mm steps to the first point
    s0 = a + 0.0002 * K * dirv; s1 = a + 0.05 * K * dirv
    pts = lin(a, s1, 250) + [s1] * 30 + lin(s1, s0, 249); labs = ["creep out"] * 250 + ["hold"] * 30 + ["creep back"] * 249
    out.append(("slow", pts, labs, [(0, len(pts) - 1)]))
    return out


# ---------------------------------------------------------------------------------------------------- cases
def feel_cases():
    feet = ["footL", "footR"]
    c = [("hand | 0 pins", "RightHandTip", [], 0.45, FWD), ("hand | 1 pin hips", "RightHandTip", ["hips"], 0.45, unit(FWD + UP)),
         ("hand | 2 pins feet", "RightHandTip", feet, 0.45, unit(FWD + 0.5 * UP)), ("hand | 4 pins hips+feet+L hand", "RightHandTip", ["hips", "handL"] + feet, 0.45, unit(FWD + UP)),
         ("elbow | 0 pins", "RightForeArm", [], 0.35, unit(FWD + UP)), ("elbow | 2 pins feet", "RightForeArm", feet, 0.35, unit(UP + RIGHT)),
         ("foot | 0 pins", "LeftFoot", [], 0.4, unit(FWD + UP)), ("foot | 1 pin other foot", "LeftFoot", ["footR"], 0.4, unit(FWD + UP)),
         ("knee | 1 pin other foot", "LeftLeg", ["footR"], 0.3, unit(FWD + UP)), ("hips | 2 pins feet", "Hips", feet, 0.2, unit(-UP + 0.5 * FWD)),
         ("hips | 4 pins hands+feet", "Hips", ["handL", "handR"] + feet, 0.2, unit(-UP)), ("hips | 1 pin L hand", "Hips", ["handL"], 0.25, unit(RIGHT - UP)),
         ("chest | 0 pins", "Spine2", [], 0.25, FWD), ("chest | 2 pins feet", "Spine2", feet, 0.25, unit(FWD - 0.3 * UP)),
         ("head | 2 pins feet", "Head", feet, 0.25, unit(FWD + RIGHT)), ("head top | 1 pin hips", "HeadTop", ["hips"], 0.25, FWD),
         ("shoulder | 2 pins feet", "RightArm", feet, 0.2, unit(UP + FWD)), ("clavicle | 0 pins", "RightShoulder", [], 0.15, UP)]
    return c


def want(lab): return ONLY is None or any(lab.startswith(x) for x in ONLY.split(","))


def t_feel():
    rows = []
    for ci, (lab, dname, parts, box, dirv) in enumerate(feel_cases()):
        if not want(lab): continue
        dj = B.j(dname)
        for pi in range(4):
            reset(); a = R.read_pose()[0].P[dj].copy()
            pname, path, labs, pairs = feel_paths(a, box, dirv, 100 + ci)[pi]
            r = drag(dname, path, pins=pins_of(parts, dj=dj), labels=labs, keepP=True, sol=OPT.get("sol", "puppet"))
            ret = [dict(i=i, j=j, rig_mm=round(jmax(r["_Pl"][j], r["_Pl"][i]), 3), solver_mm=round(jmax(r["_Psol"][j], r["_Psol"][i]), 3)) for i, j in pairs]
            RAW["%s|%s" % (lab, pname)] = dict(mouse=np.array(r["mouse"]), jump=np.array(r["jump"]), deg=np.array(r["deg"]), slip=np.array(r["slip"]), gap=np.array(r["gap"]), ms=np.array(r["ms"]), miss=np.array(r["miss"]),
                                                 revisit=np.array([x["rig_mm"] for x in ret] or [0.0]), jumpj=np.array(r["jumpj"]))
            row = dict(case=lab, dragged=dname, pins=parts, path=pname, return_err=ret, release_jump_joints_mm=round(r["release_jump_joints_mm"], 3), **summary(r))
            # by segment kind
            seg = {}
            for kind in sorted(set(labs)):
                idx = [k for k in range(len(labs)) if labs[k] == kind]
                m = np.array([r["mouse"][k] for k in idx]); j = np.array([r["jump"][k] for k in idx]); mv = m > 0.05
                seg[kind] = dict(n=len(idx), ratio_max=round(float((j[mv] / m[mv]).max()), 2) if mv.any() else None, jump_max=round(float(j.max()), 2), deg_max=round(float(np.max([r["deg"][k] for k in idx])), 2),
                                 ms_max=round(float(np.max([r["ms"][k] for k in idx])), 1))
            row["by_segment"] = seg
            if pname == "slow":
                Pa = np.array(r["_Pl"]); creep = [k for k in range(1, len(labs) - 1) if labs[k] == "creep out" and labs[k - 1] == "creep out" and labs[k + 1] == "creep out"]
                acc = np.linalg.norm(Pa[2:] - 2 * Pa[1:-1] + Pa[:-2], axis=2) / K * 1e3
                row["creep_second_diff_mm"] = dist(np.array([acc[k - 1].max() for k in creep]))
                hold = [k for k in range(len(labs)) if labs[k] == "hold"]
                row["hold_spread_mm"] = round(float(max(np.linalg.norm(Pa[hold] - Pa[hold].mean(0), axis=2).max(0))) / K * 1e3, 4)
            rows.append(row)
            log("FEEL", json.dumps({k: v for k, v in row.items() if k not in ("pops",)})[:1500])
            if row["pops"]: log("  POPS", json.dumps(row["pops"][:8]))
    RES["feel"] = rows


def t_long():
    """2000-move sessions: drift at revisits of one checkpoint every 400 moves"""
    rows = []; feet = ["footL", "footR"]
    cases = [("hand | 0 pins", "RightHandTip", [], 0.4), ("hand | 2 pins feet", "RightHandTip", feet, 0.4), ("hips | 2 pins feet", "Hips", feet, 0.15),
             ("chest | 0 pins", "Spine2", [], 0.2), ("hand | 1 pin hips", "RightHandTip", ["hips"], 0.4), ("foot | 1 pin other foot", "LeftFoot", ["footR"], 0.35)]
    for ci, (lab, dname, parts, box) in enumerate(cases):
        if not want(lab): continue
        reset(); dj = B.j(dname); a = R.read_pose()[0].P[dj].copy(); rng = np.random.default_rng(7 + ci)
        pts, labs = p_erratic(a, rng, 20, box, jump_p=0.0); ck = 19; pairs = []
        while len(pts) < 2000:
            q, l2 = p_erratic(pts[-1], rng, 380, box, jump_p=0.005); pts += q; labs += l2
            pts += lin(pts[-1], pts[ck], 20); labs += ["back"] * 20; pairs.append((ck, len(pts) - 1))
        r = drag(dname, pts, pins=pins_of(parts, dj=dj), labels=labs, keepP=True, sol=OPT.get("sol", "puppet"))
        ret = [dict(at=j, rig_mm=round(jmax(r["_Pl"][j], r["_Pl"][ck]), 3), solver_mm=round(jmax(r["_Psol"][j], r["_Psol"][ck]), 3)) for _, j in pairs]
        RAW["long|%s" % lab] = dict(mouse=np.array(r["mouse"]), jump=np.array(r["jump"]), deg=np.array(r["deg"]), slip=np.array(r["slip"]), gap=np.array(r["gap"]), ms=np.array(r["ms"]), miss=np.array(r["miss"]), revisit=np.array([x["rig_mm"] for x in ret]))
        row = dict(case=lab, revisits=ret, **summary(r))
        rows.append(row); log("LONG", json.dumps({k: v for k, v in row.items() if k != "pops"})[:1500])
        if row["pops"]: log("  POPS", json.dumps(row["pops"][:8]))
    RES["long"] = rows


def t_valley():
    """flat valley: approach an out-of-reach target, hold still 40 moves, creep 0.2 mm x 100 sideways, hold 20. Shake = joint change per move while the mouse is still,
    and the second difference while creeping."""
    rows = []; feet = ["footL", "footR"]
    tip = B.p("RightHandTip")
    cases = [("hips pinned, hand far fwd+up", "RightHandTip", ["hips"], tip + 0.9 * FWD + 0.4 * UP),
             ("hips pinned, hand just out (S1 T1)", "RightHandTip", ["hips"], tip + 0.3 * UP + 0.3 * FWD),
             ("chest pinned, hand far fwd", "RightHandTip", ["chest"], tip + 0.8 * FWD + 0.2 * UP),
             ("shoulders pinned, hand far fwd", "RightHandTip", ["shR", "shL"], tip + 0.8 * FWD + 0.2 * UP),
             ("feet pinned, hand overhead far", "RightHandTip", feet, tip + 1.0 * UP + 0.2 * FWD),
             ("feet pinned, hand far fwd low", "RightHandTip", feet, tip + 1.2 * FWD - 0.2 * UP),
             ("hips+head pinned, hand far fwd", "RightHandTip", ["hips", "head"], tip + 0.8 * FWD + 0.2 * UP),
             ("feet+L hand pinned, hand far right", "RightHandTip", feet + ["handL"], tip + 0.9 * RIGHT + 0.2 * FWD),
             ("other foot pinned, foot far fwd+up", "LeftFoot", ["footR"], B.p("LeftFoot") + 0.9 * FWD + 0.5 * UP),
             ("feet pinned, head far fwd", "Head", feet, B.p("Head") + 0.8 * FWD),
             ("feet pinned, hips far down", "Hips", feet, B.p("Hips") - 0.6 * UP),
             ("hands+feet pinned, hips down 400", "Hips", ["handL", "handR"] + feet, B.p("Hips") - 0.4 * UP),
             ("nothing pinned, hand far fwd", "RightHandTip", [], tip + 1.2 * FWD + 0.3 * UP),
             ("hips pinned, hand in reach (control)", "RightHandTip", ["hips"], tip + 0.2 * FWD + 0.2 * UP)]
    for lab, dname, parts, X in cases:
        if not want(lab): continue
        reset(); dj = B.j(dname); a = R.read_pose()[0].P[dj].copy(); X = np.asarray(X, float)
        side = unit(np.cross(X - a, UP)) if np.linalg.norm(np.cross(X - a, UP)) > 1e-6 else RIGHT
        path = smooth_path(a, X, 40) + [X] * 40 + lin(X, X + side * 0.02 * K, 100) + [X + side * 0.02 * K] * 20
        labs = ["approach"] * 40 + ["hold1"] * 40 + ["creep"] * 100 + ["hold2"] * 20
        r = drag(dname, path, pins=pins_of(parts, dj=dj), labels=labs, keepP=True)
        Pa = np.array(r["_Pl"]); Ps = np.array(r["_Psol"])
        def seg(n): return [k for k in range(len(labs)) if labs[k] == n]
        h1 = seg("hold1"); h2 = seg("hold2"); cr = seg("creep")
        hold_step = [r["jump"][k] for k in h1[1:] + h2[1:]]
        hold_step_all = [float(np.linalg.norm(Pa[k] - Pa[k - 1], axis=1).max() / K * 1e3) for k in h1[1:] + h2[1:]]
        hold_spread = max(float(np.linalg.norm(Pa[h] - Pa[h].mean(0), axis=2).max() / K * 1e3) for h in (h1[5:], h2[5:]))
        acc = np.linalg.norm(Pa[2:] - 2 * Pa[1:-1] + Pa[:-2], axis=2) / K * 1e3
        cr_acc = [float(acc[k - 1].max()) for k in cr[1:-1]]
        cr_ratio = [r["jump"][k] / max(r["mouse"][k], 1e-9) for k in cr[1:]]
        row = dict(case=lab, dragged=dname, pins=parts, miss_at_hold_mm=round(r["miss"][h1[-1]], 1), hold_change_per_move_mm=dist(hold_step_all), hold_change_nondragged=dist(hold_step),
                   hold_spread_mm=round(hold_spread, 4), creep_second_diff_mm=dist(cr_acc), creep_ratio=dist(cr_ratio), creep_deg=dist([r["deg"][k] for k in cr]),
                   rig_vs_solver_mm=dist(r["gap"]), slip_mm=dist(r["slip"]), step_ms=dist(r["ms"]), stage_hold=sorted(set(r["stage"][k] for k in h1)),
                   approach_pops=pops(dict(r, mouse=r["mouse"][:40], jump=r["jump"][:40], deg=r["deg"][:40]), 0)[:5], pops_after=[p for p in pops(r) if p["move"] >= 40][:6])
        rows.append(row); log("VALLEY", json.dumps(row))
    RES["valley"] = rows


def t_path():
    """same end target by different routes; joints before release (rig) and mesh after release, against the straight drag"""
    rows = []; feet = ["footL", "footR"]
    tip = B.p("RightHandTip"); lhip = B.p("LeftHandTip")
    cases = [("hand | 0 pins | in reach", "RightHandTip", [], tip + 0.25 * FWD + 0.2 * UP, tip + 1.0 * FWD + 0.3 * UP, lhip + 0.35 * FWD),
             ("hand | 0 pins | far", "RightHandTip", [], tip + 0.6 * FWD + 0.3 * UP, tip + 1.2 * FWD + 0.3 * UP, lhip + 0.35 * FWD),
             ("hand | hips | in reach", "RightHandTip", ["hips"], tip + 0.25 * FWD + 0.2 * UP, tip + 0.9 * FWD + 0.4 * UP, lhip + 0.35 * FWD),
             ("hand | hips | edge", "RightHandTip", ["hips"], tip + 0.3 * FWD + 0.3 * UP, tip + 0.9 * FWD + 0.4 * UP, lhip + 0.35 * FWD),
             ("hand | hips | far", "RightHandTip", ["hips"], tip + 0.6 * FWD + 0.4 * UP, tip + 1.0 * FWD + 0.4 * UP, lhip + 0.35 * FWD),
             ("hand | feet | in reach", "RightHandTip", feet, tip + 0.3 * FWD - 0.2 * UP + 0.1 * LEFT, tip + 1.2 * FWD, lhip + 0.3 * FWD + 0.2 * UP),
             ("hand | feet | far", "RightHandTip", feet, tip + 1.0 * FWD + 0.3 * UP, tip + 1.4 * FWD, lhip + 0.3 * FWD + 0.2 * UP),
             ("elbow | feet | in reach", "RightForeArm", feet, B.p("RightForeArm") + 0.15 * FWD + 0.15 * UP, B.p("RightForeArm") + 0.8 * FWD, B.p("LeftForeArm") + 0.3 * FWD),
             ("hips | feet | in reach", "Hips", feet, B.p("Hips") - 0.12 * UP + 0.06 * FWD, B.p("Hips") - 0.5 * UP, B.p("Hips") + 0.15 * RIGHT + 0.05 * FWD),
             ("hips | feet | far", "Hips", feet, B.p("Hips") - 0.35 * UP + 0.1 * FWD, B.p("Hips") - 0.7 * UP, B.p("Hips") + 0.15 * RIGHT),
             ("foot | other foot | in reach", "LeftFoot", ["footR"], B.p("LeftFoot") + 0.25 * FWD + 0.2 * UP, B.p("LeftFoot") + 1.0 * FWD + 0.6 * UP, B.p("RightFoot") + 0.25 * FWD + 0.1 * UP),
             ("chest | feet | in reach", "Spine2", feet, B.p("Spine2") + 0.12 * FWD - 0.05 * UP, B.p("Spine2") + 0.6 * FWD, B.p("Spine2") + 0.15 * RIGHT - 0.1 * FWD)]
    for ci, (lab, dname, parts, X, far, other) in enumerate(cases):
        if not want(lab): continue
        dj = B.j(dname); res = {}
        routes = ["straight", "one jump", "via out of reach", "via other side", "random walk then", "straight 400 moves"]
        for rt in routes:
            reset(); a = R.read_pose()[0].P[dj].copy(); X = np.asarray(X, float)
            if rt == "straight": path = smooth_path(a, X, 40)
            elif rt == "one jump": path = [X]
            elif rt == "via out of reach": path = lin(a, far, 30) + lin(far, X, 30)
            elif rt == "via other side": path = lin(a, other, 30) + lin(other, X, 30)
            elif rt == "random walk then":
                q, _ = p_erratic(a, np.random.default_rng(50 + ci), 150, 0.35 if "hand" in lab else 0.15, jump_p=0.02); path = q + lin(q[-1], X, 30)
            else: path = lin(a, X, 400)
            r = drag(dname, path, pins=pins_of(parts, dj=dj), release=False, keepP=True)
            Pb = r["_Plast"]; Xb = mesh_world(); r["_sess"].release(); Pa = R.joint_world()[0]; Xa = mesh_world()
            res[rt] = dict(Pb=Pb, Xb=Xb, Pa=Pa, Xa=Xa, miss=r["miss"][-1], n=len(path), ms_last=r["ms"][-1], pops=len(pops(r)))
            if lab in ("hand | hips | far", "foot | other foot | in reach", "chest | feet | in reach", "hand | feet | in reach") and rt in ("straight", "via other side", "via out of reach"): CAPS["path_%s_%s" % (lab.split(" |")[0] + ("_" + lab.split("| ")[-1].replace(" ", "")), rt.replace(" ", "_"))] = dict(X=Xb, P=Pb / K, target=X / K)
        s = res["straight"]
        row = dict(case=lab, routes={rt: dict(before_release_joints_mm=round(jmax(v["Pb"], s["Pb"]), 3), before_release_mesh_mm=round(mmax(v["Xb"], s["Xb"]), 3),
                                              after_release_mesh_mm=round(mmax(v["Xa"], s["Xa"]), 3), miss_mm=round(v["miss"], 2), moves=v["n"], pops=v["pops"], last_move_ms=round(v["ms_last"], 1)) for rt, v in res.items()})
        rows.append(row); log("PATH", json.dumps(row))
    RES["path"] = rows


def t_rebase():
    rows = []; feet = ["footL", "footR"]; tip = B.p("RightHandTip"); dj = B.j("RightHandTip")
    out_ = 0.35 * FWD + 0.35 * UP          # beyond limb reach with feet pinned: the spine bends
    # (a) out, event at the far point, back to 1 mm from the press point (no touch shortcut). event: none | pin hips on | pin L hand on | pin hips on+off | lock neck on+off
    evs = [("none", None), ("hips pin ON", lambda s: s.toggle_pin(B.n("Hips"), "loc")), ("L hand pin ON (unrelated)", lambda s: s.toggle_pin(B.n("LeftHand"), "loc")),
           ("hips pin ON then OFF (same pins as at press)", lambda s: (s.toggle_pin(B.n("Hips"), "loc"), s.toggle_pin(B.n("Hips"), "loc"))),
           ("neck lock ON then OFF", lambda s: (s.toggle_lock(B.n("Neck")), s.toggle_lock(B.n("Neck"))))]
    for pins_lab, parts in [("feet pinned", feet), ("nothing pinned", [])]:
        for elab, ev in evs:
            reset(); a = R.read_pose()[0].P[dj].copy(); P0 = R.joint_world()[0]; near = a + 0.001 * K * FWD
            path = smooth_path(a, a + out_ * K, 40) + smooth_path(a + out_ * K, near, 40)
            r = drag("RightHandTip", path, pins=pins_of(parts, dj=dj), events=({40: ev} if ev else None), keepP=True, release=False)
            Pend = r["_Plast"]; Xb = mesh_world(); r["_sess"].release(); Pa = R.joint_world()[0]
            d = np.linalg.norm(Pend - P0, axis=1) / K * 1e3
            row = dict(test="a: out, event at far point, back", pins=pins_lab, event=elab, back_vs_press_joints_mm=round(float(d.max()), 2), worst_joint=S.names[int(np.argmax(d))],
                       hips_mm=round(float(d[B.j("Hips")]), 2), chest_mm=round(float(d[B.j("Spine2")]), 2), head_mm=round(float(d[B.j("HeadTop")]), 2),
                       jump_at_event_mm=round(r["jump"][40], 2), mouse_at_event_mm=round(r["mouse"][40], 2), after_release_vs_press_mm=round(jmax(Pa, P0), 2),
                       release_jump_mm=round(jmax(Pa, Pend), 2), n_pops=len(pops(r)))
            rows.append(row); log("REBASE", json.dumps(row))
            if pins_lab == "feet pinned" and elab in ("none", "hips pin ON then OFF (same pins as at press)"): CAPS["rebase_%s" % ("none" if elab == "none" else "onoff")] = dict(X=Xb, P=Pend / K, target=near / K)
    # (b) pin placed mid-drag vs pin placed before a new drag at the same pose; then the same continuation
    cont = 0.15 * FWD - 0.25 * UP
    for pins_lab, parts in [("feet pinned", feet), ("nothing pinned", [])]:
        reset(); a = R.read_pose()[0].P[dj].copy(); X = a + out_ * K; Y = X + cont * K
        r1 = drag("RightHandTip", smooth_path(a, X, 40) + smooth_path(X, Y, 40) + smooth_path(Y, X, 40), pins=pins_of(parts, dj=dj), events={40: lambda s: s.set_pin(B.n("Hips"), "loc")}, keepP=True, release=False)
        PY1 = r1["_Pl"][79]; PX1 = r1["_Pl"][119]; PX1_0 = r1["_Pl"][39]; r1["_sess"].release()
        reset(); r2a = drag("RightHandTip", smooth_path(a, X, 40), pins=pins_of(parts, dj=dj))
        PX2_0 = R.joint_world()[0]
        r2 = drag("RightHandTip", smooth_path(X, Y, 40) + smooth_path(Y, X, 40), pins=pins_of(parts, dj=dj) + [dict(joint=B.n("Hips"), kind="loc")], keepP=True, release=False)
        PY2 = r2["_Pl"][39]; PX2 = r2["_Pl"][79]; r2["_sess"].release()
        row = dict(test="b: pin mid-drag vs pin before a new drag", pins=pins_lab, pose_at_X_drag1_vs_release_drag2_mm=round(jmax(PX1_0, PX2_0), 3), at_Y_mm=round(jmax(PY1, PY2), 3),
                   back_at_X_mm=round(jmax(PX1, PX2), 3), drag1_back_at_X_vs_X_before_pin_mm=round(jmax(PX1, PX1_0), 3), drag2_back_at_X_vs_its_press_mm=round(jmax(PX2, PX2_0), 3))
        rows.append(row); log("REBASE", json.dumps(row))
    # (c) toggling 10 times (on, off, on, ...) while the mouse is still: in reach, just beyond limb reach, far out of reach
    for plab, parts, X_off in [("feet pinned, in reach", feet, 0.2 * FWD + 0.1 * UP), ("feet pinned, beyond limb reach", feet, 0.35 * FWD + 0.35 * UP),
                               ("feet pinned, far out of reach", feet, 1.0 * FWD + 0.3 * UP), ("hips pinned, far out of reach", ["hips"], 0.8 * FWD + 0.3 * UP),
                               ("nothing pinned, far", [], 1.0 * FWD + 0.3 * UP)]:
        for tog, fn in [("L hand pin", lambda s: s.toggle_pin(B.n("LeftHand"), "loc")), ("neck lock", lambda s: s.toggle_lock(B.n("Neck")))]:
            reset(); a = R.read_pose()[0].P[dj].copy(); X = a + X_off * K
            path = smooth_path(a, X, 40) + [X] * 21
            evs_ = {41 + k: fn for k in range(10)}
            r = drag("RightHandTip", path, pins=pins_of(parts, dj=dj), events=evs_, keepP=True, release=False)
            Pl = r["_Pl"]; base = Pl[40]
            drift = [round(jmax(Pl[41 + k], base), 3) for k in range(10)] + [round(jmax(Pl[60], base), 3)]
            mv = np.linalg.norm(Pl[60] - base, axis=1) / K * 1e3
            row = dict(test="c: 10 toggles, mouse still", case=plab, toggle=tog, miss_before_mm=round(r["miss"][40], 2), miss_after_mm=round(r["miss"][60], 2), drift_after_each_toggle_mm=drift,
                       worst_joint=S.names[int(np.argmax(mv))], per_toggle_jump_mm=[round(r["jump"][41 + k], 3) for k in range(10)])
            r["_sess"].release()
            rows.append(row); log("REBASE", json.dumps(row))
    RES["rebase"] = rows


def t_stress():
    rows = []; feet = ["footL", "footR"]; tip = B.p("RightHandTip")
    cases = [("hand 0 pins 600 fwd", "RightHandTip", [], 0.6 * FWD), ("hand hips pinned 600 fwd+up", "RightHandTip", ["hips"], unit(FWD + UP) * 0.6),
             ("hand feet pinned 600 up", "RightHandTip", feet, 0.6 * UP), ("hips feet pinned 600 down", "Hips", feet, -0.6 * UP), ("foot 0 pins 600 fwd+up", "LeftFoot", [], unit(FWD + UP) * 0.6),
             ("hand 0 pins 1200 fwd (flick)", "RightHandTip", [], 1.2 * FWD)]
    for lab, dname, parts, off in cases:
        if not want(lab): continue
        dj = B.j(dname); res = {}
        for rt in ("one move", "40 moves", "40 moves then hold"):
            reset(); a = R.read_pose()[0].P[dj].copy(); X = a + off * K
            path = [X] if rt == "one move" else (smooth_path(a, X, 40) if rt == "40 moves" else smooth_path(a, X, 40) + [X] * 5)
            r = drag(dname, path, pins=pins_of(parts, dj=dj), release=False)
            Pb = r["_Plast"]; Xb = mesh_world(); r["_sess"].release(); Xa = mesh_world()
            res[rt] = dict(Pb=Pb, Xb=Xb, Xa=Xa, ms=r["ms"], rounds=r["rounds"], miss=r["miss"][-1])
        o, f = res["one move"], res["40 moves"]
        row = dict(case=lab, one_move_ms=round(o["ms"][0], 1), one_move_rounds=o["rounds"][0], forty_ms=dist(f["ms"]), before_release_joints_mm=round(jmax(o["Pb"], f["Pb"]), 3),
                   before_release_mesh_mm=round(mmax(o["Xb"], f["Xb"]), 3), after_release_mesh_mm=round(mmax(o["Xa"], f["Xa"]), 3), miss_one=round(o["miss"], 1), miss_forty=round(f["miss"], 1))
        rows.append(row); log("STRESS", json.dumps(row))
    RES["stress"] = rows
    # write-back that cannot converge: a constraint overrides a written control
    rows = []
    if KIND == "rigify":
        cons = [("forearm_fk.R", "LIMIT_ROTATION", "RightHandTip"), ("spine_fk.002", "LIMIT_ROTATION", "RightHandTip"), ("upper_arm_fk.R", "COPY_ROTATION", "RightHandTip"),
                ("torso", "LIMIT_LOCATION", "Hips"), ("shin_fk.L", "DAMPED_TRACK", "LeftFoot")]
    else:
        cons = [("mixamorig:RightForeArm", "LIMIT_ROTATION", "RightHandTip"), ("mixamorig:Spine1", "LIMIT_ROTATION", "RightHandTip"), ("mixamorig:RightArm", "COPY_ROTATION", "RightHandTip"),
                ("mixamorig:Hips", "LIMIT_LOCATION", "Hips"), ("mixamorig:LeftLeg", "DAMPED_TRACK", "LeftFoot")]
    for bone, ctype, dname in cons:
        reset(); ob = R.ob; pb = ob.pose.bones[bone]; c = pb.constraints.new(ctype)
        if ctype == "LIMIT_ROTATION":
            c.use_limit_x = c.use_limit_y = c.use_limit_z = True; c.owner_space = 'LOCAL'
            for ax in "xyz": setattr(c, "min_" + ax, -0.05); setattr(c, "max_" + ax, 0.05)
        elif ctype == "COPY_ROTATION":
            c.target = ob; c.subtarget = [b.name for b in ob.pose.bones if b.parent is None][0]
        elif ctype == "LIMIT_LOCATION":
            c.use_min_x = c.use_max_x = c.use_min_y = c.use_max_y = c.use_min_z = c.use_max_z = True; c.owner_space = 'LOCAL'
        elif ctype == "DAMPED_TRACK":
            c.target = ob; c.subtarget = B.n("RightFoot") if KIND == "plain" else "foot_fk.R"
        R.vl.update()
        try:
            dj = B.j(dname); a = R.read_pose()[0].P[dj].copy(); off = (0.25 * FWD + 0.2 * UP) if dname != "Hips" else (-0.1 * UP + 0.05 * FWD)
            if dname == "LeftFoot": off = 0.2 * FWD + 0.15 * UP
            pins = pins_of(["footL", "footR"], dj=dj) if dname == "Hips" else []
            r = drag(dname, smooth_path(a, a + off * K, 40), pins=pins, keepP=False)
            gaps_last = list(R.last_gaps) if hasattr(R, "last_gaps") else None
            row = dict(control=bone, constraint=ctype, dragged=dname, rounds=dist(r["rounds"]), rounds_hist={int(k): int(v) for k, v in zip(*np.unique(r["rounds"], return_counts=True))},
                       step_ms=dist(r["ms"]), rig_vs_solver_mm=dist(r["gap"]), last_move_gaps_per_round_mm=[round(x, 2) for x in (gaps_last or [])], miss_mm=round(r["miss"][-1], 1),
                       overridden=r["_sess"].R.overridden and sorted(r["_sess"].R.overridden), unfollowed_release=(r.get("release") or {}).get("unfollowed"), unfollowed_moves=len(r["_sess"].unfollowed), n_pops=len(pops(r)), max_jump_mm=round(max(r["jump"]), 1))
            # oscillation: did any move's gap go up again across rounds? re-run the last move's write rounds with a trace
            rows.append(row); log("NOCONV", json.dumps(row, default=str))
        except Exception as e:
            import traceback; traceback.print_exc(); rows.append(dict(control=bone, constraint=ctype, error=repr(e)))
        pb.constraints.remove(c); R.vl.update()
    RES["noconv"] = rows


def t_reach():
    """the price: miss vs distance beyond limb reach, fresh drags; and one slow drag out through the limit (monotone?)"""
    rows = []; feet = ["footL", "footR"]
    sh = B.p("RightArm"); chain = ["RightArm", "RightForeArm", "RightHand", "RightHandTip"]
    Lr = sum(float(np.linalg.norm(B.p(chain[i + 1]) - B.p(chain[i]))) for i in range(3)) / K
    u = unit(FWD + 0.3 * UP + 0.4 * RIGHT)
    deltas = [float(x) for x in np.arange(-0.06, 0.1001, 0.005)]
    for plab, parts in [("hips pinned", ["hips"]), ("feet pinned", feet), ("nothing pinned", []), ("hips+head pinned", ["hips", "head"])]:
        if not want(plab): continue
        pts = []
        for dlt in deltas:
            reset(); dj = B.j("RightHandTip"); a = R.read_pose()[0].P[dj].copy(); X = sh + u * (Lr + dlt) * K
            r = drag("RightHandTip", smooth_path(a, X, 30), pins=pins_of(parts, dj=dj), release=False)
            mb = r["miss"][-1]; ms_ = r["miss_sol"][-1]; part = r["part"][-1]; r["_sess"].release(); Pa = R.joint_world()[0]
            pts.append(dict(delta_mm=round(dlt * 1e3, 1), miss_before_release_mm=round(mb, 3), miss_solver_mm=round(ms_, 3), miss_after_release_mm=round(float(np.linalg.norm(Pa[dj] - X) / K * 1e3), 3), participation=part))
        # slow sweep in one drag: -60 mm to +100 mm at 0.5 mm steps, then hold
        reset(); dj = B.j("RightHandTip"); a = R.read_pose()[0].P[dj].copy()
        X0 = sh + u * (Lr - 0.06) * K; X1 = sh + u * (Lr + 0.10) * K
        path = smooth_path(a, X0, 30) + lin(X0, X1, 320)
        r = drag("RightHandTip", path, pins=pins_of(parts, dj=dj), keepP=True, release=True)
        proj = [float((P[dj] - sh) @ u / K * 1e3) for P in r["_Pl"][30:]]
        tgt = [float((np.asarray(t) - sh) @ u / K * 1e3) for t in path[30:]]
        dproj = np.diff(proj)
        sweep = dict(target_mm=[round(x - Lr * 1e3, 2) for x in tgt[::4]], hand_mm=[round(x - Lr * 1e3, 2) for x in proj[::4]], miss=[round(x, 2) for x in r["miss"][30::4]],
                     backwards_moves=int((dproj < -0.01).sum()), most_backwards_mm=round(float(dproj.min()), 3), largest_forward_step_mm=round(float(dproj.max()), 3), mouse_step_mm=0.5,
                     max_miss_mm=round(max(r["miss"][30:]), 2), pops=pops(r, 30)[:6])
        rows.append(dict(pins=plab, limb_reach_mm=round(Lr * 1e3, 1), fresh=pts, sweep=sweep)); log("REACH", plab, json.dumps(pts)[:800], json.dumps({k: v for k, v in sweep.items() if k not in ("target_mm", "hand_mm", "miss")}))
    RES["reach"] = rows


def t_carry():
    rows = []; feet = ["footL", "footR"]
    named = ["Hips", "Spine2", "HeadTop", "RightHandTip", "LeftHandTip", "RightForeArm", "LeftForeArm", "RightFoot", "LeftFoot"]
    cases = [("hips side 300, L hand pinned, R hand free", "Hips", ["handL"], 0.3 * RIGHT), ("hips down 250, L hand pinned", "Hips", ["handL"], -0.25 * UP),
             ("hips side 300, L elbow pinned (hand below it free)", "Hips", ["elbL"], 0.3 * RIGHT), ("chest fwd 200, nothing pinned", "Spine2", [], 0.2 * FWD),
             ("chest side 200, nothing pinned", "Spine2", [], 0.2 * RIGHT), ("head fwd 200, nothing pinned", "Head", [], 0.2 * FWD), ("head fwd 150, feet pinned", "Head", feet, 0.15 * FWD),
             ("hips side 300, feet pinned", "Hips", feet, 0.3 * RIGHT), ("hips side 300, feet + L hand pinned", "Hips", feet + ["handL"], 0.3 * RIGHT),
             ("hips down 300, nothing pinned", "Hips", [], -0.3 * UP), ("head top 250 fwd, hips pinned", "HeadTop", ["hips"], 0.25 * FWD)]
    for lab, dname, parts, off in cases:
        if not want(lab): continue
        reset(); dj = B.j(dname); a = R.read_pose()[0].P[dj].copy(); P0, D0 = R.joint_world(); X0 = mesh_world()
        r = drag(dname, smooth_path(a, a + off * K, 60), pins=pins_of(parts, dj=dj), keepP=True, release=False)
        Pb = r["_Plast"]; Db = R.joint_world()[1]; Xb = mesh_world(); r["_sess"].release(); P1, D1 = R.joint_world()
        mv = {n: [round(float(x), 1) for x in (P1[B.j(n)] - P0[B.j(n)]) / K * 1e3] for n in named}
        # arms: world direction change of the upper arms / forearms, and against the chest
        def ang(a_, b_, D): return float(rot_angle_deg(D[B.j(a_)], D0[B.j(a_)]))
        arm = {n: dict(world_turn_deg=round(ang(n, None, D1), 1), vs_chest_deg=round(float(rot_angle_deg(D1[B.j("Spine2")].T @ D1[B.j(n)], D0[B.j("Spine2")].T @ D0[B.j(n)])), 1))
               for n in ["RightArm", "RightForeArm", "LeftArm", "LeftForeArm", "Spine2", "Head"]}
        hand_h = {n: round(float((P1[B.j(n)] - P0[B.j(n)]) @ UP / K * 1e3), 1) for n in ["RightHandTip", "LeftHandTip"]}
        row = dict(case=lab, moved_xyz_mm=mv, turns=arm, hand_height_change_mm=hand_h, slip=dist(r["slip"]), n_pops=len(pops(r)), pops=pops(r)[:4], ratio=dist(np.array(r["jump"]) / np.maximum(r["mouse"], 1e-9)),
                   chest_tilt_deg=round(float(rot_angle_deg(D1[B.j("Spine2")], D0[B.j("Spine2")])), 1), release_jump_mm=round(jmax(P1, Pb), 3))
        # does a carried limb pass through a pinned one? closest approach of the free arm's segments to the pinned arm's segments / torso
        rows.append(row); log("CARRY", json.dumps(row))
        if lab in ("hips side 300, feet pinned", "hips side 300, L hand pinned, R hand free", "chest fwd 200, nothing pinned", "head fwd 200, nothing pinned", "head top 250 fwd, hips pinned"):
            CAPS["carry_%s" % lab.split(",")[0].replace(" ", "_") + ("_feet" if "feet" in lab else "")] = dict(X0=X0, X1=mesh_world(), P0=P0 / K, P1=P1 / K, target=(a + off * K) / K)
    RES["carry"] = rows


def t_change():
    """a sequence of drags, each pressed on the pose the previous one released; the first moves of each drag and the release jump"""
    rows = []; feet = ["footL", "footR"]
    reset()
    seq = [("hips down 100", "Hips", feet, -0.10 * UP), ("chest fwd 100", "Spine2", feet, 0.10 * FWD), ("R hand up 200 fwd 200", "RightHandTip", feet, 0.2 * UP + 0.2 * FWD),
           ("hips side 120", "Hips", feet, 0.12 * RIGHT), ("head fwd 80", "Head", feet, 0.08 * FWD), ("L hand fwd 300", "LeftHandTip", feet, 0.3 * FWD), ("chest back 100", "Spine2", [], -0.1 * FWD),
           ("hips up 50 (nothing pinned)", "Hips", [], 0.05 * UP), ("R foot fwd 200", "RightFoot", ["footL"], 0.2 * FWD + 0.1 * UP), ("R hand back to rest-ish", "RightHandTip", feet, -0.2 * UP - 0.2 * FWD)]
    for lab, dname, parts, off in seq:
        dj = B.j(dname); a = R.read_pose()[0].P[dj].copy()
        r = drag(dname, lin(a, a + off * K, 60), pins=pins_of(parts, dj=dj), keepP=False)
        rows.append(dict(drag=lab, first_moves_jump_mm=[round(x, 2) for x in r["jump"][:3]], first_moves_mouse_mm=[round(x, 2) for x in r["mouse"][:3]], first_moves_deg=[round(x, 2) for x in r["deg"][:3]],
                         ratio=dist(np.array(r["jump"]) / np.maximum(r["mouse"], 1e-9)), n_pops=len(pops(r)), pops=pops(r)[:3], release_jump_joints_mm=round(r["release_jump_joints_mm"], 3), miss=round(r["miss"][-1], 2)))
        log("CHANGE", json.dumps(rows[-1]))
    RES["change"] = rows


def t_touch():
    """do no harm through the world API (step): touch, cancel, repeat"""
    rows = []; feet = ["footL", "footR"]
    for dname, parts in [("RightHandTip", []), ("RightHandTip", ["hips"]), ("Hips", feet), ("Head", feet), ("LeftFoot", [])]:
        reset(); dj = B.j(dname); Xs = mesh_world(); pw = R.to_world(R.read_pose()[0].P[dj])
        r = drag(dname, [R.read_pose()[0].P[dj].copy()] * 6, pins=pins_of(parts, dj=dj), tw=True)
        rows.append(dict(test="touch (step API)", dragged=dname, pins=parts, mesh_after_mm=round(mmax(mesh_world(), Xs), 6), touch=r.get("release", {}).get("touch")))
        reset(); a = R.read_pose()[0].P[dj].copy(); items = R.plan(MODE); snap = R.snapshot([it[0] for it in items]); Xs = mesh_world()
        r = drag(dname, smooth_path(a, a + (0.2 * FWD + 0.1 * UP) * K, 40), pins=pins_of(parts, dj=dj), release=False); R.restore(snap); R.clear_base(); R.vl.update()
        rows.append(dict(test="cancel", dragged=dname, mesh_after_mm=round(mmax(mesh_world(), Xs), 6)))
        out = []
        for rep in range(3):
            reset(); a = R.read_pose()[0].P[dj].copy(); q, _ = p_erratic(a, np.random.default_rng(3), 120, 0.3, jump_p=0.03)
            drag(dname, q, pins=pins_of(parts, dj=dj)); out.append(mesh_world())
        rows.append(dict(test="repeat erratic 120 moves x3", dragged=dname, rep2_mm=round(mmax(out[1], out[0]), 6), rep3_mm=round(mmax(out[2], out[0]), 6)))
        log("TOUCH", json.dumps(rows[-3:]))
    RES["touch"] = rows


def t_oldeq():
    """old solver (press_e+): rig joints after every move and after release for a few drags; written to npz for a comparison across code versions"""
    arr = {}; feet = ["footL", "footR"]; tip = B.p("RightHandTip")
    cases = [("s1", "RightHandTip", ["hips"], tip + 0.3 * UP + 0.3 * FWD), ("s6", "RightHandTip", [], tip + 0.212 * RIGHT + 0.212 * UP + 0.3 * FWD), ("e2", "Hips", feet, B.p("Hips") - 0.12 * UP + 0.06 * FWD),
             ("s7", "RightFoot", ["footL"], B.p("RightFoot") + 0.25 * UP + 0.4 * FWD), ("n9", "LeftHandTip", feet, B.p("RightLeg") + 0.12 * FWD)]
    for sol in ("old", "puppet"):
        for lab, dname, parts, X in cases:
            reset(); dj = B.j(dname); a = R.read_pose()[0].P[dj].copy()
            r = drag(dname, smooth_path(a, np.asarray(X), 40), pins=pins_of(parts, dj=dj), sol=sol, keepP=True)
            arr["%s|%s|moves" % (sol, lab)] = np.array(r["_Pl"]) / K; arr["%s|%s|release" % (sol, lab)] = r["_P1"] / K; arr["%s|%s|mesh" % (sol, lab)] = mesh_world()
            log("OLDEQ", sol, lab, "miss", round(r["miss"][-1], 3))
    np.savez_compressed(os.path.join(OUT, "oldeq_%s_%s.npz" % (KIND, TAG)), **arr)


def t_s8n6():
    """S8 (Rigify) and N6 (plain) with matched targets: the targets of S8 are taken from a fixed start pose file (pose basis JSON) so both code versions get the same targets."""
    rows = []; feet = ["footL", "footR"]
    pose_file = OPT.get("posefile")
    def save_basis(fn):
        d = {}
        for c in [it[0] for it in R.plan(MODE)] + [R.map["translate"]["control"]]:
            pb = R.ob.pose.bones[c]; d[c] = dict(loc=list(pb.location), q=list(pb.rotation_quaternion), e=list(pb.rotation_euler), s=list(pb.scale), mode=pb.rotation_mode)
        json.dump(d, open(fn, "w"))
    def load_basis(fn):
        d = json.load(open(fn))
        for c, v in d.items():
            pb = R.ob.pose.bones[c]; pb.location = v["loc"]; pb.rotation_quaternion = v["q"]; pb.rotation_euler = v["e"]; pb.scale = v["s"]
        R.vl.update()
    steps = SC.s8_steps(B)
    for sol in ("puppet", "old"):
        reset()
        for k, stp in enumerate(steps):
            fn = os.path.join(OUT, "s8_%s_%s_step%d.json" % (KIND, sol, k))
            if pose_file and k >= 1:   # start every step from the pose the reference code version left
                load_basis(os.path.join(pose_file, "s8_%s_%s_step%d.json" % (KIND, sol, k)))
            else: save_basis(fn)
            ps = R.read_pose()[0]; lab, dname, tgt, parts, orient = stp(ps)
            dj = B.j(dname); a = ps.P[dj].copy()
            r = drag(dname, smooth_path(a, np.asarray(tgt), 40), pins=pins_of(parts, orient, dj=dj), sol=sol, keepP=True)
            rows.append(dict(scenario="S8", solver=sol, step=lab, miss_mm=round(float(np.linalg.norm(r["_P1"][dj] - tgt) / K * 1e3), 2), target_from_start_mm=round(float(np.linalg.norm(tgt - a) / K * 1e3), 1),
                             start_from_file=bool(pose_file and k >= 1), n_pops=len(pops(r)), max_ratio=round(float(np.max(np.array(r["jump"]) / np.maximum(r["mouse"], 1e-9))), 2), slip=round(max(r["slip"]), 3)))
            log("S8", json.dumps(rows[-1]))
            if lab.startswith("3b") and sol == "puppet": CAPS["s8_3b"] = dict(X=mesh_world(), P=r["_P1"] / K, target=np.asarray(tgt) / K)
            if not (pose_file and k >= 1) and k + 1 < len(steps): save_basis(os.path.join(OUT, "s8_%s_%s_step%d.json" % (KIND, sol, k + 1)))
    # N6: feet pinned, chest back 120 down 80; and a sweep of the same direction 40..200 mm
    for sol in ("puppet", "old"):
        for dd in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
            reset(); dj = B.j("Spine2"); a = R.read_pose()[0].P[dj].copy(); X = a + dd * (-0.12 * FWD - 0.08 * UP) * K
            r = drag("Spine2", smooth_path(a, X, 40), pins=pins_of(feet, dj=dj), sol=sol, keepP=True)
            rows.append(dict(scenario="N6", solver=sol, scale=dd, target_mm=round(float(np.linalg.norm(X - a) / K * 1e3), 1), miss_mm=round(float(np.linalg.norm(r["_P1"][dj] - X) / K * 1e3), 2),
                             miss_before_release=round(r["miss"][-1], 2), participation=r["part"][-1], slip=round(max(r["slip"]), 3)))
            log("N6", json.dumps(rows[-1]))
    RES["s8n6"] = rows


def t_pics():
    """captures for picture sheets: posed meshes during drags"""
    feet = ["footL", "footR"]; tip = B.p("RightHandTip")
    shots = [("hand overhead, feet pinned", "RightHandTip", feet, tip + 0.75 * UP + 0.25 * FWD + 0.1 * LEFT), ("hand low across, feet pinned (N1)", "RightHandTip", feet, tip + 0.35 * FWD - 0.70 * UP + 0.25 * LEFT),
             ("L hand to R knee, feet pinned (N9)", "LeftHandTip", feet, B.p("RightLeg") + 0.12 * FWD), ("hips down 300, feet pinned", "Hips", feet, B.p("Hips") - 0.30 * UP + 0.05 * FWD),
             ("chest back 150, feet pinned", "Spine2", feet, B.p("Spine2") - 0.15 * FWD - 0.05 * UP), ("kick L foot fwd 400 up 400, R foot pinned", "LeftFoot", ["footR"], B.p("LeftFoot") + 0.4 * FWD + 0.4 * UP),
             ("elbow up 250, feet pinned", "RightForeArm", feet, B.p("RightForeArm") + 0.25 * UP + 0.1 * FWD), ("hand behind back, feet pinned", "RightHandTip", feet, tip - 0.25 * FWD + 0.1 * LEFT + 0.1 * UP),
             ("knee up 300, R foot pinned", "LeftLeg", ["footR"], B.p("LeftLeg") + 0.3 * UP + 0.2 * FWD), ("head turned: head fwd+right 200, feet pinned", "Head", feet, B.p("Head") + 0.15 * FWD + 0.15 * RIGHT),
             ("hips side 300, feet pinned", "Hips", feet, B.p("Hips") + 0.3 * RIGHT), ("hand far fwd, hips pinned (out of reach)", "RightHandTip", ["hips"], tip + 0.9 * FWD + 0.4 * UP)]
    info = []
    for i, (lab, dname, parts, X) in enumerate(shots):
        reset(); dj = B.j(dname); a = R.read_pose()[0].P[dj].copy(); X0 = mesh_world(); P0, D0 = R.joint_world()
        r = drag(dname, smooth_path(a, np.asarray(X), 50), pins=pins_of(parts, dj=dj))
        P1, D1 = R.joint_world()
        # anatomy checks: elbow / knee hinge plane, forearm twist vs hand, shoulder shrug
        def twist(par, ch):   # rotation of child against parent about the child's bone axis (deg)
            Rr = D1[B.j(par)].T @ D1[B.j(ch)]; Rr0 = D0[B.j(par)].T @ D0[B.j(ch)]; Rd = Rr0.T @ Rr
            q = Rd; ang = math.degrees(math.atan2(q[0, 2] - q[2, 0], q[0, 0] + q[2, 2]))   # about local y
            return round(ang, 1)
        sh_up = {n: round(float((P1[B.j(n)] - P0[B.j(n)]) @ UP / K * 1e3 - (P1[B.j("Spine2")] - P0[B.j("Spine2")]) @ UP / K * 1e3), 1) for n in ("RightArm", "LeftArm")}
        info.append(dict(i=i, shot=lab, miss=round(r["miss"][-1], 1), twist_hand_vs_forearm_R=twist("RightForeArm", "RightHand"), twist_hand_vs_forearm_L=twist("LeftForeArm", "LeftHand"),
                         twist_forearm_vs_upper_R=twist("RightArm", "RightForeArm"), twist_shin_vs_thigh_L=twist("LeftUpLeg", "LeftLeg"), twist_shin_vs_thigh_R=twist("RightUpLeg", "RightLeg"),
                         shoulder_rise_vs_chest_mm=sh_up, n_pops=len(pops(r))))
        CAPS["pose%02d" % i] = dict(X0=X0, X1=mesh_world(), P0=P0 / K, P1=P1 / K, target=np.asarray(X) / K, lab=lab)
        log("PICS", json.dumps(info[-1]))
    RES["pics"] = info


def swivel(P, s, e, w):
    s, e, w = P[B.j(s)], P[B.j(e)], P[B.j(w)]; ax = unit(w - s); v = (e - s) - ((e - s) @ ax) * ax
    return v / max(np.linalg.norm(v), 1e-12)


def t_revisit():
    """reproduce one feel case/path and look at the revisit pairs: which joints differ, elbow/knee swivel difference, meshes for a picture. opt: case=<label prefix> path=<name> sol=..."""
    rows = []
    for ci, (lab, dname, parts, box, dirv) in enumerate(feel_cases()):
        if not lab.startswith(OPT.get("case", "hand | 2 pins feet")): continue
        dj = B.j(dname); names = ["erratic", "flick", "jumps", "slow"]; pi = names.index(OPT.get("path", "erratic"))
        reset(); a = R.read_pose()[0].P[dj].copy(); pname, path, labs, pairs = feel_paths(a, box, dirv, 100 + ci)[pi]
        allm = sorted(set([i for i, j in pairs] + [j for i, j in pairs]))
        r = drag(dname, path, pins=pins_of(parts, dj=dj), labels=labs, keepP=True, cap_moves=allm, sol=OPT.get("sol", "puppet"))
        for i, j in pairs:
            Pi, Pj = r["_Pl"][i], r["_Pl"][j]; d = np.linalg.norm(Pj - Pi, axis=1) / K * 1e3; top = np.argsort(-d)[:5]
            sw = {}
            for side in ("Right", "Left"):
                a1 = swivel(Pi, side + "Arm", side + "ForeArm", side + "Hand"); a2 = swivel(Pj, side + "Arm", side + "ForeArm", side + "Hand")
                sw[side + " elbow swivel deg"] = round(math.degrees(math.acos(float(np.clip(a1 @ a2, -1, 1)))), 2)
                a1 = swivel(Pi, side + "UpLeg", side + "Leg", side + "Foot"); a2 = swivel(Pj, side + "UpLeg", side + "Leg", side + "Foot")
                sw[side + " knee swivel deg"] = round(math.degrees(math.acos(float(np.clip(a1 @ a2, -1, 1)))), 2)
            rows.append(dict(case=lab, path=pname, i=i, j=j, worst=[(S.names[k], round(float(d[k]), 2)) for k in top], swivel=sw, target_same_mm=round(float(np.linalg.norm(np.asarray(path[i]) - np.asarray(path[j])) / K * 1e3), 4),
                             miss_i=round(r["miss"][i], 2), miss_j=round(r["miss"][j], 2), stage_i=r["stage"][i], stage_j=r["stage"][j]))
            log("REVISIT", json.dumps(rows[-1]))
        i, j = max(pairs, key=lambda p: jmax(r["_Pl"][p[1]], r["_Pl"][p[0]]))
        CAPS["revisit_%s" % OPT.get("sol", "puppet")] = dict(X0=r["_capt"][i][0], X1=r["_capt"][j][0], P0=r["_capt"][i][1], P1=r["_capt"][j][1], target=np.asarray(path[j]) / K, lab="%s %s move %d vs %d" % (lab, pname, i, j))
    RES["revisit"] = rows


def t_knee():
    """knee drags: knee flexion (deg between thigh and shin), foot below/ahead of the knee, per-move foot swing; puppet, puppet without carry, old"""
    rows = []
    def flex(P):
        t = P[B.j("LeftLeg")] - P[B.j("LeftUpLeg")]; s = P[B.j("LeftFoot")] - P[B.j("LeftLeg")]
        return math.degrees(math.acos(float(np.clip(unit(t) @ unit(s), -1, 1))))
    for sol in ("puppet", "nocarry", "old"):
        for lab, off in [("knee up 300 fwd 200", 0.3 * UP + 0.2 * FWD), ("knee up 150 fwd 150", 0.15 * UP + 0.15 * FWD), ("knee fwd 250", 0.25 * FWD)]:
            reset(); dj = B.j("LeftLeg"); a = R.read_pose()[0].P[dj].copy(); P0 = R.joint_world()[0]; Xr = mesh_world()
            r = drag("LeftLeg", smooth_path(a, a + off * K, 50) + lin(a + off * K, a + off * K + 0.02 * K * RIGHT, 100), pins=pins_of(["footR"], dj=dj), sol=sol, keepP=True, cap=(sol == "puppet" and lab.startswith("knee up 300")))
            P = r["_Pl"][49]; fk = P[B.j("LeftFoot")] - P[dj]
            fsw = [float(np.linalg.norm(r["_Pl"][k][B.j("LeftToeTip")] - r["_Pl"][k - 1][B.j("LeftToeTip")]) / K * 1e3) for k in range(51, 150)]
            rows.append(dict(solver=sol, case=lab, knee_flex_rest=round(flex(P0), 1), knee_flex_end=round(flex(P), 1), foot_below_knee_mm=round(float(-(fk @ UP)) / K * 1e3, 1), foot_ahead_of_knee_mm=round(float(fk @ FWD) / K * 1e3, 1),
                             miss=round(r["miss"][49], 2), n_pops=len(pops(r)), creep_toe_step_mm=dist(fsw), worst_pop=(max(pops(r), key=lambda p: p["jump_mm"]) if pops(r) else None)))
            log("KNEE", json.dumps(rows[-1]))
            if sol in ("puppet", "old") and lab.startswith("knee up 300"): CAPS["knee_%s" % sol] = dict(X0=Xr, X1=mesh_world(), P0=P0 / K, P1=r["_P1"] / K, target=(a + off * K) / K)
    RES["knee"] = rows


def t_reachpic():
    """the slow sweep through the limb reach (as t_reach, nothing pinned): meshes at the move with the largest joint jump and the move before"""
    sh = B.p("RightArm"); chain = ["RightArm", "RightForeArm", "RightHand", "RightHandTip"]
    Lr = sum(float(np.linalg.norm(B.p(chain[i + 1]) - B.p(chain[i]))) for i in range(3)) / K; u = unit(FWD + 0.3 * UP + 0.4 * RIGHT)
    reset(); dj = B.j("RightHandTip"); a = R.read_pose()[0].P[dj].copy(); X0 = sh + u * (Lr - 0.06) * K; X1 = sh + u * (Lr + 0.10) * K
    path = smooth_path(a, X0, 30) + lin(X0, X1, 320)
    r = drag("RightHandTip", path, keepP=True, release=True); k = int(np.argmax(r["jump"][30:])) + 30
    reset(); r2 = drag("RightHandTip", path, keepP=True, cap_moves=(k - 1, k))
    CAPS["reach_pop"] = dict(X0=r2["_capt"][k - 1][0], X1=r2["_capt"][k][0], P0=r2["_capt"][k - 1][1], P1=r2["_capt"][k][1], target=np.asarray(path[k]) / K)
    RES["reachpic"] = dict(move=k, jump_mm=r["jump"][k], mouse_mm=r["mouse"][k], deg=r["deg"][k], joint=r["jumpj"][k], part=r["part"][k - 1:k + 2], miss=r["miss"][k - 1:k + 2])
    log("REACHPIC", json.dumps(RES["reachpic"]))


def t_dbg():
    """V52: per move trace of the reach sweep (solver or rig): shortfalls, shares, joints that move"""
    sh = B.p("RightArm"); chain = ["RightArm", "RightForeArm", "RightHand", "RightHandTip"]
    Lr = sum(float(np.linalg.norm(B.p(chain[i + 1]) - B.p(chain[i]))) for i in range(3)) / K; u = unit(FWD + 0.3 * UP + 0.4 * RIGHT)
    parts = OPT.get("parts", "hips").split(",") if OPT.get("parts", "hips") else []
    try: log("LIMBCHAINS", [(S.names[a][-9:], S.names[b][-9:], S.names[c][-9:], round(L / K * 1e3)) for a, b, c, L in SOL["puppet"].limb_chains])
    except Exception as e_: log("LIMBCHAINS err", e_)
    log("LIMBS", list(R.limbs.keys()), "hinge joints:", [S.names[j][-12:] for j in S.dof_joints if S.is_hinge[j]], "chains", [tuple(S.names[x][-10:] for x in c) for c in SOL["puppet"].inner(-1).swivel_chains], "reach", {S.names[k][-8:]: (S.names[v[0]][-8:], round(v[1], 1)) for k, v in SOL["puppet"].inner(-1).reach.items()})
    for side in ("Right", "Left"):
        for ch in (("Arm", "ForeArm", "Hand"), ("UpLeg", "Leg", "Foot")):
            a_, b_, c_ = [B.p(side + n) for n in ch]; Lc = np.linalg.norm(b_ - a_) + np.linalg.norm(c_ - b_); log("CHAIN", side, ch[0], "D/L at rest = %.4f" % (np.linalg.norm(c_ - a_) / Lc), "L=%.0f mm" % (Lc / K * 1e3))
    reset(); dj = B.j("RightHandTip"); a = R.read_pose()[0].P[dj].copy(); X0 = sh + u * (Lr - 0.06) * K; X1 = sh + u * (Lr + 0.10) * K
    path = smooth_path(a, X0, 30) + lin(X0, X1, 320)
    r = drag("RightHandTip", path, pins=pins_of(parts, dj=dj), keepP=True, release=False)
    Pl = r["_Pl"]; names = ["RightShoulder", "RightArm", "RightForeArm", "RightHand", "Spine1", "Spine2", "Hips"]
    for k in range(int(OPT.get("k0", 150)), int(OPT.get("k1", 175))):
        dm = {n: round(float(np.linalg.norm(Pl[k][B.j(n)] - Pl[k - 1][B.j(n)]) / K * 1e3), 2) for n in names}
        proj = float((Pl[k][dj] - sh) @ u / K * 1e3 - Lr * 1e3)
        log("DBG", k, "t=%.1f" % (float((np.asarray(path[k]) - sh) @ u / K * 1e3 - Lr * 1e3)), "hand=%.1f" % proj, "miss=%.2f" % r["miss"][k], "deg=%.2f %s" % (r["deg"][k], r["degj"][k][-8:]), "part", r["part"][k], dm)
    RES["dbg"] = 1


def t_trace():
    """V52: per move trace of one feel case/path: case=<label prefix> path=<name> k0= k1="""
    for ci, (lab, dname, parts, box, dirv) in enumerate(feel_cases()):
        if not lab.startswith(OPT.get("case", "hand | 2 pins feet")): continue
        dj = B.j(dname); names = ["erratic", "flick", "jumps", "slow"]; pi = names.index(OPT.get("path", "erratic"))
        reset(); a = R.read_pose()[0].P[dj].copy(); pname, path, labs, pairs = feel_paths(a, box, dirv, 100 + ci)[pi]
        import solve_puppet as SPm; SPm.DEBUG_LOG = []
        r = drag(dname, path, pins=pins_of(parts, dj=dj), labels=labs, keepP=True)
        sol = SOL["puppet"]; dl = SPm.DEBUG_LOG; SPm.DEBUG_LOG = None
        for k in range(int(OPT.get("k0", 0)), min(int(OPT.get("k1", 40)), len(path))):
            if r.get("dl"):
                for x in dl[(r["dl"][k - 1] if k else 0):r["dl"][k]]: log("TRS", k, json.dumps(x))
            log("TR", k, labs[k], "mouse %.1f" % r["mouse"][k], "jump %.1f %s" % (r["jump"][k], r["jumpj"][k][-9:]), "deg %.1f %s" % (r["deg"][k], r["degj"][k][-9:]), "miss %.1f" % r["miss"][k], "stage", r["stage"][k], "part", r["part"][k])
    RES["trace"] = 1


def t_leak():
    """V52: does the trunk move when the dragged limb can reach? displacement (mm) of trunk joints after a drag inside reach, and the miss"""
    feet = ["footL", "footR"]; rows = []
    cases = [("hand fwd 100 down 100", "RightHandTip", [], 0.1 * FWD - 0.1 * UP), ("hand fwd 150 up 150 feet", "RightHandTip", feet, 0.15 * FWD + 0.15 * UP), ("hand across 200", "RightHandTip", [], 0.2 * LEFT + 0.1 * FWD),
             ("foot fwd 200 up 100", "LeftFoot", ["footR"], 0.2 * FWD + 0.1 * UP), ("elbow up 100", "RightForeArm", feet, 0.1 * UP), ("hand fwd 200 up 100 (edge)", "RightHandTip", feet, 0.2 * FWD + 0.1 * UP),
             ("hand fwd 200 up 100 feet", "RightHandTip", [], 0.2 * FWD + 0.1 * UP), ("hand fwd 330 (beyond)", "RightHandTip", feet, 0.33 * FWD)]
    for lab, dname, parts, off in cases:
        reset(); dj = B.j(dname); a = R.read_pose()[0].P[dj].copy(); P0 = R.read_pose()[0].P.copy()
        r = drag(dname, smooth_path(a, a + off * K, 40), pins=pins_of(parts, dj=dj), keepP=True, release=False)
        P1 = r["_Plast"]; d = np.linalg.norm(P1 - P0, axis=1) / K * 1e3
        row = dict(case=lab, miss_mm=round(r["miss"][-1], 2), hips=round(float(d[B.j("Hips")]), 2), spine2=round(float(d[B.j("Spine2")]), 2), head=round(float(d[B.j("Head")]), 2), clav_arm=round(float(d[B.j("RightArm")]), 2), pops=len(pops(r)), part=r["part"][-1])
        rows.append(row); log("LEAK", json.dumps(row))
    RES["leak"] = rows


def t_budget():
    """V52: anytime step(): one call with a jump of 100-600 mm, then settle() calls until done. Per call time, the shown poses (valid intermediate?), the settled pose against 40 small moves to the same target"""
    feet = ["footL", "footR"]; rows = []
    cases = [("hand | feet", "RightHandTip", feet, unit(FWD + 0.5 * UP)), ("hips | feet", "Hips", feet, unit(-UP + 0.5 * FWD)), ("foot | other foot", "LeftFoot", ["footR"], unit(FWD + UP)), ("hand | 0 pins", "RightHandTip", [], unit(UP + RIGHT)),
             ("head | feet", "Head", feet, unit(FWD + RIGHT)), ("chest | feet", "Spine2", feet, unit(FWD))]
    for lab, dname, parts, dirv in cases:
        if not want(lab): continue
        dj = B.j(dname)
        for L in (100, 200, 300, 450, 600):
            reset(); a = R.read_pose()[0].P[dj].copy(); X = a + dirv * L * 1e-3 * K
            pose = R.read_pose()[0]; sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pins_of(parts, dj=dj), locks=[], authored=False)
            Pprev = R.joint_world()[0]; Dprev = None; ms = []; shown = []; ratios = []
            t0 = time.perf_counter(); sess.step(R.to_world(X)); ms.append((time.perf_counter() - t0) * 1e3); first_pend = sess.pending
            P1 = R.joint_world()[0]; d = np.linalg.norm(P1 - Pprev, axis=1) / K * 1e3; dd = d[dj]; d[dj] = 0; ratios.append(float(d.max() / max(dd, 1.0))); Pprev = P1; n = 0
            while sess.pending and n < 400:
                t0 = time.perf_counter(); sess.settle(); ms.append((time.perf_counter() - t0) * 1e3); n += 1
                P1 = R.joint_world()[0]; d = np.linalg.norm(P1 - Pprev, axis=1) / K * 1e3; dd = d[dj]; d[dj] = 0; ratios.append(float(d.max() / max(dd, 1.0))); Pprev = P1
            Pset = R.joint_world()[0]; miss1 = float(np.linalg.norm(Pset[dj] - X) / K * 1e3); sess.release(); Pf = R.joint_world()[0]
            # the same target by 40 small moves
            reset(); r40 = drag(dname, smooth_path(a, X, 40), pins=pins_of(parts, dj=dj), release=False); P40 = r40["_Plast"]; r40["_sess"].release()
            row = dict(case=lab, jump_mm=L, first_call_ms=round(ms[0], 1), pending_after_first=bool(first_pend), settle_calls=n, settle_ms_max=round(max(ms[1:] or [0]), 1), all_calls_max_ms=round(max(ms), 1), total_ms=round(sum(ms), 1),
                       worst_shown_ratio=round(max(ratios), 2), settled_vs_40moves_mm=round(jmax(Pset, P40), 3), miss_settled_mm=round(miss1, 2), miss_40moves_mm=round(r40["miss"][-1], 2), substeps=sess.n_substeps)
            rows.append(row); log("BUDGET", json.dumps(row))
    # flicks: out 400 mm in 4 moves and back, step() each
    for lab, dname, parts, dirv in cases[:3]:
        if not want(lab): continue
        dj = B.j(dname); reset(); a = R.read_pose()[0].P[dj].copy(); pose = R.read_pose()[0]
        sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pins_of(parts, dj=dj), locks=[], authored=False)
        pts = lin(a, a + dirv * 0.4 * K, 4) + lin(a + dirv * 0.4 * K, a, 4); ms = []
        for t in pts:
            t0 = time.perf_counter(); sess.step(R.to_world(t)); ms.append((time.perf_counter() - t0) * 1e3)
        n = 0
        while sess.pending and n < 400: sess.settle(); n += 1
        Pb = R.joint_world()[0]; P0 = pose.P; sess.release()
        row = dict(case=lab, test="flick out 400 mm in 4 moves and back in 4", step_ms=[round(x, 1) for x in ms], max_ms=round(max(ms), 1), back_vs_press_mm=round(jmax(Pb, P0), 3), settle_calls_after=n)
        rows.append(row); log("BUDGET", json.dumps(row))
    RES["budget"] = rows


def t_still():
    """V52: mouse still for 50 calls (change per call after the first settled call), creep 0.2 mm x 100 jitter; step() API then settle"""
    feet = ["footL", "footR"]; rows = []
    cases = [("hand far | hips", "RightHandTip", ["hips"], B.p("RightHandTip") + 0.9 * FWD + 0.4 * UP), ("hand far | feet", "RightHandTip", feet, B.p("RightHandTip") + 1.0 * UP + 0.2 * FWD),
             ("hips far down | feet", "Hips", feet, B.p("Hips") - 0.6 * UP), ("head far | feet", "Head", feet, B.p("Head") + 0.8 * FWD), ("foot far | other foot", "LeftFoot", ["footR"], B.p("LeftFoot") + 0.9 * FWD + 0.5 * UP),
             ("hand in reach | feet", "RightHandTip", feet, B.p("RightHandTip") + 0.2 * FWD + 0.2 * UP), ("chest | feet", "Spine2", feet, B.p("Spine2") + 0.15 * FWD)]
    for lab, dname, parts, X in cases:
        if not want(lab): continue
        dj = B.j(dname); reset(); a = R.read_pose()[0].P[dj].copy(); X = np.asarray(X, float); pose = R.read_pose()[0]
        sess = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pins_of(parts, dj=dj), locks=[], authored=False)
        for t in smooth_path(a, X, 40): sess.step(R.to_world(t))
        n = 0
        while sess.pending and n < 200: sess.settle(); n += 1
        prev = R.joint_world()[0]; still = []
        for k in range(50):
            sess.step(R.to_world(X)); cur = R.joint_world()[0]; still.append(jmax(cur, prev)); prev = cur
        side = unit(np.cross(X - a, UP)) if np.linalg.norm(np.cross(X - a, UP)) > 1e-6 else RIGHT; creep = []; pp_ = prev
        for t in lin(X, X + side * 0.02 * K, 100):
            sess.step(R.to_world(t)); cur = R.joint_world()[0]; d = np.linalg.norm(cur - pp_, axis=1) / K * 1e3; d[dj] = 0; creep.append(float(d.max())); pp_ = cur
        sess.release()
        row = dict(case=lab, still_change_mm=dist(still), still_max_after_first=round(max(still[1:]), 4), creep_nondragged_step_mm=dist(creep), creep_max=round(max(creep), 3))
        rows.append(row); log("STILL", json.dumps(row))
    RES["still"] = rows


def t_toggle52():
    """V52: toggles. (1) pin placed mid-drag, mouse back to the press target: the body against the pin-allowed minimum = a fresh drag at the press pose with the same pin (captured at the same place) to the same target;
    (2) on / off / on / off with the mouse still: drift; (3) toggle on then off: back to the no-toggle pose"""
    feet = ["footL", "footR"]; rows = []; tip = B.p("RightHandTip"); dj = B.j("RightHandTip"); out_ = 0.35 * FWD + 0.35 * UP
    for plab, parts in [("feet pinned", feet), ("nothing pinned", [])]:
        for ptoggle in ("Hips", "LeftHand", "Spine2"):
            reset(); a = R.read_pose()[0].P[dj].copy(); P0 = R.joint_world()[0]; near = a + 0.001 * K * FWD
            path = smooth_path(a, a + out_ * K, 40) + smooth_path(a + out_ * K, near, 40)
            cap = {}
            def ev(sess, nm=ptoggle): cap["P"] = sess.pose.P.copy(); sess.toggle_pin(B.n(nm), "loc")
            r = drag("RightHandTip", path, pins=pins_of(parts, dj=dj), events={40: ev}, keepP=True, release=False)
            Pend = r["_Plast"]; r["_sess"].release()
            # the pin-allowed minimum: fresh drag at the press pose, the extra pin captured where it was placed
            reset(); pose = R.read_pose()[0]
            ps = pins_of(parts, dj=dj) + [dict(joint=B.n(ptoggle), kind="loc", P0=cap["P"])]
            s2 = pp.DragSession(R, SOL["puppet"], MODE, pinned=[]).press(pose.copy(), dj, pin_specs=ps, locks=[], authored=False)
            for t in smooth_path(a, near, 40): s2.move(t)
            s2.write_step(); Pmin = R.joint_world()[0]; s2.release()
            d_ = np.linalg.norm(Pend - P0, axis=1) / K * 1e3; dm = np.linalg.norm(Pmin - P0, axis=1) / K * 1e3
            row = dict(test="mid-drag pin then mouse back to the press target", pins=plab, toggled=ptoggle, body_vs_press_mm=round(float(d_.max()), 2), pin_allowed_minimum_vs_press_mm=round(float(dm.max()), 2),
                       body_vs_pin_allowed_minimum_mm=round(jmax(Pend, Pmin), 3), jump_at_event_mm=round(r["jump"][40], 2), mouse_at_event_mm=round(r["mouse"][40], 2))
            rows.append(row); log("TOG", json.dumps(row))
    # on-off returns to the no-toggle pose
    for plab, parts, X_off in [("feet pinned, in reach", feet, 0.2 * FWD + 0.1 * UP), ("feet pinned, out of reach", feet, 0.35 * FWD + 0.35 * UP), ("nothing pinned, far", [], 1.0 * FWD + 0.3 * UP)]:
        for tn in ("LeftHand", "Hips", "Spine2"):
            reset(); a = R.read_pose()[0].P[dj].copy(); X = a + X_off * K
            r0 = drag("RightHandTip", smooth_path(a, X, 40) + [X] * 3, pins=pins_of(parts, dj=dj), keepP=True, release=False); Pbase = r0["_Plast"]; r0["_sess"].release()
            reset(); a = R.read_pose()[0].P[dj].copy()
            r1 = drag("RightHandTip", smooth_path(a, X, 40) + [X] * 3, pins=pins_of(parts, dj=dj), events={40: lambda s, nm=tn: s.toggle_pin(B.n(nm), "loc"), 41: lambda s, nm=tn: s.toggle_pin(B.n(nm), "loc")}, keepP=True, release=False)
            row = dict(test="toggle on then off, mouse still", case=plab, toggled=tn, vs_no_toggle_mm=round(jmax(r1["_Plast"], Pbase), 3), jump_on_mm=round(r1["jump"][40], 3), jump_off_mm=round(r1["jump"][41], 3)); r1["_sess"].release()
            rows.append(row); log("TOG", json.dumps(row))
    RES["toggle52"] = rows


def t_walk():
    """V52: random walk with reversals, 2000 moves (mouse steps 0.2-40 mm, 8 % reversals, 0.5 % jumps), all eight dragged joints x 0 / 1 / 2 / 4 pins, through the rig (move API). Raw arrays per run for distributions."""
    feet = ["footL", "footR"]
    joints = [("hand", "RightHandTip", 0.4, FWD), ("elbow", "RightForeArm", 0.3, UP), ("foot", "LeftFoot", 0.35, FWD), ("knee", "LeftLeg", 0.25, FWD), ("hips", "Hips", 0.2, -UP), ("chest", "Spine2", 0.2, FWD), ("head", "Head", 0.2, FWD), ("shoulder", "RightArm", 0.15, UP)]
    pinsets = {0: [], 1: ["hips"], 2: feet, 4: ["hips", "handL"] + feet}
    n_moves = int(OPT.get("n", 2000))
    for ji, (jl, dname, box, dirv) in enumerate(joints):
        for npins, parts in pinsets.items():
            lab = "%s | %d pins" % (jl, npins)
            if not want(lab): continue
            dj = B.j(dname)
            if npins == 1 and dname == "Hips": parts = ["handL"]
            reset(); a = R.read_pose()[0].P[dj].copy(); rng = np.random.default_rng(900 + 10 * ji + npins)
            pts, labs = p_erratic(a, rng, 20, box, jump_p=0.0); ck = 19; pairs = []
            while len(pts) < n_moves:
                q, l2 = p_erratic(pts[-1], rng, 380, box, jump_p=0.005); pts += q; labs += l2
                pts += lin(pts[-1], pts[ck], 20); labs += ["back"] * 20; pairs.append((ck, len(pts) - 1))
            r = drag(dname, pts, pins=pins_of(parts, dj=dj), labels=labs, keepP=True, release=True)
            ret = [dict(at=j, rig_mm=round(jmax(r["_Pl"][j], r["_Pl"][ck]), 3)) for _, j in pairs]
            RAW["%s|walk" % lab] = dict(mouse=np.array(r["mouse"]), jump=np.array(r["jump"]), deg=np.array(r["deg"]), slip=np.array(r["slip"]), gap=np.array(r["gap"]), ms=np.array(r["ms"]), miss=np.array(r["miss"]), revisit=np.array([x["rig_mm"] for x in ret]), jumpj=np.array(r["jumpj"]))
            row = dict(case=lab, revisits=ret, **summary(r)); RES.setdefault("walk", []).append(row)
            log("WALK", json.dumps({k: v for k, v in row.items() if k not in ("pops",)})[:700])


def t_toggpic():
    """V52 picture: far out of reach, feet pinned, mouse still, 10 toggles of the left hand pin: the body before the first toggle and after the tenth"""
    feet = ["footL", "footR"]; dj = B.j("RightHandTip"); reset(); a = R.read_pose()[0].P[dj].copy(); X = a + (1.0 * FWD + 0.3 * UP) * K
    path = smooth_path(a, X, 40) + [X] * 21
    r = drag("RightHandTip", path, pins=pins_of(feet, dj=dj), events={41 + k: (lambda s: s.toggle_pin(B.n("LeftHand"), "loc")) for k in range(10)}, keepP=True, release=False, cap_moves=(40, 60))
    CAPS["toggle_still"] = dict(X0=r["_capt"][40][0], X1=r["_capt"][60][0], P0=r["_capt"][40][1], P1=r["_capt"][60][1], target=X / K, lab="toggle x10, mouse still")
    r["_sess"].release(); RES["toggpic"] = dict(drift=round(jmax(r["_Pl"][60], r["_Pl"][40]), 3))
    # same-mouse-point detour (revisit) picture: hand, feet pinned, in reach: direct vs via out of reach vs via the other side (path test captures hips | far; this one is the plain 'in reach' foot / hand case)
    RES["toggpic"]["note"] = "caps toggle_still"


def t_cross():
    """V52: the reach limit crossed at mouse steps of 0.5, 2.5 and 6 mm (hand out along u from 60 mm inside to 100 mm outside, 3 directions, 0 / hips / feet pinned): worst non-dragged change per move and worst turn"""
    feet = ["footL", "footR"]; sh = B.p("RightArm"); chain = ["RightArm", "RightForeArm", "RightHand", "RightHandTip"]
    Lr = sum(float(np.linalg.norm(B.p(chain[i + 1]) - B.p(chain[i]))) for i in range(3)) / K; rows = []
    dirs = [("fwd+up+out", unit(FWD + 0.3 * UP + 0.4 * RIGHT)), ("fwd+up", unit(FWD + 0.3 * UP)), ("out+up", unit(RIGHT + 0.5 * UP))]
    for plab, parts in [("0 pins", []), ("hips", ["hips"]), ("feet", feet)]:
        for dl, u in dirs:
            for step in (0.5, 2.5, 6.0):
                reset(); dj = B.j("RightHandTip"); a = R.read_pose()[0].P[dj].copy(); X0 = sh + u * (Lr - 0.06) * K; n = int(round(160.0 / step))
                path = smooth_path(a, X0, 30) + [X0 + u * (k * step) * 1e-3 * K for k in range(1, n + 1)]
                r = drag("RightHandTip", path, pins=pins_of(parts, dj=dj), keepP=True, release=False, sol=OPT.get("sol", "puppet")); r["_sess"].release()
                m = np.array(r["mouse"][30:]); j = np.array(r["jump"][30:]); dg = np.array(r["deg"][30:])
                if OPT.get("verbose"):
                    for k_ in range(30, len(r["mouse"])):
                        if r["jump"][k_] > 8 or r["deg"][k_] > 4: log("CROSSV", plab, dl, step, k_, "mouse %.1f" % r["mouse"][k_], "jump %.1f %s" % (r["jump"][k_], r["jumpj"][k_][-9:]), "deg %.1f %s" % (r["deg"][k_], r["degj"][k_][-9:]), "miss %.1f" % r["miss"][k_], r["stage"][k_], r["part"][k_])
                bad = (j > np.maximum(5 * m, 3.0)) | (dg > 4.0)
                rows.append(dict(pins=plab, direction=dl, step_mm=step, worst_jump_mm=round(float(j.max()), 2), worst_jump_over_mouse=round(float((j / np.maximum(m, 1e-9)).max()), 2), worst_turn_deg=round(float(dg.max()), 2), bad_moves=int(bad.sum()), moves=len(m), max_miss_mm=round(float(max(r["miss"][30:])), 2)))
                log("CROSS", json.dumps(rows[-1]))
    RES["cross"] = rows


T = dict(cross=t_cross, toggpic=t_toggpic, walk=t_walk, budget=t_budget, still=t_still, toggle52=t_toggle52, trace=t_trace, leak=t_leak, dbg=t_dbg, knee=t_knee, reachpic=t_reachpic, revisit=t_revisit, feel=t_feel, long=t_long, valley=t_valley, path=t_path, rebase=t_rebase, stress=t_stress, reach=t_reach, carry=t_carry, change=t_change, touch=t_touch, oldeq=t_oldeq, s8n6=t_s8n6, pics=t_pics)
for t in TESTS:
    t0 = time.time()
    try: T[t]()
    except Exception as e:
        import traceback; traceback.print_exc(); RES.setdefault("errors", []).append("%s: %r" % (t, e))
    RES.setdefault("seconds", {})[t] = round(time.time() - t0, 1)
json.dump(RES, open(os.path.join(OUT, "rv51_%s_%s.json" % (KIND, TAG)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else (int(o) if isinstance(o, np.integer) else str(o)))
if RAW:
    np.savez_compressed(os.path.join(OUT, "raw_%s_%s.npz" % (KIND, TAG)), **{"%s##%s" % (k, f): v for k, d in RAW.items() for f, v in d.items()})
if CAPS:
    arr = {}
    for key, c in CAPS.items():
        for f_, v in c.items():
            if f_ == "lab": continue
            arr["%s|%s" % (key, f_)] = np.asarray(v, np.float32)
    arr["FACES"] = FACES if FACES is not None else np.zeros((0, 3), int); arr["parent"] = S.parent; arr["names"] = np.array(S.names)
    np.savez_compressed(os.path.join(OUT, "caps_%s_%s.npz" % (KIND, TAG)), **arr)
    json.dump({k: c.get("lab", k) for k, c in CAPS.items()}, open(os.path.join(OUT, "caps_%s_%s.json" % (KIND, TAG)), "w"))
log("DONE")
