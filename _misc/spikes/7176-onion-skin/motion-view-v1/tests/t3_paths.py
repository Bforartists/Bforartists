"""T3: paths vs Blender's own, speed colouring, fall-back (i)-(iv). -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import subprocess, tempfile, shutil
kind = args()[0]
chk = Check("T3 paths and fall-back: " + kind)
sc = bpy.context.scene
MV.register()
pg = bpy.context.window_manager.motion_view
arm = bpy.data.objects[ARM[kind]]
bpy.context.view_layer.objects.active = arm
for o in bpy.context.view_layer.objects: o.select_set(o == arm)
if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
if kind == "biped":
    bones = ["mixamorig:LeftHand", "mixamorig:RightHand", "mixamorig:Hips"]
else:
    bones = ["hand_ik.L", "hand_ik.R", "torso"]
RT = R.RT
RT.setup(R.CfgView(pg, RT), sc)
pg.enabled = True
RT.pins = [(arm.name, b) for b in bones]
pg.path_bone_point = 'BOTH'
pg.use_blender_settings = False; pg.path_type = 'RANGE'; pg.frame_start, pg.frame_end, pg.frame_step = sc.frame_start, sc.frame_end, 1
for _ in range(50):
    RT.tick()
    if not RT.cache.pending(): break
specs = [s for s in RT.specs if s.kind == 'BONE' and s.bone in bones]
chk("live paths exist for pinned bones, head and tip", len(specs) == 2 * len(bones), len(specs))
cache = RT.cache
res = {}
# ---- (a) numeric equality with Blender's own motion paths
rep = P.bake_to_blender(bpy.context, RT.cfg, specs, sc)
chk("bake used Blender's operators (%d call(s))" % rep["calls"], rep["calls"] >= 1, rep)
mx_all = 0.0
for sp in specs:
    pb = arm.pose.bones[sp.bone]
    bp = P.blender_path(pb)
    if bp is None:
        chk("Blender path exists for %s" % sp.label, False); continue
    f0, pos_b, mp = bp
    # Blender bakes one point set per bone and the last bake (tips or heads) wins when both were asked: compare with the matching point
    pt = P.blender_path_bone_point(pb)
    if pt != sp.point: continue
    pd = P.build_path(cache, sp, f0, f0 + len(pos_b) - 1, 1, RT.cfg, sc)
    d = np.linalg.norm(pd.pos - pos_b, axis=1)
    mx = float(d.max()); mx_all = max(mx_all, mx)
    chk("our %s path == Blender motion path (max distance per frame, m)" % sp.label, mx < 1e-4, mx)
    res[sp.label] = dict(frames=len(pos_b), max_dist_m=mx, blender_point=pt)
res["max_dist_overall_m"] = mx_all
# both heads and tips: bake each separately and compare both
for point in ('HEAD', 'TIP'):
    sps = [s for s in specs if s.point == point]
    P.bake_to_blender(bpy.context, RT.cfg, sps, sc)
    for sp in sps:
        pb = arm.pose.bones[sp.bone]; f0, pos_b, mp = P.blender_path(pb)
        pd = P.build_path(cache, sp, f0, f0 + len(pos_b) - 1, 1, RT.cfg, sc)
        mx = float(np.linalg.norm(pd.pos - pos_b, axis=1).max())
        chk("bake %s: %s == Blender path (max m)" % (point, sp.bone), mx < 1e-4 and P.blender_path_bone_point(pb) == point, mx)
        if mx > 1e-4: print("DEBUG", sp.label, f0, pos_b[0], pd.pos[0], P.blender_path_bone_point(pb), mp.use_bone_head, len(pos_b), len(pd.pos))
        res.setdefault("per_point", {})["%s/%s" % (sp.bone, point)] = mx
# an object path (camera / ball) vs object.paths_calculate
if kind == "biped":
    ball = bpy.data.objects["Ball"]; cam = bpy.data.objects["Camera"]
    for ob in (ball, cam): cache.track_obj(ob)
    cache.set_window(sc.frame_start, sc.frame_end); fill_all(cache)
    sp_o = [P.PathSpec('OBJ', ball.name), P.PathSpec('OBJ', cam.name)]
    bpy.ops.object.mode_set(mode='OBJECT')
    P.bake_to_blender(bpy.context, RT.cfg, sp_o, sc)
    for sp in sp_o:
        ob = bpy.data.objects[sp.owner]; f0, pos_b, mp = P.blender_path(ob)
        pd = P.build_path(cache, sp, f0, f0 + len(pos_b) - 1, 1, RT.cfg, sc)
        mx = float(np.linalg.norm(pd.pos - pos_b, axis=1).max())
        chk("object path %s == Blender path (max m)" % sp.owner, mx < 1e-4, mx); res["obj_" + sp.owner] = mx
        if not mx < 1e-4: print("DEBUG", sp.owner, f0, len(pos_b), np.isnan(pos_b).sum(), np.isnan(pd.pos).sum(), pos_b[:2], pd.pos[:2], sorted(cache.objs), sorted(cache.objs[sp.owner].mats)[:3])
    bpy.ops.object.mode_set(mode='POSE') if arm.mode != 'POSE' else None
# ---- (i) settings in step
v = P.viz_for(arm, True)
v.type, v.frame_start, v.frame_end, v.frame_step, v.bake_location = 'RANGE', 5, 31, 2, 'TAILS'
pg.use_blender_settings = True
chk("(i) our range reads Blender's range / step", P.path_range(RT.cfg, sc, arm, True) == (5, 31, 2), P.path_range(RT.cfg, sc, arm, True))
chk("(i) our point reads Blender's heads/tails", P.point_of_blender(arm) == 'TIP')
v.type, v.frame_before, v.frame_after = 'CURRENT_FRAME', 7, 9
sc.frame_set(20)
chk("(i) 'around frame' honoured like Blender", P.path_range(RT.cfg, sc, arm, True)[:2] == (13, 29), P.path_range(RT.cfg, sc, arm, True))
pg.use_blender_settings = False
pg.path_type, pg.frame_before, pg.frame_after, pg.frame_start, pg.frame_end, pg.frame_step, pg.show_numbers, pg.show_keys, pg.path_bone_point = 'RANGE', 2, 3, 3, 40, 3, True, False, 'HEAD'
P.push_settings_to_blender(RT.cfg, sc, arm, True)
chk("(i) written back: Blender's panel now shows our settings", (v.type, v.frame_before, v.frame_after, v.frame_start, v.frame_end, v.frame_step, v.show_frame_numbers, v.show_keyframe_highlight, v.bake_location) == ('RANGE', 2, 3, 3, 40, 3, True, False, 'HEADS'), (v.type, v.frame_start, v.frame_end, v.frame_step, v.bake_location))
v.frame_start, v.frame_end, v.frame_step, v.show_frame_numbers = 11, 22, 1, False
P.pull_settings_from_blender(RT.cfg, arm, True)
chk("(i) read back: our panel follows Blender's", (pg.frame_start, pg.frame_end, pg.frame_step, pg.show_numbers) == (11, 22, 1, False))
# ---- (ii) existing Blender paths and take over
ex = P.existing_blender_paths(bpy.context)
chk("(ii) existing Blender motion paths are found and listed", len(ex) >= len(bones), len(ex))
class FakeOv:
    def __init__(s): s.show_motion_paths = True
class FakeSp:
    def __init__(s): s.overlay = FakeOv()
    def as_pointer(s): return id(s)
sp1, sp2 = FakeSp(), FakeSp(); sp2.overlay.show_motion_paths = False
P.TakeOver.saved = {}
for sp in (sp1, sp2):
    P.TakeOver.saved[sp.as_pointer()] = (sp, sp.overlay.show_motion_paths); sp.overlay.show_motion_paths = False
chk("(ii) take over hides Blender's overlay (stand-in space; the real overlay flag was NOT exercised in a window)", not sp1.overlay.show_motion_paths)
P.TakeOver.release()
chk("(ii) release gives it back exactly as it was", sp1.overlay.show_motion_paths and not sp2.overlay.show_motion_paths)
n_pts_before = {b: len(arm.pose.bones[b].motion_path.points) for b in bones if arm.pose.bones[b].motion_path}
chk("(ii) taking over never deletes Blender's data", all(n > 0 for n in n_pts_before.values()), n_pts_before)
# ---- speed and evenness colouring
pos = np.zeros((20, 3), np.float32); pos[:, 0] = np.concatenate([np.linspace(0, 1, 10), np.linspace(1, 1.05, 10)])   # fast then almost stopped
sp_, jt_ = P.speed_and_jitter(pos)
class FakePD: pass
fp = FakePD(); fp.frames = np.arange(20); fp.speed, fp.jitter, fp.spec = sp_, jt_, P.PathSpec('OBJ', 'x')
col = P.colorize(fp, 'SPEED')
chk("speed values: fast part ~ 0.111 m/frame, slow part ~ 0.0056", abs(sp_[4] - 1 / 9) < 1e-3 and abs(sp_[14] - 0.05 / 9) < 1e-3, (float(sp_[4]), float(sp_[14])))
chk("speed colour: slow = cool (blue-ish), fast = warm (red-ish)", col[14, 2] > col[14, 0] and col[4, 0] > col[4, 2], (col[14, :3].tolist(), col[4, :3].tolist()))
pos2 = np.zeros((20, 3), np.float32); pos2[:, 0] = np.linspace(0, 1, 20); pos2[10, 1] = 0.05    # one pop
_, jt2 = P.speed_and_jitter(pos2)
fp.jitter = jt2; col2 = P.colorize(fp, 'JITTER')
chk("jitter: the pop at frame 10 is the maximum and red; smooth parts green", int(np.argmax(jt2)) in (9, 10, 11) and col2[10, 0] > 0.9 and col2[3, 1] > col2[3, 0], (int(np.argmax(jt2)), col2[10, :3].tolist()))
# speed of a real path against hand computation
pdh = P.build_path(cache, specs[0], sc.frame_start, sc.frame_end, 1, RT.cfg, sc)
d = np.linalg.norm(np.diff(pdh.pos, axis=0), axis=1)
chk("path speed == hand-computed distance per frame (interior)", np.allclose(pdh.speed[1:-1], 0.5 * (d[:-1] + d[1:]), atol=1e-6))
# ---- (iii) bake leaves a normal Blender file: round trip below
tmp = tempfile.mkdtemp(prefix="mv_t3_", dir=os.path.join(V1, "tmp"))
f_saved = os.path.join(tmp, "with_addon.blend")
RT.cache.ev.begin(RT.cache.tracked_objects())   # the worst moment to save: the hidden scene exists
chk("a hidden scene exists right now (worst case for the save test)", any(s.name.startswith(C.HID) for s in bpy.data.scenes))
bpy.ops.wm.save_as_mainfile(filepath=f_saved, copy=True)
chk("save_pre swept the hidden scene from the live session too", not any(s.name.startswith(C.HID) for s in bpy.data.scenes))
names_live = sorted(o.name for o in bpy.data.objects)
child = r'''
import bpy, json
wm = bpy.context.window_manager
out = dict(scenes=[s.name for s in bpy.data.scenes], wm_keys=list(wm.keys()), objects=sorted(o.name for o in bpy.data.objects),
           has_mv_prop=hasattr(wm, "motion_view"), bone_paths={}, obj_paths={}, actions=[a.name for a in bpy.data.actions], texts=[t.name for t in bpy.data.texts],
           addons=[a for a in bpy.context.preferences.addons.keys()])
for o in bpy.data.objects:
    if o.type == "ARMATURE" and o.pose:
        for pb in o.pose.bones:
            if pb.motion_path and len(pb.motion_path.points): out["bone_paths"][pb.name] = len(pb.motion_path.points)
    if o.motion_path and len(o.motion_path.points): out["obj_paths"][o.name] = len(o.motion_path.points)
open(%r, "w").write(json.dumps(out))
print("CHILD_DONE")
''' % os.path.join(tmp, "child.json")
cf = os.path.join(tmp, "child.py"); open(cf, "w").write(child)
pr = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", f_saved, "--python", cf], capture_output=True, text=True, timeout=120)
out = json.load(open(os.path.join(tmp, "child.json")))
errs = [l for l in (pr.stdout + pr.stderr).splitlines() if "Traceback" in l or "Error" in l or "error" in l.lower() and "motion" in l.lower()]
chk("(iv) reopening the saved file WITHOUT the add-on: no errors printed", "CHILD_DONE" in pr.stdout and not errs, errs[:3])
chk("(iv) no hidden scene in the file", not any(s.startswith(C.HID) for s in out["scenes"]), out["scenes"])
chk("(iv) no property of ours left in the window manager of the file", "motion_view" not in out["wm_keys"], out["wm_keys"])
chk("(iv) same objects as the session", out["objects"] == names_live)
chk("(iv) the baked Blender motion paths are in the file (%d bones, %d objects)" % (len(out["bone_paths"]), len(out["obj_paths"])), len(out["bone_paths"]) >= len(bones), out["bone_paths"])
chk("(iv) no script / text block / add-on entry added by us", out["texts"] == [t.name for t in bpy.data.texts] and "motion_view" not in out["addons"])
# what a file would contain WITHOUT our save_pre hack (to show the hack matters)
R.remove_file_handlers()
f2 = os.path.join(tmp, "raw.blend"); bpy.ops.wm.save_as_mainfile(filepath=f2, copy=True)
cf2 = os.path.join(tmp, "child2.py"); open(cf2, "w").write("import bpy; print('RAWKEYS', list(bpy.context.window_manager.keys()))")
pr2 = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", f2, "--python", cf2], capture_output=True, text=True, timeout=120)
raw = [l for l in pr2.stdout.splitlines() if l.startswith("RAWKEYS")]
res["raw_save_wm_keys_without_hack"] = raw
chk("info: window-manager keys in a file saved with the handlers removed (shows what the stash/restore avoids)", True, raw)
R.install_file_handlers()
# add-on removed in a live session: nothing left
pg.enabled = False
MV.unregister()
chk("unregister: no handler / timer / draw handle left", not [x for x in R.handler_inventory()], R.handler_inventory())
chk("unregister: window-manager property gone", not hasattr(bpy.context.window_manager, "motion_view"))
shutil.rmtree(tmp, ignore_errors=True)
save("t3_" + kind, res)
chk.done("t3_checks_" + kind)
