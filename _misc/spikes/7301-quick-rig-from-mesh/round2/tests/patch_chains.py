"""patch_chains.py - writes the review's bone-count rule into the patched copy of chains.py and pipeline.py (run once, plain python)."""
import os, sys
D = sys.argv[1]
p = os.path.join(D, 'chains.py')
s = open(p).read()
a = s.index('def simplify_chain(')
b = s.index('def _drop_shortest_leaves(')
new = '''# Review patch (bone count). The stage 2 rule split every straightened segment to 3.5 LOCAL radii, so a thin limb got a bone
# every few centimetres (tree 142 bones against the artist's 80, tentacle 19 against 6, octopus 69 against 33). An animator
# counts bones per limb, not per radius: a twig gets 2 or 3, a tentacle 6 to 8, a trunk about 6. The rule below sets a bone
# COUNT per chain and only then places the joints; bends are kept by the straightening step, which may add joints.
AUTO_GAIN = 6.0          # bones of a chain as long as the shape's size (box diagonal); grows with the square root of the length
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
    return int(min(MAX_CHAIN_BONES * 4, max(1, round(n)))) if bone_length > 0 else int(min(MAX_CHAIN_BONES, max(1, round(n))))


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


'''
s = s[:a] + new + s[b:]
s = s.replace("""                     kept as joints; then long bones are split to a target length of `bone_length` x local radius
                     (thick parts get long bones); a limb longer than 4 radii has at least 2 bones.""",
"""                     kept as joints; then each chain gets a bone COUNT (chain_bone_count: Auto grows with the square root of
                     the chain's length relative to the shape's size, never shorter than 2 mean radii per bone; or one bone
                     per Bone Length mean radii) by splitting its longest segments; a limb longer than 4 radii has at least 2 bones.""")
open(p, 'w').write(s)

p = os.path.join(D, 'pipeline.py')
s = open(p).read()
s = s.replace("    bone_length = 0.0       # 0 = Auto (3.5 local radii), else factor in local radii",
              "    bone_length = 0.0       # 0 = Auto (bone count per chain from its length, chains.chain_bone_count), else one bone per that many mean radii")
s = s.replace("    straighten = 0.5        # Douglas-Peucker tolerance in local radii", "    straighten = STRAIGHTEN_DEFAULT  # Douglas-Peucker tolerance in local radii")
s = s.replace("from . import chains as C\n", "from . import chains as C\n\nSTRAIGHTEN_DEFAULT = 1.0   # review patch: 0.5 kept a joint for every small wiggle; 1.0 keeps the chain inside the limb (measured in the review)\n")
s = s.replace("    blen = opts.bone_length if opts.bone_length > 0 else 3.5\n", "    blen = opts.bone_length if opts.bone_length > 0 else 0.0     # 0 = Auto count (review patch)\n")
s = s.replace("ch = C.build_piece_chains(tree, opts.straighten, blen, max(8, opts.max_bones // max(len(pieces), 1)), noise, minlen, 0.03 * diag)",
              "ch = C.build_piece_chains(tree, opts.straighten, blen, max(8, opts.max_bones // max(len(pieces), 1)), noise, minlen, 0.03 * diag, diag)")
open(p, 'w').write(s)
print('patched')
