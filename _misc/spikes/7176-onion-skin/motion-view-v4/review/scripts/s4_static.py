"""C: which subjects count as animated (animated_hint) and static (is_static), and do they get onion skins and paths? One object per case,
selected + active in Object Mode, Show On: Active, Frames mode (every 4 frames, 2 each side) so a ghost differs from the body whenever the
subject moves. -- none <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

tag = args()[1]
rows = Rows("s4_static [%s]" % tag)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 48
MV.register()
pg = bpy.context.window_manager.motion_view
pg.use_blender_settings = False
pg.path_type = 'RANGE'
pg.frame_start, pg.frame_end, pg.frame_step = 1, 48, 1
pg.ghost_mode, pg.ghost_before, pg.ghost_after, pg.ghost_step, pg.ghost_style = 'EVERY', 2, 2, 4, 'SOLID'
pg.path_follow_selection = True
pg.path_objects = True
pg.path_camera = False
pg.ghost_follow_edit = False
RT.setup(R.CfgView(pg, RT), sc)
pg.ghost_on = True
pg.paths_on = True
win = make_win((0, 0, 0))
sc.frame_set(20)
for o in list(bpy.data.objects):
    if o.type == 'MESH':
        bpy.data.objects.remove(o)
HINT = getattr(P, "animated_hint", None)


def cube(name, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.5); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    ob.location = loc
    return ob


def key_x(ob, pts, path="location", idx=0):
    for f, v in pts:
        getattr(ob, path)[idx] = v
        ob.keyframe_insert(path, index=idx, frame=f)


def look(label, subj, expect_ghost, expect_path=None, keep=False):
    set_sel([subj], subj, 'OBJECT')
    bpy.context.view_layer.update()
    fill_all(); settle(win, 0.5); fill_all(); settle(win, 0.4)
    d = drawn(win)
    hint = HINT(subj) if HINT else None
    st = RT.is_static(subj.name) if hasattr(RT, "is_static") else None
    paths = sorted(s.label for s in RT.specs)
    # does the subject really move over the frames?
    cur = sc.frame_current
    ms = []
    for f in (4, 20, 36):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        eo = subj.evaluated_get(dg)
        co = None
        if eo.type == 'MESH':
            co = np.array([tuple(eo.matrix_world @ v.co) for v in eo.data.vertices[:8]])
        ms.append(co if co is not None else np.array(eo.matrix_world))
    sc.frame_set(cur)
    moves = max(float(np.abs(m - ms[0]).max()) for m in ms[1:]) > 1e-4
    ghost = subj.name in d or any(n in d for n in [subj.name] + [m.object.name for m in subj.modifiers if m.type == 'ARMATURE' and m.object])
    ok = ghost == expect_ghost and (expect_path is None or (any(subj.name in p for p in paths)) == expect_path)
    rows("%s: really moves %s, animated_hint %s, is_static %s, onion skin %s, paths %s, ghost_objs %s ghost_arms %s"
         % (label, moves, hint, st, ghost, paths, getattr(RT, "ghost_objs", None), getattr(RT, "ghost_arms", None)), ok, dict(moves=moves, hint=hint, static=st, ghost=ghost))
    if not keep:
        subj.hide_set(True)
    return ghost


# a. plain static cube
a = cube("Static")
look("a. a cube with no animation", a, False, False)
# b. child of an animated parent
par = bpy.data.objects.new("Parent", None); sc.collection.objects.link(par); key_x(par, ((1, 0.0), (48, 3.0)))
b = cube("Child"); b.parent = par
look("b. a child with no keys of an animated parent", b, True, True)
# c. Child Of / Copy Transforms / Follow Path to an animated target
tgt = bpy.data.objects.new("Target", None); sc.collection.objects.link(tgt); key_x(tgt, ((1, 0.0), (48, 3.0)))
c1 = cube("ChildOf"); con = c1.constraints.new('CHILD_OF'); con.target = tgt
look("c1. Child Of an animated empty", c1, True, True)
c2 = cube("CopyTr"); con = c2.constraints.new('COPY_TRANSFORMS'); con.target = tgt
look("c2. Copy Transforms of an animated empty", c2, True, True)
cu = bpy.data.curves.new("crv", 'CURVE'); cu.dimensions = '3D'; spl = cu.splines.new('POLY'); spl.points.add(1)
spl.points[0].co = (0, 0, 0, 1); spl.points[1].co = (4, 0, 0, 1)
cob = bpy.data.objects.new("Crv", cu); sc.collection.objects.link(cob)
cu.use_path = True; cu.path_duration = 48
cu.eval_time = 0; cu.keyframe_insert("eval_time", frame=1); cu.eval_time = 48; cu.keyframe_insert("eval_time", frame=48)
c3 = cube("FollowPath"); con = c3.constraints.new('FOLLOW_PATH'); con.target = cob
look("c3. Follow Path on a curve whose eval_time is keyed (animation on the CURVE data)", c3, True, True)
# a static constraint (false positive)
c4 = cube("LimitLoc"); con = c4.constraints.new('LIMIT_LOCATION'); con.use_max_x = True; con.max_x = 5
look("c4. a static Limit Location constraint (animated_hint false positive)", c4, False, False)
# d. driver from an animated empty
d1 = cube("Driven"); fc = d1.driver_add("location", 0); dv = fc.driver.variables.new(); dv.type = 'TRANSFORMS'
dv.targets[0].id = tgt; dv.targets[0].transform_type = 'LOC_X'; fc.driver.expression = dv.name
look("d. location driven by an animated empty", d1, True, True)
# e. NLA strip only
e = cube("NLAOnly"); key_x(e, ((1, 0.0), (48, 3.0)))
act = e.animation_data.action
tr = e.animation_data.nla_tracks.new(); tr.strips.new("s", 1, act); e.animation_data.action = None
look("e. NLA strip only, no active action", e, True, True)
# f. shape key animation only
f_ = cube("ShapeKeys"); f_.shape_key_add(name="Basis"); k = f_.shape_key_add(name="Up")
for v in k.data:
    v.co.z += 1.0
k.value = 0.0; k.keyframe_insert("value", frame=1); k.value = 1.0; k.keyframe_insert("value", frame=48)
look("f. animated shape key only (the mesh changes, the object does not move)", f_, True)
# g. modifier animation only
g = cube("ModAnim"); m = g.modifiers.new("bend", 'SIMPLE_DEFORM'); m.deform_method = 'BEND'
m.angle = 0.0; m.keyframe_insert("angle", frame=1); m.angle = 1.5; m.keyframe_insert("angle", frame=48)
look("g. a keyed Simple Deform angle only", g, True)
# h. driven shape key (no action on the shape keys)
h_ = cube("DrivenSK"); h_.shape_key_add(name="Basis"); k = h_.shape_key_add(name="Up")
for v in k.data:
    v.co.z += 1.0
fc = k.driver_add("value"); dv = fc.driver.variables.new(); dv.type = 'TRANSFORMS'; dv.targets[0].id = tgt; dv.targets[0].transform_type = 'LOC_X'
fc.driver.expression = dv.name + " / 3"
look("h. a shape key driven by an animated empty", h_, True)
# i. Geometry Nodes with Scene Time, no keys
i_ = cube("GNTime"); ng = bpy.data.node_groups.new("gn_time", 'GeometryNodeTree')
ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
gi, go = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
spn = ng.nodes.new("GeometryNodeSetPosition"); st_ = ng.nodes.new("GeometryNodeInputSceneTime"); cx = ng.nodes.new("ShaderNodeCombineXYZ")
ng.links.new(gi.outputs[0], spn.inputs["Geometry"]); ng.links.new(st_.outputs["Seconds"], cx.inputs["X"]); ng.links.new(cx.outputs[0], spn.inputs["Offset"])
ng.links.new(spn.outputs[0], go.inputs[0])
gm = i_.modifiers.new("gn", 'NODES'); gm.node_group = ng
look("i. Geometry Nodes moved by Scene Time, no keys", i_, True)
# j. action assigned but its slot not assigned
j = cube("NoSlot"); key_x(j, ((1, 0.0), (48, 3.0)))
try:
    j.animation_data.action_slot = None
    slot_note = "slot cleared"
except Exception as ex:
    slot_note = "could not clear the slot: %r" % ex
look("j. action assigned, slot not assigned (%s; it does not move)" % slot_note, j, False, False)
# k. object animated only outside the cache window (Around the Playhead), and a hold around the playhead
pg.range_mode = 'AROUND'; pg.around = 4
k_ = cube("Hold"); key_x(k_, ((1, 0.0), (10, 2.0), (40, 2.0), (48, 4.0)))
for fc in k_.animation_data.action.fcurves if hasattr(k_.animation_data.action, "fcurves") else []:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
pg.paths_on = False
sc.frame_set(25)
g1 = look("k1. in a hold (frames 10-40), Around the Playhead +-4, Frames mode", k_, False, keep=True)
sc.frame_set(8)
RT.targets_flag = True
g2 = look("k2. scrubbed to frame 8 (moving): ghosts again (memo invalidated by the window)", k_, True, keep=True)
sc.frame_set(25)
key_x(k_, ((30, 3.0),))
bpy.context.view_layer.update()
RT.dirty_flag = True; RT.last_update = 0.0
g3 = look("k3. back in the hold, then a key at 30 makes it move inside the window: ghosts (memo invalidated by the edit)", k_, True)
pg.range_mode = 'SCENE'; pg.paths_on = True
# l. armature: object-level animation only (bones static), skinned mesh
arm_d = bpy.data.armatures.new("AD"); arm = bpy.data.objects.new("ObjAnimArm", arm_d); sc.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm; arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); eb = arm_d.edit_bones.new("b"); eb.head = (0, 0, 0); eb.tail = (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
skin = cube("Skin"); mod = skin.modifiers.new("arm", 'ARMATURE'); mod.object = arm
vg = skin.vertex_groups.new(name="b"); vg.add(list(range(len(skin.data.vertices))), 1.0, 'REPLACE')
key_x(arm, ((1, 0.0), (48, 3.0)))
look("l. armature with object-level keys only, bones unkeyed", arm, True)
# m. armature whose ROOT bone is static, a child bone animated
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT'); eb2 = arm_d.edit_bones.new("c"); eb2.head = (0, 0, 1); eb2.tail = (0, 0, 2); eb2.parent = arm_d.edit_bones["b"]; bpy.ops.object.mode_set(mode='OBJECT')
arm.animation_data_clear()
pbc = arm.pose.bones["c"]
for f, ang in ((1, 0.0), (48, 1.2)):
    pbc.rotation_mode = 'XYZ'; pbc.rotation_euler = (ang, 0, 0); pbc.keyframe_insert("rotation_euler", frame=f)
vg2 = skin.vertex_groups.new(name="c"); vg2.add(list(range(len(skin.data.vertices))), 1.0, 'REPLACE'); skin.vertex_groups.remove(vg)
look("m. armature: root bone static, child bone keyed", arm, True)
# n. camera with keys, Camera path on
pg.path_camera = True
cam = bpy.data.objects.get("Camera")
key_x(cam, ((1, 0.0), (48, 3.0)))
set_sel([], None, 'OBJECT'); fill_all(); settle(win, 0.4)
rows("n. keyed scene camera with 'Camera' on, nothing selected: paths %s" % sorted(s.label for s in RT.specs), any("Camera" in s.label for s in RT.specs))
cam.animation_data_clear()
RT.targets_flag = True; fill_all(); settle(win, 0.4)
rows("n2. the same camera without keys: paths %s (a static camera gets none)" % sorted(s.label for s in RT.specs), not any("Camera" in s.label for s in RT.specs))
rows.done("s4_static_%s" % tag)
pg.enabled = False
MV.unregister()
