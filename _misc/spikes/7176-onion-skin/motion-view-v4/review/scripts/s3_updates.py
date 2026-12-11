"""D: what depsgraph_update_post reports (which ids, is_updated_transform / is_updated_geometry) for selection changes, transforms of an unkeyed
object, of an unkeyed channel of a keyed object, of a pose bone, key inserts, frame changes; what v3.1 then marks as 'moving' and whether the
onion skins hide during a simulated modal transform (writes + view_layer.update() every 30 ms, the timer running in between), when they come
back, and whether they then equal direct evaluation. -- walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("s3_updates %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
ball = bpy.data.objects["Ball"]
cmesh = bpy.data.objects["PLAIN MESH A"]
win = make_win((0, 0, 1))
fill_all(); settle(win, 0.5)
LOG_ = []


def rec(scene, depsgraph):
    LOG_.append([(u.id.name, u.id.__class__.__name__, u.is_updated_transform, u.is_updated_geometry) for u in depsgraph.updates])


bpy.app.handlers.depsgraph_update_post.append(rec)
has_moving = hasattr(RT, "moving")


def step(label, fn):
    LOG_.clear()
    if has_moving:
        RT.moving.clear()
    fn()
    bpy.context.view_layer.update()
    mv = sorted(RT.moving) if has_moving else None
    rows("%s: %d handler calls, updates %s; v3.1 marks moving %s" % (label, len(LOG_), LOG_, mv), True)
    return mv


# ---- selection
set_sel([arm], arm, 'POSE'); bpy.context.view_layer.update(); fill_all(); settle(win, 0.4)
mv = step("pose bone selection change (pb.select)", lambda: [setattr(pb, "select", pb.name == "mixamorig:Spine") for pb in arm.pose.bones])
rows("a pose bone selection is NOT taken for a transform", not mv, mv)
mv = step("pose: bpy.ops.pose.select_all(DESELECT)", lambda: bpy.ops.pose.select_all(action='DESELECT'))
rows("pose select_all is NOT taken for a transform", not mv, mv)
set_sel([ball], ball, 'OBJECT'); bpy.context.view_layer.update(); fill_all(); settle(win, 0.4)
mv = step("object selection change (select_set)", lambda: (arm.select_set(True), ball.select_set(False)))
rows("an object selection change is NOT taken for a transform", not mv, mv)
mv = step("object: bpy.ops.object.select_all(SELECT)", lambda: bpy.ops.object.select_all(action='SELECT'))
rows("object select_all is NOT taken for a transform", not mv, mv)
set_sel([ball], ball, 'OBJECT'); bpy.context.view_layer.update(); fill_all(); settle(win, 0.4)
step("frame change (frame_set)", lambda: sc.frame_set(sc.frame_current + 1))
step("frame change back", lambda: sc.frame_set(sc.frame_current - 1))
mv = step("Ball rotation (an unkeyed channel of a keyed object) written", lambda: setattr(ball, "rotation_euler", (0.3, 0, 0)))
ball.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
mv = step("another object (CamTarget) moved", lambda: setattr(bpy.data.objects["CamTarget"].location, "x", bpy.data.objects["CamTarget"].location.x + 0.1))
rows("moving an unrelated object does not mark the Ball", "Ball" not in (mv or []), mv)
mv = step("keyframe_insert on the Ball at the current frame (unchanged value)", lambda: ball.keyframe_insert("location", frame=sc.frame_current))
rows("a key insert with the value unchanged: Ball marked moving? %s" % mv, True)
# camera with path on
mv = step("material colour change of the Ball's material (if any) / object colour", lambda: setattr(ball, "color", (1, 0, 0, 1)))
rows("an object colour change marks the Ball moving (it is no transform) %s" % mv, "Ball" not in (mv or []), mv)
fill_all(); settle(win, 0.5)


def modal(label, write, subject, n=15, dt=0.03, end=None, check=None):
    """n updates dt apart (the timer runs in between); -> (drawn during each step, seconds until the subject is drawn again after the end)"""
    fill_all(); settle(win, 0.6)
    before = names(win)
    during = []
    for i in range(n):
        write(i)
        bpy.context.view_layer.update()
        win.pump(dt)
        during.append(subject in names(win))
    if end:
        end()
        bpy.context.view_layer.update()
    t_back = until(win, lambda: subject in names(win) and not RT.cache.pending(), 5.0)
    err = check() if check else None
    rows("%s: before %s; subject drawn during the %d updates %s; drawn again and filled %s s after the end; error vs direct %s"
         % (label, before, n, "".join("Y" if d else "." for d in during), None if t_back is None else round(t_back, 3), err), t_back is not None and (err is None or err < 1e-4))
    return during


def obj_err(ob):
    o = RT.cache.objs.get(ob.name)
    if o is None:
        return None
    cur = sc.frame_current
    e = 0.0
    for f in sorted(o.mats):
        if not o.valid.get(f):
            continue
        sc.frame_set(f)
        e = max(e, float(np.abs(np.array(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world, np.float32) - o.mats[f]).max()))
    sc.frame_set(cur)
    return e


def mesh_err():
    mc = RT.cache.meshes.get(cmesh.name)
    cur = sc.frame_current
    e = 0.0
    for f, v in mc.valid.items():
        if not v:
            continue
        sc.frame_set(f)
        eo = cmesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        co = np.empty(len(eo.data.vertices) * 3, np.float32); eo.data.vertices.foreach_get("co", co)
        Wm = np.array(eo.matrix_world, np.float32)
        e = max(e, float(np.abs(mc.pos[f] - (co.reshape(-1, 3) @ Wm[:3, :3].T + Wm[:3, 3])).max()))
    sc.frame_set(cur)
    return e


set_sel([ball], ball, 'OBJECT')
modal("Ball: rotate an UNKEYED channel 15 times", lambda i: setattr(ball, "rotation_euler", (0.05 * (i + 1), 0, 0)), "Ball",
      check=lambda: obj_err(ball))
modal("Ball: move the KEYED location without Auto Key (the keyed ghosts stay right)", lambda i: setattr(ball.location, "z", ball.location.z + 0.02), "Ball",
      end=lambda: sc.frame_set(sc.frame_current), check=lambda: obj_err(ball))
sc.tool_settings.use_keyframe_insert_auto = True
modal("Ball with Auto Key: move the keyed location, then the key insert Auto Key does at the end", lambda i: setattr(ball.location, "z", ball.location.z + 0.02), "Ball",
      end=lambda: ball.keyframe_insert("location", frame=sc.frame_current), check=lambda: obj_err(ball))
sc.tool_settings.use_keyframe_insert_auto = False
set_sel([arm], arm, 'POSE')
hips = arm.pose.bones["mixamorig:Hips"]
spine = arm.pose.bones["mixamorig:Spine"]
modal("Pose: G on the KEYED hips (no Auto Key): the neighbour keys' ghosts are not stale", lambda i: setattr(hips.location, "x", hips.location.x + 0.01), arm.name,
      end=lambda: sc.frame_set(sc.frame_current), check=mesh_err)
# an unkeyed bone channel: hips scale (not keyed in the walk?)
keyed_scale = any("Hips\"].scale" in fc.data_path for fc in getattr(arm.animation_data.action, "fcurves", []))
modal("Pose: S on the hips scale (keyed: %s)" % keyed_scale, lambda i: setattr(hips, "scale", (1 + 0.01 * (i + 1),) * 3), arm.name, check=mesh_err)
hips.scale = (1, 1, 1); bpy.context.view_layer.update(); fill_all(); settle(win, 0.5)
# another object keeps updating (a property written every 30 ms on an unrelated object): does the subject stay visible?
set_sel([ball], ball, 'OBJECT')
ct = bpy.data.objects["CamTarget"]
modal("unrelated CamTarget updated every 30 ms (the Ball is the subject)", lambda i: setattr(ct.location, "x", ct.location.x + 0.001), "Ball")
# the subject updated continuously for 2 s: a driver-like stream of transform updates
d = modal("Ball rotation written every 30 ms for 2 s", lambda i: setattr(ball, "rotation_euler", (0.0005 * i, 0, 0)), "Ball", n=66)
ball.rotation_euler = (0, 0, 0)
# runtime off/on while 'moving' is set
ball.rotation_euler = (0.2, 0, 0); bpy.context.view_layer.update()
pg.ghost_on = pg.paths_on = False
pg.ghost_on = True
t = until(win, lambda: "Ball" in names(win), 3.0)
rows("runtime switched off and on right after a transform: Ball ghosts back after %s s" % (None if t is None else round(t, 3)), t is not None and t < 1.0, t)
ball.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
bpy.app.handlers.depsgraph_update_post.remove(rec)
rows.done("s3_updates_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
