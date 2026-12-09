# Puppet skeleton derivation (research spike).
# Run: bforartists -b <file> --python derive.py -- --armature <object name> --out <folder>
# No bone-name patterns and no add-on specific code are used to decide the structure.
# Names are used only (a) to look bones up and (b) as labels in the output.
import sys, os, json, time, math, argparse
import numpy as np
import bpy
from mathutils import Matrix, Euler, Quaternion

VERSION = "derive-1"

# ----------------------------------------------------------------------------------------------
# thresholds (fractions of character height unless noted)
P = dict(
    n_poses=40,            # poses used for measuring
    pct=85,                # percentile over poses used instead of max (IK stretch in some poses)
    rot_amp=0.5,           # rad, per axis, uniform
    loc_amp=0.01,          # fraction of height
    pose_prob=0.6,         # chance that a given bone is nudged in a pose
    seed=20240607,
    rigid_pos=0.002,       # two bones are "one rigid body" below this displacement
    rigid_ang=math.radians(1.5),
    pivot_tol=0.002,       # a joint pivot must stay fixed in the parent frame within this
    pivot_tol2=0.0075,     # looser fallback
    twist_swing=0.06,      # rad: relative swing below this = twist-only
    twist_min=0.02,
    twist_mass=0.03,       # a twist-only piece lighter than this share of the surface is a twist bone
    helper_mass=0.006,     # area share below which a contained leaf is a helper
    contain_lat=0.75,      # lateral distance allowed, in parent lengths
    contain_t_hi=1.1,
    contain_t_lo=-0.25,
    fan_count=7,           # this many small leaf children = a fan (feathers, hair)
    fan_mass=0.004,
    min_mass_free=0.0015,  # a lone small chain below this is ignored
    mass_eps=1e-5,
    zero_mass=1e-4,        # subtree area share below this = controls nothing
    informative=0.005,     # relative motion (fraction of height) a stage needs to say anything about a pair
    min_moved=0.6,         # a posing stage must move this share of the surface
)


if os.environ.get('PSK_OVERRIDE'):      # only for the variant experiments in the report
    P.update(json.loads(os.environ['PSK_OVERRIDE']))


def log(*a):
    print("[derive]", *a, flush=True)


# ----------------------------------------------------------------------------------------------
# rotation helpers (batched)
def rotvec(R):
    tr = R[..., 0, 0] + R[..., 1, 1] + R[..., 2, 2]
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0],
                        R[..., 1, 0] - R[..., 0, 1]], -1)
    s = np.linalg.norm(v, axis=-1)
    ang = np.arctan2(s, 0.5 * (tr - 1.0))
    k = np.where(s > 1e-9, ang / np.maximum(s, 1e-12), 1.0)
    return v * k[..., None]


def inv_rigid(M):
    """inverse of 4x4 affine matrices (skin matrices may carry scale, e.g. stretch-to bones)"""
    return np.linalg.inv(M)


def polar_rot(M3):
    """nearest rotation of 3x3 matrices (drops scale/shear)"""
    U, _, Vt = np.linalg.svd(M3)
    R = U @ Vt
    d = np.linalg.det(R)
    U2 = U.copy()
    U2[..., :, 2] *= np.where(d < 0, -1.0, 1.0)[..., None]
    return U2 @ Vt


def apply(M, p):
    return np.einsum('...ij,...j->...i', M[..., :3, :3], p) + M[..., :3, 3]


def seg_dist(p, a, b):
    ab = b - a
    L2 = float(ab @ ab)
    if L2 < 1e-18:
        return float(np.linalg.norm(p - a)), 0.0
    t = float((p - a) @ ab) / L2
    q = a + np.clip(t, 0, 1) * ab
    return float(np.linalg.norm(p - q)), t


# ----------------------------------------------------------------------------------------------
class Rig:
    pass


def find_bound_meshes(arm_obj):
    out = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.data is None:
            continue
        mode = None
        for m in ob.modifiers:
            if m.type == 'ARMATURE' and m.object == arm_obj:
                mode = 'modifier'
        if mode is None and ob.parent == arm_obj and ob.parent_type == 'BONE' and ob.parent_bone:
            mode = 'bone'
        if mode is None and ob.parent == arm_obj and ob.parent_type == 'OBJECT':
            # armature parent with vertex groups matching bones only when the modifier is missing:
            # ignore, it does not deform.
            pass
        if mode:
            out.append((ob, mode))
    return out


def collect_binding(arm_obj, bone_index):
    """returns verts (V,3) world rest, area (V,), widx (V,K) int, w (V,K) float, mesh_id (V,)"""
    K = 6
    verts, areas, widx, ww, mids = [], [], [], [], []
    infos = []
    for mi, (ob, mode) in enumerate(find_bound_meshes(arm_obj)):
        me = ob.data
        nv = len(me.vertices)
        if nv == 0:
            continue
        co = np.empty(nv * 3, dtype=np.float64)
        me.vertices.foreach_get('co', co)
        co = co.reshape(nv, 3)
        W = np.array(ob.matrix_world)
        cow = co @ W[:3, :3].T + W[:3, 3]
        # area per vertex
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        area = np.zeros(nv)
        if nt:
            tv = np.empty(nt * 3, dtype=np.int32)
            me.loop_triangles.foreach_get('vertices', tv)
            tv = tv.reshape(nt, 3)
            a, b, c = cow[tv[:, 0]], cow[tv[:, 1]], cow[tv[:, 2]]
            ta = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
            for k in range(3):
                np.add.at(area, tv[:, k], ta / 3.0)
        if area.sum() <= 0:
            area[:] = 1.0 / nv
        wi = -np.ones((nv, K), dtype=np.int32)
        wv = np.zeros((nv, K))
        if mode == 'bone':
            bi = bone_index.get(ob.parent_bone, -1)
            if bi >= 0:
                wi[:, 0] = bi
                wv[:, 0] = 1.0
        else:
            gmap = {}
            for vg in ob.vertex_groups:
                gmap[vg.index] = bone_index.get(vg.name, -1)
            for v in me.vertices:
                items = [(g.weight, gmap.get(g.group, -1)) for g in v.groups]
                items = [(w, b) for (w, b) in items if b >= 0 and w > 1e-4]
                if not items:
                    continue
                items.sort(reverse=True)
                items = items[:K]
                s = sum(w for w, _ in items)
                for k, (w, b) in enumerate(items):
                    wi[v.index, k] = b
                    wv[v.index, k] = w / s
        verts.append(cow)
        areas.append(area)
        widx.append(wi)
        ww.append(wv)
        mids.append(np.full(nv, mi))
        infos.append(dict(object=ob.name, mode=mode, vertices=nv,
                          weighted=int((wi[:, 0] >= 0).sum())))
    if not verts:
        return None
    return dict(verts=np.concatenate(verts), area=np.concatenate(areas),
                widx=np.concatenate(widx), w=np.concatenate(ww),
                mesh=np.concatenate(mids), meshes=infos)


# ----------------------------------------------------------------------------------------------
def make_rig(arm_obj):
    r = Rig()
    r.obj = arm_obj
    arm = arm_obj.data
    r.bones = list(arm.bones)
    r.names = [b.name for b in r.bones]
    r.index = {n: i for i, n in enumerate(r.names)}
    W = np.array(arm_obj.matrix_world)
    r.W = W
    nb = len(r.bones)
    r.rest = np.zeros((nb, 4, 4))
    r.head = np.zeros((nb, 3))
    r.tail = np.zeros((nb, 3))
    for i, b in enumerate(r.bones):
        r.rest[i] = W @ np.array(b.matrix_local)
        r.head[i] = apply(W, np.array(b.head_local))
        r.tail[i] = apply(W, np.array(b.tail_local))
    r.length = np.linalg.norm(r.tail - r.head, axis=1)
    r.parent = np.array([r.index[b.parent.name] if b.parent else -1 for b in r.bones])
    r.deform = np.array([b.use_deform for b in r.bones])
    # probe points: head, tail, and two lateral points
    xs = r.rest[:, :3, 0]
    zs = r.rest[:, :3, 2]
    L = np.maximum(r.length, 1e-6)[:, None]
    r.pts = np.stack([r.head, r.tail, r.head + 0.35 * L * xs, r.head + 0.35 * L * zs], 1)
    return r


class PoseRunner:
    def __init__(self, rig, height):
        self.rig = rig
        self.obj = rig.obj
        self.height = height
        self.evals = 0
        self.hidden = []
        self.saved = []
        self.anim_saved = None
        self.start_pose = None

    def begin(self):
        ob = self.obj
        # hide everything that is not needed to speed up evaluation
        keep = set()
        p = ob
        while p:
            keep.add(p)
            p = p.parent
        for o in bpy.data.objects:
            if o not in keep and not o.hide_viewport:
                try:
                    o.hide_viewport = True
                    self.hidden.append(o)
                except Exception:
                    pass
        self.start_pose = self.read(update=True)
        for pb in ob.pose.bones:
            self.saved.append((pb.location.copy(), pb.rotation_quaternion.copy(),
                               pb.rotation_euler.copy(), tuple(pb.rotation_axis_angle),
                               pb.scale.copy()))
        ad = ob.animation_data
        if ad:
            self.anim_saved = (ad.action, ad.use_nla)
            ad.action = None
            ad.use_nla = False

    def reset_pose(self):
        for pb in self.obj.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
            pb.rotation_axis_angle = (0, 0, 1, 0)
            pb.scale = (1, 1, 1)

    def end(self):
        ob = self.obj
        for pb, s in zip(ob.pose.bones, self.saved):
            pb.location = s[0]
            pb.rotation_quaternion = s[1]
            pb.rotation_euler = s[2]
            pb.rotation_axis_angle = s[3]
            pb.scale = s[4]
        ad = ob.animation_data
        if ad and self.anim_saved:
            ad.action, ad.use_nla = self.anim_saved
        for o in self.hidden:
            o.hide_viewport = False
        a = self.read(update=True)
        self.restore_error = float(np.abs(a - self.start_pose).max())
        return self.restore_error

    def read(self, update=True):
        if update:
            bpy.context.view_layer.update()
            bpy.context.view_layer.update()   # dependency cycles lag one evaluation
            self.evals += 2
        dg = bpy.context.evaluated_depsgraph_get()
        ev = self.obj.evaluated_get(dg)
        W = self.rig.W
        out = np.empty((len(ev.pose.bones), 4, 4))
        for i, pb in enumerate(ev.pose.bones):
            out[i] = W @ np.array(pb.matrix)
        return out

    def driven_bones(self):
        """pose bones that a constraint (other than a limit) or a driver controls"""
        d = set()
        for pb in self.obj.pose.bones:
            for c in pb.constraints:
                if c.mute or c.influence <= 0.0 or c.type.startswith('LIMIT'):
                    continue
                d.add(pb.name)
        ad = self.obj.animation_data
        if ad:
            for fc in ad.drivers:
                dp = fc.data_path
                if dp.startswith('pose.bones["'):
                    d.add(dp[len('pose.bones["'):].split('"]')[0])
        return d

    def set_control_set(self, stage):
        if not hasattr(self, '_mv'):
            self._mv = self.movers()
        if stage == 'visible':
            self._ctl = self.animator_bones()
        elif stage == 'free':
            dr = self.driven_bones()
            self._ctl = set(pb.name for pb in self.obj.pose.bones if pb.name not in dr)
        else:
            self._ctl = set(pb.name for pb in self.obj.pose.bones)
        self.stage = stage

    def animator_bones(self):
        """bones an animator can see and pose: not hidden, in at least one visible bone collection (or in none).
        Internal mechanism bones are normally hidden; rotating them tears the rig apart instead of posing it.
        Falls back to all bones when the rig hides everything."""
        ok = []
        for b in self.obj.data.bones:
            if b.hide:
                continue
            cols = list(getattr(b, 'collections', []))
            if cols and not any(getattr(c, 'is_visible_effectively', c.is_visible) for c in cols):
                continue
            ok.append(b.name)
        if len(ok) < 3:
            ok = [b.name for b in self.obj.data.bones]
        return set(ok)

    def movers(self):
        """bones that may be translated: IK targets / poles (from constraints), and parentless bones.
        Translating any other bone would tear the rig apart instead of posing it."""
        mv = set()
        for pb in self.obj.pose.bones:
            if pb.parent is None:
                mv.add(pb.name)
            for c in pb.constraints:
                if c.type == 'IK':
                    for nm in (getattr(c, 'subtarget', ''), getattr(c, 'pole_subtarget', '')):
                        tg = c.target if nm == getattr(c, 'subtarget', '') else c.pole_target
                        if nm and tg == self.obj:
                            mv.add(nm)
        return mv

    def random_pose(self, rng, rot_amp, loc_amp, prob):
        h = self.height
        s = float(np.cbrt(abs(np.linalg.det(self.rig.W[:3, :3])))) or 1.0
        for pb in self.obj.pose.bones:
            if pb.name not in self._ctl:
                continue
            if rng.random() > prob:
                continue
            e = rng.uniform(-rot_amp, rot_amp, 3)
            if pb.rotation_mode == 'QUATERNION':
                pb.rotation_quaternion = Euler(tuple(e)).to_quaternion()
            elif pb.rotation_mode == 'AXIS_ANGLE':
                q = Euler(tuple(e)).to_quaternion()
                ax, an = q.to_axis_angle()
                pb.rotation_axis_angle = (an, ax.x, ax.y, ax.z)
            else:
                pb.rotation_euler = Euler(tuple(e), pb.rotation_mode)
            if pb.name in self._mv and rng.random() < 0.7:
                d = rng.uniform(-loc_amp, loc_amp, 3) * h / s
                pb.location = tuple(d)


# ----------------------------------------------------------------------------------------------
def derive(arm_obj, outdir, debug=False):
    t0 = time.time()
    rig = make_rig(arm_obj)
    nb = len(rig.bones)
    bind = collect_binding(arm_obj, rig.index)
    if bind is None:
        raise RuntimeError("no bound meshes found for this armature")
    verts = bind['verts']
    height = float((verts.max(0) - verts.min(0)).max())
    nverts = len(verts)
    area = bind['area']
    area_tot = float(area.sum())
    log("bones", nb, "deform flag", int(rig.deform.sum()), "verts", nverts, "height", round(height, 4))

    # per bone mass (area weighted, normalised weights) and vertex counts
    mass = np.zeros(nb)
    vcount = np.zeros(nb)
    widx, w = bind['widx'], bind['w']
    for k in range(widx.shape[1]):
        m = widx[:, k] >= 0
        np.add.at(mass, widx[m, k], (w[m, k] * area[m]))
    dom = np.where(widx[:, 0] >= 0, widx[:, 0], -1)  # top weight is first (sorted)
    for b in dom[dom >= 0]:
        vcount[b] += 1
    mass_share = mass / area_tot
    has_weight = mass_share > P['mass_eps']
    cand = np.where(rig.deform | has_weight)[0]
    n = len(cand)
    cpos = {int(b): i for i, b in enumerate(cand)}
    log("candidates", n, "(weighted non-deform:", int((has_weight & ~rig.deform).sum()),
        " deform without weight:", int((rig.deform & ~has_weight).sum()), ")")

    # ---------------- measuring
    runner = PoseRunner(rig, height)
    rng = np.random.default_rng(P['seed'])
    runner.begin()
    restinv = inv_rigid(rig.rest)
    stage_log = []
    try:
        runner.reset_pose()
        base = runner.read()
        # Which bones do we pose? Stage 1: bones an animator sees. Stage 2: bones nothing drives (no constraint,
        # no driver). Stage 3: all bones. A stage is accepted when it moves at least 60% of the surface mass.
        S_stage = {}
        primary = None
        for stage in P.get('stages', ('visible', 'free', 'all')):
            runner.set_control_set(stage)
            poses = []
            for k in range(P['n_poses']):
                runner.reset_pose()
                runner.random_pose(rng, P['rot_amp'], P['loc_amp'], P['pose_prob'])
                poses.append(runner.read())
            poses = np.array(poses)
            S_stage[stage] = np.einsum('nbij,bjk->nbik', poses, restinv)
            S_try = S_stage[stage][:, cand]
            disp = np.linalg.norm(apply(S_try[:, :, None], rig.pts[cand][None]) - rig.pts[cand][None], axis=-1)
            moved = disp.max(axis=(0, 2)) > 0.005 * height
            frac = float(mass_share[cand][moved].sum() / max(mass_share[cand].sum(), 1e-12))
            stage_log.append(dict(stage=stage, posed_bones=len(runner._ctl), moved_surface_share=round(frac, 3)))
            log("stage", stage, "posed", len(runner._ctl), "moved surface share", round(frac, 3))
            if primary is None and frac >= P['min_moved']:
                primary = stage
        if primary is None:
            primary = max(stage_log, key=lambda s: s['moved_surface_share'])['stage']
        for sl in stage_log:
            sl['primary'] = (sl['stage'] == primary)
    finally:
        restore_err = runner.end()
    log("evaluations", runner.evals, "restore error", restore_err, "primary stage", primary)
    stages = list(S_stage)
    S_all = S_stage[primary]                      # skin matrices world, primary (cleanest) stage
    S = S_all[:, cand]                            # (N, n, 4, 4)
    if debug:
        os.makedirs(outdir, exist_ok=True)
        np.savez_compressed(os.path.join(outdir, 'debug_poses.npz'), S_all=S_all, head=rig.head, tail=rig.tail,
                            names=np.array(rig.names), cand=cand, mass=mass_share, height=height,
                            rest=rig.rest, parent=rig.parent)
    N = S.shape[0]
    pts = rig.pts[cand]                           # (n,4,3)

    # ---------------- rigid clusters
    # err1[a,b]: max over poses & b's probe points of |S_a p - S_b p|
    # two bones are one body only if they stay together in every posing stage
    err = np.zeros((n, n))
    ang = np.zeros((n, n))
    for stg in stages:
        Ss = S_stage[stg][:, cand]
        Rq = polar_rot(Ss[:, :, :3, :3])
        e1 = np.zeros((n, n))
        a1 = np.zeros((n, n))
        for a in range(n):
            Pa = apply(Ss[:, a][:, None, None, :, :], pts[None])           # (N,n,4,3) S_a applied to all pts
            Pb = apply(Ss[:, :, None, :, :], pts[None])                     # (N,n,4,3) S_b applied to own pts
            d = np.linalg.norm(Pa - Pb, axis=-1)                            # (N,n,4)
            e1[a] = np.percentile(d.max(axis=2), P['pct'], axis=0)
            rel = np.einsum('nji,nbjk->nbik', Rq[:, a], Rq)                 # R_a^T R_b
            a1[a] = np.percentile(np.linalg.norm(rotvec(rel), axis=-1), P['pct'], axis=0)
        err = np.maximum(err, np.maximum(e1, e1.T))
        ang = np.maximum(ang, np.maximum(a1, a1.T))
    err = err / height
    same = (err < P['rigid_pos']) & (ang < P['rigid_ang'])
    # connected components
    lab = -np.ones(n, dtype=int)
    nc = 0
    for i in range(n):
        if lab[i] >= 0:
            continue
        stack = [i]
        lab[i] = nc
        while stack:
            x = stack.pop()
            for y in np.where(same[x] & (lab < 0))[0]:
                lab[y] = nc
                stack.append(y)
        nc += 1
    clusters = []
    for c in range(nc):
        mem = [int(cand[i]) for i in np.where(lab == c)[0]]
        cm = mass_share[mem].sum()
        # main bone: biggest mass; if none the longest
        main = max(mem, key=lambda b: (mass_share[b], rig.length[b]))
        clusters.append(dict(id=c, bones=mem, main=main, mass=float(cm), S=S_all[:, main],
                             parent=-1, pivot=int(main), merged=[], role=None))
    m = len(clusters)
    cluster_of = {b: c['id'] for c in clusters for b in c['bones']}
    log("rigid clusters", m)

    # ---------------- parents by pivot test
    Sc_st = {stg: np.stack([S_stage[stg][:, c['main']] for c in clusters], 1) for stg in stages}
    Sinv_st = {stg: inv_rigid(Sc_st[stg]) for stg in stages}
    Sc = Sc_st[primary]                               # (N,m,4,4)
    Sinv = Sinv_st[primary]
    seg = [[(rig.head[b], rig.tail[b]) for b in c['bones']] for c in clusters]

    def cluster_dist(p, ci):
        return min(seg_dist(p, a, b)[0] for a, b in seg[ci])

    heads = []   # per cluster list of candidate pivot bones (cap)
    for c in clusters:
        bl = sorted(c['bones'], key=lambda b: -rig.length[b])[:8]
        heads.append(bl)
    resid = {}
    # a pivot is fixed if it is fixed in at least one posing stage (other stages may tear the rig)
    for ci, bl in enumerate(heads):
        hb = np.stack([rig.head[b] for b in bl])[None]
        for pi in range(m):
            if pi == ci:
                continue
            best_r = np.full(len(bl), 9.0)
            mb = clusters[ci]['main']
            for stg in stages:
                rel = Sinv_st[stg][:, pi] @ Sc_st[stg][:, ci]                            # (N,4,4) C in P's frame
                # the stage only counts when C really moves relative to P in it (else everything looks fixed)
                mv = np.linalg.norm(apply(rel[:, None], rig.pts[mb][None]) - rig.pts[mb][None], axis=-1).max(1)
                if np.percentile(mv, P['pct']) < P['informative'] * height:
                    continue
                X = np.stack([apply(Sc_st[stg][:, ci], rig.head[b]) for b in bl], 1)     # (N,K,3)
                Y = apply(Sinv_st[stg][:, pi][:, None], X)                               # (N,K,3)
                r = np.percentile(np.linalg.norm(Y - hb, axis=-1), P['pct'], axis=0) / height
                best_r = np.minimum(best_r, r)
            resid[(ci, pi)] = best_r
    def rig_anc(a, b):
        """is bone a in the rig's own parent chain of bone b (weak structural evidence for ordering ties)"""
        x = rig.parent[b]
        while x >= 0:
            if x == a:
                return 1
            x = rig.parent[x]
        return 0

    # dependents: how many bodies have their pivot fixed in P without P's pivot being fixed in them
    dep = [0] * m
    for ci in range(m):
        for pi in range(m):
            if pi != ci and (resid[(ci, pi)] < P['pivot_tol']).any() and not (resid[(pi, ci)] < P['pivot_tol']).any():
                dep[pi] += 1
    def outranks(pi, ci):
        """of two co-pivoted bodies, does pi stand above ci"""
        return ((rig_anc(clusters[pi]['main'], clusters[ci]['main']), dep[pi], clusters[pi]['mass'], -pi) >
                (rig_anc(clusters[ci]['main'], clusters[pi]['main']), dep[ci], clusters[ci]['mass'], -ci))

    for ci, c in enumerate(clusters):
        c['cands'] = []
        for pi in range(m):
            if pi == ci:
                continue
            r = resid[(ci, pi)]
            k = int(np.argmin(r))
            if r[k] < P['pivot_tol2'] and debug:
                c['cands'].append((rig.names[clusters[pi]['main']], round(float(r[k]), 5),
                                   round(cluster_dist(rig.head[heads[ci][k]], pi) / height, 4)))
        best = None
        # Two bodies that both pivot about the same point (palm and helpers at the wrist) are siblings, not
        # parent and child. A parent that is not co-pivoted is preferred. Only if there is none, a co-pivoted
        # body with more dependents (then more mass) becomes the parent of the group.
        c['evidence'] = 'measured pivot'
        for allow_mutual in (False, True):
            for tol in (P['pivot_tol'],):
                for pi in range(m):
                    if pi == ci:
                        continue
                    r = resid[(ci, pi)]
                    mutual = bool((resid[(pi, ci)] < tol).any())
                    if mutual:
                        if not allow_mutual:
                            continue
                        if not outranks(pi, ci):
                            continue
                    for k, b in enumerate(heads[ci]):
                        if r[k] < tol:
                            dpos = cluster_dist(rig.head[b], pi)
                            key = (dpos, r[k])
                            if best is None or key < best[0]:
                                best = (key, pi, b, r[k])
                if best is not None:
                    break
            if best is not None:
                break
        if best is None and P.get('use_rig_parent', True):
            # weaker evidence 1: the rig's own parenting, through non-deform bones, to another body
            b = rig.parent[c['main']]
            while b >= 0 and best is None:
                if int(b) in cluster_of and cluster_of[int(b)] != ci:
                    pi = cluster_of[int(b)]
                    # pivot = the member head nearest to the parent body
                    k = int(np.argmin([cluster_dist(rig.head[hb], pi) for hb in heads[ci]]))
                    best = ((0.0, float(resid[(ci, pi)][k])), pi, heads[ci][k], float(resid[(ci, pi)][k]))
                    c['evidence'] = 'rig parent chain (pivot residual %.2f%% h)' % (100 * best[3])
                b = rig.parent[b]
        if best is None:
            # weaker evidence 2: looser pivot tolerance
            for pi in range(m):
                if pi == ci:
                    continue
                r = resid[(ci, pi)]
                if bool((resid[(pi, ci)] < P['pivot_tol2']).any()) and not outranks(pi, ci):
                    continue
                for k, b in enumerate(heads[ci]):
                    if r[k] < P['pivot_tol2']:
                        key = (cluster_dist(rig.head[b], pi), r[k])
                        if best is None or key < best[0]:
                            best = (key, pi, b, r[k])
                            c['evidence'] = 'loose pivot (residual %.2f%% h)' % (100 * r[k])
        if best:
            c['parent'] = best[1]
            c['pivot'] = best[2]
            c['pivot_resid'] = float(best[3])
            c['pivot_dist'] = float(best[0][0])
        else:
            c['pivot_resid'] = None
    # break cycles
    for ci in range(m):
        seen = []
        x = ci
        while x >= 0 and x not in seen:
            seen.append(x)
            x = clusters[x]['parent']
        if x >= 0:  # cycle through x
            cyc = seen[seen.index(x):]
            victim = max(cyc, key=lambda q: clusters[q]['mass'])
            clusters[victim]['parent'] = -1

    # ---------------- riders: twist followers
    if not P.get('use_twist', True):
        P['twist_min'] = 1e9
    def children_of(i):
        return [j for j, c in enumerate(clusters) if c['parent'] == i and c['role'] is None]

    def subtree(i):
        out = []
        st = [i]
        while st:
            x = st.pop()
            for j in children_of(x):
                out.append(j)
                st.append(j)
        return out

    def depth(i):
        d = 0
        while clusters[i]['parent'] >= 0:
            i = clusters[i]['parent']
            d += 1
        return d

    def rotation_of(i):
        return polar_rot(Sc[:, i, :3, :3])

    def twist_series(a, x, u):
        rel = np.einsum('nji,njk->nik', rotation_of(a), rotation_of(x))
        rv = rotvec(rel)
        return rv @ u, np.linalg.norm(rv - (rv @ u)[:, None] * u[None], axis=1)

    order = sorted(range(m), key=depth)
    for bi in order:
        B = clusters[bi]
        ai = B['parent']
        if ai < 0 or B['role']:
            continue
        mb = B['main']
        u = rig.tail[mb] - rig.head[mb]
        if np.linalg.norm(u) < 1e-9:
            continue
        u = u / np.linalg.norm(u)
        tw, sw = twist_series(ai, bi, u)
        # swing and twist are judged over all posing stages (a twist piece may only separate when the
        # rig's internals are moved)
        sw_max = float(np.percentile(sw, P['pct']))
        tw_max = float(np.percentile(np.abs(tw), P['pct']))
        for stg in stages:
            if stg == primary:
                continue
            rel = np.einsum('nji,njk->nik', polar_rot(Sc_st[stg][:, ai, :3, :3]), polar_rot(Sc_st[stg][:, bi, :3, :3]))
            rv = rotvec(rel)
            tws = rv @ u
            sw_max = max(sw_max, float(np.percentile(np.linalg.norm(rv - tws[:, None] * u[None], axis=1), P['pct'])))
            tw_max = max(tw_max, float(np.percentile(np.abs(tws), P['pct'])))
        if sw_max > P['twist_swing'] or tw_max < P['twist_min']:
            continue
        cands = [x for x in range(m) if x not in (ai, bi) and clusters[x]['role'] is None and
                 (clusters[x]['parent'] in (ai, bi) or x in subtree(bi))]
        ok = False
        # a twist piece continues its parent's segment (its pivot is at the parent's far end or inside it)
        # and is light. A heavy pure spinner (wheel, turret) is kept as a joint.
        ma = clusters[ai]['main']
        pa, pb = rig.head[ma], rig.tail[ma]
        la = max(float(np.linalg.norm(pb - pa)), 1e-9)
        tpar = float((rig.head[B['pivot']] - pa) @ (pb - pa)) / (la * la)
        if B['mass'] < P['twist_mass'] and -0.1 < tpar < 1.25:
            ok = True
        for x in ([] if ok else cands):
            twx, _ = twist_series(ai, x, u)
            den = float(twx @ twx)
            if den < 1e-6:
                continue
            t = float(tw @ twx) / den
            res = np.abs(tw - t * twx).max()
            if 0.03 < t < 0.97 and res < 0.04:
                ok = True
                break
        if ok:
            B['role'] = ('twist', ai)

    def eff_parent(i):
        p = clusters[i]['parent']
        while p >= 0 and clusters[p]['role'] is not None:
            p = clusters[p]['role'][1] if clusters[p]['role'][0] in ('twist', 'helper', 'ignored') else clusters[p]['parent']
        return p

    def live_children(i):
        return [j for j in range(m) if clusters[j]['role'] is None and eff_parent(j) == i]

    # subtree mass over live joints
    def sub_mass(i):
        tot = clusters[i]['mass'] + sum(clusters[j]['mass'] for j in range(m)
                                        if clusters[j]['role'] and clusters[j]['role'][1] == i)
        for j in live_children(i):
            tot += sub_mass(j)
        return tot

    # ---------------- bodies that control no vertex at all (and nothing below them does)
    for ci in range(m):
        C = clusters[ci]
        if C['role'] is not None:
            continue
        pi = eff_parent(ci)
        if pi < 0:
            continue
        if sub_mass(ci) < P['zero_mass']:
            C['role'] = ('ignored', pi, 'controls no vertex, nor does anything below it (feather/instance driver, unused helper)')

    # ---------------- helpers: small contained leaves
    changed = True
    while changed:
        changed = False
        for ci in range(m):
            C = clusters[ci]
            if C['role'] is not None:
                continue
            pi = eff_parent(ci)
            if pi < 0 or live_children(ci):
                continue
            if sub_mass(ci) >= P['helper_mass']:
                continue
            Pm = clusters[pi]['main']
            a, b = rig.head[Pm], rig.tail[Pm]
            Lp = max(np.linalg.norm(b - a), 1e-9)
            ok = True
            for bb in C['bones']:
                for e in (rig.head[bb], rig.tail[bb]):
                    dl, t = seg_dist(e, a, b)
                    t_unc = float((e - a) @ (b - a)) / (Lp * Lp)
                    lat = float(np.linalg.norm(e - (a + t_unc * (b - a))))
                    if t_unc > P['contain_t_hi'] or t_unc < P['contain_t_lo'] or lat > P['contain_lat'] * Lp:
                        ok = False
            if ok:
                C['role'] = ('helper', pi)
                changed = True

    # ---------------- fans of small leaves, and tiny lone chains
    for pi in range(m):
        if clusters[pi]['role'] is not None:
            continue
        kids = [j for j in live_children(pi) if not live_children(j) and clusters[j]['mass'] < P['fan_mass']]
        if len(kids) >= P['fan_count']:
            for j in kids:
                clusters[j]['role'] = ('ignored', pi, 'fan of %d similar small leaves (feathers/hair/cloth)' % len(kids))
    for ci in range(m):
        C = clusters[ci]
        if C['role'] is not None:
            continue
        pi = eff_parent(ci)
        if pi < 0:
            continue
        # a lone dangling chain: every node has exactly one child, tiny total mass, parent has no sibling chains like it
        chain = [ci]
        x = ci
        while True:
            kids = live_children(x)
            if len(kids) == 1:
                x = kids[0]
                chain.append(x)
            else:
                break
        if live_children(x):
            continue
        tot = sum(clusters[q]['mass'] for q in chain)
        sibs = [j for j in live_children(pi) if j != ci and sub_mass(j) < 3 * P['min_mass_free']]
        if tot < P['min_mass_free'] and len(sibs) == 0:
            for q in chain:
                clusters[q]['role'] = ('ignored', pi, 'carries <0.15% of the surface, lone end bone (fingertip, hair, cloth?)')

    # ---------------- roots
    live = [i for i in range(m) if clusters[i]['role'] is None]
    roots = [i for i in live if eff_parent(i) < 0]
    root = max(roots, key=sub_mass)
    attach_extra = {}
    def live_subtree(r):
        sub = set([r])
        stack = [r]
        while stack:
            x = stack.pop()
            for j in live_children(x):
                sub.add(j)
                stack.append(j)
        return sub

    connected = live_subtree(root)
    for r in sorted([r for r in roots if r != root], key=lambda q: -sub_mass(q)):
        sm = sub_mass(r)
        sub = live_subtree(r)
        bestd, bestj = 1e9, None
        for j in connected:
            if j in sub:
                continue
            d = min(seg_dist(rig.head[clusters[r]['main']], rig.head[bb], rig.tail[bb])[0] for bb in clusters[j]['bones'])
            if d < bestd:
                bestd, bestj = d, j
        if sm < P['min_mass_free']:
            for q in sub:
                clusters[q]['role'] = ('ignored', bestj, 'detached tiny cluster, no measured parent')
        else:
            attach_extra[r] = bestj
    # ---------------- build joints
    live = [i for i in range(m) if clusters[i]['role'] is None]
    jid = {ci: k for k, ci in enumerate(live)}

    def parent_of(ci):
        if ci in attach_extra:
            return attach_extra[ci]
        return eff_parent(ci)

    # root first order
    joints = []
    for ci in live:
        C = clusters[ci]
        pj = parent_of(ci)
        # follow ignored attachments
        while pj >= 0 and clusters[pj]['role'] is not None:
            pj = clusters[pj]['role'][1]
        mb = C['main']
        # pivot: bone head chosen by pivot test; orientation from the main bone
        pv = C['pivot'] if pj >= 0 else mb
        if ci in attach_extra and pj >= 0:
            # no measured parent: pivot at the member head nearest to the body it is attached to
            pv = min(C['bones'], key=lambda hb: cluster_dist(rig.head[hb], pj))
        Rm = rig.rest[mb][:3, :3]
        q = Matrix(Rm.tolist()).to_quaternion()
        joints.append(dict(ci=ci, cluster=C, pj=pj, pivot_bone=pv, main=mb,
                           pos=rig.head[pv].tolist() if pj >= 0 else rig.head[mb].tolist(),
                           quat=[q.w, q.x, q.y, q.z]))
    # ensure tree has the root as index 0 and parents well-formed
    def jparent(j):
        return jid[j['pj']] if j['pj'] >= 0 else -1

    # bone -> joint map
    bone_joint = {}
    bone_role = {}
    ignored = []
    for j in joints:
        C = j['cluster']
        for b in C['bones']:
            bone_joint[b] = jid[j['ci']]
            bone_role[b] = 'main' if b == C['main'] else 'rigid'
    for ci in range(m):
        C = clusters[ci]
        if C['role'] is None:
            continue
        kind = C['role'][0]
        tgt = C['role'][1]
        while tgt >= 0 and clusters[tgt]['role'] is not None:
            tgt = clusters[tgt]['role'][1]
        for b in C['bones']:
            if kind == 'ignored':
                ignored.append(dict(bone=rig.names[b], attached_to=jid.get(tgt, 0), reason=C['role'][2],
                                    area_share=float(mass_share[b])))
            else:
                bone_joint[b] = jid[tgt]
                bone_role[b] = kind
    # dominant vertex joint
    vj = np.full(nverts, -1)
    b2j = np.full(nb, -1)
    for b, j in bone_joint.items():
        b2j[b] = j
    for ig in ignored:
        b2j[rig.index[ig['bone']]] = ig['attached_to']
    top = widx[:, 0]
    vj = np.where(top >= 0, b2j[np.maximum(top, 0)], -1)
    j_vcount = np.bincount(vj[vj >= 0], minlength=len(joints)) / nverts
    j_area = np.bincount(vj[vj >= 0], weights=area[vj >= 0], minlength=len(joints)) / area_tot

    # lengths, rigidity measures
    out_joints = []
    kids = {}
    for k, j in enumerate(joints):
        kids.setdefault(jparent(j), []).append(k)

    # stretch/bend measures from the measured poses
    def pivot_series(k):
        j = joints[k]
        return apply(S_all[:, j['main']], np.array(j['pos']))

    ps = [pivot_series(k) for k in range(len(joints))]
    for k, j in enumerate(joints):
        C = j['cluster']
        ch = kids.get(k, [])
        pos = np.array(j['pos'])
        if ch:
            lens = [float(np.linalg.norm(np.array(joints[c]['pos']) - pos)) for c in ch]
            length = float(np.mean(lens))
            # stretch: change of pivot distance to the child over poses
            sv = []
            for c in ch:
                dd = np.linalg.norm(ps[c] - ps[k], axis=1)
                sv.append(float(dd.std() / max(dd.mean(), 1e-9)))
            stretch = float(max(sv))
        else:
            ext = max([float(np.linalg.norm(rig.tail[b] - pos)) for b in C['bones']] + [float(rig.length[C['main']])])
            length = ext
            stretch = 0.0
        # non-rigidity of riders: max displacement of rider probe points vs the joint transform
        nonrig = 0.0
        for b, jj in bone_joint.items():
            if jj != k or bone_role[b] in ('main', 'rigid'):
                continue
            d = np.linalg.norm(apply(S_all[:, b][:, None], rig.pts[b][None]) -
                               apply(S_all[:, j['main']][:, None], rig.pts[b][None]), axis=-1).max() / height
            nonrig = max(nonrig, float(d))
        bb = max([rig.bones[b].bbone_segments for b in C['bones']])
        out_joints.append(dict(
            id=k, parent=jparent(j), name=rig.names[j['main']],
            pivot_world=[float(x) for x in j['pos']], rest_quat_wxyz=[float(x) for x in j['quat']],
            main_bone=rig.names[j['main']],
            bones=[dict(name=rig.names[b], role=bone_role[b]) for b, jj in bone_joint.items() if jj == k],
            length=length, length_pct_height=100 * length / height,
            vertex_share=float(j_vcount[k]), area_share=float(j_area[k]),
            stretch_ratio=stretch, rider_nonrigid_pct_height=100 * nonrig, bbone_segments=int(bb),
            rigid=bool(stretch < 0.02 and nonrig < 0.005 and bb <= 1),
            parent_evidence=('attached to nearest joint (no measured parent)' if j['ci'] in attach_extra
                             else ('root' if j['pj'] < 0 else '%s, residual %.3f%% h' % (
                                 C.get('evidence'), 100 * (C.get('pivot_resid') or 0)))),
            children=[]))
    for k, o in enumerate(out_joints):
        o['children'] = kids.get(k, [])
    # root must be unique
    rl = [o['id'] for o in out_joints if o['parent'] < 0]

    # ---------------- ids in depth-first order from the root (root = 0)
    order_ids = []
    st = [rl[0]]
    while st:
        x = st.pop()
        order_ids.append(x)
        st.extend(reversed(out_joints[x]['children']))
    remap = {old: new for new, old in enumerate(order_ids)}
    new_list = []
    for old in order_ids:
        o = out_joints[old]
        o['id'] = remap[old]
        o['parent'] = remap[o['parent']] if o['parent'] >= 0 else -1
        o['children'] = [remap[c] for c in o['children']]
        new_list.append(o)
    out_joints = new_list
    for ig in ignored:
        ig['attached_to'] = remap.get(ig['attached_to'], 0)

    # ---------------- kind guess (structure only)
    classify(out_joints, rig, height, ignored)

    # unassigned: candidates in neither
    assigned = set(bone_joint) | set(rig.index[i['bone']] for i in ignored)
    unassigned = [rig.names[int(b)] for b in cand if int(b) not in assigned]

    sk = dict(version=VERSION, armature=arm_obj.name, character_height=height,
              unit_note="world units, rest pose", joints=out_joints, ignored=ignored,
              unassigned=unassigned, meshes=bind['meshes'], posing=stage_log,
              params={k: (v if not isinstance(v, float) else round(v, 6)) for k, v in P.items()})
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'skeleton.json'), 'w') as f:
        json.dump(sk, f, indent=1)
    write_text(sk, outdir, rig)
    nanch = sum(1 for o in out_joints if o['kind'] in ('spine', 'limb', 'digit', 'tail', 'wing'))
    sec = time.time() - t0
    stats = dict(joint_count=len(out_joints), roots=len(rl), chains_found=count_chains(out_joints),
                 candidate_bones=int(n), deform_flag_bones=int(rig.deform.sum()),
                 deform_assigned=int(sum(1 for b in bone_joint if rig.deform[b])),
                 bones_assigned_total=len(bone_joint),
                 bones_ignored=len(ignored), bones_unassigned=len(unassigned),
                 rigid_clusters=m, evaluations=runner.evals, poses=P['n_poses'],
                 posing_stages=stage_log,
                 seconds=round(sec, 2), restore_error_world_units=restore_err,
                 vertices=int(nverts), height=height)
    with open(os.path.join(outdir, 'stats.json'), 'w') as f:
        json.dump(stats, f, indent=1)
    log("done", json.dumps(stats))
    if debug:
        dbg = dict(clusters=[dict(id=c['id'], bones=[rig.names[b] for b in c['bones']], main=rig.names[c['main']],
                                  mass=c['mass'], parent=c['parent'], role=str(c['role']),
                                  pivot=rig.names[c['pivot']], pr=c.get('pivot_resid'),
                                  cands=c['cands']) for c in clusters])
        with open(os.path.join(outdir, 'debug.json'), 'w') as f:
            json.dump(dbg, f, indent=1)
    return sk


def count_chains(js):
    # chains = maximal paths of joints with one child between branch points/leaves
    n = 0
    for j in js:
        if j['parent'] < 0 or len(js[j['parent']]['children']) != 1:
            n += 1
    return n


# ----------------------------------------------------------------------------------------------
def classify(js, rig, height, ignored):
    """structure-only guess of what each joint is. No names.
    Chains that leave a hub and look alike (same joint count, similar length) are limbs (legs, arms, wings).
    The heaviest chain that has no twin is the spine. A further single chain leaving the root against the
    spine direction is a tail."""
    nj = len(js)
    for j in js:
        j['kind'] = 'other'
    if not nj:
        return
    ign_at = {}
    for ig in ignored:
        ign_at[ig['attached_to']] = ign_at.get(ig['attached_to'], 0) + 1

    def sub_area(i):
        return js[i]['area_share'] + sum(sub_area(c) for c in js[i]['children'])

    def heavy_path(c):
        p = [c]
        while js[p[-1]]['children']:
            p.append(max(js[p[-1]]['children'], key=sub_area))
        return p

    def sig(c):
        p = heavy_path(c)
        return len(p), sum(js[q]['length'] for q in p)

    def similar(a, b):
        na, la = sig(a)
        nb, lb = sig(b)
        ma, mb = sub_area(a), sub_area(b)
        return (abs(na - nb) <= 1 and abs(la - lb) <= 0.35 * max(la, lb, 1e-9) and
                0.4 <= (ma + 1e-9) / (mb + 1e-9) <= 2.5)

    def groups(ch):
        g = []
        for c in ch:
            for grp in g:
                if any(similar(c, o) for o in grp):
                    grp.append(c)
                    break
            else:
                g.append([c])
        return g

    def subtree(c):
        out, st = [], [c]
        while st:
            x = st.pop()
            out.append(x)
            st.extend(js[x]['children'])
        return out

    def mark_limb(c, kind='limb'):
        sub = subtree(c)
        for q in sub:
            js[q]['kind'] = kind
        if sum(ign_at.get(q, 0) for q in sub) >= 6:
            for q in sub:
                js[q]['kind'] = 'wing'
        # end = first joint on the heavy path with >= 2 children; everything below it is a digit
        x = c
        while True:
            ch = js[x]['children']
            if not ch:
                if x != c:
                    js[x]['kind'] = 'end'
                return
            if len(ch) >= 2:
                js[x]['kind'] = 'end'
                for d in subtree(x)[1:]:
                    js[d]['kind'] = 'digit'
                return
            x = ch[0]

    root = [j['id'] for j in js if j['parent'] < 0][0]
    js[root]['kind'] = 'root'
    x = root
    spdir = None
    spine = []
    while js[x]['children']:
        ch = js[x]['children']
        gs = groups(ch)
        nxt = max(ch, key=sub_area)
        twin = any(nxt in g and len(g) >= 2 for g in gs)
        if twin:
            # the heaviest chain has a look-alike (legs of a spider or robot): no spine continues here
            for c in ch:
                mark_limb(c)
            break
        if spdir is None:
            far = heavy_path(nxt)[-1]
            d = np.array(js[far]['pivot_world']) - np.array(js[x]['pivot_world'])
            spdir = d / max(np.linalg.norm(d), 1e-9)
        for c in ch:
            if c == nxt:
                continue
            far = heavy_path(c)[-1]
            d = np.array(js[far]['pivot_world']) - np.array(js[x]['pivot_world'])
            d = d / max(np.linalg.norm(d), 1e-9)
            single = not any(c in g and len(g) >= 2 for g in gs)
            tail = (x == root and single and float(d @ spdir) < 0.3 and len(heavy_path(c)) >= 3 and
                    all(len(js[q]['children']) <= 1 for q in subtree(c)))
            mark_limb(c, 'tail' if tail else 'limb')
        js[nxt]['kind'] = 'spine'
        spine.append(nxt)
        x = nxt
    if len(spine) >= 2 and not js[spine[-1]]['children']:
        js[spine[-1]]['kind'] = 'head'


# ----------------------------------------------------------------------------------------------
def write_text(sk, outdir, rig):
    js = sk['joints']
    lines = []
    lines.append("Puppet skeleton for %s   (joints %d, ignored bones %d, height %.3f)" %
                 (sk['armature'], len(js), len(sk['ignored']), sk['character_height']))
    lines.append("format: [id] main bone  kind  | length %% height | vertex share | bones carried | flags")

    def rec(i, d):
        j = js[i]
        flags = []
        if not j['rigid']:
            flags.append('NOT RIGID (stretch %.1f%%, rider off %.2f%% h, bbone %d)' %
                         (100 * j['stretch_ratio'], j['rider_nonrigid_pct_height'], j['bbone_segments']))
        extra = [b['name'] for b in j['bones'] if b['role'] not in ('main',)]
        lines.append("%s[%d] %s  <%s>  len %.1f%%  verts %.1f%%  bones %d %s" % (
            '  ' * d, j['id'], j['main_bone'], j['kind'], j['length_pct_height'], 100 * j['vertex_share'],
            len(j['bones']), ('; ' + '; '.join(flags)) if flags else ''))
        if extra and len(extra) <= 12:
            lines.append("%s     carries: %s" % ('  ' * d, ', '.join('%s(%s)' % (b['name'], b['role']) for b in j['bones'] if b['role'] != 'main')))
        elif extra:
            lines.append("%s     carries %d more bones" % ('  ' * d, len(extra)))
        for c in j['children']:
            rec(c, d + 1)
    for j in js:
        if j['parent'] < 0:
            rec(j['id'], 0)
    lines.append("")
    lines.append("Ignored bones (%d):" % len(sk['ignored']))
    reasons = {}
    for ig in sk['ignored']:
        reasons.setdefault((ig['reason'], ig['attached_to']), []).append(ig['bone'])
    for (r, a), bl in reasons.items():
        lines.append("  %d x '%s' -> joint %d: %s%s" % (len(bl), r, a, ', '.join(bl[:8]), ' ...' if len(bl) > 8 else ''))
    if sk['unassigned']:
        lines.append("UNASSIGNED: " + ', '.join(sk['unassigned']))
    with open(os.path.join(outdir, 'skeleton.txt'), 'w') as f:
        f.write('\n'.join(lines) + '\n')


# ----------------------------------------------------------------------------------------------
def main():
    argv = sys.argv
    argv = argv[argv.index('--') + 1:] if '--' in argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--armature', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--debug', action='store_true')
    a = ap.parse_args(argv)
    ob = bpy.data.objects.get(a.armature)
    if ob is None or ob.type != 'ARMATURE':
        print("armatures:", [o.name for o in bpy.data.objects if o.type == 'ARMATURE'])
        raise SystemExit("armature object not found: %s" % a.armature)
    derive(ob, a.out, a.debug)


if __name__ == '__main__':
    main()
