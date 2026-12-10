"""T2: a fixed sequence of states; after each, world matrices of every bone and evaluated mesh vertices.
Same script in Bforartists and plain Blender.
  <program> -b -Y --factory-startup <file> --python t2_states.py -- <out.json>
"""
import bpy, sys, json, math
from mathutils import Matrix, Vector, Euler

OUT = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
mo = [o for o in bpy.data.objects if o.type == 'MESH'][0]
pb = rig.pose.bones
MW = rig.matrix_world
IKH, POLE = pb["ik_hand.L"], pb["ik_arm_pole.L"]
FK = [pb["fk_upper_arm.L"], pb["fk_forearm.L"], pb["fk_hand.L"]]


def upd():
    bpy.context.view_layer.update()


def setprop(key, val):
    """a custom property written from Python does not tag the object: tag it, as the properties panel does"""
    IKH[key] = val
    rig.update_tag()
    upd()


def reset():
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.rotation_quaternion = (1, 0, 0, 0)
        p.scale = (1, 1, 1)
    setprop("ik", 1.0)
    setprop("parent", 0)


def world_move(p, d, rot_deg=0.0):
    """move the control by d (world metres) and turn it about its own origin around world Z"""
    M = MW @ p.matrix
    o = M.translation.copy()
    R = Matrix.Translation(o) @ Matrix.Rotation(math.radians(rot_deg), 4, 'Z') @ Matrix.Translation(-o)
    p.matrix = MW.inverted() @ (Matrix.Translation(Vector(d)) @ R @ M)
    upd()


def dump():
    upd()
    dg = bpy.context.evaluated_depsgraph_get()
    eo = mo.evaluated_get(dg)
    me = eo.to_mesh()
    verts = [list(mo.matrix_world @ v.co) for v in me.vertices]
    eo.to_mesh_clear()
    bones = {}
    for p in pb:
        bones[p.name] = {"head": list(MW @ p.head), "tail": list(MW @ p.tail), "matrix": [list(r) for r in (MW @ p.matrix)]}
    return {"bones": bones, "verts": verts}


S = {}
reset(); S["00_rest"] = dump()
reset(); world_move(IKH, (-0.15, 0.10, 0.20), 30.0); S["01_ik_hand_moved"] = dump()
world_move(POLE, (0, 0, 0.1)); S["02_pole_up"] = dump()
setprop("ik", 0.5); S["03_ik_0.5"] = dump()
reset(); setprop("ik", 0.0)
for p, d in zip(FK, (30, 40, 20)):
    p.rotation_euler = (math.radians(d), 0, 0)
S["04_fk_rotated_ik0"] = dump()
reset()
pb["spine_3"].rotation_euler = (math.radians(25), 0, 0)
pb["spine_1"].rotation_euler = (0, 0, math.radians(20))
for k, name in ((0, "World"), (1, "Chest"), (2, "Hips")):
    setprop("parent", k)
    S["05_parent_%d_%s" % (k, name)] = dump()
reset()
# one more: parent on Hips with the hand moved, both spine bones posed
pb["spine_3"].rotation_euler = (math.radians(25), 0, 0)
pb["spine_1"].rotation_euler = (0, 0, math.radians(20))
setprop("parent", 2)
world_move(IKH, (0.05, -0.05, 0.1), 15.0)
S["06_parent_Hips_hand_moved"] = dump()
reset()
json.dump({"program": bpy.app.version_string, "states": S}, open(OUT, "w"))
print("T2", bpy.app.version_string, "states", len(S), "bones", len(pb), "verts", len(mo.data.vertices))
