"""Object onion skins (v3) on the walk scene: (a) a selected animated mesh with a time-varying modifier (a Simple Deform, a Geometry
Nodes modifier): does its MOTION PATH survive switching Onion Skin on? (b) which mesh frames are filled for whom (character meshes and
object meshes share one want_mesh set), (c) a non-animated child of an animated parent, (d) the Ball path in Pose Mode with a pin.
-- walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *

kind, tag = args()[0], args()[1]
rows = Rows("p_objects %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like("walk")
fill_all()
bpy.ops.object.mode_set(mode='OBJECT')
# a deforming animated object, keys on frames the character has no key on
bpy.ops.mesh.primitive_cube_add(size=0.4, location=(1.5, 0, 0.5))
dfm = bpy.context.object
dfm.name = "Deformer"
m = dfm.modifiers.new("bend", 'SIMPLE_DEFORM')
m.deform_method = 'BEND'
for f, x, ang in ((4, 1.5, 0.0), (16, 1.5, 0.8), (28, 2.2, 0.0), (40, 1.5, 0.8)):
    dfm.location.x = x
    dfm.keyframe_insert("location", frame=f)
    m.angle = ang
    m.keyframe_insert("angle", frame=f)
for o in bpy.context.view_layer.objects:
    o.select_set(o == dfm)
bpy.context.view_layer.objects.active = dfm
pg.ghost_on = False
RT.targets_flag = True
fill_all()
lab = lambda: sorted(s.label for s in RT.specs)
rows("Onion Skin off: the selected deforming cube has its path %s" % lab(), "Deformer" in lab())
pg.ghost_on = True
RT.targets_flag = True
fill_all()
rows("Onion Skin on: the selected deforming cube still has its path %s (ghost objects %s)" % (lab(), RT.ghost_objs), "Deformer" in lab())
# the same with a Geometry Nodes modifier that changes nothing over time (an empty node group: input -> output)
dfm.modifiers.remove(m)
ng = bpy.data.node_groups.new("passthrough", 'GeometryNodeTree')
ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
gi, go = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
ng.links.new(gi.outputs[0], go.inputs[0])
gm = dfm.modifiers.new("gn", 'NODES'); gm.node_group = ng
RT.targets_flag = True
fill_all()
rows("a static Geometry Nodes modifier: path %s, treated as deforming: %s" % (lab(), D.obj_deforms(dfm)), "Deformer" in lab())
dfm.modifiers.remove(gm)
m = dfm.modifiers.new("bend", 'SIMPLE_DEFORM'); m.deform_method = 'BEND'
for f, ang in ((4, 0.0), (16, 0.8), (28, 0.0), (40, 0.8)):
    m.angle = ang; m.keyframe_insert("angle", frame=f)
# (b) who is filled at which frames: pin the character's hips path too so both onion sets are wanted
RT.pins = [(arm.name, "mixamorig:Hips", None)]
RT.targets_flag = True
fill_all()
want = sorted(RT.cache.want_mesh)
obj_frames = sorted(int(x[0]) for x in D.ghost_frames(RT.cfg, RT.cache, sc, "Deformer", [], RT))
char_frames = sorted(int(x[0]) for x in D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [], RT)) if arm.name in RT.cache.arms else []
per = {n: sorted(f for f, v in mc.valid.items() if v) for n, mc in RT.cache.meshes.items()}
char_meshes = RT.cache.mesh_arms.get(arm.name, [])
waste_char = sorted(set(f for n in char_meshes for f in per.get(n, [])) - set(char_frames) - set(RT.edit_ghost_frames))
waste_obj = sorted(set(per.get("Deformer", [])) - set(obj_frames))
nb = {n: sum(p.nbytes for p in mc.pos.values()) for n, mc in RT.cache.meshes.items()}
rows("mesh frames: character ghosts want %s, Deformer ghosts want %s; character meshes filled at %d frames nobody of theirs asked for %s, Deformer at %d %s (bytes %s)"
     % (char_frames, obj_frames, len(waste_char), waste_char, len(waste_obj), waste_obj, nb), not waste_char and not waste_obj)
# (c) a non-animated child of an animated parent (moves with the Ball): path yes; onion skin?
ball = bpy.data.objects["Ball"]
bpy.ops.mesh.primitive_cube_add(size=0.1, location=(1.0, 0, 0.5))
child = bpy.context.object; child.name = "Child"
child.parent = ball
for o in bpy.context.view_layer.objects:
    o.select_set(o == child)
bpy.context.view_layer.objects.active = child
RT.pins = []
RT.targets_flag = True
fill_all()
fr = D.ghost_frames(RT.cfg, RT.cache, sc, "Child", [], RT)
rows("a non-animated child of the bouncing Ball: path %s, onion ghost frames %s (it moves, but it has no keys of its own)" % (lab(), [x[0] for x in fr]), True)
# (d) the pinned Ball path in Pose Mode is display only: do the menu / sidebar operators act on it?
for o in bpy.context.view_layer.objects:
    o.select_set(o == ball)
bpy.context.view_layer.objects.active = ball
RT.targets_flag = True
fill_all()
bpy.ops.motion_view.pin_bones()
spb = next(s for s in RT.specs if s.owner == "Ball")
ks = sorted(set(int(round(k)) for k in C.key_frames_of_object(RT.cache.objs["Ball"])))
E.set_selection(RT, {spb.key: {ks[3]}})
for o in bpy.context.view_layer.objects:
    o.select_set(o == arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='POSE')
for pb in arm.pose.bones:
    pb.select = False
RT.targets_flag = True
fill_all()
spb = next(s for s in RT.specs if s.owner == "Ball")
n0 = len(list(C.iter_fcurves(ball))[0].keyframe_points)
can = bpy.ops.motion_view.delete_key.poll()
if can:
    bpy.ops.motion_view.delete_key()
n1 = len(list(C.iter_fcurves(ball))[0].keyframe_points)
rows("Pose Mode, the pinned Ball is display only (editable: %s); Delete Key enabled: %s; Ball keys %d -> %d" % (E.path_editable(RT, spb), can, n0, n1), n1 == n0)
RT.sel = {}
ok = bpy.ops.motion_view.insert_key.poll()
if ok:
    bpy.ops.motion_view.insert_key()
n2 = len(list(C.iter_fcurves(ball))[0].keyframe_points)
rows("Pose Mode, nothing selected, only the pinned Ball shown: Insert Key Here enabled: %s; Ball keys %d -> %d" % (ok, n1, n2), n2 == n1)
rows.done("p_objects_%s_%s" % (kind, tag))
RT.cache.finish(); pg.enabled = False; MV.unregister()
