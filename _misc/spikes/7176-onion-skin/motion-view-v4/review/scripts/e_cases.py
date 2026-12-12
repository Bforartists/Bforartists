"""E: onion skins during a transform (the v4 moved() rule). One case per run: -- walk <tag> <case> [KEYS|EVERY]
Per update step (write, view_layer.update, real timer pump 30 ms, one forced redraw) the subject's ghosts are classified:
  Y drawn and equal to a truth evaluation (own hidden scene, unkeyed hand edits included, keyed channels from the action),
  S drawn and STALE (max error > 1e-4 over the valid drawn frames), . hidden, - drawn set empty.
After the end (release / key insert) the same is sampled every ~15 ms for 0.7 s: the stale time after the end is reported."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag, case = args()[0], args()[1], args()[2]
gmode = args()[3] if len(args()) > 3 else 'KEYS'
rows = Rows("e_cases %s %s %s [%s]" % (kind, case, gmode, tag))
ARMN = "PLAIN ARMATURE A"
arm0 = bpy.data.objects[ARMN]
ctx = bpy.context


def ensure_object_mode():
    if ctx.object is not None and ctx.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


def add_empty(name, loc):
    e = bpy.data.objects.new(name, None)
    ctx.scene.collection.objects.link(e)
    e.location = loc
    return e


# ---------------- scene set-up per case (before the add-on starts, like a file that already has these)
if case in ("ik_bone_keyed", "ik_bone_unkeyed"):
    ensure_object_mode()
    ctx.view_layer.objects.active = arm0
    arm0.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm0.data.edit_bones
    hand = eb["mixamorig:LeftHand"]
    c = eb.new("IK_ctrl_L")
    c.head = hand.head.copy(); c.tail = hand.head.copy(); c.tail.z += 0.1
    c.parent = None
    bpy.ops.object.mode_set(mode='POSE')
    pc = arm0.pose.bones["mixamorig:LeftForeArm"].constraints.new('IK')
    pc.target = arm0; pc.subtarget = "IK_ctrl_L"; pc.chain_count = 2
    if case == "ik_bone_keyed":
        pb = arm0.pose.bones["IK_ctrl_L"]
        for f, dz in ((1, 0.0), (13, 0.15), (25, 0.0), (37, 0.15)):
            pb.location = (0, 0, dz); pb.keyframe_insert("location", frame=f)
    bpy.ops.object.mode_set(mode='OBJECT')
if case == "ik_empty":
    hand = arm0.matrix_world @ arm0.pose.bones["mixamorig:RightHand"].head
    tgt = add_empty("IKT", hand)
    pc = arm0.pose.bones["mixamorig:RightForeArm"].constraints.new('IK')
    pc.target = tgt; pc.chain_count = 2
if case == "parent_empty":
    root = add_empty("ROOT", (0, 0, 0))
    arm0.parent = root
if case == "con_target":
    rot = add_empty("ROT", (0, 0, 0))
    ball = bpy.data.objects["Ball"]
    cc = ball.constraints.new('COPY_ROTATION'); cc.target = rot
if case in ("prop_keyed", "prop_unkeyed"):
    me = bpy.data.meshes.new("PropMesh")
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.15); bm.to_mesh(me); bm.free()
    prop = bpy.data.objects.new("Prop", me)
    ctx.scene.collection.objects.link(prop)
    prop.parent = arm0; prop.parent_type = 'BONE'; prop.parent_bone = "mixamorig:RightHand"
if case == "dep_blink":
    dt = arm0.pose.bones["mixamorig:Head"].constraints.new('DAMPED_TRACK')
    dt.target = bpy.data.objects["CamTarget"]               # an ANIMATED dependency
if case == "custom_prop":
    arm0["lift"] = 0.0
    fc = arm0.driver_add('pose.bones["mixamorig:Spine2"].location', 0)
    v = fc.driver.variables.new(); v.name = "lift"; v.targets[0].id = arm0; v.targets[0].data_path = '["lift"]'
    fc.driver.expression = "lift"
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
ctx.view_layer.update()

sc, arm, pg, sp = launch_like(kind)
pg.ghost_mode = gmode
if gmode == 'EVERY':
    pg.ghost_step = 2
win = make_win((0, 0, 1))
subject = ARMN

# ---------------- selection / mode per case
if case in ("con_target",):
    set_sel([bpy.data.objects["Ball"]], bpy.data.objects["Ball"], 'OBJECT'); subject = "Ball"
elif case in ("prop_keyed", "prop_unkeyed"):
    pg.ghost_target = 'SELECTED'
    prop = bpy.data.objects["Prop"]
    set_sel([arm, prop], arm, 'POSE'); subject = "Prop"
elif case in ("parent_empty", "ik_empty"):
    set_sel([arm], arm, 'POSE')
else:
    set_sel([arm], arm, 'POSE')
ctx.view_layer.update()
fill_all(); settle(win, 0.6)

# ---------------- truth: our own hidden scene with every object linked
TS = bpy.data.scenes.new("MVTRUTH")
for o in sc.objects:
    TS.collection.objects.link(o)
TS.frame_set(sc.frame_current)


def truth_dg(f):
    TS.frame_current = int(f)
    dg = TS.view_layers[0].depsgraph
    dg.update()
    return dg


def stale_err(name, frames):
    """max error of the drawn (valid) frames against the truth; None when no valid frame is drawn"""
    cache = RT.cache
    a = cache.arms.get(name)
    e, n = 0.0, 0
    for f in frames:
        if a is not None:
            for mn in cache.mesh_arms.get(name, []):
                mc = cache.meshes[mn]
                if not mc.valid.get(f, False) or f not in mc.pos:
                    continue
                eo = bpy.data.objects[mn].evaluated_get(truth_dg(f))
                co = np.empty(len(eo.data.vertices) * 3, np.float32); eo.data.vertices.foreach_get("co", co)
                Wm = np.array(eo.matrix_world, np.float32)
                e = max(e, float(np.abs(mc.pos[f] - (co.reshape(-1, 3) @ Wm[:3, :3].T + Wm[:3, 3])).max())); n += 1
        else:
            o = cache.objs.get(name)
            if o is None or not o.valid.get(f, False) or f not in o.mats:
                continue
            ob = bpy.data.objects[name]
            if ob.type == 'MESH' and D.obj_deforms(ob):
                mc = cache.meshes.get(name)
                if mc is None or not mc.valid.get(f, False):
                    continue
            eo = ob.evaluated_get(truth_dg(f))
            e = max(e, float(np.abs(np.array(eo.matrix_world, np.float32) - o.mats[f]).max())); n += 1
    return (e if n else None)


def classify():
    d = drawn(win)
    if subject not in d:
        return ".", None
    fr = d[subject][1]
    e = stale_err(subject, fr)
    if e is None:
        return "-", None
    return ("S" if e > 1e-4 else "Y"), e


def run(label, write, n=15, dt=0.03, end=None, expect_drawn=None):
    fill_all(); settle(win, 0.6)
    pre, _ = classify()
    tl, worst = [], 0.0
    for i in range(n):
        write(i)
        ctx.view_layer.update()
        win.pump(dt)
        c, e = classify()
        tl.append(c); worst = max(worst, e or 0.0)
    if end:
        end()
        ctx.view_layer.update()
    t0 = time.perf_counter()
    after, s_times = [], []
    while time.perf_counter() - t0 < 0.7:
        win.pump(0.015)
        c, e = classify()
        after.append(c)
        if c == "S":
            s_times.append(time.perf_counter() - t0); worst = max(worst, e or 0.0)
        if c == "Y" and not RT.cache.pending() and time.perf_counter() - t0 > 0.35:
            break
    stale_during = tl.count("S")
    stale_after = (round(s_times[-1], 3) if s_times else 0.0)
    ok = stale_during == 0 and not s_times
    if expect_drawn is not None:
        ok = ok and all(c in "Y" for c in tl) == expect_drawn if expect_drawn else ok
    rows("%s [%s]: before %s; during %s; after-end %s; stale steps during %d, stale shown until %.3f s after the end, worst error %.4f; ends %s"
         % (label, gmode, pre, "".join(tl), "".join(after), stale_during, stale_after, worst, after[-1] if after else None),
         ok, dict(during="".join(tl), after="".join(after), worst=worst))


hips = arm.pose.bones["mixamorig:Hips"]
H0 = hips.location.copy()
R0 = hips.rotation_quaternion.copy()
if case == "keyed_g":
    run("G on the KEYED hips location (no Auto Key)", lambda i: setattr(hips, "location", (H0.x + 0.01 * (i + 1), H0.y, H0.z)),
        end=lambda: sc.frame_set(sc.frame_current))
elif case == "unkeyed_scale":
    run("S on the UNKEYED hips scale", lambda i: setattr(hips, "scale", (1 + 0.01 * (i + 1),) * 3))
elif case == "partly_rot":
    import mathutils
    run("R on the hips (location keyed, rotation NOT)", lambda i: setattr(hips, "rotation_quaternion", mathutils.Quaternion((0, 0, 1), 0.02 * (i + 1))))
elif case == "autokey":
    sc.tool_settings.use_keyframe_insert_auto = True
    run("Auto Key: G on the keyed hips, the key inserted at release", lambda i: setattr(hips, "location", (H0.x + 0.01 * (i + 1), H0.y, H0.z)),
        end=lambda: hips.keyframe_insert("location", frame=sc.frame_current))
elif case == "autokey_ball":
    ball = bpy.data.objects["Ball"]
    set_sel([ball], ball, 'OBJECT'); subject = "Ball"; ctx.view_layer.update()
    B0 = ball.location.copy()
    sc.tool_settings.use_keyframe_insert_auto = True
    run("Auto Key, Ball: G on the keyed location, key at release", lambda i: setattr(ball, "location", (B0.x, B0.y, B0.z + 0.02 * (i + 1))),
        end=lambda: ball.keyframe_insert("location", frame=sc.frame_current))
elif case in ("ik_bone_keyed", "ik_bone_unkeyed"):
    pb = arm.pose.bones["IK_ctrl_L"]
    L0 = pb.location.copy()
    run("IK control bone (%s) moved" % ("keyed" if case.endswith("keyed") and "unkeyed" not in case else "unkeyed"),
        lambda i: setattr(pb, "location", (L0.x + 0.01 * (i + 1), L0.y, L0.z)), end=lambda: sc.frame_set(sc.frame_current))
elif case == "ik_empty":
    t = bpy.data.objects["IKT"]; T0 = t.location.copy()
    run("unkeyed Empty IK target moved", lambda i: setattr(t, "location", (T0.x + 0.02 * (i + 1), T0.y, T0.z)))
elif case == "parent_empty":
    r = bpy.data.objects["ROOT"]
    run("unkeyed parent Empty of the armature moved", lambda i: setattr(r, "location", (0.02 * (i + 1), 0, 0)))
elif case == "con_target":
    r = bpy.data.objects["ROT"]
    run("unkeyed Copy Rotation target of the Ball rotated", lambda i: setattr(r, "rotation_euler", (0.03 * (i + 1), 0, 0)))
elif case == "prop_keyed":
    print("NOTE prop subjects:", sorted(drawn(win)), RT.ghost_objs, flush=True)
    rh = arm.pose.bones["mixamorig:RightHand"]; Q0 = rh.rotation_quaternion.copy()
    import mathutils
    run("prop on the KEYED RightHand, hand rotated (no key)", lambda i: setattr(rh, "rotation_quaternion", Q0 @ mathutils.Quaternion((1, 0, 0), 0.03 * (i + 1))),
        end=lambda: sc.frame_set(sc.frame_current))
elif case == "prop_unkeyed":
    print("NOTE prop subjects:", sorted(drawn(win)), RT.ghost_objs, flush=True)
    run("prop on the RightHand, hips scaled (unkeyed)", lambda i: setattr(hips, "scale", (1 + 0.01 * (i + 1),) * 3))
elif case == "dep_blink":
    # seed the dependency signature with one same-frame update, change frame, then two bone clicks
    sel = lambda n: [setattr(p, "select", p.name == n) for p in arm.pose.bones]
    sel("mixamorig:Spine"); ctx.view_layer.update(); win.pump(0.4)
    fill_all(); settle(win, 0.6)
    sc.frame_set(sc.frame_current + 3); fill_all(); settle(win, 0.6)
    RT.moving.clear()
    seq = []
    for i, n in enumerate(("mixamorig:Neck", "mixamorig:Spine1", "mixamorig:Spine")):
        sel(n); ctx.view_layer.update()
        seq.append((n, sorted(RT.moving)))
        win.pump(0.01)
        c, e = classify()
        seq.append(c)
        win.pump(0.4)
    blink = any(isinstance(s, list) and s for s in seq[1::2])
    rows("bone clicks after a frame change, armature with an animated dependency (Damped Track to CamTarget): marked moving / drawn %s" % seq,
         not any(isinstance(x, tuple) and x[1] for x in seq), seq)
elif case == "custom_prop":
    run("unkeyed custom property 'lift' (drives Spine2 location) changed by hand", lambda i: arm.__setitem__("lift", 0.01 * (i + 1)))
    # and long after: is it ever corrected?
    fill_all(); settle(win, 1.0)
    c, e = classify()
    rows("custom property: 1 s later the drawn ghosts are %s (error %s)" % (c, e), c != "S", e)
elif case == "undo":
    try:
        bpy.ops.ed.undo_push(message="before")
        hips.scale = (1.2, 1.2, 1.2); ctx.view_layer.update(); bpy.ops.ed.undo_push(message="scale")
        fill_all(); settle(win, 0.6)
        r = bpy.ops.ed.undo()
        rows("undo in background: %s" % r, True)
    except Exception as ex:
        rows("undo in background not possible: %r" % ex, True)
rows.done("e_cases_%s_%s_%s_%s" % (kind, case, gmode, tag))
pg.enabled = False
MV.unregister()
