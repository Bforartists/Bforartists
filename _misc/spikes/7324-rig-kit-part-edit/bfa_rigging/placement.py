# SPDX-License-Identifier: GPL-2.0-or-later
"""Placement by "centre of thickness" (pure functions, no UI, no GPU).

A ray through the mesh gives an entry and an exit point. The joint goes halfway between them.
The same code serves the viewport (a view built from the 3D View region) and the headless tests
(a view built from a matrix). A "view" is any object with two methods:
    ray_at(xy)    -> (origin, direction)  world space, direction normalised
    project(pt)   -> (x, y) or None       the same 2D space as ray_at
"""
from mathutils import Vector, Matrix

EPS = 1e-4          # the second cast starts this far past the entry point (metres)
MAX_HITS = 24       # a ray is followed through at most this many surfaces (clothes make several)
SOCKET_DEPTH_SLACK = 0.10   # a socket may lie this far (m) before the entry or behind the exit of the body on the ray
SHELL_THIN = 0.02           # a first object thinner than this (m) along the ray counts as a shell (clothes)
SHELL_GAP = 0.10            # ... and the body may start up to this far behind its inner surface
MIN_THICK = 1e-3    # a "thickness" below 1 mm is a graze, not a body: doubtful
_body_cache = {}    # (object name) -> evaluated vertex count, filled per call of pick_body
CASTS = [0]         # 7178v2: scene ray casts made by all_hits (the tube finder reports them as the seed cost)


def all_hits(depsgraph, origin, direction, max_dist):
    """Every surface the ray crosses, near to far: list of dict(location, normal, obj, face, t)."""
    scene = depsgraph.scene
    d = Vector(direction).normalized()
    o = Vector(origin)
    hits, travelled = [], 0.0
    for _ in range(MAX_HITS):
        CASTS[0] += 1       # 7178v2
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


BODY_RULE = "first_enclosed"      # or "largest" (the first prototype's rule, kept for the comparison test)


def _vcount(depsgraph, o):
    # a bevelled curve is hit by scene.ray_cast but its evaluated data is a Curve (no vertices): count 0, never raise
    return len(getattr(o.evaluated_get(depsgraph).data, "vertices", ()))


def pick_body(depsgraph, hits, target=None):
    """Which object is "the body" on this ray. The drop target if one is named. Otherwise (BODY_RULE):
    "first_enclosed" (default): the object of the first hit, unless other objects start inside the span of that
      object's hits, or just behind it when the first object is a thin shell (under 2 cm along the ray, body within
      10 cm behind it; a shirt or trousers shell), and one of them is thicker along the ray: then that one.
      Then, if that object's parent is also crossed by the ray, the parent (clothes are children of the body).
      Two separate meshes in line are never mixed up: the nearer one wins.
    "largest": the object with the most evaluated vertices among those crossed. It sent 53 of 390 drops on the 3k
      sculpt into the 198k sculpt that stands behind it (review), so it is not the default."""
    objs = []
    for h in hits:
        if h["obj"] is not None and h["obj"] not in objs:
            objs.append(h["obj"])
    if target is not None:
        return target if target in objs else None
    objs = [o for o in objs if o.type == 'MESH']      # curves, text and metaballs are hit by the ray but are never a character
    if not objs:
        return None
    if BODY_RULE == "largest":
        best, best_n = None, -1
        for o in objs:
            n = _vcount(depsgraph, o)
            if n > best_n:
                best, best_n = o, n
        return best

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
        lies_on = th < SHELL_THIN and 0 <= o0 - first_exit <= SHELL_GAP      # a thin shell lying on the body (front of a shirt)
        if (s0 <= o0 <= s1 or lies_on) and oth > best_th:        # starts inside the first object's span, or behind a thin shell, and is thicker
            best, best_th = o, oth
    while best.parent is not None and best.parent in objs:   # clothes parented to the body: the body is the parent when the ray crosses it too
        best = best.parent
    return best


def thickness_centre(depsgraph, origin, direction, max_dist, target=None, max_thickness=None):
    """-> (centre, entry, exit, thickness, object, confident).
    First surface of the body along the ray = entry; the next surface of the SAME object = exit.
    confident is False when there is no exit, the thickness is below 1 mm, or above max_thickness
    (a ray that runs along a limb crosses the whole body: the thickness is far more than a limb)."""
    d = Vector(direction).normalized()
    hits = all_hits(depsgraph, origin, d, max_dist)
    body = pick_body(depsgraph, hits, target)
    if body is None:
        return None, None, None, 0.0, None, False
    mine = [h for h in hits if h["obj"] == body]
    entry = mine[0]["location"]
    if len(mine) < 2:
        return entry.copy(), entry, None, 0.0, body, False
    exit_ = mine[1]["location"]
    thick = (exit_ - entry).length
    ok = thick >= MIN_THICK and (max_thickness is None or thick <= max_thickness)
    return (entry + exit_) / 2, entry, exit_, thick, body, ok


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


def longest_axis(depsgraph, obj):
    """World direction of the object's longest bounding-box side (unit), its length, and the 8 world corners."""
    ev = obj.evaluated_get(depsgraph)
    M = obj.matrix_world
    c = [M @ Vector(v) for v in ev.bound_box]
    sides = [c[4] - c[0], c[3] - c[0], c[1] - c[0]]       # local X, Y, Z sides in world
    s = max(sides, key=lambda v: v.length)
    return s.normalized(), s.length, c


def orient_template(depsgraph, obj, root_pos, template):
    """Stand-in for the plan's "follow the limb" step: turn the template so its long axis (root -> end marker)
    lies along the object's longest bounding-box axis. Sign: the second marker goes to the side of the drop
    point that has more of the object's bounding box ahead. Returns a 3x3 rotation matrix."""
    ax, _ln, corners = longest_axis(depsgraph, obj)
    ends = [Vector(v) for k, v in template["markers"].items() if k != template["root"]]
    t_axis = max(ends, key=lambda v: v.length).normalized()
    proj = [(cn - root_pos).dot(ax) for cn in corners]
    if -min(proj) > max(proj):
        ax = -ax
    return t_axis.rotation_difference(ax).to_matrix()


def place_part(depsgraph, view, drop_xy, template, target=None, frame=None, scale=1.0,
               sockets=None, max_dist=1.0e7, snap_radius=0.05, orient=None):
    """Place a part under a drop point.
    template: dict(root=name, markers={name: Vector offset from root in the character's rest frame}).
    frame: 3x3 matrix from the rest frame to world; None = the hit object's own rotation.
    Side: L when the root lands at local X >= 0 of the hit object, else R; on R the template is mirrored in X
    (orient=None only; a left arm template turns into a right arm).
    orient: None (use frame) or "longest_axis" (turn the template along the hit object's longest bounding-box axis).
    template["max_thickness"] (optional, metres): a ray thicker than this is doubtful.
    Returns dict(state, markers={name: dict(pos, confident, entry, exit, thickness)}, ray, socket, root).
    state: 'miss' (root ray hit nothing), 'doubtful' (some marker unconfident), 'ok'."""
    root = template["root"]
    o, d = view.ray_at(drop_xy)
    out = dict(state="miss", markers={}, ray=(Vector(o), Vector(d)), socket=None, root=root, object=None)
    mt = template.get("max_thickness")
    c, en, ex, th, obj, conf = thickness_centre(depsgraph, o, d, max_dist, target, mt)
    if c is None:
        return out
    out["object"] = obj
    # depth test: a socket counts only inside the first body's thickness on the ray, or within SOCKET_DEPTH_SLACK of it
    t_range = None
    if en is not None:
        t0 = (Vector(en) - Vector(o)).dot(d)
        t1 = (Vector(ex) - Vector(o)).dot(d) if ex is not None else t0
        t_range = (t0 - SOCKET_DEPTH_SLACK, t1 + SOCKET_DEPTH_SLACK)
    snap = find_socket(o, d, sockets, snap_radius, t_range) if (sockets and conf) else None   # a doubtful (too thick) ray never snaps
    if snap is not None:
        out["socket"] = dict(index=snap[0], name=sockets[snap[0]][0], position=snap[1], distance=snap[2])
        c, conf = snap[1], True
    mw = obj.matrix_world
    out["side"] = "R" if (mw.inverted() @ Vector(c)).x < 0 else "L"
    if frame is None:
        frame = mw.to_3x3().normalized()
    frame = Matrix(frame).to_3x3()
    if orient is None and out["side"] == "R":
        frame = frame @ Matrix.Diagonal((-1, 1, 1))
    if orient == "longest_axis":
        frame = orient_template(depsgraph, obj, Vector(c), template)
        out["frame"] = frame
    out["markers"][root] = dict(pos=Vector(c), confident=bool(conf), entry=en, exit=ex, thickness=th)
    for name, off in template["markers"].items():
        if name == root:
            continue
        guess = Vector(c) + frame @ (Vector(off) * scale)
        xy = view.project(guess)
        m = None
        if xy is not None:
            ro, rd = view.ray_at(xy)
            c2, en2, ex2, th2, obj2, conf2 = thickness_centre(depsgraph, ro, rd, max_dist, obj, mt)
            if c2 is not None:
                m = dict(pos=Vector(c2), confident=bool(conf2), entry=en2, exit=ex2, thickness=th2)
        if m is None:      # the ray missed the mesh: keep the template point and say so
            m = dict(pos=guess, confident=False, entry=None, exit=None, thickness=0.0)
        out["markers"][name] = m
    out["state"] = "ok" if all(m["confident"] for m in out["markers"].values()) else "doubtful"
    return out
