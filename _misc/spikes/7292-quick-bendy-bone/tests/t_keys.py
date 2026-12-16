"""Round 2, review defect 3: keys on the replaced bones. Units: Per Bone hands every old bone's F-curves to the control at its head.
For each rig: key the plain chain (Euler and quaternion bones, keys on frames 1, 10, 20, 30; the first bone also gets location keys), measure the
evaluated mesh at frames 1, 5, 10, 15, 20, 25, 30, convert with Per Bone through the operator (undo=True, as the interface calls it),
measure again, report the largest and the mean vertex distance (mm) before / after, and the same distance when the keys are NOT moved
(what round 1 did: the mesh stays at its rest shape). Also: merged units (Units: One / Number 3) must say so in the report.
The merged-unit report is read from rig.convert() called directly with a collecting report function (bpy.ops does not return report text).
Run: run_bfa.sh - tests/t_keys.py     Writes results/t_keys.json"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Euler, Quaternion
qb = load_addon(); qb.register()
from bfa_quick_bendy import rig as qrig, recipe as qrec
out = []
FRAMES_KEY = (1, 10, 20, 30)
FRAMES_EVAL = (1, 5, 10, 15, 20, 25, 30)
BASE = dict(units='PER_BONE', unit_count=3, segments_mode='FIXED', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT', fit_curve=True)


def meshes():
    return sorted([o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)], key=lambda o: o.name)


def eval_all():
    return np.concatenate([eval_verts(m) for m in meshes()])


def key_chain(arm, names, rot_mode, seed):
    rnd = random.Random(seed)
    to_mode(arm, 'POSE')
    for n in names:
        arm.pose.bones[n].rotation_mode = rot_mode
    for f in FRAMES_KEY:
        for i, n in enumerate(names):
            pb = arm.pose.bones[n]
            a = (0.0, 0.0, 0.0) if f == 1 else (rnd.uniform(-.3, .3), rnd.uniform(-.25, .25), rnd.uniform(-.3, .3))
            e = Euler(a, 'XYZ')
            if rot_mode == 'QUATERNION':
                pb.rotation_quaternion = e.to_quaternion()
                pb.keyframe_insert('rotation_quaternion', frame=f)
            else:
                pb.rotation_euler = e
                pb.keyframe_insert('rotation_euler', frame=f)
            if i == 0 and n == names[0]:
                pb.location = (0.0, 0.0, 0.0) if f == 1 else (rnd.uniform(-.1, .1), rnd.uniform(-.1, .1), rnd.uniform(-.1, .1))
                pb.keyframe_insert('location', frame=f)
    bpy.context.scene.frame_set(1)


def per_frame(frames, joints_of=None):
    """evaluated mesh at each frame; with joints_of (an armature and bone names) also the posed joints: every head and the last tail"""
    res, jts = {}, {}
    for f in frames:
        bpy.context.scene.frame_set(f)
        res[f] = eval_all()
        if joints_of:
            arm, names = joints_of
            to_mode(arm, 'POSE'); bpy.context.view_layer.update()
            pbs = [arm.pose.bones[n] for n in names]
            jts[f] = np.array([list(pb.head) for pb in pbs] + [list(pb.tail) for pb in pbs])     # all heads and all tails (armature space)
    return (res, jts) if joints_of else res


def case(fix, chains, rot_mode, label):
    """chains: list of lists of bone names (each a chain, root first); all are keyed and converted together"""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
    arm = bpy.data.objects["Rig"]
    allnames = [n for c in chains for n in c]
    key_chain(arm, allnames, rot_mode, 7)
    before, jb = per_frame(FRAMES_EVAL, (arm, allnames))
    rest = before[1]
    length = sum(arm.data.bones[n].length for n in allnames)
    # converted: Per Bone, through the operator as the interface calls it
    to_mode(arm, 'OBJECT')
    bpy.context.scene.frame_set(1)
    r = convert(arm, names=set(allnames), **BASE)
    after = per_frame(FRAMES_EVAL)
    # the key mapping itself, apart from the bendy smoothing: every posed old joint must have a new bone head (a control) on it
    joint_err = 0.0
    for f in FRAMES_EVAL:
        bpy.context.scene.frame_set(f)
        to_mode(arm, 'POSE'); bpy.context.view_layer.update()
        new_heads = np.array([list(pb.head) for pb in arm.pose.bones] + [list(pb.tail) for pb in arm.pose.bones if pb.bone.use_deform])
        for j in jb[f]:
            joint_err = max(joint_err, float(np.linalg.norm(new_heads - j, axis=1).min()))
    to_mode(arm, 'OBJECT')
    d = {f: np.linalg.norm(after[f] - before[f], axis=1) for f in FRAMES_EVAL}
    lost = {f: np.linalg.norm(rest - before[f], axis=1) for f in FRAMES_EVAL}     # what is left to explain when the keys are not moved
    fcs = [fc.data_path for fc in qrig._fcurve_api(arm)[0]]
    ctrl_paths = [p for p in fcs if '.ctrl' in p]
    row = dict(rig=fix, chains=len(chains), bones=len(allnames), rotation_mode=rot_mode, label=label, result=str(r),
               fcurves_on_controls=len(ctrl_paths), fcurves_left_on_old_names=len([p for p in fcs if any('"%s"' % n in p for n in allnames)]),
               new_rotation_modes=sorted({arm.pose.bones[p.split('"')[1]].rotation_mode for p in ctrl_paths}),
               mesh_after_vs_before_max_mm=float(max(x.max() for x in d.values()) * 1000), mesh_after_vs_before_mean_mm=float(np.mean([x.mean() for x in d.values()]) * 1000),
               mesh_after_vs_before_at_keys_max_mm=float(max(d[f].max() for f in FRAMES_KEY) * 1000),
               keys_not_moved_max_mm=float(max(x.max() for x in lost.values()) * 1000), keys_not_moved_mean_mm=float(np.mean([x.mean() for x in lost.values()]) * 1000),
               old_joint_to_new_bone_head_max_mm=joint_err * 1000, chain_length_m=length)
    out.append(row)
    print(label, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in row.items() if k not in ('label',)})
    return row


for rot in ('XYZ', 'QUATERNION'):
    case("straight6", [["Tail.%03d" % i for i in range(1, 7)]], rot, "straight6 " + rot)
    case("s12", [["Snake.%03d" % i for i in range(1, 13)]], rot, "s12 " + rot)
    case("tentacle", [["Tentacle.%03d" % i for i in range(1, 7)]], rot, "tentacle " + rot)
    case("tail", [["Tail.%03d" % i for i in range(1, 6)]], rot, "tail " + rot)
case("arms", [["upper_arm.L", "forearm.L", "hand.L"], ["upper_arm.R", "forearm.R", "hand.R"]], 'XYZ', "arms (two chains) XYZ")
case("arms", [["upper_arm.L", "forearm.L", "hand.L"], ["upper_arm.R", "forearm.R", "hand.R"]], 'QUATERNION', "arms (two chains) QUATERNION")

# ---- merged units: what the operator says, and what happens to the mesh (keys cannot follow)
merged = []
for label, cfg in (("Units: One", dict(units='ALL')), ("Units: Number 3 of 6 bones", dict(units='COUNT', unit_count=3)), ("Units: Per Bone", dict(units='PER_BONE'))):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
    arm = bpy.data.objects["Rig"]
    names = ["Tail.%03d" % i for i in range(1, 7)]
    key_chain(arm, names, 'XYZ', 7)
    to_mode(arm, 'EDIT'); select_edit(arm, set(names))
    p = qrec.Params(**{k: v for k, v in {**BASE, **cfg}.items() if k not in ('action',)})
    msgs = []
    plans = qrig.convert(arm, p, lambda kind, m: msgs.append((kind, m)))
    to_mode(arm, 'OBJECT')
    row = dict(config=label, messages=msgs, units=[len(pl.units) for pl in plans], key_map_len=[len(pl.key_map) for pl in plans])
    merged.append(row)
    print(label, row)
out.append(dict(merged_units=merged))
save_json("t_keys.json", out)
