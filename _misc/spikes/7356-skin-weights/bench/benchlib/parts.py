"""Body parts, and which part each surface point belongs to (issue #7356, test bench).

The answer is built from the skeleton and the undamaged surface only, never from the weights of
a method, so every method is judged by the same labels.
"""
import heapq
import re
import numpy as np


def part_of(bone, kind):
    n = bone[4:] if bone.startswith("DEF-") else bone
    side = ".L" if re.search(r"\.L(\.|$)", n) else ".R" if re.search(r"\.R(\.|$)", n) else ""
    m = re.match(r"(?:f_)?(index|middle|ring|pinky|thumb)\.\d", n)
    if m:
        return m.group(1) + side
    m = re.match(r"(toe_\w+?)\.\d", n)
    if m:
        return m.group(1) + side
    if n.startswith(("palm", "hand")):
        return "hand" + side
    if n.startswith(("forearm", "upper_arm")):
        return "arm" + side
    if n.startswith("front_"):
        return "foreleg" + side
    if n.startswith(("thigh", "shin", "foot", "toe")):
        return "leg" + side
    if n.startswith("wing"):
        return "wing" + side
    if n.startswith(("shoulder", "breast", "pelvis")):
        return "torso"
    if n.startswith("spine"):
        i = int(n[6:]) if len(n) > 5 else 0
        if kind in ("quad", "wing"):
            return "tail" if i <= 3 else "torso" if i <= 8 else "head"
        return "torso" if i <= 3 else "head"
    return "head"


def segment_dist(points, a, b):
    ab = b - a
    t = np.clip((points - a) @ ab / max(float(ab @ ab), 1e-20), 0.0, 1.0)
    return np.linalg.norm(points - a - t[:, None] * ab, axis=1)


def label(co, edges, bones, kind):
    """home[v] = index into the returned part names.

    A point is a seed for a part when that part's bones are clearly the closest (under 0.6 times
    the next part). Every other point takes the seed that is nearest ALONG THE SURFACE, so two
    fingers that almost touch keep their own labels. Pieces without any seed use plain distance.
    """
    names = sorted({part_of(b["name"], kind) for b in bones})
    dist = np.full((len(co), len(names)), np.inf)
    for b in bones:
        p = names.index(part_of(b["name"], kind))
        dist[:, p] = np.minimum(dist[:, p], segment_dist(co, np.array(b["head"]), np.array(b["tail"])))
    nearest = dist.argmin(1)
    if len(names) == 1:
        return nearest, names
    two = np.sort(dist, axis=1)
    seed = two[:, 0] < 0.6 * two[:, 1]
    adj = [[] for _ in range(len(co))]
    lengths = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1)
    for (i, j), d in zip(edges.tolist(), lengths.tolist()):
        adj[i].append((j, d))
        adj[j].append((i, d))
    home = np.full(len(co), -1)
    heap = [(0.0, int(i), int(nearest[i])) for i in np.nonzero(seed)[0]]
    heapq.heapify(heap)
    while heap:
        d, i, p = heapq.heappop(heap)
        if home[i] >= 0:
            continue
        home[i] = p
        for j, w in adj[i]:
            if home[j] < 0:
                heapq.heappush(heap, (d + w, j, p))
    home[home < 0] = nearest[home < 0]
    return home, names


def thickness(tree, co, head, tail):
    """Half thickness of the body around a joint: the middle one of 16 rays cast from the joint,
    at right angles to the bone, to the skin. A joint outside the mesh falls back to the 8 closest points."""
    axis = tail - head
    axis /= max(np.linalg.norm(axis), 1e-20)
    side = np.cross(axis, (1.0, 0.0, 0.0) if abs(axis[0]) < 0.9 else (0.0, 1.0, 0.0))
    side /= np.linalg.norm(side)
    other = np.cross(axis, side)
    hits = []
    for k in range(16):
        a = 2 * np.pi * (k + 0.37) / 16
        _, _, _, dist = tree.ray_cast(head.tolist(), (np.cos(a) * side + np.sin(a) * other).tolist())
        if dist is not None:
            hits.append(dist)
    if len(hits) >= 8:
        return float(np.median(hits))
    return float(np.sort(np.linalg.norm(co - head, axis=1))[:8].mean())


def allowed_parts(co, faces, home, names, bones, kind):
    """allowed[v, part] is True when weight from that part is legitimate on point v.

    Its own part always. A part joined to it in the skeleton only near the joint between them:
    within 2 times the half thickness of the body at that joint. Everything else is the wrong part.
    Also returns that radius for each bone's head.
    """
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(co.tolist(), faces)
    by_name = {b["name"]: b for b in bones}
    allowed = np.zeros((len(co), len(names)), bool)
    allowed[np.arange(len(co)), home] = True
    radius = {}
    for b in bones:
        head = np.array(b["head"])
        d = np.linalg.norm(co - head, axis=1)
        radius[b["name"]] = thickness(tree, co, head, np.array(b["tail"]))
        if not b["parent"]:
            continue
        p = names.index(part_of(by_name[b["parent"]]["name"], kind))
        c = names.index(part_of(b["name"], kind))
        if p == c:
            continue
        near = d < 2.0 * radius[b["name"]]
        allowed[near & (home == p), c] = True
        allowed[near & (home == c), p] = True
    return allowed, radius
