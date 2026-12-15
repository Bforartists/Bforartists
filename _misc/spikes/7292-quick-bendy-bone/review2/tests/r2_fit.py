"""Review 2: Follow Chain Curve (fit_curve) on shapes the builder did not use, fit off against fit on.
Shapes (a connected chain with a tube bound by automatic weights, built here): quarter arc, half circle, an L with a sharp corner,
uneven bone lengths on a gentle bend, a 3D helix, a nearly straight zigzag; plus the builder's s12 and tentacle fixtures.
Units: One, Number 2, Number 3. For each case:
  rest_mm      : evaluated mesh in rest pose against the original vertices (must stay ~0)
  curve_mm     : drawn B-Bone rest curve against the old bones' polyline, two-sided, mean / max
  poses        : the plain chain posed four ways (bend +60 deg in the chain plane, -60 deg, 45 deg out of the plane, a random FK
                 pose +-0.3 rad per bone); the converted rig's controls PLACED on the posed old chain (position from the old bone that
                 holds the control's rest head, turn halfway between the two old bones at a joint); vertex distance to the plain mesh
  pull_deg     : only the last control pulled sideways 25 % of the chain and turned 40 deg: largest angle between neighbouring tube rings
Run with QB_DIR=<folder holding bfa_quick_bendy>.  Writes results/r2_fit_<tag>.json"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r2common import *
qb = load_addon()
BASE = dict(action='CONVERT', segments_mode='FIXED', segments=16, segment_length=0.0, ease_in=1.0, ease_out=1.0,
            handle_type='TANGENT', controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True)


def arc(n, radius, deg):
    return [Vector((radius - radius * math.cos(math.radians(deg) * i / n), 0.0, radius * math.sin(math.radians(deg) * i / n))) for i in range(n + 1)]


SHAPES = {
    "quarter_arc": lambda: arc(6, 1.2, 90),
    "half_circle": lambda: arc(8, 0.8, 180),
    "L_corner": lambda: [Vector((0, 0, 0.4 * i)) for i in range(4)] + [Vector((0.4 * i, 0, 1.2)) for i in range(1, 4)],
    "uneven": lambda: (lambda L: [Vector((0.15 * math.sin(s / 2.0 * math.pi) ** 2, 0, s)) for s in L])([0, 0.2, 0.8, 1.0, 1.8, 2.0]),
    "helix": lambda: [Vector((0.3 * math.cos(2 * math.pi * i / 10), 0.3 * math.sin(2 * math.pi * i / 10), 0.06 * i)) for i in range(11)],
    "zigzag": lambda: [Vector((0.02 * (-1) ** i, 0, 0.4 * i)) for i in range(7)],
}


def ring_angles(V, rings, sides):
    R = V.reshape(rings, sides, 3)
    ns = []
    for r in R:
        c = r.mean(0); _u, _s, vt = np.linalg.svd(r - c); ns.append(vt[2])
    return np.array([math.degrees(math.acos(min(1.0, abs(float(np.dot(a, b)))))) for a, b in zip(ns[:-1], ns[1:])])


def dist_to_poly(P, Q):
    A, B = Q[:-1], Q[1:]
    AB = B - A
    L2 = np.maximum((AB * AB).sum(1), 1e-18)
    d = P[:, None, :] - A[None]
    t = np.clip((d * AB[None]).sum(2) / L2[None], 0, 1)
    q = d - t[..., None] * AB[None]
    return np.sqrt((q * q).sum(2)).min(1)


def densify(Q, per=20):
    out = [Q[i] + (Q[i + 1] - Q[i]) * k / per for i in range(len(Q) - 1) for k in range(per)] + [Q[-1]]
    return np.array(out)


def setup(shape):
    if shape in ("s12", "tentacle", "tail", "snake"):
        arm = open_fix(shape)
        names = [b.name for b in arm.data.bones]
        tube = meshes(arm)[0]
        return arm, tube, names
    return build_chain_rig(SHAPES[shape](), radius=0.06, rings=90)


def poses(arm, names, rnd):
    """yield (label, set_function) that pose the PLAIN chain"""
    n = len(names)
    rest = [arm.data.bones[x] for x in names]
    # chain plane normal from the rest polyline
    P = np.array([list(rest[0].head_local)] + [list(b.tail_local) for b in rest])
    c = P.mean(0); _u, _s, vt = np.linalg.svd(P - c)
    normal = Vector(vt[2]); inplane = Vector(vt[0])

    def arcpose(axis, theta):
        def f():
            for i, x in enumerate(names):
                pb = arm.pose.bones[x]
                R = Matrix.Rotation(theta / n, 3, axis)
                # local rotation about a world axis expressed in the bone's rest frame
                rl = pb.bone.matrix_local.to_3x3().inverted() @ R @ pb.bone.matrix_local.to_3x3()
                pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = rl.to_quaternion()
        return f

    def randpose(seed):
        def f():
            r = random.Random(seed)
            for x in names:
                pb = arm.pose.bones[x]
                pb.rotation_mode = 'QUATERNION'
                pb.rotation_quaternion = Euler((r.uniform(-.3, .3), r.uniform(-.15, .15), r.uniform(-.3, .3))).to_quaternion()
        return f
    return [("bend+60", arcpose(normal, math.radians(60))), ("bend-60", arcpose(normal, math.radians(-60))),
            ("out45", arcpose(inplane, math.radians(45))), ("random", randpose(5))]


def reset(arm):
    for pb in arm.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def run_case(shape, units_label, units_kw, fit):
    arm, tube, names = setup(shape)
    ms = [tube]
    V0 = orig_verts(ms)
    old_poly = np.array([list(arm.data.bones[names[0]].head_local)] + [list(arm.data.bones[x].tail_local) for x in names])
    rest_frames = {x: (arm.data.bones[x].matrix_local.copy(), arm.data.bones[x].length) for x in names}
    to_mode(arm, 'POSE')
    plain = {}
    for label, f in poses(arm, names, None):
        reset(arm); f(); bpy.context.view_layer.update()
        plain[label] = dict(V=eval_verts(ms), M={x: arm.pose.bones[x].matrix.copy() for x in names})
    reset(arm)
    to_mode(arm, 'OBJECT')
    select_edit(arm, set(names), names[-1]); push()
    r = op(**BASE, **units_kw, fit_curve=fit)
    to_mode(arm, 'POSE'); reset(arm)
    rest_mm = float(np.linalg.norm(eval_verts(ms) - V0, axis=1).max() * 1000)
    bendy = [b for b in arm.data.bones if b.bbone_segments > 1]
    curves = []
    for b in bendy:
        pb = arm.pose.bones[b.name]
        curves.append(np.array([list((pb.matrix @ pb.bbone_segment_matrix(i, rest=False)).translation) for i in range(b.bbone_segments + 1)]))
    allc = np.concatenate(curves)
    ref = densify(old_poly)
    d1 = dist_to_poly(allc, old_poly)
    d2 = np.min([dist_to_poly(ref, c) for c in curves], axis=0)
    curve_mean, curve_max = float(np.concatenate([d1, d2]).mean() * 1000), float(max(d1.max(), d2.max()) * 1000)
    # controls in chain order
    ctrls = [b for b in arm.data.bones if ".ctrl" in b.name]
    root = [b for b in ctrls if b.parent is None or ".ctrl" not in b.parent.name][0]
    chain = [root]
    while True:
        k = [c for c in chain[-1].children if ".ctrl" in c.name]
        if not k:
            break
        chain.append(k[0])
    # where each control sits on the old chain: (bone index, fraction) or a joint
    cum = [0.0]
    for x in names:
        cum.append(cum[-1] + rest_frames[x][1])
    place = []
    for c in chain:
        h = Vector(c.head_local)
        best = None
        for i, x in enumerate(names):
            M, L = rest_frames[x]
            loc = M.inverted() @ h
            fr = max(0.0, min(1.0, loc.y / L))
            d = (M @ Vector((0, fr * L, 0)) - h).length
            if best is None or d < best[0] - 1e-9:
                best = (d, i, fr)
        place.append(best[1:])
    res = {}
    for label in plain:
        reset(arm)
        M = plain[label]["M"]
        D = [M[x].to_3x3() @ rest_frames[x][0].to_3x3().inverted() for x in names]
        for c, (i, fr) in zip(chain, place):
            pos = (M[names[i]] @ Vector((0, fr * rest_frames[names[i]][1], 0)))
            if fr < 1e-6 and i > 0:
                q = D[i - 1].to_quaternion().slerp(D[i].to_quaternion(), 0.5)
            elif fr > 1 - 1e-6 and i < len(names) - 1:
                q = D[i].to_quaternion().slerp(D[i + 1].to_quaternion(), 0.5)
            else:
                q = D[i].to_quaternion()
            pb = arm.pose.bones[c.name]
            pb.matrix = Matrix.Translation(pos) @ (q.to_matrix() @ c.matrix_local.to_3x3()).to_4x4()
            bpy.context.view_layer.update()
        d = np.linalg.norm(eval_verts(ms) - plain[label]["V"], axis=1)
        res[label] = (float(d.mean() * 1000), float(d.max() * 1000))
    pull = None
    if "rings" in tube.keys():
        reset(arm)
        pb = arm.pose.bones[chain[-1].name]
        total = cum[-1]
        pb.rotation_mode = 'XYZ'
        pb.location = (0.25 * total, 0, 0); pb.rotation_euler = (0, 0, math.radians(40))
        bpy.context.view_layer.update()
        pull = float(ring_angles(eval_verts(ms), tube["rings"], tube["sides"]).max())
    reset(arm)
    row = dict(shape=shape, units=units_label, fit=fit, result=r, n_units=len(bendy), ease=[(round(b.bbone_easein, 2), round(b.bbone_easeout, 2)) for b in bendy],
               rest_mm=rest_mm, curve_mean_mm=curve_mean, curve_max_mm=curve_max, poses=res, pull_deg=pull, chain_length_m=cum[-1])
    print(shape, units_label, "fit" if fit else "off", "ease", row["ease"], "rest %.4f curve %.1f/%.1f" % (rest_mm, curve_mean, curve_max),
          {k: "%.1f/%.1f" % v for k, v in res.items()}, "pull", pull)
    return row


out = []
for shape in list(SHAPES) + ["s12", "tentacle", "tail", "snake"]:
    for ul, kw in (("One", dict(units='ALL')), ("Number 2", dict(units='COUNT', unit_count=2)), ("Number 3", dict(units='COUNT', unit_count=3))):
        for fit in (False, True):
            out.append(run_case(shape, ul, kw, fit))
save("r2_fit", out)
