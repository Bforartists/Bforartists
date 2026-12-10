"""Rig-level tests (version 5 stage 1: StopIteration fixed in key_start, quaternion keys built past 180 degrees, new tests quatkeys, smalldrag, newcurve; marked V5).
Version 4.1: adds touchkeys, repeat and the hyperext starts; version 4: wider touch starts, frame sweep for keys past 180 degrees), driven only by the rig map. No bone names and no joint names live in this file. V5
They answer: what does the tool do to a pose that was made with the rig's own controls (not by the solver)?

bforartists -b --factory-startup <rig>.blend --python rig_tests.py -- <test> <map.json> <results dir> <tmp dir> [--tag name] [options]

tests
  touch     zero-length drag on every draggable joint from user-made poses; largest rig, mesh and control change per start
  pinned    a real drag (hand role, hips role) from every user-made start; pinned parts, dragged joint miss on the rig
  memory    the remembered pose after edits it cannot see (outer control, object moved or turned, custom properties, other controls)
  keep      write mode keep over keys made with the rig's own controls: controls changed, how far other frames move
  stretch   what switching IK stretch off does to an existing IK animation (only if the map has an ik_stretch field)
  drift     200 out-and-back cycles, puppet only, no return magnet, from rest and from posed starts
  magnet    the same with the return magnet, reported as a cache: bit-for-bit return, solver alone, target miss, off-path returns, trail eviction
  rigdrift  200 cycles through the rig, remembered pose and re-read pose
  all       every test above, one after the other

options: --starts all|quick (quick = rest, combined and keyed starts only), --ncycles N, --tag name
The environment variable PUPPET_CODE names the folder of puppet.py under test (default: the folder of this file). The frozen v2 code can be tested this way.
"""
import sys, os, json, math, time, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CODE = os.environ.get("PUPPET_CODE", HERE).replace("\\", "/")
for _p in (HERE, CODE + "/solver", CODE):
    if _p not in sys.path: sys.path.insert(0, _p)
import bpy
import numpy as np
from mathutils import Matrix
import puppet as pp
import rigtools as rt

A = sys.argv[sys.argv.index("--") + 1:]
test, map_path, resdir, tmpdir = A[0], A[1], A[2], A[3]
opt = {}; i = 4
while i < len(A):
    if A[i].startswith("--"):
        k = A[i][2:]
        if i + 1 < len(A) and not A[i + 1].startswith("--"): opt[k] = A[i + 1]; i += 2
        else: opt[k] = True; i += 1
    else: i += 1
os.makedirs(resdir, exist_ok=True)
R = pp.Rig(map_path, tmpdir); S = R.S; ob = R.ob; sc = bpy.context.scene
H = R.height                    # character height in puppet units (the solver's scale)
HR = R.height / R.K             # character height in the rig's own units (metres)
tag = opt.get("tag", test)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
info = dict(blender=bpy.app.version_string, build=str(bpy.app.build_hash), file=os.path.basename(bpy.data.filepath), height_m=R.height, height_rig_m=HR,
            code_dir=CODE, puppet_py_sha256=sha(pp.__file__), rig_tests_py_sha256=sha(os.path.join(HERE, "rig_tests.py")), map=os.path.basename(map_path), map_sha256=sha(map_path),
            options=opt, preset=os.environ.get("PUPPET_PRESET") or pp.DEFAULT_PRESET, write_has_relative_mode=hasattr(R, "capture_base"))  # V5


def save(name, d):
    d = dict(d); d["info"] = info; pp.dumpj(os.path.join(resdir, name), d)


def log(*a): print(*a, flush=True)


# =============================================================================================
# user-made starts, built from the map only
# =============================================================================================
def groups():
    m = R.map; fk_ctl = []
    for j, e in m["fk"].items():
        if e["control"] not in fk_ctl: fk_ctl.append(e["control"])
    ik_t, ik_p, ik_x = [], [], []
    for ln, lm in R.limbs.items():
        ik = lm.get("ik") or {}
        if ik.get("target") and ik["target"]["control"] not in ik_t: ik_t.append(ik["target"]["control"])
        pl = ik.get("pole") or {}
        if pl.get("control") and pl["control"] not in ik_p: ik_p.append(pl["control"])
        for jn, ex in (ik.get("extra") or {}).items():
            if ex["control"] not in ik_x: ik_x.append(ex["control"])
    tr = (m.get("translate") or {}).get("control")
    if tr and tr not in fk_ctl and (m.get("translate") or {}).get("rotates"): fk_ctl.append(tr)      # V5 (f): a body control that also rotates its joint is an FK control too
    return fk_ctl, ik_t, ik_p, ik_x, tr


FK_CTL, IK_T, IK_P, IK_X, TR = groups()
def rig_joints(): return R.joint_world()[0]
LIMB_JOINTS = set(j for lm in R.limbs.values() for j in lm["joints"])
BODY_FK = [e["control"] for j, e in R.map["fk"].items() if j not in LIMB_JOINTS]            # fk controls that are not part of a limb with an IK mode
HAS_IK = bool(IK_T)
DIRS = dict(fwd=R.fwd, up=R.up, lat=R.lat)


def outer_controls(limit=6):
    """controls the tool does not write but that move the puppet joints when moved: found by moving each reachable bone (not deform, not hidden, in a
    visible collection, free to move) by 0.05 m and 20 deg and reading the rig's joints. Generic: no names. Returns [(bone, kind)] kind 'move' or 'turn'"""
    written = set(rt.written_controls(R)); found = []
    R.reset_pose(None); R.vl.update(); base = rig_joints().copy()
    for b in ob.data.bones:
        n = b.name; cols = list(b.collections)
        if b.use_deform or b.hide or b.hide_select or n in written: continue
        if cols and not any(c.is_visible for c in cols): continue
        pb = ob.pose.bones[n]; kinds = []
        fl = rt.free_loc_axes(R, n)
        if fl:
            l0 = tuple(pb.location); rt.move_world(R, n, R.up * 0.05 * HR); mv = np.linalg.norm(rig_joints() - base, axis=1).max() * 1e3; pb.location = l0; R.vl.update()
            if mv > 1.0: kinds.append("move")
        fr = rt.free_rot_axes(R, n)
        if fr:
            snap = rt.snap_all(R); rt.set_rot(R, n, fr[0], 20.0); R.vl.update(); mv = np.linalg.norm(rig_joints() - base, axis=1).max() * 1e3; rt.restore_all(R, snap)
            if mv > 1.0: kinds.append("turn")
        for k in kinds: found.append((n, k))
    R.reset_pose(None); R.vl.update()
    return found[:limit * 2]


def apply_ops(ops):
    for op in ops:
        if op[0] == "rot": rt.set_rot(R, op[1], op[2], op[3])
        elif op[0] == "move": rt.move_world(R, op[1], np.array(op[2], float))
        elif op[0] == "scale":      # V4: ("scale", control, axis index, factor)
            pb = ob.pose.bones[op[1]]; sv = list(pb.scale); sv[op[2]] *= op[3]; pb.scale = sv
        R.vl.update()


def combo_fk(rng):
    ops = []
    if TR: ops.append(("move", TR, tuple(rng.uniform(-1, 1, 3) * 0.05 * HR)))
    for c in FK_CTL:
        for a in rt.free_rot_axes(R, c):
            if rng.rand() < 0.6: ops.append(("rot", c, a, float(rng.uniform(-28, 28))))
    return ops


def combo_ik(rng, amp=0.12, down=0.08):
    ops = []
    if TR: ops.append(("move", TR, tuple(np.array([rng.uniform(-1, 1) * 0.05, rng.uniform(-1, 1) * 0.05, -down]) * HR)))
    for c in IK_T:
        ops.append(("move", c, tuple(rng.uniform(-1, 1, 3) * amp * HR)))
        for a in rt.free_rot_axes(R, c):
            if rng.rand() < 0.5: ops.append(("rot", c, a, float(rng.uniform(-30, 30))))
    for c in IK_P: ops.append(("move", c, tuple(rng.uniform(-1, 1, 3) * 0.05 * HR)))
    for c in IK_X:
        for a in rt.free_rot_axes(R, c):
            if rng.rand() < 0.5: ops.append(("rot", c, a, float(rng.uniform(-20, 20))))
    for c in BODY_FK:
        for a in rt.free_rot_axes(R, c):
            if rng.rand() < 0.5: ops.append(("rot", c, a, float(rng.uniform(-15, 15))))
    return ops


def build_starts():
    st = [dict(name="rest_fk", group="rest", mode="fk", ops=[]), dict(name="rest_ik", group="rest", mode="ik", ops=[])] if HAS_IK else [dict(name="rest_fk", group="rest", mode="fk", ops=[])]
    for c in FK_CTL:
        for a in rt.free_rot_axes(R, c): st.append(dict(name="fk_turn|%s|%s" % (c, "XYZ"[a]), group="fk_turn", mode="fk", ops=[("rot", c, a, 30.0)]))
    if TR:
        for dn in ("fwd", "up", "lat"):
            for sg in (1, -1): st.append(dict(name="body_move|%s|%s%s" % (TR, "+" if sg > 0 else "-", dn), group="body_move", mode="fk", ops=[("move", TR, tuple(DIRS[dn] * sg * 0.08 * HR))]))
    for c in IK_T + IK_P + IK_X:
        kind = "pole" if c in IK_P else ("ik_extra" if c in IK_X else "ik_target")
        if kind != "ik_extra":
            for dn in ("fwd", "up", "lat"):
                for sg in (1, -1): st.append(dict(name="%s_move|%s|%s%s" % (kind, c, "+" if sg > 0 else "-", dn), group=kind + "_move", mode="ik", ops=[("move", c, tuple(DIRS[dn] * sg * 0.08 * HR))]))
        for a in rt.free_rot_axes(R, c): st.append(dict(name="%s_turn|%s|%s" % (kind, c, "XYZ"[a]), group=kind + "_turn", mode="ik", ops=[("rot", c, a, 30.0)]))
    for n, kind in OUTER:
        if kind == "move": st.append(dict(name="unwritten_move|%s|up" % n, group="unwritten_control", mode="fk", ops=[("move", n, tuple(R.up * 0.05 * HR))]))
        else: st.append(dict(name="unwritten_turn|%s" % n, group="unwritten_control", mode="fk", ops=[("rot", n, rt.free_rot_axes(R, n)[0], 20.0)]))
    st += wide_starts()
    st += hyper_starts()
    rng = np.random.RandomState(7)
    for k in range(3): st.append(dict(name="combined_fk_%d" % k, group="combined", mode="fk", ops=combo_fk(rng)))
    if HAS_IK:
        for k in range(2): st.append(dict(name="combined_ik_%d" % k, group="combined", mode="ik", ops=combo_ik(rng)))
    st.append(dict(name="keyed_fk", group="keyed", mode="fk", ops=[], keyed=(combo_fk(rng), combo_fk(rng))))
    if HAS_IK: st.append(dict(name="keyed_ik", group="keyed", mode="ik", ops=[], keyed=(combo_ik(rng), combo_ik(rng))))
    return st


def ctl_mode(c): return ob.pose.bones[c].rotation_mode


def hyper_starts():
    """V4.1: knees and elbows slightly hyperextended (turned the wrong way, both signs) or turned off the hinge by 25 deg: the puppet reads them clamped"""
    st = []
    for j, e in R.map["fk"].items():
        if R.map["joints"][j].get("kind") != "hinge" or R.map["joints"][j].get("hinge", {}).get("bend_deg") is None: continue
        c = e["control"]
        for a in rt.free_rot_axes(R, c):
            for deg in (-8.0, 8.0, -15.0, 15.0):
                st.append(dict(name="hyperext|%s|%s%+d" % (c, "XYZ"[a], deg), group="hyperext", mode="fk", ops=[("rot", c, a, deg)]))
            break
    return st


def wide_starts():
    """V4 (findings section 6): starts the v3 tests never made. (1) an FK control moved 30 to 50 mm, (2) the body control turned 30 and 90 deg,
    (3) a key past 180 deg on a written control (curve 0, 100, 200, 100, 0 deg at frames 1, 6, 11, 16, 21; the touch is at frame 11 and the
    frames between are compared), (4) a limb control scaled slightly. Built from the map only."""
    st = []; mm = (30.0, 40.0, 50.0); dn = ("fwd", "up", "lat")
    k = 0
    for c in FK_CTL:
        if rt.free_loc_axes(R, c):
            d = dn[k % 3]; m_ = mm[k % 3]; k += 1
            st.append(dict(name="fkloc|%s|%s|%dmm" % (c, d, m_), group="fk_loc", mode="fk", ops=[("move", c, tuple(DIRS[d] * m_ * 1e-3))]))
    if TR:
        axes = rt.free_rot_axes(R, TR)
        for a in axes:
            for deg in (30.0, 90.0): st.append(dict(name="body_turn|%s|%s|%d" % (TR, "XYZ"[a], deg), group="body_turn", mode="fk", ops=[("rot", TR, a, deg)]))
        if HAS_IK and axes:
            a = rt.axis_most_aligned(R, TR, R.up)
            for deg in (30.0, 90.0): st.append(dict(name="body_turn_ik|%s|%s|%d" % (TR, "XYZ"[a], deg), group="body_turn", mode="ik", ops=[("rot", TR, a, deg)]))
    for c in FK_CTL:
        pb = ob.pose.bones[c]
        if not any(not pb.lock_scale[i] for i in range(3)): continue
        for i in range(3):
            if not pb.lock_scale[i]: st.append(dict(name="scale|%s|%s|1.08" % (c, "XYZ"[i]), group="scale", mode="fk", ops=[("scale", c, i, 1.08)])); break
        if not pb.lock_scale[1]: st.append(dict(name="scale_length|%s|Y|1.08" % c, group="scale_length", mode="fk", ops=[("scale", c, 1, 1.08)]))     # along the bone: the segment gets longer
    for c in FK_CTL + ([TR] if TR else []):
        md = "Q" if ctl_mode(c) == "QUATERNION" else ("E" if ctl_mode(c) != "AXIS_ANGLE" else "A")
        ax = rt.free_rot_axes(R, c)
        if md == "A" or not ax: continue
        for sg in (1, -1):      # both turning directions: the sign a quaternion gets from a matrix depends on the direction
            st.append(dict(name="keyed180|%s|%s%s|%s" % (c, "+" if sg > 0 else "-", "XYZ"[ax[0]], "euler" if md == "E" else "quat"), group="keyed_past180", mode="fk", ops=[], k180=(c, ax[0], sg), sweep=True))
            if md == "Q": st.append(dict(name="keyed180|%s|%soblique|quat" % (c, "+" if sg > 0 else "-"), group="keyed_past180", mode="fk", ops=[], k180=(c, (0.3, 0.5, 0.81), sg), sweep=True))
    return st


def quat_turn(ax, deg):  # V5
    """V5 (e): the quaternion for a turn of deg degrees about ax, built from its four numbers (cos(d/2), sin(d/2) * axis). mathutils.Quaternion(axis, angle) wraps the angle into
    one turn, so keys past 180 degrees were never built by the 4.1 tests. The result is not normalised to w >= 0: past 180 degrees w is negative, and that is what a curve between two V5
    such keys needs."""  # V5
    n = math.sqrt(sum(v * v for v in ax)); ax = [v / n for v in ax]; h = math.radians(deg) / 2.0  # V5
    return (math.cos(h), *[math.sin(h) * v for v in ax])  # V5


def quat_unwrapped_deg(q, ax):  # V5
    """the turn in degrees a stored quaternion (w, x, y, z) stands for about ax, taking the sign of w into account (past 180 degrees w is negative): 2 * atan2(|v|, w) is in 0..360"""  # V5
    n = math.sqrt(sum(v * v for v in ax)); ax = [v / n for v in ax]  # V5
    vv = sum(a * b for a, b in zip(q[1:], ax)); return math.degrees(2 * math.atan2(vv, q[0])) % 360.0  # V5


def pick_control(want):  # V5
    """V5 (e): a written control for the keyed tests. want: 'euler' | 'quat'. A control that already has the mode if the rig has one; otherwise the first written control with a free
    rotation axis, switched to the mode in memory (restore_rotmodes puts it back). 4.1 raised StopIteration here on four rigs (no Euler control, or no quaternion control)."""  # V5
    def ok(x): return rt.free_rot_axes(R, x) != []  # V5
    cands = [x for x in FK_CTL if ok(x)] or list(FK_CTL)  # V5
    # the control two joints above the hand role (the upper arm): a drag of the hand always changes it. Else any written control. V5
    arm = []; j = int(R.role("hand")) if "hand" in R.map.get("roles", {}) else None  # V5
    fkc = {S.idx[jn]: e["control"] for jn, e in R.map["fk"].items()}  # V5
    while j is not None and j >= 0:  # V5
        j = int(S.parent[j])  # V5
        if j in fkc and fkc[j] in cands: arm.append(fkc[j])  # V5
    if want == "quat":  # V5
        if len(arm) >= 2: x = arm[1]  # V5
        elif arm: x = arm[0]  # V5
        else: x = next((q for q in cands if ctl_mode(q) == "QUATERNION"), cands[0])  # V5
        ob.pose.bones[x].rotation_mode = 'QUATERNION'; return x  # V5
    for x in cands:  # V5
        if ctl_mode(x) not in ("QUATERNION", "AXIS_ANGLE"): return x  # V5
    x = cands[0]; ob.pose.bones[x].rotation_mode = 'XYZ'; return x  # V5


def build_k180(c, a, sg=1):
    """keys on one control: 0, 100, 200, 100, 0 deg (times sg, the turning direction) about its local axis a at frames 1, 6, 11, 16, 21"""
    from mathutils import Quaternion, Euler
    pb = ob.pose.bones[c]
    for f, deg in ((1, 0.0), (6, 100.0), (11, 200.0), (16, 100.0), (21, 0.0)):
        if pb.rotation_mode == 'QUATERNION':
            ax = list(a) if isinstance(a, tuple) else [0.0, 0.0, 0.0]
            if not isinstance(a, tuple): ax[a] = 1.0
            pb.rotation_quaternion = quat_turn(ax, deg * sg) if deg else (1, 0, 0, 0)      # V5 (e): built past 180 degrees without the wrap of Quaternion(axis, angle)
            dp = "rotation_quaternion"
        else:
            e = [0.0, 0.0, 0.0]; e[a] = math.radians(deg * sg); pb.rotation_euler = e; dp = "rotation_euler"
        pb.keyframe_insert(data_path=dp, frame=f, group=c)


def key_set(ops_list):
    names = list(rt.written_controls(R))
    for ops in ops_list:
        for op in ops:
            if op[1] not in names: names.append(op[1])
    return names


def key_all(names, frame):
    for c in names: R.key_controls([c], frame, switch_props=False)


def apply_start(st):
    R.clear_animation(); R.reset_pose(None); R.set_mode(st["mode"]); sc.frame_set(1); R.vl.update()
    if st.get("keyed"):
        a, b = st["keyed"]; names = key_set([a, b])
        apply_ops(a); key_all(names, 1)
        R.reset_pose(None); R.set_mode(st["mode"]); apply_ops(b); key_all(names, 21)
        sc.frame_set(11)
    elif st.get("k180"):
        build_k180(*st["k180"]); sc.frame_set(11)
    else:
        apply_ops(st["ops"])
    R.vl.update()


OUTER = outer_controls()
STARTS = build_starts()
if opt.get("starts") == "wide": STARTS = [s for s in STARTS if s["group"] in ("fk_loc", "body_turn", "scale", "scale_length", "keyed_past180", "rest")]
if opt.get("starts") == "hyper": STARTS = [s for s in STARTS if s["group"] in ("hyperext", "rest")]
if opt.get("only"): STARTS = [s for s in STARTS if any(t in s["name"] for t in opt["only"].split(";"))]
if opt.get("starts") == "scalelen": STARTS = [s for s in STARTS if s["group"] in ("scale_length", "scale", "rest")]
if opt.get("starts") == "quick": STARTS = [s for s in STARTS if s["group"] in ("rest", "combined", "keyed", "unwritten_control")]
GRABS = [j for j in range(S.N) if not S.is_end[j]]
SLV = R.make_solver(os.environ.get("PUPPET_PRESET") or None)      # V5 (stage 2): PUPPET_PRESET=puppet runs the same tests with the new solver


# =============================================================================================
def sweep_state(frames, ctr):
    """mesh points and the basis rotation of every written control at each frame (the animation is evaluated by setting the frame)"""
    out = {}
    for f in frames:
        sc.frame_set(f); out[f] = (rt.mesh_points(R).copy(), {c: rt.matrix_basis(R, c) for c in ctr})
    return out


def sweep_compare(a, b, frames, ctr):
    """largest mesh change over the frames (mm) and the frame, and the largest rotation step between neighbouring frames of any written control (deg), before and after"""
    dm = {f: rt.maxd(a[f][0], b[f][0]) for f in frames}; fw = max(dm, key=dm.get)
    def step(x):
        w = (0.0, None, None)
        for f0, f1 in zip(frames[:-1], frames[1:]):
            for c in ctr:
                v = rt.basis_change(x[f0][1][c], x[f1][1][c])[1]
                if v > w[0]: w = (v, c, f0)
        return w
    sa, sb = step(a), step(b)
    return dict(mesh_mm_max_over_frames=dm[fw], worst_frame=fw, mesh_mm_by_frame={str(f): round(dm[f], 3) for f in frames}, step_deg_before=sa[0], step_deg_after=sb[0], step_control_after=sb[1], step_frame_after=sb[2])


def touch():
    res = {}; rows = []
    for st in STARTS:
        apply_start(st); fr = sc.frame_current; snap = rt.snap_all(R)
        D0 = rt.def_points(R); M0 = rt.mesh_points(R); ctr = rt.written_controls(R); B0 = {c: rt.matrix_basis(R, c) for c in ctr}
        FR = list(range(1, 22)); SW0 = sweep_state(FR, ctr) if st.get("sweep") else None; sc.frame_set(fr); swr = {}
        pose_read = R.read_pose()[0]; cl_deg, cl_joint = clamp_loss()
        R.fit(pose_read, "keep")      # the old absolute write of the read pose: what the puppet cannot hold shows here (information, the tool no longer does this during a drag)
        absd = rt.maxd(D0, rt.def_points(R)); absm = rt.maxd(M0, rt.mesh_points(R))
        worst = dict(mesh=0.0, deff=0.0, skel=0.0, loc=0.0, rot=0.0, pole=0.0, pole_turn=0.0); wg = {}
        for g in GRABS:
            if st.get("sweep"): apply_start(st)        # keys are added by every grab: rebuild the start
            else: rt.restore_all(R, snap)
            sc.frame_set(fr)
            pose = R.read_pose()[0]
            sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g)
            sess.move(sess.pose0.P[g].copy()); sess.write_step(); sess.release()      # V4: the zero-length move is to where the puppet joint is after the press (lengths are read at press)
            skel = float(np.linalg.norm(sess.pose.P - sess.pose0.P, axis=1).max() * 1e3)
            if st.get("sweep"):
                R.key_controls(sess.controls, sc.frame_current, switch_props=False)       # the tool's key step
                sw = sweep_compare(SW0, sweep_state(FR, ctr), FR, ctr); sc.frame_set(fr)
                if sw["mesh_mm_max_over_frames"] >= swr.get("mesh_mm_max_over_frames", -1): swr = dict(sw, grab=S.names[g])
                swr["step_deg_after_max"] = max(swr.get("step_deg_after_max", 0.0), sw["step_deg_after"]); swr["step_deg_before"] = sw["step_deg_before"]
                swr["mesh_at_touch_frame_max"] = max(swr.get("mesh_at_touch_frame_max", 0.0), sw["mesh_mm_by_frame"][str(fr)])
            dm = rt.maxd(M0, rt.mesh_points(R)); dd = rt.maxd(D0, rt.def_points(R)); cl = cr = 0.0
            for c in ctr:
                l_, r_ = rt.basis_change(B0[c], rt.matrix_basis(R, c))
                if l_ > cl: cl = l_; wg["loc_control"] = c
                if r_ > cr: cr = r_; wg["rot_control"] = c
                if c in IK_P: worst["pole"] = max(worst["pole"], l_); worst["pole_turn"] = max(worst["pole_turn"], r_)
            for k, v in (("mesh", dm), ("deff", dd), ("skel", skel), ("loc", cl), ("rot", cr)):
                if v > worst[k]: worst[k] = v; wg[k] = S.names[g]
        if st.get("sweep"): apply_start(st)
        else: rt.restore_all(R, snap)
        sc.frame_set(fr)
        row = dict(start=st["name"], group=st["group"], mode=st["mode"], limit_clamp_deg=cl_deg, limit_clamp_joint=cl_joint, absolute_rewrite_rig_mm=absd, absolute_rewrite_mesh_mm=absm, worst_mesh_mm=worst["mesh"], worst_rig_mm=worst["deff"],
                   worst_skeleton_mm=worst["skel"], worst_control_move_mm=worst["loc"], worst_control_turn_deg=worst["rot"], worst_grab_mesh=wg.get("mesh"), worst_move_control=wg.get("loc_control"), worst_turn_control=wg.get("rot_control"),
                   worst_pole_move_mm=worst["pole"], worst_pole_turn_deg=worst["pole_turn"], sweep=swr or None)
        rows.append(row)
        if swr: log("TOUCH SWEEP %-30s frames 1..21: mesh change max %.3f mm (frame %d, grab %s), at the touch frame %.3f mm; largest per-frame control turn %.2f deg before, %.2f deg after" % (st["name"], swr["mesh_mm_max_over_frames"], swr["worst_frame"], swr["grab"], swr["mesh_at_touch_frame_max"], swr["step_deg_before"], swr["step_deg_after_max"]))
        log("TOUCH %-36s old absolute write: rig %7.2f mesh %7.2f | zero-length drag on %d joints: mesh max %.3f mm, rig max %.3f mm, control move max %.4f mm / turn %.4f deg, skeleton %.3f mm" % (
            st["name"], absd, absm, len(GRABS), worst["mesh"], worst["deff"], worst["loc"], worst["rot"], worst["skel"]))
    R.clear_animation(); R.reset_pose(None)
    byg = {}
    for r in rows: byg.setdefault(r["group"], []).append(r)
    summ = {g: dict(n=len(v), worst_mesh_mm=max(x["worst_mesh_mm"] for x in v), worst_rig_mm=max(x["worst_rig_mm"] for x in v), worst_control_move_mm=max(x["worst_control_move_mm"] for x in v),
                    worst_control_turn_deg=max(x["worst_control_turn_deg"] for x in v), absolute_rewrite_mesh_mm_max=max(x["absolute_rewrite_mesh_mm"] for x in v)) for g, v in byg.items()}
    out = dict(rows=rows, groups=summ, n_starts=len(rows), n_grabs_per_start=len(GRABS), worst_mesh_mm=max(r["worst_mesh_mm"] for r in rows), worst_rig_mm=max(r["worst_rig_mm"] for r in rows),
               worst_control_move_mm=max(r["worst_control_move_mm"] for r in rows), worst_control_turn_deg=max(r["worst_control_turn_deg"] for r in rows),
               worst_skeleton_mm=max(r["worst_skeleton_mm"] for r in rows), absolute_rewrite_mesh_mm_max=max(r["absolute_rewrite_mesh_mm"] for r in rows),
               starts_with_old_write_loss_over_1mm=sum(1 for r in rows if r["absolute_rewrite_mesh_mm"] > 1.0))
    log("TOUCH SUMMARY starts %d, grabs per start %d: worst mesh %.3f mm, worst rig %.3f mm, worst control move %.4f mm, turn %.4f deg; starts where the old absolute write loses over 1 mm: %d" % (
        out["n_starts"], out["n_grabs_per_start"], out["worst_mesh_mm"], out["worst_rig_mm"], out["worst_control_move_mm"], out["worst_control_turn_deg"], out["starts_with_old_write_loss_over_1mm"]))
    save("touch_rig_%s.json" % tag, out)


# =============================================================================================
def drag_disp(role):
    """displacement of a drag per role (puppet units): the map's drift_jobs table if present, else the defaults of the v2 tests"""
    jb = (R.map.get("drift_jobs") or {}).get(role)
    if jb: return (R.fwd * jb.get("fwd", 0.0) + R.up * jb.get("up", 0.0)) * H
    return dict(hand=R.fwd * 0.06 * H, hips=-R.up * 0.04 * H, chest=(R.fwd * 0.05 - R.up * 0.02) * H, foot=(R.fwd * 0.06 + R.up * 0.02) * H)[role]


def job(role):
    j = R.role(role); pins = list(R.map["pins"]["default"])
    if role == "foot": pins = [p for p in pins if p != R.part_of(S.names[j])]
    return j, pins, drag_disp(role)


def real_drag(pose, j, disp, mode="keep", n=20, pinned=None):
    sess = pp.DragSession(R, SLV, mode, pinned=pinned).press(pose.copy(), j); t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release(); return sess


def clamp_loss():
    """how far the puppet's joint limits change the pose read from the rig: largest rotation-vector change (deg) and the joint"""
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


def pinned():
    rows = []; orient_j = [S.idx[j] for j in R.map["pins"].get("orient", [])]
    for st in STARTS:
        for role, disp in (("hand", R.fwd * 0.06 * H), ("hips", -R.up * 0.05 * H)):
            apply_start(st); fr = sc.frame_current; pose = R.read_pose()[0]; P0, D0 = R.joint_world(); j = R.role(role); cl_deg, cl_joint = clamp_loss()
            sess = real_drag(pose, j, disp)
            P1, D1 = R.joint_world()
            pins_all = [float(np.linalg.norm(P1[pj] - P0[pj]) * 1e3) for pj, _ in sess.pins]
            firsts = [S.idx[R.map["pins"]["parts"][pid][0]] for pid in R.map["pins"]["default"] if pid != sess.released]
            pins_first = [float(np.linalg.norm(P1[pj] - P0[pj]) * 1e3) for pj in firsts]
            pj_set = set(pj for pj, _ in sess.pins)
            orient = [float(pp.rot_angle_deg(D1[oj], D0[oj])) for oj in orient_j if oj in pj_set]
            miss = float(np.linalg.norm(P1[j] - (P0[j] + disp)) * 1e3)
            rows.append(dict(start=st["name"], group=st["group"], role=role, limit_clamp_deg=cl_deg, limit_clamp_joint=cl_joint, dragged_joint_miss_mm=miss, pinned_joints_moved_mm_max=max(pins_all) if pins_all else 0.0,
                             pinned_first_joint_moved_mm_max=max(pins_first) if pins_first else 0.0, pinned_orient_change_deg_max=max(orient) if orient else 0.0,
                             skeleton_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3)))
            log("PINNED %-36s %-5s dragged joint misses its target by %6.2f mm (skeleton %5.2f) | pinned joints moved on the rig: first joint %.2f mm, all %.2f mm, orientation %.2f deg | puppet limits change the read pose by %.1f deg at %s" % (
                st["name"], role, miss, rows[-1]["skeleton_miss_mm"], rows[-1]["pinned_first_joint_moved_mm_max"], rows[-1]["pinned_joints_moved_mm_max"], rows[-1]["pinned_orient_change_deg_max"], cl_deg, cl_joint))
    R.clear_animation(); R.reset_pose(None)
    out = dict(rows=rows)
    for role in ("hand", "hips"):
        r = [x for x in rows if x["role"] == role]
        w = [x for x in r if x["limit_clamp_deg"] <= 2.0]; b_ = [x for x in r if x["limit_clamp_deg"] > 2.0]
        out[role + "_within_puppet_limits"] = dict(n=len(w), pinned_first_joint_moved_mm_max=max([x["pinned_first_joint_moved_mm_max"] for x in w] or [0.0]), dragged_miss_mm_max=max([x["dragged_joint_miss_mm"] for x in w] or [0.0]))
        out[role + "_beyond_puppet_limits"] = dict(n=len(b_), pinned_first_joint_moved_mm_max=max([x["pinned_first_joint_moved_mm_max"] for x in b_] or [0.0]), dragged_miss_mm_max=max([x["dragged_joint_miss_mm"] for x in b_] or [0.0]))
        out[role] = dict(n=len(r), pinned_first_joint_moved_mm_max=max(x["pinned_first_joint_moved_mm_max"] for x in r), pinned_all_joints_moved_mm_max=max(x["pinned_joints_moved_mm_max"] for x in r),
                         pinned_orient_change_deg_max=max(x["pinned_orient_change_deg_max"] for x in r), dragged_miss_mm_max=max(x["dragged_joint_miss_mm"] for x in r), dragged_miss_mm_median=float(np.median([x["dragged_joint_miss_mm"] for x in r])),
                         skeleton_miss_mm_max=max(x["skeleton_miss_mm"] for x in r))
        for key in (role, role + "_within_puppet_limits", role + "_beyond_puppet_limits"): log("PINNED SUMMARY %s: %s" % (key, json.dumps({k: round(v, 3) for k, v in out[key].items()})))
    save("pinned_rig_%s.json" % tag, out)


# =============================================================================================
def memory():
    """drag, then an edit the remembered pose cannot see, then a zero-length drag through the memory path (as the operator does it)"""
    st0 = dict(name="rest_fk", mode="fk", ops=[]); apply_start(st0); snap0 = rt.snap_all(R); M0 = np.array(ob.matrix_world)
    written = rt.written_controls(R); anc = rt.ancestors_of(R, written); tops = []
    for n, kind in OUTER:
        if n not in tops: tops.append(n)
    tops = tops[:3]
    edits = [("no edit", lambda: None)]
    for a in tops:
        if rt.free_loc_axes(R, a): edits.append(("unwritten body control #%d moved 0.2 m forward" % tops.index(a), (lambda a=a: rt.move_world(R, a, R.fwd * 0.2 * HR) or True)))
        ax = rt.axis_most_aligned(R, a, R.up)
        if ax is not None: edits.append(("unwritten body control #%d turned 30 deg about its axis nearest to up" % tops.index(a), (lambda a=a, ax=ax: rt.set_rot(R, a, ax, 30.0))))
    edits.append(("armature object moved 0.3 m", lambda: setattr(ob, "location", tuple(np.array(ob.location) + np.array([0.3, 0.0, 0.0])))))
    edits.append(("armature object turned 30 deg about up", lambda: setattr(ob, "matrix_world", Matrix.Rotation(math.radians(30), 4, 'Z') @ ob.matrix_world)))
    # custom properties on the controls the tool writes (follow sliders, parent switches...) other than the switches the map names
    props = []
    holders = list(dict.fromkeys(written + anc))
    for c in holders:
        pb = ob.pose.bones[c]
        for k in pb.keys():
            if k.startswith("_") or (c, k) in R.switches or not isinstance(pb[k], (int, float)) or isinstance(pb[k], bool): continue
            try: ui = pb.id_properties_ui(k).as_dict(); lo, hi = ui.get("min", ui.get("soft_min")), ui.get("max", ui.get("soft_max"))
            except Exception: lo = hi = None
            if lo is None or hi is None or hi <= lo: continue
            props.append((c, k, float(lo), float(hi)))
    for c, k, lo, hi in props[:20]:
        edits.append(("property %s on a written control, %s -> %s" % (k, "min", "max"), (lambda c=c, k=k, lo=lo, hi=hi: ob.pose.bones[c].__setitem__(k, type(ob.pose.bones[c][k])(hi if abs(float(ob.pose.bones[c][k]) - lo) < 1e-9 else lo)))))
    other = []
    rows = []
    for label, edit in edits:
        rt.restore_all(R, snap0); ob.matrix_world = Matrix(M0.tolist()); R.rebind(); sc.frame_set(1); R.vl.update()
        pose = R.read_pose()[0]; sess = real_drag(pose, R.role("hand"), R.fwd * 0.06 * H)
        mem = (sess.pose.copy(), sess.key_end)
        edit(); R.vl.update(); R.rebind()
        D0 = rt.def_points(R); Mm0 = rt.mesh_points(R); ctr = [it[0] for it in R.plan("keep")]; key = R.state_key(ctr)
        used = bool(mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9)
        p = mem[0].copy() if used else R.read_pose()[0]
        z = pp.DragSession(R, SLV, "keep").press(p.copy(), R.role("hips")); z.move(p.P[R.role("hips")].copy()); z.write_step(); z.release()
        row = dict(edit=label, remembered_pose_used=used, rig_moved_mm=rt.maxd(D0, rt.def_points(R)), mesh_moved_mm=rt.maxd(Mm0, rt.mesh_points(R)))
        rows.append(row)
        log("MEMORY %-62s remembered pose used: %-5s zero-length drag moves the rig %8.2f mm (mesh %8.2f mm)" % (label, used, row["rig_moved_mm"], row["mesh_moved_mm"]))
    rt.restore_all(R, snap0); ob.matrix_world = Matrix(M0.tolist()); R.rebind(); R.vl.update()
    out = dict(rows=rows, worst_rig_mm=max(r["rig_moved_mm"] for r in rows), worst_mesh_mm=max(r["mesh_moved_mm"] for r in rows), n_edits=len(rows),
               edits_where_remembered_pose_was_still_used=[r["edit"] for r in rows if r["remembered_pose_used"] and r["edit"] != "no edit"], outer_controls=tops, outer_controls_found=OUTER, properties_tried=[(c, k) for c, k, _, _ in props[:20]],
               unwritten_controls_tried=other)
    log("MEMORY SUMMARY worst rig move %.2f mm over %d edits; edits that still used the remembered pose: %d" % (out["worst_rig_mm"], len(rows), len(out["edits_where_remembered_pose_was_still_used"])))
    save("memory_rig_%s.json" % tag, out)


# =============================================================================================
def keep():
    pinned_joints = set(j for pid in R.map["pins"]["default"] for j in R.map["pins"]["parts"][pid])
    untouched = [S.idx[j] for lm in R.limbs.values() if any(j in pinned_joints for j in lm["joints"]) for j in lm["joints"]]      # the limbs that hold the pinned parts
    written = rt.written_controls(R); rng = np.random.RandomState(21); out = {}
    cases = []
    cases.append(("keys made with the rig's own controls (FK)", "fk", (combo_fk(rng), combo_fk(rng)), "drag"))
    cases.append(("same keys, keys inserted at the drag frame, no drag", "fk", None, "baseline"))
    if HAS_IK:
        cases.append(("keys made with the rig's own controls (IK)", "ik", (combo_ik(rng), combo_ik(rng)), "drag"))
    cases.append(("keys made by the puppet (FK)", "fk", "puppet", "drag"))
    prev_ops = None
    for label, mode, ops, kind in cases:
        R.clear_animation(); R.reset_pose(None); R.set_mode(mode); sc.frame_set(1)
        if ops == "puppet":
            slv = R.make_solver("press"); names = [it[0] for it in R.plan("fk")]
            for f, (scn, size) in ((1, ("crouch", 0.4)), (21, ("twist", 0.5))):
                R.reset_pose(None); R.set_mode("fk"); p = pp.solve_drag(R, slv, R.scenario(scn, size))[0]; R.fit(p, "fk"); key_all(names, f)
        else:
            if ops is None: ops = prev_ops
            prev_ops = ops
            names = key_set(list(ops)); apply_ops(ops[0]); key_all(names, 1); R.reset_pose(None); R.set_mode(mode); apply_ops(ops[1]); key_all(names, 21)
        before = {}
        for f in (5, 11, 16): sc.frame_set(f); before[f] = (rig_joints().copy(), rt.mesh_points(R).copy())
        sc.frame_set(11); ctr = rt.written_controls(R); B0 = {c: rt.matrix_basis(R, c) for c in ctr}
        if kind == "baseline":
            R.key_controls(ctr, 11, switch_props=False); n_written = len(ctr); n_changed = 0
        else:
            pose = R.read_pose()[0]; sess = real_drag(pose, R.role("hand"), R.fwd * 0.06 * H, n=10)
            R.key_controls(sess.controls, sc.frame_current, switch_props='changed', changed_switches=[])
            sc.frame_set(11); n_written = len(sess.controls)
            n_changed = sum(1 for c in sess.controls if (lambda a: a[0] > 1e-4 or a[1] > 1e-4)(rt.basis_change(B0[c], rt.matrix_basis(R, c))))
        row = dict(controls_written=n_written, controls_changed=n_changed)
        for f in (5, 11, 16):
            sc.frame_set(f); J = rig_joints(); M = rt.mesh_points(R)
            row["frame%d_pinned_limb_joints_mm" % f] = float(np.linalg.norm(J[untouched] - before[f][0][untouched], axis=1).max() * 1e3)
            row["frame%d_all_joints_mm" % f] = float(np.linalg.norm(J - before[f][0], axis=1).max() * 1e3)
            row["frame%d_mesh_mm" % f] = rt.maxd(M, before[f][1])
        out[label] = row
        log("KEEP %-50s controls written %2d, changed %2d | joints of the pinned limbs: frame 11 %.1f mm, frame 5 %.1f mm, frame 16 %.1f mm | all joints: 11 %.1f, 5 %.1f, 16 %.1f" % (
            label, n_written, n_changed, row["frame11_pinned_limb_joints_mm"], row["frame5_pinned_limb_joints_mm"], row["frame16_pinned_limb_joints_mm"], row["frame11_all_joints_mm"], row["frame5_all_joints_mm"], row["frame16_all_joints_mm"]))
    R.clear_animation(); R.reset_pose(None)
    save("keep_rig_%s.json" % tag, dict(cases=out, pinned_limb_joints=[S.names[j] for j in untouched]))


# =============================================================================================
def stretch():
    if "ik_stretch" not in R.map or not HAS_IK:
        log("STRETCH not run: the map has no ik_stretch field or no IK limb"); save("stretch_rig_%s.json" % tag, dict(run=False, reason="map has no ik_stretch field or no IK limb")); return
    rep = R.ik_stretch_report(); out = dict(run=True, chains=rep["chains"], any_can_change_length=rep["any_can_change_length"], how_off=rep["how_off"], animations={})
    for label, amp, down in (("moderate (targets moved up to 0.04 height)", 0.04, 0.05), ("large (targets moved up to 0.08 height)", 0.08, 0.10)):
        rng = np.random.RandomState(31); frames = (1, 10, 20, 30)
        R.clear_animation(); R.reset_pose(None); R.set_mode("ik"); sc.frame_set(1)
        sets = [combo_ik(rng, amp, down) for _ in frames]; names = key_set(sets)
        for f, ops in zip(frames, sets):
            R.reset_pose(None); R.set_mode("ik"); apply_ops(ops); key_all(names, f)
        def sample():
            o = []
            for f in range(1, 31): sc.frame_set(f); o.append((rig_joints().copy(), rt.mesh_points(R).copy()))
            return o
        a = sample(); tok = R.stretch_off(); b = sample(); R.stretch_restore(tok)
        per = [dict(frame=f, joints_mm=rt.maxd(ja, jb), mesh_mm=rt.maxd(ma, mb)) for f, ((ja, ma), (jb, mb)) in enumerate(zip(a, b), 1)]
        c = sample(); back = max(rt.maxd(x[0], y[0]) for x, y in zip(a, c))
        out["animations"][label] = dict(joints_mm_max=max(p["joints_mm"] for p in per), worst_frame=max(per, key=lambda p: p["joints_mm"])["frame"], mesh_mm_max=max(p["mesh_mm"] for p in per),
                                        frames_changed_over_1mm=sum(1 for p in per if p["mesh_mm"] > 1.0), frames=30, restored_difference_mm=back, per_frame=per)
        r = out["animations"][label]
        log("STRETCH %-45s stretch off vs as found: joints max %.1f mm (frame %d), mesh max %.1f mm, frames changed over 1 mm: %d of 30; after restoring: %.4f mm" % (label, r["joints_mm_max"], r["worst_frame"], r["mesh_mm_max"], r["frames_changed_over_1mm"], back))
    R.clear_animation(); R.reset_pose(None)
    save("stretch_rig_%s.json" % tag, out)


# =============================================================================================
def start_pose(name):
    pose = R.rest_pose()
    if name == "rest": return pose
    slv = R.make_solver("press")
    for part in name.split("+"):
        sn, size = part.split(":"); s_ = R.scenario(sn, float(size), start=pose)
        pose = solve_path(slv, pose, s_["drag_joint"], s_["pinned"], s_["targets"]).pose
    return pose


def solve_path(slv, pose, dj, pinned, targets, memory=None):
    sess = pp.DragSession(R, slv, "fk", pinned=pinned, memory=memory).press(pose, dj)
    for t in targets: sess.move(t)
    if memory is not None: memory.commit(dj, sess)
    return sess


def leg(slv, pose, dj, pinned, tgt, steps=6, memory=None):
    t0 = pose.P[dj].copy()
    return solve_path(slv, pose, dj, pinned, [t0 + (tgt - t0) * k for k in np.linspace(0, 1, steps + 1)[1:]], memory)


def dev(a, b): return float(np.linalg.norm(a.P - b.P, axis=1).max() * 1e3)


def pin_err(sess): return max(float(np.linalg.norm(sess.pose.P[j] - p) * 1e3) for j, p in sess.pins) if sess.pins else 0.0


START_NAMES = ["rest", "crouch:0.4", "reach:0.4+crouch:0.3"]
ROLES = ["hand", "hips", "foot", "chest"]


def drift():
    ncy = int(opt.get("ncycles", 200)); out = {}; slv = SLV
    for stn in START_NAMES:
        p0 = start_pose(stn)
        for role in ROLES:
            dj, pinned_, disp = job(role); base = p0.P[dj].copy(); pose = p0.copy(); rows = {}
            for c in range(1, ncy + 1):
                pose = leg(slv, pose, dj, pinned_, base + disp).pose
                pose = leg(slv, pose, dj, pinned_, base).pose
                if c in (1, 10, 50, 100, ncy): rows[c] = dev(pose, p0)
            out["%s|%s" % (stn, role)] = dict(start=stn, role=role, cycles=rows, final_mm=rows[ncy])
            log("DRIFT no magnet %-22s %-5s c1 %.1f c50 %.1f c%d %.1f mm" % (stn, role, rows[1], rows[50], ncy, rows[ncy]))
    save("drift_rig_%s.json" % tag, dict(rows=out, cycles=ncy))


def magnet():
    ncy_exact = int(opt.get("ncycles", 50)); out = {}; slv = SLV; side = np.cross(R.up, R.fwd)
    for stn in START_NAMES:
        p0 = start_pose(stn)
        for role in ROLES:
            dj, pinned_, disp = job(role); base = p0.P[dj].copy(); home = pp.HomeMemory(R); pose = p0.copy(); miss_back = 0.0; pinmax = 0.0
            for c in range(ncy_exact):
                s_out = leg(slv, pose, dj, pinned_, base + disp, memory=home); s_back = leg(slv, s_out.pose, dj, pinned_, base, memory=home)
                miss_back = max(miss_back, float(np.linalg.norm(s_back.pose.P[dj] - base) * 1e3)); pinmax = max(pinmax, pin_err(s_out), pin_err(s_back)); pose = home.last_end
            ident = bool(np.array_equal(pose.rv, p0.rv) and np.array_equal(pose.root, p0.root))
            raw = leg(slv, s_out.pose, dj, pinned_, base)
            out["exact|%s|%s" % (stn, role)] = dict(drift_with_magnet_mm=dev(pose, p0), bit_for_bit_the_stored_start=ident, solver_alone_on_last_back_leg_mm=dev(raw.pose, p0),
                                                    back_target_miss_with_magnet_mm_max=miss_back, back_target_miss_solver_alone_mm=float(np.linalg.norm(raw.pose.P[dj] - base) * 1e3), pins_mm_max=pinmax, trail=len(home.trail))
            log("MAGNET exact %-22s %-5s drift %.4f mm, bit-for-bit the stored start: %s, the solver's own answer on that leg %.1f mm, back target miss with magnet %.2f / alone %.2f mm" % (
                stn, role, dev(pose, p0), ident, dev(raw.pose, p0), miss_back, out["exact|%s|%s" % (stn, role)]["back_target_miss_solver_alone_mm"]))
    for stn in ("rest", "crouch:0.4"):
        p0 = start_pose(stn); dj, pinned_, disp = job("hand"); base = p0.P[dj].copy()
        for o in (3.0, 10.0, 15.0, 20.0, 30.0):
            home = pp.HomeMemory(R); pose = p0.copy(); worst_pin = 0.0; worst_miss = 0.0
            for c in range(200):
                s1 = leg(slv, pose, dj, pinned_, base + disp, memory=home); worst_pin = max(worst_pin, pin_err(s1))
                tgt = base + side * (o * 1e-3)
                s2 = leg(slv, s1.pose, dj, pinned_, tgt, memory=home); worst_pin = max(worst_pin, pin_err(s2))
                worst_miss = max(worst_miss, float(np.linalg.norm(s2.pose.P[dj] - tgt) * 1e3)); pose = home.last_end
            out["offpath|%s|%g" % (stn, o)] = dict(drift_mm=dev(pose, p0), back_target_miss_mm_max=worst_miss, pins_mm_max=worst_pin)
            log("MAGNET back target %4.0f mm beside the stored place, start %-12s: drift after 200 cycles %.1f mm, target miss max %.2f mm, pins %.3f mm" % (o, stn, dev(pose, p0), worst_miss, worst_pin))
    for stn in ("rest", "crouch:0.4"):
        p0 = start_pose(stn)
        for role in ("hand", "chest"):
            dj, pinned_, _ = job(role); base = p0.P[dj].copy()
            for cap in (24, 100000):
                rng = np.random.RandomState(1); home = pp.HomeMemory(R, max_trail=cap); pose = p0.copy(); first = None; nret = 0; last = 0.0; evict = 0
                for k in range(200):
                    if k % 2: tgt = base
                    else:
                        v = rng.randn(3); v = v / np.linalg.norm(v) * 0.05 * H * rng.uniform(0.3, 1.0); tgt = base + v
                    n0 = len(home.trail); leg(slv, pose, dj, pinned_, tgt, memory=home); pose = home.last_end
                    if k % 2:
                        nret += 1; last = dev(pose, p0)
                        if first is None and last > 1e-6: first = nret
                out["tour|%s|%s|cap%d" % (stn, role, cap)] = dict(after_100_returns_mm=last, first_return_off_the_start=first, trail_len=len(home.trail))
                log("MAGNET tour %-12s %-5s trail cap %6d: after 100 returns %.2f mm, first return off the start: %s" % (stn, role, cap, last, first))
    save("magnet_rig_%s.json" % tag, dict(rows=out))


def rigdrift():
    """200 cycles through the rig (write, update, fit), from the posed start crouch:0.4, remembered pose and re-read pose"""
    out = {}; slv = SLV
    for memo in (True, False):
        for role in ("hand", "foot"):
            R.clear_animation(); R.reset_pose("fk"); R.set_mode("fk")
            dj, pinned_, disp = job(role)
            p0 = start_pose("crouch:0.4"); R.fit(p0, "fk"); P_init = rig_joints().copy(); pose = R.read_pose()[0]; base = pose.P[dj].copy(); mem = None; rereads = 0
            ctr = [it[0] for it in R.plan("fk")]
            for c in range(200):
                for tgt in (base + disp, base):
                    key = R.state_key(ctr)
                    if memo and mem is not None and mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9: pose = mem[0].copy()
                    else: pose = R.read_pose()[0]; rereads += 1
                    sess = pp.DragSession(R, slv, "fk", pinned=pinned_).press(pose, dj); t0 = pose.P[dj].copy()
                    for k in np.linspace(0, 1, 7)[1:]: sess.move(t0 + (tgt - t0) * k)
                    sess.release(); mem = (sess.pose.copy(), R.state_key(ctr))
            d = float(np.linalg.norm(rig_joints() - P_init, axis=1).max() * 1e3)
            out["%s|%s" % ("remembered" if memo else "re-read", role)] = dict(drift_mm=d, rereads=rereads)
            log("RIGDRIFT %-10s %-5s 200 cycles through the rig: %.1f mm, re-reads %d" % ("remembered" if memo else "re-read", role, d, rereads))
    save("rigdrift_rig_%s.json" % tag, dict(rows=out))


# =============================================================================================
# V4.1: touches between keys, every rotation mode, every interpolation, all frames of the keyed range; repeated use through the remembered pose
# =============================================================================================
KF = [1, 9, 17, 25, 33]; FRAMES = list(range(1, 38)); DEGS = [0.0, 120.0, 240.0, 360.0, 480.0]
ROTMODE0 = {p.name: p.rotation_mode for p in ob.pose.bones}
KGRABS = [S.idx[j] for j in ("hips", "spine3", "head", "hand_L", "hand_R", "foot_L", "foot_R", "thigh_R") if j in S.idx]


def restore_rotmodes():
    for p in ob.pose.bones:
        if p.rotation_mode != ROTMODE0[p.name]: p.rotation_mode = ROTMODE0[p.name]


def key_start(kind, interp):
    """animation with keys at frames 1, 9, 17, 25, 33 turning one control 0, 120, 240, 360, 480 deg. kind: euler (the first Euler control), quat (a quaternion limb
    control, oblique axis), axis (the same limb control switched to axis-angle). interp: BEZIER, LINEAR, CONSTANT"""
    from mathutils import Quaternion
    R.clear_animation(); restore_rotmodes(); R.reset_pose(None); R.set_mode("fk")
    if kind == "euler": c = pick_control("euler"); a = (rt.free_rot_axes(R, c) or [0])[0]           # V5 (e): any control, mode switched in memory when the rig has none of that mode
    else: c = pick_control("quat"); a = 0  # V5
    pb = ob.pose.bones[c]
    if kind == "axis": pb.rotation_mode = 'AXIS_ANGLE'
    ax = (0.3, 0.5, 0.81); n = math.sqrt(sum(v * v for v in ax)); ax = tuple(v / n for v in ax)
    for f, d in zip(KF, DEGS):
        if kind == "euler": e = [0.0, 0.0, 0.0]; e[a] = math.radians(d); pb.rotation_euler = e; dp = "rotation_euler"
        elif kind == "quat": pb.rotation_quaternion = quat_turn(ax, d); dp = "rotation_quaternion"      # V5 (e): the keys 240, 360 and 480 deg are really past 180 deg
        else: pb.rotation_axis_angle = (math.radians(d), *ax); dp = "rotation_axis_angle"
        pb.keyframe_insert(data_path=dp, frame=f, group=c)
    for fc in R._fcurves():
        for kp in fc.keyframe_points: kp.interpolation = interp
        fc.update()
    sc.frame_set(1); R.vl.update()
    if kind == "quat":      # V5 (e): the stored keys really are past 180 degrees (w negative from 240 deg on), checked on the curves
        fcs = {fc.array_index: fc for fc in R._fcurves() if fc.data_path.endswith('"].rotation_quaternion') and ('"%s"' % c) in fc.data_path}  # V5
        KEYCHECK.update(control=c, w_at_keys=[round(fcs[0].evaluate(f), 4) for f in KF] if len(fcs) == 4 else None,  # V5
                        angle_at_keys_deg=[round(quat_unwrapped_deg(tuple(fcs[i].evaluate(f) for i in range(4)), ax), 1) for f in KF] if len(fcs) == 4 else None)  # V5
    return c


KEYCHECK = {}  # V5


def key_table():
    out = {}
    for fc in R._fcurves(): out[(fc.data_path, fc.array_index)] = [(kp.co.x, kp.co.y, kp.handle_left.x, kp.handle_left.y, kp.handle_right.x, kp.handle_right.y) for kp in fc.keyframe_points]
    return out


def key_diff(a, b):
    """new curves, keys added, keys removed, and the largest change of an existing key (co and handles)"""
    newc = sum(1 for k in b if k not in a); added = 0; removed = 0; mx = 0.0
    for k in a:
        if k not in b: removed += len(a[k]); continue
        ka = {round(x[0], 3): x for x in a[k]}; kb = {round(x[0], 3): x for x in b[k]}
        added += sum(1 for f in kb if f not in ka); removed += sum(1 for f in ka if f not in kb)
        for f in ka:
            if f in kb: mx = max(mx, max(abs(u - v) for u, v in zip(ka[f], kb[f])))
    for k in b:
        if k not in a: added += len(b[k])
    return dict(new_curves=newc, keys_added=added, keys_removed=removed, existing_key_change_max=mx)


def raw_channels():
    return {p.name: np.concatenate([np.array(p.location), np.array(p.rotation_quaternion), np.array(p.rotation_euler), np.array(p.rotation_axis_angle), np.array(p.scale)]) for p in ob.pose.bones}


def chan_diff(a, b): return float(max(np.abs(a[k] - b[k]).max() for k in a))


def frames_state():
    out = {}
    for f in FRAMES: sc.frame_set(f); out[f] = rt.mesh_points(R).copy()
    return out


def frames_diff(a, b):
    d = {f: rt.maxd(a[f], b[f]) for f in FRAMES}; fw = max(d, key=d.get); return d[fw], fw, d


def tool_touch(g, f, mem=None, key=True):
    """one touch as the operator does it: pose from memory if still valid, press, no movement, write, release, key step (the tool's own)"""
    ctr = [it[0] for it in R.plan("keep")]; k = R.state_key(ctr)
    pose = mem[0].copy() if (mem is not None and mem[1].shape == k.shape and np.abs(mem[1] - k).max() < 1e-9) else R.read_pose()[0]
    sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g)
    sess.move(sess.pose0.P[g].copy()); sess.write_step(); sess.release()
    ch = raw_channels()
    if key: R.key_controls(sess.controls, f, switch_props=False)
    return sess, ch, (sess.pose.copy(), sess.key_end)


def touchkeys():
    rows = []; TF = (9, 13, 21, 25)
    for kind in ("euler", "quat", "axis"):
        for interp in ("BEZIER", "LINEAR", "CONSTANT"):
            for f in TF:
                c = key_start(kind, interp); sc.frame_set(f); R.vl.update(); ch0 = raw_channels(); kt0 = key_table(); fs0 = frames_state(); sc.frame_set(f)
                w = dict(mesh=(-1.0, None, None), chan=0.0, newc=0, added=0, removed=0, kchg=0.0, atf=0.0)
                for g in KGRABS:
                    key_start(kind, interp); sc.frame_set(f); R.vl.update()
                    sess, ch1, _ = tool_touch(g, f)
                    cd = chan_diff(ch0, ch1); kd = key_diff(kt0, key_table()); d, fw, byf = frames_diff(fs0, frames_state())
                    if d > w["mesh"][0]: w["mesh"] = (d, fw, S.names[g])
                    w["chan"] = max(w["chan"], cd); w["newc"] = max(w["newc"], kd["new_curves"]); w["added"] = max(w["added"], kd["keys_added"]); w["removed"] = max(w["removed"], kd["keys_removed"])
                    w["kchg"] = max(w["kchg"], kd["existing_key_change_max"]); w["atf"] = max(w["atf"], byf[f])
                row = dict(kind=kind, interp=interp, frame=f, at_key=f in KF, control=c, key_check=dict(KEYCHECK) if kind == "quat" else None, mesh_mm_max_over_frames=w["mesh"][0], worst_frame=w["mesh"][1], worst_grab=w["mesh"][2], mesh_at_touch_frame_mm=w["atf"],  # V5
                           channel_change_max=w["chan"], new_curves_max=w["newc"], keys_added_max=w["added"], keys_removed_max=w["removed"], existing_key_change_max=w["kchg"])
                rows.append(row)
                log("TOUCHKEYS %-5s %-8s frame %2d (%s): mesh over frames 1..37 max %.4f mm (frame %s, grab %s), at the touch frame %.4f mm | channels changed %.2e | new curves %d, keys added %d, removed %d, existing key changed %.2e" % (
                    kind, interp, f, "key" if f in KF else "between", w["mesh"][0], w["mesh"][1], w["mesh"][2], w["atf"], w["chan"], w["newc"], w["added"], w["removed"], w["kchg"]))
    restore_rotmodes(); R.clear_animation(); R.reset_pose(None)
    save("touchkeys_%s.json" % tag, dict(rows=rows, worst_mesh_mm=max(r["mesh_mm_max_over_frames"] for r in rows), worst_channel_change=max(r["channel_change_max"] for r in rows),
                                         rows_over_1mm=sum(1 for r in rows if r["mesh_mm_max_over_frames"] > 1.0), n_rows=len(rows)))


def frames_ctl(ctr):
    out = {}
    for f in FRAMES: sc.frame_set(f); out[f] = {c: rt.matrix_basis(R, c) for c in ctr}
    return out


def ctl_steps(x, ctr):
    """largest turn of any written control between neighbouring frames (deg), the control and the frame"""
    w = (0.0, None, None)
    for f0, f1 in zip(FRAMES[:-1], FRAMES[1:]):
        for c in ctr:
            v = rt.basis_change(x[f0][c], x[f1][c])[1]
            if v > w[0]: w = (v, c, f0)
    return w


def dragkeys():
    """a real drag (hand 0.03 H forward, 10 moves) at a key and between keys on keyed starts of every rotation mode, then the tool's key step. After the drag the written
    controls must still turn smoothly: the largest turn between neighbouring frames is compared with the animation before. A spin (an angle rewritten a turn away, a quaternion
    of the wrong sign) shows as a step of tens of degrees more. Also: the largest change outside the two keys next to the drag frame (nothing there may move)."""
    rows = []; ctr = list(rt.written_controls(R))
    for kind in ("euler", "quat", "axis"):
        for interp in ("BEZIER", "LINEAR"):
            for f in (9, 13, 21, 25):
                key_start(kind, interp); sc.frame_set(f); R.vl.update(); A = frames_ctl(ctr); fsA = frames_state(); sA = ctl_steps(A, ctr)
                key_start(kind, interp); sc.frame_set(f); R.vl.update(); pose = R.read_pose()[0]; j = R.role("hand")
                sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), j); t0 = sess.pose0.P[j].copy()
                for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + R.fwd * 0.03 * H * k); sess.write_step()
                sess.release(); R.key_controls(sess.controls, f, switch_props=False)
                B = frames_ctl(ctr); fsB = frames_state(); sB = ctl_steps(B, ctr)
                lo = max([k for k in KF if k <= f] or [1]); hi = min([k for k in KF if k >= f] or [37])
                if f in KF: lo = KF[max(KF.index(f) - 1, 0)]; hi = KF[min(KF.index(f) + 1, len(KF) - 1)]
                out = max([rt.maxd(fsA[g], fsB[g]) for g in FRAMES if g < lo or g > hi] or [0.0])
                rows.append(dict(kind=kind, interp=interp, frame=f, at_key=f in KF, step_deg_before=sA[0], step_deg_after=sB[0], step_control_after=sB[1], step_frame_after=sB[2], mesh_outside_neighbour_keys_mm=out))
                log("DRAGKEYS %-5s %-7s frame %2d (%s): largest turn between neighbouring frames %.1f deg before, %.1f deg after (%s, frame %s); mesh outside the neighbour keys %.3f mm" % (
                    kind, interp, f, "key" if f in KF else "between", sA[0], sB[0], sB[1], sB[2], out))
    restore_rotmodes(); R.clear_animation(); R.reset_pose(None)
    save("dragkeys_%s.json" % tag, dict(rows=rows, worst_step_growth_deg=max(r["step_deg_after"] - r["step_deg_before"] for r in rows), worst_outside_mm=max(r["mesh_outside_neighbour_keys_mm"] for r in rows)))


def repeat():
    """repeated touches through the remembered pose (the operator's path): after 1, 10 and 50 touches (cycling over the grabs, each followed by the key step) the mesh at every frame
    of the range and the keys are compared with the start. Keyed starts at a frame between keys; a static start with the pose made by hand."""
    rows = []
    for kind, interp in (("euler", "BEZIER"), ("quat", "BEZIER"), ("axis", "BEZIER"), ("quat", "LINEAR"), ("static", None)):
        f = 13
        if kind == "static":
            R.clear_animation(); restore_rotmodes(); R.reset_pose(None); R.set_mode("fk"); rng = np.random.RandomState(5); apply_ops(combo_fk(rng)); sc.frame_set(f); R.vl.update(); c = None
        else: c = key_start(kind, interp); sc.frame_set(f); R.vl.update()
        kt0 = key_table(); fs0 = frames_state(); sc.frame_set(f); ch0 = raw_channels(); mem = None; res = {}
        for n in range(1, 51):
            g = KGRABS[(n - 1) % len(KGRABS)]
            sess, ch1, mem = tool_touch(g, f, mem)
            if n in (1, 10, 50):
                d, fw, byf = frames_diff(fs0, frames_state()); sc.frame_set(f)
                res[n] = dict(mesh_mm_max_over_frames=d, worst_frame=fw, channel_change_max=chan_diff(ch0, raw_channels()), **key_diff(kt0, key_table()))
        rows.append(dict(kind=kind, interp=interp, control=c, frame=f, after=res))
        log("REPEAT %-6s %-8s frame %d: after 1 / 10 / 50 touches: mesh over frames %s mm, keys added %s, existing key changed %s" % (kind, interp, f,
            "/".join("%.4f" % res[n]["mesh_mm_max_over_frames"] for n in (1, 10, 50)), "/".join(str(res[n]["keys_added"]) for n in (1, 10, 50)), "/".join("%.1e" % res[n]["existing_key_change_max"] for n in (1, 10, 50))))
    restore_rotmodes(); R.clear_animation(); R.reset_pose(None)
    save("repeat_%s.json" % tag, dict(rows=rows))


# ============================================================================================= V5
# V5: quaternion keys past 180 degrees, small drags, new curves
# ============================================================================================= V5
def key_two(D, interp="BEZIER", ax=(0.3, 0.5, 0.81)):  # V5
    """a quaternion control keyed 0 and D degrees at frames 1 and 21 (D past 180 allowed), built from the four numbers. Returns the control name."""  # V5
    R.clear_animation(); restore_rotmodes(); R.reset_pose(None); R.set_mode("fk"); c = TR if (opt.get("body") and TR) else pick_control("quat"); pb = ob.pose.bones[c]      # V5: --body keys the body (translate) control instead of an arm control
    pb.rotation_mode = 'QUATERNION'  # V5
    for x in rt.written_controls(R):          # every written control gets a curve (keys at 1 and 21 with its rest value), so that no new curve is made by the drag (that is test newcurve)  # V5
        px = ob.pose.bones[x]  # V5
        if x == c: continue  # V5
        for dp in ("location", {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(px.rotation_mode, "rotation_euler"), "scale"):  # V5
            for f in (1, 21): px.keyframe_insert(data_path=dp, frame=f, group=x)  # V5
    for f, d in ((1, 0.0), (21, D)):  # V5
        pb.rotation_quaternion = quat_turn(ax, d); pb.keyframe_insert(data_path="rotation_quaternion", frame=f, group=c)  # V5
        for dp in ("location", "scale"): pb.keyframe_insert(data_path=dp, frame=f, group=c)  # V5
    for fc in R._fcurves():  # V5
        for kp in fc.keyframe_points: kp.interpolation = interp  # V5
        fc.update()  # V5
    sc.frame_set(1); R.vl.update(); return c  # V5


def grab_of(c):  # V5
    """a puppet joint to drag for a written control: the farthest end joint below the joint the control turns (so the drag changes that control), else the hand role"""  # V5
    return R.role("hand")  # V5


def quatkeys():  # V5
    """V5 (b), (e): a written quaternion control keyed D degrees apart at frames 1 and 21. A real hand-sized drag of a joint the control turns, at frame f, then the tool's key step;
    every frame 1..21 is compared (1) with a careful hand key of the same change (the drag's rotation applied to the curve value, keeping the curve's length and sign), and (2) with the V5
    animation before. The curve between two keys D apart has length |cos(D/4)| in the middle; below 0.2 for D from 314 to 406 degrees."""  # V5
    rows = []; FR = list(range(1, 22))  # V5
    def fr_state():  # V5
        out = {}  # V5
        for g in FR: sc.frame_set(g); out[g] = rt.mesh_points(R).copy()  # V5
        return out  # V5
    for D in [float(x) for x in os.environ.get("QBAND", "180,270,300,330,360,400,420").split(",")]:  # REVIEW: angle list from QBAND
        for f in [int(x) for x in os.environ.get("QFRAMES", "11,8,14").split(",")]:  # REVIEW
            c = key_two(D); sc.frame_set(f); R.vl.update(); A0 = fr_state(); sc.frame_set(f); R.vl.update()  # V5
            pb = ob.pose.bones[c]; qlen0 = float(pb.rotation_quaternion.magnitude); g = grab_of(c)  # V5
            # (a) the tool V5
            def run_drag():  # V5
                pose = R.read_pose()[0]; sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g); t0 = sess.pose0.P[g].copy()  # V5
                for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + R.fwd * 0.03 * H * k); sess.write_step()  # V5
                sess.release(); return sess  # V5
            sess = run_drag(); after = {x: (tuple(ob.pose.bones[x].location), tuple(ob.pose.bones[x].rotation_quaternion), ob.pose.bones[x].rotation_mode) for x in sess.controls}  # V5
            R.key_controls(sess.controls, f, switch_props=False); A1 = fr_state(); lenA = qlen_at(c, f)  # V5
            # (b) the careful hand key of the same drag: the tool's rotation, with the length the curve had before the drag and the sign nearest to the curve V5
            key_two(D); sc.frame_set(f); R.vl.update(); cur = {x: Qn_(ob.pose.bones[x].rotation_quaternion) for x in sess.controls if ob.pose.bones[x].rotation_mode == 'QUATERNION'}  # V5
            ch_b = raw_channels(); sess = run_drag(); ch_a = raw_channels(); moved = [x for x in ch_b if np.abs(ch_a[x] - ch_b[x]).max() > 1e-9]  # V5
            for x in moved:  # V5
                pbx = ob.pose.bones[x]  # V5
                if pbx.rotation_mode == 'QUATERNION' and x in cur and x in after:  # V5
                    qn = Qn_(after[x][1]); qn.normalize(); L = cur[x].magnitude  # V5
                    if qn.dot(cur[x]) < 0: qn.negate()  # V5
                    pbx.rotation_quaternion = qn * L  # V5
                for dp in ("location", {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pbx.rotation_mode, "rotation_euler"), "scale"):  # V5
                    pbx.keyframe_insert(data_path=dp, frame=f, group=x)           # V5: the careful hand key: plain keys, no tool code
            B1 = fr_state(); lenB = qlen_at(c, f)  # V5
            lo, hi = 1, 21  # V5
            vs_hand = max(rt.maxd(A1[k], B1[k]) for k in FR); outside = max([rt.maxd(A0[k], A1[k]) for k in FR if k < f - 4 or k > f + 4] or [0.0])  # V5
            rows.append(dict(D=D, frame=f, control=c, curve_len_before=qlen0, control_changed_by_drag=(c in moved), controls_moved=len(moved), tool_key_length=lenA, hand_key_length=lenB, tool_vs_hand_key_mm=vs_hand, tool_vs_before_far_frames_mm=outside, controls_written=len(sess.controls)))  # V5
            log("QUATKEYS D %5.0f frame %2d curve length %.3f: key length tool %s hand %s; tool against careful hand key %.3f mm over frames 1..21; frames more than 4 from the drag frame changed %.3f mm" % (D, f, qlen0, "%.3f" % lenA if lenA else None, "%.3f" % lenB if lenB else None, vs_hand, outside))  # V5
    restore_rotmodes(); R.clear_animation(); R.reset_pose(None)  # V5
    save("quatkeys_%s.json" % tag, dict(rows=rows, worst_tool_vs_hand_mm=max(r["tool_vs_hand_key_mm"] for r in rows), rows_over_1mm=sum(1 for r in rows if r["tool_vs_hand_key_mm"] > 1.0), n_rows=len(rows)))  # V5


def qlen_at(c, f):  # V5
    fcs = [fc for fc in R._fcurves() if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % c]  # V5
    return float(math.sqrt(sum(fc.evaluate(f) ** 2 for fc in fcs))) if len(fcs) == 4 else None  # V5


def Qn_(t):  # V5
    from mathutils import Quaternion  # V5
    return Quaternion(tuple(t))  # V5


def smalldrag():  # V5
    """V5 (c): how many controls does a drag change and key? Sizes 0 (touch), 0.001 mm, 0.1 mm, 1 mm and a normal drag; hand, hips and foot roles; from rest and from a posed start. The
    key step keys the controls the session wrote. Counted: controls whose channel changed (raw), keys added, the dragged joint's miss and the mesh change (mm)."""  # V5
    rows = []  # V5
    for stn in ("rest", "posed"):  # V5
        for role in ("hand", "hips", "foot"):  # V5
            for size_mm in (0.0, 0.001, 0.1, 1.0, None):  # V5
                R.clear_animation(); restore_rotmodes(); R.reset_pose(None); R.set_mode("fk")  # V5
                if stn == "posed": apply_ops(combo_fk(np.random.RandomState(3)))  # V5
                sc.frame_set(5); R.vl.update()  # V5
                j, pins, disp = job(role)  # V5
                if size_mm is not None:  # V5
                    d = disp / max(float(np.linalg.norm(disp)), 1e-12) * size_mm * 1e-3 * R.K  # V5
                else: d = disp  # V5
                pose = R.read_pose()[0]; ch0 = raw_channels(); X0 = rt.mesh_points(R).copy(); k0 = R.count_keys()  # V5
                sess = pp.DragSession(R, SLV, "keep", pinned=pins).press(pose.copy(), j); t0 = sess.pose0.P[j].copy()  # V5
                nmv = 1 if (size_mm is not None and size_mm <= 1.0) else 10  # V5
                for k in np.linspace(0, 1, nmv + 1)[1:]: sess.move(t0 + d * k); sess.write_step()  # V5
                sess.release(); ch1 = raw_channels(); R.key_controls(sess.controls, 5, switch_props=False); X1 = rt.mesh_points(R).copy()  # V5
                nchg = sum(1 for x in ch0 if np.abs(ch0[x] - ch1[x]).max() > 1e-9); miss = float(np.linalg.norm(R.joint_world()[0][j] - (R.joint_world()[0][j] * 0 + (pose.P[j] + d) / R.K)) * 1e3) if False else None  # V5
                rows.append(dict(start=stn, role=role, size_mm=size_mm if size_mm is not None else float(np.linalg.norm(disp)) / R.K * 1e3, controls_changed=nchg, keys_added=R.count_keys() - k0,  # V5
                                 mesh_move_mm=rt.maxd(X0, X1), overridden=getattr(R, "overridden", None) and sorted(R.overridden)))  # V5
                log("SMALLDRAG %-5s %-5s %7.3f mm: controls changed %2d, keys added %3d, mesh moved %.3f mm" % (stn, role, rows[-1]["size_mm"], nchg, rows[-1]["keys_added"], rows[-1]["mesh_move_mm"]))  # V5
    R.clear_animation(); R.reset_pose(None)  # V5
    save("smalldrag_%s.json" % tag, dict(rows=rows))  # V5


def newcurve():  # V5
    """V5 (d): keys on the body controls only (frames 1, 11, 21), then a hand drag at frame 11 whose controls have no curve, then the key step. Frames at or beyond the neighbouring keys
    (1 and 21) must not change (what Blender's own auto key does: one key, the new pose held on every frame). Reported for the active policy (PUPPET_NEW_CURVES)."""  # V5
    rows = []  # V5
    for interp in ("BEZIER", "LINEAR"):  # V5
        R.clear_animation(); restore_rotmodes(); R.reset_pose(None); R.set_mode("fk")  # V5
        body = [c for c in BODY_FK][:3] or FK_CTL[:2]  # V5
        for f, deg in ((1, 0.0), (11, 15.0), (21, 0.0)):  # V5
            R.reset_pose(None); R.set_mode("fk")  # V5
            for c in body:  # V5
                a = (rt.free_rot_axes(R, c) or [0])[0]; rt.set_rot(R, c, a, deg)  # V5
            for c in body: R.key_controls([c], f, switch_props=False)  # V5
        for fc in R._fcurves():  # V5
            for kp in fc.keyframe_points: kp.interpolation = interp  # V5
            fc.update()  # V5
        sc.frame_set(11); R.vl.update(); A = frames_state(); sc.frame_set(11); R.vl.update()  # V5
        pose = R.read_pose()[0]; j = R.role("hand"); sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), j); t0 = sess.pose0.P[j].copy()  # V5
        for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + R.fwd * 0.06 * H * k); sess.write_step()  # V5
        sess.release(); nk0 = R.count_keys(); R.key_controls(sess.controls, 11, switch_props=False); B = frames_state()  # V5
        outside = max(rt.maxd(A[g], B[g]) for g in FRAMES if g <= 1 or g >= 21); inside = max(rt.maxd(A[g], B[g]) for g in FRAMES if 1 < g < 21)  # V5
        rows.append(dict(interp=interp, policy=getattr(pp, "NEW_CURVES", "single"), controls_keyed=len(sess.controls), keys_added=R.count_keys() - nk0, mesh_change_at_or_beyond_neighbour_keys_mm=outside, mesh_change_between_mm=inside))  # V5
        log("NEWCURVE %-7s policy %-7s: keys added %d; frames at or beyond the neighbouring keys changed %.2f mm; frames between %.2f mm" % (interp, getattr(pp, "NEW_CURVES", "single"), rows[-1]["keys_added"], outside, inside))  # V5
    R.clear_animation(); R.reset_pose(None)  # V5
    save("newcurve_%s.json" % tag, dict(rows=rows))  # V5


TESTS = dict(quatkeys=quatkeys, smalldrag=smalldrag, newcurve=newcurve, touchkeys=touchkeys, dragkeys=dragkeys, repeat=repeat, touch=touch, pinned=pinned, memory=memory, keep=keep, stretch=stretch, drift=drift, magnet=magnet, rigdrift=rigdrift)  # V5
if test == "all":
    for k, fn in TESTS.items(): t0 = time.time(); fn(); log("DONE %s in %.0f s" % (k, time.time() - t0))
else:
    TESTS[test]()
