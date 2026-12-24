# What it is: "Volume Weights", the warning for surfaces of different parts that cross each other (issue #7356).
# Must never: change any data, or derive weights or walls from what it finds.
"""Where two skins cross, no surface wall can form and weights may leak through. Say where.

Crossing face pairs come from the ray tree. A pair counts when the faces share no vertex and the bones nearest
to the two faces are not the same bone, nor parent and child (folds inside one part or at one joint are normal).
"""
import numpy as np
from mathutils.bvhtree import BVHTree

import vh_ring
import vh_spheres


def bone_hops(bones, segments, matrix):
    """Steps between two deform bones along the deform skeleton (control bones between them do not count)."""
    n = len(bones)
    hops = np.full((n, n), 999)
    np.fill_diagonal(hops, 0)
    for j in vh_ring.find_joints(bones, segments, matrix):
        hops[j["parent"], j["child"]] = hops[j["child"], j["parent"]] = 1
    for k in range(n):                                    # all pairs; a few hundred bones at most
        hops = np.minimum(hops, hops[:, k:k + 1] + hops[k:k + 1, :])
    return hops


def find(points, tris, bones, segments, matrix=None, max_names=6):
    """Returns dict(places, face_pairs, near=[(bone, bone, places)])."""
    none = {"places": 0, "face_pairs": 0, "near": []}
    tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
    pairs = np.array(tree.overlap(tree), np.int64)
    if not len(pairs):
        return none
    pairs = pairs[pairs[:, 0] < pairs[:, 1]]
    a, b = tris[pairs[:, 0]], tris[pairs[:, 1]]
    pairs = pairs[~(a[:, :, None] == b[:, None, :]).any((1, 2))]        # neighbours touch, they do not cross
    if not len(pairs):
        return none
    faces, pos = np.unique(pairs, return_inverse=True)
    pos = pos.reshape(pairs.shape)
    centres = points[tris[faces]].mean(1)
    radii = vh_spheres.radii(tree, segments, 1e-6)
    owner = vh_spheres.owners(centres, segments, radii)[0]
    hops = bone_hops(bones, segments, matrix)
    apart = hops[owner[pos[:, 0]], owner[pos[:, 1]]] >= 2
    pos = pos[apart]
    if not len(pos):
        return none
    # One place = crossing faces joined by a crossing pair or a shared vertex.
    used = np.unique(pos)
    label = np.arange(len(tris[faces]))
    verts = tris[faces[used]]
    while True:
        old = label.copy()
        low = np.minimum(label[pos[:, 0]], label[pos[:, 1]])
        np.minimum.at(label, pos[:, 0], low)
        np.minimum.at(label, pos[:, 1], low)
        lowest = np.full(len(points), len(label))
        np.minimum.at(lowest, verts.ravel(), np.repeat(label[used], 3))
        label[used] = np.minimum(label[used], lowest[verts].min(1))
        label = label[label]
        if (label == old).all():
            break
    place = label[pos[:, 0]]
    names = {}
    for p in np.unique(place):
        sel = pos[place == p]
        two = np.sort(owner[sel], axis=1)
        keys, count = np.unique(two, axis=0, return_counts=True)
        key = tuple(int(x) for x in keys[count.argmax()])
        names[key] = names.get(key, 0) + 1
    near = sorted(names.items(), key=lambda x: -x[1])
    return {"places": int(len(np.unique(place))), "face_pairs": int(len(pos)),
            "near": [(bones[i].name, bones[j].name, c) for (i, j), c in near[:max_names]]}
