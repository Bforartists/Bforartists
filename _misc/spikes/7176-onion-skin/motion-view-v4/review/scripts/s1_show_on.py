"""B: Show On (Active / Selected) on the walk and Rigify scenes, cache cost of subjects nobody shows, the blank when the armature becomes active
again, stale character meshes after a round trip, paths vs onion subjects. -- <walk|rigify> <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("s1_show_on %s [%s]" % (kind, tag))
if kind == "rigify":
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(1.5, 0, 1))
    ball = bpy.context.object
    ball.name = "Ball"
    for f, x in ((1, 1.5), (13, 2.0), (25, 1.0), (37, 2.5)):
        ball.location.x = x
        ball.keyframe_insert("location", frame=f)
sc, arm, pg, sp = launch_like(kind)
ball = bpy.data.objects["Ball"]
cmesh = next(o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers))
win = make_win(tuple(arm.matrix_world.translation + Vector((0, 0, 1))) if False else (0, 0, 1))
fill_all()
settle(win, 0.5)
has_target = hasattr(pg, "ghost_target")
print("INFO ghost_target present:", has_target)

def case(label, objs, active, mode='OBJECT', expect=None, extra=""):
    set_sel(objs, active, mode)
    fill_all()
    settle(win, 0.5)
    n = names(win)
    ok = (expect is None) or n == sorted(expect)
    rows("%s: drawn %s, paths %s %s" % (label, n, sorted(s.label for s in RT.specs), extra), ok, n)
    return n

# ---- ACTIVE
case("Active: armature active, Pose Mode", [arm], arm, 'POSE', [arm.name])
case("Active: armature active, Object Mode", [arm], arm, 'OBJECT', [arm.name])
case("Active: the character mesh active (Object Mode)", [cmesh], cmesh, 'OBJECT', [arm.name])
st_arm = cache_state()
case("Active: Ball active + selected", [ball], ball, 'OBJECT', ["Ball"])
st_ball = cache_state()
rows("cache with the Ball active: arms %s, meshes %s (valid frames %s), tracked in the hidden scene %s, %.3f MB (armature active: arms %s, %.3f MB)"
     % (st_ball["arms"], st_ball["meshes"], st_ball["mesh_valid"], st_ball["tracked"], st_ball["mb"], st_arm["arms"], st_arm["mb"]),
     cmesh.name not in st_ball["meshes"] and arm.name not in st_ball["arms"], st_ball)
case("Active: Ball active, NOT selected", [], ball, 'OBJECT', [])
case("Active: armature selected but not active (Ball active+selected)", [arm, ball], ball, 'OBJECT', ["Ball"])
case("Active: armature selected, nothing active", [arm], None, 'OBJECT', [])
case("Active: nothing selected, nothing active", [], None, 'OBJECT', [])
# hidden active object
set_sel([arm], arm, 'OBJECT'); arm.hide_set(True); cmesh.hide_set(True)
fill_all(); settle(win, 0.5)
n = names(win)
rows("Active: armature active but hidden (hide_set) with its mesh: drawn %s (a hidden character still gets onion skins?)" % n, n == [], n)
arm.hide_set(False); cmesh.hide_set(False)
# hidden collection
coll = bpy.data.collections.new("HideMe"); sc.collection.children.link(coll)
coll.objects.link(ball); sc.collection.objects.unlink(ball)
set_sel([ball], ball, 'OBJECT')
lc = bpy.context.view_layer.layer_collection.children["HideMe"]
lc.hide_viewport = True
fill_all(); settle(win, 0.5)
n = names(win)
rows("Active: Ball active in a collection hidden in the view layer: drawn %s" % n, n == [], n)
lc.hide_viewport = False
# pin + active
set_sel([ball], ball, 'OBJECT')
RT.pins = [(arm.name, sp.bone, None)]
case("Active: Ball active + a pinned bone of the character", [ball], ball, 'OBJECT', sorted(["Ball", arm.name]))
RT.pins = []
# two armatures: a copy of the character (armature + mesh) with the same action
arm2 = arm.copy(); arm2.name = "ARM2"; sc.collection.objects.link(arm2); arm2.location.x += 2.5
m2 = cmesh.copy(); m2.name = "MESH2"; sc.collection.objects.link(m2)
for m in m2.modifiers:
    if m.type == 'ARMATURE':
        m.object = arm2
m2.parent = arm2
case("Active: two armatures, the first active (Pose Mode)", [arm], arm, 'POSE', [arm.name])
st1 = cache_state()
case("Active: two armatures, the second active (Pose Mode)", [arm2], arm2, 'POSE', ["ARM2"])
st2 = cache_state()
rows("two armatures, the second active: cache arms %s meshes %s valid %s, hidden scene links %s" % (st2["arms"], st2["meshes"], st2["mesh_valid"], st2["tracked"]),
     cmesh.name not in st2["meshes"] and cmesh.name not in st2["tracked"], st2)
# ---- SELECTED
if has_target:
    pg.ghost_target = 'SELECTED'
    case("Selected: armature + Ball selected, Ball active", [arm, ball], ball, 'OBJECT', sorted([arm.name, "Ball"]))
    case("Selected: both armatures selected, second active, Object Mode", [arm, arm2], arm2, 'OBJECT', sorted([arm.name, "ARM2"]))
    case("Selected: first armature active in Pose Mode, Ball selected but Ball cannot be in pose mode", [arm, ball], arm, 'POSE', None)
    pg.ghost_target = 'ACTIVE'
set_sel([arm], arm, 'POSE'); fill_all(); settle(win, 0.4)
bpy.data.objects.remove(m2); bpy.data.objects.remove(arm2)
RT.targets_flag = True
s0 = RT.cache.stats["frames_filled"]
fill_all(); settle(win, 1.0)
pend = sorted(RT.cache.pending())
rows("the second character (armature + mesh) deleted while the first is active: pending frames afterwards %s, meshes in the cache %s, frames evaluated in 1 s of idle %d"
     % (pend, sorted(RT.cache.meshes), RT.cache.stats["frames_filled"] - s0), not pend, pend)
# ---- paths vs onion subjects: Ball active, armature pinned path stays, Follows Edit centre for the pinned path
set_sel([ball], ball, 'OBJECT')
fill_all(); settle(win, 0.4)
rows("Ball active: paths %s (Ball path expected), onion %s" % (sorted(s.label for s in RT.specs), names(win)), any(s.owner == "Ball" for s in RT.specs))
# ---- stale character mesh after a round trip (armature active -> Ball active -> edit the character's keys -> armature active)
set_sel([arm], arm, 'POSE')
fill_all(); settle(win, 0.6)
set_sel([ball], ball, 'OBJECT')
fill_all(); settle(win, 0.6)
act = arm.animation_data.action
moved = 0
for fc in [fc for fc in getattr(act, "fcurves", []) if "location" in fc.data_path]:
    for kp in fc.keyframe_points:
        kp.co.y += 0.4; kp.handle_left.y += 0.4; kp.handle_right.y += 0.4
        moved += 1
    fc.update()
if moved == 0:                                   # slotted actions (5.x): walk the layers
    for lay in act.layers:
        for strip in lay.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    if "location" in fc.data_path:
                        for kp in fc.keyframe_points:
                            kp.co.y += 0.4; kp.handle_left.y += 0.4; kp.handle_right.y += 0.4
                            moved += 1
                        fc.update()
bpy.context.view_layer.update()
settle(win, 0.4)
set_sel([arm], arm, 'POSE')
t0 = time.perf_counter()
first = until(win, lambda: arm.name in drawn(win), 5.0)
d = drawn(win)
frames = d.get(arm.name, (0, []))[1]
errs = []
cur = sc.frame_current
for f in frames:
    mc = RT.cache.meshes.get(cmesh.name)
    if mc is None or not mc.valid.get(f):
        continue
    ref = __import__("common").direct_mesh(sc, cmesh, f) if False else None
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = cmesh.evaluated_get(dg)
    co = np.empty(len(eo.data.vertices) * 3, np.float32); eo.data.vertices.foreach_get("co", co)
    Wm = np.array(eo.matrix_world, np.float32)
    ref = co.reshape(-1, 3) @ Wm[:3, :3].T + Wm[:3, 3]
    errs.append((f, float(np.abs(mc.pos[f] - ref).max())))
sc.frame_set(cur)
rows("round trip: %d location keys moved while the Ball was active; first ghost of the armature after it became active again %s s; max error of the drawn character mesh frames vs direct evaluation %s"
     % (moved, None if first is None else round(first, 3), errs), errs and max(e for f, e in errs) < 1e-4, errs)
# ---- blank after re-activation, measured clean (no edit)
set_sel([ball], ball, 'OBJECT'); fill_all(); settle(win, 0.8)
set_sel([arm], arm, 'POSE')
first = until(win, lambda: arm.name in drawn(win), 5.0)
d = drawn(win)
rows("blank: first armature ghost %s s after it became active again (drawn now %s)" % (None if first is None else round(first, 3), {k: v[1] for k, v in d.items()}), first is not None and first < 0.5, first)
full = until(win, lambda: not RT.cache.pending(), 5.0)
rows("all pending frames filled %s s later" % (None if full is None else round(full, 3)), True)
# ---- cost: frames filled and fill time while the Ball is active, per 2 s of idle
for who, objs, act_, mode in (("Ball", [ball], ball, 'OBJECT'), ("armature", [arm], arm, 'POSE')):
    set_sel(objs, act_, mode); fill_all(); settle(win, 0.5)
    RT.cache.invalidate_all("cost probe")
    s0 = dict(RT.cache.stats); t0 = time.perf_counter()
    fill_all(); settle(win, 0.3)
    s1 = RT.cache.stats
    rows("refill after invalidate_all with the %s active: %d frames, %.1f ms fill, tracked in the hidden scene %s, %.3f MB"
         % (who, s1["frames_filled"] - s0["frames_filled"], (s1["fill_time"] - s0["fill_time"]) * 1e3, sorted(o.name for o in RT.cache.tracked_objects()), RT.cache.bytes() / 1048576.0), True)
    trace = []
    for _ in range(6):
        f0_ = RT.cache.stats["frames_filled"]
        RT.last_update = 0.0
        RT.tick()
        trace.append((RT.cache.stats["frames_filled"] - f0_, len(RT.cache.pending()), RT.dirty_flag, RT.cache.window, RT.counters["scans"]))
    rows("... idle ticks afterwards (frames evaluated, pending, dirty, window, scans): %s" % trace, all(t[0] == 0 for t in trace), trace)
# ---- switching active by click during a fade, and undo of a selection change
set_sel([arm], arm, 'POSE'); fill_all(); settle(win, 0.6)
set_sel([ball], ball, 'OBJECT'); RT.tick(); win.pump(0.05)
mid = drawn(win)
set_sel([arm], arm, 'POSE'); RT.tick(); win.pump(0.05)
mid2 = drawn(win)
settle(win, 0.6)
end = names(win)
rows("switch during a fade: mid-fade %s, after switching back mid-fade %s, settled %s" % ({k: v[0] for k, v in mid.items()}, {k: v[0] for k, v in mid2.items()}, end), end == [arm.name], end)
# playback (screen.is_animation_playing is not available headless: RT.playing patched)
R.Runtime.playing = lambda self: True
set_sel([ball], ball, 'OBJECT')
for _ in range(10):
    R.timer_tick()
pl = names(win)
R.Runtime.playing = lambda self: False
settle(win, 0.6)
rows("selection changed to the Ball DURING playback (the timer does not retarget while playing): drawn during playback %s, after %s" % (pl, names(win)), True)
rows.done("s1_show_on_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
