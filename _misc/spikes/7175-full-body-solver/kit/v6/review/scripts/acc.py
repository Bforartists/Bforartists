"""V6 item 1 acceptance: poses made by hand with the rig's own controls (outside the map's limits, an elbow turned out of its hinge plane, a chest twisted by hand) read by the kit exactly as the rig has them.
Per start: read-back gap of the press read (mm, rig joints vs the puppet's FK of the read pose; the clamped V5.3 read in brackets), a touch (press, no move, release: mesh change mm), a 10 mm drag of the hand, a 150 mm drag
of the hand (first frame jump of the mesh, hand miss at release), a 150 mm hand drag with both feet pinned (pin slip). Kit under test: PUPPET_CODE.
bforartists -b <blend> --python t_soft6.py -- <rigify|cloudrig|mixamo|plain|arp|rigcreator> <out json> map=<map> mode=<fk|keep> [only=a,b]"""
import sys, os, json, math, time
HERE6 = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CODE = os.environ["PUPPET_CODE"].replace("\\", "/")  # REVIEW: copy of the builder t_soft6.py, the kit from PUPPET_CODE only
for p_ in (HERE6, CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
from mathutils import Matrix, Vector, Quaternion
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT = A[0], A[1]; OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a)
MODE = OPT.get("mode", "fk"); ONLY = OPT.get("only")
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    mp = os.path.join(os.environ.get("TEMP", "."), "m_%d.json" % os.getpid()); json.dump(plain5.auto_map(arm, meshes), open(mp, "w"))
else: mp = OPT["map"]
R = pp.Rig(mp, os.environ.get("TEMP", ".")); S = R.S; K = R.K; MM = K * 1e-3
SOLV = R.make_solver("puppet"); Mo = np.array(R.ob.matrix_world)[:3, :3]
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for ob in mesh_objs:
        ev = ob.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a); out.append(a.reshape(-1, 3).astype(float))
    return np.concatenate(out)
def rot(ctrl, world_axis, deg):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; PM = PM / np.linalg.norm(PM, axis=0); B = np.array(pb.matrix_basis)[:3, :3]; B = B / np.linalg.norm(B, axis=0)
    base = PM @ np.linalg.inv(B); a = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_axis, float); a = a / np.linalg.norm(a)
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(a)); R.vl.update()
def rotl(ctrl, axis, deg):   # about the control's own local axis (x / y / z), as the animator turns it with R X / R Y
    pb = R.pb[ctrl]; q = Quaternion(axis, math.radians(deg))
    if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = pb.rotation_quaternion @ q
    elif pb.rotation_mode == 'AXIS_ANGLE': e = (Quaternion(pb.rotation_axis_angle[1:], pb.rotation_axis_angle[0]) @ q); ax, an = e.to_axis_angle(); pb.rotation_axis_angle = (an, *ax)
    else: pb.rotation_euler = (pb.rotation_euler.to_quaternion() @ q).to_euler(pb.rotation_mode)
    R.vl.update()
def move(ctrl, wv):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0)); ld = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(wv, float)
    pb.location = tuple(np.array(pb.location) + ld * (1.0 / np.cbrt(abs(np.linalg.det(Mo))))); R.vl.update()
def reset(m=None): R.clear_animation(); R.reset_pose(m or MODE); R.vl.update()
ix = S.idx
def J(*names):
    for n in names:
        if n in ix: return ix[n]
    raise KeyError(names)
def jw(n): return R.joint_world()[0][ix[n]]
def sgn_fwd(j_knee_name, ctrl, axis_world, deg=30.0):
    reset(); k0 = jw(j_knee_name) @ R.fwd; rot(ctrl, axis_world, deg); th = 1 if jw(j_knee_name) @ R.fwd > k0 else -1; reset(); return th
STARTS = []
if KIND == "rigify":
    CT = dict(body="torso", chest="chest", chest_fk="spine_fk.003", neck="neck", head="head", uarm_R="upper_arm_fk.R", hand_L="hand_fk.L", thigh_L="thigh_fk.L", thigh_R="thigh_fk.R", shin_L="shin_fk.L", shin_R="shin_fk.R")
    def pick(ctrl, axis, deg):
        best = None
        for s in (1, -1):
            reset(); rot(ctrl, axis, s * deg); p = R.read_pose(clamp=False)[0]; v = float(S.limit_excess(p.rv).max()) if hasattr(S, "limit_excess") else 0.0
            if best is None or abs(v) > best[0]: best = (abs(v), s)
        return best[1]
    def st_arm(): s = pick(CT["uarm_R"], R.lat, 115.0); reset(); rot(CT["uarm_R"], R.lat, s * 115.0)
    def st_head(): reset(); rot(CT["neck"], R.up, 30.0); rot(CT["head"], R.up, 80.0)
    def st_crouch():
        th = sgn_fwd("shin_L", CT["thigh_L"], R.lat); reset(); move(CT["body"], -R.up * 0.42)
        for sd in ("L", "R"): rot(CT["thigh_" + sd], R.lat, th * 125.0)
        for sd in ("L", "R"): rot(CT["shin_" + sd], R.lat, -th * 160.0)
    def st_kick(): th = sgn_fwd("shin_L", CT["thigh_L"], R.lat); reset(); rot(CT["thigh_L"], R.lat, th * 135.0)
    def st_wrist(): reset(); rot(CT["hand_L"], R.fwd, 100.0)
    def st_chest(d): return lambda: (reset(), rot(CT["chest"], R.up, d))
    STARTS = [("rest", lambda: reset()), ("arm_back_115", st_arm), ("head_turned_80", st_head), ("deep_crouch", st_crouch), ("kick_135", st_kick), ("wrist_100", st_wrist), ("chest_twist_40", st_chest(40.0)), ("chest_twist_55", st_chest(55.0))]
    HAND, HIPS, CHEST, FEET, TIP = "hand_end_R", "hips", "spine3", ("foot_L", "foot_R"), "hand_end_R"
elif KIND == "cloudrig":
    def tw(c, d): return lambda: (reset(), rotl(c, (0, 1, 0), d))
    STARTS = [("rest", lambda: reset()), ("chest_twist_20", tw("CHST-Spine", 20)), ("chest_twist_40", tw("CHST-Spine", 40)), ("chest_twist_55", tw("CHST-Spine", 55)), ("hips_twist_20", tw("HipsLower-Spine", 20)), ("hips_twist_40", tw("HipsLower-Spine", 40))]
    HAND, HIPS, CHEST, FEET, TIP = "hand_end_R", "hips", "spine2", ("foot_L", "foot_R"), "hand_end_R"
elif KIND == "mixamo":
    def of(c, ax, d): return lambda: (reset(), rotl(c, ax, d))
    STARTS = [("rest", lambda: reset()), ("forearm_off_plane_10", of("Ctrl_ForeArm_FK_Right", (1, 0, 0), 10)), ("forearm_off_plane_20", of("Ctrl_ForeArm_FK_Right", (1, 0, 0), 20)), ("forearm_twist_90", of("Ctrl_ForeArm_FK_Right", (0, 1, 0), 90)),
              ("knee_twist_10", of("Ctrl_Leg_FK_Left", (0, 1, 0), 10)), ("elbow_hyper_60", of("Ctrl_ForeArm_FK_Right", (0, 0, 1), -60))]
    HAND, HIPS, CHEST, FEET, TIP = "hand_end_R", "hips", "spine3", ("foot_L", "foot_R"), "hand_end_R"
elif KIND == "plain":
    p = "mixamorig:"
    def of(c, ax, d): return lambda: (reset(), rotl(p + c, ax, d))
    STARTS = [("rest", lambda: reset()), ("forearm_off_plane_20", of("RightForeArm", (1, 0, 0), 20)), ("forearm_roll_60", of("RightForeArm", (0, 1, 0), 60)), ("chest_twist_55", of("Spine2", (0, 1, 0), 55)), ("elbow_back_35", of("RightForeArm", (1, 0, 0), -35))]
    HAND, HIPS, CHEST, FEET, TIP = p + "RightHand.tip", p + "Hips", p + "Spine2", (p + "LeftFoot", p + "RightFoot"), p + "RightHand.tip"
elif KIND == "dog":   # quadruped review F2: a start made by hand that the map's hinges cannot represent (the elbow turned backwards / sideways), read 110-122 mm wrong
    def of(c, ax, d): return lambda: (reset(), rotl(c, ax, d))
    STARTS = [("rest", lambda: reset()), ("elbow_back_35", of("DEF-front_shin.L", (1, 0, 0), -35)), ("elbow_side_30", of("DEF-front_shin.L", (0, 0, 1), 30)), ("stifle_back_35", of("DEF-shin.L", (1, 0, 0), -35)), ("neck_twist_40", of("DEF-spine.009", (0, 1, 0), 40))]
    HAND, HIPS, CHEST, FEET, TIP = "DEF-front_toe.R", "DEF-spine.004", "DEF-spine.008", ("DEF-toe.L", "DEF-toe.R"), "DEF-front_toe.R"
else: raise SystemExit("no starts for " + KIND)
if ONLY: STARTS = [s for s in STARTS if any(s[0].startswith(x) for x in ONLY.split(","))]

def drag(dj, vec, n=12, pins=(), mesh_first=False):
    pose = R.read_pose()[0]; P_rig = R.joint_world()[0]; X0 = mesh()
    pinspecs = [dict(joint=S.names[j], kind="both") for j in pins]
    sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pinspecs, locks=[], authored=False)
    p0 = np.asarray(sess.pose0.P[dj], float); tg = None; first = None
    for k in range(1, n + 1):
        tg = (np.asarray(P_rig[dj], float) if vec is None else p0 + vec * K * k / n); sess.step(R.to_world(tg))   # vec None: the mouse is on the joint as the rig shows it (a touch)
        if k == 1: first = float(np.linalg.norm(mesh() - X0, axis=1).max() * 1e3)
    res = sess.release(); P1 = R.joint_world()[0]
    return dict(moved_mm=float(np.linalg.norm(P1[dj] - P_rig[dj]) / MM), miss_mm=float(np.linalg.norm(P1[dj] - tg) / MM), first_mesh_mm=first, pin_slip_mm=max([float(np.linalg.norm(P1[j] - P_rig[j]) / MM) for j in pins], default=0.0),
                unfollowed=[(u["joint"], round(u["mm"], 1)) for u in (res.get("unfollowed") or [])][:3], mesh_total_mm=float(np.linalg.norm(mesh() - X0, axis=1).max() * 1e3))
out = dict(kind=KIND, code=CODE, rows={}); hand = ix[HAND]; up = R.up; fwd = R.fwd
for name, fn in STARTS:
    fn(); R.rebind(); R.vl.update(); snap = R.snapshot([it[0] for it in R.plan(MODE)]); P_rig = R.joint_world()[0]
    pu = R.read_pose()[0]; pc = R.read_pose(clamp=True)[0]
    row = dict(read_gap_mm=float(np.linalg.norm(pu.P - P_rig, axis=1).max() / MM), read_gap_clamped_mm=float(np.linalg.norm(pc.P - P_rig, axis=1).max() / MM), worst=S.names[int(np.argmax(np.linalg.norm(pu.P - P_rig, axis=1)))])
    if hasattr(S, "limit_excess"): row["outside_limits_deg"] = float(np.degrees(S.limit_excess(pu.rv).max()))
    cases = [("touch", hand, None, ()), ("drag10", hand, 0.010 * fwd, ()), ("drag150", hand, 0.15 * fwd, ()), ("drag150_feet", hand, 0.15 * fwd, [ix[f] for f in FEET]), ("hips_down100_feet", ix[HIPS], -0.10 * up, [ix[f] for f in FEET])]
    for cn, dj, vec, pins in cases:
        R.restore(snap); R.clear_base(); R.rebind(); R.vl.update()
        try: row[cn] = drag(dj, vec, n=(3 if cn == "touch" else 12), pins=pins)
        except Exception as e:
            import traceback; traceback.print_exc(); row[cn] = dict(error=repr(e))
    out["rows"][name] = row
    r = row; print("START %-22s read %7.2f (clamped %7.2f) mm | touch mesh %6.2f | drag10 moved %5.2f | drag150 miss %6.2f first-mesh %6.2f | feet: slip %5.2f miss %6.2f | hips down: miss %6.2f slip %5.2f" % (
        name, r["read_gap_mm"], r["read_gap_clamped_mm"], r["touch"].get("mesh_total_mm", -1), r["drag10"].get("moved_mm", -1), r["drag150"].get("miss_mm", -1), r["drag150"].get("first_mesh_mm", -1),
        r["drag150_feet"].get("pin_slip_mm", -1), r["drag150_feet"].get("miss_mm", -1), r["hips_down100_feet"].get("miss_mm", -1), r["hips_down100_feet"].get("pin_slip_mm", -1)), flush=True)
json.dump(out, open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("DONE")
