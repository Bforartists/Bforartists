"""Review harness for the ARP light biped (own code; imports the kit under test from PUPPET_CODE, unchanged).
PUPPET_VER: v3 | v41.  PUPPET_MAP: the map (run.sh: v3 -> as-bone best map, v41 -> read best map).
Starts are made here with the rig's own controls; every measurement reads Blender directly (deform/read bones, evaluated mesh, pose bones, f-curves)."""
import sys, os, json, math, hashlib
CODE = os.environ["PUPPET_CODE"]; VER = os.environ.get("PUPPET_VER", "v41"); MAP = os.environ["PUPPET_MAP"]
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
import puppet as pp

RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1_engines/arp/review")
TAG = sys.argv[sys.argv.index("--") + 1]
ARGS = sys.argv[sys.argv.index("--") + 2:]
OUT = RV + "/out"; TMP = RV + "/tmp/" + TAG
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
R = pp.Rig(MAP, TMP); S = R.S; ob = R.ob; sc = bpy.context.scene; PB = ob.pose.bones
SLV = R.make_solver(); H = R.height
MESH = [bpy.data.objects[n] for n in R.map["meshes"]]
J = {n: i for i, n in enumerate(S.names)}
FK_ITEMS = R.plan("fk"); IK_ITEMS = R.plan("ik")
WRITTEN = sorted(set(it[0] for it in FK_ITEMS + IK_ITEMS))
CTRLS = [p.name for p in PB if p.name.startswith("c_")]
POLES = ["c_arms_pole.l", "c_arms_pole.r", "c_leg_pole.l", "c_leg_pole.r"]
IKT = ["c_hand_ik.l", "c_hand_ik.r", "c_foot_ik.l", "c_foot_ik.r"]
BODY = "c_root_master.x"
INFO = dict(ver=VER, puppet_sha256=hashlib.sha256(open(pp.__file__, "rb").read()).hexdigest(), map=os.path.basename(MAP),
            map_sha256=hashlib.sha256(open(MAP, "rb").read()).hexdigest(), blender=bpy.app.version_string, K=R.K, height_m=H,
            blend_sha256=hashlib.sha256(open(bpy.data.filepath, "rb").read()).hexdigest())
FWD, LAT, UP = R.fwd, R.lat, R.up
DIAG = os.environ.get("PUPPET_DIAG", "")
if "nolimits" in DIAG:       # diagnosis only: every limit of the puppet opened (box, hinge range, anatomical rules)
    S.lo[:] = -3.14; S.hi[:] = 3.14; S.hlo[:] = -3.14; S.hhi[:] = 3.14
    for j in list(S.rules): A_, lo_, hi_, act_, inf_ = S.rules[j]; S.rules[j] = (A_, lo_ * 0 - 1e9, hi_ * 0 + 1e9, act_, inf_)
INFO["diag"] = DIAG
_REACH = {"c_foot_ik.l": "foot.l", "c_foot_ik.r": "foot.r", "c_hand_ik.l": "hand.l", "c_hand_ik.r": "hand.r"}


def reach_gaps():
    """for each IK target: distance between where the target puts the joint (rest offset carried by the target) and where the rig's joint is (mm)"""
    out = {}
    for c, b in _REACH.items():
        off = np.linalg.inv(R.R4[c]) @ np.append(np.array(ob.data.bones[b].head_local), 1.0)
        exp = (np.array(PB[c].matrix) @ off)[:3]; out[c] = float(np.linalg.norm(exp - np.array(PB[b].head)) * 1e3)
    return out


def log(*a): print(*a, flush=True)


def dump(name, obj):
    obj = dict(obj); obj["info"] = INFO; pp.dumpj(os.path.join(OUT, name), obj)


# ------------------------------------------------------------------ measurement
def upd(): R.vl.update()


def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in MESH:
        ev = o.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(ev.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def mm(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)


def raw(p):
    return dict(loc=np.array(p.location), eul=np.array(p.rotation_euler), quat=np.array(p.rotation_quaternion), aa=np.array(p.rotation_axis_angle),
                scale=np.array(p.scale), mode=p.rotation_mode)


def state():
    """every c_* bone: raw channels, basis matrix, world matrix (armature space); deform joints; mesh"""
    st = {}
    for n in CTRLS:
        p = PB[n]; st[n] = dict(raw=raw(p), B=np.array(p.matrix_basis), M=np.array(p.matrix))
    P, D = R.joint_world()
    return dict(c=st, P=P, D=D, mesh=mesh())


def rot_deg(A, B):
    Ra = A[:3, :3] / np.maximum(np.linalg.norm(A[:3, :3], axis=0), 1e-12); Rb = B[:3, :3] / np.maximum(np.linalg.norm(B[:3, :3], axis=0), 1e-12)
    c = (np.trace(Ra.T @ Rb) - 1) / 2; return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def raw_delta(a, b):
    """largest change of any raw channel (location in mm, rotation numbers in deg for angles / x1000 for quaternion and axis parts, scale x1000)"""
    d = dict(loc_mm=float(np.abs(a["loc"] - b["loc"]).max() * 1e3), eul_deg=float(np.degrees(np.abs(a["eul"] - b["eul"]).max())),
             quat=float(np.abs(a["quat"] - b["quat"]).max()), aa_ang_deg=float(abs(math.degrees(a["aa"][0] - b["aa"][0]))),
             aa_axis=float(np.abs(a["aa"][1:] - b["aa"][1:]).max()), scale=float(np.abs(a["scale"] - b["scale"]).max()))
    return d


def compare(s0, s1, written=(), released=None):
    """what changed between two states"""
    out = dict(mesh_mm=mm(s0["mesh"], s1["mesh"]))
    unw = []; wr_loc = {}; body = None; poles = {}; ikt = {}
    for n in CTRLS:
        a, b = s0["c"][n], s1["c"][n]; d = raw_delta(a["raw"], b["raw"])
        ch = max(d["loc_mm"], d["eul_deg"], d["quat"] * 1e3, d["aa_ang_deg"], d["aa_axis"] * 1e3, d["scale"] * 1e3)
        if n not in written and ch > 1e-4: unw.append((n, round(ch, 5)))
        if n in written: wr_loc[n] = d["loc_mm"]
    b0, b1 = s0["c"][BODY], s1["c"][BODY]
    out["body_turn_change_deg"] = rot_deg(b0["B"], b1["B"])
    out["poles_world_move_mm"] = {n: float(np.linalg.norm(s1["c"][n]["M"][:3, 3] - s0["c"][n]["M"][:3, 3]) * 1e3) for n in POLES}
    out["ik_targets_world_move_mm"] = {n: float(np.linalg.norm(s1["c"][n]["M"][:3, 3] - s0["c"][n]["M"][:3, 3]) * 1e3) for n in IKT}
    out["poles_channel_loc_change_mm"] = {n: float(np.linalg.norm(s1["c"][n]["raw"]["loc"] - s0["c"][n]["raw"]["loc"]) * 1e3) for n in POLES}
    out["unwritten_changed"] = unw
    out["written_loc_change_mm"] = {k: v for k, v in wr_loc.items() if v > 1e-3}
    out["joint_move_mm"] = {S.names[i]: float(np.linalg.norm(s1["P"][i] - s0["P"][i]) * 1e3) for i in range(S.N)}
    return out


# ------------------------------------------------------------------ the animator's hand
_MODES0 = {p.name: p.rotation_mode for p in PB}
_PROPS0 = {p.name: {k: p[k] for k in p.keys() if isinstance(p[k], (int, float, bool)) and not isinstance(p[k], str)} for p in PB}


def zero():
    """the file's own state: no animation, channels at rest, rotation modes and custom properties as stored"""
    ad = ob.animation_data
    if ad:
        if ad.action:
            act = ad.action; ad.action = None
            try: bpy.data.actions.remove(act)
            except Exception: pass
        for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    for a in list(bpy.data.actions):
        if a.users == 0: bpy.data.actions.remove(a)
    R.pending_key_filter = None if hasattr(R, "pending_key_filter") else None
    for p in PB:
        p.rotation_mode = _MODES0[p.name]
        for k, v in _PROPS0[p.name].items(): p[k] = v
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    sc.frame_set(1); upd()


def rot(c, i, deg):
    """turn control c about its local axis i (0,1,2) by deg. Euler: the channel is typed (values past 180 kept). Quaternion / axis-angle: composed."""
    p = PB[c]
    if p.rotation_mode == 'QUATERNION':
        v = [0, 0, 0]; v[i] = 1; p.rotation_quaternion = p.rotation_quaternion @ Quaternion(v, math.radians(deg))
    elif p.rotation_mode == 'AXIS_ANGLE':
        v = [0, 0, 0]; v[i] = 1; q = Quaternion(Vector(p.rotation_axis_angle[1:]), p.rotation_axis_angle[0]) @ Quaternion(v, math.radians(deg))
        ax, an = q.to_axis_angle(); p.rotation_axis_angle = (an, *ax)
    else:
        e = list(p.rotation_euler); e[i] += math.radians(deg); p.rotation_euler = e


def loc_world(c, v):
    """move control c by v (armature space, metres) through its location channel"""
    upd(); p = PB[c]; M = np.array(p.matrix); Bm = np.array(p.matrix_basis); base = M @ np.linalg.inv(Bm)
    rb = base[:3, :3]; rl = rb if p.bone.use_local_location else rb @ R.R3[c].T
    t = np.linalg.solve(rl, np.array(v, float)); p.location = tuple(np.array(p.location) + t)


def set_limbs(arms, legs):
    """ARP ik_fk_switch: 1 = FK, 0 = IK (values may be in between)"""
    for s in "lr":
        PB["c_hand_ik." + s]["ik_fk_switch"] = float(arms); PB["c_foot_ik." + s]["ik_fk_switch"] = float(legs)
    tag_pose()


def tag_pose():
    """a custom property set from Python does not reach the rig's drivers with view_layer.update() alone (diag_drv.py: 0.00 mm against 366 mm);
    re-setting a pose channel tags the armature, as a UI edit would"""
    p = PB[BODY]; p.location = p.location


def fk_pose():
    """an asymmetric FK pose made with the FK controls (knees and elbows bent the right way: checked by the read clamp)"""
    rot("c_spine_01.x", 0, 8); rot("c_spine_02.x", 1, 10); rot("c_neck.x", 0, -10); rot("c_head.x", 2, 12)
    rot("c_arm_fk.r", 0, 25); rot("c_arm_fk.r", 2, -20); rot("c_forearm_fk.r", 2, 35); rot("c_hand_fk.r", 0, 15)
    rot("c_arm_fk.l", 0, -15); rot("c_arm_fk.l", 2, 30); rot("c_forearm_fk.l", 2, -20)   # first run had +20 here: the left elbow bent backwards 13 deg (clamp), kept as start pose_fk_hyper
    rot("c_thigh_fk.l", 0, 20); rot("c_leg_fk.l", 2, 0); rot("c_thigh_fk.r", 0, -10)


def ik_pose():
    """an IK pose: feet targets moved within reach (body lowered first so the legs bend), hands targets moved"""
    loc_world(BODY, -0.04 * H * UP); loc_world("c_foot_ik.l", 0.06 * H * FWD); rot("c_foot_ik.l", 0, 10)
    loc_world("c_foot_ik.r", -0.03 * H * FWD + 0.01 * H * LAT)
    loc_world("c_hand_ik.r", 0.10 * H * FWD - 0.05 * H * UP); loc_world("c_hand_ik.l", 0.05 * H * FWD - 0.10 * H * UP)


def clamp_deg():
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


# ------------------------------------------------------------------ the tool, as the operator runs it
def drag(g, disp, n=10, mode="keep", key=False, pinned=None):
    """press (rig read), optional explicit write mode (switches flipped after press, as drag_op does), n moves with a write each, release (fit),
    optional auto key of the written controls (switch_props 'changed', as drag_op)"""
    pose = R.read_pose()[0]
    sess = pp.DragSession(R, SLV, mode, pinned=pinned).press(pose.copy(), g)
    flipped = R.set_mode(mode) if mode != "keep" else []
    if flipped: R.update()
    t0 = sess.pose0.P[g].copy()
    for k in np.linspace(0, 1, n + 1)[1:]:
        sess.move(t0 + np.asarray(disp, float) * k); sess.write_step()
    fr = sess.release()
    nk = None
    if key: nk = R.key_controls(sess.controls, sc.frame_current, switch_props='changed', changed_switches=flipped)
    return sess, fr, nk


DRAGS = {
    "hand": ("hand_R", lambda: (0.06 * FWD + 0.02 * UP) * H),
    "hips": ("hips", lambda: (-0.05 * UP) * H),
    "chest": ("spine2", lambda: (0.05 * FWD - 0.01 * UP) * H),
    "foot": ("foot_L", lambda: (0.04 * FWD + 0.04 * UP) * H),
}


def unit_dir(name):
    return dict(hand=unit_v(0.06 * FWD + 0.02 * UP), hips=-UP, chest=unit_v(0.05 * FWD - 0.01 * UP), foot=unit_v(FWD + UP))[name]


def unit_v(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


def drag_measure(dname, size_m=None, mode="keep", key=False, n=10):
    """a drag of role dname; size_m overrides the length (metres, same direction). Returns the measurements"""
    jn, dfun = DRAGS[dname]; g = J[jn]
    disp = dfun() if size_m is None else unit_dir(dname) * size_m
    upd(); s0 = state(); cl = clamp_deg(); rg = reach_gaps()
    sess, fr, nk = drag(g, disp, n=n, mode=mode, key=key)
    upd(); s1 = state()
    pj = [j for j, _ in sess.pins]
    res = compare(s0, s1, written=set(sess.controls))
    rotc = sorted(set(c for c, k, j, gn in sess.items if k == "rot"))
    res["written_loc_change_mm"] = {c: v for c, v in res["written_loc_change_mm"].items() if c in rotc}      # location of controls written by rotation only
    res["loc_before_mm"] = {c: float(np.linalg.norm(s0["c"][c]["raw"]["loc"]) * 1e3) for c in rotc if np.linalg.norm(s0["c"][c]["raw"]["loc"]) > 1e-6}
    res.update(drag=dname, disp_mm=float(np.linalg.norm(disp) * 1e3),
               miss_mm=float(np.linalg.norm(s1["P"][g] - (s0["P"][g] + disp)) * 1e3),
               puppet_miss_mm=float(np.linalg.norm(sess.pose.P[g] - (sess.pose0.P[g] + disp)) * 1e3),
               pinned_moved_mm=max([float(np.linalg.norm(s1["P"][j] - s0["P"][j]) * 1e3) for j in pj] or [0.0]),
               rig_vs_puppet_gap_mm=float(np.linalg.norm((s1["P"] - s0["P"]) - (sess.pose.P - sess.pose0.P), axis=1).max() * 1e3),
               clamp_deg=cl[0], clamp_joint=cl[1], reach_gap_mm_at_press=rg, n_written=len(set(sess.controls)),
               n_changed=(len(R.changed) if hasattr(R, "changed") else None), keyed_channels=nk, settled=fr.get("settled"),
               final_P=s1["P"])
    # the dragged joint and pinned parts are expected to move; everything else is reported by joint
    return res


# ------------------------------------------------------------------ keys
def fcurves():
    ad = ob.animation_data
    if not ad or not ad.action: return []
    return R._fcurves()


def anim_digest():
    out = {}
    for fc in fcurves():
        out[(fc.data_path, fc.array_index)] = [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation) for k in fc.keyframe_points]
    return out


def key_ctl(c, frame, dp=None, index=-1):
    p = PB[c]
    rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
    if dp is None:
        for d in ("location", rp, "scale"): p.keyframe_insert(data_path=d, frame=frame, group=c)
    else: p.keyframe_insert(data_path=(rp if dp == "rot" else dp), index=index, frame=frame, group=c)


def set_interp(kind):
    for fc in fcurves():
        for k in fc.keyframe_points: k.interpolation = kind
        fc.update()


def sweep(frames, ctls=None):
    """per frame: mesh, joints, world matrices of controls. Leaves the scene at the last frame"""
    ctls = ctls or CTRLS; out = []
    for f in frames:
        sc.frame_set(f); upd()
        P, _ = R.joint_world()
        out.append(dict(f=f, mesh=mesh(), P=P, M={n: np.array(PB[n].matrix) for n in ctls}))
    return out


def sweep_compare(a, b):
    """a, b: sweeps over the same frames (before, after). Change per frame and the largest step between neighbouring frames"""
    per = [dict(f=x["f"], mesh_mm=mm(x["mesh"], y["mesh"])) for x, y in zip(a, b)]
    def steps(sw):
        ms = 0.0; rs = 0.0; rn = None
        for u, v in zip(sw[:-1], sw[1:]):
            ms = max(ms, mm(u["mesh"], v["mesh"]))
            for n in u["M"]:
                d = rot_deg(u["M"][n], v["M"][n])
                if d > rs: rs, rn = d, n
        return ms, rs, rn
    m0, r0, n0 = steps(a); m1, r1, n1 = steps(b)
    return dict(per_frame=per, step_mesh_mm_before=m0, step_mesh_mm_after=m1, step_turn_deg_before=r0, step_turn_deg_after=r1,
                step_turn_ctl_before=n0, step_turn_ctl_after=n1)
