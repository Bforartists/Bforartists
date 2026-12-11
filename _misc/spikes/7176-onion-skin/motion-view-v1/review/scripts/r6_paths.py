"""R6 paths: our paths vs Blender's own motion paths on the dependency scene; speed/jitter; key marking; reselect; settings sync;
Take over on real screen data; Bake side effects. bforartists -b --factory-startup --python r6_paths.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
import scene_dep

rep = Rep(os.environ.get("R6_OUT", "r6_paths"))
S = scene_dep.build()
sc = bpy.context.scene
A, prop, fol, cam = S["A"], S["prop"], S["fol"], S["cam"]
# a rotation-only key on Prop (location never keyed) to test key marking of object paths
prop.rotation_euler = (0, 0, 0); prop.keyframe_insert("rotation_euler", frame=7)
prop.rotation_euler = (0, 0, 0.5); prop.keyframe_insert("rotation_euler", frame=33)
FR = list(range(sc.frame_start, sc.frame_end + 1))
pc = C.PoseCache(sc)
a = pc.track_arm(A)
for o in (prop, fol, cam):
    pc.track_obj(o)
pc.need_bones[A.name] = set(range(len(a.bnames)))
pc.set_window(FR[0], FR[-1])
fill_all(pc)
cf = cfg(use_blender_settings=False, path_type='RANGE', frame_start=FR[0], frame_end=FR[-1], frame_step=1)

BONES = ["root", "upper", "lower", "hand", "cr_dst", "drv", "drv2", "inf", "xarm", "nlab", "cyc"]
# ---- Blender's own paths: bones (heads, then tails)
bpy.context.view_layer.objects.active = A
bpy.ops.object.mode_set(mode='POSE')
v = A.pose.animation_visualization.motion_path
v.type, v.frame_start, v.frame_end, v.frame_step = 'RANGE', FR[0], FR[-1], 1
res = {}
for loc, point in (('HEADS', 'HEAD'), ('TAILS', 'TIP')):
    for pb in A.pose.bones:
        pb.select = pb.name in BONES
    bpy.ops.pose.paths_clear(only_selected=False)
    bpy.ops.pose.paths_calculate(display_type='RANGE', range='MANUAL', bake_location=loc)
    for b in BONES:
        bp = P.blender_path(A.pose.bones[b])
        pd = P.build_path(pc, P.PathSpec('BONE', A.name, b, point), FR[0], FR[-1], 1, cf, sc)
        f0, pts, mp = bp
        off = int(FR[0] - f0)
        n = min(len(pts) - max(0, -off), len(pd.pos))
        d = np.linalg.norm(pd.pos[:n] - pts[off:off + n], axis=1)
        res["%s.%s" % (b, point.lower())] = round(float(d.max()), 6)
bpy.ops.pose.paths_clear(only_selected=False)
bpy.ops.object.mode_set(mode='OBJECT')
# ---- objects
for o in sc.objects:
    o.select_set(o in (prop, fol, cam))
for o in (prop, fol, cam):
    vv = o.animation_visualization.motion_path
    vv.type, vv.frame_start, vv.frame_end, vv.frame_step = 'RANGE', FR[0], FR[-1], 1
bpy.ops.object.paths_calculate(display_type='RANGE', range='MANUAL')
for o in (prop, fol, cam):
    f0, pts, mp = P.blender_path(o)
    pd = P.build_path(pc, P.PathSpec('OBJ', o.name), FR[0], FR[-1], 1, cf, sc)
    res[o.name] = round(float(np.linalg.norm(pd.pos - pts[:len(pd.pos)], axis=1).max()), 6)
bpy.ops.object.paths_clear(only_selected=False)
rep("our path vs Blender path, max distance per frame (m), RANGE 1..40", res)

# ---- speed / jitter against a hand computation (hand tip)
pd = P.build_path(pc, P.PathSpec('BONE', A.name, "hand", 'TIP'), FR[0], FR[-1], 1, cf, sc)
p = pd.pos.astype(np.float64)
d = np.linalg.norm(np.diff(p, axis=0), axis=1)
sp = np.empty(len(p)); sp[0] = d[0]; sp[-1] = d[-1]; sp[1:-1] = 0.5 * (d[:-1] + d[1:])
jt = np.empty(len(p)); j = np.linalg.norm(p[2:] - 2 * p[1:-1] + p[:-2], axis=1); jt[1:-1] = j; jt[0] = j[0]; jt[-1] = j[-1]
rep("speed vs hand computation (max abs diff, m/frame)", float(np.abs(pd.speed - sp).max()), "max speed %.4f" % sp.max())
rep("jitter vs hand computation (max abs diff)", float(np.abs(pd.jitter - jt).max()))
# step 2 path: speed divides by the step
pd2 = P.build_path(pc, P.PathSpec('BONE', A.name, "hand", 'TIP'), FR[0], FR[-1], 2, cf, sc)
rep("step 2: speed per frame equals step-1 speed at the same frames (max rel diff, coarse)", float(np.median(np.abs(pd2.speed[1:-1] - sp[::2][1:len(pd2.speed) - 1]) / np.maximum(sp[::2][1:len(pd2.speed) - 1], 1e-6))))
# step 3 with frame range not starting on a key: key marking
pd3 = P.build_path(pc, P.PathSpec('BONE', A.name, "hand", 'TIP'), 2, FR[-1], 3, cf, sc)
rep("step 3 from frame 2: key frames 10/20/30/40 hidden between samples; key squares shown at", pd3.frames[pd3.iskey].tolist(), "hand keys at 1,10,20,30,40")

# ---- key marking
def keys_of(spec):
    pd = P.build_path(pc, spec, FR[0], FR[-1], 1, cf, sc)
    return pd.frames[pd.iskey].tolist()
rep("key squares: upper HEAD (keys on rotation only: the head does not move at those keys)", keys_of(P.PathSpec('BONE', A.name, "upper", 'HEAD')))
rep("key squares: lower (IK-driven, no keys)", keys_of(P.PathSpec('BONE', A.name, "lower", 'TIP')))
rep("key squares: drv (driven, no keys)", keys_of(P.PathSpec('BONE', A.name, "drv", 'TIP')))
rep("key squares: nlab (animated only by an NLA strip)", keys_of(P.PathSpec('BONE', A.name, "nlab", 'HEAD')), "strip keys 1,20,40")
rep("key squares: Prop object path (only ROTATION keys at 7 and 33; location never keyed)", keys_of(P.PathSpec('OBJ', prop.name)))
rep("key squares: Cam (location keys 1,40)", keys_of(P.PathSpec('OBJ', cam.name)))
rep("key squares: ArmA object-level rotation key -> any bone path?", keys_of(P.PathSpec('BONE', A.name, "root", 'HEAD')), "root keys 1,20,40; object rot keys 1,40")

# ---- unselected-then-reselected bone through the runtime
RT = R.RT
cfr = cfg(use_blender_settings=False, path_type='RANGE', frame_start=FR[0], frame_end=FR[-1], ghost_on=False, path_objects=False, path_camera=False)
RT.setup(cfr, sc); RT.active = True
RT.cache = C.PoseCache(sc)
bpy.context.view_layer.objects.active = A
for o in sc.objects:
    o.select_set(o == A)
bpy.ops.object.mode_set(mode='POSE')
for pb in A.pose.bones:
    pb.select = pb.name == "hand"
RT.refresh_targets(bpy.context)
for _ in range(50):
    RT.cache.fill_slice(0.05)
    if not RT.cache.pending():
        break
specs1 = [s.label for s in RT.specs]
for pb in A.pose.bones:
    pb.select = pb.name == "root"
RT.refresh_targets(bpy.context)
for _ in range(50):
    RT.cache.fill_slice(0.05)
    if not RT.cache.pending():
        break
# edit hand while it is not selected (need set excludes it)
fc = find_fc(A, 'pose.bones["hand"].rotation_quaternion', 2)
fc.keyframe_points[2].co[1] += 0.5; fc.update()
bpy.context.view_layer.update()
RT.cache.scan_changes()
for _ in range(50):
    RT.cache.fill_slice(0.05)
    if not RT.cache.pending():
        break
ah = RT.cache.arms[A.name]
stale_now = sum(1 for f in FR if not ah.bvalid[f][ah.bidx["hand"]])
for pb in A.pose.bones:
    pb.select = pb.name == "hand"
RT.refresh_targets(bpy.context)
pend = len(RT.cache.pending())
pd_before_fill = P.build_path(RT.cache, P.PathSpec('BONE', A.name, "hand", 'TIP'), FR[0], FR[-1], 1, cfr, sc)
for _ in range(50):
    RT.cache.fill_slice(0.05)
    if not RT.cache.pending():
        break
pd_after = P.build_path(RT.cache, P.PathSpec('BONE', A.name, "hand", 'TIP'), FR[0], FR[-1], 1, cfr, sc)
truth = np.array([(lambda m: m[:3, 3] + m[:3, 1] * ah.length[ah.bidx["hand"]])(direct_bones(sc, A, f)[ah.bidx["hand"]]) for f in FR])
rep("reselect: hand frames left dirty while unselected", stale_now, "of %d" % len(FR))
rep("reselect: frames pending right after reselection", pend)
rep("reselect: path built BEFORE the refill (what one redraw may show) vs truth, max m", float(np.abs(pd_before_fill.pos - truth).max()), "build_path ignores bvalid")
rep("reselect: path after refill vs truth, max m", float(np.abs(pd_after.pos - truth).max()))
rep("specs while hand selected", specs1)
bpy.ops.object.mode_set(mode='OBJECT')
RT.active = False

# ---- settings sync round trip (no loops: the update callbacks only flag)
MV.register()
pg = bpy.context.window_manager.motion_view
R.RT.setup(R.CfgView(pg, R.RT), sc)
bpy.context.view_layer.objects.active = A
pg.path_type, pg.frame_start, pg.frame_end, pg.frame_step, pg.path_bone_point = 'CURRENT_FRAME', 3, 33, 2, 'TIP'
pg.frame_before, pg.frame_after = 7, 9
bpy.ops.motion_view.sync_settings(to_blender=True)
vb = A.pose.animation_visualization.motion_path
rep("Ours to Blender (pose viz)", dict(type=vb.type, before=vb.frame_before, after=vb.frame_after, start=vb.frame_start, end=vb.frame_end, step=vb.frame_step, loc=vb.bake_location))
vb.frame_end = 77; vb.bake_location = 'HEADS'
bpy.ops.motion_view.sync_settings(to_blender=False)
rep("Blender to ours", dict(type=pg.path_type, end=pg.frame_end, point=pg.path_bone_point))
pg.path_bone_point = 'BOTH'; vb.bake_location = 'TAILS'
bpy.ops.motion_view.sync_settings(to_blender=False)
rep("Blender to ours when ours is BOTH: point kept", pg.path_bone_point)

# ---- Take over on real screen data (wm.windows vs every screen in the file)
wm = bpy.context.window_manager
v3d_all = [(s.name, sp) for s in bpy.data.screens for ar in s.areas if ar.type == 'VIEW_3D' for sp in ar.spaces if sp.type == 'VIEW_3D']
v3d_win = [(w.screen.name) for w in wm.windows]
before = {(n, sp.as_pointer()): sp.overlay.show_motion_paths for n, sp in v3d_all}
P.TakeOver.apply()
after = {(n, sp.as_pointer()): sp.overlay.show_motion_paths for n, sp in v3d_all}
hidden = sum(1 for k in after if before[k] and not after[k])
rep("Take over: windows / screens in windows / 3D view spaces in the file / spaces hidden", dict(windows=len(wm.windows), win_screens=v3d_win, spaces_total=len(v3d_all), hidden=hidden,
    not_hidden=[k[0] for k in after if after[k]]))
# a user toggle in between is overwritten on release
for n, sp in v3d_all:
    if not after[(n, sp.as_pointer())]:
        sp.overlay.show_motion_paths = True        # user turns Blender's paths back on by hand while taken over
        break
P.TakeOver.release()
final = {(n, sp.as_pointer()): sp.overlay.show_motion_paths for n, sp in v3d_all}
rep("Take over release restores the stored values (equal to before)", final == before)
# inactive spaces in a multi-space area (an area switched from 3D View to another editor keeps its 3D view space in spaces[1:])
P.TakeOver.release()

# ---- Bake side effects (pose mode, selected bones + selected objects)
R.RT.cfg = cf = cfg(use_blender_settings=True)
for o in sc.objects:
    o.select_set(o in (A, fol))
bpy.context.view_layer.objects.active = A
bpy.ops.object.mode_set(mode='POSE')
for pb in A.pose.bones:
    pb.select = pb.name in ("hand", "root")
vb.type, vb.frame_before, vb.frame_after, vb.bake_location = 'CURRENT_FRAME', 5, 6, 'HEADS'
vo = fol.animation_visualization.motion_path
vo.type, vo.frame_start, vo.frame_end = 'RANGE', 3, 30
state0 = dict(mode=A.mode, active=bpy.context.view_layer.objects.active.name, sel_obj=sorted(o.name for o in sc.objects if o.select_get()),
              sel_bones=sorted(pb.name for pb in A.pose.bones if pb.select), viz=(vb.type, vb.frame_before, vb.frame_after, vb.bake_location), vo=(vo.type, vo.frame_start, vo.frame_end))
specs = [P.PathSpec('BONE', A.name, "hand", 'TIP'), P.PathSpec('BONE', A.name, "root", 'HEAD'), P.PathSpec('OBJ', fol.name)]
r = P.bake_to_blender(bpy.context, cf, specs, sc)
state1 = dict(mode=A.mode, active=bpy.context.view_layer.objects.active.name, sel_obj=sorted(o.name for o in sc.objects if o.select_get()),
              sel_bones=sorted(pb.name for pb in A.pose.bones if pb.select), viz=(vb.type, vb.frame_before, vb.frame_after, vb.bake_location), vo=(vo.type, vo.frame_start, vo.frame_end))
rep("bake report", r)
rep("bake: state before", state0)
rep("bake: state after", state1, "mode/active/selection/settings should be equal")
hp = A.pose.bones["hand"].motion_path
rep("bake: hand path range and head/tail", dict(start=hp.frame_start, end=hp.frame_end, use_bone_head=hp.use_bone_head, n=len(hp.points)) if hp else None, "around frame 12 -5/+6 expected 7..18")
rep.save()
