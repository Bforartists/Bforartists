# SPDX-License-Identifier: GPL-2.0-or-later
"""chains.py - from the rooted tree to bone chains and bones (steps 5 to 7 of Quick Rig from Mesh).

Purpose
    extract_chains   walk the Tree from the root; at a junction the chain CONTINUES into the through child (thickest,
                     straightest, see graph.through_child) and every other child starts a new chain at that node.
                     (Splitting at every junction gives twice the artist's chain count: stage 1 review, section 8.)
    simplify_chain   Douglas-Peucker with a tolerance of `straighten` x the local inside radius, junction nodes are
                     kept as joints; then each chain gets a bone COUNT (chain_bone_count: Auto grows with the square root of
                     the chain's length relative to the shape's size, never shorter than 2 mean radii per bone; or one bone
                     per Bone Length mean radii) by splitting its longest segments; a limb longer than 4 radii has at least 2 bones.
    symmetrize       when the shape is mirror symmetric about X: pairs of chains are made exact mirror copies,
                     centre chains are snapped to the plane, names get .L (x > plane) and .R.
    name_chains / make_bones   plain stable names (root, spine.001, limb.A.001, ...) and the flat bone list that
                     weights.py and build.py use.
    Connection: ops.py -> graph.Tree per piece -> extract_chains -> simplify_chain -> symmetrize -> make_bones.
    The bone list is plain data (dicts of numpy arrays), no Blender types, so it can be tested outside Blender.

Invariants / limits
    * Every joint where a child chain attaches is kept by the simplification, so a child's first bone is always
      connected to the end of one parent bone (use_connect = True), never to the middle of a bone.
    * Chain 0 of a piece starts at the piece root. If the root node has several children a stub bone `root` is added
      (from the ground, or one radius opposite the main chain) so that all those chains share one parent bone.
    * Bone roll is not made here (build.py aligns it).
"""
import math
import numpy as np

from . import graph as G

LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def _letters(i):
    """A..Z, AA, AB, ... (stable, plain)."""
    s = ''
    i += 1
    while i > 0:
        i, r = divmod(i - 1, 26)
        s = LETTERS[r] + s
    return s


class Chain:
    def __init__(self):
        self.nodes = []        # node ids from the attach node (or the root) to the tip
        self.parent = -1       # index of the parent chain
        self.attach = -1       # node id on the parent chain
        self.pts = None        # (m,3) joint positions
        self.rad = None        # (m,) inside radius at the joints
        self.jn = None         # node id per joint or -1 (-1: made by subdivision)
        self.pairs = -1        # mirror partner chain index or -1
        self.side = ''         # '', 'L' or 'R'
        self.letter = None
        self.name = ''
        self.attach_joint = -1  # joint index in the parent chain
        self.exit_ok = False   # nodes[1] is the exit point of the limb from its parent's volume (graph.place_junctions)
        self.link_mode = 'CENTRE'   # how the first bone leaves the parent: CENTRE | OFFSET | CONNECTOR (set by simplify_chain)
        self.role = None       # 'leg', 'arm', 'wing', 'tail' or None (assign_roles)

    def length(self):
        return float(np.linalg.norm(np.diff(self.pts, axis=0), axis=1).sum()) if self.pts is not None and len(self.pts) > 1 else 0.0


# ------------------------------------------------------------------------------------------------
def extract_chains(T):
    """chains of a Tree, parents before children (breadth first). Children of a chain are ordered by their place
    along the parent, then by the angle around it, so that names are stable between runs."""
    g = T.g
    chains = []
    queue = [(None, T.root, -1)]            # (attach node or None for the root chain, first node, parent chain)
    while queue:
        attach, first, pidx = queue.pop(0)
        ch = Chain()
        ch.parent = pidx
        ch.attach = -1 if attach is None else attach
        ch.exit_ok = attach is not None and first in getattr(T, 'placed', ())    # round 2: nodes[1] is the point where the limb leaves its parent's volume
        idx = len(chains)
        chains.append(ch)
        run = [first] if attach is None else [attach, first]
        cur = first
        pend = []
        while T.children[cur]:
            t = G.through_child(T, cur)
            for c in T.children[cur]:
                if c != t:
                    pend.append((len(run) - 1, cur, c))
            if t < 0:          # symmetric fork: the chain ends here, every child starts a new chain
                break
            run.append(t)
            cur = t
        ch.nodes = run

        def key(item):
            pos, nid, c = item
            d = g.P[c] - g.P[nid]
            return (pos, math.atan2(d[1], d[0]))
        for pos, nid, c in sorted(pend, key=key):
            queue.append((nid, c, idx))
    return chains


def prune_short_chains(T, factor, passes=4):
    """remove leaf chains (no child chains) shorter than `factor` x their own mean radius: stubs, voxel noise, bumps.
    The chain keeps its place when it is the only continuation. Returns the number removed."""
    g = T.g
    removed = 0
    for _ in range(passes):
        chains = extract_chains(T)
        has_child = {c.parent for c in chains if c.parent >= 0}
        did = False
        for i, ch in enumerate(chains):
            if i == 0 or i in has_child or ch.parent < 0:
                continue
            P = np.array([g.P[n] for n in ch.nodes])
            L = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
            r = float(np.mean([g.Rin[n] for n in ch.nodes[1:]]))
            if L < factor * r:
                first = ch.nodes[1]
                a = ch.nodes[0]
                T.children[a] = [c for c in T.children[a] if c != first]
                if T.through[a] == first:
                    T.through[a] = -1
                for n in ch.nodes[1:]:
                    for y in list(g.adj[n]):
                        g.unlink(n, y)
                    T.parent[n] = -2
                    T.children[n] = []
                removed += 1
                did = True
        if not did:
            break
    return removed


DETAIL_THETA0 = 0.08     # share threshold at Detail 0 (see limb_share_threshold)
DETAIL_POWER = 4.0


def limb_share_threshold(detail):
    """Round 2, point 4. Detail 0..1 -> the smallest limb (share of the shape) that still gets a chain: 0.08 x (1 - detail)^4.
    Detail 0.0: 0.078 (only legs and arms and bigger), 0.2: 0.031, 0.4: 0.0083, 0.6 (default) and above: 0 (everything the centre line found).
    The share of a limb is sqrt(volume share x length share) of the whole shape (sum over its chains): the volume is sum of r^2 x length (the
    thickness counts, so a thin long twig is small and a stubby fat bump is small too), the length share keeps a long thin tentacle. Measured on
    the test shapes (own part of each leaf chain): teddy arm 0.137, leg 0.099, ear stub 0.009, snout 0.011; duck wing 0.046, tail 0.157; glove finger 0.06 to 0.15,
    stub 0.020; octopus arm 0.09; tree twigs 0.001 to 0.06. So Detail 0.2 drops ears, snouts, beak bumps and twigs and keeps the duck's wings and every limb of the teddy."""
    d = min(max(detail, 0.0), 1.0)
    # zero at the default Detail (0.6) and above: the default leaves exactly what the centre-line method found (a first version cut 0.002 there and took 10 of the 29
    # twigs of the dense tree: good -> unusable)
    return max(0.0, DETAIL_THETA0 * ((1.0 - d) ** DETAIL_POWER - (1.0 - G.AUTO_PICK_DETAIL) ** DETAIL_POWER))


def prune_small_limbs(T, theta, passes=6):
    """remove leaf chains whose share of the piece (limb_share_threshold) is below theta, repeatedly (a chain that loses its twigs may become a
    leaf itself and is then judged on its own part). Totals are taken once before the first removal. Returns the number removed."""
    if theta <= 0:
        return 0
    g = T.g

    def own(ch):
        ns = ch.nodes[1:] if ch.parent >= 0 else ch.nodes      # without the attach node: it lies in the parent and carries the PARENT's thick radius
        if len(ns) < 2:
            return 0.0, 0.0
        P = np.array([g.P[n] for n in ns])
        r = np.array([g.Rin[n] for n in ns])
        L = np.linalg.norm(np.diff(P, axis=0), axis=1)
        return float((0.25 * (r[:-1] + r[1:]) ** 2 * L).sum()), float(L.sum())
    chains = extract_chains(T)
    tot = [own(c) for c in chains]
    tv = max(sum(t[0] for t in tot), 1e-30)
    tl = max(sum(t[1] for t in tot), 1e-30)
    removed = 0
    for _ in range(passes):
        chains = extract_chains(T)
        has_child = {c.parent for c in chains if c.parent >= 0}
        did = False
        for i, ch in enumerate(chains):
            if i == 0 or i in has_child or ch.parent < 0:
                continue
            v, L = own(ch)
            if math.sqrt((v / tv) * (L / tl)) < theta:
                first, a = ch.nodes[1], ch.nodes[0]
                T.children[a] = [c for c in T.children[a] if c != first]
                if T.through[a] == first:
                    T.through[a] = -1
                for n in ch.nodes[1:]:
                    for y in list(g.adj[n]):
                        g.unlink(n, y)
                    T.parent[n] = -2
                    T.children[n] = []
                removed += 1
                did = True
        if not did:
            break
    return removed


# ------------------------------------------------------------------------------------------------
def _dp(P, tol, a, b, keep):
    """Douglas-Peucker on P[a..b] with a tolerance per point (tol[i]); adds kept indices to `keep`."""
    if b - a < 2:
        return
    A, B = P[a], P[b]
    ab = B - A
    L2 = float(ab @ ab)
    seg = P[a + 1:b] - A
    if L2 < 1e-18:
        d = np.linalg.norm(seg, axis=1)
    else:
        t = np.clip(seg @ ab / L2, 0.0, 1.0)
        d = np.linalg.norm(seg - t[:, None] * ab, axis=1)
    ex = d - tol[a + 1:b]
    i = int(np.argmax(ex))
    if ex[i] > 0:
        m = a + 1 + i
        keep.add(m)
        _dp(P, tol, a, m, keep)
        _dp(P, tol, m, b, keep)


# Review patch (bone count). The stage 2 rule split every straightened segment to 3.5 LOCAL radii, so a thin limb got a bone
# every few centimetres (tree 142 bones against the artist's 80, tentacle 19 against 6, octopus 69 against 33). An animator
# counts bones per limb, not per radius: a twig gets 2 or 3, a tentacle 6 to 8, a trunk about 6. The rule below sets a bone
# COUNT per chain and only then places the joints; bends are kept by the straightening step, which may add joints.
AUTO_GAIN = 5.0          # bones of a chain as long as the shape's size (box diagonal); grows with the square root of the length (fitted in the review on the 28 shapes: 5 lands 20 of 28 within 0.67..1.5 x the truth bone count)
THIN_ASPECT = 0.0          # the floor applies to chains longer than this many mean radii (0 = every chain; 25 and 30 were tried: no better, see FINDINGS_R2.md)
STRAIGHT_CAP = 1.5          # ... but never more than this many local radii (a coiled hose or snake must keep its coils: floor alone put its bones 2.4 radii off the tube)
STRAIGHT_LEN_FLOOR = 0.02   # round 2: straightening tolerance is at least this share of the chain length (see simplify_chain)
LIMB_KEEP = 0.5             # review patch: an OFFSET limb keeps at least this share of its centre-line length beyond its first joint (see simplify_chain)
LIMB_KEEP_ASPECT = 3.0      # review patch: ... when the limb is at least this many of its own radii long (duck wing 5.3; balloon dog chest bump 2.6, glove palm stub 2.4)
THICK_BONE = 2.0         # no bone shorter than this many mean radii of its chain from the count rule (fat lobes: 1 or 2 bones)
MAX_CHAIN_BONES = 16     # count rule ceiling per chain (bends can still add joints)


def chain_bone_count(L, r_mean, size, bone_length=0.0, scale=1.0):
    """target number of bones of a chain of length L (metres) and mean inside radius r_mean.
    bone_length <= 0 (Auto): AUTO_GAIN * sqrt(L / size), at most L / (THICK_BONE * r_mean), 1 .. MAX_CHAIN_BONES.
    bone_length > 0: one bone per bone_length mean radii of the chain (the redo panel factor).
    scale > 1 makes bones longer (the Max Bones safety loop)."""
    if L <= 1e-12:
        return 1
    if bone_length > 0:
        n = L / (bone_length * scale * max(r_mean, 1e-9))
    else:
        n = min(AUTO_GAIN * math.sqrt(L / max(size, 1e-9)) / scale, L / (THICK_BONE * scale * max(r_mean, 1e-9)))
    return int(min(MAX_CHAIN_BONES * 2, max(1, round(n)))) if bone_length > 0 else int(min(MAX_CHAIN_BONES, max(1, round(n))))


def _arc_point(P, Rn, s, a, b, u):
    """point and radius at arc length u (absolute, s = cumulative arc) between polyline indices a and b."""
    k = int(np.searchsorted(s, u, side='right')) - 1
    k = min(max(k, a), b - 1)
    seg = s[k + 1] - s[k]
    f = 0.0 if seg <= 1e-15 else (u - s[k]) / seg
    return P[k] + (P[k + 1] - P[k]) * f, Rn[k] + (Rn[k + 1] - Rn[k]) * f


def simplify_chain(ch, g, straighten=0.5, bone_length=0.0, min_two_bones=True, noise=0.0, floor_len=0.0, size=1.0, scale=1.0, link='CENTRE'):
    """chain nodes -> joints (ch.pts, ch.rad, ch.jn). See the module header for the rules.
    straighten   Douglas-Peucker tolerance in local radii (0 keeps every node): the joints a bend needs
    floor_len    joints closer than 0.7 x floor_len are merged (anchors stay): wiggles of thin twigs make no bones
    noise        tolerance floor in metres (voxel size for the voxel graph, 0 for contraction)
    bone_length  0 = Auto count (chain_bone_count), > 0 = one bone per bone_length mean radii of the chain
    size         size of the shape (box diagonal, metres) for the Auto count
    The count is reached by splitting the longest segments; new joints are put ON the centre line (arc length), not on the
    straight segment, so a split never cuts a bend."""
    nodes = ch.nodes
    # Round 2, point 1. A limb that leaves its parent's volume starts AT THE SURFACE (the exit point nodes[1]), not on the parent's centre line:
    #   OFFSET     the chain starts at the exit point; build.py hangs it on the nearest bone of the parent chain without a connection (offset kept)
    #   CONNECTOR  the chain keeps the attach point on the parent's line and the exit point is forced to be a joint: the first bone is a short connector
    #   CENTRE     round 1: first bone from the parent's line to wherever the straightening puts the next joint (the teddy's legs started in the belly)
    mode = link if (ch.parent >= 0 and ch.exit_ok and len(ch.nodes) >= 3 and link in ('OFFSET', 'CONNECTOR')) else 'CENTRE'
    ch.link_mode = mode
    first_pt = None
    if mode == 'OFFSET':
        # Review patch (round 2 review): a limb that hugs its parent (the duck's wings, the balloon dog's front legs) leaves the parent's volume close to its tip:
        # starting it at the exit point left a 12 mm stub of 2 bones at the tip of a 46 mm duck wing, which no longer lifts the wing. When less than LIMB_KEEP of
        # the limb's centre-line length lies beyond the exit point, the limb starts LIMB_KEEP of its length before its tip instead (on the line from the attach
        # point to the exit point), so at least that share of the limb is posable. Limbs that leave the body early (teddy, T-rex, giraffe) are not changed.
        Pf = np.array([g.P[n] for n in nodes])
        segf = np.linalg.norm(np.diff(Pf, axis=0), axis=1)
        Lf, Lb = float(segf.sum()), float(segf[1:].sum())
        r_limb = float(np.mean([max(g.Rin[n], 1e-9) for n in nodes[1:]]))
        # only for a real limb (at least LIMB_KEEP_ASPECT of its own radii long): a short lump at a junction (the balloon dog's chest bump, 2.6 radii) stays a stub
        if Lf > 0 and Lb < LIMB_KEEP * Lf and segf[0] > 1e-12 and Lf >= LIMB_KEEP_ASPECT * r_limb:
            u = min(1.0, (1.0 - LIMB_KEEP) * Lf / float(segf[0]))      # < 1: the first segment is longer than (1 - LIMB_KEEP) x Lf here
            first_pt = Pf[0] + (Pf[1] - Pf[0]) * u
        nodes = nodes[1:]
    P = np.array([g.P[n] for n in nodes])
    Rn = np.array([max(g.Rin[n], 1e-9) for n in nodes])
    if first_pt is not None:
        # the new first joint has no graph node (-1, as a joint made by subdivision); its radius is the limb's own at the exit (not the parent's thick one)
        P = np.vstack([first_pt[None, :], P])
        Rn = np.concatenate([[Rn[0]], Rn])
        nodes = [-1] + list(nodes)
    anchors = {0, len(nodes) - 1}
    if mode == 'CONNECTOR':
        anchors.add(1)
    for i, n in enumerate(nodes):
        # a node where another chain attaches must stay a joint (set by the caller through ch.anchor_nodes)
        if n in getattr(ch, 'anchor_nodes', ()):
            anchors.add(i)
    anchors = sorted(anchors)
    keep = set(anchors)
    # Round 2, point 7: a floor of STRAIGHT_LEN_FLOOR x the chain length: on a thin long limb (spider leg 90 radii long) a tolerance of one radius keeps every
    # small wiggle (6 to 7 bones on legs the rule meant to give 3.6, centipede legs 4 against 1.9): 56 bones for 26 truth bones. 2 % of the length leaves
    # the knees (30 % off the straight line) and removes the wiggles (2 %: 31 of 38 shapes within 0.67 to 1.5 x the truth bones, 27 without the floor, but 10 instead of 6 shapes with a bone chain more than 1.5 radii off its centre line; 3 %: 30 and 14; 5 %: the dense tree falls to 49 of 80).
    Lchain = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
    tol = np.maximum(np.maximum(straighten * Rn, noise), np.minimum(STRAIGHT_LEN_FLOOR * Lchain, STRAIGHT_CAP * Rn) * (straighten > 0) * (Lchain > THIN_ASPECT * float(Rn.mean())))    # noise: voxel graphs wiggle by about a voxel; a thin twig must not keep every wiggle
    for a, b in zip(anchors[:-1], anchors[1:]):
        _dp(P, tol, a, b, keep)
    K = sorted(keep)
    if floor_len > 0:
        K2 = [K[0]]
        for idx in K[1:]:
            if idx in anchors or float(np.linalg.norm(P[idx] - P[K2[-1]])) >= 0.7 * floor_len:
                K2.append(idx)
        if K2[-1] != K[-1]:
            K2[-1] = K[-1]
        K = K2
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    L = float(s[-1])
    # mean radius without the attach node (a child's first node sits inside its thick parent)
    r_mean = float(Rn[1:].mean()) if (ch.parent >= 0 and mode != 'OFFSET' and len(Rn) > 1) else float(Rn.mean())
    # floor: a stub whose nodes have (almost) no inside radius must not ask for dozens of bones (seen: 64 bones on a 4 cm teddy stub at Detail 0.9)
    r_mean = max(r_mean, 0.35 * float(Rn.mean()), 1e-6)
    n_target = max(chain_bone_count(L, r_mean, size, bone_length, scale), getattr(ch, 'min_bones', 0))   # round 2: main chain of a symmetric shape has >= 3 bones (see build_piece_chains)
    counts = [1] * (len(K) - 1)
    seg_len = [float(s[b] - s[a]) for a, b in zip(K[:-1], K[1:])]
    for _ in range(max(0, n_target - len(counts))):
        i = int(np.argmax([l / c for l, c in zip(seg_len, counts)]))
        counts[i] += 1
    pts, rad, jn = [P[K[0]]], [Rn[K[0]]], [nodes[K[0]]]
    for (a, b), n in zip(zip(K[:-1], K[1:]), counts):
        for k in range(1, n):
            p, r = _arc_point(P, Rn, s, a, b, s[a] + (s[b] - s[a]) * k / n)
            pts.append(p)
            rad.append(r)
            jn.append(-1)
        pts.append(P[b])
        rad.append(Rn[b])
        jn.append(nodes[b])
    pts, rad = np.array(pts), np.array(rad)
    # a limb longer than 4 radii has at least 2 bones. Round 2: a limb that starts at the surface (OFFSET) is shorter than its round 1 version (the part inside the
    # parent is cut off), so it needs two bones from 1.2 radii on (the Puppet Pose map takes only branches of at least two bones as limbs)
    if min_two_bones and len(pts) == 2:
        if L > (1.2 if mode == 'OFFSET' else 4.0) * r_mean:
            p, r = _arc_point(P, Rn, s, 0, len(P) - 1, L / 2)
            pts = np.array([pts[0], p, pts[1]])
            rad = np.array([rad[0], r, rad[1]])
            jn = [jn[0], -1, jn[1]]
    ch.pts, ch.rad, ch.jn = pts, rad, jn


def build_piece_chains(T, straighten=0.5, bone_length=0.0, max_bones=400, noise=0.0, min_len=0.0, floor_len=0.0, size=1.0, link='CENTRE', limb_theta=0.0, main_min=0):
    """all chains of a tree with joints. Safety limit `max_bones`: first the bones get longer and the straighten tolerance
    grows (x1.3 and x1.15 per round, 12 rounds), then the shortest leaf chains are removed (a tenth of them per round)."""
    if min_len > 0:
        prune_short_chains(T, min_len)
    if limb_theta > 0:
        prune_small_limbs(T, limb_theta)       # round 2, point 4: Detail as a limb size
    g = T.g
    scale = 1.0
    for rnd in range(40):
        chains = extract_chains(T)
        n_kids = sum(1 for c in chains if c.parent == 0)
        for i, ch in enumerate(chains):
            ch.anchor_nodes = set()
            # Round 2, point 3: the main chain of a mirror symmetric shape with limbs has at least 3 bones: the Puppet Pose map reads the chest as an inner joint of the
            # main path (not its first and not its last bone), so a duck whose body was one or two bones could never show a chest
            ch.min_bones = main_min if (i == 0 and n_kids >= 2) else 0
        for ch in chains:
            if ch.parent >= 0:
                chains[ch.parent].anchor_nodes.add(ch.attach)
        for ch in chains:
            simplify_chain(ch, g, straighten, bone_length, True, noise, floor_len, size, scale, link)
        total = sum(len(c.pts) - 1 for c in chains)
        if total <= max_bones:
            break
        if rnd < 12:
            scale *= 1.3
            straighten *= 1.15
        else:
            _drop_shortest_leaves(T, chains, max(1, len(chains) // 10))
    # attach joints: the joint index in the parent chain that sits on the attach node
    for ch in chains:
        if ch.parent >= 0:
            par = chains[ch.parent]
            ch.attach_joint = par.jn.index(ch.attach) if ch.attach in par.jn else -1
    return chains


def _drop_shortest_leaves(T, chains, count):
    """remove the `count` shortest leaf chains from the tree (never chain 0)."""
    g = T.g
    has_child = {c.parent for c in chains if c.parent >= 0}
    leaves = [(c.length(), i) for i, c in enumerate(chains) if i > 0 and i not in has_child]
    for _, i in sorted(leaves)[:count]:
        ch = chains[i]
        first, a = ch.nodes[1], ch.nodes[0]
        T.children[a] = [c for c in T.children[a] if c != first]
        if T.through[a] == first:
            T.through[a] = -1
        for n in ch.nodes[1:]:
            for y in list(g.adj[n]):
                g.unlink(n, y)
            T.parent[n] = -2
            T.children[n] = []


# ------------------------------------------------------------------------------------------------
# symmetry
# ------------------------------------------------------------------------------------------------
def _resample(pts, n=9):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    if s[-1] < 1e-12:
        return np.repeat(pts[:1], n, axis=0)
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, pts[:, c]) for c in range(3)], 1)


def symmetrize(chains, x0, tol):
    """make mirror pairs exact. x0: x of the mirror plane, tol: allowed distance (metres) between a chain and the
    mirror image of its partner. Returns the number of pairs. Chains must be in parent-before-child order.
    1. a chain whose joints all lie within `tol` of the plane is a centre chain: joints snapped to x0.
    2. two chains on opposite sides (centroids on different sides) with the same parent chain, or with parents that
       are partners, whose resampled polylines agree within tol after mirroring, are a pair: the right one (x < x0)
       is replaced by the mirror image of the left one (x > x0), attached at the same joint of the parent.
    Names (side) are set here: 'L' for x > x0, 'R' for x < x0."""
    n = len(chains)
    for ch in chains:
        ch.pairs = -1
        ch.side = ''
    npairs = 0
    for i, ch in enumerate(chains):
        # Round 2, point 3: the MAIN chain of a mirror symmetric shape lies in the mirror plane, so it is snapped with a wider tolerance (2.5 x): the Puppet Pose map
        # takes the x of the root joint as the mirror plane and only calls two chains a limb pair when their mirror images agree within 1 % of the size;
        # a spine that drifts 5 mm off the plane (the teddy's head end, where the centre line leans to one ear) made every pair "free" there.
        if ch.pts is not None and np.all(np.abs(ch.pts[:, 0] - x0) <= (2.5 * tol if i == 0 else tol)):
            ch.pts = ch.pts.copy()
            ch.pts[:, 0] = x0
    partner_of = {}
    for i, a in enumerate(chains):
        if a.pairs >= 0 or a.parent < 0 or a.pts is None:
            continue
        if np.all(np.abs(a.pts[:, 0] - x0) <= tol):
            continue
        if a.pts[1:, :][:, 0].mean() <= x0:        # use the left side (x > x0) as the master
            continue
        ma = a.pts.copy()
        ma[:, 0] = 2 * x0 - ma[:, 0]
        best, be = -1, 1e30
        for j, b in enumerate(chains):
            if j == i or b.pairs >= 0 or b.parent < 0:
                continue
            pa, pb = a.parent, b.parent
            if not (pa == pb or partner_of.get(pa, -2) == pb):
                continue
            if b.pts[1:, 0].mean() >= x0:
                continue
            e = float(np.linalg.norm(_resample(ma) - _resample(b.pts), axis=1).mean())
            # Review patch: also compared WITHOUT the attach joint (pts[0]), the smaller error counts: the two arms of the teddy attach to
            # two spine joints 2 cm apart and were never paired (no .L/.R, X-Mirror could not work); the pair is re-attached at one joint below.
            if len(ma) > 2 and len(b.pts) > 2:
                e = min(e, float(np.linalg.norm(_resample(ma[1:]) - _resample(b.pts[1:]), axis=1).mean()))
            if e < be:
                best, be = j, e
        if best >= 0 and be <= tol:
            b = chains[best]
            a.pairs, b.pairs = best, i
            partner_of[i], partner_of[best] = best, i
            b.pts = ma.copy()
            b.rad = a.rad.copy()
            b.jn = [-1] * len(a.jn)
            for k, nn in enumerate(a.jn):
                b.jn[k] = -2 - k               # mirrored joints have no node; unique negative ids (see joint_keys)
            b.attach_joint = a.attach_joint
            b.attach = chains[b.parent].jn[a.attach_joint] if a.attach_joint >= 0 and b.parent >= 0 else b.attach
            b.link_mode = a.link_mode
            if a.link_mode != 'OFFSET':      # an OFFSET limb starts at its own exit point (the mirror image of the partner's), not on the parent's line
                b.pts[0] = chains[b.parent].pts[a.attach_joint] if a.attach_joint >= 0 else b.pts[0]
            a.side, b.side = 'L', 'R'
            npairs += 1
            # descendants of a with a mirrored partner chain are handled when their turn comes (parent partner_of)
    # chains that are not paired but hang on a chain that was replaced by a mirror copy: re-attach to the nearest joint
    replaced = {c.pairs for c in chains if c.side == 'R'}
    replaced = {j for j, c in enumerate(chains) if c.side == 'R'}
    for ch in chains:
        if ch.parent in replaced and ch.side == '' and ch.parent >= 0:
            par = chains[ch.parent]
            d = np.linalg.norm(par.pts - ch.pts[0], axis=1)
            ch.attach_joint = int(np.argmin(d))
            if ch.link_mode != 'OFFSET':
                ch.pts = ch.pts.copy()
                ch.pts[0] = par.pts[ch.attach_joint]
    return npairs


# ------------------------------------------------------------------------------------------------
# names and bones
# ------------------------------------------------------------------------------------------------
ROLE_MAX_PAIRS = 3       # more mirror pairs on the main chain than this (palm fronds, an octopus's eight arms): no role names, plain limb.A, limb.B


def flat_chains(chains, V, ids, nmax=6000, ratio=0.5):
    """which of the chains `ids` are flat sheets (a wing) and not round limbs: the mesh vertices nearest to the chain are projected on the plane
    perpendicular to the chain's direction; the ratio of the two standard deviations (small / large) below `ratio` = flat (round limb about 1,
    a wing sheet 0.1 to 0.4). Returns a set of chain indices. V: world vertices (n,3) of the shape."""
    if len(V) > nmax:
        V = V[np.random.default_rng(5).choice(len(V), nmax, replace=False)]
    samples, owner = [], []
    for ci, c in enumerate(chains):
        if c.pts is None or len(c.pts) < 2:
            continue
        L = c.length()
        n = max(4, int(L / max(0.25 * float(np.mean(c.rad)), 1e-6)))
        n = min(n, 60)
        seg = np.linalg.norm(np.diff(c.pts, axis=0), axis=1)
        s_ = np.concatenate([[0.0], np.cumsum(seg)])
        u = np.linspace(0, s_[-1], n)
        samples.append(np.stack([np.interp(u, s_, c.pts[:, k]) for k in range(3)], 1))
        owner.extend([ci] * n)
    if not samples:
        return set()
    S = np.concatenate(samples)
    owner = np.array(owner)
    near = np.empty(len(V), int)
    for s0 in range(0, len(V), 1500):
        D = np.linalg.norm(V[s0:s0 + 1500, None, :] - S[None], axis=2)
        near[s0:s0 + 1500] = owner[np.argmin(D, axis=1)]
    out = set()
    for ci in ids:
        X = V[near == ci]
        c = chains[ci]
        if len(X) < 20:
            continue
        d = c.pts[-1] - c.pts[0]
        d = d / max(float(np.linalg.norm(d)), 1e-12)
        Y = X - X.mean(0)
        Y = Y - np.outer(Y @ d, d)
        w = np.linalg.eigvalsh(np.cov(Y.T))      # one eigenvalue is ~0 (along d); the two others describe the cross section
        w = np.sort(w)[1:]
        if w[1] > 0 and np.sqrt(max(w[0], 0.0) / w[1]) < ratio:
            out.add(ci)
    return out


def assign_roles(chains, x0, tol, ground_z=None, size=1.0, flat=None):
    """Round 2, point 3. Name limbs by ROLE when the shape clearly has one, without faking roles on shapes that have none.
    What the Puppet Pose map reads is not the name but the structure (see FINDINGS_R2.md section 3): a mirror pair of chains hanging on the
    main chain = limbs, a chain lying in the mirror plane = tail. The names make that structure readable for people (and for the retargeting later).
      * only a mirror symmetric rig gets roles (the pairs exist);
      * 1 to ROLE_MAX_PAIRS pairs hang on the main chain (chain 0). Their role: `leg` when the chain's tip reaches the ground
        (tip height <= max(6 % of the size, 2 mean radii) above the lowest point of the shape), `wing` when the chain is a flat sheet
        and no pair is a leg-less arm (flat[i]), else `arm` when the rig has legs, otherwise `arm` too;
      * an unpaired chain on the main chain that lies in the mirror plane is the `tail` (the `neck` when it climbs: tip 0.6 of its length above its start).
    Returns {chain index: role}; chain 0 gets 'spine' when any role was given."""
    roles = {}
    pairs = [i for i, c in enumerate(chains) if i > 0 and c.parent == 0 and c.pairs >= 0 and c.side == 'L']
    if not pairs or len(pairs) > ROLE_MAX_PAIRS:
        return roles
    flat = flat or {}
    for i in pairs:
        c = chains[i]
        tip_h = float(min(c.pts[:, 2].min(), c.pts[-1][2])) - (ground_z if ground_z is not None else -1e9)
        rm = float(np.mean(c.rad))
        if ground_z is not None and tip_h <= max(0.06 * size, 2.0 * rm):
            roles[i] = 'leg'
        elif flat.get(i):
            roles[i] = 'wing'
        else:
            roles[i] = 'arm'
    for i, c in enumerate(chains):
        if i > 0 and c.parent == 0 and c.pairs < 0 and c.pts is not None and len(c.pts) > 1 and np.all(np.abs(c.pts[:, 0] - x0) <= tol):
            # a midline chain that climbs (the giraffe's neck: tip 0.6 of its length above its start) is a neck, any other a tail
            roles[i] = 'neck' if float(c.pts[-1][2] - c.pts[0][2]) > 0.6 * c.length() else 'tail'
    for i in list(roles):
        if chains[i].pairs >= 0:
            roles[chains[i].pairs] = roles[i]
    if roles:
        roles[0] = 'spine'
    return roles


def name_chains(chains, prefix='', roles=None):
    """chain 0 = spine (with roles) or main, the others by role (leg, arm, wing, tail) or limb.A, limb.B, ...; a mirror pair shares a name and gets .L / .R.
    A second chain (pair) of the same role gets a letter: leg, leg.B. Bone names: <chain>.<nnn>. With roles the last bone of the main chain is `head`
    (when it has at least three bones). The very first bone of a root chain without a stub is 'root'."""
    roles = roles or {}
    letter = 0
    done = set()
    used = {}
    chains[0].name = prefix + ('spine' if roles else 'main')
    chains[0].head_last = bool(roles) and len(chains[0].pts) - 1 >= 3
    for i, ch in enumerate(chains):
        if i == 0 or i in done:
            continue
        ch.letter = _letters(letter)
        letter += 1
        role = roles.get(i)
        if role:
            n = used.get(role, 0)
            used[role] = n + 1
            base = prefix + role + ('' if n == 0 else '.' + _letters(n))
        else:
            base = prefix + 'limb.' + ch.letter
        ch.name = base
        ch.role = role
        if ch.pairs >= 0 and ch.pairs not in done:
            p = chains[ch.pairs]
            p.letter = ch.letter
            p.name = base
            p.role = role
            done.add(ch.pairs)
        done.add(i)


def make_bones(chains, g, root_node, root_stub, piece_prefix='', top_root=None, ground_z=None):
    """flat bone list of one piece. Each bone: dict(name, head, tail, rh, rt, parent (index in this list or -1),
    connect, chain, jh, jt (joint keys for the weight blend)). root_stub: add a stub bone 'root' (root node has
    several children). top_root: index of an armature root bone in a global list (several pieces) or None."""
    bones = []
    first_of_chain = {}
    parent_bone = {}       # chain index -> parent bone index of its first bone (OFFSET limbs)
    jkey = {}

    def joint(ci, k):
        nid = chains[ci].jn[k]
        if nid >= 0:
            return (piece_prefix, 'n', nid)
        return (piece_prefix, 'c', ci, k)

    stub_idx = -1
    if root_stub:
        c0 = chains[0]
        p_root = c0.pts[0]
        if ground_z is not None and p_root[2] - ground_z > 1.0 * max(c0.rad[0], 1e-9):
            head = np.array([p_root[0], p_root[1], ground_z])
        else:
            d = c0.pts[1] - c0.pts[0]
            n = np.linalg.norm(d)
            head = p_root - (d / n if n > 0 else np.array([0, 0, 1.0])) * max(c0.rad[0], 1e-6)
        stub_idx = 0
        bones.append(dict(name=piece_prefix + 'root', head=head, tail=p_root.copy(), rh=float(c0.rad[0]), rt=float(c0.rad[0]),
                          parent=top_root if top_root is not None else -1, connect=False, chain=-1, jh=(piece_prefix, 's'),
                          jt=joint(0, 0)))
    for ci, ch in enumerate(chains):
        nb = len(ch.pts) - 1
        for k in range(nb):
            if ci == 0 and not root_stub:
                name = piece_prefix + 'root' if k == 0 else '%s.%03d' % (ch.name, k)
            else:
                name = '%s.%03d' % (ch.name, k + 1) + ('.' + ch.side if ch.side else '')
            if ci == 0 and k == nb - 1 and getattr(ch, 'head_last', False):
                name = piece_prefix + 'head'
            jh = joint(ci, k)
            if k == 0:
                if ci == 0:
                    par = stub_idx if root_stub else (top_root if top_root is not None else -1)
                    conn = bool(root_stub)
                else:
                    e = ch.attach_joint
                    jh = joint(ch.parent, e) if e >= 0 else jh
                    if ch.link_mode == 'OFFSET' and ch.parent in first_of_chain:
                        # Round 2, point 1: the limb starts at the surface of its parent's volume. Parent link = the nearest bone of the parent chain,
                        # NOT connected, so the joint (hip, shoulder) stays where the limb leaves the body and the body bone carries the limb rigidly.
                        # A mirror pair uses the same parent bone (the Puppet Pose map reads a chest from two limbs on one bone).
                        pf, npb = first_of_chain[ch.parent], len(chains[ch.parent].pts) - 1
                        partner = ch.pairs
                        if partner in parent_bone and chains[partner].parent == ch.parent:
                            par = parent_bone[partner]
                        else:
                            # the bones next to the attach joint e (the point of the parent's centre line nearest to the limb): the one ending there
                            # and the one starting there; the nearer one to the limb's first joint carries the limb (a long parent bone farther away would
                            # draw a long relationship line and carry the limb about a far pivot)
                            cand = [pf + k for k in (e - 1, e) if 0 <= k < npb]
                            if e == 0 and ch.parent == 0 and stub_idx >= 0:
                                cand = [stub_idx] + cand            # attach joint = the root joint of the piece: the stub bone ends there
                            q = ch.pts[0]
                            best, bd = cand[0], 1e30
                            for bi in cand:
                                a_, b_ = bones[bi]['head'], bones[bi]['tail']
                                ab = b_ - a_
                                t_ = min(1.0, max(0.0, float((q - a_) @ ab) / max(float(ab @ ab), 1e-18)))
                                dd = float(np.linalg.norm(q - (a_ + ab * t_))) - 0.5 * float(ch.rad[0]) * (bi == cand[0])   # the bone ending at the joint wins unless the other is nearer by half a radius (octopus: arms on the bone below the hub, not on the long head bone, whose tail is far away)
                                if dd < bd:
                                    best, bd = bi, dd
                            par = best
                        parent_bone[ci] = par
                        conn = False
                    elif e >= 1:
                        par = first_of_chain[ch.parent] + (e - 1)
                        conn = True
                    else:
                        par = stub_idx if root_stub else -1
                        conn = root_stub
            else:
                par = len(bones) - 1
                conn = True
            if k == 0:
                first_of_chain[ci] = len(bones)
            rh = float(ch.rad[k])
            # radius of the capsule used for weights: the first bone of a child chain starts at the parent's node, where the inside radius is the
            # PARENT's (thick). Its capsule must not swallow the parent's body: it starts with its own thickness.
            rh_w = min(rh, float(ch.rad[k + 1])) if (k == 0 and ci > 0) else rh
            bones.append(dict(name=name, head=ch.pts[k].copy(), tail=ch.pts[k + 1].copy(), rh=rh, rt=float(ch.rad[k + 1]), rh_w=rh_w,
                              parent=par, connect=conn, chain=ci, jh=jh, jt=joint(ci, k + 1)))
    return bones
