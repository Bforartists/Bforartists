"""patch_root.py - review patch: root of a piece that lies on the ground as one run (snake, hose ring, scarf), and the armature root bone
of several pieces under the biggest piece (robot arm). Plain python, edits the patched copy once."""
import os, sys
D = sys.argv[1]
p = os.path.join(D, 'graph.py')
s = open(p).read()
old = """    S = [i for i, z in zip(cs, Z) if z <= band]
    if len(S) == 1:
        return S[0]
"""
new = """    S = [i for i, z in zip(cs, Z) if z <= band]
    if len(S) == 1:
        return S[0]
    # Review patch: a piece without junctions that lies on the ground (a snake, a scarf, a hose ring) has many ground nodes, and the node
    # "nearest to all of them" is its middle: the run was split into two chains rooted in the middle. A run is rooted at its LOWER END
    # (the snake's tail tip, as the truth chains do); a ring at its lowest node, where make_tree cuts it (one chain around the ring).
    deg = [len(g.adj[i]) for i in cs]
    if max(deg) <= 2:
        ends = [i for i, d in zip(cs, deg) if d == 1]
        pool = ends if len(ends) == 2 else cs
        return min(pool, key=lambda i: g.P[i][2] - g.Rin[i])
"""
assert old in s
s = s.replace(old, new)
old2 = """    T = Tree(g, root)
    dist = {root: 0.0}"""
new2 = """    T = Tree(g, root)
    # Review patch: a pure ring (every node has two neighbours) is cut AT the root, so the ring is one chain that starts at the root
    # and runs all the way round, instead of two chains from the root that meet on the far side.
    ring, seen, stack = True, {root}, [root]
    while stack and ring:
        u = stack.pop()
        if len(g.adj[u]) != 2:
            ring = False
        for v in g.adj[u]:
            if v not in seen:
                seen.add(v)
                stack.append(v)
    if ring and len(seen) > 2:
        g.unlink(root, max(g.adj[root], key=lambda v: g.P[v][2]))
    dist = {root: 0.0}"""
assert old2 in s
s = s.replace(old2, new2)
open(p, 'w').write(s)

p = os.path.join(D, 'pipeline.py')
s = open(p).read()
old3 = """        roots = [g.P[p['root']] for p in R.pieces]
        zr = zmin
        cx = float(np.mean([r[0] for r in roots]))
        cy = float(np.mean([r[1] for r in roots]))"""
new3 = """        roots = [g.P[p['root']] for p in R.pieces]
        zr = zmin
        # Review patch: under the root of the biggest piece (pieces are sorted longest first). The mean of the piece roots put the
        # bone in empty space (robot arm: a stray bone beside the base).
        cx, cy = float(roots[0][0]), float(roots[0][1])"""
assert old3 in s
s = s.replace(old3, new3)
open(p, 'w').write(s)
print('patched')
