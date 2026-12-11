"""a scene the builder never used: IK chain with pole, Copy Rotation, Copy Location with keyed influence, drivers (transform channel and
single property and custom property), a Cycles f-curve modifier, an NLA strip under the active action, a scaled/rotated armature parented
to an animated empty, a second armature driving a bone, a prop parented to a bone, an object with Child Of to an animated empty, a camera."""
import math
import bpy
from mathutils import Vector
from rcommon import clear_scene, key_set, skinned_grid, find_fc

BONES = [  # name, head, tail, parent, connected
    ("root", (0, 0, 0), (0, 0, 0.5), None, False),
    ("upper", (0, 0, 1), (0, 0.05, 2), "root", False),
    ("lower", (0, 0.05, 2), (0, 0, 3), "upper", True),
    ("hand", (0, 0, 3), (0, 0, 3.4), "lower", True),
    ("ik_tgt", (0.6, 0, 2.6), (0.6, 0, 3.0), "root", False),
    ("pole", (0, -2, 2), (0, -2, 2.3), "root", False),
    ("src", (2, 0, 0), (2, 0, 0.5), "root", False),
    ("drv", (2.5, 0, 0), (2.5, 0, 0.5), "root", False),
    ("src2", (3, 0, 0), (3, 0, 0.5), "root", False),
    ("drv2", (3.5, 0, 0), (3.5, 0, 0.5), "root", False),
    ("cr_src", (4, 0, 0), (4, 0, 0.5), "root", False),
    ("cr_dst", (4.5, 0, 0), (4.5, 0, 0.5), "root", False),
    ("inf", (5, 0, 1), (5, 0, 1.5), "root", False),
    ("xarm", (6, 0, 0), (6, 0, 0.5), "root", False),
    ("cprop", (7, 0, 0), (7, 0, 0.5), "root", False),
    ("cyc", (8, 0, 0), (8, 0, 0.5), "root", False),
    ("nlab", (9, 0, 0), (9, 0, 0.5), "root", False),
    ("locked", (10, 0, 0), (10, 0, 0.5), "root", False),
]


def make_armature(name, bones):
    arm_data = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for n, h, t, p, c in bones:
        eb = arm_data.edit_bones.new(n)
        eb.head, eb.tail = h, t
    for n, h, t, p, c in bones:
        if p:
            eb = arm_data.edit_bones[n]
            eb.parent = arm_data.edit_bones[p]
            eb.use_connect = c
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def build(frames=(1, 40)):
    clear_scene()
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = frames
    sc.render.fps = 24
    # parent empty, animated
    mover = bpy.data.objects.new("Mover", None)
    sc.collection.objects.link(mover)
    key_set(mover, "location", 1, (0, 0, 0))
    key_set(mover, "location", 40, (2, 1, 0))
    # second armature
    B = make_armature("ArmB", [("b1", (0, 3, 0), (0, 3, 1), None, False)])
    B.pose.bones["b1"].rotation_mode = 'XYZ'
    key_set(B.pose.bones["b1"], "rotation_euler", 1, (0, 0, 0))
    key_set(B.pose.bones["b1"], "rotation_euler", 40, (0, 0, 1.2))
    # main armature
    A = make_armature("ArmA", BONES)
    A.parent = mover
    A.scale = (1.5, 1.5, 1.5)
    A.rotation_euler = (0, 0, math.radians(30))
    A["ctl"] = 0.3
    pb = A.pose.bones
    for p in pb:
        p.rotation_mode = 'XYZ'
    pb["hand"].rotation_mode = 'QUATERNION'
    # NLA strip (lower track) for nlab: build its action first, push it into a strip
    key_set(pb["nlab"], "location", 1, (0, 0, 0))
    key_set(pb["nlab"], "location", 20, (0, 0, 1))
    key_set(pb["nlab"], "location", 40, (0, 0, 0))
    act_nla = A.animation_data.action
    act_nla.name = "NLA_action"
    slot = A.animation_data.action_slot
    tr = A.animation_data.nla_tracks.new()
    st = tr.strips.new("nla_strip", 1, act_nla)
    try:
        if st.action_slot is None:
            st.action_slot = slot
    except Exception:
        pass
    A.animation_data.action = None
    pb["nlab"].location = (0, 0, 0)
    # active action keys
    key_set(pb["root"], "location", 1, (0, 0, 0))
    key_set(pb["root"], "location", 20, (0.3, 0, 0))
    key_set(pb["root"], "location", 40, (0, 0, 0))
    key_set(pb["upper"], "rotation_euler", 1, (0, 0, 0))
    key_set(pb["upper"], "rotation_euler", 20, (0.4, 0, 0.2))
    key_set(pb["upper"], "rotation_euler", 40, (0, 0, 0))
    q0 = (1, 0, 0, 0)
    key_set(pb["hand"], "rotation_quaternion", 1, q0)
    key_set(pb["hand"], "rotation_quaternion", 10, (0.9, 0.3, 0.1, 0))
    key_set(pb["hand"], "rotation_quaternion", 20, (0.95, 0, 0.3, 0))
    key_set(pb["hand"], "rotation_quaternion", 30, (0.9, -0.3, 0, 0.1))
    key_set(pb["hand"], "rotation_quaternion", 40, q0)
    for f, v in ((1, (0, 0, 0)), (10, (0.2, 0, -0.3)), (20, (0.4, 0.1, -0.5)), (30, (0.1, 0, -0.2)), (40, (0, 0, 0))):
        key_set(pb["ik_tgt"], "location", f, v)
    key_set(pb["src"], "rotation_euler", 1, (0, 0, 0))
    key_set(pb["src"], "rotation_euler", 40, (0, 0, 1.0))
    key_set(pb["src2"], "location", 1, (0, 0, 0))
    key_set(pb["src2"], "location", 40, (0.5, 0, 0))
    key_set(pb["cr_src"], "rotation_euler", 1, (0, 0, 0))
    key_set(pb["cr_src"], "rotation_euler", 40, (0.7, 0, 0))
    key_set(pb["inf"], "location", 1, (0, 0, 0))
    for f, v in ((1, (0, 0, 0)), (5, (0, 0, 0.5)), (10, (0, 0, 0))):
        key_set(pb["cyc"], "location", f, v)
    key_set(pb["locked"], "location", 1, (0, 0, 0))
    key_set(pb["locked"], "location", 40, (0, 0, 0.5))
    pb["locked"].lock_location = (True, False, True)
    # object-level key on the armature (rotation z)
    key_set(A, "rotation_euler", 1, (0, 0, math.radians(30)))
    key_set(A, "rotation_euler", 40, (0, 0, math.radians(60)))
    # constraints
    ik = pb["lower"].constraints.new('IK')
    ik.target, ik.subtarget, ik.pole_target, ik.pole_subtarget, ik.chain_count = A, "ik_tgt", A, "pole", 2
    c = pb["cr_dst"].constraints.new('COPY_ROTATION'); c.target, c.subtarget = A, "cr_src"
    c = pb["inf"].constraints.new('COPY_LOCATION'); c.target, c.subtarget = A, "src2"; c.name = "CL"
    c.influence = 0.0; c.keyframe_insert("influence", frame=1)
    c.influence = 1.0; c.keyframe_insert("influence", frame=40)
    c = pb["xarm"].constraints.new('COPY_ROTATION'); c.target, c.subtarget = B, "b1"
    # drivers
    d = pb["drv"].driver_add("rotation_euler", 2).driver
    d.type = 'AVERAGE'
    v = d.variables.new(); v.type = 'TRANSFORMS'
    v.targets[0].id, v.targets[0].bone_target, v.targets[0].transform_type, v.targets[0].transform_space = A, "src", 'ROT_Z', 'LOCAL_SPACE'
    d = pb["drv2"].driver_add("location", 2).driver
    d.type = 'AVERAGE'
    v = d.variables.new(); v.type = 'SINGLE_PROP'
    v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = 'OBJECT', A, 'pose.bones["src2"].location[0]'
    d = pb["cprop"].driver_add("location", 2).driver
    d.type = 'AVERAGE'
    v = d.variables.new(); v.type = 'SINGLE_PROP'
    v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = 'OBJECT', A, '["ctl"]'
    # cycles modifier on the cyc bone's z location
    fc = find_fc(A, 'pose.bones["cyc"].location', 2)
    fc.modifiers.new('CYCLES')
    # character mesh
    skin = skinned_grid("Skin", A, [("upper", 1.0, 2.0), ("lower", 2.0, 3.0), ("hand", 3.0, 3.4)], res=6, size=0.25)
    # prop parented to a bone
    me = bpy.data.meshes.new("PropMesh"); me.from_pydata([(0, 0, 0), (0.1, 0, 0), (0, 0.1, 0)], [], [(0, 1, 2)])
    prop = bpy.data.objects.new("Prop", me); sc.collection.objects.link(prop)
    prop.parent, prop.parent_type, prop.parent_bone = A, 'BONE', "hand"
    # follower with Child Of to an animated empty
    tgt = bpy.data.objects.new("Target", None); sc.collection.objects.link(tgt)
    key_set(tgt, "location", 1, (0, -3, 0)); key_set(tgt, "location", 40, (0, -3, 2))
    me2 = bpy.data.meshes.new("FolMesh"); me2.from_pydata([(0, 0, 0), (0.1, 0, 0), (0, 0.1, 0)], [], [(0, 1, 2)])
    fol = bpy.data.objects.new("Follower", me2); sc.collection.objects.link(fol)
    co = fol.constraints.new('CHILD_OF'); co.target = tgt; co.set_inverse_pending = False
    co.inverse_matrix.identity()
    # camera with a parent and a Track To
    cam_d = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cam_d); sc.collection.objects.link(cam)
    cam.parent = mover
    key_set(cam, "location", 1, (6, -8, 3)); key_set(cam, "location", 40, (8, -8, 4))
    tt = cam.constraints.new('TRACK_TO'); tt.target = A
    sc.camera = cam
    # selection state the add-on reads: armature active in pose mode is not needed for the cache itself
    for o in sc.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = A
    A.select_set(True)
    sc.frame_set(12)
    return dict(A=A, B=B, mover=mover, skin=skin, prop=prop, fol=fol, tgt=tgt, cam=cam, nla_strip=st)
