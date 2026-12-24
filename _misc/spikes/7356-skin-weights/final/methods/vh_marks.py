# What it is: "Volume Weights" prototype, part 6: the artist's marks (issue #7356): cut walls and protected areas.
# Must never: derive weights or falloffs from distances through the cubes, or change mesh geometry.
"""Data conventions (native data, paintable in Weight Paint or assignable in Edit Mode):

  vertex group "weights_cut"      a face with all corners in it is itself a wall (parts that touch);
                                  any other edge with both ends in it is a cut line, driven into the body
                                  along the inward normal (webbing, fused arm, pocket).
  vertex group "weights_protect"  points with weight above 0.5 keep the deform weights they have.
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

CUT = "weights_cut"
PROTECT = "weights_protect"


def marked_points(meshes, name, seams=False):
    """True per point (all meshes in one row) for points in the group `name` with weight above 0.5."""
    out = []
    for ob in meshes:
        mask = np.zeros(len(ob.data.vertices), bool)
        group = ob.vertex_groups.get(name)
        if group is not None:
            for v in ob.data.vertices:
                mask[v.index] = any(g.group == group.index and g.weight > 0.5 for g in v.groups)
        out.append(mask)
    return np.concatenate(out)


def cut_walls(meshes, counts, marked, seams=False):
    """(face triangles, line edges) in global point numbers."""
    face_tris, edges, base = [], [], 0
    for ob, n in zip(meshes, counts):
        covered = set()
        ob.data.calc_loop_triangles()
        for t in ob.data.loop_triangles:
            corners = [i + base for i in ob.data.polygons[t.polygon_index].vertices]
            if marked[corners].all():
                face_tris.append([i + base for i in t.vertices])
        for poly in ob.data.polygons:
            if all(marked[i + base] for i in poly.vertices):
                covered.update(tuple(sorted(k)) for k in poly.edge_keys)
        for e in ob.data.edges:
            a, b = e.vertices
            line = marked[a + base] and marked[b + base] and tuple(sorted((a, b))) not in covered
            if line or (seams and e.use_seam):
                edges.append((a + base, b + base))
        base += n
    return np.array(face_tris, np.int64).reshape(-1, 3), np.array(edges, np.int64).reshape(-1, 2)


def outward(points, normals, tree, which, h):
    """Normals turned to point out of the body at the points `which`: count the skins a straight ray crosses."""
    def inside(p):
        count, at, way = 0, Vector(p), Vector((0.5377, 0.2811, 0.7949))
        while count < 64:
            hit = tree.ray_cast(at, way)
            if hit[0] is None:
                return count % 2 == 1
            count, at = count + 1, hit[0] + way * 1e-2 * h
        return False
    out = normals.copy()
    for i in which:
        p, n = points[i], normals[i] * 0.3 * h
        if inside(p + n) and not inside(p - n):
            out[i] = -normals[i]
    return out


def faces_without_partner(points, normals, face_tris, tree, h):
    """How many marked faces do not lie against another skin (within 3 cubes outward)."""
    lone = 0
    for t in face_tris:
        n = normals[t].mean(0)
        n /= max(np.linalg.norm(n), 1e-20)
        lone += tree.ray_cast(Vector(points[t].mean(0) + n * 0.02 * h), Vector(n), 3 * h)[0] is None
    return lone


def ribbons(points, normals, tris, edges, h, depth=None):
    """Wall triangles under each cut line. depth None = right through to the opposite skin."""
    if not len(edges):
        return np.empty((0, 3, 3))
    tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
    deep = {}                  # (the ray starts below the skin: at a vertex it would hit the point's own faces)
    for i in np.unique(edges):
        p, n = points[i], normals[i]
        d = depth
        if d is None:
            hit = tree.ray_cast(Vector(p - n * h * 0.3), Vector(-n))
            d = hit[3] + 0.3 * h if hit[0] is not None else 4 * h
        deep[i] = (p + n * 1.5 * h, p - n * (d + 1.5 * h))
    out = []
    degree = np.bincount(edges.ravel(), minlength=len(points))
    for a, b in edges:
        (a0, a1), (b0, b1) = deep[a], deep[b]
        out += [(a0, b0, b1), (a0, b1, a1)]
        # A line that ends on the mesh border must also close the shell cubes just past its last point.
        for end, other, (e0, e1) in ((a, b, deep[a]), (b, a, deep[b])):
            if degree[end] == 1:
                step = points[end] - points[other]
                step *= 2 * h / max(np.linalg.norm(step), 1e-12)
                out += [(e0, e0 + step, e1 + step), (e0, e1 + step, e1)]
    return np.array(out)


def cut_links(grid, cubes, walls):
    """Set the weight of every link between two cube centres that a wall triangle crosses to 0."""
    count = 0
    # Cube centres at whole numbers. The tiny generic offset settles walls that pass exactly through centres
    # (symmetric meshes do): every row is then cut once, on the same side.
    g = (walls - grid.origin) / grid.h - 0.5 + np.array([1.3e-4, 2.1e-4, 1.7e-4])
    for tri in g:
        lo = np.floor(tri.min(0) - 1e-6).astype(int)
        hi = np.ceil(tri.max(0) + 1e-6).astype(int)
        for axis in range(3):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            us = np.arange(max(lo[u], 0), min(hi[u], grid.shape[u] - 1) + 1)
            vs = np.arange(max(lo[v], 0), min(hi[v], grid.shape[v] - 1) + 1)
            if not len(us) or not len(vs):
                continue
            uu, vv = [x.ravel().astype(float) for x in np.meshgrid(us, vs, indexing="ij")]
            a, b, c = tri

            def side(p, q):
                return (q[u] - p[u]) * (vv - p[v]) - (q[v] - p[v]) * (uu - p[u])
            w0, w1, w2 = side(b, c), side(c, a), side(a, b)
            area = w0 + w1 + w2
            eps = 1e-7
            inside = (((w0 >= -eps) & (w1 >= -eps) & (w2 >= -eps)) |
                      ((w0 <= eps) & (w1 <= eps) & (w2 <= eps))) & (np.abs(area) > 1e-9)
            if not inside.any():
                continue
            depth = (w0 * a[axis] + w1 * b[axis] + w2 * c[axis])[inside] / area[inside]
            start = np.floor(depth).astype(int)        # the link runs from centre `start` to `start + 1`
            ok = (start >= 0) & (start < grid.shape[axis] - 1)
            ijk = np.empty((int(ok.sum()), 3), int)
            ijk[:, u], ijk[:, v], ijk[:, axis] = uu[inside][ok], vv[inside][ok], start[ok]
            node = cubes.index[tuple(ijk.T)]
            node = node[node < cubes.n]
            other = cubes.nb[node, axis * 2]
            live = (other < cubes.n) & (cubes.w[node, axis * 2] > 0)
            cubes.w[node[live], axis * 2] = 0
            cubes.w[other[live], axis * 2 + 1] = 0
            count += int(live.sum())
    return count


def inward(points, normals, tree, values, h, depth):
    """The same values repeated down the inward normal, to `depth` times the way through the body."""
    pts, val = [points], [values]
    for p, n, v in zip(points, normals, values):
        hit = tree.ray_cast(Vector(p - n * h * 0.3), Vector(-n))
        if hit[0] is None:
            continue
        steps = int(hit[3] * depth / h)
        if steps:
            pts.append(p - n * (h * np.arange(1, steps + 1))[:, None])
            val.append(np.repeat(v[None], steps, 0))
    return np.concatenate(pts), np.concatenate(val)


def surface_samples(points, weights, tris, protected, h):
    """Protected points, plus points spread over protected triangles so that no cube is skipped."""
    """`weights` may carry extra columns (normals); they are interpolated alike."""
    pts, val = [points[protected]], [weights[protected]]
    for t in tris[protected[tris].all(1)]:
        a, b, c = points[t]
        n = int(np.ceil(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / h))
        if n < 2:
            continue
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
        keep = (i + j) <= n
        bary = np.stack([n - i[keep] - j[keep], i[keep], j[keep]], 1) / n
        pts.append(bary @ points[t])
        val.append(bary @ weights[t])
    return np.concatenate(pts), np.concatenate(val)


def hold_values(grid, cubes, stencil_type, samples, values):
    """Cube values that read back as the protected weights: the splat of the samples (weighted mean)."""
    usable = np.ones(cubes.n, bool)
    st = stencil_type(grid, cubes, usable, samples)
    total = np.zeros(cubes.n + 1)
    acc = np.zeros((cubes.n + 1, values.shape[1]))
    for c in range(8):
        np.add.at(total, st.node[:, c], st.tw[:, c])
        np.add.at(acc, st.node[:, c], st.tw[:, c:c + 1] * values)
    nodes = np.flatnonzero(total[:-1] > 0.05)
    held = acc[nodes] / total[nodes, None]
    held /= np.maximum(held.sum(1, keepdims=True), 1e-20)
    return nodes, held.astype(np.float32)
