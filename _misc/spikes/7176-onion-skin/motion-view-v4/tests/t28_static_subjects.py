"""T28: a subject with no animation gets no onion skin / path, and a transform never leaves a stale ghost (cube, partly animated cube, unkeyed bone). -- <cube|biped>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
from motion_view import mv_draw as D
kind = args()[0]
chk = Check("T28 static subjects and stale ghosts: " + kind)
drawn = []
real = D.GhostLayer._draw_set
D.GhostLayer._draw_set = lambda self, rt, scene, cfg, name, a_, fr, w: (drawn.append((name, round(w, 2), sorted(x[0] for x in fr))), None)[1]
def look(wait=0.0):
    RT.refmemo.clear(); RT.refresh_targets(bpy.context); settle(); time.sleep(wait); RT.fades.active()
    drawn.clear()
    off = gfx.Offscreen(64, 64); v = gfx.look_at((6, -6, 4), (0, 0, 1)); p = gfx.persp(0.9, 1.0)
    with off.frame(v, p):
        RT.drawer.ghosts.draw(RT, bpy.context.scene, RT.cfg, 64, 64)
    return sorted({d[0] for d in drawn if d[1] > 0.01})
if kind == "cube":
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    bpy.ops.mesh.primitive_cube_add(); cube = bpy.context.object; cube.name = "Cube"
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, 30
    sc, pg = boot_free(cube)
    pg.ghost_on = True; pg.ghost_mode = 'EVERY'; pg.ghost_step = 5; pg.ghost_before = pg.ghost_after = 2
    sc.frame_set(15)
    names = look(0.4)
    chk("an unanimated cube, selected, Onion Skin on: no ghost drawn (%s)" % names, names == [], names)
    chk("... zero ghost objects, zero wanted mesh frames, no path, nothing tracked for it", RT.ghost_objs == [] and RT.cache.want_mesh == set() and RT.specs == [] and "Cube" not in RT.cache.objs, (RT.ghost_objs, RT.cache.want_mesh, RT.specs))
    cube.location = (2.0, 0, 0)
    names = look(0.4)
    chk("move it (G): still no ghost and no path", names == [] and RT.specs == [], names)
    # partly animated: location keyed, scale not
    for f, x in ((1, 0.0), (15, 2.0), (30, -1.0)):
        cube.location = (x, 0, 0); cube.keyframe_insert("location", frame=f)
    sc.frame_set(15)
    names = look(0.4)
    chk("after keying the location the cube gets onion skins and a path (%s)" % names, names == ["Cube"] and [s.label for s in RT.specs] == ["Cube"], (names, RT.specs))
    o = RT.cache.objs["Cube"]
    e0 = max(float(np.abs(o.mats[f] - direct_obj(sc, cube, f)).max()) for f in (5, 10, 20, 25)); sc.frame_set(15)
    chk("ghost matrices equal direct evaluation before the edit (%.2g)" % e0, e0 < 1e-5, e0)
    # change an UNKEYED channel (scale) while updates are still arriving: nothing stale is drawn
    cube.scale = (2.0, 2.0, 2.0)
    RT.dirty_flag = True; RT.last_update = time.time(); RT.moving["Cube"] = time.time()
    drawn.clear()
    off = gfx.Offscreen(64, 64); v = gfx.look_at((6, -6, 4), (0, 0, 1)); p = gfx.persp(0.9, 1.0)
    with off.frame(v, p): RT.drawer.ghosts.draw(RT, sc, RT.cfg, 64, 64)
    chk("during the modal (updates arriving): the cube's ghosts are NOT drawn (no stale ghost at the old scale)", [d for d in drawn if d[0] == "Cube"] == [], drawn)
    RT.cache.scan_changes(); RT.dirty_flag = False
    names = look(0.4)
    o = RT.cache.objs["Cube"]
    e1 = max(float(np.abs(o.mats[f] - direct_obj(sc, cube, f)).max()) for f in (5, 10, 20, 25)); sc.frame_set(15)
    chk("after the transform ends the ghost matrices carry the new unkeyed scale: equal to direct evaluation (%.2g), drawn again (%s)" % (e1, names), e1 < 1e-5 and names == ["Cube"] and abs(o.mats[5][0, 0]) > 1.5, (e1, names, float(o.mats[5][0, 0])))
    RT.cache.finish(); pg.enabled = False; MV.unregister()
else:
    sc, arm, pg, RT, a = boot("biped", [])
    pg.ghost_on = True; pg.ghost_mode = 'KEYS'; pg.ghost_before = pg.ghost_after = 2
    sc.frame_set(25)
    bpy.ops.object.mode_set(mode='POSE')
    free = [pb.name for pb in arm.pose.bones if not any(C.bone_of_path(fc.data_path) == pb.name for fc in C.iter_fcurves(arm)) and not pb.bone.use_connect and pb.parent is not None]
    bn = free[0]
    pbn = arm.pose.bones[bn]
    names = look(0.4)
    chk("walk, armature active in Pose Mode: the character's ghosts (%s)" % names, names == [arm.name], names)
    mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers))
    fr = D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [], RT)
    mc = RT.cache.meshes[mesh.name]
    f0 = fr[0][0]
    d_before = float(np.abs(mc.pos[f0] - direct_mesh(sc, mesh, f0)).max()); sc.frame_set(25)
    chk("before the edit the cached ghost mesh equals direct evaluation (%.2g)" % d_before, d_before < 1e-4, d_before)
    pbn.rotation_mode = 'XYZ'; pbn.rotation_euler = (0.9, 0.3, 0.0)                 # an unkeyed bone rotated in Pose Mode (R)
    RT.dirty_flag = True; RT.last_update = time.time(); RT.moving[arm.name] = time.time()
    drawn.clear()
    off = gfx.Offscreen(64, 64); v = gfx.look_at((6, -6, 4), (0, 0, 1)); p = gfx.persp(0.9, 1.0)
    with off.frame(v, p): RT.drawer.ghosts.draw(RT, sc, RT.cfg, 64, 64)
    chk("during the modal: the character's ghosts are hidden, not drawn at the pre-rotation pose", [d for d in drawn if d[0] == arm.name] == [], drawn)
    RT.cache.scan_changes(); RT.dirty_flag = False
    names = look(0.4)
    mc = RT.cache.meshes[mesh.name]
    d_after = max(float(np.abs(mc.pos[x[0]] - direct_mesh(sc, mesh, x[0])).max()) for x in fr if mc.valid.get(x[0])); sc.frame_set(25)
    moved = float(np.abs(direct_mesh(sc, mesh, f0) - np.array(mc.pos[f0]) * 0 - 0).max()) if False else 0
    chk("after the rotation ends every ghost frame equals direct evaluation of the NEW pose (%.2g), and the character is drawn again (%s)" % (d_after, names), d_after < 1e-4 and names == [arm.name], (d_after, names))
    pbn.rotation_euler = (0, 0, 0)
    # a rig with no animation at all
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.armature_add(location=(3, 0, 0)); flat = bpy.context.object; flat.name = "FlatRig"
    bpy.context.view_layer.objects.active = flat; bpy.ops.object.mode_set(mode='POSE'); flat.pose.bones[0].select = True
    names = look(0.4)
    chk("an armature with no animation active (Pose Mode): no ghosts, no path for its bone (%s %s)" % (names, [s.label for s in RT.specs]), names == [] and [s for s in RT.specs if s.owner == "FlatRig"] == [], (names, RT.specs))
    flat.pose.bones[0].rotation_mode = 'XYZ'; flat.pose.bones[0].rotation_euler = (0.5, 0, 0)
    names = look(0.4)
    chk("rotate its bone: still no ghost and no path", names == [] and [s for s in RT.specs if s.owner == "FlatRig"] == [], names)
    RT.cache.finish(); pg.enabled = False; MV.unregister()
D.GhostLayer._draw_set = real
chk.done("t28_checks_" + kind)
