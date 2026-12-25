# What it is: "Volume Weights" prototype, part 5: the joint ring (issue #7356). The radius of a bone's envelope
#   sets how wide the blend between that bone and its parent is, as local terms of the same heat balance.
# Must never: derive weights or falloffs from distances through the cubes (only straight distances in open
#   space are used), copy other skinning code, change the envelope deformation, or save files.
"""The joint ring as part of the heat balance. Base: the core method with bone cores of real thickness
(vh_core): every cube of a bone's core is tied to that bone by one extra link.

1. Natural field w0: ties only, solved by the core's own solver (controls.py).
2. Ring smaller than the body at the joint (factor < 1): in the zone of the joint every cube gets one more link,
   of strength K = (cube / length)^2, to the target g. g = w0, except that the share the two bones own together
   (w0_p + w0_c) is handed to the bone on the cube's side of the ring plane.
3. Ring larger (factor > 1): the cores of the two bones are not tied within a distance d of the joint.
All are links of one balance with targets that sum to 1: the weights sum to 1 and stay in 0..1.

Blend width = natural width x ring factor, roughly: both maps are measured on a round tube. At factor 1 neither
term exists, so an untouched ring changes nothing.
"""
import numpy as np
from mathutils import Vector

import vh_solve

# Final merge: the ring is a FACTOR on the natural blend, so that an untouched ring (factor 1) adds no term at
# all and the weights are exactly those of the method without rings. Both tables were measured on a tube with
# cores of 0.5 x radius and tie 100 (tests/maps.py); widths as a share of the natural width.
NATURAL_WIDTH = 1.53   # natural blend width / body radius (1.49 at 5 cubes per radius, 1.57 at 8)
NARROWER = ((0.0, 0.21, 0.25, 0.40, 0.50, 0.63, 0.755, 0.88, 0.963, 0.99, 1.0),     # width factor
            (20.0, 16.7, 10.0, 5.56, 4.0, 2.86, 2.0, 1.25, 0.667, 0.333, 0.0))     # body radius / screening length
WIDER = ((1.0, 1.037, 1.46, 2.43, 3.45, 4.5, 6.6),                                  # width factor
         (0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 6.0))                                       # free length / body radius
# The coarsest level is inverted as a dense matrix. A local drag has about a thousand unknowns, and inverting
# that costs seconds with the bundled numpy, far more than solving it. Stop coarsening later instead.
COARSEST = 300
# A warm start stops too early at the core's tolerance: a weak pull leaves a small residual and a large error.
WARM_TOL = 0.2
ZONE = 4.0             # a joint's zone reaches this many body radii
OWNED = 0.5            # the pair must own this share of a cube before the ring may move it


def factor_of(radius, joint):
    """Ring size as a factor on the measured one; 1 = untouched."""
    f = radius / joint["body"]
    return 1.0 if abs(f - 1) < 1e-6 else f


def free_length(factor, radius):
    """How far from the joint the two cores are let go to widen the blend by `factor`."""
    return float(np.interp(factor, *WIDER) * radius)


def screen_length(factor, radius):
    """Screening length that narrows the blend to `factor`; None when the ring does not narrow."""
    if factor >= 1:
        return None
    inverse = float(np.interp(factor, *NARROWER))
    return radius / inverse if inverse > 0 else None


def unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v * 0


def deform_parent(bone, c, bones, segments, index, matrix):
    """Number of the deform bone this one hangs on, or None. Generated rigs hang deform bones under control bones
    that lie exactly on another deform bone (or on its two halves): such a control bone stands for that bone."""
    below = {b.name for b in bone.children_recursive}
    head = segments[c][0]
    parent = bone.parent
    while parent is not None:
        if parent.name in index:
            return index[parent.name]
        if matrix is not None:
            a, z = matrix(parent.head_local), matrix(parent.tail_local)
            axis, length = unit(z - a), max(np.linalg.norm(z - a), 1e-12)
            best = None
            for i, (h, t) in enumerate(segments):
                if i == c or bones[i].name in below:
                    continue
                lies = all(-0.02 * length <= (x - a) @ axis <= 1.02 * length and
                           np.linalg.norm((x - a) - ((x - a) @ axis) * axis) < 0.02 * length for x in (h, t))
                if lies and np.linalg.norm(t - h) > 0.2 * length:
                    d = min(np.linalg.norm(h - head), np.linalg.norm(t - head))
                    if best is None or d < best[0]:
                        best = (d, i)
            # The control bone under which this very bone lies is not its parent, only its own twin.
            if best is not None:
                return best[1]
        parent = parent.parent
    return None


def find_joints(bones, segments, matrix=None):
    """One joint per deform bone that has a deform ancestor: the ring sits at the child's head."""
    index = {b.name: i for i, b in enumerate(bones)}
    out = []
    for c, bone in enumerate(bones):
        p = deform_parent(bone, c, bones, segments, index, matrix)
        if p is None:
            continue
        head, tail = segments[c]
        ph, pt = segments[p]
        # The ring plane: halves the angle between the way into the joint and the way out of it.
        into, away = unit(head - (ph + pt) / 2), unit(tail - head)
        normal = unit(into + away)
        if not normal.any():
            normal = away
        out.append(dict(child=c, parent=p, name=bone.name, centre=head, normal=normal,
                        length_p=float(np.linalg.norm(pt - ph)), length_c=float(np.linalg.norm(tail - head)),
                        axis=away, connected=bool(bone.use_connect)))
    return out


def body_radius(tree, joint, rays=16):
    """Median distance from the joint to the skin, square to the child bone (open space, direct)."""
    axis = joint["axis"]
    u = unit(np.cross(axis, [0, 0, 1] if abs(axis[2]) < 0.9 else [1, 0, 0]))
    v = np.cross(axis, u)
    origin = Vector(joint["centre"])
    found = []
    for a in np.arange(rays) * 2 * np.pi / rays:
        hit = tree.ray_cast(origin, Vector(np.cos(a) * u + np.sin(a) * v))
        if hit[0] is not None:
            found.append(hit[3])
    if len(found) < rays // 2:                       # joint outside the body
        near = tree.find_nearest(origin)
        found = [near[3]] if near[0] is not None else [joint["length_c"] * 0.2]
    # A shoulder or hip ray runs into the trunk; a ring longer than the bone means nothing.
    return float(min(np.median(found), 0.6 * max(joint["length_c"], 1e-6)))


def zones(centres, joints, w0):
    """Which joint each cube belongs to (-1: none). Independent of the ring radius, so a drag never
    moves a border between two joints."""
    owner = np.full(len(centres), -1, np.int32)
    best = np.full(len(centres), 1.0)
    for j, joint in enumerate(joints):
        reach = ZONE * joint["body"]
        d = np.full(len(centres), np.inf)
        near = np.flatnonzero((np.abs(centres - joint["centre"]) < reach).all(1))
        d[near] = np.linalg.norm(centres[near] - joint["centre"], axis=1) / reach
        take = d < best
        take[take] = (w0[take, joint["parent"]] + w0[take, joint["child"]]) > OWNED
        owner[take], best[take] = j, d[take]
    return owner


def releases(joints, radii):
    """(joint, free length) of every ring wider than the natural blend. A bone is freed from both of its
    ends (its own ring and its children's); together they leave at least a fifth of its core."""
    free = [0.0] * len(joints)
    for j, joint in enumerate(joints):
        factor = factor_of(radii[j], joint)
        if factor > 1:
            free[j] = free_length(factor, joint["body"])
    # The share a joint may free is fixed by the skeleton (0.4 of a bone with joints at both ends, 0.8 with one),
    # never by the size of the neighbour ring: otherwise widening one ring narrows the next, and a local drag,
    # which does not look at the next joint, differs from a full solve.
    has_head, has_tail = {j["child"] for j in joints}, {j["parent"] for j in joints}
    share = lambda b: 0.4 if b in has_head and b in has_tail else 0.8
    return [(j, min(free[j], share(joint["parent"]) * joint["length_p"], share(joint["child"]) * joint["length_c"]))
            for j, joint in enumerate(joints) if free[j] > 0]


def core_terms(centres, h, joints, ties, release):
    """K per cube and K*g (cubes x bones) of the bone cores, with the freed zones of wide rings."""
    factor = [np.ones(len(nodes), np.float32) for nodes, _ in ties]
    for j, d in release:
        joint = joints[j]
        for b in (joint["parent"], joint["child"]):
            dist = np.linalg.norm(centres[ties[b][0]] - joint["centre"], axis=1)
            factor[b] *= np.clip((dist - d) / h + 0.5, 0, 1)
    S = np.zeros((len(centres), len(ties)), np.float32)
    for b, (nodes, strength) in enumerate(ties):
        S[nodes, b] = strength * factor[b]
    return S.sum(1), S


def add_rings(centres, h, w0, joints, owner, radii, K, S, taper=None):
    """Add the screening links of the narrow rings to K and S (in place)."""
    for j, joint in enumerate(joints):
        length = screen_length(factor_of(radii[j], joint), joint["body"])
        sel = np.flatnonzero(owner == j)
        if length is None or not len(sel):
            continue
        k = np.full(len(sel), (h / max(length, 0.25 * h)) ** 2, np.float32)
        if taper is not None:
            k *= taper[sel]                           # no pull next to protected cubes: meet them smoothly
        p, c = joint["parent"], joint["child"]
        side = np.clip((centres[sel] - joint["centre"]) @ joint["normal"] / h + 0.5, 0, 1).astype(np.float32)
        g = w0[sel].copy()
        share = w0[sel, p] + w0[sel, c]
        g[:, c], g[:, p] = share * side, share * (1 - side)
        K[sel] += k
        S[sel] += k[:, None] * g


def system(cubes, unknown, known, K, S):
    """Balance over the `unknown` cubes. Every other neighbour keeps its value in `known`."""
    nodes = np.flatnonzero(unknown)
    m = len(nodes)
    new = np.full(cubes.n + 1, m)
    new[nodes] = np.arange(m)
    nb_old, w = cubes.nb[nodes], cubes.w[nodes]
    diag = w.sum(1) + K[nodes]
    nb = new[nb_old]
    links = []
    for d in range(6):
        sel = np.flatnonzero((nb[:, d] == m) & (w[:, d] > 0))
        links.append((sel, nb_old[sel, d], w[sel, d:d + 1]))
    level = vh_solve.Level(cubes.ijk[nodes], nb, np.where(nb < m, w, 0), diag)

    def rhs(cols):
        b = S[np.ix_(nodes, cols)].copy()
        for sel, old, lw in links:
            b[sel] += lw * known[np.ix_(old, cols)]
        return b.astype(np.float32)
    return nodes, level, rhs


def solve_columns(cubes, unknown, known, K, S, cols, start, tol=1e-4, batch=16, maxit=600):
    """Solve the bones `cols` and write them into `known` (in place). Returns the largest iteration count
    and the largest residual (7356-review: it was thrown away, so a solve that stopped looked like a solved one)."""
    if not unknown.any() or not len(cols):
        return 0, 0.0
    nodes, top, rhs = system(cubes, unknown, known, K, S)
    levels = vh_solve.hierarchy(top, COARSEST)
    iters, worst = 0, 0.0
    cols = np.asarray(cols)
    for s in range(0, len(cols), batch):
        part = cols[s:s + batch]
        x0 = None if start is None else start[np.ix_(nodes, part)]
        x, it, resid = vh_solve.pcg(levels, rhs(part), x0, tol if x0 is None else tol * WARM_TOL, maxit, "multigrid")
        known[np.ix_(nodes, part)] = x
        iters = max(iters, int(it.max()))
        worst = float(np.maximum(worst, resid.max()))         # keeps "not a number", which max() would lose
    return iters, worst
