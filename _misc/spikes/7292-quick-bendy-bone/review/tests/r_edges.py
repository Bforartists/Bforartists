"""Review of #7292: edge cases the builder's tests did not look at (headless, no GPU).
Args after "--": <orig|patched>. Uses the builder's helpers (tests/common.py, read only) and fixture files (blend/, read only).
Writes review/results/r_edges_<which>.json.

E1  sidebar sliders (orig only): moving Ease In writes the slider's Segments value into every selected bendy bone
E2  rotated and scaled armature object: rest pose of the mesh, controls on the old joints (armature space)
E3  chain with roll (twist along the chain): rest pose and a bent pose against the plain chain
E4  keyed chain: what happens to the keys of the replaced bones
E5  operator twice on the same chain (Automatic and explicit Convert)
E6  part of a chain: the middle two bones of six
E7  grow from Pose Mode from a plain bone, then from the new tail control
E8  remove with only one shared control selected
E9  Convert started in Pose Mode with a pose selection that differs from the edit-bone selection
E10 the Auto segment table, recomputed from recipe.auto_segments"""
import os, sys, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.dirname(HERE)
WORK = os.path.dirname(REV)
sys.path.insert(0, os.path.join(WORK, "tests"))
import common
from common import *
which = sys.argv[sys.argv.index("--") + 1]
addon_parent = WORK if which == "orig" else os.path.join(REV, "code_patched")
sys.path.insert(0, addon_parent)
import bfa_quick_bendy as qb
from bfa_quick_bendy import recipe
qb.register()
OUT = {"addon": which, "addon_file": qb.__file__}
BASE = dict(units='ALL', unit_count=3, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT', grow_from='TAIL', grow_length=0.0)


def openf(name):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, name + ".blend"))
    return bpy.data.objects["Rig"]


def meshes():
    return [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]


def rest_move(V0s):
    return max(float(np.abs(eval_verts(m) - v).max()) for m, v in zip(meshes(), V0s))


def run(fn, key):
    try:
        OUT[key] = fn()
    except Exception:
        import traceback
        OUT[key] = {"error": traceback.format_exc()}
    print(key, json.dumps(OUT[key], default=str)[:600], flush=True)


# ---------------------------------------------------------------- E1
def e1():
    if which != "orig":
        return {"skipped": "the patched panel has no window-manager sliders"}
    arm = openf("s12")
    convert(arm, **{**BASE, 'units': 'COUNT'})
    bendy = sorted(b.name for b in arm.data.bones if b.bbone_segments > 1)
    before = {n: arm.data.bones[n].bbone_segments for n in bendy}
    to_mode(arm, 'POSE')
    for pb in arm.pose.bones:
        pb.select = pb.name in bendy
    arm.data.bones.active = arm.data.bones[bendy[0]]
    wm = bpy.context.window_manager
    slider_seg = wm.bfa_quick_bendy.segments
    with bpy.context.temp_override(object=arm, active_object=arm):
        wm.bfa_quick_bendy.ease_in = 0.5          # the user moves ONLY Ease In
    after = {n: arm.data.bones[n].bbone_segments for n in bendy}
    return dict(segments_before=before, slider_segments_value=slider_seg, segments_after_moving_ease_in=after,
                overwritten=[n for n in bendy if before[n] != after[n]])


# ---------------------------------------------------------------- E2
def e2():
    res = {}
    for label, rot, scl in (("rotated 30/20/45 deg, scale 1.5", (30, 20, 45), 1.5), ("scale 0.4 x, 1 y, 2 z (non-uniform)", (0, 0, 0), (0.4, 1.0, 2.0))):
        arm = openf("straight6")
        arm.rotation_euler = tuple(math.radians(a) for a in rot)
        arm.scale = (scl, scl, scl) if isinstance(scl, float) else scl
        bpy.context.view_layer.update()
        V0s = [eval_verts(m) for m in meshes()]           # the deformed mesh with the moved armature, before conversion
        joints = [arm.data.bones["Tail.%03d" % i].head_local.copy() for i in range(1, 7)] + [arm.data.bones["Tail.006"].tail_local.copy()]
        r = convert(arm, **{**BASE, 'units': 'PER_BONE'})
        ctrls = sorted([b for b in arm.data.bones if not b.use_deform], key=lambda b: b.head_local.z)
        off = max(min((c.head_local - j).length for j in joints) for c in ctrls)
        segs = sorted(b.bbone_segments for b in arm.data.bones if b.use_deform)
        res[label] = dict(result=str(r), rest_move_m=rest_move(V0s), controls=len(ctrls), control_head_to_nearest_joint_max_m=off, segments=segs)
    # the same conversion with no transform, for the segment counts
    arm = openf("straight6")
    convert(arm, **{**BASE, 'units': 'PER_BONE'})
    res["untransformed segments"] = sorted(b.bbone_segments for b in arm.data.bones if b.use_deform)
    return res


# ---------------------------------------------------------------- E3
def e3():
    res = {}
    for label, total_roll in (("twist 150 deg along the chain", 150.0), ("twist 180 deg", 180.0)):
        for units in ('PER_BONE', 'COUNT'):
            arm = openf("straight6")
            to_mode(arm, 'EDIT')
            names = ["Tail.%03d" % i for i in range(1, 7)]
            for i, n in enumerate(names):
                arm.data.edit_bones[n].roll = math.radians(total_roll * i / (len(names) - 1))
            to_mode(arm, 'OBJECT')
            V0s = [eval_verts(m) for m in meshes()]
            old_z = {n: arm.data.bones[n].matrix_local.col[2].xyz.normalized() for n in names}
            # plain chain bent 60 degrees: the reference
            pos, jr = bend_plain(arm, names, math.radians(60))
            Vplain = eval_verts(meshes()[0])
            reset_pose(arm)
            to_mode(arm, 'OBJECT')
            convert(arm, **{**BASE, 'units': units})
            rm = rest_move(V0s)
            bendy = sorted([b for b in arm.data.bones if b.use_deform], key=lambda b: b.head_local.z)
            ctrls = sorted([b.name for b in arm.data.bones if not b.use_deform], key=lambda n: arm.data.bones[n].head_local.z)
            idx = [0, 2, 4, 6] if units == 'COUNT' else list(range(7))
            pose_controls(arm, ctrls, idx, pos, jr)
            Vb = eval_verts(meshes()[0])
            rings, sides = meshes()[0]["rings"], meshes()[0]["sides"]
            cp, cb = ring_centres(Vplain, rings, sides), ring_centres(Vb, rings, sides)
            ang = ring_angles(Vb, rings, sides)
            res["%s, %s" % (label, units)] = dict(rest_move_m=rm, centre_line_to_plain_mean_mm=float(np.linalg.norm(cp - cb, axis=1).mean() * 1000),
                                                    centre_line_to_plain_max_mm=float(np.linalg.norm(cp - cb, axis=1).max() * 1000),
                                                    max_section_angle_deg=float(ang.max()),
                                                    max_vertex_to_plain_mm=float(np.linalg.norm(Vplain - Vb, axis=1).max() * 1000))
    return res


# ---------------------------------------------------------------- E4
def _fcurves(action, ob):
    try:
        return list(action.fcurves)
    except Exception:
        pass
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(action, ob.animation_data.action_slot)
    return list(cb.fcurves) if cb else []


def e4():
    arm = openf("straight6")
    to_mode(arm, 'POSE')
    for f, ang in ((1, 0.0), (20, 0.5)):
        for n in ("Tail.003", "Tail.004"):
            pb = arm.pose.bones[n]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (ang, 0, 0)
            pb.keyframe_insert("rotation_euler", frame=f)
    act = arm.animation_data.action
    before = sorted({fc.data_path for fc in _fcurves(act, arm)})
    bpy.context.scene.frame_set(20)
    Vk = eval_verts(meshes()[0])
    to_mode(arm, 'OBJECT')
    convert(arm, **{**BASE, 'units': 'COUNT'})
    bpy.context.scene.frame_set(20)
    Va = eval_verts(meshes()[0])
    bones = {b.name for b in arm.data.bones}
    after = sorted({fc.data_path for fc in _fcurves(act, arm)})
    dangling = [p for p in after if p.startswith('pose.bones["') and p.split('"')[1] not in bones]
    return dict(fcurve_paths_before=before, fcurve_paths_after=after, paths_to_missing_bones=dangling,
                mesh_at_frame20_difference_to_keyed_pose_m=float(np.linalg.norm(Vk - Va, axis=1).max()))


# ---------------------------------------------------------------- E5
def e5():
    res = {}
    for action in ('AUTO', 'CONVERT'):
        arm = openf("straight6")
        convert(arm, **{**BASE, 'units': 'COUNT'})
        n1 = len(arm.data.bones); c1 = sum(len(pb.constraints) for pb in arm.pose.bones)
        to_mode(arm, 'EDIT')
        allb = {b.name for b in arm.data.edit_bones}
        last_ctrl = sorted([b for b in arm.data.edit_bones if not b.use_deform], key=lambda b: b.head.z)[-1].name
        select_edit(arm, allb, active=last_ctrl)
        r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, 'units': 'COUNT', 'action': action})
        to_mode(arm, 'OBJECT')
        res[action] = dict(result=str(r), bones_after_first=n1, cons_after_first=c1, bones_after_second=len(arm.data.bones),
                           cons_after_second=sum(len(pb.constraints) for pb in arm.pose.bones),
                           controls_with_bendy_flag=[b.name for b in arm.data.bones if not b.use_deform and b.bbone_segments > 1][:6])
    return res


# ---------------------------------------------------------------- E6
def e6():
    arm = openf("straight6")
    V0s = [orig_verts(m) for m in meshes()]
    heads0 = {b.name: b.head_local.copy() for b in arm.data.bones}
    r = convert(arm, names={"Tail.003", "Tail.004"}, **{**BASE, 'units': 'ALL'})
    rm = rest_move(V0s)
    b5 = arm.data.bones.get("Tail.005")
    t2 = arm.data.bones.get("Tail.002")
    unit = [b for b in arm.data.bones if b.bbone_segments > 1][0]
    return dict(result=str(r), rest_move_m=rm, bones=sorted(b.name for b in arm.data.bones),
                tail005_parent=b5.parent.name if b5 and b5.parent else None,
                tail005_head_moved_m=(b5.head_local - heads0["Tail.005"]).length if b5 else None,
                first_control_parent=[b.parent.name if b.parent else None for b in arm.data.bones if b.name.startswith("Tail.ctrl")][:1],
                unit_head_to_tail002_tail_m=(unit.head_local - t2.tail_local).length if t2 else None,
                groups=sorted(g.name for g in meshes()[0].vertex_groups))


# ---------------------------------------------------------------- E7
def e7():
    arm = openf("straight6")
    to_mode(arm, 'POSE')
    for pb in arm.pose.bones:
        pb.select = pb.name == "Tail.004"
    arm.data.bones.active = arm.data.bones["Tail.004"]
    r1 = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, 'action': 'AUTO'})
    s1 = dict(mode=arm.mode, bones=len(arm.data.bones), active=arm.data.bones.active.name if arm.data.bones.active else None,
              new=[(b.name, b.parent.name if b.parent else None, b.use_connect) for b in arm.data.bones if b.name not in {"Tail.%03d" % i for i in range(1, 7)}])
    r2 = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, 'action': 'AUTO'})
    s2 = dict(mode=arm.mode, bones=len(arm.data.bones), active=arm.data.bones.active.name if arm.data.bones.active else None,
              bendy=[(b.name, b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else None,
                      b.bbone_custom_handle_end.name if b.bbone_custom_handle_end else None) for b in arm.data.bones if b.bbone_segments > 1])
    return dict(r1=str(r1), after_first=s1, r2=str(r2), after_second=s2)


# ---------------------------------------------------------------- E8
def e8():
    res = {}
    for label, pick in (("middle shared control only", 1), ("root control only", 0)):
        arm = openf("straight6")
        V0s = [orig_verts(m) for m in meshes()]
        convert(arm, **{**BASE, 'units': 'COUNT'})
        to_mode(arm, 'EDIT')
        ctrls = sorted([b for b in arm.data.edit_bones if not b.use_deform], key=lambda b: b.head.z)
        name = ctrls[pick].name
        select_edit(arm, {name}, active=name)
        r = bpy.ops.armature.bfa_quick_bendy_remove('EXEC_DEFAULT', True)
        to_mode(arm, 'OBJECT')
        res[label] = dict(selected=name, result=str(r), bones=sorted(b.name for b in arm.data.bones),
                          bendy_left=len([b for b in arm.data.bones if b.bbone_segments > 1]), rest_move_m=rest_move(V0s),
                          groups=sorted(g.name for g in meshes()[0].vertex_groups))
    return res


# ---------------------------------------------------------------- E9
def e9():
    arm = openf("straight6")
    to_mode(arm, 'EDIT')
    select_edit(arm, {b.name for b in arm.data.edit_bones})          # edit selection: all six
    to_mode(arm, 'POSE')
    for pb in arm.pose.bones:
        pb.select = pb.name in ("Tail.005", "Tail.006")                # pose selection: the last two
    arm.data.bones.active = arm.data.bones["Tail.006"]
    r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, 'units': 'PER_BONE', 'action': 'CONVERT'})
    left = sorted(n for n in ("Tail.%03d" % i for i in range(1, 7)) if n in arm.data.bones)
    return dict(result=str(r), pose_selected=["Tail.005", "Tail.006"], plain_bones_left=left,
                bendy=len([b for b in arm.data.bones if b.bbone_segments > 1]))


# ---------------------------------------------------------------- E10
def e10():
    rows = {}
    for L in (0.25, 0.5, 1.0, 3.0):
        rows[str(L)] = [recipe.auto_segments(L, r) for r in (0.02, 0.05, 0.1, 0.25)] + [recipe.auto_segments(L, 0.0)]
    return rows


for k, f in (("E1", e1), ("E2", e2), ("E3", e3), ("E4", e4), ("E5", e5), ("E6", e6), ("E7", e7), ("E8", e8), ("E9", e9), ("E10", e10)):
    run(f, k)
os.makedirs(os.path.join(REV, "results"), exist_ok=True)
with open(os.path.join(REV, "results", "r_edges_%s.json" % which), "w") as fh:
    json.dump(OUT, fh, indent=1, default=str)
print("DONE")
