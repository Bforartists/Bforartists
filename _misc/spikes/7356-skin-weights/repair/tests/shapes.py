# Issue #7356: smallest scripted reproductions of each failure of today's automatic weights.
# Must never: read or write any file of the test set.
import math
import numpy as np
from common import mesh_from, armature_from


def tube(n=12, rings=9, r=0.15, z0=0.0, z1=1.0, caps=True, hole=False, inward=False):
    V, F = [], []
    for i in range(rings):
        z = z0 + (z1 - z0) * i / (rings - 1)
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(rings - 1):
        for k in range(n):
            if hole and i == 3 and k in (0, 1):
                continue
            a, b = i * n + k, i * n + (k + 1) % n
            F.append((a, b, b + n, a + n))
    if caps:
        lo, hi = len(V), len(V) + 1
        V += [(0, 0, z0 - r * 0.6), (0, 0, z1 + r * 0.6)]
        for k in range(n):
            F.append((lo, (k + 1) % n, k))
            top = (rings - 1) * n
            F.append((hi, top + k, top + (k + 1) % n))
    if inward:
        F = [tuple(reversed(f)) for f in F]
    return V, F


def sphere(c, r, n=12, m=8):
    V = [(c[0], c[1], c[2] - r)]
    for j in range(1, m):
        t = math.pi * j / m
        for k in range(n):
            a = 2 * math.pi * k / n
            V.append((c[0] + r * math.sin(t) * math.cos(a), c[1] + r * math.sin(t) * math.sin(a),
                      c[2] - r * math.cos(t)))
    V.append((c[0], c[1], c[2] + r))
    F = [(0, 1 + (k + 1) % n, 1 + k) for k in range(n)]
    for j in range(m - 2):
        for k in range(n):
            a, b = 1 + j * n + k, 1 + j * n + (k + 1) % n
            F.append((a, b, b + n, a + n))
    top, base = len(V) - 1, 1 + (m - 2) * n
    F += [(top, base + k, base + (k + 1) % n) for k in range(n)]
    return V, F


def merge(*parts):
    V, F = [], []
    for v, f in parts:
        o = len(V)
        V += list(v)
        F += [tuple(i + o for i in x) for x in f]
    return V, F


BONES = [("A", (0, 0, 0.0), (0, 0, 0.5), None), ("B", (0, 0, 0.5), (0, 0, 1.0), "A")]


def degenerate_face(V, F):
    """A sliver with three points on one line hanging off the top cap: zero area."""
    V = list(V)
    top = len(V) - 1
    z = V[top][2]
    V += [(0, 0, z + 0.05), (0, 0, z + 0.10)]
    return V, list(F) + [(top, top + 1, top + 2)]


def doubled(V, F):
    """One vertex split in two at the same place, joined by zero-area triangles."""
    V = list(V)
    V.append(V[20])
    new = len(V) - 1
    F = [tuple(x) for x in F]
    done = False
    for i, f in enumerate(F):
        if 20 in f and not done:
            F[i] = tuple(new if j == 20 else j for j in f)
            done = True
    F.append((20, new, 21))
    return V, F


CASES = {
    # name: (mesh builder, bones)
    "capsule": (lambda: tube(), BONES),
    "two_spheres": (lambda: merge(sphere((0, 0, 0.23), 0.2), sphere((0.6, 0, 0.23), 0.2)), BONES),
    "eyeball_inside": (lambda: merge(tube(r=0.3), sphere((0.05, 0, 0.8), 0.08)), BONES),
    "sleeve_over_arm": (lambda: merge(tube(r=0.1), tube(r=0.16, z0=0.1, z1=0.9, caps=False)), BONES),
    "open_tube": (lambda: tube(caps=False), BONES),
    "holed_tube": (lambda: tube(hole=True), BONES),
    "inward_normals": (lambda: tube(inward=True), BONES),
    "degenerate_face": (lambda: degenerate_face(*tube()), BONES),
    "doubled_vertex": (lambda: doubled(*tube()), BONES),
    "loose_vertex": (lambda: merge(tube(), ([(0.4, 0, 0.5)], [])), BONES),
    "loose_triangle_far": (lambda: merge(tube(), ([(2, 0, 0.5), (2.01, 0, 0.5), (2, 0.01, 0.5)], [(0, 1, 2)])), BONES),
}


def build(name, size=1.0):
    mesh, bones = CASES[name]
    V, F = mesh()
    V = [tuple(size * c for c in v) for v in V]
    B = [(n, tuple(size * c for c in h), tuple(size * c for c in t), p) for n, h, t, p in bones]
    return mesh_from(name, V, F), armature_from(B)
