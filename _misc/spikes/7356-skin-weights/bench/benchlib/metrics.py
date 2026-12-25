"""All measurements of the test bench (issue #7356). Pure numpy except the self-intersection count.

Weights come in as sparse arrays (point index, bone index, value). Nothing here changes a mesh.
"""
import re
import numpy as np
from . import parts as PT
from . import poses as PS

DIGIT = re.compile(r"^(index|middle|ring|pinky|thumb|toe_\w+?)(\.[LR])?$")


def dense(weights, n, nb):
    w = np.zeros((n, nb), np.float32)
    np.add.at(w, (weights[0], weights[1]), weights[2])
    return w


def normalised(w):
    s = w.sum(1)
    return w / np.where(s > 1e-4, s, 1.0)[:, None], s > 1e-4


def static_metrics(raw_values, w):
    s = w.sum(1)
    n = len(w)
    count = (w > 0.001).sum(1)
    weighted = s > 1e-4
    return {
        "points": n,
        "points_without_weight": int((~weighted).sum()),
        "points_without_weight_pct": 100.0 * float((~weighted).mean()),
        "points_sum_not_1": int((weighted & (np.abs(s - 1) > 0.01)).sum()),
        "negative_weights": int((raw_values < 0).sum()),
        "bones_per_point_avg": float(count[weighted].mean()) if weighted.any() else 0.0,
        "bones_per_point_max": int(count.max()) if n else 0,
    }


def wrong_part(w, bones, part_names, home, allowed, kind):
    """Share of each point's weight that sits on bones of a part it may only touch."""
    wn, weighted = normalised(w)
    bone_part = np.array([part_names.index(PT.part_of(b["name"], kind)) for b in bones])
    bad = ~allowed[:, bone_part]
    share = (wn * bad).sum(1)
    out = {"mean": None, "max": None, "points_over_10pct_pct": None}
    if weighted.any():
        v = share[weighted]
        out = {"mean": float(v.mean()), "max": float(v.max()), "points_over_10pct_pct": 100.0 * float((v > 0.1).mean())}
    # the pairs that matter: finger to finger, leg to leg, arm and torso
    on_part = np.zeros((len(w), len(part_names)), np.float32)
    for p in range(len(part_names)):
        on_part[:, p] = (wn * bad)[:, bone_part == p].sum(1)
    cats = {}

    def cat(name, points, foreign):
        points = points & weighted
        if points.any() and foreign.any():
            v = on_part[points][:, foreign].sum(1)
            cats[name] = {"mean": float(v.mean()), "max": float(v.max()), "points": int(points.sum())}

    names = np.array(part_names)
    digit = np.array([bool(DIGIT.match(p)) for p in part_names])
    if digit.sum() > 1:
        cat("neighbour_digit", digit[home], digit)
    for side, other in ((".L", ".R"), (".R", ".L")):
        cat("other_leg" + side, np.isin(names[home], ["leg" + side, "foreleg" + side]),
            np.isin(names, ["leg" + other, "foreleg" + other]))
    arm = np.isin(names, ["arm.L", "arm.R"])
    torso = names == "torso"
    if arm.any() and torso.any():
        cat("arm_takes_torso", arm[home], torso)
        cat("torso_takes_arm", torso[home], arm)
    out["pairs"] = cats
    worst = sorted(((float(on_part[:, p].sum()), part_names[p]) for p in range(len(part_names))), reverse=True)[:3]
    out["most_leaking_parts"] = [n for total, n in worst if total > 0.5]
    return out, share


def smoothness(w, co, edges, height):
    """How fast weights change along the surface: half the summed weight difference across an edge,
    per 1 % of the character's height of edge length."""
    wn, weighted = normalised(w)
    edges = edges[weighted[edges[:, 0]] & weighted[edges[:, 1]]]
    if not len(edges):
        return {"change_per_1pct_height_mean": None, "change_per_1pct_height_p99": None}
    rate = []
    for s in range(0, len(edges), 100000):
        e = edges[s:s + 100000]
        tv = 0.5 * np.abs(wn[e[:, 0]] - wn[e[:, 1]]).sum(1)
        length = np.linalg.norm(co[e[:, 0]] - co[e[:, 1]], axis=1)
        rate.append(tv * (0.01 * height) / np.maximum(length, 1e-4 * height))
    rate = np.concatenate(rate)
    return {"change_per_1pct_height_mean": float(rate.mean()),
            "change_per_1pct_height_p99": float(np.quantile(rate, 0.99))}


def stretch_ratio(co, posed, edges, height):
    a = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1)
    b = np.linalg.norm(posed[edges[:, 0]] - posed[edges[:, 1]], axis=1)
    ok = a > 1e-5 * height
    return b[ok] / a[ok]


def closed_volume(co, tris):
    """Signed volume of a face set, its open borders closed by a fan to the border's centre."""
    if not len(tris):
        return 0.0
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    n = len(co)
    key = e[:, 0] * n + e[:, 1]
    back = e[:, 1] * n + e[:, 0]
    border = e[~np.isin(key, back)]
    p = co[tris] - co[tris[0, 0]]
    vol = np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()
    # One centre per open border: a single centre for both ends of a limb cuts two cones out of it
    # and measures only 2/3 of a plain tube.
    after = {}
    for i, j in border.tolist():
        after.setdefault(i, []).append(j)
    seen = set()
    for start in after:
        loop, todo = [], [start]
        while todo:
            i = todo.pop()
            if i not in seen:
                seen.add(i)
                loop.append(i)
                todo += after.get(i, [])
        if loop:
            ring = np.array([(i, j) for i in loop for j in after.get(i, [])])
            # own points of this border only, in no order that depends on the start
            centre = co[np.unique(ring)].mean(0) - co[tris[0, 0]]
            a, b = co[ring[:, 0]] - co[tris[0, 0]], co[ring[:, 1]] - co[tris[0, 0]]
            vol += np.einsum("ij,ij->i", b, np.cross(a, np.broadcast_to(centre, a.shape))).sum()
    return float(vol) / 6.0


def segment_of(bone_name):
    """Both halves of a split limb bone are one segment."""
    return re.sub(r"^(DEF-(?:front_)?(?:thigh|shin|upper_arm|forearm)\.[LR])(\.001)?$", r"\1", bone_name)


# Limb segments only: a slice of trunk or a face bone's patch is no closed limb and its "volume" is noise.
LIMB = re.compile(r"^DEF-(front_)?(thigh|shin|upper_arm|forearm|foot|wing|f_\w+|thumb|toe_\w+)(\.\d+)?\.[LR](\.\d+)?$")


def largest_patch(tris):
    """The biggest set of faces hanging together, so a loose button does not count as part of a limb."""
    parent = {}

    def root(i):
        while parent.setdefault(i, i) != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in tris.tolist():
        parent[root(b)] = root(a)
        parent[root(c)] = root(a)
    owner = np.array([root(a) for a in tris[:, 0].tolist()])
    values, counts = np.unique(owner, return_counts=True)
    return tris[owner == values[counts.argmax()]]


def compact(co, tris):
    """False for a near flat patch: its closed volume is tiny against its area (a ball gives 0.094)."""
    p = co[tris]
    area = 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum()
    return abs(closed_volume(co, tris)) > 0.02 * area ** 1.5


def segments(co, tris, bones, part_names, home, kind):
    """Which faces belong to which bone segment: each point goes to the closest bone of its own part."""
    best = np.full(len(co), np.inf)
    owner = np.zeros(len(co), int)
    for i, b in enumerate(bones):
        p = part_names.index(PT.part_of(b["name"], kind))
        d = PT.segment_dist(co, np.array(b["head"]), np.array(b["tail"]))
        take = (home == p) & (d < best)
        best[take], owner[take] = d[take], i
    names = [segment_of(b["name"]) for b in bones]
    seg_names = sorted(set(names))
    point_seg = np.array([seg_names.index(n) for n in names])[owner]
    out = {}
    for k, s in enumerate(seg_names):
        inside = (point_seg[tris] == k).sum(1) >= 2
        if LIMB.match(s) and inside.sum() >= 8:
            patch = largest_patch(tris[inside])
            if compact(co, patch):
                out[s] = patch
    return out


def volume_change(co, posed, segs, bones, ops):
    """Volume change of the segment that bends and of the one it bends against, in percent."""
    index = {b["name"]: b for b in bones}
    out = {}
    for op in ops:
        for name in op[1]:
            if name not in index:
                continue
            for bone in (name, index[name]["parent"]):
                s = bone and segment_of(bone)
                if s in segs and s not in out:
                    before = closed_volume(co, segs[s])
                    out[s] = 100.0 * (closed_volume(posed, segs[s]) - before) / before
    return out


def self_intersections(co, faces):
    """Pairs of faces that cross each other and share no point."""
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(co.tolist(), faces, epsilon=0.0)
    sets = [set(f) for f in faces]
    return sum(1 for a, b in tree.overlap(tree) if a < b and not sets[a] & sets[b])


def single_joint(name):
    return not name.startswith(("rest", "stress"))


def pose_metrics(co, weights, edges, tris, faces, bones, part_names, home, kind, height, scale, poses, frame=None):
    segs = segments(co, tris, bones, part_names, home, kind)
    out, ratios_all, volumes = {}, [], []
    check_cross = len(faces) <= 40000
    rest_cross = self_intersections(co, faces) if check_cross else None
    for name, ops in poses.items():
        if name == "rest":
            continue
        mats = PS.transforms(bones, ops, scale, frame)
        posed = PS.skin(co, weights, mats)
        r = stretch_ratio(co, posed, edges, height)
        ratios_all.append(r)
        entry = {"stretch_max": float(r.max()), "stretch_p99": float(np.quantile(r, 0.99)),
                 "edges_stretched_over_1p5_pct": 100.0 * float((r > 1.5).mean()),
                 "edges_squashed_under_0p5_pct": 100.0 * float((r < 0.5).mean()),
                 "moved_pct_height_mean": 100.0 * float(np.linalg.norm(posed - co, axis=1).mean()) / height}
        if single_joint(name):
            entry["segment_volume_change_pct"] = volume_change(co, posed, segs, bones, ops)
            volumes += [abs(v) for v in entry["segment_volume_change_pct"].values()]
        if check_cross:
            entry["new_self_intersections"] = self_intersections(posed, faces) - rest_cross
        out[name] = entry
    r = np.concatenate(ratios_all)
    summary = {
        "stretch_max": float(r.max()),
        "stretch_p999": float(np.quantile(r, 0.999)),
        "stretch_p99": float(np.quantile(r, 0.99)),
        "edges_stretched_over_1p5_pct": 100.0 * float((r > 1.5).mean()),
        "edges_squashed_under_0p5_pct": 100.0 * float((r < 0.5).mean()),
        "segment_volume_change_pct_mean_abs": float(np.mean(volumes)) if volumes else None,
        "segment_volume_change_pct_worst_abs": float(np.max(volumes)) if volumes else None,
        "new_self_intersections_total": sum(p.get("new_self_intersections", 0) for p in out.values())
        if check_cross else None,
    }
    return summary, out


def limb_follow(co, weights, edges, bones, part_names, home, kind, height, radius):
    """'Limb follows its bone', as defined for the quick rig work (#7301), limbs taken from the body parts.

    The first bone of each limb turns 30 degrees about its own X axis.
    follow: share of the limb's points moving at least half as far as a rigid turn would move them.
    stay:   share of all other points (beyond 2 joint radii from the limb start) moving under 1 % of
            the limb length.
    stretch: longest edge after / before.
    """
    index = {b["name"]: b for b in bones}
    part = {b["name"]: PT.part_of(b["name"], kind) for b in bones}
    children = {}
    for b in bones:
        if b["parent"]:
            children.setdefault(b["parent"], []).append(b["name"])
    per, stretch = {}, []
    for b in bones:
        name, parent = b["name"], b["parent"]
        p = part[name]
        if p == "torso" or (parent and part[parent] == p) or p in per:
            continue
        stack, sub = [(name, 0.0)], {p}
        length = 0.0
        while stack:
            n, along = stack.pop()
            along += float(np.linalg.norm(np.subtract(index[n]["tail"], index[n]["head"])))
            length = max(length, along)
            sub.add(part[n])
            stack += [(c, along) for c in children.get(n, [])]
        x = np.cross(np.subtract(b["tail"], b["head"]), b["z_axis"])
        head = np.array(b["head"])
        mats = PS.transforms(bones, [("turn", [name], x, 30)])
        rigid = PS.rotation(x, 30, head)
        expected = co @ rigid[:3, :3].T + rigid[:3, 3] - co
        posed = PS.skin(co, weights, mats)
        moved = posed - co
        size = np.linalg.norm(expected, axis=1)
        limb = np.isin(home, [part_names.index(q) for q in sub if q in part_names])
        use = limb & (size > 0.01 * length)
        rest = ~limb & (np.linalg.norm(co - head, axis=1) >= 2 * radius[name])
        if not use.any():
            continue
        got = (moved * expected).sum(1) / np.maximum(size ** 2, 1e-30)
        r = stretch_ratio(co, posed, edges, height)
        stretch.append(float(r.max()))
        per[p] = {"points": int(use.sum()), "follow": float((got[use] >= 0.5).mean()),
                  "stay": float((np.linalg.norm(moved[rest], axis=1) < 0.01 * length).mean()) if rest.any() else None,
                  "stretch_max": float(r.max())}
    follow = [v["follow"] for v in per.values()]
    stay = [v["stay"] for v in per.values() if v["stay"] is not None]
    return {"follow_median": float(np.median(follow)) if follow else None,
            "follow_min": float(min(follow)) if follow else None,
            "stay_median": float(np.median(stay)) if stay else None,
            "stay_min": float(min(stay)) if stay else None,
            "worst_stretch": max(stretch) if stretch else None, "limbs": per}
