"""T3: the generic operators on the built rig (Bforartists only).
  bforartists -b -Y --factory-startup <rig.blend> --python t3_operators.py -- <code dir> <out.json>
"""
import bpy, sys, json, math, os
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, argv[0])
OUT = argv[1]
import bfa_rig_ops as ops
ops.register()

rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]
pb = rig.pose.bones
MW = rig.matrix_world
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
DEF = [b.name for b in rig.data.bones if b.use_deform and b.name.startswith("DEF-")]
IKH = pb["ik_hand.L"]
LAST_WORST = {}
res = {"program": bpy.app.version_string, "deform_bones_compared": DEF, "cases": {}}


def upd():
    rig.update_tag()
    bpy.context.view_layer.update()


def setprop(k, v):
    IKH[k] = v
    upd()


def reset():
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.rotation_quaternion = (1, 0, 0, 0)
        p.scale = (1, 1, 1)
    for k, v in (("ik", 1.0), ("parent", 0)):
        IKH[k] = v
    upd()


def select(name):
    rig.data.bones.active = rig.data.bones[name]


def snapshot(names=DEF):
    upd()
    return {n: pb[n].matrix.copy() for n in names}


def diff(A, B):
    mm = deg = 0.0
    global LAST_WORST
    per = {}
    for n in A:
        for u, v in ((A[n].translation, B[n].translation), (A[n] @ Vector((0, 1, 0)), B[n] @ Vector((0, 1, 0)))):
            mm = max(mm, (u - v).length * 1000)
        q = A[n].to_quaternion().rotation_difference(B[n].to_quaternion()).angle
        per[n] = math.degrees(min(q, 2 * math.pi - q))
        deg = max(deg, per[n])
    LAST_WORST = {k: round(v, 3) for k, v in per.items() if v > 0.01}
    return round(mm, 5), round(deg, 5)


def world_move(p, d, rot_deg=0.0, axis='Z'):
    M = p.matrix.copy()
    o = M.translation.copy()
    R = Matrix.Translation(o) @ Matrix.Rotation(math.radians(rot_deg), 4, axis) @ Matrix.Translation(-o)
    p.matrix = Matrix.Translation(Vector(d)) @ R @ M
    upd()


def rotx(name, deg, axis=0):
    e = list(pb[name].rotation_euler)
    e[axis] += math.radians(deg)
    pb[name].rotation_euler = e
    upd()


def run(op, **kw):
    with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=pb[bpy.context.object.data.bones.active.name] if bpy.context.object.data.bones.active else None):
        r = getattr(bpy.ops.bfa_rig, op)(**kw)
    assert r == {'FINISHED'}, (op, r)
    return dict(ops.LAST)


def torso(chest=25.0, hips=20.0):
    rotx("spine_3", chest, 0)
    p = list(pb["spine_1"].rotation_euler)
    p[2] += math.radians(hips)
    pb["spine_1"].rotation_euler = p
    upd()


# ---------------- snaps ----------------
select("ik_hand.L")
cases = {}
# IK -> FK
for label, setup in (
    ("snap_fk_to_ik: IK hand moved + turned, pole up", lambda: (world_move(IKH, (-0.15, 0.10, 0.20), 30), world_move(pb["ik_arm_pole.L"], (0, 0, 0.1)))),
    ("snap_fk_to_ik: IK hand moved, torso posed, hand on World", lambda: (torso(), world_move(IKH, (-0.1, 0.05, 0.15), 20))),
    ("snap_fk_to_ik: IK hand moved, torso posed, hand on Chest (parent switched)", lambda: (torso(), setprop("parent", 1), world_move(IKH, (-0.1, 0.05, 0.15), 20, 'X'))),
    ("snap_fk_to_ik: IK hand moved, torso posed, hand on Hips", lambda: (torso(), setprop("parent", 2), world_move(IKH, (-0.12, 0.0, 0.1), -35))),
    ("snap_fk_to_ik: IK hand turned 80 deg about the forearm axis (wrist bent)", lambda: (world_move(IKH, (-0.05, 0.1, 0.1), 0), world_move(IKH, (0, 0, 0), 80, 'Y'))),
):
    reset()
    setup()
    S0 = snapshot()
    r = run("snap_fk_to_ik")
    setprop("ik", 0.0)
    S1 = snapshot()
    mm, deg = diff(S0, S1)
    cases[label] = {"deform_residual_mm": mm, "deform_residual_deg": deg, "bones_over_0.01_deg": dict(LAST_WORST), "control_residual_mm": r["control_residual_mm"], "control_residual_deg": r["control_residual_deg"], "operator_reported_deform_mm_deg": [r["residual_mm"], r["residual_deg"]]}
    print("T3", label, mm, deg)
# FK -> IK
def fkpose(twist=False):
    setprop("ik", 0.0)
    for n, d in (("fk_upper_arm.L", 30), ("fk_forearm.L", 40), ("fk_hand.L", 20)):
        rotx(n, d, 0)
    if twist:                  # extra twist about the bone axes (Y)
        rotx("fk_upper_arm.L", 35, 1)
        rotx("fk_forearm.L", 25, 1)
        rotx("fk_hand.L", 50, 1)


for label, setup in (
    ("snap_ik_to_fk: FK pose 30/40/20, hand on World", lambda: fkpose()),
    ("snap_ik_to_fk: FK pose with twist, hand on World", lambda: fkpose(True)),
    ("snap_ik_to_fk: FK pose with twist, torso posed, hand on Chest (parent switched)", lambda: (torso(), setprop("parent", 1), fkpose(True))),
    ("snap_ik_to_fk: FK pose with twist, torso posed, hand on Hips", lambda: (torso(), setprop("parent", 2), fkpose(True))),
    ("snap_ik_to_fk: straight FK arm, torso posed, hand on Chest", lambda: (torso(), setprop("parent", 1), setprop("ik", 0.0))),
):
    reset()
    setup()
    S0 = snapshot()
    r = run("snap_ik_to_fk")
    setprop("ik", 1.0)
    S1 = snapshot()
    mm, deg = diff(S0, S1)
    cases[label] = {"deform_residual_mm": mm, "deform_residual_deg": deg, "bones_over_0.01_deg": dict(LAST_WORST), "control_residual_mm": r["control_residual_mm"], "control_residual_deg": r["control_residual_deg"], "operator_reported_deform_mm_deg": [r["residual_mm"], r["residual_deg"]]}
    print("T3", label, mm, deg)
res["cases"]["snaps"] = cases

# ---------------- parent switch, keep pose ----------------
ps = {}
for label, start, end, extra in (("World->Chest", 0, 1, 0), ("Chest->Hips", 1, 2, 0), ("Hips->World", 2, 0, 0),
                                 ("World->Hips", 0, 2, 0), ("Chest->World", 1, 0, 0)):
    for ikv in (1.0, 0.0):
        reset()
        setprop("ik", ikv)
        setprop("parent", start)
        torso()
        world_move(IKH, (-0.08, 0.04, 0.12), 25)
        rotx("fk_forearm.L", 30)
        Hb = pb["ik_hand.L"].matrix.copy()
        S0 = snapshot(DEF + ["ik_hand.L"])
        r = run("switch_parent", space=("WORLD", "CHEST", "HIPS")[end])
        S1 = snapshot(DEF + ["ik_hand.L"])
        assert int(IKH["parent"]) == end
        mm, deg = diff({"ik_hand.L": S0["ik_hand.L"]}, {"ik_hand.L": S1["ik_hand.L"]})
        dmm, ddeg = diff({n: S0[n] for n in DEF}, {n: S1[n] for n in DEF})
        # the same switch without the operator, for the jump size
        S0b = S0
        setprop("parent", start)
        ps["%s (ik=%s)" % (label, ikv)] = {"hand_control_residual_mm": mm, "hand_control_residual_deg": deg, "deform_residual_mm": dmm,
                                           "deform_residual_deg": ddeg, "operator_reported_mm_deg": [r["residual_mm"], r["residual_deg"]]}
        print("T3 parent", label, ikv, mm, deg, dmm, ddeg)
res["cases"]["parent_switch_keep_pose"] = ps

# ---------------- switch and snap ----------------
sw = {}
for label, mode, setup in (
    ("IK pose -> Switch to FK (hand World)", 'FK', lambda: (setprop("ik", 1.0), world_move(IKH, (-0.15, 0.10, 0.20), 30), world_move(pb["ik_arm_pole.L"], (0, 0, 0.1)))),
    ("IK pose, torso posed, hand on Chest -> Switch to FK", 'FK', lambda: (torso(), setprop("parent", 1), setprop("ik", 1.0), world_move(IKH, (-0.1, 0.05, 0.15), 20))),
    ("FK pose with twist -> Switch to IK (hand World)", 'IK', lambda: fkpose(True)),
    ("FK pose with twist, torso posed, hand on Hips -> Switch to IK", 'IK', lambda: (torso(), setprop("parent", 2), fkpose(True))),
):
    reset()
    setup()
    S0 = snapshot()
    r = run("switch_ikfk", mode=mode)
    S1 = snapshot()
    mm, deg = diff(S0, S1)
    sw[label] = {"deform_residual_mm": mm, "deform_residual_deg": deg, "ik_value_after": IKH["ik"]}
    print("T3 switch", label, mm, deg, IKH["ik"])
res["cases"]["switch_and_snap"] = sw

# ---------------- keying ----------------
reset()
ts = bpy.context.scene.tool_settings
ts.use_keyframe_insert_auto = True
bpy.context.scene.frame_set(10)
torso()
world_move(IKH, (-0.1, 0.05, 0.15), 20)
S0 = snapshot()
a = run("switch_ikfk", mode='FK')
b = run("switch_parent", space='CHEST')
rig.animation_data  # may exist because of drivers
act = rig.animation_data.action if rig.animation_data else None
FC = [fc for l in act.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves] if act else []
paths = sorted({(fc.data_path, fc.array_index, len(fc.keyframe_points), round(fc.keyframe_points[0].co[0])) for fc in FC})
res["cases"]["autokey"] = {
    "switch_ikfk_keyed": a["keyed"], "switch_parent_keyed": b["keyed"],
    "action": act.name if act else None, "action_user_is_object": bool(act and rig.animation_data.action == act),
    "fcurves": [list(p) for p in paths],
    "data_has_animation_data": bool(rig.data.animation_data and rig.data.animation_data.action), "mesh_has_animation_data": bool(mesh.animation_data and mesh.animation_data.action),
    "mesh_data_has_animation_data": bool(mesh.data.animation_data),
    "actions_in_file": [x.name for x in bpy.data.actions],
    "all_keys_on_pose_bone_paths_of_object": all(fc.data_path.startswith("pose.bones[") for fc in FC) if act else None,
}
# replaying the keys: go away and come back to frame 10, the pose must be the one after the operators
S_after = snapshot()
bpy.context.scene.frame_set(1)
bpy.context.scene.frame_set(10)
S_replay = snapshot()
res["cases"]["autokey"]["replay_residual_mm_deg"] = diff(S_after, S_replay)
ts.use_keyframe_insert_auto = False
mx = lambda d: max(v["deform_residual_mm"] if "deform_residual_mm" in v else 0 for v in d.values())
res["summary"] = {
    "snap_deform_residual_mm_max": max(v["deform_residual_mm"] for v in cases.values()),
    "snap_deform_residual_deg_max": max(v["deform_residual_deg"] for v in cases.values()),
    "parent_switch_hand_residual_mm_max": max(v["hand_control_residual_mm"] for v in ps.values()),
    "parent_switch_hand_residual_deg_max": max(v["hand_control_residual_deg"] for v in ps.values()),
    "parent_switch_deform_residual_mm_max": max(v["deform_residual_mm"] for v in ps.values()),
    "switch_and_snap_residual_mm_max": max(v["deform_residual_mm"] for v in sw.values()),
    "switch_and_snap_residual_deg_max": max(v["deform_residual_deg"] for v in sw.values()),
}
json.dump(res, open(OUT, "w"), indent=1)
print("T3 SUMMARY", json.dumps(res["summary"]))
