"""Reviewer's checks of the own light leg recipe (own__leg_single.blend, armature 'own leg').

  bforartists -b --factory-startup own__leg_single.blend --python own_probe.py -- <out.json> [nocost]
"""
import bpy, sys, json, math, time, gc, statistics
from mathutils import Vector, Matrix, Quaternion, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
DO_COST = "nocost" not in argv
rig = bpy.data.objects["own leg"]
pb = rig.pose.bones
ik = pb["foot"].constraints["IK"]
vl = bpy.context.view_layer
sc = bpy.context.scene
DEF = [b.name for b in rig.data.bones if b.use_deform]
res = {"deform": DEF}


def upd():
    vl.update()


def reset():
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.rotation_quaternion = (1, 0, 0, 0)
        p.scale = (1, 1, 1)


def W(n):
    return rig.matrix_world @ pb[n].matrix


def snap(names=DEF):
    upd()
    return {n: W(n).copy() for n in names}


def diff(a, b):
    mm = max((a[n].translation - b[n].translation).length for n in a) * 1000
    dg = max(math.degrees(a[n].to_quaternion().rotation_difference(b[n].to_quaternion()).angle) for n in a)
    dg = min(dg, 360 - dg)
    return round(mm, 4), round(dg, 4)


def rest_world(n):
    return rig.matrix_world @ rig.data.bones[n].matrix_local


# 1. rest error, IK on and off, all deform bones, full matrix
reset()
out = {}
rest = {n: rest_world(n) for n in DEF}
for infl in (1.0, 0.0):
    ik.influence = infl
    out["ik_influence_%g" % infl] = diff(rest, snap())
res["1_rest_error_mm_deg_all_deform"] = out

# 2. IK reach and orientation, rotation on (as built) vs off
ik.influence = 1.0


def foot_rel(n):
    """rotation of bone n relative to its rest, world space"""
    return (W(n).to_3x3() @ rest_world(n).to_3x3().inverted()).to_quaternion()


cases = [("down_0.15", (0, 0, -0.15), (0, 0, 0)), ("up_0.15", (0, 0, 0.15), (0, 0, 0)),
         ("fwd_0.15", (0, -0.15, 0.10), (0, 0, 0)), ("side_0.10", (0.10, 0, 0.10), (0, 0, 0)),
         ("up0.1_pitch25", (0, 0, 0.10), (25, 0, 0)), ("up0.1_yaw30", (0, 0, 0.10), (0, 0, 30)),
         ("up0.1_roll20", (0, 0, 0.10), (0, 20, 0))]
reach = {}
for use_rot in (True, False):
    ik.use_rotation = use_rot
    rows = {}
    for nm, loc, rot in cases:
        reset()
        # ik_foot axes are bone-local; express wanted world offset in its local space
        bone = rig.data.bones["ik_foot"]
        lw = (rig.matrix_world.to_3x3() @ bone.matrix_local.to_3x3()).inverted() @ Vector(loc)
        pb["ik_foot"].location = lw
        pb["ik_foot"].rotation_euler = [math.radians(a) for a in rot]
        upd()
        tip = rig.matrix_world @ pb["foot"].tail
        tgt = W("ik_target").translation
        ang = foot_rel("foot").rotation_difference(foot_rel("ik_target")).angle
        # knee off the pole plane: plane through hip, ankle(target), pole
        hip = W("thigh").translation; knee = W("shin").translation; pole = W("ik_pole").translation
        ankle = rig.matrix_world @ pb["shin"].tail
        nrm = (ankle - hip).cross(pole - hip).normalized()
        rows[nm] = {"tip_to_target_mm": round((tip - tgt).length * 1000, 2),
                    "foot_vs_target_orientation_deg": round(math.degrees(min(ang, 2 * math.pi - ang)), 2),
                    "knee_off_pole_plane_mm": round(abs((knee - hip).dot(nrm)) * 1000, 2),
                    "thigh_axial_twist_deg": round(math.degrees(pb["thigh"].matrix_basis.to_euler().y), 2)}
        # axial twist as the solver left it (thigh, shin about own Y relative to rest-parent)
        for n in ("thigh", "shin", "foot"):
            q = (rig.data.bones[n].matrix_local.inverted() @ pb[n].matrix).to_quaternion()  # armature-space delta
            rows[nm]["%s_rotation_from_rest_deg" % n] = round(math.degrees(q.angle), 1)
    reach["rotation_on" if use_rot else "rotation_off"] = rows
ik.use_rotation = True
reset()
res["2_ik_reach"] = reach

# 3. twist: yaw the IK foot 30 deg (toe out) and read the twist bones / where the twist goes
reset(); ik.influence = 1.0
bone = rig.data.bones["ik_foot"]
upd()


def axial(child, parent):
    """rotation of child relative to parent (both evaluated) compared with rest, about the child's Y axis"""
    rest = rig.data.bones[parent].matrix_local.inverted() @ rig.data.bones[child].matrix_local
    cur = pb[parent].matrix.inverted() @ pb[child].matrix
    d = (rest.inverted() @ cur).to_quaternion()
    sw = Quaternion((d.w, 0, d.y, 0)).normalized()  # swing-twist: twist about local Y
    a = 2 * math.atan2(sw.y, sw.w)
    return round(math.degrees(a), 2)


def axial_world(n):
    """twist of bone n about its own Y axis relative to rest, in armature space (swing-twist)"""
    d = (rig.data.bones[n].matrix_local.to_3x3().inverted() @ pb[n].matrix.to_3x3()).to_quaternion()
    sw = Quaternion((d.w, 0, d.y, 0)).normalized()
    return round(math.degrees(2 * math.atan2(sw.y, sw.w)), 2)


tw = {}
for mode, infl in (("IK", 1.0), ("FK", 0.0)):
    ik.influence = infl
    reset()
    upd()
    if mode == "IK":
        pb["ik_foot"].location = (0, 0, 0)
        # yaw about world Z = ik_foot's own axis? ik_foot lies flat: rotate about its local Z axis
        pb["ik_foot"].rotation_euler = (0, 0, math.radians(30))
    else:
        pb["foot"].rotation_euler = (0, 0, math.radians(30))
    upd()
    tw[mode] = {"foot_yaw_world_deg": round(math.degrees((W("foot").to_3x3() @ rest_world("foot").to_3x3().inverted()).to_euler().z), 2),
                "twist_about_own_axis_deg": {n: axial_world(n) for n in ("thigh", "shin", "foot", "DEF-thigh", "DEF-thigh.twist", "DEF-shin", "DEF-shin.twist")},
                "knee_moved_mm": round((W("shin").translation - rest_world("shin").translation).length * 1000, 1)}
res["3_twist_yaw30"] = tw
reset(); ik.influence = 1.0

# 4. FK channels leaking into IK mode
leak = {}
base = snap()
for n, ax in (("thigh", 0), ("thigh", 1), ("shin", 0), ("shin", 1), ("foot", 0), ("foot", 2)):
    reset()
    e = [0, 0, 0]; e[ax] = math.radians(30)
    pb[n].rotation_euler = e
    leak["%s_rot%s_30" % (n, "XYZ"[ax])] = diff(base, snap())
reset()
res["4_fk_rotation_with_ik_on_deform_change_mm_deg"] = leak

# 5. switching: IK pose -> FK pose pop, and visual-transform snapping
reset(); ik.influence = 1.0
pb["ik_foot"].location = (0, 0.1, 0.12)
pb["ik_foot"].rotation_euler = (math.radians(20), 0, 0)
upd()
ikpose = snap()
ik.influence = 0.0
fkpose = snap()
res["5a_pop_ik_to_fk_without_matching_mm_deg"] = diff(ikpose, fkpose)
ik.influence = 1.0
upd()
# match FK to IK: write the evaluated (visual) matrices into thigh, shin, foot (what Apply Visual Transform does)
for n in ("thigh", "shin", "foot"):
    m = pb[n].matrix.copy()
    pb[n].matrix = m
    upd()
ik.influence = 0.0
res["5b_pop_after_visual_transform_match_mm_deg"] = diff(ikpose, snap())
# with the matched FK channels kept, switch IK back on: does the IK result change because the FK start changed?
ik.influence = 1.0
res["5c_ik_pose_change_after_fk_channels_changed_mm_deg"] = diff(ikpose, snap())
# keyed switch: influence keyed 1 at f1, 0 at f11, FK keys at rest; intermediate frame
reset()
ik.influence = 1.0
pb["ik_foot"].location = (0, 0.1, 0.12)
rig.animation_data_create()
rig.animation_data.action = bpy.data.actions.new("sw")
pb["ik_foot"].keyframe_insert("location", frame=1)
ik.keyframe_insert("influence", frame=1)
ik.influence = 0.0
ik.keyframe_insert("influence", frame=11)
for n in ("thigh", "shin", "foot"):
    pb[n].keyframe_insert("rotation_euler", frame=1)
sc.frame_set(1); a = snap()
sc.frame_set(6); m6 = snap()
sc.frame_set(11); b = snap()
res["5d_keyed_switch_f1_to_f11_total_mm_deg"] = diff(a, b)
res["5d_keyed_switch_f1_to_f6_mm_deg"] = diff(a, m6)
rig.animation_data.action = None
reset()

# 6. stretch
st = {}
ik.influence = 1.0
for stretch in (False, True):
    ik.use_stretch = stretch
    for n in ("thigh", "shin"):
        pb[n].ik_stretch = 0.1 if stretch else 0.0
    rows = {}
    for nm, loc in (("reachable_up_0.15", (0, 0, 0.15)), ("reachable_fwd", (0, -0.15, 0.10)),
                    ("beyond_down_0.10", (0, 0, -0.10)), ("beyond_down_0.30", (0, 0, -0.30))):
        reset()
        bone = rig.data.bones["ik_foot"]
        pb["ik_foot"].location = (rig.matrix_world.to_3x3() @ bone.matrix_local.to_3x3()).inverted() @ Vector(loc)
        upd()
        tip = rig.matrix_world @ pb["foot"].tail
        tgt = W("ik_target").translation
        rows[nm] = {"tip_to_target_mm": round((tip - tgt).length * 1000, 2),
                    "thigh_scale_y": round(pb["thigh"].matrix.to_scale().y / rig.data.bones["thigh"].matrix_local.to_scale().y, 4),
                    "shin_scale_y": round(pb["shin"].matrix.to_scale().y, 4)}
    st["stretch_on" if stretch else "stretch_off_as_built"] = rows
ik.use_stretch = False
for n in ("thigh", "shin"):
    pb[n].ik_stretch = 0.0
reset()
res["6_stretch"] = st

# 7. foot roll
roll = {}
for deg in (30, 80, -30):
    reset()
    pb["foot_roll"].rotation_euler = (math.radians(deg), 0, 0)
    upd()
    roll[str(deg)] = {"ankle_z_mm": round((rig.matrix_world @ pb["shin"].tail).z * 1000, 1),
                      "ball_z_mm": round((rig.matrix_world @ pb["toe"].head).z * 1000, 1),
                      "toe_tip_z_mm": round((rig.matrix_world @ pb["toe"].tail).z * 1000, 1),
                      "heel_point_z_mm": round((rig.matrix_world @ pb["mch_heel"].head).z * 1000, 1)}
reset()
res["7_foot_roll"] = roll


# 8. cost of the IK setups (block timing, armature only)
def hide_others():
    for o in vl.objects:
        o.hide_viewport = o is not rig


def cost(label):
    reset()
    rig.animation_data_create()
    act = bpy.data.actions.new(label)
    rig.animation_data.action = act
    specs = [("ik_foot", "location", 2, -0.15), ("ik_foot", "rotation_euler", 0, math.radians(25)),
             ("foot_roll", "rotation_euler", 0, math.radians(50)), ("ik_pole", "location", 0, 0.1),
             ("toe", "rotation_euler", 0, math.radians(30))]
    for f, fac in ((1, 0), (21, 1)):
        for b, p, i, amt in specs:
            v = list(getattr(pb[b], p)); v[i] = amt * fac; setattr(pb[b], p, v)
            pb[b].keyframe_insert(p, index=i, frame=f)
    for f in range(1, 31):
        sc.frame_set(1 + f % 20)
    vals = []
    for blk in range(6):
        gc.collect(); gc.disable()
        t = time.perf_counter()
        for i in range(1000):
            sc.frame_set(1 + i % 20)
        vals.append((time.perf_counter() - t))
        gc.enable()
    vals = vals[1:]
    rig.animation_data.action = None
    bpy.data.actions.remove(act)
    reset()
    return round(statistics.median(vals), 5), round(min(vals), 5), round(max(vals), 5)


if DO_COST:
    hide_others()
    ik.influence = 1.0
    c = {}
    c["as_built_chain3_rotation_on"] = cost("a")
    ik.use_rotation = False
    c["chain3_rotation_off"] = cost("b")
    ik.use_rotation = True
    ik.influence = 0.0
    c["ik_influence_0"] = cost("c")
    ik.influence = 1.0
    # alternative: IK chain 2 on shin to an ankle target, foot copies the IK target's rotation (2 bones in Rigify style)
    vl.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    a = eb.new("ik_ankle")
    a.head = eb["foot"].head.copy()
    a.tail = a.head + Vector((0, 0, 0.05))
    a.parent = eb["ik_target"]
    a.use_deform = False
    bpy.ops.object.mode_set(mode='OBJECT')
    ik.mute = True
    ik2 = pb["shin"].constraints.new('IK')
    ik2.target, ik2.subtarget = rig, "ik_ankle"
    ik2.pole_target, ik2.pole_subtarget = rig, "ik_pole"
    ik2.pole_angle = ik.pole_angle
    ik2.chain_count = 2
    cr = pb["foot"].constraints.new('COPY_ROTATION')
    cr.target, cr.subtarget = rig, "ik_target"
    upd()
    # rest check of the alternative
    res["8_alt_chain2_rest_error_mm_deg"] = diff({n: rest_world(n) for n in DEF}, snap())
    c["alt_chain2_on_shin_plus_copy_rotation_foot"] = cost("d")
    res["8_cost_frame_step_ms_median_min_max_of_5_blocks_of_1000"] = c
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("OWN DONE")
