"""KIT REVIEW prelude copied from trunk_rv.py (own script, blind cases): waist (item 2), torso twist and the grab point (item 3), knee (item 4) on any biped of the round.
Every case: press on the rest pose (reset), the mouse moves in 5 mm samples along a straight line (or arc) through DragSession.move (exact, no budget), then release (written to the rig).
Measured on the solver pose per sample (largest single-sample joint move) and on the rig after release.
bforartists -b <copy.blend> --python trunk_rv.py -- <kind> <out json> [map=<map>] [mode=fk|keep] [only=a,b] [bow=1]"""
import sys, os, json, math
CODE = os.environ["PUPPET_CODE"].replace("\\", "/"); HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (HERE, CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp, scen5 as SC
from skel_gen import rot_angle_deg, log_b
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]; OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a)
MODE = OPT.get("mode", "fk"); ONLY = OPT.get("only")
TMP = os.environ.get("TEMP", ".")
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    mj = plain5.auto_map(arm, meshes)
else: mj = json.load(open(OPT["map"]))
if OPT.get("bow") == "1":   # the builder's bow option: no pelvis hold, group stiffness 30 / 10 / 30 / 300
    mj.setdefault("solver", {}); mj["solver"]["hold_orientation"] = []; mj["solver"]["group_stiffness"] = dict(g2=30, g3=10, g4=30, body=300)
mp = os.path.join(TMP, "map_%d.json" % os.getpid()); json.dump(mj, open(mp, "w"))
R = pp.Rig(mp, TMP); S = R.S; K = R.K; MM = K * 1e-3
nm = dict(SC.NAMES["plain"] if KIND == "plain" else SC.NAMES["rigify"])
if KIND != "plain":
    ix = S.idx; spines = sorted([n for n in ix if n.startswith("spine")]); chest = R.map.get("roles", {}).get("chest")
    if "spine3" not in ix and chest: nm["Spine2"] = chest; nm["Spine1"] = spines[-2] if len(spines) > 1 else spines[0]; nm["Spine"] = spines[0]
J = lambda s: S.idx[nm[s]]
UP = np.asarray(R.up, float); FWD = np.asarray(R.fwd, float)
r_ = S.P0[J("RightArm")] - S.P0[J("LeftArm")]; r_ = r_ - (r_ @ UP) * UP; RIGHT = r_ / np.linalg.norm(r_)
SOLV = R.make_solver("puppet")
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for ob in mesh_objs:
        ev = ob.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a); out.append(a.reshape(-1, 3).astype(float))
    return np.concatenate(out)
def reset(): R.clear_animation(); R.reset_pose(MODE); R.vl.update()
def want(n): return ONLY is None or any(n.startswith(x) or x.startswith(n) for x in ONLY.split(","))
def feet(): return [dict(joint=nm[s + "Foot"], kind="both") for s in ("Left", "Right")] + [dict(joint=nm[s + "ToeBase"], kind="loc") for s in ("Left", "Right")]
def hips(): return [dict(joint=nm["Hips"], kind="both")]
def twist_deg(Rm, ax):
    """swing-twist: the signed turn of rotation Rm about the unit axis ax (deg)"""
    w = math.sqrt(max(0.0, 1.0 + np.trace(Rm))) / 2.0; v = np.array([Rm[2, 1] - Rm[1, 2], Rm[0, 2] - Rm[2, 0], Rm[1, 0] - Rm[0, 1]]) / (4.0 * max(w, 1e-9))
    return math.degrees(2.0 * math.atan2(float(v @ ax), w))
SPINE = [s for s in ("Hips", "Spine", "Spine1", "Spine2", "Neck", "Head") if s in nm and nm[s] in S.idx]
rows = {}
def rec(name, **kw):
    rows[name] = kw; print("ROW", name, json.dumps(kw, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)), flush=True)
def line(a, b, step_mm=5.0):
    n = max(1, int(math.ceil(np.linalg.norm(b - a) / MM / step_mm))); return [a + (b - a) * (k + 1) / n for k in range(n)]
def run(dname, pts_fn, pins, grab_fn=None, locks=(), note=None):
    """pts_fn(pose, start point) -> mouse points (puppet units). grab_fn(pose) -> world point of the grab on the bone of dname (or None)"""
    reset(); X0 = mesh(); P_rig0, D_rig0 = R.joint_world(); pose = R.read_pose()[0]; dj = J(dname) if dname in nm else S.idx[dname]
    grab = None; start = pose.P[dj]
    if grab_fn is not None:
        gp = grab_fn(pose); grab = R.grab_from_world(pose, dj, R.to_world(gp)); start = gp
    kwg = dict(grab=grab) if grab is not None else {}
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=list(pins), locks=list(locks), authored=False, **kwg)
    pts = pts_fn(pose, start); Pprev = pose.P.copy(); big = 0.0; bigj = ""
    for t in pts:
        p = sess.move(t); d = np.linalg.norm(p.P - Pprev, axis=1) / MM; k = int(np.argmax(d))
        if d[k] > big: big = float(d[k]); bigj = S.names[k]
        Pprev = p.P.copy()
    Psol = sess.pose.P.copy(); Wsol = sess.pose.W.copy(); dpt = sess._pt(sess.pose) if hasattr(sess, "_pt") else sess.pose.P[dj]
    res = sess.release(); P1, D1 = R.joint_world()
    out = dict(miss_mm=round(float(np.linalg.norm(dpt - pts[-1]) / MM), 1), mouse_mm=round(float(np.linalg.norm(pts[-1] - start) / MM), 1), largest_sample_move_mm=round(big, 1), largest_joint=bigj,
               samples=len(pts), unfollowed=len(res.get("unfollowed") or []) if isinstance(res, dict) else None, mesh_moved_mm=round(float(np.linalg.norm(mesh() - X0, axis=1).max() * 1e3), 2))
    for s in ("Hips", "Spine2", "HeadTop", "RightHandTip", "LeftHandTip"):
        if s in nm: out[s + "_moved_mm"] = round(float(np.linalg.norm(Psol[J(s)] - pose.P[J(s)]) / MM), 1)
    # per spine joint: world turn about UP (twist) and bend (lean about RIGHT and FWD) relative to press, and its own share (minus its parent's)
    tw = {}; lean_r = {}; lean_f = {}
    for s in SPINE:
        j = J(s); Rm = Wsol[j] @ pose.W[j].T; tw[s] = twist_deg(Rm, UP); rv = log_b(Rm); lean_r[s] = math.degrees(float(rv @ RIGHT)); lean_f[s] = math.degrees(float(rv @ FWD))
    sh = lambda d: {s: round(d[s] - (d[SPINE[i - 1]] if i > 0 else 0.0), 1) for i, s in enumerate(SPINE)}
    out.update(twist_world=dict((s, round(v, 1)) for s, v in tw.items()), twist_share=sh(tw), bend_fwd_share=sh(lean_r), bend_side_share=sh(lean_f))
    out["pin_slip_mm"] = round(max([float(np.linalg.norm(P1[S.idx[p["joint"]]] - P_rig0[S.idx[p["joint"]]]) / MM) for p in pins if p["kind"] != "rot"], default=0.0), 2)
    if note: out["note"] = note
    return out, sess, pose, Psol, Wsol, P1, D1

m = MM * 1000.0
def chest_front(po): return po.P[J("Spine2")] + 0.12 * FWD * m
def swing_twist(Rm):
    t = twist_deg(Rm, UP); u = Rm @ UP; lean = math.degrees(math.acos(float(np.clip(u @ UP, -1, 1)))); return round(t, 1), round(lean, 1)
def extra(o, sess, pose, Psol, Wsol):
    o["chest_twist_deg"], o["chest_lean_deg"] = swing_twist(Wsol[J("Spine2")] @ pose.W[J("Spine2")].T)
    o["head_twist_deg"], o["head_lean_deg"] = swing_twist(Wsol[J("Head")] @ pose.W[J("Head")].T)
    o["bend_fwd_min_share"] = min(o["bend_fwd_share"][s] for s in SPINE if s in ("Spine", "Spine1", "Spine2"))
    return o
if want("FA"):
    for L in (50, 100, 150):
        o, s_, po, Ps, Ws, P1, D1 = run("Spine2", lambda po, a, L=L: line(a, a + L * 1e-3 * RIGHT * m), hips(), grab_fn=chest_front); rec("FA%d_chest_skin_side_hips" % L, **extra(o, s_, po, Ps, Ws))
        o, s_, po, Ps, Ws, P1, D1 = run("Spine2", lambda po, a, L=L: line(a, a + L * 1e-3 * RIGHT * m), feet(), grab_fn=chest_front); rec("FA%d_chest_skin_side_feet" % L, **extra(o, s_, po, Ps, Ws))
if want("FB"):
    o, s_, po, Ps, Ws, P1, D1 = run("Hips", lambda po, a: line(a, a + 0.10 * FWD * m), [dict(joint=nm["Spine2"], kind="both")]); rec("FB_hips_fwd100_chestpinned", **extra(o, s_, po, Ps, Ws))
if want("FC"):
    o, s_, po, Ps, Ws, P1, D1 = run("Spine2", lambda po, a: line(a, a + 0.10 * FWD * m), hips()); o = extra(o, s_, po, Ps, Ws)
    o["head_per_100mm_chest"] = round(o["HeadTop_moved_mm"] / max(o["Spine2_moved_mm"], 1e-6) * 100.0, 1); rec("FC_chest_fwd100_hips", **o)
if want("FD"):
    for nmx, fn, pins in (("side100_hips", lambda po, a: line(a, a + 0.10 * RIGHT * m), hips()), ("back100_hips", lambda po, a: line(a, a - 0.10 * FWD * m), hips()), ("fwd100_feet", lambda po, a: line(a, a + 0.10 * FWD * m), feet()),
                          ("fwddown150_feet", lambda po, a: line(a, a + (0.12 * FWD - 0.08 * UP) * m), feet()), ("up50_hips", lambda po, a: line(a, a + 0.05 * UP * m), hips())):
        o, s_, po, Ps, Ws, P1, D1 = run("Spine2", fn, pins); o = extra(o, s_, po, Ps, Ws); o["head_per_100mm_chest"] = round(o["HeadTop_moved_mm"] / max(o["Spine2_moved_mm"], 1e-6) * 100.0, 1); rec("FD_chest_" + nmx, **o)
json.dump(dict(kind=KIND, code=CODE, opt=OPT, env={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")}, rows=rows), open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("DONE")
