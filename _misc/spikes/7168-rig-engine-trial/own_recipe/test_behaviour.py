"""Behaviour tests, same moves on a Rigify limb and on the own recipe v2 limb. Driven by an adapter JSON
(bone names, how to switch modes). No bone-name logic in this file.

  bforartists -b --factory-startup <file> --python test_behaviour.py -- <adapter.json> <out.json>
"""
import bpy
import sys
import json
import math
import os
from mathutils import Vector, Quaternion, Matrix

AD = json.load(open(sys.argv[sys.argv.index("--") + 1]))
OUT = sys.argv[sys.argv.index("--") + 2]
rig = bpy.data.objects[AD["armature"]]
pb = rig.pose.bones
bones = rig.data.bones
vl = bpy.context.view_layer
MW3 = rig.matrix_world.to_3x3()
DEF = AD["deform"]
res = {"adapter": os.path.basename(sys.argv[sys.argv.index("--") + 1])}


def upd():
    rig.update_tag()
    vl.update()


def set_path(path, value):
    head, _, last = path.rpartition(".")
    if path.endswith("]") and path.rfind("[") > path.rfind("."):
        i = path.rfind("[")
        obj = rig.path_resolve(path[:i])
        obj[path[i + 2:-2]] = value
    else:
        obj = rig.path_resolve(head)
        setattr(obj, last, value)


def apply(items):
    for it in items:
        set_path(it["path"], it["value"])
    upd()


def reset():
    for p in pb:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.rotation_quaternion = (1, 0, 0, 0)
        p.scale = (1, 1, 1)


def Wm(n):
    return rig.matrix_world @ pb[n].matrix


def Wh(n):
    return rig.matrix_world @ pb[n].head


def Wt(n):
    return rig.matrix_world @ pb[n].tail


def rest_world(n):
    return rig.matrix_world @ bones[n].matrix_local


def snap(names=None):
    upd()
    return {n: Wm(n).copy() for n in (names or DEF)}


def diff_per_bone(a, b):
    return {n: round((a[n].translation - b[n].translation).length * 1000, 2) for n in a}


def diff(a, b):
    mm = max((a[n].translation - b[n].translation).length for n in a) * 1000
    dg = 0.0
    for n in a:
        d = a[n].to_quaternion().rotation_difference(b[n].to_quaternion()).angle
        d = math.degrees(d)
        dg = max(dg, min(d, 360 - d))
    return [round(mm, 3), round(dg, 3)]


def place(name, off=(0, 0, 0), rot=None):
    """move control by a world offset and rotate it about its own head by a world-space quaternion.
    The frame of pose-bone channels is the bone's rest frame carried by the parent's current pose."""
    upd()
    b = bones[name]
    p = pb[name]
    rel = b.matrix_local.copy()
    if p.parent:
        rel = p.parent.matrix @ b.parent.matrix_local.inverted() @ b.matrix_local
    M = MW3 @ rel.to_3x3()
    # translation frame measured, not assumed (a bone with "local location" off moves in its parent's frame)
    p.location = (0, 0, 0)
    upd()
    h0 = Wh(name)
    cols = []
    for i in range(3):
        v = [0, 0, 0]
        v[i] = 0.01
        p.location = v
        upd()
        cols.append((Wh(name) - h0) / 0.01)
    p.location = (0, 0, 0)
    J = Matrix((cols[0], cols[1], cols[2])).transposed()
    p.location = J.inverted() @ Vector(off)
    if rot is not None:
        q = (M.inverted() @ rot.to_matrix() @ M).to_quaternion()
        if p.rotation_mode == 'QUATERNION':
            p.rotation_quaternion = q
        else:
            p.rotation_euler = q.to_euler(p.rotation_mode)


def rotq(axis, deg):
    return Quaternion(Vector(axis), math.radians(deg))


def local_rot(name, axis_idx, deg):
    p = pb[name]
    v = [0, 0, 0]
    v[axis_idx] = 1
    if p.rotation_mode == 'QUATERNION':
        p.rotation_quaternion = Quaternion(v, math.radians(deg))
    else:
        e = [0, 0, 0]
        e[axis_idx] = math.radians(deg)
        p.rotation_euler = e


def knee_off_plane():
    hip, knee, ank = Wh(AD["hip"]), Wh(AD["knee"]), Wh(AD["ankle"])
    pole = Wh(AD["pole"])
    n = (ank - hip).cross(pole - hip)
    if n.length < 1e-9:
        return None
    n.normalize()
    return abs((knee - hip).dot(n)) * 1000


def knee_angle():
    """angle of the knee direction around the hip-ankle axis, measured from the pole direction (degrees, signed)"""
    hip, knee, ank, pole = Wh(AD["hip"]), Wh(AD["knee"]), Wh(AD["ankle"]), Wh(AD["pole"])
    ax = (ank - hip).normalized()
    k = (knee - hip) - ax * (knee - hip).dot(ax)
    p = (pole - hip) - ax * (pole - hip).dot(ax)
    if k.length < 1e-5 or p.length < 1e-6:
        return None
    ang = math.degrees(k.angle(p))
    sgn = 1 if ax.dot(p.cross(k)) >= 0 else -1
    return sgn * ang


# ---------------------------------------------------------------------------------------------
# helpers for the rest state
# ---------------------------------------------------------------------------------------------
reset()
apply(AD["modes"]["ik"])
apply(AD["stretch"]["off"])
REST = snap()
res["rest_check_ik_vs_file_rest_mm_deg"] = diff({n: rest_world(n) for n in DEF}, REST)
apply(AD["modes"]["fk"])
res["rest_check_fk_vs_file_rest_mm_deg"] = diff({n: rest_world(n) for n in DEF}, snap())
apply(AD["modes"]["ik"])

# ---------------------------------------------------------------------------------------------
# T1 knee distance from the pole plane
# ---------------------------------------------------------------------------------------------
t1 = {}
for nm, off, rotspec in AD["moves"]:
    reset()
    upd()
    rot = rotq(rotspec[0], rotspec[1]) if rotspec else None
    place(AD["ik_control"], off, rot)
    upd()
    ank = Wh(AD["ankle"])
    row = {"knee_off_pole_plane_mm": None if knee_off_plane() is None else round(knee_off_plane(), 2),
           "ankle_to_target_mm": round((ank - Wh(AD["ik_target"])).length * 1000, 2)}
    # does the end bone follow the control orientation?
    if rot is not None:
        d = (Wm(AD["ik_end"]).to_3x3() @ rest_world(AD["ik_end"]).to_3x3().inverted()).to_quaternion().rotation_difference(rot)
        row["end_bone_orientation_error_deg"] = round(math.degrees(min(d.angle, 2 * math.pi - d.angle)), 2)
    t1[nm] = row
res["T1_knee_off_pole_plane"] = t1
reset()
upd()

# ---------------------------------------------------------------------------------------------
# T2 foot roll (legs only)
# ---------------------------------------------------------------------------------------------
if AD.get("roll"):
    R = AD["roll"]
    t2 = {}
    reset()
    upd()
    rest = {"ankle_z": Wh(AD["ankle"]).z * 1000, "ball_z": Wh(R["ball"]).z * 1000, "tip_z": Wt(R["ball"]).z * 1000}
    t2["rest_mm"] = {k: round(v, 2) for k, v in rest.items()}
    for deg in R["angles"]:
        reset()
        local_rot(R["control"], 0, R["sign"] * deg)
        upd()
        row = {"ankle_z": Wh(AD["ankle"]).z * 1000, "ball_z": Wh(R["ball"]).z * 1000, "toe_tip_z": Wt(R["ball"]).z * 1000}
        row["toe_tip_below_rest_mm"] = row["toe_tip_z"] - rest["tip_z"]
        row["toe_tip_below_floor_mm"] = min(0.0, row["toe_tip_z"])
        # toe orientation: pitch of the toe bone about X relative to rest (world)
        d = (Wm(R["ball"]).to_3x3() @ rest_world(R["ball"]).to_3x3().inverted()).to_euler()
        row["toe_pitch_deg"] = math.degrees(d.x)
        t2[str(deg)] = {k: round(v, 2) for k, v in row.items()}
    res["T2_foot_roll_signed_heel_up_positive"] = t2
    reset()
    upd()

# ---------------------------------------------------------------------------------------------
# T3 FK keys leaking into the IK pose
# ---------------------------------------------------------------------------------------------
apply(AD["modes"]["ik"])
reset()
base = snap()
t3 = {}
for n in AD["fk_controls"]:
    for ax in (0, 1, 2):
        reset()
        local_rot(n, ax, 30)
        t3["%s rot%s 30" % (n, "XYZ"[ax])] = diff(base, snap())
res["T3_fk_rotation_30deg_with_ik_on_deform_change_mm_deg"] = t3
res["T3_max_mm_deg"] = [max(v[0] for v in t3.values()), max(v[1] for v in t3.values())]
reset()
upd()

# ---------------------------------------------------------------------------------------------
# T4 switch pops, snapping from the rig description
# ---------------------------------------------------------------------------------------------
SN = AD["snap"]


def apply_matrix(name, M_world):
    pb[name].matrix = rig.matrix_world.inverted() @ M_world
    upd()


def snap_ik_to_fk():
    """FK controls take the visual pose of the result bones (pairs from the rig description)"""
    targets = [(dst, Wm(src).copy()) for dst, src in SN["ik_to_fk"]]
    for dst, M in targets:         # listed parent first
        apply_matrix(dst, M)


def snap_fk_to_ik():
    """IK controls take the pose that reproduces the FK pose; pole from the FK knee"""
    F = SN["fk_to_ik"]
    for z in F.get("zero", []):
        pb[z].location = (0, 0, 0)
        pb[z].rotation_euler = (0, 0, 0)
        pb[z].rotation_quaternion = (1, 0, 0, 0)
    upd()
    jobs = []
    for dst, src, via in F["matrix"]:
        via = via or src
        Msrc = Wm(src).copy()
        Rv, Rd = rest_world(via), rest_world(dst)
        jobs.append((dst, Msrc @ Rv.inverted() @ Rd))
    pole = F["pole"]
    hip, knee, ank = Wh(pole["hip"]), Wh(pole["knee"]), Wh(pole["ankle"])
    ax = (ank - hip).normalized()
    k = (knee - hip) - ax * (knee - hip).dot(ax)
    # rest distance of the pole control from the knee, along the bend direction, stored from the rest pose
    restpole = rig.matrix_world @ bones[pole["control"]].head_local
    restknee = rig.matrix_world @ bones[pole["knee"]].head_local
    dist = (restpole - restknee).length
    newpole = knee + k.normalized() * dist
    for dst, M in jobs:
        apply_matrix(dst, M)
    Mp = Wm(pole["control"]).copy()
    Mp.translation = newpole
    apply_matrix(pole["control"], Mp)


def fk_pose(twisted):
    reset()
    local_rot(AD["fk_controls"][0], 0, 30)
    local_rot(AD["fk_controls"][1], 0, 40)
    local_rot(AD["fk_controls"][2], 0, 20)
    if len(AD["fk_controls"]) > 3:
        local_rot(AD["fk_controls"][3], 0, 30)
    if twisted:
        # extra twist about the bone axes
        for n, ax, deg in AD["fk_twist"]:
            p = pb[n]
            e = p.rotation_euler.copy() if p.rotation_mode != 'QUATERNION' else p.rotation_quaternion.to_euler()
            e[ax] += math.radians(deg)
            if p.rotation_mode == 'QUATERNION':
                p.rotation_quaternion = e.to_quaternion()
            else:
                p.rotation_euler = e


def ik_pose():
    reset()
    place(AD["ik_control"], AD["switch_move"][0], rotq(*AD["switch_move"][1]))


t4 = {}
# IK -> FK
apply(AD["modes"]["ik"])
ik_pose()
A = snap()
apply(AD["modes"]["fk"])
t4["IK_to_FK_pop_without_copy_mm_deg"] = diff(A, snap())
apply(AD["modes"]["ik"])
ik_pose()
A = snap()
reset_fk = [n for n in AD["fk_controls"]]
snap_ik_to_fk()
apply(AD["modes"]["fk"])
t4["IK_to_FK_pop_with_copy_mm_deg"] = diff(A, snap())
# FK -> IK
for tw in (False, True):
    key = "twisted_" if tw else ""
    apply(AD["modes"]["fk"])
    fk_pose(tw)
    A = snap()
    apply(AD["modes"]["ik"])
    t4["FK_to_IK_%spop_without_copy_mm_deg" % key] = diff(A, snap())
    apply(AD["modes"]["fk"])
    fk_pose(tw)
    A = snap()
    snap_fk_to_ik()
    apply(AD["modes"]["ik"])
    B = snap()
    t4["FK_to_IK_%spop_with_copy_mm_deg" % key] = diff(A, B)
    t4["FK_to_IK_%spop_with_copy_per_bone_mm" % key] = diff_per_bone(A, B)
    t4["FK_to_IK_%sik_segment_scale_y_after_copy_upper_lower" % key] = [
        round(pb[AD["hip"]].matrix.to_scale().y / bones[AD["hip"]].matrix_local.to_scale().y, 4),
        round(pb[AD["knee"]].matrix.to_scale().y / bones[AD["knee"]].matrix_local.to_scale().y, 4)]
    t4["FK_to_IK_%spole_plane_after_copy_mm" % key] = None if knee_off_plane() is None else round(knee_off_plane(), 2)
res["T4_switch_pop"] = t4
reset()
apply(AD["modes"]["ik"])

# a half-way switch value: what does the pose between look like (only if a single value exists)
# ---------------------------------------------------------------------------------------------
# T5 stretch on / off
# ---------------------------------------------------------------------------------------------
t5 = {}
for state in ("off", "on"):
    apply(AD["stretch"][state])
    rows = {}
    for nm, off in AD["stretch_moves"]:
        reset()
        upd()
        place(AD["ik_control"], off)
        upd()
        wanted = rest_world(AD["ankle"]).translation + Vector(off)
        row = {"ankle_short_of_control_position_mm": round((Wh(AD["ankle"]) - wanted).length * 1000, 2),
               "ankle_to_ik_target_bone_mm": round((Wh(AD["ankle"]) - Wh(AD["ik_target"])).length * 1000, 2)}
        row["ankle_moved_mm"] = [round(x * 1000, 1) for x in (Wh(AD["ankle"]) - rest_world(AD["ankle"]).translation)]
        row["upper_scale_y"] = round(pb[AD["hip"]].matrix.to_scale().y / bones[AD["hip"]].matrix_local.to_scale().y, 4)
        row["lower_scale_y"] = round(pb[AD["knee"]].matrix.to_scale().y / bones[AD["knee"]].matrix_local.to_scale().y, 4)
        rows[nm] = row
    t5["stretch_" + state] = rows
res["T5_stretch"] = t5
apply(AD["stretch"]["off"])
reset()
upd()

# ---------------------------------------------------------------------------------------------
# T6 pole flip: sweep the ankle target through and under the hip
# ---------------------------------------------------------------------------------------------
t6 = {}
for nm, axis, lift, rng in AD["sweeps"]:
    reset()
    angs = []
    for i in range(rng[0], rng[1] + 1):
        reset()
        off = list(lift)
        off[axis] += i * 0.05
        place(AD["ik_control"], off)
        upd()
        angs.append((i * 0.05, knee_angle(), knee_off_plane()))
    a = [x[1] for x in angs if x[1] is not None]
    jumps = [abs(((a[j + 1] - a[j] + 180) % 360) - 180) for j in range(len(a) - 1)]
    t6[nm] = {"max_knee_direction_jump_deg_per_5cm": round(max(jumps), 2) if jumps else None,
              "max_abs_knee_angle_from_pole_deg": round(max(abs(x) for x in a), 2),
              "max_knee_off_pole_plane_mm": round(max(x[2] for x in angs if x[2] is not None), 2),
              "samples": len(angs)}
res["T6_pole_flip_sweeps"] = t6
reset()
upd()

json.dump(res, open(OUT, "w"), indent=1, default=str)
print("BEHAVIOUR DONE", OUT)
