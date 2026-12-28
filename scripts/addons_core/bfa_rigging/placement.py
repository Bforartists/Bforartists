# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Rays through the meshes of the scene: every surface a ray crosses, which object is the body on it, and the socket
nearest to it. Pure functions, no UI, no GPU: the same code serves the 3D View and the headless tests.
"""
from mathutils import Vector

EPS = 1e-4          # the second cast starts this far past the entry point (metres)
MAX_HITS = 24       # a ray is followed through at most this many surfaces (clothes make several)
SOCKET_DEPTH_SLACK = 0.10   # a socket may lie this far (m) before the entry or behind the exit of the body on the ray
SHELL_THIN = 0.02           # a first object thinner than this (m) along the ray counts as a shell (clothes)
SHELL_GAP = 0.10            # ... and the body may start up to this far behind its inner surface


def all_hits(depsgraph, origin, direction, max_dist):
    """Every surface the ray crosses, near to far: list of dict(location, normal, obj, face, t)."""
    scene = depsgraph.scene
    d = Vector(direction).normalized()
    o = Vector(origin)
    hits, travelled = [], 0.0
    for _ in range(MAX_HITS):
        hit, loc, nor, face, obj, _m = scene.ray_cast(depsgraph, o, d, distance=max_dist - travelled)
        if not hit:
            break
        t = (loc - Vector(origin)).dot(d)
        hits.append(dict(location=loc.copy(), normal=nor.copy(), obj=obj, face=face, t=t))
        o = loc + d * EPS
        travelled = (o - Vector(origin)).dot(d)
        if travelled >= max_dist:
            break
    return hits


def pick_body(depsgraph, hits, target=None):
    """
    Which object is "the body" on this ray. The drop target if one is named. Otherwise the object of the first hit,
    unless other objects start inside the span of that object's hits, or just behind it when the first object is a thin
    shell (under 2 cm along the ray, body within 10 cm behind it; a shirt or trousers shell), and one of them is thicker
    along the ray: then that one. Then, if that object's parent is also crossed by the ray, the parent (clothes are
    children of the body). Two separate meshes in line are never mixed up: the nearer one wins. Not the object with the
    most vertices: that is often a dense mesh behind the one aimed at.
    """
    objs = []
    for h in hits:
        if h["obj"] is not None and h["obj"] not in objs:
            objs.append(h["obj"])
    if target is not None:
        return target if target in objs else None
    # curves, text and metaballs are hit by the ray but are never a character
    objs = [o for o in objs if o.type == 'MESH']
    if not objs:
        return None

    def span(o):
        t = [h["t"] for h in hits if h["obj"] == o]
        return t[0], t[-1], (t[1] - t[0] if len(t) > 1 else 0.0)
    first = objs[0]
    s0, s1, th = span(first)
    first_exit = [h["t"] for h in hits if h["obj"] == first][1:2] or [s0]
    first_exit = first_exit[0]
    best, best_th = first, th
    for o in objs[1:]:
        o0, _o1, oth = span(o)
        # a thin shell lying on the body (the front of a shirt)
        lies_on = th < SHELL_THIN and 0 <= o0 - first_exit <= SHELL_GAP
        # starts inside the first object's span, or behind a thin shell, and is thicker
        if (s0 <= o0 <= s1 or lies_on) and oth > best_th:
            best, best_th = o, oth
    # clothes parented to the body: the body is the parent when the ray crosses it too
    while best.parent is not None and best.parent in objs:
        best = best.parent
    return best


def find_socket(origin, direction, sockets, radius=0.05, t_range=None):
    """sockets: list of (name, world position). Returns (index, position, distance) of the nearest
    socket within `radius` of the ray LINE (in front of the origin), or None.
    t_range=(t0, t1): only sockets whose distance along the ray lies in this range count (depth test)."""
    d = Vector(direction).normalized()
    best = None
    for i, (_n, head) in enumerate(sockets):
        v = Vector(head) - Vector(origin)
        t = v.dot(d)
        if t <= 0 or (t_range is not None and not (t_range[0] <= t <= t_range[1])):
            continue
        dist = (v - d * t).length
        if dist <= radius and (best is None or dist < best[2]):
            best = (i, Vector(head), dist)
    return best
