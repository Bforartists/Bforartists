"""Builds the three Motion View try-out scenes. Run once per scene, in background mode, from the scene's own source file:
  bforartists -b --factory-startup <source.blend> --python make_scenes.py -- <biped|tentacle|rigify> <output.blend>
The source files are never saved over: the result is written to <output.blend>."""
import sys, math, shutil
import bpy
from mathutils import Matrix, Vector, Euler

A = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT = A[0], A[1]
sc = bpy.context.scene


def deg(x):
    return math.radians(x)


def key_quat(pb, frame):
    pb.keyframe_insert("rotation_quaternion", frame=frame, group=pb.name)


def key_loc(pb, frame):
    pb.keyframe_insert("location", frame=frame, group=pb.name)


def local_rot(ob, bone_name, R_total, R_parent):
    """quaternion for a bone so its cumulative world rotation is R_total (3x3) when its parent has R_parent: q = rest^-1 Rp^-1 R rest"""
    rest = ob.data.bones[bone_name].matrix_local.to_3x3()
    return (rest.inverted() @ R_parent.inverted() @ R_total @ rest).to_quaternion()


def Rx(a): return Matrix.Rotation(a, 3, 'X')
def Ry(a): return Matrix.Rotation(a, 3, 'Y')
def Rz(a): return Matrix.Rotation(a, 3, 'Z')


def build_biped():
    ob = bpy.data.objects["PLAIN ARMATURE A"]
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.ops.object.mode_set(mode='POSE')
    pre = "mixamorig:"
    P = lambda n: ob.pose.bones[pre + n]
    I = Matrix.Identity(3)
    sc.frame_start, sc.frame_end, sc.render.fps = 1, 48, 24
    for pb in ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    travel = 1.4
    for f in range(1, 50, 6):                         # a key every 6 frames, 8 per cycle, frame 49 closes the loop
        t = (f - 1) / 48.0
        ph = 2 * math.pi * t
        s, c = math.sin(ph), math.cos(ph)
        thl, thr = deg(25) * s, -deg(25) * s          # leg swing (positive = backwards: character faces -Y)
        kl = deg(40) * max(0.0, -c)                   # knee bends on the swing
        kr = deg(40) * max(0.0, c)
        tha_l, tha_r = -deg(20) * s, deg(20) * s      # arm swing opposes the same side leg
        el = deg(25)
        hang = deg(70)
        # hips: bob and travel, in armature space then to the bone's local axes
        hb = ob.data.bones[pre + "Hips"]
        d = Vector((0.0, -travel * t, -0.025 * (0.5 - 0.5 * math.cos(2 * ph)) + 0.0))
        P("Hips").location = hb.matrix_local.to_3x3().inverted() @ d
        key_loc(P("Hips"), f)
        # legs
        for side, th, k in (("Left", thl, kl), ("Right", thr, kr)):
            R_up = Rx(th)
            P(side + "UpLeg").rotation_quaternion = local_rot(ob, pre + side + "UpLeg", R_up, I); key_quat(P(side + "UpLeg"), f)
            R_leg = Rx(th + k)
            P(side + "Leg").rotation_quaternion = local_rot(ob, pre + side + "Leg", R_leg, R_up); key_quat(P(side + "Leg"), f)
            R_foot = I
            P(side + "Foot").rotation_quaternion = local_rot(ob, pre + side + "Foot", R_foot, R_leg); key_quat(P(side + "Foot"), f)
        # arms: hang down (rotate about Y: +X goes to -Z for the left arm), then swing about X
        for side, th, sgn in (("Left", tha_l, 1.0), ("Right", tha_r, -1.0)):
            R_arm = Rx(th) @ Ry(sgn * hang)
            P(side + "Arm").rotation_quaternion = local_rot(ob, pre + side + "Arm", R_arm, I); key_quat(P(side + "Arm"), f)
            R_fore = Rx(th - el) @ Ry(sgn * hang)
            P(side + "ForeArm").rotation_quaternion = local_rot(ob, pre + side + "ForeArm", R_fore, R_arm); key_quat(P(side + "ForeArm"), f)
            R_hand = R_fore
            P(side + "Hand").rotation_quaternion = local_rot(ob, pre + side + "Hand", R_hand, R_fore); key_quat(P(side + "Hand"), f)
        # slight torso counter twist
        R_sp = Rz(deg(4) * s)
        P("Spine1").rotation_quaternion = local_rot(ob, pre + "Spine1", R_sp, I); key_quat(P("Spine1"), f)
    bpy.ops.object.mode_set(mode='OBJECT')
    # bouncing ball beside the character, travelling with it
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(1.0, 0.0, 0.12), segments=24, ring_count=12)
    ball = bpy.context.active_object
    ball.name = "Ball"
    bpy.ops.object.shade_smooth()
    g, per, fps = 9.8, 12, 24
    for f in range(1, 50, 2):
        t = (f - 1) / 48.0
        u = ((f - 1) % per) / per                     # 0..1 within a bounce
        h = 4 * 0.31 * u * (1 - u)                    # parabola, apex 0.31 m
        ball.location = (1.0, -travel * t, 0.12 + h)
        ball.keyframe_insert("location", frame=f)
    # camera that follows from the side, looks at the ball
    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    for f in (1, 25, 49):
        t = (f - 1) / 48.0
        cam.location = (4.6 - 0.8 * t, -travel * t - 0.4 - 0.8 * t, 1.5)
        cam.keyframe_insert("location", frame=f)
    tgt = bpy.data.objects.new("CamTarget", None)          # the camera looks at the waist of the walking character
    tgt.empty_display_type = 'PLAIN_AXES'
    tgt.empty_display_size = 0.1
    sc.collection.objects.link(tgt)
    for f in (1, 49):
        tgt.location = (0.0, -travel * (f - 1) / 48.0, 0.95)
        tgt.keyframe_insert("location", frame=f)
    for fc in tgt.animation_data.action.layers[0].strips[0].channelbag(tgt.animation_data.action_slot).fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    con = cam.constraints.new('TRACK_TO')
    con.target = tgt
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    cam.data.lens = 40
    sc.frame_set(1)
    # start state: object mode, armature active, bones the animator will look at selected
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.ops.object.mode_set(mode='POSE')
    for pb in ob.pose.bones:
        pb.select = False
    bpy.ops.object.mode_set(mode='OBJECT')


def build_rigify():
    ob = bpy.data.objects["RIG BIPED Light"]
    sc.frame_start, sc.frame_end, sc.render.fps = 1, 48, 24
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.ops.object.mode_set(mode='POSE')

    def put(pb, d, group=None):
        """move a control by d (armature space) from its rest place: let Blender work out the local location (parents may be rotated)"""
        pb.location = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()
        pb.matrix = Matrix.Translation(Vector(d)) @ pb.bone.matrix_local
        bpy.context.view_layer.update()

    for f in range(1, 50, 6):
        t = (f - 1) / 48.0
        ph = 2 * math.pi * t
        s, c = math.sin(ph), math.cos(ph)
        for side, sg in (("L", 1.0), ("R", -1.0)):
            pb = ob.pose.bones["hand_ik." + side]
            # hands swing forward / back (the rig faces +Y... y is the front axis of this rig) and rise a little at the ends of the swing
            put(pb, (0.0, 0.28 * s * -sg, -0.25 + 0.05 * abs(c)))
            pb.keyframe_insert("location", frame=f, group=pb.name)
        tb = ob.pose.bones["torso"]
        put(tb, (0.0, 0.0, -0.025 * (0.5 - 0.5 * math.cos(2 * ph))))
        tb.keyframe_insert("location", frame=f, group=tb.name)
        for side, sg in (("L", 1.0), ("R", -1.0)):
            ft = ob.pose.bones["foot_ik." + side]
            put(ft, (0.0, 0.18 * s * sg, max(0.0, 0.08 * -c * sg)))
            ft.keyframe_insert("location", frame=f, group=ft.name)
    bpy.ops.object.mode_set(mode='OBJECT')
    # a camera, like the other scenes
    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    base = ob.matrix_world.translation
    for f, off in ((1, (3.2, -3.6)), (49, (4.4, -3.0))):
        cam.location = (base.x + off[0], base.y + off[1], 1.5)
        cam.keyframe_insert("location", frame=f)
    tgt = bpy.data.objects.new("CamTarget", None)
    tgt.empty_display_type = 'PLAIN_AXES'
    tgt.empty_display_size = 0.1
    sc.collection.objects.link(tgt)
    tgt.location = (base.x, base.y, 1.0)
    con = cam.constraints.new('TRACK_TO')
    con.target = tgt
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    sc.frame_set(1)


if KIND == "biped":
    build_biped()
elif KIND == "rigify":
    build_rigify()
elif KIND == "tentacle":
    pass
bpy.ops.wm.save_as_mainfile(filepath=OUT, copy=False)
print("SCENE SAVED", KIND, OUT)
