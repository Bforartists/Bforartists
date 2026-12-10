"""REVIEW v6 (own script, blind cases): waist (item 2), torso twist and the grab point (item 3), knee (item 4) on any biped of the round.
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
# ---- W: waist
if want("W"):
    ch = "Spine2"
    rec("W1_chest_fwd100_hips", **run(ch, lambda po, a: line(a, a + 0.10 * FWD * m), hips())[0])
    rec("W2_chest_side100_hips", **run(ch, lambda po, a: line(a, a + 0.10 * RIGHT * m), hips())[0])
    rec("W3_chest_fwddown150_feet", **run(ch, lambda po, a: line(a, a + (0.12 * FWD - 0.08 * UP) * m), feet())[0])
    rec("W4_chest_back100_feet", **run(ch, lambda po, a: line(a, a - 0.10 * FWD * m), feet())[0])
    rec("W5_hips_fwd100_chestpinned", **run("Hips", lambda po, a: line(a, a + 0.10 * FWD * m), [dict(joint=nm["Spine2"], kind="both")])[0])
    rec("W6_hips_back_down_chest_feet", **run("Hips", lambda po, a: line(a, a + (-0.08 * FWD - 0.06 * UP) * m), [dict(joint=nm["Spine2"], kind="both")] + feet())[0])
    rec("W7_bow_head_fwd350_down300_feet", **run("HeadTop", lambda po, a: line(a, a + (0.35 * FWD - 0.30 * UP) * m), feet())[0])
    rec("W8_head_fwd150_hips_feet", **run("HeadTop", lambda po, a: line(a, a + 0.15 * FWD * m), feet() + hips())[0])
# ---- G: the grab point
def chest_front(po): return po.P[J("Spine2")] + 0.12 * FWD * m
if want("G"):
    rec("G1_chest_skin_side150_hips", **run("Spine2", lambda po, a: line(a, a + 0.15 * RIGHT * m), hips(), grab_fn=chest_front)[0])
    rec("G2_chest_skin_side150_feet", **run("Spine2", lambda po, a: line(a, a + 0.15 * RIGHT * m), feet(), grab_fn=chest_front)[0])
    rec("G3_chest_DOT_side150_hips", **run("Spine2", lambda po, a: line(a, a + 0.15 * RIGHT * m), hips())[0])
    def arc(po, a, deg=40.0, c=None):
        c = po.P[J("Spine2")] if c is None else c; out = []
        for k in range(1, 41):
            th = math.radians(deg * k / 40); v = a - c; vu = (v @ UP) * UP; vh = v - vu
            out.append(c + vu + math.cos(th) * vh + math.sin(th) * np.cross(UP, vh))
        return out
    rec("G4_chest_skin_arc40_hips", **run("Spine2", arc, hips(), grab_fn=chest_front)[0])
    rec("G5_chest_skin_arc40_feet", **run("Spine2", arc, feet(), grab_fn=chest_front)[0])
    rec("G6_shoulder_back120_hips", **run("RightArm", lambda po, a: line(a, a - 0.12 * FWD * m), hips())[0])
    rec("G7_nose_side100_feet_hips", **run("Head", lambda po, a: line(a, a + 0.10 * RIGHT * m), feet() + hips(), grab_fn=lambda po: po.P[J("Head")] + 0.45 * (po.P[J("HeadTop")] - po.P[J("Head")]) + 0.09 * FWD * m)[0])
    rec("G8_thigh_skin_side100_feet", **run("LeftUpLeg", lambda po, a: line(a, a - 0.10 * RIGHT * m), [dict(joint=nm["RightFoot"], kind="both")], grab_fn=lambda po: 0.5 * (po.P[J("LeftUpLeg")] + po.P[J("LeftLeg")]) + 0.08 * FWD * m)[0])
    rec("G9_upperarm_skin_up100_hips", **run("RightArm", lambda po, a: line(a, a + 0.10 * UP * m), hips(), grab_fn=lambda po: 0.5 * (po.P[J("RightArm")] + po.P[J("RightForeArm")]) + 0.05 * FWD * m)[0])
    rec("G10_chest_skin_5mm_hips", **run("Spine2", lambda po, a: line(a, a + 0.005 * RIGHT * m, 1.0), hips(), grab_fn=chest_front)[0])
    # press with a grab and no move: writes nothing
    reset(); X0 = mesh(); po = R.read_pose()[0]; g = R.grab_from_world(po, J("Spine2"), R.to_world(chest_front(po)))
    s_ = pp.DragSession(R, SOLV, MODE, pinned=[]).press(po.copy(), J("Spine2"), pin_specs=hips(), locks=[], authored=False, grab=g); s_.step(R.to_world(chest_front(po))); s_.release()
    rec("G11_touch_with_grab", mesh_moved_mm=round(float(np.linalg.norm(mesh() - X0, axis=1).max() * 1e3), 4), keys=R.count_keys())
    # grab on a pinned joint, a locked joint, the root, a leaf
    for lab, dn, pins, locks, gfn in [("G12_grab_on_pinned_chest", "Spine2", hips() + [dict(joint=nm["Spine2"], kind="both")], [], chest_front),
                                      ("G13_grab_on_locked_chest", "Spine2", hips(), [dict(joint=nm["Spine2"], stop=False, rot=True)], chest_front),
                                      ("G14_grab_on_root_hips", "Hips", feet(), [], lambda po: po.P[J("Hips")] + 0.12 * FWD * m),
                                      ("G15_grab_on_leaf_hand", "RightHand", feet() + hips(), [], lambda po: 0.5 * (po.P[J("RightHand")] + po.P[J("RightHandTip")]) + 0.03 * FWD * m)]:
        try: rec(lab, **run(dn, lambda po, a: line(a, a + 0.10 * RIGHT * m), pins, grab_fn=gfn, locks=locks)[0])
        except Exception as e: rec(lab, error=repr(e))
    # forearm roll by a point 40 mm off the forearm axis, elbow and wrist pinned: where does the roll go?
    el, wr = J("RightForeArm"), J("RightHand")
    def roll_pts(po, a, deg=60.0):
        c = po.P[el]; ax = po.P[wr] - c; ax /= np.linalg.norm(ax); v = a - c; vu = (v @ ax) * ax; vh = v - vu
        return [c + vu + math.cos(math.radians(deg * k / 30)) * vh + math.sin(math.radians(deg * k / 30)) * np.cross(ax, vh) for k in range(1, 31)]
    def roll_grab(po):
        c = po.P[el]; ax = po.P[wr] - c; L = np.linalg.norm(ax); ax /= L; o = np.cross(ax, UP); o /= np.linalg.norm(o); return c + 0.5 * L * ax + 0.04 * m * o
    o, s_, po, Ps, Ws, P1, D1 = run("RightForeArm", roll_pts, [dict(joint=nm["RightForeArm"], kind="loc"), dict(joint=nm["RightHand"], kind="loc")] + feet() + hips(), grab_fn=roll_grab)
    axw = po.P[wr] - po.P[el]; axw /= np.linalg.norm(axw); Rf = Ws[el] @ po.W[el].T
    o["forearm_roll_deg"] = round(twist_deg(Rf, axw), 1)
    o["upperarm_roll_deg"] = round(twist_deg(Ws[J("RightArm")] @ po.W[J("RightArm")].T, (po.P[el] - po.P[J("RightArm")]) / np.linalg.norm(po.P[el] - po.P[J("RightArm")])), 1)
    if S.is_hinge[el]:
        rv = s_.pose.rv[el]; ax = S.hinge_axis_loc[el]; o["hinge_offaxis_deg"] = round(math.degrees(float(np.linalg.norm(rv - (rv @ ax) * ax))), 2); o["hinge_angle_change_deg"] = round(math.degrees(float((rv - po.rv[el]) @ ax)), 2)
    o["elbow_kind"] = "hinge" if S.is_hinge[el] else "ball"
    rec("G16_forearm_roll60_elbow_wrist_pinned", **o)
# ---- K: knee fold
if want("K"):
    o, s_, po, Ps, Ws, P1, D1 = run("LeftLeg", lambda po, a: line(a, a + (0.30 * UP + 0.20 * FWD) * m), [dict(joint=nm["RightFoot"], kind="both")])
    k_ = lambda P: math.degrees(math.acos(np.clip(((P[J("LeftUpLeg")] - P[J("LeftLeg")]) @ (P[J("LeftFoot")] - P[J("LeftLeg")])) / np.linalg.norm(P[J("LeftUpLeg")] - P[J("LeftLeg")]) / np.linalg.norm(P[J("LeftFoot")] - P[J("LeftLeg")]), -1, 1)))
    o["knee_interior_deg_before_after"] = [round(k_(po.P), 1), round(k_(Ps), 1)]; rec("K1_knee_up300_fwd200", **o)
    o, s_, po, Ps, Ws, P1, D1 = run("LeftLeg", lambda po, a: line(a, a + (0.15 * UP + 0.25 * FWD - 0.05 * RIGHT) * m), [dict(joint=nm["RightFoot"], kind="both")] + hips())
    o["knee_interior_deg_before_after"] = [round(k_(po.P), 1), round(k_(Ps), 1)]; rec("K2_knee_fwd250_hips_pinned", **o)
    o, s_, po, Ps, Ws, P1, D1 = run("RightForeArm", lambda po, a: line(a, a + (0.25 * UP + 0.10 * FWD) * m), feet())
    e_ = lambda P: math.degrees(math.acos(np.clip(((P[J("RightArm")] - P[J("RightForeArm")]) @ (P[J("RightHand")] - P[J("RightForeArm")])) / np.linalg.norm(P[J("RightArm")] - P[J("RightForeArm")]) / np.linalg.norm(P[J("RightHand")] - P[J("RightForeArm")]), -1, 1)))
    o["elbow_interior_deg_before_after"] = [round(e_(po.P), 1), round(e_(Ps), 1)]; rec("K3_elbow_up250", **o)
json.dump(dict(kind=KIND, code=CODE, opt=OPT, rows=rows), open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("DONE")
