# Issue #7356 review: own scene builders, native call, bend measure and an independent numpy
# restatement of the bone heat solver. Must never save or change a test file.
import bpy, os, sys, json, math
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLIT = os.environ.get("SKIN_RIGS", "testdata/rigs")
F = np.float32
EPS = F(np.finfo(F).eps)
Q = 2.0 ** -20  # one float step between 8 and 16: coordinates on this grid move by 8 without rounding


def character(subject, engine="rigify", origin=True, quant=False):
    """Vertices, polygons, bones [(name, head, tail, parent)] of the first mesh, world space, float64."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SPLIT, f"{engine}__{subject}.blend"), load_ui=False, use_scripts=False)
    pre = {"rigify": "RIG ", "mixamo": "MX RIG "}[engine]
    rig = [o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith(pre)][0]
    ms = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
    ob = max(ms, key=lambda o: len(o.data.vertices))
    V = np.array([(ob.matrix_world @ v.co)[:] for v in ob.data.vertices], np.float64)
    P = [list(p.vertices) for p in ob.data.polygons]
    B = []
    for b in rig.data.bones:
        if b.use_deform:
            p = b.parent
            while p and not p.use_deform:
                p = p.parent
            B.append([b.name, np.array(rig.matrix_world @ b.head_local), np.array(rig.matrix_world @ b.tail_local), p.name if p else None])
    if origin:  # feet on the ground, body in the middle, as an artist would model it
        o = np.array([(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, V[:, 2].min()])
        V = V - o
        for b in B:
            b[1], b[2] = b[1] - o, b[2] - o
    if quant:
        V = np.round(V / Q) * Q
        for b in B:
            b[1], b[2] = np.round(b[1] / Q) * Q, np.round(b[2] / Q) * Q
    return V, P, B


def arm_shape(n=16, rings=33, inward=False):
    """inward: faces turned inside out, a control: then a point's own faces cannot stop its ray.
    Own shape: a bent, tapering arm, three bones, slightly uneven so nothing is symmetric."""
    rng = np.random.default_rng(7)
    V, P = [], []
    for i in range(rings):
        t = i / (rings - 1)
        c = np.array([0.7 * t, 0.06 * math.sin(math.pi * t), 1.4])
        r = 0.055 - 0.025 * t + 0.008 * math.sin(6 * t)
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append(c + r * np.array([0, math.cos(a), math.sin(a)]) * (1 + rng.uniform(-.04, .04)))
        if i:
            for k in range(n):
                a, b = (i - 1) * n + k, (i - 1) * n + (k + 1) % n
                P.append([a, b, b + n, a + n])
    P.append(list(range(n))[::-1]); P.append([(rings - 1) * n + k for k in range(n)])
    j = [np.array([x, 0.06 * math.sin(math.pi * x / 0.7), 1.4]) for x in (0.0, .3, .58, .7)]
    B = [["upper", j[0], j[1], None], ["fore", j[1], j[2], "upper"], ["hand", j[2], j[3], "fore"]]
    return np.array(V), [p[::-1] for p in P] if inward else P, B


def empty():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build(V, P, B, objmat=None):
    """Fresh scene. objmat: 4x4 put on both objects instead of into the data."""
    empty()
    me = bpy.data.meshes.new("m"); me.from_pydata(V.tolist(), [], P); me.update()
    ob = bpy.data.objects.new("m", me); bpy.context.scene.collection.objects.link(ob)
    ad = bpy.data.armatures.new("a"); ao = bpy.data.objects.new("a", ad); bpy.context.scene.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode="EDIT")
    for n, h, t, p in B:
        e = ad.edit_bones.new(n); e.head, e.tail = h.tolist(), t.tolist()
    for n, h, t, p in B:
        if p:
            ad.edit_bones[n].parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    if objmat is not None:
        ob.matrix_world = objmat; ao.matrix_world = objmat
    bpy.context.view_layer.update()
    return ob, ao


def native(ob, ao):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True); ao.select_set(True); bpy.context.view_layer.objects.active = ao
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    return weights(ob, ao)


def weights(ob, ao):
    names = [b.name for b in ao.data.bones if b.use_deform]
    col = {g.index: names.index(g.name) for g in ob.vertex_groups if g.name in names}
    W = np.zeros((len(ob.data.vertices), len(names)))
    for v in ob.data.vertices:
        for g in v.groups:
            if g.group in col:
                W[v.index, col[g.group]] = g.weight
    return W


def arrays(ob, ao):
    """What the solver sees, float32."""
    me = ob.data; me.calc_loop_triangles()
    T = np.array([t.vertices[:] for t in me.loop_triangles])
    def m4(M, X):
        M = np.array(M, F); X = np.array(X, F)
        return (X[:, 0:1] * M[:3, 0] + X[:, 1:2] * M[:3, 1] + M[:3, 2] * X[:, 2:3] + M[:3, 3]).astype(F)
    co = np.empty(len(me.vertices) * 3, F); me.vertices.foreach_get("co", co)
    bs = [b for b in ao.data.bones if b.use_deform]
    return (m4(ob.matrix_world, co.reshape(-1, 3)), T, m4(ao.matrix_world, [b.head_local[:] for b in bs]),
            m4(ao.matrix_world, [b.tail_local[:] for b in bs]))


def nrm(v):
    d = np.sqrt((v * v).sum(-1))
    return v / np.where(d > 0, d, 1)[..., None], d


def bend_share(W, ao, joint):
    names = [b.name for b in ao.data.bones if b.use_deform]
    b = ao.data.bones[joint]
    m = [names.index(x.name) for x in [b] + list(b.children_recursive) if x.name in names]
    s = W.sum(1)
    return np.where(s > 0, W[:, m].sum(1) / np.where(s > 0, s, 1), 0)


def bend_diff(V, Wa, Wb, ao, joints):
    """Metres between the two shapes when each joint is bent 90 degrees: (worst, mean of moved points)."""
    worst, pts = 0.0, None
    for j in joints:
        b = ao.data.bones[j]
        ax = np.array(b.matrix_local.to_3x3().col[0]); h = np.array(b.head_local)
        R = np.array(Matrix.Rotation(math.pi / 2, 3, Vector(ax)))
        X = np.array([v.co[:] for v in V.data.vertices]) - h
        d = (X @ R.T - X) * (bend_share(Wa, ao, j) - bend_share(Wb, ao, j))[:, None]
        l = np.linalg.norm(d, axis=1)
        pts = l if pts is None else np.maximum(pts, l)
    return float(pts.max()), float(np.percentile(pts, 99)), float(pts.mean())


# ------------------------------------------------------------ independent restatement of the solver

def visible(P, T, N, v, end, own="block", start_mode="native", ft=F):
    """True when nothing blocks. own: 'block' as today, 'skip' ignores triangles holding the point,
    'skippos' also those that hold another point at the same place."""
    p = P[v]
    vec = end - p
    start = p + vec * ft(1e-5) if start_mode == "native" else p + vec * ft(start_mode)
    vec, dist = nrm(vec * ft(1.0 - 2e-5))
    k = np.nonzero(N @ vec < -1e-5)[0]
    if own == "skip":
        k = k[~(T[k] == v).any(1)]
    elif own == "skippos":
        same = np.nonzero((P == p).all(1))[0]
        k = k[~np.isin(T[k], same).any(1)]
    kz = int(np.argmax(np.abs(vec))); kx = (kz + 1) % 3; ky = (kx + 1) % 3
    if vec[kz] < 0:
        kx, ky = ky, kx
    iz = ft(1) / vec[kz]; sx, sy = vec[kx] * iz, vec[ky] * iz
    a, b, c = (P[T[k, i]] - start for i in range(3))
    ax, ay = a[:, kx] - sx * a[:, kz], a[:, ky] - sy * a[:, kz]
    bx, by = b[:, kx] - sx * b[:, kz], b[:, ky] - sy * b[:, kz]
    cx, cy = c[:, kx] - sx * c[:, kz], c[:, ky] - sy * c[:, kz]
    u, w1, w2 = cx * by - cy * bx, ax * cy - ay * cx, bx * ay - by * ax
    det = u + w1 + w2
    ok = ~(((u < 0) | (w1 < 0) | (w2 < 0)) & ((u > 0) | (w1 > 0) | (w2 > 0))) & (det != 0)
    t = (u * a[:, kz] + w1 * b[:, kz] + w2 * c[:, kz]) * iz
    ok &= ~(np.where(det < 0, -t, t) < 0)
    lam = t[ok] / det[ok]
    hit = lam < dist
    hk = k[ok][hit]
    return len(hk) == 0, hk, lam[hit]


def heat(P, T, R, E, own="block", start_mode="native", ft=F, solve=True):
    P, R, E = P.astype(ft), R.astype(ft), E.astype(ft)
    n, m = len(P), len(R)
    N, _ = nrm(np.cross(P[T[:, 0]] - P[T[:, 1]], P[T[:, 1]] - P[T[:, 2]]).astype(ft))
    VN = np.zeros((n, 3), ft)
    for i in range(3):
        np.add.at(VN, T[:, i], N)
    VN, _ = nrm(VN)
    U = E - R; C = np.zeros((n, m, 3), ft); D = np.zeros((n, m), ft)
    for j in range(m):
        uu = (U[j] * U[j]).sum()
        l = np.clip(((P - R[j]) * U[j]).sum(1) / uu, 0, 1).astype(ft) if uu > 0 else np.zeros(n, ft)
        C[:, j] = R[j] + U[j] * l[:, None]
        d, L = nrm(P - C[:, j])
        D[:, j] = L / (ft(.5) * ((d * VN).sum(1) + ft(1.001)))
    md = D.min(1)
    near = D <= (md * (ft(1) + ft(1e-4)))[:, None]
    used = np.zeros(n, bool); used[T.ravel()] = True
    S = np.zeros((n, m), bool); own_only = other = 0; blockers = []
    for v, j in zip(*np.nonzero(near)):
        ok, hk, lam = visible(P, T, N, v, C[v, j], own, start_mode, ft) if used[v] else (True, [], [])
        S[v, j] = ok
        if not ok:
            if (T[hk] == v).any(1).all():
                own_only += 1
            else:
                other += 1; blockers.append((int(v), int(j), float(np.min(lam)), float(np.linalg.norm(C[v, j] - P[v]))))
    num = S.sum(1)
    H = np.where(num > 0, num / np.maximum(md, 1e-4).astype(float) ** 2, 0.0)
    info = dict(own_only=own_only, other=other, cold=int((num == 0).sum()), blockers=blockers, S=S, H=H)
    if not solve:
        return None, info
    # Laplacian with the native area and cotangent rules
    cot = np.zeros((len(T), 3), ft); L2 = np.zeros((len(T), 3), ft); ang = np.zeros((len(T), 3))
    for i in range(3):
        a, b = P[T[:, (i + 1) % 3]] - P[T[:, i]], P[T[:, (i + 2) % 3]] - P[T[:, i]]
        cl = np.linalg.norm(np.cross(a, b).astype(ft), axis=1); dt = (a * b).sum(1)
        cot[:, i] = np.where(cl > EPS, dt / np.where(cl > 0, cl, 1), 0)
        ang[:, i] = dt; o = P[T[:, (i + 2) % 3]] - P[T[:, (i + 1) % 3]]; L2[:, i] = (o * o).sum(1)
        area = cl * .5
    obt = np.where(ang[:, 0] < 0, 0, np.where(ang[:, 1] < 0, 1, np.where(ang[:, 2] < 0, 2, -1)))
    va = np.zeros(n)
    for i in range(3):
        o1, o2 = (i + 1) % 3, (i + 2) % 3
        r = (cot[:, o1] * L2[:, o1] + cot[:, o2] * L2[:, o2]) * .25
        np.add.at(va, T[:, i], np.where(obt < 0, r, np.where(obt == i, area, area * .5)))
    va = np.where(va != 0, .5 / np.where(va != 0, va, 1), 0)
    cnt = {}
    for t in T.tolist():
        for i in range(3):
            e = tuple(sorted((t[(i + 1) % 3], t[(i + 2) % 3]))); cnt[e] = cnt.get(e, 0) + 1
    M = np.diag(H)
    for i in range(3):
        a, b = T[:, (i + 1) % 3], T[:, (i + 2) % 3]
        w = cot[:, i] / np.array([cnt[tuple(sorted(e))] for e in zip(a.tolist(), b.tolist())])
        np.add.at(M, (a, a), w * va[a]); np.add.at(M, (b, b), w * va[b])
        np.add.at(M, (a, b), -w * va[a]); np.add.at(M, (b, a), -w * va[b])
    info["M"] = M
    try:
        X = np.linalg.solve(M, np.where(S, (H / np.maximum(num, 1))[:, None], 0))
    except np.linalg.LinAlgError:
        info["singular"] = True
        return np.zeros((n, m)), info
    X = X.astype(F)
    return np.where(X < .025, 0, np.where(X < .05, (X - .025) / .025 * .05, X)).astype(float), info


def cmp(A, B):
    d = np.abs(A - B).max(1)
    return dict(max=round(float(d.max()), 4), mean=round(float(d.mean()), 5), over05=int((d > .05).sum()), n=len(d))


def save(name, o):
    f = os.path.join(HERE, "results", name)
    if os.environ.get("ONLY") and os.path.exists(f):  # a partial run is merged into the full result
        o = {**json.load(open(f)), **o}
    json.dump(o, open(os.path.join(HERE, "results", name), "w"), indent=1, default=float)


JOINTS = {"biped_light": ["DEF-forearm.L", "DEF-shin.L", "DEF-upper_arm.L", "DEF-thigh.L"],
          "biped_heavy": ["DEF-forearm.L", "DEF-shin.L", "DEF-upper_arm.L", "DEF-thigh.L"],
          "body_male_realistic": ["DEF-forearm.L", "DEF-shin.L", "DEF-upper_arm.L", "DEF-thigh.L", "DEF-f_index.02.L"],
          "hand_realistic": ["DEF-f_index.01.L", "DEF-f_index.02.L", "DEF-f_middle.02.L"],
          "quad_dog": ["DEF-shin.L", "DEF-thigh.L", "DEF-front_shin.L", "DEF-front_thigh.L"],
          "head_stylized": ["DEF-jaw", "DEF-spine.006"], "arm_shape": ["fore", "hand"], "arm_inward": ["fore", "hand"]}


def joints(s, ao):
    j = [x for x in JOINTS.get(s, []) if x in ao.data.bones]
    return j or [b.name for b in sorted(ao.data.bones, key=lambda b: -len(b.children_recursive)) if b.parent][:4]


def subject(s, quant=False):
    if s.startswith("arm_"):
        V, P, B = arm_shape(inward=s == "arm_inward")
        if quant:
            V = np.round(V / Q) * Q; B = [[n, np.round(h / Q) * Q, np.round(t / Q) * Q, p] for n, h, t, p in B]
        return V, P, B
    return character(s, quant=quant)
