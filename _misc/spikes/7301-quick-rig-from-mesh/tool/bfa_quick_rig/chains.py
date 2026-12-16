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


def simplify_chain(ch, g, straighten=0.5, bone_length=0.0, min_two_bones=True, noise=0.0, floor_len=0.0, size=1.0, scale=1.0):
    """chain nodes -> joints (ch.pts, ch.rad, ch.jn). See the module header for the rules.
    straighten   Douglas-Peucker tolerance in local radii (0 keeps every node): the joints a bend needs
    floor_len    joints closer than 0.7 x floor_len are merged (anchors stay): wiggles of thin twigs make no bones
    noise        tolerance floor in metres (voxel size for the voxel graph, 0 for contraction)
    bone_length  0 = Auto count (chain_bone_count), > 0 = one bone per bone_length mean radii of the chain
    size         size of the shape (box diagonal, metres) for the Auto count
    The count is reached by splitting the longest segments; new joints are put ON the centre line (arc length), not on the
    straight segment, so a split never cuts a bend."""
    nodes = ch.nodes
    P = np.array([g.P[n] for n in nodes])
    Rn = np.array([max(g.Rin[n], 1e-9) for n in nodes])
    anchors = {0, len(nodes) - 1}
    for i, n in enumerate(nodes):
        # a node where another chain attaches must stay a joint (set by the caller through ch.anchor_nodes)
        if n in getattr(ch, 'anchor_nodes', ()):
            anchors.add(i)
    anchors = sorted(anchors)
    keep = set(anchors)
    tol = np.maximum(straighten * Rn, noise)    # noise: voxel graphs wiggle by about a voxel; a thin twig must not keep every wiggle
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
    r_mean = float(Rn[1:].mean()) if (ch.parent >= 0 and len(Rn) > 1) else float(Rn.mean())
    # floor: a stub whose nodes have (almost) no inside radius must not ask for dozens of bones (seen: 64 bones on a 4 cm teddy stub at Detail 0.9)
    r_mean = max(r_mean, 0.35 * float(Rn.mean()), 1e-6)
    n_target = chain_bone_count(L, r_mean, size, bone_length, scale)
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
    # a limb longer than 4 radii has at least 2 bones
    if min_two_bones and len(pts) == 2:
        if L > 4.0 * r_mean:
            p, r = _arc_point(P, Rn, s, 0, len(P) - 1, L / 2)
            pts = np.array([pts[0], p, pts[1]])
            rad = np.array([rad[0], r, rad[1]])
            jn = [jn[0], -1, jn[1]]
    ch.pts, ch.rad, ch.jn = pts, rad, jn


def build_piece_chains(T, straighten=0.5, bone_length=0.0, max_bones=400, noise=0.0, min_len=0.0, floor_len=0.0, size=1.0):
    """all chains of a tree with joints. Safety limit `max_bones`: first the bones get longer and the straighten tolerance
    grows (x1.3 and x1.15 per round, 12 rounds), then the shortest leaf chains are removed (a tenth of them per round)."""
    if min_len > 0:
        prune_short_chains(T, min_len)
    g = T.g
    scale = 1.0
    for rnd in range(40):
        chains = extract_chains(T)
        for ch in chains:
            ch.anchor_nodes = set()
        for ch in chains:
            if ch.parent >= 0:
                chains[ch.parent].anchor_nodes.add(ch.attach)
        for ch in chains:
            simplify_chain(ch, g, straighten, bone_length, True, noise, floor_len, size, scale)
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
    for ch in chains:
        if ch.pts is not None and np.all(np.abs(ch.pts[:, 0] - x0) <= tol):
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
            ch.pts = ch.pts.copy()
            ch.pts[0] = par.pts[ch.attach_joint]
    return npairs


# ------------------------------------------------------------------------------------------------
# names and bones
# ------------------------------------------------------------------------------------------------
def name_chains(chains, prefix=''):
    """chain 0 = spine, the others limb.A, limb.B, ...; a mirror pair shares a letter and gets .L / .R.
    Bone names: <chain>.<nnn>, the very first bone of a root chain without stub is 'root'."""
    letter = 0
    done = set()
    for i, ch in enumerate(chains):
        if i == 0:
            ch.name = prefix + 'spine'
            continue
        if i in done:
            continue
        ch.letter = _letters(letter)
        letter += 1
        base = prefix + 'limb.' + ch.letter
        ch.name = base
        if ch.pairs >= 0 and ch.pairs not in done:
            p = chains[ch.pairs]
            p.letter = ch.letter
            p.name = base
            done.add(ch.pairs)
        done.add(i)


def make_bones(chains, g, root_node, root_stub, piece_prefix='', top_root=None, ground_z=None):
    """flat bone list of one piece. Each bone: dict(name, head, tail, rh, rt, parent (index in this list or -1),
    connect, chain, jh, jt (joint keys for the weight blend)). root_stub: add a stub bone 'root' (root node has
    several children). top_root: index of an armature root bone in a global list (several pieces) or None."""
    bones = []
    first_of_chain = {}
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
            jh = joint(ci, k)
            if k == 0:
                if ci == 0:
                    par = stub_idx if root_stub else (top_root if top_root is not None else -1)
                    conn = bool(root_stub)
                else:
                    e = ch.attach_joint
                    jh = joint(ch.parent, e) if e >= 0 else jh
                    if e >= 1:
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
