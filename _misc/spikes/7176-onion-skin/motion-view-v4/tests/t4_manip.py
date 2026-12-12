"""T4: path-point manipulation. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T4 path manipulation: " + kind)
sc = bpy.context.scene
MV.register()
pg = bpy.context.window_manager.motion_view
arm = bpy.data.objects[ARM[kind]]
bpy.context.view_layer.objects.active = arm
for o in bpy.context.view_layer.objects: o.select_set(o == arm)
if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
RT = R.RT; RT.setup(R.CfgView(pg, RT), sc)
if kind == "biped":
    B = dict(free="mixamorig:Hips", fk="mixamorig:LeftForeArm", chain_end="mixamorig:LeftHand")
else:
    B = dict(free="hand_ik.L", fk="torso", chain_end="hand_fk.L")
pg.enabled = True
pg.path_bone_point = 'BOTH'
pg.use_blender_settings = False; pg.path_type = 'RANGE'; pg.frame_start, pg.frame_end = sc.frame_start, sc.frame_end
RT.pins = [(arm.name, b) for b in B.values()]
for _ in range(80):
    RT.tick()
    if not RT.cache.pending(): break
cache = RT.cache; a = cache.arms[arm.name]
cache.want_mesh = set(range(1, 50)) if False else cache.want_mesh
res = {}
def all_arrays():
    return {(fc.data_path, fc.array_index): C.fcurve_arrays(fc) for fc in C.iter_fcurves(arm)}
def arrays_equal(x, y):
    return x.keys() == y.keys() and all(x[k].shape == y[k].shape and np.array_equal(x[k], y[k]) for k in x)
def changed_keys(x, y):
    return sorted(k for k in set(x) | set(y) if k not in x or k not in y or x[k].shape != y[k].shape or not np.array_equal(x[k], y[k]))
def bones_of(keys): return sorted({C.bone_of_path(k[0]) for k in keys})
def direct_pt(bone, point, f):
    d = direct_arm(sc, arm, f)[a.bidx[bone]]
    return d[:3, 3] if point == 'HEAD' else d[:3, 3] + d[:3, 1] * a.length[a.bidx[bone]]
def keyf(bone): return [int(round(k)) for k in C.key_frames_of_bone(a, bone)]
def spec(bone, point): return P.PathSpec('BONE', arm.name, bone, point)
F = 25
def run_case(name, bone, point, frame, delta, two_bone=False, budget=1.0, insert=False):
    A0 = all_arrays(); M0 = {f: a.mats[f].copy() for f in a.mats}
    s = M.DragSession(cache, spec(bone, point), frame, RT.cfg, insert=insert)
    if two_bone:
        b = arm.data.bones[bone]; M.prepare_bones(s, [b.parent.name, b.parent.parent.name])
    T = s.p0 + np.asarray(delta, np.float32)
    mode = s.update(T, two_bone=two_bone, budget=budget)
    A1 = all_arrays()
    return s, T, mode, A0, A1, M0
# ---------------------------------------------------------------- A. LOC on a free bone
bone = B["free"]; assert F in keyf(bone), keyf(bone)
s, T, mode, A0, A1, M0 = run_case("loc", bone, 'HEAD', F, (0.05, 0.03, -0.04))
chk("A mode of a free-location bone head = LOC", mode == 'LOC', mode)
head_cache = a.mats[F][a.bidx[bone]][:3, 3]
head_direct = direct_pt(bone, 'HEAD', F); sc.frame_set(sc.frame_start)
e_cache = float(np.linalg.norm(head_cache - T)) * 1000; e_direct = float(np.linalg.norm(head_direct - T)) * 1000
chk("A the path passes through the target at the key: direct evaluation (mm)", e_direct < 0.5, e_direct)
chk("A the cache agrees (mm)", e_cache < 0.5, e_cache)
ck = changed_keys(A0, A1)
chk("A only that bone's channels changed (%s)" % bones_of(ck), bones_of(ck) == [bone], bones_of(ck))
chk("A only location channels written", all(k[0].endswith(".location") for k in ck), sorted({k[0].rsplit('.', 1)[-1] for k in ck}))
chk("A key count unchanged (key edited, not inserted)", all(len(A0[k]) == len(A1[k]) for k in A0) and not s.new_key)
res["A_error_mm_direct"] = e_direct
# neighbours moved only because of interpolation
dirty_frames = [f for f in a.mats if not np.array_equal(a.mats[f], M0[f])]
res["A_frames_changed_in_cache"] = (min(dirty_frames), max(dirty_frames), len(dirty_frames))
# cancel exact
s.cancel()
A2 = all_arrays()
chk("A cancel: every f-curve key (co and handles) identical to before (exact)", arrays_equal(A0, A2), changed_keys(A0, A2)[:3])
chk("A cancel: the cache is back to the pre-drag matrices (exact)", all(np.array_equal(a.mats[f], M0[f]) for f in M0))
# ---------------------------------------------------------------- latency of a drag
def latency(bone, point, frame, two_bone=False, n=30, budget=0.012):
    s = M.DragSession(cache, spec(bone, point), frame, RT.cfg)
    if two_bone:
        b = arm.data.bones[bone]; M.prepare_bones(s, [b.parent.name, b.parent.parent.name])
    ms = []; wr = []; fl = []
    for i in range(n):
        T = s.p0 + np.array([0.12 * np.sin(i / 4.0), 0.1 * np.cos(i / 5.0), 0.05 * np.sin(i / 3.0)], np.float32)
        t0 = time.perf_counter(); s.update(T, two_bone=two_bone, budget=budget); ms.append((time.perf_counter() - t0) * 1e3)
        wr.append(s.times[-1][0] * 1e3); fl.append(s.times[-1][1] * 1e3)
    span = len(s._span_frames())
    pend = len(cache.pending())
    s.cancel(); fill_all(cache)
    return dict(per_move_ms_mean=float(np.mean(ms)), per_move_ms_max=float(np.max(ms)), write_ms_mean=float(np.mean(wr)), refill_ms_mean=float(np.mean(fl)), span_frames=span, frames_still_pending_after_last_move=pend, budget_ms=budget * 1e3)
res["latency_LOC_budget12ms"] = latency(bone, 'HEAD', F)
res["latency_LOC_full_span"] = latency(bone, 'HEAD', F, budget=1.0)
chk("A latency per mouse move (full span refilled), ms mean", res["latency_LOC_full_span"]["per_move_ms_mean"] < 100, res["latency_LOC_full_span"]["per_move_ms_mean"])
print("LATENCY", json.dumps(res["latency_LOC_budget12ms"]), json.dumps(res["latency_LOC_full_span"]))
# ---------------------------------------------------------------- B. AIM on an FK bone tip
fk = B["fk"]; kf = keyf(fk)
Fb = F if F in kf else kf[len(kf) // 2]
s, T, mode, A0, A1, M0 = run_case("aim", fk, 'TIP', Fb, (0.03, 0.04, 0.02))
chk("B tip path of an FK bone = AIM (rotate about the head)", mode == 'AIM', mode)
d = direct_arm(sc, arm, Fb)[a.bidx[fk]]; sc.frame_set(sc.frame_start)
head = d[:3, 3]; tip = head + d[:3, 1] * a.length[a.bidx[fk]]
want = head + (T - head) / np.linalg.norm(T - head) * a.length[a.bidx[fk]]
chk("B the tip lies on the ray head->target (distance to the aimed point, mm)", np.linalg.norm(tip - want) * 1000 < 0.5, float(np.linalg.norm(tip - want) * 1000))
chk("B the head did not move (mm)", np.linalg.norm(head - s.head0) * 1000 < 0.5, float(np.linalg.norm(head - s.head0) * 1000))
ck = changed_keys(A0, A1)
chk("B only that bone's rotation channels changed", bones_of(ck) == [fk] and all('rotation' in k[0] for k in ck), (bones_of(ck), sorted({k[0].rsplit('.', 1)[-1] for k in ck})))
res["B_tip_residual_to_target_mm"] = float(np.linalg.norm(tip - T) * 1000)
s.cancel(); chk("B cancel exact", arrays_equal(A0, all_arrays()))
# ---------------------------------------------------------------- C. 2-bone aim
ce = B["chain_end"]; kf = keyf(ce) or keyf(fk)
Fc = F if F in kf else kf[len(kf) // 2]
for pt in ('TIP',):
    s0 = M.DragSession(cache, spec(ce, pt), Fc, RT.cfg)
    A0 = all_arrays()
    Lb = arm.data.bones[ce].parent.name; Ub = arm.data.bones[Lb].parent.name
    A_ = a.mats[Fc][a.bidx[Ub]][:3, 3]; E_ = s0.p0
    delta = (A_ + (E_ - A_) * 0.85 + np.array([0.03, 0.05, 0.0], np.float32)) - E_          # a point inside the reach of the two bones
    s, T, mode, _, A1, M0 = run_case("two", ce, pt, Fc, delta, two_bone=True, insert=True)   # v2: a bone without keys needs an explicit insert
    chk("C 2-bone mode selected", mode == 'TWO', mode)
    d = direct_arm(sc, arm, Fc); sc.frame_set(sc.frame_start)
    m = d[a.bidx[ce]]; tipc = m[:3, 3] + m[:3, 1] * a.length[a.bidx[ce]]
    err = float(np.linalg.norm(tipc - T) * 1000)
    chk("C the end of the chain reaches the target (reachable), mm", err < 1.0, err)
    ck = changed_keys(A0, A1)
    L = arm.data.bones[ce].parent.name; U = arm.data.bones[L].parent.name
    chk("C only the two bones above changed (%s)" % bones_of(ck), set(bones_of(ck)) <= {L, U} and len(bones_of(ck)) >= 1, bones_of(ck))
    # bend plane kept: elbow stays on the same side
    J0 = M0[Fc][a.bidx[L]][:3, 3]; A_ = M0[Fc][a.bidx[U]][:3, 3]; E0 = s.p0
    J1 = d[a.bidx[L]][:3, 3]
    n0 = np.cross(J0 - A_, E0 - A_); n1 = np.cross(J1 - A_, T - A_)
    chk("C bend direction kept (normals agree in sign)", float(n0 @ n1) > 0, float(n0 @ n1))
    res["C_error_mm"] = err
    s.cancel(); chk("C cancel exact", arrays_equal(A0, all_arrays()))
    # unreachable
    s, T, mode, _, A1, M0 = run_case("two_far", ce, pt, Fc, (1.5, 1.5, 1.5), two_bone=True, insert=True)
    d = direct_arm(sc, arm, Fc); sc.frame_set(sc.frame_start)
    m = d[a.bidx[ce]]; tipc = m[:3, 3] + m[:3, 1] * a.length[a.bidx[ce]]
    reach = np.linalg.norm(T - A_); J0_ = s.M_orig[a.bidx[Lb]][:3, 3]; chain = np.linalg.norm(s.p0 - J0_) + np.linalg.norm(J0_ - A_)
    res["C_unreachable_tip_distance_from_shoulder_vs_chain_length"] = (float(np.linalg.norm(tipc - A_)), float(chain))
    chk("C unreachable: the chain is fully stretched toward the target (distance from shoulder == chain length, mm)", abs(np.linalg.norm(tipc - A_) - chain) * 1000 < 1.0, float((np.linalg.norm(tipc - A_) - chain) * 1000))
    chk("C unreachable target: arm stretches toward it, finite numbers", np.isfinite(d).all(), None)
    s.cancel()
# ---------------------------------------------------------------- D. breakdown insert on a non-key frame
nb = [f for f in range(F + 1, F + 6) if f not in keyf(bone)][0]
A0 = all_arrays()
s, T, mode, _, A1, M0 = run_case("breakdown", bone, 'HEAD', nb, (0.04, -0.02, 0.03), insert=True)
chk("D non-key frame point: a key was inserted", s.new_key and not s.is_key, (s.is_key, s.new_key))
fcl = [fc for fc in C.iter_fcurves(arm) if fc.data_path == 'pose.bones["%s"].location' % bone]
hasb = [any(abs(k.co[0] - nb) < 1e-3 and k.type == 'BREAKDOWN' for k in fc.keyframe_points) for fc in fcl]
chk("D new keys are of type BREAKDOWN on every location channel", all(hasb) and len(hasb) == 3, hasb)
head_direct = direct_pt(bone, 'HEAD', nb); sc.frame_set(sc.frame_start)
e = float(np.linalg.norm(head_direct - T) * 1000)
chk("D the path passes through the target at the new key (mm)", e < 0.5, e)
ck = changed_keys(A0, A1); chk("D only that bone changed", bones_of(ck) == [bone], bones_of(ck))
res["D_error_mm"] = e
s.cancel(); chk("D cancel exact (the inserted keys are gone)", arrays_equal(A0, all_arrays()))
# ---------------------------------------------------------------- E. retime
fkk = B["fk"]; kf = keyf(fkk); mid = kf[len(kf) // 2]
A0 = all_arrays()
s = M.DragSession(cache, spec(fkk, 'TIP'), mid, RT.cfg)
s.retime_to(mid + 2)
has_new = [any(abs(k.co[0] - (mid + 2)) < 1e-3 for k in fc.keyframe_points) for fc in M.bone_fcurves(arm, fkk)]
has_old = [any(abs(k.co[0] - mid) < 1e-3 for k in fc.keyframe_points) for fc in M.bone_fcurves(arm, fkk)]
chk("E retime: the key moved from %d to %d on every channel of the bone" % (mid, mid + 2), all(has_new) and not any(has_old), (sum(has_new), sum(has_old)))
ck = changed_keys(A0, all_arrays()); chk("E retime: only that bone", bones_of(ck) == [fkk], bones_of(ck))
dv = max(abs(k1.co[1] - k0.co[1]) for fc in M.bone_fcurves(arm, fkk) for k0 in [next(k for k in fc.keyframe_points if abs(k.co[0] - (mid + 2)) < 1e-3)] for k1 in [k0])
vals_old = {(fc.data_path, fc.array_index): [k.co[1] for k in fc.keyframe_points] for fc in M.bone_fcurves(arm, fkk)}
chk("E retime: values of the key kept (sorted values identical)", all(sorted(vals_old[(p, i)]) == sorted(A0[(p, i)][:, 1].tolist()) for (p, i) in vals_old))
a_after = a.mats[mid + 2][a.bidx[fkk]]
s.retime_to(mid + 4)
chk("E retime again from the original: moved to %d" % (mid + 4), all(any(abs(k.co[0] - (mid + 4)) < 1e-3 for k in fc.keyframe_points) for fc in M.bone_fcurves(arm, fkk)))
s.cancel(); chk("E cancel exact", arrays_equal(A0, all_arrays()))
fill_all(cache)
d = max(float(np.abs(direct_arm(sc, arm, f) - a.mats[f]).max()) for f in (mid - 3, mid, mid + 3)); sc.frame_set(sc.frame_start)
chk("E cache == direct evaluation after cancel", d < 1e-5, d)
# ---------------------------------------------------------------- F. objects (biped scene: ball and camera)
if kind == "biped":
    for on in ("Ball", "Camera"):
        ob = bpy.data.objects[on]; cache.track_obj(ob); cache.set_window(sc.frame_start, sc.frame_end); fill_all(cache)
        o = cache.objs[on]; kf = [int(round(k)) for k in C.key_frames_of_object(o)]
        Fo = kf[len(kf) // 2]
        A0 = {(fc.data_path, fc.array_index): C.fcurve_arrays(fc) for fc in C.iter_fcurves(ob)}
        s = M.DragSession(cache, P.PathSpec('OBJ', on), Fo, RT.cfg)
        T = s.p0 + np.array([0.1, -0.05, 0.08], np.float32)
        s.update(T, budget=1.0)
        d = direct_obj(sc, ob, Fo); sc.frame_set(sc.frame_start)
        e = float(np.linalg.norm(d[:3, 3] - T) * 1000)
        chk("F %s: the path passes through the target at key %d (mm)" % (on, Fo), e < 0.5, e)
        A1 = {(fc.data_path, fc.array_index): C.fcurve_arrays(fc) for fc in C.iter_fcurves(ob)}
        ck = [k for k in A0 if not np.array_equal(A0[k], A1[k])]
        chk("F %s: only location channels changed" % on, all(k[0] == 'location' for k in ck) and len(ck) >= 1, ck)
        s.cancel()
        A2 = {(fc.data_path, fc.array_index): C.fcurve_arrays(fc) for fc in C.iter_fcurves(ob)}
        chk("F %s: cancel exact" % on, all(np.array_equal(A0[k], A2[k]) for k in A0))
# ---------------------------------------------------------------- G. connected bone head is not movable
conn = [b for b in arm.data.bones if b.use_connect and not b.name.startswith(("MCH", "ORG", "DEF"))]
if conn:
    sx = M.DragSession(cache, spec(conn[0].name, 'HEAD'), sc.frame_start + 5, RT.cfg) if conn[0].name in a.bidx and sc.frame_start + 5 in a.mats else None
    if sx is not None:
        chk("G head of a connected bone is reported as not movable (%s)" % conn[0].name, not sx.movable(), sx.choose_mode())
# ---------------------------------------------------------------- undo exact (last: undo reloads the data, old references die)
RT.cache.finish()
RT.cache.scene = sc
A0 = all_arrays()
bpy.ops.ed.undo_push(message="before path_set")
bone = B["free"]; T = np.asarray(a.mats[F][a.bidx[bone]][:3, 3] + np.array([0.05, 0.03, -0.04], np.float32), np.float32)
bpy.ops.motion_view.path_set(owner=arm.name, bone=bone, point='HEAD', frame=F, target=tuple(float(x) for x in T))
bpy.ops.ed.undo_push(message='Motion View: path point')   # in a window Blender pushes this itself when an UNDO operator finishes; from Python in -b it must be asked for
A3 = all_arrays()
chk("U path_set (one call = one undo step) changed the bone", changed_keys(A0, A3) != [] and bones_of(changed_keys(A0, A3)) == [bone])
A3 = {k: v.copy() for k, v in A3.items()}
A0c = {k: v.copy() for k, v in A0.items()}
armname = arm.name
try:
    bpy.ops.ed.undo()
    arm = bpy.data.objects[armname]
    chk("U one undo step restores every key exactly", arrays_equal(A0c, all_arrays()), changed_keys(A0c, all_arrays())[:3])
    bpy.ops.ed.redo()
    arm = bpy.data.objects[armname]
    chk("U redo gives the edit back exactly", arrays_equal(A3, all_arrays()))
    bpy.ops.ed.undo()
    arm = bpy.data.objects[armname]
    chk("U and a second undo is exact too", arrays_equal(A0c, all_arrays()))
    # the cache notices an undo by itself (scan after the undo handler flag): refill == direct evaluation
    sc = bpy.context.scene
    cache2 = C.PoseCache(sc); RT.cache = cache2; a2 = cache2.track_arm(arm); cache2.track_meshes(arm)
    cache2.need_bones[arm.name] = set(range(len(a2.bnames))); cache2.set_window(sc.frame_start, sc.frame_end); fill_all(cache2)
    d = max(float(np.abs(direct_arm(sc, arm, f) - a2.mats[f]).max()) for f in (F - 6, F, F + 6))
    chk("U after the undo a fresh cache == direct evaluation at the edited frames", d < 1e-5, d)
except Exception as e:
    chk("U undo/redo in background mode", False, repr(e))
# no leftovers
RT.cache.finish()
chk("no hidden scene left", not any(s.name.startswith(C.HID) for s in bpy.data.scenes))
pg.enabled = False; MV.unregister()
save("t4_" + kind, res)
chk.done("t4_checks_" + kind)
