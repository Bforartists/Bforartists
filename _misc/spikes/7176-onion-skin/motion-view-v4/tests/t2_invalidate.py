"""T2: invalidation. -- <biped|rigify|tentacle>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T2 invalidation: " + kind)
sc, arm, a, pc = setup_cache(kind)
fill_all(pc)
frames = list(pc.frames())
meshes = list(pc.meshes.values())

def dirty_report():
    rep = {}
    for f in frames:
        bad = np.nonzero(~a.bvalid[f])[0]
        if len(bad):
            rep[f] = sorted(a.bnames[i] for i in bad)
    mesh_bad = sorted(f for f in frames if any(not m.valid.get(f, False) for m in meshes))
    return rep, mesh_bad

def fcs(bone):
    return [fc for fc in C.iter_fcurves(arm) if C.bone_of_path(fc.data_path) == bone]

def check_all_equal(tag):
    mx = 0.0; mv = 0.0
    for f in frames:
        mx = max(mx, float(np.abs(direct_arm(sc, arm, f) - a.mats[f]).max()))
        for m in meshes:
            mv = max(mv, float(np.abs(direct_mesh(sc, bpy.data.objects[m.name], f) - m.pos[f]).max()))
    chk(tag + ": after refill, cache == direct evaluation (bones, mesh max abs)", mx < 1e-5 and mv < 1e-5, (mx, mv))

if kind == "biped": bone, chan = "mixamorig:LeftForeArm", ("rotation_quaternion", 0); expect_bones = {"mixamorig:LeftForeArm", "mixamorig:LeftHand"}
elif kind == "rigify": bone, chan = "hand_ik.L", ("location", 1); expect_bones = None
else: bone, chan = "t05", ("location", 1); expect_bones = None
fc = next(f for f in fcs(bone) if f.data_path.endswith(chan[0]) and f.array_index == chan[1])
keys = [k.co[0] for k in fc.keyframe_points]
mid = keys[len(keys) // 2]
i_mid = [i for i, k in enumerate(keys) if k == mid][0]
lo, hi = keys[i_mid - 1], keys[i_mid + 1]
def edit_case(tag, edit_fn):
    """edit one f-curve, then: dirty set must cover every frame whose result truly changed, and stay inside the span the key diff gives"""
    before_arr = C.fcurve_arrays(fc)
    before_mats = {f: a.mats[f].copy() for f in frames}
    edit_fn()
    fc.update()
    after_arr = C.fcurve_arrays(fc)
    rows_b = {tuple(r) for r in before_arr}; rows_a = {tuple(r) for r in after_arr}
    ch_x = sorted(r[0] for r in rows_b ^ rows_a)
    xs_all = sorted(set(before_arr[:, 0]) | set(after_arr[:, 0]))
    lo_x = max([x for x in xs_all if x < ch_x[0]], default=-1e9)
    hi_x = min([x for x in xs_all if x > ch_x[-1]], default=1e9)
    ev = pc.scan_changes()
    rep, mesh_bad = dirty_report()
    exp = [f for f in frames if lo_x <= f <= hi_x]
    chk(tag + ": dirty frames == span from the key diff (%g..%g)" % (lo_x, hi_x), sorted(rep) == exp, (min(rep) if rep else None, max(rep) if rep else None, len(rep), len(exp)))
    bi = a.bidx[bone]
    clos = {a.bnames[j] for j in a.closure(bi)}
    chk(tag + ": dirty bones == keyed bone + dependents (%d)" % len(clos), all(set(v) == clos for v in rep.values()), sorted(clos)[:5])
    chk(tag + ": meshes dirty on the same frames", mesh_bad == exp, (len(mesh_bad), len(exp)))
    chk(tag + ": frames outside the span untouched", all(a.bvalid[f].all() for f in frames if f not in exp))
    pend = pc.pending()
    chk(tag + ": only the dirty frames are pending", sorted(pend) == exp, len(pend))
    n, dt = fill_all(pc)
    changed = []
    moved_bones = set()
    for f in frames:
        d = direct_arm(sc, arm, f)
        diff = np.abs(d - before_mats[f]).reshape(len(d), -1).max(1)
        if float(diff.max()) > 1e-6: changed.append(f)
        moved_bones.update(a.bnames[i] for i in np.nonzero(diff > 1e-6)[0])
    chk(tag + ": every bone whose result truly changed is in the dependent set (%d moved, %d dependents)" % (len(moved_bones), len(clos)), moved_bones <= clos, sorted(moved_bones - clos)[:5])
    sc.frame_set(sc.frame_start)
    chk(tag + ": every frame whose result truly changed was dirty (no stale frame)", set(changed) <= set(exp), (len(changed), len(exp)))
    check_all_equal(tag)
    return dict(true_changed=len(changed), dirty=len(exp), refill_frames=n, refill_ms=dt * 1e3, bones_dirty=len(clos), events=len(ev))

res = dict(kind=kind, bone=bone, results={})
kp = fc.keyframe_points[i_mid]
def e1():
    k = fc.keyframe_points[i_mid]; k.co[1] += 0.2; k.handle_left[1] += 0.2; k.handle_right[1] += 0.2
res["results"]["value_edit"] = edit_case("value edit", e1)
newf = (mid + hi) / 2.0
res["results"]["key_insert"] = edit_case("key insert at %g" % newf, lambda: fc.keyframe_points.insert(newf, fc.evaluate(newf) + 0.1))
def e3():
    kps = fc.keyframe_points
    for k in list(kps):
        if abs(k.co[0] - newf) < 1e-3:
            kps.remove(k); break
res["results"]["key_delete"] = edit_case("key delete", e3)
# 4. edit of a non-animated channel the user set by hand (static pose): seen, dirties that bone's dependents on all frames
pbn = arm.pose.bones[bone]
animated_props = {(C.bone_of_path(f.data_path), f.data_path.rsplit('.', 1)[-1], f.array_index) for f in C.iter_fcurves(arm)}
pbn2 = next((pb for pb in arm.pose.bones if (pb.name, "scale", 0) not in animated_props and not pb.name.startswith(("MCH", "ORG")) and pb.name not in ("root",)), None)
if pbn2 is None:
    chk("static edit: skipped, every bone has an animated scale in this scene", True)
else:
    pbn2.scale[0] *= 1.1
    ev = pc.scan_changes(); rep, mesh_bad = dirty_report()
    chk("static (hand-set) channel change is seen: all frames dirty for that bone and its dependents", len(rep) == len(frames) and all(pbn2.name in v for v in rep.values()), (len(rep), ev[:1]))
    fill_all(pc); check_all_equal("static edit")
    pbn2.scale[0] /= 1.1
    pc.scan_changes(); fill_all(pc); check_all_equal("static edit undone")

# 5. through the handler: dirty flag, quiet period, no work while playing
MV.register()
pg = bpy.context.window_manager.motion_view
pg.enabled = True
RT = R.RT
RT.cache.scene = sc
RT.tick()
kp = fc.keyframe_points[i_mid]; kp.co[1] += 0.05; kp.handle_left[1] += 0.05; kp.handle_right[1] += 0.05; fc.update()
RT.dirty_flag = False
bpy.context.view_layer.update()
chk("depsgraph_update_post handler flags the key edit", RT.dirty_flag, RT.counters)
RT.dirty_flag = False
orig = RT.playing
RT.playing = lambda: True
kp.co[1] += 0.05; fc.update(); bpy.context.view_layer.update()
chk("while playing back the handler does no work", not RT.dirty_flag)
RT.playing = orig
kp.co[1] -= 0.1; fc.update()
pg.enabled = False
MV.unregister()
save("t2_" + kind, res)
chk.done("t2_checks_" + kind)
