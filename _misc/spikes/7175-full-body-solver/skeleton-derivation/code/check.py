# Independent check: can the derived puppet skeleton represent the rig's poses?
# Run: bforartists -b <file> --python check.py -- --armature <object name> --skeleton <skeleton.json> --out <folder>
# It poses the rig (>= 20 poses), reads the evaluated matrices of every bone named in the skeleton, fits the
# puppet skeleton to them as a rigid tree (joint rotations only, fixed offsets, free root) and reports leftover
# errors. It reads only skeleton.json from the derivation. It shares no code with derive.py.
import sys, os, json, time, math, argparse
import numpy as np
import bpy
from mathutils import Matrix, Euler

N_RANDOM = 24
SEED = 777
ROT_LEVELS = (0.1, 0.2, 0.35)       # rad, per axis, per pose one level (an IK limb cannot follow more)
LOC_AMP = 0.02                       # fraction of height, only for IK targets / parentless bones
BONE_PROB = 0.4
MAX_ACTION_FRAMES = 8


def log(*a):
    print("[check]", *a, flush=True)


def apply(M, p):
    return np.einsum('...ij,...j->...i', M[..., :3, :3], p) + M[..., :3, 3]


def rigid_from_points(A, B):
    """rotation R and translation t with B ~ R A + t (Kabsch)"""
    ca, cb = A.mean(0), B.mean(0)
    H = (A - ca).T @ (B - cb)
    U, _, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    D = np.diag([1, 1, d])
    R = Vt.T @ D @ U.T
    return R, cb - R @ ca


def rot_about(A, B, pivot_a, pivot_b):
    """rotation Q minimising |Q (A - pivot_a) - (B - pivot_b)|"""
    a = A - pivot_a
    b = B - pivot_b
    H = a.T @ b
    U, _, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    return Vt.T @ np.diag([1, 1, d]) @ U.T


def polar(M3):
    U, _, Vt = np.linalg.svd(M3)
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, 2] *= -1
        R = U @ Vt
    return R


def angle_between(R1, R2):
    R = R1.T @ R2
    c = np.clip((np.trace(R) - 1) / 2, -1, 1)
    return math.degrees(math.acos(c))


def quat_to_mat(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


# --------------------------------------------------------------------------------------------
def bound_meshes(arm_obj):
    out = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        if any(m.type == 'ARMATURE' and m.object == arm_obj for m in ob.modifiers):
            out.append((ob, 'mod'))
        elif ob.parent == arm_obj and ob.parent_type == 'BONE' and ob.parent_bone:
            out.append((ob, 'bone'))
    return out


def collect_mesh(arm_obj, bidx):
    K = 6
    V, WI, WW, MID = [], [], [], []
    names = []
    for mi, (ob, mode) in enumerate(bound_meshes(arm_obj)):
        me = ob.data
        nv = len(me.vertices)
        if not nv:
            continue
        co = np.empty(nv * 3)
        me.vertices.foreach_get('co', co)
        W = np.array(ob.matrix_world)
        V.append(co.reshape(nv, 3) @ W[:3, :3].T + W[:3, 3])
        wi = -np.ones((nv, K), dtype=np.int32)
        wv = np.zeros((nv, K))
        if mode == 'bone':
            b = bidx.get(ob.parent_bone, -1)
            wi[:, 0] = b
            wv[:, 0] = 1.0 if b >= 0 else 0.0
        else:
            gm = {vg.index: bidx.get(vg.name, -1) for vg in ob.vertex_groups}
            for v in me.vertices:
                it = [(g.weight, gm.get(g.group, -1)) for g in v.groups]
                it = sorted([(w, b) for w, b in it if b >= 0 and w > 1e-4], reverse=True)[:K]
                s = sum(w for w, _ in it)
                for k, (w, b) in enumerate(it):
                    wi[v.index, k] = b
                    wv[v.index, k] = w / s
        WI.append(wi)
        WW.append(wv)
        MID.append(np.full(nv, mi))
        names.append(ob.name)
    if not V:
        return None
    return np.concatenate(V), np.concatenate(WI), np.concatenate(WW), np.concatenate(MID), names


# --------------------------------------------------------------------------------------------
def main():
    argv = sys.argv
    argv = argv[argv.index('--') + 1:] if '--' in argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--armature', required=True)
    ap.add_argument('--skeleton', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--poses', type=int, default=N_RANDOM)
    a = ap.parse_args(argv)
    t0 = time.time()
    arm_obj = bpy.data.objects[a.armature]
    sk = json.load(open(a.skeleton))
    os.makedirs(a.out, exist_ok=True)
    arm = arm_obj.data
    names = [b.name for b in arm.bones]
    bidx = {n: i for i, n in enumerate(names)}
    Wm = np.array(arm_obj.matrix_world)
    nb = len(names)
    rest = np.array([Wm @ np.array(b.matrix_local) for b in arm.bones])
    head = np.array([apply(Wm, np.array(b.head_local)) for b in arm.bones])
    tail = np.array([apply(Wm, np.array(b.tail_local)) for b in arm.bones])
    L = np.maximum(np.linalg.norm(tail - head, axis=1), 1e-6)[:, None]
    pts = np.stack([head, tail, head + 0.35 * L * rest[:, :3, 0], head + 0.35 * L * rest[:, :3, 2]], 1)  # (nb,4,3)
    restinv = np.linalg.inv(rest)

    mesh = collect_mesh(arm_obj, bidx)
    if mesh is None:
        raise SystemExit("no bound meshes")
    verts, WI, WW, MID, mnames = mesh
    height = float((verts.max(0) - verts.min(0)).max())
    log("height", round(height, 4), "verts", len(verts))

    J = sk['joints']
    nj = len(J)
    b2j = -np.ones(nb, dtype=int)         # bone -> joint (members)
    member = [[] for _ in range(nj)]
    for j in J:
        for b in j['bones']:
            if b['name'] in bidx:
                b2j[bidx[b['name']]] = j['id']
                member[j['id']].append(bidx[b['name']])
    att = b2j.copy()                       # bone -> joint including ignored (attached)
    ign = []
    for ig in sk['ignored']:
        if ig['bone'] in bidx:
            att[bidx[ig['bone']]] = ig['attached_to']
            ign.append(bidx[ig['bone']])
    F = np.zeros((nj, 4, 4))
    for j in J:
        F[j['id']] = np.eye(4)
        F[j['id']][:3, :3] = quat_to_mat(j['rest_quat_wxyz'])
        F[j['id']][:3, 3] = j['pivot_world']
    parent = [j['parent'] for j in J]
    order = []
    seen = set()

    def visit(i):
        if i in seen:
            return
        if parent[i] >= 0:
            visit(parent[i])
        seen.add(i)
        order.append(i)
    for i in range(nj):
        visit(i)
    root = [i for i in range(nj) if parent[i] < 0][0]
    # fixed local offsets
    O = np.zeros((nj, 4, 4))
    for i in range(nj):
        O[i] = np.linalg.inv(F[parent[i]]) @ F[i] if parent[i] >= 0 else F[i]

    # ---- posing
    ob = arm_obj
    hidden = []
    keep = set()
    p = ob
    while p:
        keep.add(p)
        p = p.parent
    for o in bpy.data.objects:
        if o not in keep and not o.hide_viewport:
            o.hide_viewport = True
            hidden.append(o)
    evals = 0

    def read():
        nonlocal evals
        bpy.context.view_layer.update()
        bpy.context.view_layer.update()
        evals += 2
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return np.array([Wm @ np.array(pb.matrix) for pb in ev.pose.bones])

    start = read()
    saved = [(pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(),
              tuple(pb.rotation_axis_angle), pb.scale.copy()) for pb in ob.pose.bones]
    ad = ob.animation_data
    action = ad.action if ad else None
    use_nla = ad.use_nla if ad else None
    scene = bpy.context.scene
    frame0 = scene.frame_current
    poses = []
    kinds = []
    try:
        if action is not None:
            fs, fe = action.frame_range
            fr = np.unique(np.round(np.linspace(fs, fe, MAX_ACTION_FRAMES)).astype(int))
            for f in fr:
                scene.frame_set(int(f))
                poses.append(read())
                kinds.append('action frame %d' % f)
            scene.frame_set(frame0)
        if ad:
            ad.action = None
            ad.use_nla = False
        movers = set()
        for pb in ob.pose.bones:
            if pb.parent is None:
                movers.add(pb.name)
            for c in pb.constraints:
                if c.type == 'IK':
                    if getattr(c, 'target', None) == ob and c.subtarget:
                        movers.add(c.subtarget)
                    if getattr(c, 'pole_target', None) == ob and c.pole_subtarget:
                        movers.add(c.pole_subtarget)
        # only bones an animator can see are posed (hidden ones are rig internals)
        stage = next((p['stage'] for p in (sk.get('posing') or []) if p.get('primary')), 'visible')
        vis = set()
        if stage == 'visible':
            for b in arm.bones:
                if b.hide:
                    continue
                cols = list(getattr(b, 'collections', []))
                if cols and not any(getattr(c, 'is_visible_effectively', c.is_visible) for c in cols):
                    continue
                vis.add(b.name)
        elif stage == 'free':
            dr = set()
            for pb in ob.pose.bones:
                if any((not c.mute) and c.influence > 0 and not c.type.startswith('LIMIT') for c in pb.constraints):
                    dr.add(pb.name)
            if ob.animation_data:
                for fc in ob.animation_data.drivers:
                    if fc.data_path.startswith('pose.bones["'):
                        dr.add(fc.data_path[len('pose.bones["'):].split('"]')[0])
            vis = set(n for n in names if n not in dr)
        if len(vis) < 3:
            vis = set(names)
        log("posing stage", stage)
        log("posable bones", len(vis), "of", nb)
        rng = np.random.default_rng(SEED)
        s = float(np.cbrt(abs(np.linalg.det(Wm[:3, :3])))) or 1.0
        for k in range(a.poses):
            for pb in ob.pose.bones:
                pb.location = (0, 0, 0)
                pb.rotation_quaternion = (1, 0, 0, 0)
                pb.rotation_euler = (0, 0, 0)
                pb.rotation_axis_angle = (0, 0, 1, 0)
                pb.scale = (1, 1, 1)
            amp = ROT_LEVELS[k % len(ROT_LEVELS)]
            for pb in ob.pose.bones:
                if pb.name not in vis or rng.random() > BONE_PROB:
                    continue
                e = rng.uniform(-amp, amp, 3)
                lk = pb.lock_rotation
                e = [0.0 if lk[i] else e[i] for i in range(3)]
                if pb.rotation_mode == 'QUATERNION':
                    pb.rotation_quaternion = Euler(tuple(e)).to_quaternion()
                elif pb.rotation_mode == 'AXIS_ANGLE':
                    ax, an = Euler(tuple(e)).to_quaternion().to_axis_angle()
                    pb.rotation_axis_angle = (an, ax.x, ax.y, ax.z)
                else:
                    pb.rotation_euler = Euler(tuple(e), pb.rotation_mode)
                if pb.name in movers and rng.random() < 0.7:
                    d = rng.uniform(-LOC_AMP, LOC_AMP, 3) * height / s
                    ll = pb.lock_location
                    pb.location = tuple(0.0 if ll[i] else d[i] for i in range(3))
            poses.append(read())
            kinds.append('random %d (amp %.2f rad)' % (k, amp))
    finally:
        for pb, sv in zip(ob.pose.bones, saved):
            pb.location, pb.rotation_quaternion, pb.rotation_euler = sv[0], sv[1], sv[2]
            pb.rotation_axis_angle, pb.scale = sv[3], sv[4]
        if ad:
            ad.action = action
            ad.use_nla = use_nla
        scene.frame_set(frame0)
        for o in hidden:
            o.hide_viewport = False
        end = read()
        restore_err = float(np.abs(end - start).max())
    log("poses", len(poses), "evaluations", evals, "restore error", restore_err)

    P_ = np.array(poses)                                   # (N,nb,4,4)
    S = np.einsum('nbij,bjk->nbik', P_, restinv)           # target skin matrices (world)
    N = len(poses)
    if os.environ.get('PSK_DUMP'):
        np.savez_compressed(os.path.join(a.out, 'check_poses.npz'), S=S, names=np.array(names), head=head, tail=tail)

    # ---- fit
    Kfit = np.zeros((N, nj, 4, 4))                         # fitted skin matrices (rest world -> posed world)
    pos_err = [[] for _ in range(nj)]                      # per pose max over member probe points
    rot_err = [[] for _ in range(nj)]
    piv_err = [[] for _ in range(nj)]
    for i in range(N):
        T = np.zeros((nj, 4, 4))
        for jj in order:
            mem = member[jj]
            if not mem:
                T[jj] = T[parent[jj]] @ O[jj] if parent[jj] >= 0 else F[jj]
                Kfit[i, jj] = T[jj] @ np.linalg.inv(F[jj])
                continue
            A = pts[mem].reshape(-1, 3)
            B = apply(S[i][mem][:, None], pts[mem]).reshape(-1, 3)
            if parent[jj] < 0:
                R, t = rigid_from_points(A, B)
                K = np.eye(4)
                K[:3, :3] = R
                K[:3, 3] = t
            else:
                Tp = T[parent[jj]] @ O[jj]
                o_pose = Tp[:3, 3]
                piv0 = F[jj][:3, 3]
                Q = rot_about(A, B, piv0, o_pose)
                K = np.eye(4)
                K[:3, :3] = Q
                K[:3, 3] = o_pose - Q @ piv0
            Kfit[i, jj] = K
            T[jj] = K @ F[jj]
        # errors
        for jj in range(nj):
            mem = member[jj]
            if not mem:
                continue
            fitp = apply(Kfit[i, jj], pts[mem])
            tgt = apply(S[i][mem][:, None], pts[mem])
            pos_err[jj].append(float(np.linalg.norm(fitp - tgt, axis=-1).max()) / height)
            main = bidx.get(J[jj]['main_bone'], mem[0])
            rot_err[jj].append(angle_between(polar(Kfit[i, jj][:3, :3]), polar(S[i][main][:3, :3])))
            piv = F[jj][:3, 3]
            piv_err[jj].append(float(np.linalg.norm(apply(Kfit[i, jj], piv) - apply(S[i][main], piv))) / height)
    # ignored bones: how far do they stray from the joint they were attached to
    ign_err = []
    for b in ign:
        jj = att[b]
        e = max(float(np.linalg.norm(apply(Kfit[i, jj], pts[b]) - apply(S[i][b], pts[b]), axis=-1).max()) / height
                for i in range(N))
        ign_err.append((names[b], e))

    # ---- re-skin
    wi = WI
    nv = len(verts)
    jw = np.where(wi >= 0, att[np.maximum(wi, 0)], -1)    # joint per weight slot
    err_max = np.zeros(nv)
    err_sum = np.zeros(nv)
    worst = (0.0, -1, -1)
    vpose_max = []
    for i in range(N):
        vt = np.zeros((nv, 3))
        vf = np.zeros((nv, 3))
        for k in range(wi.shape[1]):
            m = wi[:, k] >= 0
            if not m.any():
                continue
            b = wi[m, k]
            w = WW[m, k][:, None]
            vt[m] += w * apply(S[i][b], verts[m])
            j = jw[m, k]
            ok = j >= 0
            vv = apply(Kfit[i][np.maximum(j, 0)], verts[m])
            vv = np.where(ok[:, None], vv, apply(S[i][b], verts[m]))
            vf[m] += w * vv
        e = np.linalg.norm(vt - vf, axis=1) / height
        vpose_max.append(float(e.max()))
        err_max = np.maximum(err_max, e)
        err_sum += e
        if e.max() > worst[0]:
            worst = (float(e.max()), int(e.argmax()), i)
    mean_e = err_sum / N
    # per joint dominant vertices: where is the worst error
    dom = np.where(wi[:, 0] >= 0, att[np.maximum(wi[:, 0], 0)], -1)
    vj = []
    for jj in range(nj):
        m = dom == jj
        vj.append(dict(joint=jj, name=J[jj]['main_bone'], verts=int(m.sum()),
                       max_pct=100 * float(err_max[m].max()) if m.any() else 0.0,
                       mean_pct=100 * float(mean_e[m].mean()) if m.any() else 0.0))
    rows = []
    for jj in range(nj):
        if not pos_err[jj]:
            continue
        rows.append(dict(joint=jj, name=J[jj]['main_bone'], kind=J[jj].get('kind'), bones=len(member[jj]),
                         pos_max_pct=100 * max(pos_err[jj]), pos_mean_pct=100 * float(np.mean(pos_err[jj])),
                         pivot_max_pct=100 * max(piv_err[jj]), rot_max_deg=max(rot_err[jj]),
                         rot_mean_deg=float(np.mean(rot_err[jj])),
                         pos_err_by_pose_pct=[round(100 * x, 3) for x in pos_err[jj]],
                         flagged_nonrigid=not J[jj]['rigid']))
    allpos = np.array([r['pos_max_pct'] for r in rows])
    summary = dict(armature=a.armature, poses=len(poses), pose_kinds=kinds, evaluations=evals,
                   restore_error_world_units=restore_err, seconds=round(time.time() - t0, 2), height=height,
                   joints=nj, joints_pos_err_median_pct=float(np.median(allpos)),
                   joints_pos_err_p90_pct=float(np.percentile(allpos, 90)), joints_pos_err_max_pct=float(allpos.max()),
                   joints_over_1pct=int((allpos > 1).sum()), joints_over_3pct=int((allpos > 3).sum()),
                   rot_err_median_deg=float(np.median([r['rot_max_deg'] for r in rows])),
                   rot_err_max_deg=float(max(r['rot_max_deg'] for r in rows)),
                   mesh_vertices=int(nv), vertex_err_max_pct=100 * worst[0],
                   vertex_err_p99_pct=100 * float(np.percentile(err_max, 99)),
                   vertex_err_mean_pct=100 * float(mean_e.mean()),
                   worst_vertex=dict(index=worst[1], pose=worst[2],
                                     joint=int(dom[worst[1]]) if worst[1] >= 0 else -1,
                                     joint_name=J[int(dom[worst[1]])]['main_bone'] if worst[1] >= 0 and dom[worst[1]] >= 0 else None),
                   ignored_bones_max_stray_pct=100 * max([e for _, e in ign_err] + [0.0]))
    # by pose group (action frames / each random amplitude level)
    groups = {}
    for i, kd in enumerate(kinds):
        g = 'action' if kd.startswith('action') else 'random amp ' + kd.split('amp ')[1].rstrip(' rad)')
        groups.setdefault(g, []).append(i)
    by_group = {}
    for g, idx in groups.items():
        mx = [100 * max(pos_err[jj][i] for i in idx) for jj in range(nj) if pos_err[jj]]
        by_group[g] = dict(poses=len(idx), joint_pos_err_median_pct=float(np.median(mx)),
                           joint_pos_err_max_pct=float(max(mx)), joints_over_1pct=int(sum(x > 1 for x in mx)))
    summary['by_pose_group'] = by_group
    worst_per_pose = [100 * max(pos_err[jj][i] for jj in range(nj) if pos_err[jj]) for i in range(N)]
    summary['pose_worst_joint_err_pct'] = [round(x, 2) for x in worst_per_pose]
    summary['poses_with_any_joint_over_1pct'] = int(sum(x > 1 for x in worst_per_pose))
    summary['poses_with_any_joint_over_3pct'] = int(sum(x > 3 for x in worst_per_pose))
    summary['median_pose_worst_joint_err_pct'] = float(np.median(worst_per_pose))
    med_joint = [100 * float(np.median(pos_err[jj])) for jj in range(nj) if pos_err[jj]]
    summary['joint_err_median_over_poses__median_over_joints_pct'] = float(np.median(med_joint))
    summary['joint_err_median_over_poses__max_over_joints_pct'] = float(max(med_joint))
    summary['joints_median_err_over_1pct'] = int(sum(x > 1 for x in med_joint))
    # vertex error per pose (max over vertices)
    summary['vertex_err_max_by_pose_pct'] = [round(100 * float(x), 2) for x in vpose_max]
    summary['vertex_err_median_pose_max_pct'] = float(100 * np.median(vpose_max))
    out = dict(summary=summary, joints=rows, vertex_error_by_joint=vj,
               ignored_stray=[dict(bone=n, max_pct=100 * e) for n, e in ign_err])
    json.dump(out, open(os.path.join(a.out, 'check.json'), 'w'), indent=1)
    lines = ["check for %s: %d poses, %d joints, height %.3f" % (a.armature, len(poses), nj, height)]
    for k in ('joints_pos_err_median_pct', 'joints_pos_err_p90_pct', 'joints_pos_err_max_pct', 'joints_over_1pct',
              'joints_over_3pct', 'rot_err_median_deg', 'rot_err_max_deg', 'vertex_err_max_pct',
              'vertex_err_p99_pct', 'vertex_err_mean_pct', 'ignored_bones_max_stray_pct', 'evaluations',
              'restore_error_world_units', 'seconds'):
        lines.append("  %-30s %s" % (k, round(summary[k], 4) if isinstance(summary[k], float) else summary[k]))
    lines.append("  worst vertex: %s" % summary['worst_vertex'])
    for g, v in by_group.items():
        lines.append("  group %-18s %s" % (g, v))
    for k in ('median_pose_worst_joint_err_pct', 'poses_with_any_joint_over_1pct', 'poses_with_any_joint_over_3pct',
              'joint_err_median_over_poses__median_over_joints_pct', 'joint_err_median_over_poses__max_over_joints_pct',
              'joints_median_err_over_1pct', 'vertex_err_median_pose_max_pct'):
        lines.append("  %-52s %s" % (k, round(summary[k], 3) if isinstance(summary[k], float) else summary[k]))
    lines.append("  worst-joint error per pose (%% h): %s" % summary['pose_worst_joint_err_pct'])
    lines.append("joint, kind, bones, pos err max/mean (%% height), pivot err max, rot err max/mean (deg), flagged non-rigid")
    for r in sorted(rows, key=lambda r: -r['pos_max_pct']):
        lines.append("  [%d] %-26s %-6s %2d  %6.2f %6.2f   %6.2f   %6.1f %6.1f   %s" % (
            r['joint'], r['name'], r['kind'], r['bones'], r['pos_max_pct'], r['pos_mean_pct'], r['pivot_max_pct'],
            r['rot_max_deg'], r['rot_mean_deg'], 'NR' if r['flagged_nonrigid'] else ''))
    open(os.path.join(a.out, 'check.txt'), 'w').write('\n'.join(lines) + '\n')
    log("done", json.dumps({k: summary[k] for k in ('joints_pos_err_median_pct', 'joints_pos_err_max_pct',
                                                      'vertex_err_max_pct', 'vertex_err_p99_pct', 'seconds')}))


if __name__ == '__main__':
    main()
