"""R6 manip: DragSession on the dependency scene (locks, IK, drivers, constraints, rotation modes, object parents) and on a copy of the
biped (accidental breakdown, retime). Then a dense-path hit test with a stand-in region. bforartists -b --factory-startup --python r6_manip.py"""
import sys, os, shutil, types; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
import scene_dep

rep = Rep(os.environ.get("R6_OUT", "r6_manip"))
S = scene_dep.build()
sc = bpy.context.scene
A, prop, fol, cam = S["A"], S["prop"], S["fol"], S["cam"]
pb = A.pose.bones
# axis-angle bone with keys
pb["pole"].rotation_mode = 'AXIS_ANGLE'
for f, ang in ((1, 0.0), (20, 0.6), (40, 0.0)):
    pb["pole"].rotation_axis_angle = (ang, 1.0, 0.0, 0.0)
    pb["pole"].keyframe_insert("rotation_axis_angle", frame=f)
prop.rotation_euler = (0, 0, 0); prop.keyframe_insert("rotation_euler", frame=7)
prop.rotation_euler = (0, 0, 0.5); prop.keyframe_insert("rotation_euler", frame=33)
sc.frame_set(12)
FR = list(range(sc.frame_start, sc.frame_end + 1))
pc = C.PoseCache(sc)
a = pc.track_arm(A)
for o in (prop, fol, cam):
    pc.track_obj(o)
pc.need_bones[A.name] = set(range(len(a.bnames)))
pc.set_window(FR[0], FR[-1])
fill_all(pc)
cf = cfg(breakdown_insert=True)


def arrays(ids):
    out = {}
    for idb in ids:
        for fc in C.iter_fcurves(idb):
            out[(idb.name, fc.data_path, fc.array_index)] = C.fcurve_arrays(fc)
    return out


def changed(x, y):
    return sorted(k for k in set(x) | set(y) if k not in x or k not in y or x[k].shape != y[k].shape or not np.array_equal(x[k], y[k]))


def point_now(spec, f):
    if spec.kind == 'BONE':
        m = direct_bones(sc, A, f)[a.bidx[spec.bone]]
        p = m[:3, 3] if spec.point == 'HEAD' else m[:3, 3] + m[:3, 1] * a.length[a.bidx[spec.bone]]
    else:
        p = direct_obj(sc, bpy.data.objects[spec.owner], f)[:3, 3]
    sc.frame_set(12)
    return p


IDS = [A, prop, fol, cam]


def case(name, spec, frame, delta, two_bone=False):
    pc.scan_changes(); fill_all(pc)
    A0 = arrays(IDS)
    try:
        s = M.DragSession(pc, spec, frame, cf)
    except Exception as e:
        rep(name, "DragSession refused: %r" % (e,)); return
    if not s.movable():
        rep(name, dict(movable=False)); return
    if two_bone:
        b = A.data.bones[spec.bone]; M.prepare_bones(s, [b.parent.name, b.parent.parent.name])
    why = s.refusal(two_bone) if hasattr(s, "refusal") else "n/a (unpatched)"
    T = s.p0 + np.asarray(delta, np.float32)
    mode = s.update(T, two_bone=two_bone, budget=1.0)
    fill_all(pc)
    A1 = arrays(IDS)
    got = point_now(spec, frame)
    ch = changed(A0, A1)
    if spec.kind == 'BONE' and spec.point == 'TIP' and mode in ('AIM', 'TWO'):
        m = direct_bones(sc, A, frame)[a.bidx[spec.bone]]; sc.frame_set(12)
        head = m[:3, 3]; dirn = m[:3, 1] / np.linalg.norm(m[:3, 1])
        want = (T - head) / max(1e-9, np.linalg.norm(T - head))
        err = math.degrees(math.acos(float(np.clip(np.dot(dirn, want), -1, 1))))
        err_s = "aim error %.2f deg" % err
    else:
        err_s = "point error %.1f mm" % (float(np.linalg.norm(got - T)) * 1000)
    moved = float(np.linalg.norm(got - s.p0)) * 1000
    s.cancel(); fill_all(pc)
    A2 = arrays(IDS)
    rep(name, dict(refusal=why, mode=mode, is_key=s.is_key, asked_mm=round(float(np.linalg.norm(delta)) * 1000, 1), point_moved_mm=round(moved, 1), result=err_s,
                   channels_written=["%s %s[%d]" % k for k in ch][:10], new_key=s.new_key, cancel_exact=(not changed(A0, A2))))


B = lambda b, p='HEAD': P.PathSpec('BONE', A.name, b, p)
case("01 LOC free bone root head @20 (key, euler)", B("root"), 20, (0.2, 0.1, -0.1))
case("02 AIM root tip @20", B("root", 'TIP'), 20, (0.0, 0.2, 0.1))
case("03 AIM hand tip @20 (quaternion, parent in IK chain)", B("hand", 'TIP'), 20, (0.15, 0.1, 0.0))
case("04 TWO-bone hand tip @20 (upper/lower are IK-driven)", B("hand", 'TIP'), 20, (0.3, 0.1, -0.2), two_bone=True)
case("05 AIM upper tip @20 (keyed, but under IK chain_count 2)", B("upper", 'TIP'), 20, (0.3, 0.0, 0.0))
case("06 lower tip @20 (IK owner, no keys -> breakdown)", B("lower", 'TIP'), 20, (0.3, 0.0, 0.0))
case("07 LOC 'locked' head @40 (lock_location x,z)", B("locked"), 40, (0.3, 0.3, 0.3))
case("08 AIM drv tip @20 (rotation z driven, no keys)", B("drv", 'TIP'), 20, (0.2, 0.2, 0.0))
case("09 AIM cr_dst tip @20 (Copy Rotation, no keys)", B("cr_dst", 'TIP'), 20, (0.2, 0.2, 0.0))
case("10 AIM pole tip @20 (axis-angle keys)", B("pole", 'TIP'), 20, (0.0, 0.2, 0.2))
case("10b LOC drv2 head @20 (location z driven)", B("drv2"), 20, (0.1, 0.1, 0.3))
case("11 OBJ Follower @20 (Child Of, no keys -> breakdown)", P.PathSpec('OBJ', fol.name), 20, (0.3, 0.0, 0.2))
case("12 OBJ Prop @7 (bone-parented, rotation key only)", P.PathSpec('OBJ', prop.name), 7, (0.3, 0.0, 0.2))
case("13 OBJ Cam @40 (parent Mover animated, playhead 12)", P.PathSpec('OBJ', cam.name), 40, (0.5, 0.0, 0.3))
case("13b OBJ Cam @12 (= playhead)", P.PathSpec('OBJ', cam.name), 12, (0.5, 0.0, 0.3))

# ---------------- biped copy: accidental breakdown and retime
src = os.path.join(V1, "scenes", "biped_walk.blend")
cp = os.path.join(TMP, "r6_biped_copy.blend")
shutil.copy(src, cp)
bpy.ops.wm.open_mainfile(filepath=cp)
sc = bpy.context.scene
arm = bpy.data.objects["PLAIN ARMATURE A"]
pc = C.PoseCache(sc)
a = pc.track_arm(arm)
pc.need_bones[arm.name] = set(range(len(a.bnames)))
pc.set_window(sc.frame_start, sc.frame_end)
fill_all(pc)
keyinfo = {b: [int(k) for k in C.key_frames_of_bone(a, b)] for b in ("mixamorig:LeftHand", "mixamorig:Hips", "mixamorig:LeftForeArm")}
rep("biped key frames", keyinfo)
bone = "mixamorig:Hips"
ks = keyinfo[bone]
plain = next(f for f in range(ks[0] + 2, ks[-1]) if f not in ks and f - 1 not in ks and f + 1 not in ks)
for label, point, off in (("click on a plain dot, zero move", 'HEAD', 0.0), ("click on a plain dot, 1 mm jitter", 'HEAD', 0.001), ("tip, 1 mm jitter", 'TIP', 0.001)):
    pc.scan_changes(); fill_all(pc)
    M0 = {f: pc.arms[arm.name].mats[f].copy() for f in pc.frames()}
    A0 = arrays([arm])
    s = M.DragSession(pc, P.PathSpec('BONE', arm.name, bone, point), plain, cf)
    mode = s.update(s.p0 + np.array([off, 0, 0], np.float32), budget=1.0)
    pc.scan_changes(); fill_all(pc)
    A1 = arrays([arm])
    nk = sum(len(A1[k]) - len(A0[k]) for k in A1 if k in A0)
    bi = a.bidx[bone]
    # change of every bone's head over the whole range (what the animator would see on other frames)
    dmax = 0.0; worst = None
    for f in pc.frames():
        if f == plain:
            continue
        d = float(np.abs(pc.arms[arm.name].mats[f][:, :3, 3] - M0[f][:, :3, 3]).max()) * 1000
        if d > dmax:
            dmax, worst = d, f
    rep("accidental breakdown: " + label, dict(frame=plain, mode=mode, keys_inserted=nk, channels=len(changed(A0, A1)), max_change_other_frames_mm=round(dmax, 3), at_frame=worst))
    s.cancel(); fill_all(pc)
# retime next to a neighbour key
pc.scan_changes(); fill_all(pc)
A0 = arrays([arm])
k_mid = ks[len(ks) // 2]
nxt = min(k for k in ks if k > k_mid)
s = M.DragSession(pc, P.PathSpec('BONE', arm.name, bone, 'HEAD'), k_mid, cf)
pose_before = pc.arms[arm.name].mats[k_mid][a.bidx[bone]].copy()
s.retime_to(nxt - 1)
pc.scan_changes(); fill_all(pc)
pose_after = pc.arms[arm.name].mats[nxt - 1][a.bidx[bone]]
A1 = arrays([arm])
counts = {k[1].rsplit('.', 1)[-1] + str(k[2]): len(A1[k]) - len(A0[k]) for k in A0 if C.bone_of_path(k[1]) == bone}
rep("retime key %d -> %d (next key %d)" % (k_mid, nxt - 1, nxt), dict(pose_kept_mm=float(np.abs(pose_after[:3, 3] - pose_before[:3, 3]).max()) * 1000,
    key_count_change=counts, other_bones_changed=sorted({C.bone_of_path(k[1]) for k in changed(A0, A1)} - {bone})))
s.cancel(); fill_all(pc)
rep("retime cancel exact", not changed(A0, arrays([arm])))

rep.save()
