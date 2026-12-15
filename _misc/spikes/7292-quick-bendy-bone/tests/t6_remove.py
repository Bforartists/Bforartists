"""T6 remove: convert, then Remove Quick Bendy Bone: plain chain back, mesh still bound, rest pose unchanged, no leftovers.
Compared with the original file: bone head/tail positions (nearest original bone), connected chain, vertex groups = bone names,
constraints, bone collections, shape object. Also a bent pose of the plain result vs the original plain chain (same bend).
Run: run_bfa.sh - tests/t6_remove.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
out = {}
BASE = dict(units='ALL', unit_count=3, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT')


def state(arm, meshes):
    bpy.context.view_layer.update()
    to_mode(arm, 'OBJECT')
    return dict(bones=[(b.name, tuple(round(x, 5) for x in b.head_local), tuple(round(x, 5) for x in b.tail_local), b.parent.name if b.parent else None, b.use_connect, b.bbone_segments)
                       for b in arm.data.bones],
                cons=sum(len(pb.constraints) for pb in arm.pose.bones), colls=[c.name for c in arm.data.collections_all],
                groups={m.name: sorted(g.name for g in m.vertex_groups) for m in meshes}, objects=sorted(o.name for o in bpy.data.objects))


def case(fix, cfg, label, remove_sel=None, pose_check=True):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
    arm = bpy.data.objects["Rig"]
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    V0s = [orig_verts(m) for m in meshes]
    s0 = state(arm, meshes)
    chain_sel = {b.name for b in arm.data.bones if b.name != 'chest'}
    convert(arm, names=chain_sel, **{**BASE, **cfg})
    s1 = state(arm, meshes)
    to_mode(arm, 'EDIT')
    if remove_sel is None:
        select_edit(arm, {b.name for b in arm.data.edit_bones if b.bbone_segments > 1})
    else:
        select_edit(arm, remove_sel(arm))
    r = bpy.ops.armature.bfa_quick_bendy_remove('EXEC_DEFAULT', True)
    to_mode(arm, 'OBJECT')
    s2 = state(arm, meshes)
    res = dict(label=label, result=str(r), bones_before=len(s0['bones']), bones_converted=len(s1['bones']), bones_after_remove=len(s2['bones']),
               constraints_after=s2['cons'], collections_after=s2['colls'], objects_before=s0['objects'], objects_after=s2['objects'])
    # positions: every restored bone must start and end where an original joint is (joint set comparison)
    def joints(s):
        return {tuple(h) for (_, h, t, *_r) in s['bones']} | {tuple(t) for (_, h, t, *_r) in s['bones']}
    oj = np.array(sorted(joints(s0))); nj = np.array(sorted(joints(s2)))
    res['max_distance_of_new_joint_to_an_original_joint_m'] = float(max(np.linalg.norm(oj - j, axis=1).min() for j in nj)) if len(nj) else 0.0
    res['connected_after'] = [(b[0], b[3], b[4]) for b in s2['bones'] if b[0] != 'chest'][:12]
    # groups equal bone names for every mesh
    names = sorted(b[0] for b in s2['bones'])
    res['groups_after'] = s2['groups']
    res['all_groups_are_bones'] = all(set(g) <= set(names) for g in s2['groups'].values())
    V = [eval_verts(m) for m in meshes]
    res['rest_disp_after_m'] = max(float(np.abs(v - v0).max()) for v, v0 in zip(V, V0s))
    # bent pose of the result vs the same bend on the original chain
    if pose_check:
        tube = bpy.data.objects["Tube"]
        order = [b.name for b in sorted(arm.data.bones, key=lambda b: b.head_local.z)]
        bend_plain(arm, order, math.radians(60))
        Vr = eval_verts(tube)
        bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
        a0 = bpy.data.objects["Rig"]; t0 = bpy.data.objects["Tube"]
        bend_plain(a0, [b.name for b in sorted(a0.data.bones, key=lambda b: b.head_local.z)], math.radians(60))
        Vo = eval_verts(t0)
        res['bent_pose_max_diff_vs_original_chain_m'] = float(np.abs(Vr - Vo).max())
    out[label] = res
    print(label, {k: v for k, v in res.items() if k not in ('objects_before', 'objects_after')})
    return res

case("straight6", dict(units='ALL'), "straight6 one unit then remove", pose_check=False)
case("straight6", dict(units='PER_BONE'), "straight6 per bone then remove")
case("s12", dict(units='COUNT', unit_count=3), "s12 3 units then remove all", pose_check=False)
case("s12", dict(units='COUNT', unit_count=3), "s12 3 units, remove only the middle unit", pose_check=False,
     remove_sel=lambda a: {sorted([b for b in a.data.edit_bones if b.bbone_segments > 1], key=lambda b: b.head.z)[1].name})
case("arms", dict(units='ALL'), "arms one unit per arm then remove (both sides)", pose_check=False)
case("branch", dict(units='ALL'), "branch: trunk and branch then remove", pose_check=False)
save_json("t6_remove.json", out)
