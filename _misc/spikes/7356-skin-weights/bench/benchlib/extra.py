"""Measures the review adds to the test bench (issue #7356): the ones a dead elbow, a crash or a leak cannot fool.

Pure numpy. Judges from the skeleton and the surface labels only, never from a method's own data. Changes nothing.
"""
import re
import numpy as np
from . import metrics as M
from . import parts as PT
from . import poses as PS

NOT_LIMB = re.compile(r"^(torso|head|hand.*|tail)$")   # palm, spine and face bones lie side by side: no clean segments


def owners(co, bones, part_names, home, kind):
    """For every point the closest bone of its own part, and the segment name of every bone."""
    best, owner = np.full(len(co), np.inf), np.zeros(len(co), int)
    bone_part = np.array([part_names.index(PT.part_of(b["name"], kind)) for b in bones])
    for i, b in enumerate(bones):
        d = PT.segment_dist(co, np.array(b["head"]), np.array(b["tail"]))
        take = (home == bone_part[i]) & (d < best)
        best[take], owner[take] = d[take], i
    return owner, [M.segment_of(b["name"]) for b in bones], bone_part


def split_wrong(w, bones, part_names, home, allowed, kind):
    """Splits 'wrong part' in two. joined: a part that hangs on this one in the skeleton, but further from the joint than
    the allowed zone (a soft hip or shoulder does this, often on purpose). unrelated: the other leg, the next finger."""
    wn, ok = M.normalised(w)
    part = {b["name"]: part_names.index(PT.part_of(b["name"], kind)) for b in bones}
    link = np.eye(len(part_names), dtype=bool)
    for b in bones:
        if b["parent"]:
            link[part[b["name"]], part[b["parent"]]] = link[part[b["parent"]], part[b["name"]]] = True
    bp = np.array([part[b["name"]] for b in bones])
    bad = ~allowed[:, bp]
    joined = (wn * (bad & link[home][:, bp])).sum(1)
    unrelated = (wn * (bad & ~link[home][:, bp])).sum(1)
    return joined, unrelated, ok


def wrong_segment(co, w, bones, part_names, home, kind, radius):
    """Share of weight on another segment of the SAME limb (forearm weight on the upper arm), where no joint on the way
    is closer than 2 radii. None for points outside limbs."""
    owner, seg, bone_part = owners(co, bones, part_names, home, kind)
    names = sorted(set(seg))
    index = {b["name"]: i for i, b in enumerate(bones)}
    reach = np.zeros((len(co), len(names)), bool)
    reach[np.arange(len(co)), [names.index(seg[o]) for o in owner]] = True
    joints = [(names.index(seg[i]), names.index(seg[index[b["parent"]]]),
               np.linalg.norm(co - np.array(b["head"]), axis=1) < 2.0 * radius[b["name"]])
              for i, b in enumerate(bones) if b["parent"] and seg[i] != seg[index[b["parent"]]]]
    for _ in range(4):                     # short fat bones: several joints may be within reach
        for a, b, near in joints:
            both = near & (reach[:, a] | reach[:, b])
            reach[both, a] = reach[both, b] = True
    wn, ok = M.normalised(w)
    same = home[:, None] == bone_part[None]
    share = (wn * (same & ~reach[:, [names.index(s) for s in seg]])).sum(1)
    limb = np.array([not NOT_LIMB.match(p) for p in part_names])[home]
    return share, ok & limb


def joint_response(co, weights, bones, part_names, home, kind, radius):
    """Every limb joint alone, 30 degrees about its own X: share of that one segment's points (beyond 1 radius from the
    joint) that move at least half as far as a rigid turn. A joint under 0.5 is dead: posing it does nothing useful."""
    owner, seg, bone_part = owners(co, bones, part_names, home, kind)
    index = {b["name"]: i for i, b in enumerate(bones)}
    out = {}
    for i, b in enumerate(bones):
        if NOT_LIMB.match(part_names[bone_part[i]]) or not b["parent"] or seg[i] == seg[index[b["parent"]]]:
            continue
        mine = np.isin(owner, [k for k, s in enumerate(seg) if s == seg[i]]) & (home == bone_part[i])
        head = np.array(b["head"])
        mine &= np.linalg.norm(co - head, axis=1) > radius[b["name"]]
        axis = np.cross(np.subtract(b["tail"], b["head"]), b["z_axis"])
        r = PS.rotation(axis, 30, head)
        want = co @ r[:3, :3].T + r[:3, 3] - co
        size = (want ** 2).sum(1)
        mine &= size > 1e-12 * size.max()
        if mine.sum() < 4:
            continue
        got = PS.skin(co, weights, PS.transforms(bones, [("turn", [b["name"]], axis, 30)])) - co
        out[b["name"]] = float(((got * want).sum(1)[mine] >= 0.5 * size[mine]).mean())
    return out


def roughness(w, edges):
    """Noise: how far each point's weights are from the average of its neighbours (0 on a clean ramp)."""
    wn, ok = M.normalised(w)
    total, count = np.zeros_like(wn), np.zeros(len(w))
    for a, b in ((0, 1), (1, 0)):
        np.add.at(total, edges[:, a], wn[edges[:, b]])
        np.add.at(count, edges[:, a], 1)
    use = ok & (count > 0)
    return 0.5 * np.abs(wn[use] - total[use] / count[use, None]).sum(1)


def symmetry(co, w, bones, height):
    """Mean weight difference between mirrored points, with .L and .R swapped. None if the mesh is not symmetric."""
    names = [b["name"] for b in bones]
    swap = [re.sub(r"\.([LR])(?=\.|$)", lambda m: "." + "RL"["LR".index(m.group(1))], n) for n in names]
    if not all(s in names for s in swap):
        return None
    from mathutils import kdtree
    tree = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        tree.insert(p, i)
    tree.balance()
    flipped = co * (-1, 1, 1) + (co[:, 0].min() + co[:, 0].max(), 0, 0)
    found = [tree.find(p) for p in flipped]
    pairs = np.array([(i, f[1]) for i, f in enumerate(found) if f[2] < 1e-3 * height]).reshape(-1, 2)
    if len(pairs) < 0.5 * len(co):
        return None
    wn, _ = M.normalised(w)
    other = wn[:, [names.index(s) for s in swap]]
    return float(0.5 * np.abs(wn[pairs[:, 0]] - other[pairs[:, 1]]).sum(1).mean())


def patches(mask, edges):
    """Number of separate areas made of the marked points: roughly the number of places to go and paint."""
    parent = list(range(len(mask)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in edges[mask[edges[:, 0]] & mask[edges[:, 1]]].tolist():
        parent[root(a)] = root(b)
    return len({root(i) for i in np.nonzero(mask)[0]})


def hard_borders(w, edges, bones, limit):
    """All or nothing borders. Where two neighbouring points are led by different bone segments, the share of such
    edges across which more than `limit` of the weight changes hands. Catches "no blend at all", not "too narrow".
    Returns (share or None, points on such edges)."""
    seg = [M.segment_of(b["name"]) for b in bones]          # both halves of a split limb bone count as one
    names = sorted(set(seg))
    wn, ok = M.normalised(w)
    merged = np.zeros((len(w), len(names)), np.float32)
    for i, s in enumerate(seg):
        merged[:, names.index(s)] += wn[:, i]
    lead = merged.argmax(1)
    e = edges[ok[edges[:, 0]] & ok[edges[:, 1]]]
    e = e[lead[e[:, 0]] != lead[e[:, 1]]]
    on = np.zeros(len(w), bool)
    if not len(e):
        return None, on
    hard = 0.5 * np.abs(merged[e[:, 0]] - merged[e[:, 1]]).sum(1) > limit
    on[e[hard].ravel()] = True
    return float(hard.mean()), on


def everything(co, weights, w, edges, bones, part_names, home, allowed, kind, height, radius, frame=None):
    joined, unrelated, ok = split_wrong(w, bones, part_names, home, allowed, kind)
    segment, limb = wrong_segment(co, w, bones, part_names, home, kind, radius)
    response = joint_response(co, weights, bones, part_names, home, kind, radius)
    rough = roughness(w, edges)
    hard, on_hard = hard_borders(w, edges, bones, 0.9)
    hard07 = hard_borders(w, edges, bones, 0.7)[0]          # to see how much the limit matters
    leak = ~ok | (unrelated > 0.1) | (limb & (segment > 0.1))
    repaint = leak | on_hard
    straight = co if frame is None else co @ np.array(frame)
    mean = lambda v: float(v.mean()) if len(v) else None
    return {
        "wrong_joined_mean": mean(joined[ok]), "wrong_unrelated_mean": mean(unrelated[ok]),
        "wrong_segment_mean": mean(segment[limb]),
        "joint_response": response,
        "joint_response_min": min(response.values()) if response else None,
        "dead_joints": sum(v < 0.5 for v in response.values()), "joints": len(response),
        "roughness_mean": mean(rough), "roughness_p99": float(np.quantile(rough, 0.99)) if len(rough) else None,
        "left_right_difference": symmetry(straight, w, bones, height),
        "hard_border_pct": None if hard is None else 100.0 * hard,
        "hard_border_pct_at_0p7": None if hard07 is None else 100.0 * hard07,
        "points_leaking_pct": 100.0 * float(leak.mean()), "points_on_hard_border_pct": 100.0 * float(on_hard.mean()),
        "points_to_repaint_pct": 100.0 * float(repaint.mean()), "places_to_repaint": patches(repaint, edges),
    }
