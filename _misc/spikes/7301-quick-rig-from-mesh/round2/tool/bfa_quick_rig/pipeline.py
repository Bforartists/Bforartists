# SPDX-License-Identifier: GPL-2.0-or-later
"""pipeline.py - the whole analysis of Quick Rig from Mesh as one function, without creating anything in the scene.

Purpose
    analyse(objects, opts, cursor) -> Result: centre line (skeleton_*), graph clean-up (graph.py), chains and bones
    (chains.py) as plain data. build.py turns a Result into an armature, weights.py gives the weights, ops.py ties
    it to the user's click. Tests call analyse() directly (headless) and score the Result against the truth chains.
    The times of every step are in Result.timing (seconds), so R4 of the brief can be filled from here.

Steps (each timed): gather, centre_line, inside_radii, join, root_tree, junctions, chains, symmetry, bones.

Connection: graph.py (graph and tree), chains.py (chains, bones), skeleton_contract/voxel via graph.centre_line.
Limits: everything is world space; the armature object origin is chosen in build.py.
"""
import time
import numpy as np

from . import graph as G
from . import chains as C
from . import pieces as PC

STRAIGHTEN_DEFAULT = 1.0   # review patch: 0.5 kept a joint for every small wiggle; 1.0 keeps the chain inside the limb (measured in the review)


class Options:
    """all options of the operator in one place (the operator copies its properties into this)."""
    shape = 'AUTO'          # AUTO | LIMBS | BLOB | PIECES (round 2: separate rigid parts, one bone per part)
    detail = 0.6            # 0..1
    bone_length = 0.0       # 0 = Auto (bone count per chain from its length, chains.chain_bone_count), else one bone per that many mean radii
    max_bones = 400
    straighten = STRAIGHTEN_DEFAULT  # Douglas-Peucker tolerance in local radii
    root = 'LOWEST'         # LOWEST | THICKEST | CURSOR
    symmetry = True
    symmetry_tolerance = 0.012   # fraction of the size of the shape (box diagonal)
    refine = True           # centre the nodes of a contraction graph in the tube (graph.refine_centre); False = stage 1 nodes
    stub_base = 0.8         # leaf chains shorter than (stub_base + stub_gain * (1 - detail)) x their own radius are stubs and dropped
    stub_gain = 2.5
    place_junctions = True  # False = stage 1 behaviour, used only to measure "before"
    join = True             # False = never join pieces (tests)
    hub_factor = 1.0        # junctions closer than this many local radii are one hub
    merge_hubs = True       # round 2: junctions closer than one local radius become one hub (False = round 1, used to measure 'before')
    limb_start = 'OFFSET'   # round 2: how a limb leaves its parent: OFFSET (first joint on the parent's surface, unconnected parent link), CONNECTOR (one short bone from the parent's line to the surface joint), CENTRE (round 1: first bone starts on the parent's centre line)
    voxel_budget = 6_000_000

    def __init__(self, **kw):
        for k, v in kw.items():
            if not hasattr(self, k):
                raise AttributeError(k)
            setattr(self, k, v)


class Result:
    def __init__(self):
        self.bones = []          # flat bone dicts, parents before children
        self.chains = []         # per piece: list of Chain
        self.pieces = []         # per piece: dict(root, stub, nodes)
        self.graph = None        # G.Graph after clean-up (live nodes have edges)
        self.timing = {}
        self.info = {}
        self.V = None            # world vertices of the evaluated objects (n,3)
        self.vertex_bone = None  # round 2: bone index per vertex for an assembly of rigid parts (method PIECES), else None
        self.F = None


def graph_to_skel(g):
    """live nodes and edges of a Graph as the shared format (for the scorer)."""
    live = [i for i in range(len(g)) if g.adj[i]]
    new = {o: k for k, o in enumerate(live)}
    nodes = [[float(g.P[i][0]), float(g.P[i][1]), float(g.P[i][2]), float(g.Rin[i])] for i in live]
    edges = sorted({(min(new[a], new[b]), max(new[a], new[b])) for a in live for b in g.adj[a]})
    return {'nodes': nodes, 'edges': [list(e) for e in edges]}


def bones_to_skel(bones):
    """the rig as a centre-line graph: one node per joint (heads and tails that coincide are one node)."""
    key = {}
    nodes, edges = [], []

    def nid(p, r):
        k = tuple(np.round(p, 7))
        if k not in key:
            key[k] = len(nodes)
            nodes.append([float(p[0]), float(p[1]), float(p[2]), float(r)])
        return key[k]
    for b in bones:
        a = nid(b['head'], b['rh'])
        c = nid(b['tail'], b['rt'])
        if a != c:
            edges.append([a, c])
    return {'nodes': nodes, 'edges': edges}


def detect_mirror(V, bvh, tol_abs, x0=None, samples=2500):
    """mirror symmetry about the plane x = x0 (default: middle of the box): share of surface points whose mirror
    image lies within tol_abs of the surface. Returns (share, x0)."""
    from mathutils import Vector
    if x0 is None:
        x0 = float((V[:, 0].min() + V[:, 0].max()) / 2)
    rng = np.random.default_rng(3)
    sel = rng.choice(len(V), size=min(samples, len(V)), replace=False)
    ok = 0
    for i in sel:
        p = V[i]
        q = Vector((2 * x0 - p[0], p[1], p[2]))
        hit = bvh.find_nearest(q)
        if hit[3] is not None and hit[3] <= tol_abs:
            ok += 1
    return ok / max(len(sel), 1), x0


def analyse(objects, opts=None, cursor=None, raw=None):
    """raw: optional (nodes, edges, info) of a centre line already computed (tests reuse it to compare settings)."""
    from mathutils.bvhtree import BVHTree
    opts = opts or Options()
    R = Result()
    T = R.timing
    t0 = time.perf_counter()
    V, F = G.gather_world(objects)
    R.V, R.F = V, F
    bvh = BVHTree.FromPolygons([tuple(v) for v in V.tolist()], [tuple(t) for t in F.tolist()])
    T['gather'] = time.perf_counter() - t0
    diag = float(np.linalg.norm(V.max(0) - V.min(0)))
    # Round 2, point 5: an assembly of separate rigid parts (chair, lamp, robot arm) gets one bone per part, with joints at the contacts
    if opts.shape in ('AUTO', 'PIECES'):
        t0 = time.perf_counter()
        det = PC.detect(V, F, diag, forced=(opts.shape == 'PIECES'))
        if det is not None:
            import bpy
            dg = bpy.context.evaluated_depsgraph_get()
            parts, off = [], 0
            for ob in objects:
                n = len(ob.evaluated_get(dg).data.vertices)
                parts.append((ob.name, off, n))
                off += n
            R.bones, R.vertex_bone, pinfo = PC.build(V, F, det, diag, parts, opts.root, cursor)
            R.info.update(pinfo)
            R.info.update(method='PIECES', symmetric=False)
            R.raw = ([], [], {})
            R.skel_clean = R.skel_joined = bones_to_skel(R.bones)
            T['pieces'] = time.perf_counter() - t0
            T['total'] = sum(v for k, v in T.items() if k not in ('centre_line_detail', 'total'))
            return R
        T['pieces'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    nodes, edges, info = raw if raw is not None else G.centre_line(objects, 'AUTO' if opts.shape == 'PIECES' else opts.shape, opts.detail, opts.voxel_budget, open_mesh=G.has_boundary(F))   # Separate Pieces on a single piece: nothing to separate, Auto
    T['centre_line'] = time.perf_counter() - t0
    R.raw = (nodes, edges, info)
    T['centre_line_detail'] = info['timing']
    R.info.update(info)
    t0 = time.perf_counter()
    g = G.load_graph(nodes, edges)
    G.inside_radii(g, bvh)
    T['inside_radii'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    touch = None
    face_label = None
    if opts.join and len(g.pieces()) > 1:
        face_label = G.face_shells(F, len(V))
        eps = {}
        for l in np.unique(face_label):
            rs = [g.Rin[n] for n in range(len(g)) if g.adj[n] and g.face[n] >= 0 and face_label[g.face[n]] == l]
            if rs:
                eps[int(l)] = 0.25 * float(np.median(rs))
        touch = G.touching_shells(V, F, face_label, eps)
    R.info['joins'] = G.join_pieces(g, touch=touch, face_label=face_label) if opts.join else 0
    G.finish_radii(g)
    T['join'] = time.perf_counter() - t0
    t0 = time.perf_counter()
    if opts.refine and R.info.get('method') == 'LIMBS':
        G.refine_centre(g, bvh)
        G.finish_radii(g)
    T['refine'] = time.perf_counter() - t0
    # mirror symmetry is measured before the hubs are merged: a merged hub of a symmetric shape is put on the mirror plane (round 2)
    t_sym = 0.0
    sym = None
    if opts.symmetry:
        t0 = time.perf_counter()
        share, x0 = detect_mirror(V, bvh, opts.symmetry_tolerance * diag)
        sym = (share, x0)
        R.info['symmetry_share'] = share
        t_sym += time.perf_counter() - t0
    t0 = time.perf_counter()
    hub_x0 = sym[1] if (sym is not None and sym[0] >= 0.95) else None
    R.info['hubs_merged'] = G.merge_hubs(g, bvh, opts.hub_factor, x0=hub_x0) if opts.merge_hubs else 0     # round 2, point 2
    T['hubs'] = time.perf_counter() - t0
    R.graph = g
    R.skel_joined = graph_to_skel(g)
    pieces = g.pieces()
    # biggest pieces first so that names are stable (A is the longest)
    def plen(c):
        return sum(float(np.linalg.norm(g.P[a] - g.P[b])) for a in c for b in g.adj[a] if a < b)
    pieces.sort(key=lambda c: -plen(c))
    t_tree = t_junc = t_chain = 0.0
    use_sym = sym is not None and sym[0] >= 0.95
    R.info['symmetric'] = bool(use_sym)
    multi = len(pieces) > 1
    blen = opts.bone_length if opts.bone_length > 0 else 0.0     # 0 = Auto count (review patch)
    allbones = []
    if multi:
        allbones.append(None)       # slot for the armature root, filled below
    zmin = float(V[:, 2].min())
    for pi, comp in enumerate(pieces):
        t0 = time.perf_counter()
        root = G.choose_root(g, comp, opts.root, cursor)
        tree = G.make_tree(g, root)
        if use_sym:
            tree.mirror = sym[1]
        t_tree += time.perf_counter() - t0
        t0 = time.perf_counter()
        moved = G.place_junctions(tree, stats=R.info) if opts.place_junctions else 0
        t_junc += time.perf_counter() - t0
        t0 = time.perf_counter()
        noise = R.info.get('voxel_size', 0.0) * 1.2 if R.info.get('method') == 'BLOB' else 0.0
        # Round 2: the stub rule no longer depends on Detail below 0.6 (it removed real limbs at 0.2); Detail below the default prunes by limb size (chains.limb_share_threshold)
        minlen = opts.stub_gain * (1.0 - max(opts.detail, G.AUTO_PICK_DETAIL)) + opts.stub_base
        ch = C.build_piece_chains(tree, opts.straighten, blen, max(8, opts.max_bones // max(len(pieces), 1)), noise, minlen, 0.03 * diag, diag, opts.limb_start, C.limb_share_threshold(opts.detail), 3 if use_sym else 0)
        t_chain += time.perf_counter() - t0
        t0 = time.perf_counter()
        if use_sym:
            tol = max(opts.symmetry_tolerance * diag, 0.35 * float(np.median([g.Rin[n] for c in ch for n in c.nodes])))
            R.info['sym_pairs'] = R.info.get('sym_pairs', 0) + C.symmetrize(ch, sym[1], tol)
        t_sym += time.perf_counter() - t0
        prefix = (C._letters(pi) + '.') if multi else ''
        roles = {}
        if use_sym:
            # Round 2, point 3: role names where the shape clearly has them (mirror pairs on the main chain), see chains.assign_roles
            pr = [i for i, c in enumerate(ch) if i > 0 and c.parent == 0 and c.pairs >= 0 and c.side == 'L']
            ground = float(V[:, 2].min())
            flat = set()
            if pr:
                legless = [i for i in pr if min(float(ch[i].pts[:, 2].min()), float(ch[i].pts[-1][2])) - ground > max(0.06 * diag, 2.0 * float(np.mean(ch[i].rad)))]
                if legless:
                    flat = C.flat_chains(ch, V, legless)
            roles = C.assign_roles(ch, sym[1], tol, ground, diag, {i: True for i in flat})
        R.info['roles'] = sorted(set(roles.values())) if roles else []
        # Round 2, point 3: the last joint of a leg goes down to the sole (1 % of the size above the lowest point of the shape). The centre line ends in the middle of
        # the foot (3 cm above the ground on the teddy), and the Puppet Pose map pins a foot only when the tip of the end bone is within 3 % of the size of the ground.
        for i, rl in roles.items():
            if rl == 'leg':
                ch[i].pts = ch[i].pts.copy()
                ch[i].pts[-1, 2] = min(float(ch[i].pts[-1, 2]), float(V[:, 2].min()) + 0.01 * diag)
        C.name_chains(ch, prefix, roles)
        stub = len(tree.children[root]) >= 2
        ground = zmin if opts.root == 'LOWEST' else None
        bones = C.make_bones(ch, g, root, stub, prefix, None, ground)
        off = len(allbones)
        for b in bones:
            b['parent'] = (b['parent'] + off) if b['parent'] >= 0 else (0 if multi else -1)
            if b['parent'] == 0 and multi:
                b['connect'] = False
            b['piece'] = pi
            allbones.append(b)
        R.chains.append(ch)
        R.pieces.append({'root': root, 'stub': stub, 'nodes': comp})
    if multi:
        roots = [g.P[p['root']] for p in R.pieces]
        zr = zmin
        # Review patch: under the root of the biggest piece (pieces are sorted longest first). The mean of the piece roots put the
        # bone in empty space (robot arm: a stray bone beside the base).
        cx, cy = float(roots[0][0]), float(roots[0][1])
        rr = float(np.median([g.Rin[p['root']] for p in R.pieces]))
        allbones[0] = dict(name='root', head=np.array([cx, cy, zr]), tail=np.array([cx, cy, zr + max(rr, 1e-3)]), rh=rr, rt=rr,
                           parent=-1, connect=False, chain=-1, jh=('top', 'h'), jt=('top', 't'), piece=-1)
    R.bones = allbones
    R.skel_clean = graph_to_skel(g)
    T['root_tree'] = t_tree
    T['junctions'] = t_junc
    T['chains'] = t_chain
    T['symmetry'] = t_sym
    T['total'] = sum(v for k, v in T.items() if k not in ('centre_line_detail', 'total'))
    return R
