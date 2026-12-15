# SPDX-License-Identifier: GPL-2.0-or-later
"""weights.py - vertex weights from the bones (step 8 of Quick Rig from Mesh). numpy only, no Blender types.

Purpose
    smooth_weights(V, bones)  own weights. Every vertex finds the bone whose capsule (segment with the inside radius
                              at its ends) it is closest to; it follows that bone and, with exponentially falling weights, the bones
                              that share a joint with it (weight exp(-gap difference / tau), tau = 0.5 x radius).
                              The weights come from distances to bones only, not from mesh connectivity, so they work
                              on loose shells, overlapping tubes and open meshes (where bone heat fails).
    rigid_weights(V, bones, shell_labels)  each shell (connected mesh piece) follows ONE bone: the one most of its
                              vertices are nearest to. For lamps, robots, anything built from separate rigid parts.
    shell_labels(n, edges)    connected pieces of a mesh from its edge list (numpy label propagation).
    Output of the first two: idx (n,K) int bone indices (-1 = unused slot), w (n,K) float, rows sum to 1, K <= 4.
    Connection: pipeline.py gives the bone list of chains.make_bones; build.py writes the result into vertex groups.

Invariants / limits
    * "Nearest capsule" uses d - r (distance to the bone's axis minus its inside radius at that point), so a thin twig
      beside a thick trunk is not taken by the trunk.
    * A vertex far from every bone (an open mesh part the centre line did not reach) simply follows its nearest bone.
    * At most 4 influences per vertex (game engine limit); the four largest are kept and renormalised.
    * The cost is vertices x bones in numpy chunks: 241k vertices x 400 bones takes a few seconds.
"""
import numpy as np


def _bone_arrays(bones):
    H = np.array([b['head'] for b in bones])
    T = np.array([b['tail'] for b in bones])
    D = T - H
    L2 = np.maximum((D * D).sum(1), 1e-18)
    rh = np.array([b.get('rh_w', b['rh']) for b in bones])   # rh_w: capsule radius at the head (own thickness for the first bone of a limb)
    rt = np.array([b['rt'] for b in bones])
    return H, T, D, L2, rh, rt


def _joint_neighbours(bones, kmax=8):
    """per bone: neighbour bones at its head joint and at its tail joint (padded with -1)."""
    at = {}
    for i, b in enumerate(bones):
        for key in (b['jh'], b['jt']):
            at.setdefault(key, []).append(i)
    nb = len(bones)
    NH = -np.ones((nb, kmax), int)
    NT = -np.ones((nb, kmax), int)
    for i, b in enumerate(bones):
        for arr, key in ((NH, b['jh']), (NT, b['jt'])):
            others = [j for j in at[key] if j != i][:kmax]
            arr[i, :len(others)] = others
    return NH, NT


def smooth_weights(V, bones, blend=0.5, max_influences=4):
    """Smooth weights (version 2). For every vertex: s_b = distance to the bone axis minus the bone's inside radius there (the gap to
    the bone's capsule; negative = inside). The vertex belongs to the bone b0 with the smallest s. The candidates are b0 and the bones that
    share a joint with b0 (its neighbours in the rig); their weights are exp(-(s_c - s_0) / tau), tau = blend x the thinner inside radius of the two bones at the
    vertex, then normalised, the four largest kept. So a vertex deep inside a limb is rigid, a vertex near a joint, or near the
    ring where a limb leaves its parent, blends smoothly with the neighbour, and two bones that only lie close to each other (fingers
    that touch) do not share vertices. (Version 1 blended only within `blend` radii of the joint ALONG the bone and left hard borders
    around the root of every limb: worst edge stretch 31 and 34 on the octopus and the starfish, see FINDINGS.)"""
    n, nb = len(V), len(bones)
    H, T, D, L2, rh, rt = _bone_arrays(bones)
    NH, NT = _joint_neighbours(bones)
    NB = np.concatenate([NH, NT], axis=1)                 # (nb, 16) neighbours at either joint, -1 padded
    chunk = int(max(64, 3_000_000 // max(nb, 1)))
    out_idx = -np.ones((n, max_influences), int)
    out_w = np.zeros((n, max_influences))
    for s0 in range(0, n, chunk):
        X = V[s0:s0 + chunk]
        m = len(X)
        rel = X[:, None, :] - H[None, :, :]
        t = np.clip((rel * D[None]).sum(2) / L2[None], 0.0, 1.0)
        diff = rel - t[..., None] * D[None]
        d = np.sqrt((diff * diff).sum(2))
        rb = rh[None] + (rt - rh)[None] * t
        sc = d - rb
        ar = np.arange(m)
        b0 = np.argmin(sc, axis=1)
        r0 = np.maximum(rb[ar, b0], 1e-9)
        cand = np.concatenate([b0[:, None], NB[b0]], axis=1)            # (m, 17)
        valid = cand >= 0
        ci0 = np.maximum(cand, 0)
        sc_c = np.where(valid, sc[ar[:, None], ci0], np.inf)
        # tau of a pair = blend x the THINNER of the two radii: a thin limb on a fat body (duck wing) must not leak into the body
        tau = blend * np.minimum(r0[:, None], np.maximum(rb[ar[:, None], ci0], 1e-9))
        w = np.where(valid, np.exp(-(sc_c - sc[ar, b0][:, None]) / tau), 0.0)
        order = np.argsort(-w, axis=1)[:, :max_influences]
        ci = np.take_along_axis(cand, order, axis=1)
        cw = np.take_along_axis(w, order, axis=1)
        cw = np.where(cw > 1e-3 * cw[:, :1], cw, 0.0)
        cw /= np.maximum(cw.sum(1, keepdims=True), 1e-30)
        ci = np.where(cw > 0, ci, -1)
        k = ci.shape[1]
        out_idx[s0:s0 + m, :k] = ci
        out_w[s0:s0 + m, :k] = cw
    return out_idx, out_w


def nearest_bone(V, bones):
    """index of the nearest capsule (d - r) for every vertex."""
    n, nb = len(V), len(bones)
    H, T, D, L2, rh, rt = _bone_arrays(bones)
    chunk = int(max(64, 3_000_000 // max(nb, 1)))
    out = np.empty(n, int)
    for s0 in range(0, n, chunk):
        X = V[s0:s0 + chunk]
        rel = X[:, None, :] - H[None]
        t = np.clip((rel * D[None]).sum(2) / L2[None], 0.0, 1.0)
        diff = rel - t[..., None] * D[None]
        sc = np.sqrt((diff * diff).sum(2)) - (rh[None] + (rt - rh)[None] * t)
        out[s0:s0 + chunk] = np.argmin(sc, axis=1)
    return out


def shell_labels(n, edges):
    """connected pieces: label per vertex (smallest vertex id of the piece). edges (m,2) int."""
    lab = np.arange(n)
    if len(edges) == 0:
        return lab
    a, b = edges[:, 0], edges[:, 1]
    while True:
        m = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if np.array_equal(new, lab):
            return lab
        lab = new


def rigid_weights(V, bones, labels):
    """every shell follows the bone most of its vertices are nearest to."""
    nb = nearest_bone(V, bones)
    idx = -np.ones((len(V), 4), int)
    w = np.zeros((len(V), 4))
    for l in np.unique(labels):
        sel = np.where(labels == l)[0]
        b = int(np.bincount(nb[sel], minlength=len(bones)).argmax())
        idx[sel, 0] = b
        w[sel, 0] = 1.0
    return idx, w
