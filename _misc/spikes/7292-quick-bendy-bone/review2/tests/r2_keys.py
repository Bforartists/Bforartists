"""Review 2: moved keys (Units: Per Bone), measured independently of the builder's t_keys.py.
For each case the plain chain is keyed (Bezier, frames 1, 8, 17, 30; random turns up to 0.35 rad, the root also location),
optionally with three keyed CHILD bones (one at an inner joint pointing sideways, one in the middle of a bone, one at the tip),
then evaluated at frames -3, 0, 1, 2.5, 5, 8, 12.25, 17, 23.7, 30, 35 (sub-frames, before the first and after the last key).
Then Convert (Per Bone) through the operator with an undo push, and the same frames again. Measured:
  joint_mm / turn_deg : every old bone's posed head against its control's posed head, and the armature-space turn of the old bone
                        (posed x rest^-1) against the control's -> the key mapping itself
  mesh_mm             : evaluated mesh after against before (all vertices)
  best_mm             : the same converted rig with the keys muted and the controls PLACED at the old joints with the turn
                        halfway between the two neighbouring old bones (what T2 does): the smallest difference this rig can give
                        with its controls on the joints; mesh_mm - best_mm is what the one-bone-per-control mapping adds
  child_mm / child_deg: the child bones' posed heads and turns, after against before
  keys                : keyframes per moved curve, rotation modes after
  undo                : ed.undo restores the original curves and mesh; ed.redo gives the converted result again
Run with QB_DIR=<folder holding bfa_quick_bendy>.  Writes results/r2_keys_<tag>.json"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r2common import *
qb = load_addon()
from bfa_quick_bendy import rig as qrig

KEYS = (1, 8, 17, 30)
EVAL = (-3, 0, 1, 2.5, 5, 8, 12.25, 17, 23.7, 30, 35)
BASE = dict(action='CONVERT', units='PER_BONE', unit_count=3, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0,
            handle_type='TANGENT', controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, fit_curve=True)
CHILDREN = ("KidJoint", "KidMid", "KidTip")


def add_children(arm, names):
    """three child bones that are NOT part of the chain: at the tail of bone 4 (an inner joint), in the middle of bone 7, at the chain tip"""
    to_mode(arm, 'EDIT')
    ebs = arm.data.edit_bones
    n = len(names)
    spec = (("KidJoint", names[min(3, n - 2)], 1.0), ("KidMid", names[min(6, n - 1)], 0.5), ("KidTip", names[-1], 1.0))
    for kid, par, f in spec:
        p = ebs[par]
        h = p.head.lerp(p.tail, f)
        side = p.z_axis.normalized() * 0.25
        eb = ebs.new(kid); eb.head = h; eb.tail = h + side; eb.parent = p; eb.use_connect = False
    to_mode(arm, 'OBJECT')


def key_all(arm, names, mode, seed, kids):
    rnd = random.Random(seed)
    to_mode(arm, 'POSE')
    for n in list(names) + list(kids):
        arm.pose.bones[n].rotation_mode = mode
    for f in KEYS:
        for i, n in enumerate(list(names) + list(kids)):
            pb = arm.pose.bones[n]
            e = Euler((rnd.uniform(-.35, .35), rnd.uniform(-.3, .3), rnd.uniform(-.35, .35)), 'XYZ')
            q = e.to_quaternion()
            if mode == 'QUATERNION':
                pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=f)
            elif mode == 'AXIS_ANGLE':
                ax, ang = q.to_axis_angle(); pb.rotation_axis_angle = (ang, ax.x, ax.y, ax.z); pb.keyframe_insert('rotation_axis_angle', frame=f)
            else:
                pb.rotation_euler = q.to_euler(mode); pb.keyframe_insert('rotation_euler', frame=f)
            if i == 0:
                pb.location = (rnd.uniform(-.1, .1), rnd.uniform(-.1, .1), rnd.uniform(-.1, .1)); pb.keyframe_insert('location', frame=f)
    to_mode(arm, 'OBJECT')


def delta(pb):
    """armature-space turn of a posed bone against its rest: posed 3x3 x rest 3x3 ^-1"""
    return pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted()


def ang(a, b):
    return math.degrees((a.to_quaternion().rotation_difference(b.to_quaternion())).angle)


def snapshot(arm, names, kids, ms):
    out = {}
    for f in EVAL:
        frame(f)
        to_mode(arm, 'POSE'); bpy.context.view_layer.update()
        out[f] = dict(V=eval_verts(ms), heads=[Vector(arm.pose.bones[n].head) for n in names] if names else None,
                      D=[delta(arm.pose.bones[n]) for n in names] if names else None,
                      kids={k: (Vector(arm.pose.bones[k].head), delta(arm.pose.bones[k])) for k in kids})
    to_mode(arm, 'OBJECT')
    return out


def case(fix, mode, with_kids, label):
    arm = open_fix(fix)
    names = [b.name for b in arm.data.bones if b.parent is None]
    # the chain: follow children from the root
    chain = names[:1]
    while True:
        c = [b.name for b in arm.data.bones[chain[-1]].children if b.use_connect]
        if not c:
            break
        chain.append(c[0])
    kids = CHILDREN if with_kids else ()
    if with_kids:
        add_children(arm, chain)
    key_all(arm, chain, mode, 11, kids)
    ms = meshes(arm)
    frame(1)
    before = snapshot(arm, chain, kids, ms)
    fc_before = sorted((fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in fcurves(arm))
    frame(1)
    select_edit(arm, set(chain), chain[-1])
    push("r2 keyed, chain selected")
    res = op(**BASE)
    to_mode(arm, 'OBJECT')
    ctrls = [b.name for b in arm.data.bones if b.name.endswith(tuple()) or ".ctrl" in b.name]
    # control i sits at the head of old bone i (chain order = parent order)
    root = [b for b in arm.data.bones if ".ctrl" in b.name and (b.parent is None or ".ctrl" not in b.parent.name)][0]
    cchain = [root.name]
    while True:
        c = [b.name for b in arm.data.bones[cchain[-1]].children if ".ctrl" in b.name]
        if not c:
            break
        cchain.append(c[0])
    after = snapshot(arm, cchain[:-1], kids, ms)
    fcs = fcurves(arm)
    left_old = [fc.data_path for fc in fcs if any('"%s"' % n in fc.data_path for n in chain)]
    nkeys = sorted({len(fc.keyframe_points) for fc in fcs if ".ctrl" in fc.data_path})
    modes = sorted({arm.pose.bones[n].rotation_mode for n in cchain[:-1]})
    jmm = max((a - b).length for f in EVAL for a, b in zip(before[f]["heads"], after[f]["heads"])) * 1000
    tdeg = max(ang(a, b) for f in EVAL for a, b in zip(before[f]["D"], after[f]["D"]))
    mesh = {f: np.linalg.norm(after[f]["V"] - before[f]["V"], axis=1) for f in EVAL}
    kid_mm = {k: max((after[f]["kids"][k][0] - before[f]["kids"][k][0]).length for f in EVAL) * 1000 for k in kids}
    kid_deg = {k: max(ang(after[f]["kids"][k][1], before[f]["kids"][k][1]) for f in EVAL) for k in kids}
    # best placement on the same rig: keys muted, controls at the old joints, turn halfway between the neighbouring old bones
    ad = arm.animation_data
    act = ad.action
    ad.action = None
    best = {}
    to_mode(arm, 'POSE')
    n = len(chain)
    for f in EVAL:
        frame(f)
        for pb in arm.pose.bones:
            pb.location = (0, 0, 0); pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        D, H = before[f]["D"], before[f]["heads"]
        last_tail = None
        for j, cn in enumerate(cchain):
            if j == 0:
                q = D[0].to_quaternion()
                pos = H[0]
            elif j < n:
                q = D[j - 1].to_quaternion().slerp(D[j].to_quaternion(), 0.5)
                pos = H[j]
            else:
                q = D[n - 1].to_quaternion()
                ob_ = arm.data.bones[chain[-1]] if chain[-1] in arm.data.bones else None
                # tail joint: old last bone's posed tail = its head + turn x rest vector
                pos = H[n - 1] + D[n - 1] @ (Vector(arm.data.bones[cchain[-1]].head_local) - Vector(arm.data.bones[cchain[-2]].head_local))
            pb = arm.pose.bones[cn]
            rest = pb.bone.matrix_local.to_3x3()
            pb.matrix = Matrix.Translation(pos) @ (q.to_matrix() @ rest).to_4x4()
            bpy.context.view_layer.update()
        best[f] = np.linalg.norm(eval_verts(ms) - before[f]["V"], axis=1)
    ad.action = act
    to_mode(arm, 'OBJECT')
    # undo / redo
    frame(1)
    bpy.ops.ed.undo()
    arm = bpy.data.objects["Rig"]
    to_mode(arm, 'OBJECT')
    fc_undo = sorted((fc.data_path, fc.array_index, len(fc.keyframe_points)) for fc in fcurves(arm))
    und = max(float(np.abs(snapshot(arm, (), (), meshes(arm))[f]["V"] - before[f]["V"]).max()) for f in EVAL) * 1000
    frame(1)
    bpy.ops.ed.redo()
    arm = bpy.data.objects["Rig"]
    to_mode(arm, 'OBJECT')
    red = max(float(np.abs(snapshot(arm, (), (), meshes(arm))[f]["V"] - after[f]["V"]).max()) for f in EVAL) * 1000
    length = sum(arm.data.bones[x].length for x in arm.data.bones.keys() if ".bendy" in x)
    row = dict(label=label, fix=fix, mode=mode, children=with_kids, result=res, bones=n, chain_length_m=round(length, 3),
               joint_mm=jmm, turn_deg=tdeg, left_on_old_names=len(left_old), keys_per_moved_curve=nkeys, rotation_modes_after=modes,
               mesh_max_mm=float(max(x.max() for x in mesh.values()) * 1000), mesh_mean_mm=float(np.mean([x.mean() for x in mesh.values()]) * 1000),
               joint_mm_per_frame={str(f): round(max((a - b).length for a, b in zip(before[f]["heads"], after[f]["heads"])) * 1000, 3) for f in EVAL},
               joint_mm_per_bone=[round(max((before[f]["heads"][i] - after[f]["heads"][i]).length for f in EVAL) * 1000, 3) for i in range(n)],
               mesh_max_mm_per_frame={str(f): round(float(mesh[f].max() * 1000), 2) for f in EVAL},
               best_max_mm=float(max(x.max() for x in best.values()) * 1000), best_mean_mm=float(np.mean([x.mean() for x in best.values()]) * 1000),
               child_head_mm=kid_mm, child_turn_deg=kid_deg,
               undo_curves_equal=fc_undo == fc_before, undo_mesh_max_mm=und, redo_mesh_max_mm=red)
    print(label, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items() if k not in ('mesh_max_mm_per_frame', 'joint_mm_per_bone')})
    return row


out = []
for fix in ("straight6", "s12", "tentacle"):
    for mode in ("XYZ", "QUATERNION", "ZXY", "AXIS_ANGLE"):
        out.append(case(fix, mode, False, "%s %s" % (fix, mode)))
for fix in ("s12", "straight6"):
    for mode in ("XYZ", "QUATERNION"):
        out.append(case(fix, mode, True, "%s %s with keyed children" % (fix, mode)))
save("r2_keys", out)
