"""Review R2: own state list, run in Bforartists and in plain Blender (auto-run off); world matrices of all bones and
evaluated mesh vertices per state. States differ from the builder's t2 on purpose.
  <program> -b -Y --factory-startup <file> --python r2_states.py -- <out.json>
"""
import bpy, sys, json, math
from mathutils import Matrix, Vector, Euler

OUT = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
mo = [o for o in bpy.data.objects if o.type == 'MESH'][0]
pb = rig.pose.bones
MW = rig.matrix_world
H = pb["ik_hand.L"]
R = math.radians


def upd():
    rig.update_tag()
    bpy.context.view_layer.update()


def reset():
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.scale = (1, 1, 1)
    H["ik"] = 1.0
    if not isinstance(H["parent"], int):        # a float was put in for the half blend: put the int back
        H["parent"] = 0
    H["parent"] = 0
    upd()


def wmove(p, d, deg=0.0, axis='Z'):
    """move a control by d metres in world space and turn it about its own head around a world axis"""
    M = MW @ p.matrix
    o = M.translation.copy()
    Rm = Matrix.Translation(o) @ Matrix.Rotation(R(deg), 4, axis) @ Matrix.Translation(-o)
    p.matrix = MW.inverted() @ (Matrix.Translation(Vector(d)) @ Rm @ M)
    upd()


def fk(ua, fa, ha):
    for n, e in (("fk_upper_arm.L", ua), ("fk_forearm.L", fa), ("fk_hand.L", ha)):
        pb[n].rotation_euler = Euler([R(x) for x in e])
    upd()


def torso():
    pb["spine_1"].rotation_euler = (0, 0, R(15))
    pb["spine_2"].rotation_euler = (R(10), 0, 0)
    pb["spine_3"].rotation_euler = (R(30), R(-10), 0)
    upd()


def dump():
    upd()
    dg = bpy.context.evaluated_depsgraph_get()
    eo = mo.evaluated_get(dg)
    me = eo.to_mesh()
    verts = [list(mo.matrix_world @ v.co) for v in me.vertices]
    eo.to_mesh_clear()
    con = pb["ik_hand.L"].constraints["parent_switch"]
    return {"bones": {p.name: {"head": list(MW @ p.head), "tail": list(MW @ p.tail), "m": [list(r) for r in (MW @ p.matrix)]} for p in pb},
            "verts": verts, "parent_value": float(H["parent"]), "parent_type": type(H["parent"]).__name__,
            "weights_orig": [t.weight for t in con.targets],
            "weights_eval": [t.weight for t in rig.evaluated_get(dg).pose.bones["ik_hand.L"].constraints["parent_switch"].targets]}


S = {}
reset(); S["r00_rest"] = dump()
reset(); wmove(H, (0.20, 0.05, -0.05), 0); S["r01_far_reach"] = dump()
reset(); wmove(H, (-0.10, 0.0, 0.50), 60, 'X'); S["r02_hand_above_head"] = dump()
reset(); wmove(H, (-0.20, 0.25, -0.20), -45, 'Y'); S["r03_hand_behind"] = dump()
wmove(pb["ik_arm_pole.L"], (0.0, -0.2, 0.0)); S["r04_pole_sideways"] = dump()
fk((20, 30, -15), (50, 35, 0), (-20, 60, 25))
H["ik"] = 0.25; upd(); S["r05_ik_0.25_fk_twisted"] = dump()
H["ik"] = 0.75; upd(); S["r06_ik_0.75_fk_twisted"] = dump()
H["ik"] = 0.0; upd(); S["r07_ik_0_fk_twisted"] = dump()
reset(); torso(); wmove(H, (-0.05, 0.1, 0.1), 20)
for v in (0.5, 1.5):                       # the int property replaced by a float: only possible from a script
    H["parent"] = v
    upd()
    S["r08_parent_float_%s" % v] = dump()
reset(); torso()
pb["root"].location = (0.3, 0.2, 0.0)
pb["root"].rotation_euler = (0, 0, R(45))
H["parent"] = 2; upd(); wmove(H, (0.0, 0.1, 0.1), 0); S["r09_root_moved_hips"] = dump()
H["parent"] = 1; upd(); S["r10_root_moved_chest_raw"] = dump()
reset()
json.dump({"program": bpy.app.version_string, "states": S}, open(OUT, "w"))
print("R2", bpy.app.version_string, "states", len(S), {k: (v["parent_type"], [round(w, 3) for w in v["weights_eval"]]) for k, v in S.items()})
