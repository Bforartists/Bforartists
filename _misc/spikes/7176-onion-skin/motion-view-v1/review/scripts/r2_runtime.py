"""R2: does the runtime (hidden-scene filling through RT.tick) disturb the user's scene? Handlers, undo, save, unregister, playback, modal.
bforartists -b --factory-startup <copy of biped_walk.blend> --python r2_runtime.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
from motion_view.mv_runtime import RT, CfgView

rep = Rep("r2_runtime" + os.environ.get("R2_TAG", ""))
sc = bpy.context.scene
arm = bpy.data.objects["PLAIN ARMATURE A"]
ball = bpy.data.objects.get("Ball")
rep("scene", dict(objects=[o.name for o in sc.objects], frames=(sc.frame_start, sc.frame_end)))

# key spacing of the walk (ghosts 'on keys only' default)
kf = sorted(set(round(k.co[0]) for fc in C.iter_fcurves(arm) for k in fc.keyframe_points))
rep("walk key frames (all channels)", kf[:60])

MV.register()
pg = bpy.context.window_manager.motion_view
pg.use_blender_settings = False
pg.path_type = 'RANGE'
pg.frame_start, pg.frame_end, pg.frame_step = sc.frame_start, sc.frame_end, 1
for o in sc.objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
for p in arm.pose.bones:
    p.select = False
arm.pose.bones["mixamorig:LeftHand"].select = True
sc.frame_set(25)
RT.setup(CfgView(pg, RT), sc)
RT.pins = [(arm.name, "mixamorig:LeftHand", "TIP"), (arm.name, "mixamorig:Hips", "HEAD")]

# third-party style handlers
calls = dict(fc_pre=[], fc_post=[], dg_post=[])


def h_fc_pre(scene, dg=None):
    calls["fc_pre"].append((scene.name, scene.frame_current))


def h_fc_post(scene, dg=None):
    calls["fc_post"].append((scene.name, scene.frame_current))
    if ball is not None:                    # an add-on that writes shared data from the frame it is told about
        ball["frame_seen"] = scene.frame_current
        ball.scale[0] = 1.0 + 0.01 * scene.frame_current


def h_dg_post(scene, dg=None):
    calls["dg_post"].append(scene.name)


bpy.app.handlers.frame_change_pre.append(h_fc_pre)
bpy.app.handlers.frame_change_post.append(h_fc_post)
bpy.app.handlers.depsgraph_update_post.append(h_dg_post)
sc.frame_set(25)                            # user's own frame change: handler sees the user's scene
for k in calls:
    calls[k].clear()

# user state before
sc.tool_settings.use_keyframe_insert_auto = True
pbk = arm.pose.bones["mixamorig:LeftForeArm"]
keyed_paths = {fc.data_path for fc in C.iter_fcurves(arm)}
rot_prop = "rotation_quaternion" if pbk.rotation_mode == 'QUATERNION' else "rotation_euler"
rep("LeftForeArm rotation keyed?", 'pose.bones["mixamorig:LeftForeArm"].%s' % rot_prop in keyed_paths, rot_prop)
getattr(pbk, rot_prop)[1] += 0.25           # unkeyed edit of a KEYED channel (pose, not keyed yet)
pbk.scale[0] = 1.2                          # unkeyed channel
bpy.context.view_layer.update()
edit_rot = tuple(getattr(pbk, rot_prop)); edit_scale = tuple(pbk.scale)
n_keys0 = sum(len(fc.keyframe_points) for fc in C.iter_fcurves(arm))
state0 = dict(frame=sc.frame_current, active=bpy.context.view_layer.objects.active.name, mode=arm.mode,
              sel_obj=sorted(o.name for o in sc.objects if o.select_get()), sel_bones=sorted(b.name for b in arm.pose.bones if b.select),
              ball_scale=tuple(ball.scale) if ball else None, ball_fh=ball.get("frame_seen") if ball else None)
dirty0 = bpy.data.is_dirty

# ---- switch on and fill through the timer function
t0 = time.perf_counter()
pg.enabled = True
ticks = 0; tick_ms = []
for i in range(2000):
    RT.last_update = 0.0
    RT.targets_flag = True                  # stands in for the 0.25 s periodic retarget of the real timer (ticks here are ms apart)
    t = time.perf_counter(); RT.tick(); tick_ms.append((time.perf_counter() - t) * 1e3)
    ticks += 1
    if not RT.cache.pending() and not RT.dirty_flag and i > 3:
        break
fill_s = time.perf_counter() - t0
state1 = dict(frame=sc.frame_current, active=bpy.context.view_layer.objects.active.name, mode=arm.mode,
              sel_obj=sorted(o.name for o in sc.objects if o.select_get()), sel_bones=sorted(b.name for b in arm.pose.bones if b.select),
              ball_scale=tuple(ball.scale) if ball else None, ball_fh=ball.get("frame_seen") if ball else None)
rep("fill through RT.tick", dict(ticks=ticks, seconds=fill_s, max_tick_ms=max(tick_ms), frames_filled=RT.cache.stats["frames_filled"],
                                 window=RT.cache.window, want_mesh=sorted(RT.cache.want_mesh), specs=[s.label for s in RT.specs]))
rep("user state unchanged (frame, active, mode, selection)", {k: (state0[k], state1[k]) for k in state0 if state0[k] != state1[k]} or "all same")
rep("unkeyed edit on a keyed channel survives", np.allclose(getattr(pbk, rot_prop), edit_rot), (tuple(getattr(pbk, rot_prop)), edit_rot))
rep("unkeyed edit on an unkeyed channel survives", np.allclose(pbk.scale, edit_scale))
rep("keys unchanged with Auto Key on", sum(len(fc.keyframe_points) for fc in C.iter_fcurves(arm)) == n_keys0)
rep("bpy.data.is_dirty before/after", (dirty0, bpy.data.is_dirty))
rep("third-party handler calls during the fill", dict(fc_pre=len(calls["fc_pre"]), fc_post=len(calls["fc_post"]), fc_scenes=sorted(set(s for s, f in calls["fc_post"])),
                                                      fc_frames=[f for s, f in calls["fc_post"]][:10], dg_post=len(calls["dg_post"]), dg_scenes={s: calls["dg_post"].count(s) for s in set(calls["dg_post"])}))
rep("a frame handler that writes shared data: Ball after the fill (user frame 25)", dict(ball_frame_seen=state1["ball_fh"], ball_scale_x=state1["ball_scale"][0] if ball else None,
                                                                                         expected_scale_x=1.25))
rep("scenes after fill", [s.name for s in bpy.data.scenes])
for k in calls:
    calls[k].clear()

# ---- scrub, then any update of the armature (a selection click): does the static snapshot see driven/animated originals change?
def scan_after_scrub(frames):
    ev_all = []
    for f in frames:
        sc.frame_set(f)
        ev = RT.cache.scan_changes()
        ev_all.append(len(ev))
    return ev_all
rep("biped: scan events after each frame change (0 = nothing re-dirtied)", scan_after_scrub([26, 27, 30, 12]))
RT.cache.fill_slice(1.0); RT.cache.finish(); sc.frame_set(25)

# ---- playback emulation
RT.cache.invalidate_all("test")
orig_playing = RT.playing
RT.playing = lambda: True
f0 = RT.cache.stats["frames_filled"]
iv = [RT.tick() for _ in range(5)]
rep("during playback: tick intervals and frames filled", (iv, RT.cache.stats["frames_filled"] - f0))
RT.playing = orig_playing

# ---- modal transform emulation: depsgraph updates keep arriving every tick (on_depsgraph sets dirty_flag + last_update)
f0 = RT.cache.stats["frames_filled"]; s0 = RT.counters["scans"]
hid_seen = 0
for i in range(10):
    RT.dirty_flag = True; RT.last_update = time.time()
    RT.tick()
    hid_seen += any(s.name.startswith(C.HID) for s in bpy.data.scenes)
rep("during a 'modal' (updates every tick): frames filled, scans, ticks with the hidden scene alive", (RT.cache.stats["frames_filled"] - f0, RT.counters["scans"] - s0, hid_seen))
for _ in range(50):
    RT.last_update = 0.0; RT.tick()
    if not RT.cache.pending() and not RT.dirty_flag:
        break

# ---- the hidden scene and the undo memfile
RT.cache.invalidate_all("test")
RT.cache.fill_slice(0.0)                     # one frame: the hidden scene stays alive between slices
alive = [s.name for s in bpy.data.scenes]
try:
    r_push = bpy.ops.ed.undo_push(message="review: hidden scene in flight")
except Exception as e:
    r_push = repr(e)
RT.cache.fill_slice(1.0); RT.cache.finish()
pbk.location[0] += 0.01
try:
    bpy.ops.ed.undo_push(message="review: edit")
    r_undo = bpy.ops.ed.undo()
except Exception as e:
    r_undo = repr(e)
after_undo = [s.name for s in bpy.data.scenes]
arm = bpy.data.objects["PLAIN ARMATURE A"]; pbk = arm.pose.bones["mixamorig:LeftForeArm"]; sc = bpy.context.scene
rep("undo with the hidden scene alive at the undo push", dict(scenes_at_push=alive, push=str(r_push), undo=str(r_undo), scenes_after_undo=after_undo,
                                                            arm_users_scene=[s.name for s in arm.users_scene]))
try:
    for _ in range(50):
        RT.last_update = 0.0; RT.tick()
    rep("ticks after undo run without error", True, str(D.ERR["text"])[:200])
except Exception as e:
    rep("ticks after undo run without error", False, repr(e))
rep("scenes after undo + ticks", [s.name for s in bpy.data.scenes])
try:
    RT.cache.scene.name
    rep("cache scene reference after undo", "alive")
except ReferenceError:
    rep("cache scene reference after undo", "DEAD (re-pointed by the test to go on)")
RT.cache.scene = bpy.context.scene; RT.cache.ev.scene = bpy.context.scene; sc = bpy.context.scene

# ---- save while a fill is in flight
RT.cache.invalidate_all("test")
RT.cache.fill_slice(0.0)
alive = [s.name for s in bpy.data.scenes]
path = os.path.join(TMP, "r2_saved_midfill.blend")
bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
with bpy.data.libraries.load(path) as (src, dst):
    saved_scenes = list(src.scenes)
err = None
try:
    for _ in range(30):
        RT.last_update = 0.0; RT.tick()
except Exception as e:
    err = repr(e)
rep("save mid-fill", dict(scenes_before_save=alive, scenes_in_file=saved_scenes, tick_error_after=err, scenes_now=[s.name for s in bpy.data.scenes]))

# ---- unregister mid-fill
RT.cache.invalidate_all("test")
RT.cache.fill_slice(0.0)
alive = [s.name for s in bpy.data.scenes]
MV.unregister()
inv = R.handler_inventory()
rep("unregister mid-fill", dict(scenes_before=alive, scenes_after=[s.name for s in bpy.data.scenes], our_handlers=inv,
                               timer=bpy.app.timers.is_registered(R.timer_tick), wm_prop=hasattr(bpy.types.WindowManager, "motion_view"),
                               arm_users_scene=len(arm.users_scene)))
# ---- register twice / unregister twice
res = {}
try:
    MV.register(); res["register 1"] = "ok"
    MV.register(); res["register 2"] = "ok"
except Exception as e:
    res["register 2"] = repr(e)[:160]
try:
    MV.unregister(); res["unregister 1"] = "ok"
    MV.unregister(); res["unregister 2"] = "ok"
except Exception as e:
    res["unregister 2"] = repr(e)[:160]
res["inventory after"] = R.handler_inventory()
rep("register twice / unregister twice", res)
bpy.app.handlers.frame_change_pre.remove(h_fc_pre); bpy.app.handlers.frame_change_post.remove(h_fc_post); bpy.app.handlers.depsgraph_update_post.remove(h_dg_post)
rep.save()
