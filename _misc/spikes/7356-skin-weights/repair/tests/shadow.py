# Issue #7356: a numpy re-statement of today's bone heat (single-segment bones, small meshes), used
# only to try the proposed native change "a ray may not be blocked by a triangle of its own point"
# before any build. Written from the reading of meshlaplacian.cc. Must never be shipped as a method.
import numpy as np

F = np.float32


def _norm(v):
    d = np.sqrt((v * v).sum(-1, keepdims=True))
    return np.where(d > 0, v / np.where(d > 0, d, 1), 0), d[..., 0]


def _closest(p, a, b):
    u = b - a
    lam = np.clip(((p - a) * u).sum(-1) / np.maximum((u * u).sum(-1), F(1e-30)), F(0), F(1))
    return a + u * lam[..., None]


def _visible(P, tris, TN, vert, target, skip_own):
    """Watertight ray test of one point towards one target, against all triangles, in float32."""
    start = P[vert].copy()
    vec = target - start
    start = start + vec * F(1e-5)
    vec = vec * (F(1.0) - F(2e-5))
    vec, dist = _norm(vec)
    kz = int(np.argmax(np.abs(vec)))
    kx, ky = (kz + 1) % 3, (kz + 2) % 3
    if vec[kz] < 0:
        kx, ky = ky, kx
    sx, sy, sz = vec[kx] / vec[kz], vec[ky] / vec[kz], F(1) / vec[kz]
    front = np.nonzero(TN @ vec < -1e-5)[0]
    if skip_own:
        front = front[~(tris[front] == vert).any(axis=1)]
    a, b, c = (P[tris[front, i]] - start for i in range(3))
    ax, ay = a[:, kx] - sx * a[:, kz], a[:, ky] - sy * a[:, kz]
    bx, by = b[:, kx] - sx * b[:, kz], b[:, ky] - sy * b[:, kz]
    cx, cy = c[:, kx] - sx * c[:, kz], c[:, ky] - sy * c[:, kz]
    u, v, w = cx * by - cy * bx, ax * cy - ay * cx, bx * ay - by * ax
    det = u + v + w
    inside = ~(((u < 0) | (v < 0) | (w < 0)) & ((u > 0) | (v > 0) | (w > 0))) & (det != 0)
    t = (u * a[:, kz] + v * b[:, kz] + w * c[:, kz]) * sz
    t = np.where(det < 0, -t, t)
    lam = t[inside & (t >= 0)] / np.abs(det[inside & (t >= 0)])
    own = (tris[front][inside & (t >= 0)] == vert).any(axis=1)
    hit = lam < dist
    return not hit.any(), bool(hit.any() and own[hit].all())


def heat(P, tris, root, tip, skip_own=False):
    """Returns (weights, number of point-bone rays blocked only by the point's own triangles)."""
    P, root, tip = P.astype(F), root.astype(F), tip.astype(F)
    n, m = len(P), len(root)
    e1, e2 = P[tris[:, 0]] - P[tris[:, 1]], P[tris[:, 1]] - P[tris[:, 2]]
    TN, _ = _norm(np.cross(e1, e2).astype(F))
    VN = np.zeros((n, 3), F)
    for i in range(3):
        np.add.at(VN, tris[:, i], TN)
    VN, _ = _norm(VN)

    D = np.zeros((n, m), F)
    C = np.zeros((n, m, 3), F)
    for j in range(m):
        C[:, j] = _closest(P, root[j], tip[j])
        d, dist = _norm(P - C[:, j])
        cos = (d * VN).sum(-1)
        D[:, j] = dist / (F(0.5) * (cos + F(1.001)))
    mind = D.min(axis=1)
    close = D <= (mind * (F(1) + F(1e-4)))[:, None]
    in_face = np.zeros(n, bool)
    in_face[tris.ravel()] = True
    src = np.zeros((n, m), bool)
    selfblocked = 0
    for i, j in zip(*np.nonzero(close)):
        if not in_face[i]:
            src[i, j] = True
            continue
        vis, own_only = _visible(P, tris, TN, i, C[i, j], skip_own)
        src[i, j] = vis
        selfblocked += own_only
    num = src.sum(axis=1)
    H = np.where(num > 0, num / np.maximum(mind, F(1e-4)) ** 2, 0).astype(np.float64)

    # Laplacian, as laplacian_system_construct_end builds it.
    v = [P[tris[:, i]] for i in range(3)]
    area = np.linalg.norm(np.cross(v[1] - v[0], v[2] - v[0]), axis=1).astype(F)
    cot = []
    for i in range(3):
        a, b = v[(i + 1) % 3] - v[i], v[(i + 2) % 3] - v[i]
        length = np.linalg.norm(np.cross(a, b).astype(F), axis=1)
        cot.append(np.where(length > np.finfo(F).eps, (a * b).sum(1) / np.where(length > 0, length, 1), 0).astype(F))
    L = [np.linalg.norm(v[(i + 2) % 3] - v[(i + 1) % 3], axis=1) for i in range(3)]
    obt = np.full(len(tris), -1)
    for i in (2, 1, 0):
        a, b = v[(i + 1) % 3] - v[i], v[(i + 2) % 3] - v[i]
        obt[(a * b).sum(1) < 0] = i
    va = np.zeros(n)
    for i in range(3):
        right = (cot[(i + 1) % 3] * L[(i + 1) % 3] ** 2 + cot[(i + 2) % 3] * L[(i + 2) % 3] ** 2) * F(0.25)
        flat = np.where(obt == i, area * F(0.5), area * F(0.25))
        np.add.at(va, tris[:, i], np.where(obt >= 0, flat, right))
    va = np.where(va != 0, 0.5 / np.where(va != 0, va, 1), 0)
    edges = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    _, inv, cnt = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    use = cnt[inv.ravel()].reshape(3, len(tris))  # edges (0,1), (1,2), (2,0)
    t = [cot[0] / use[1], cot[1] / use[2], cot[2] / use[0]]
    M = np.zeros((n, n))
    np.add.at(M, (np.arange(n), np.arange(n)), H)
    for k in range(3):
        i, j, o = tris[:, k], tris[:, (k + 1) % 3], tris[:, (k + 2) % 3]
        for row, col in ((i, j), (j, i)):
            np.add.at(M, (row, col), -t[(k + 2) % 3] * va[row])
            np.add.at(M, (row, row), t[(k + 2) % 3] * va[row])
    p = np.where(num > 0, 1.0 / np.maximum(num, 1), 0)
    X = np.linalg.solve(M, src * (H * p)[:, None])
    W = np.where(X < 0.025, 0, np.where(X < 0.05, (X - 0.025) / 0.025 * 0.05, X))
    return W, selfblocked
