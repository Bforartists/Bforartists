# SPDX-License-Identifier: GPL-2.0-or-later
"""Issue #7356, repair step: today's automatic weights, made to not fail.

The solve itself stays Bforartists' own operator (parent_set with ARMATURE_AUTO), run on temporary
copies. Around it sit three repairs, each with its own switch so it can be measured alone:

scale   the solver has a fixed tolerance that drops small triangles: run the copy at a larger size
pieces  one loose piece without heat stops, or silently empties, the rest: solve it on its own
fill    points that still have nothing take weights from their neighbours or the nearest surface

A fourth switch, "centre" (run the copy near the world origin), is off: it was measured, it helps a
character far from the origin but also changes characters that did not fail.

Must never: change mesh data, object transforms or bones of the caller, parent the caller's meshes,
save a file, or leave temporary data behind. A mesh that today's method handles must come out as
today's method weights it.
"""

import time

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

# The solver treats a triangle with |edge x edge| at or below this as having no shape.
SOLVER_EPS = float(np.finfo(np.float32).eps)

# Largest coordinate the scaled copy may reach. The solver starts its search for the closest bone at
# 1e10, so an unlimited factor (one freak triangle of 1e-14 m) would push every bone out of reach and
# spoil the healthy rest. Triangles that would need more than this are left to "pieces" and "fill".
MAX_SCALED_COORD = 2.0 ** 20

DEFAULTS = {
    "scale": True,
    # "needed": only when the solver would drop triangles. "unit": always bring to 1..2 units.
    "scale_mode": "needed",
    # Off: today's result depends on where the character stands (a ray can hit its own point's
    # triangles), so moving the copy changes weights of characters that did not fail. See RESULT.md.
    "centre": False,
    # "on_failure": only pieces the normal solve left empty, so nothing that worked changes.
    # "always": every loose piece alone, so pieces do not hide bones from each other; that also
    # repairs a barely seen piece (weighted without gap or warning) but changes meshes that had no
    # error. False: off.
    "pieces": "on_failure",
    "fill": True,
}


def compute_weights(mesh_obj, arm_obj, options=None) -> dict:
    start = time.perf_counter()
    opt = dict(DEFAULTS, **(options or {}))
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    names = [b.name for b in arm_obj.data.bones if b.use_deform]
    report = {"repairs": [], "objects": len(meshes), "pieces": 0, "pieces_resolved": 0,
              "triangles_dropped": 0, "unweighted_first": 0, "points_filled": 0,
              "points_from_nearest_bone": 0, "scale_factor": 1.0, "centred": False}
    if not names:
        return {"ok": False, "seconds": 0.0, "message": "No deforming bones", **report}

    keep = _remember_selection()
    temps = []
    try:
        parts = [_read_mesh(o) for o in meshes]
        xform = _safe_transform(parts, opt, report)
        arm_tmp = _copy_object(arm_obj, None, xform, temps)

        weights = _solve([(o, None) for o in meshes], arm_tmp, xform, names, temps)
        report["unweighted_first"] = int(sum((W.sum(1) <= 0).sum() for W in weights))
        report["pieces"] = int(sum(len(p["pieces"]) for p in parts))

        if opt["pieces"]:
            _solve_pieces(meshes, parts, weights, arm_tmp, xform, names, temps, opt, report)
        if opt["fill"]:
            _fill(parts, weights, arm_obj, names, report)

        for obj, W in zip(meshes, weights):
            _write(obj, arm_obj, names, W)
    finally:
        _remove(temps)
        _restore_selection(keep)

    left = int(sum((W.sum(1) <= 0).sum() for W in weights))
    total = int(sum(len(W) for W in weights))
    report["unweighted"] = left
    message = "%d of %d points without weights; repairs: %s" % (
        left, total, ", ".join(report["repairs"]) or "none needed")
    return {"ok": left == 0, "seconds": time.perf_counter() - start, "message": message, **report}


# ------------------------------------------------------------------ reading

def _read_mesh(obj):
    """World positions, triangles, edges and connected pieces of one mesh."""
    me = obj.data
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    mw = np.array(obj.matrix_world, np.float32)
    world = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
    me.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in me.loop_triangles], np.int64).reshape(-1, 3)
    edges = np.array([e.vertices[:] for e in me.edges], np.int64).reshape(-1, 2)
    return {"world": world, "tris": tris, "edges": edges, "pieces": _components(n, edges)}


def _components(n, edges):
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return [np.array(g) for g in groups.values()]


def _cross_lengths(world, tris):
    if not len(tris):
        return np.zeros(0, np.float32)
    a = world[tris[:, 1]] - world[tris[:, 0]]
    b = world[tris[:, 2]] - world[tris[:, 0]]
    return np.linalg.norm(np.cross(a, b), axis=1)


# ------------------------------------------------------------------ safe place and size

def _safe_transform(parts, opt, report):
    """Matrix for the temporary copies, or None when the character can be solved where it is."""
    pts = np.vstack([p["world"] for p in parts]).astype(np.float64)
    lo, hi = pts.min(0), pts.max(0)
    size = float((hi - lo).max()) or 1.0

    cross, longest = [], []
    for p in parts:
        w, t = p["world"].astype(np.float64), p["tris"]
        if len(t):
            cross.append(_cross_lengths(w, t))
            longest.append(np.max([((w[t[:, i]] - w[t[:, i - 1]]) ** 2).sum(1) for i in range(3)], axis=0))
    cross = np.concatenate(cross) if cross else np.zeros(0)
    longest = np.concatenate(longest) if longest else np.zeros(0)
    report["triangles_dropped"] = int((cross <= SOLVER_EPS).sum())

    factor = 1.0
    if opt["scale"]:
        if opt["scale_mode"] == "unit":
            factor = 2.0 ** np.ceil(np.log2(1.0 / size))
        else:
            # Triangles flat by shape stay flat at any size: they must not drive the factor.
            real = cross[cross > 1e-4 * longest]
            if len(real) and real.min() <= SOLVER_EPS:
                # A power of two changes only the exponent of a float, so ray tests behave alike.
                factor = 2.0 ** np.ceil(0.5 * np.log2(2.0 * SOLVER_EPS / real.min()))
                reach = max(float(np.abs(pts).max()), size)
                factor = max(1.0, min(factor, 2.0 ** np.floor(np.log2(MAX_SCALED_COORD / reach))))
    centre = (lo + hi) * 0.5
    # Only a character well away from the origin is moved: near it, today's result must stay.
    move = opt["centre"] and float(np.abs(centre).max()) > 2.0 * size

    if factor == 1.0 and not move:
        return None
    report["scale_factor"] = float(factor)
    report["centred"] = bool(move)
    if factor != 1.0:
        report["repairs"].append("scaled x%g" % factor)
    if move:
        report["repairs"].append("centred")
    return Matrix.Scale(float(factor), 4) @ Matrix.Translation(-Vector(centre) if move else Vector())


# ------------------------------------------------------------------ temporary copies

def _copy_object(obj, data, xform, temps):
    """Copy of an object in the scene; `data` replaces its data, `xform` moves and scales it."""
    tmp = obj.copy()
    if data is not None:
        tmp.data = data
    elif obj.type == "MESH":
        tmp.data = obj.data.copy()
    temps.append(tmp)
    bpy.context.scene.collection.objects.link(tmp)
    tmp.hide_viewport = False
    tmp.hide_select = False
    if tmp.type == "MESH":
        tmp.vertex_groups.clear()
        # Today's method reads the subdivision limit surface, so that one modifier stays.
        for mod in list(tmp.modifiers):
            if mod.type != "SUBSURF":
                tmp.modifiers.remove(mod)
    if xform is not None:
        world = xform @ obj.matrix_world
        tmp.parent = None
        tmp.constraints.clear()
        tmp.animation_data_clear()
        tmp.delta_location = (0, 0, 0)
        tmp.delta_rotation_euler = (0, 0, 0)
        tmp.delta_scale = (1, 1, 1)
        tmp.matrix_world = world
    return tmp


def _solve(jobs, arm_tmp, xform, names, temps):
    """Today's operator on copies. jobs: (object, piece mesh or None). One weight matrix per job."""
    copies = [_copy_object(obj, data, xform, temps) for obj, data in jobs]
    bpy.context.view_layer.update()  # once: per copy it grows with the square of the pieces
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for c in copies:
        c.select_set(True)
    arm_tmp.select_set(True)
    bpy.context.view_layer.objects.active = arm_tmp
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    out = []
    for c in copies:
        W = np.zeros((len(c.data.vertices), len(names)), np.float64)
        column = {g.index: names.index(g.name) for g in c.vertex_groups if g.name in names}
        for v in c.data.vertices:
            for g in v.groups:
                if g.group in column:
                    W[v.index, column[g.group]] = g.weight
        out.append(W)
    return out


def _piece_mesh(obj, verts, faces, edges):
    """A mesh of some of the points of `obj`, in the same local space. Returns mesh and old indices."""
    index = {int(v): i for i, v in enumerate(verts)}
    me = bpy.data.meshes.new("repair_piece")
    me.from_pydata([obj.data.vertices[int(v)].co[:] for v in verts],
                   [(index[a], index[b]) for a, b in edges],
                   [[index[v] for v in f] for f in faces])
    me.update()
    return me


def _piece_geometry(obj, piece):
    inside = set(int(i) for i in piece)
    faces = [list(p.vertices) for p in obj.data.polygons if p.vertices[0] in inside]
    edges = [tuple(e.vertices) for e in obj.data.edges if e.is_loose and e.vertices[0] in inside]
    return faces, edges


# ------------------------------------------------------------------ repair: pieces

def _solve_pieces(meshes, parts, weights, arm_tmp, xform, names, temps, opt, report):
    jobs = []
    for k, (obj, part) in enumerate(zip(meshes, parts)):
        if len(part["pieces"]) < 2 and (weights[k].sum(1) > 0).any():
            continue  # one piece and it worked: nothing another solve could add
        for piece in part["pieces"]:
            empty = (weights[k][piece].sum(1) <= 0).mean() > 0.5
            if opt["pieces"] == "always" or empty:
                jobs.append((k, piece))
    if not jobs:
        return

    solved = _run_pieces(jobs, meshes, arm_tmp, xform, names, temps)
    retry = []
    for (k, piece), W in zip(jobs, solved):
        if (W.sum(1) > 0).any():
            weights[k][piece] = W
        else:
            weights[k][piece] = 0.0  # what the whole solve put there is not to be trusted
            retry.append((k, piece))
    resolved = len(jobs) - len(retry)

    if retry:
        resolved += _retry_without_flat(retry, meshes, parts, weights, arm_tmp, xform, names, temps, report)
    report["pieces_resolved"] = resolved
    if resolved:
        report["repairs"].append("%d piece(s) solved alone" % resolved)


def _run_pieces(jobs, meshes, arm_tmp, xform, names, temps):
    prepared = []
    for k, piece in jobs:
        faces, edges = _piece_geometry(meshes[k], piece)
        prepared.append((meshes[k], _piece_mesh(meshes[k], piece, faces, edges)))
    return _solve(prepared, arm_tmp, xform, names, temps)


def _retry_without_flat(retry, meshes, parts, weights, arm_tmp, xform, names, temps, report):
    """A triangle with no area leaves a point the solver cannot place: solve without such triangles,
    on whatever pieces remain. The points left out are filled later."""
    factor = report["scale_factor"]
    prepared, targets = [], []
    for k, piece in retry:
        tris = parts[k]["tris"]
        tris = tris[np.isin(tris[:, 0], piece)]
        good = tris[_cross_lengths(parts[k]["world"] * factor, tris) > SOLVER_EPS]
        if len(good) == len(tris) or not len(good):
            continue
        used = np.unique(good)
        lookup = -np.ones(len(parts[k]["world"]), np.int64)
        lookup[used] = np.arange(len(used))
        links = np.concatenate([good[:, [0, 1]], good[:, [1, 2]]])
        for sub in _components(len(used), lookup[links]):
            verts = used[sub]
            faces = good[np.isin(good[:, 0], verts)].tolist()
            prepared.append((meshes[k], _piece_mesh(meshes[k], verts, faces, [])))
            targets.append((k, verts))
    if not prepared:
        return 0
    done = 0
    for (k, verts), W in zip(targets, _solve(prepared, arm_tmp, xform, names, temps)):
        if (W.sum(1) > 0).any():
            weights[k][verts] = W
            done += 1
    if done:
        report["repairs"].append("flat triangles left out")
    return done


# ------------------------------------------------------------------ repair: fill

def _fill(parts, weights, arm_obj, names, report):
    before = [(W.sum(1) <= 0) for W in weights]
    if not any(b.any() for b in before):
        return
    for part, W in zip(parts, weights):
        _fill_from_neighbours(part, W)
    _fill_from_surface(parts, weights)
    report["points_from_nearest_bone"] = _fill_from_bones(parts, weights, arm_obj, names)
    report["points_filled"] = int(sum((b & (W.sum(1) > 0)).sum() for b, W in zip(before, weights)))
    if report["points_filled"]:
        report["repairs"].append("%d points filled" % report["points_filled"])


def _fill_from_neighbours(part, W):
    """Spread from weighted points over the edges, weighted points held fixed."""
    empty = W.sum(1) <= 0
    edges = part["edges"]
    if not empty.any() or not len(edges):
        return
    a = np.concatenate([edges[:, 0], edges[:, 1]])
    b = np.concatenate([edges[:, 1], edges[:, 0]])
    length = np.linalg.norm(part["world"][a] - part["world"][b], axis=1).astype(np.float64)
    pull = 1.0 / np.maximum(length, max(float(length.mean()), 1e-30) * 1e-3)
    a, b, pull = a[empty[a]], b[empty[a]], pull[empty[a]]

    known = ~empty
    # First a front that moves one ring at a time, so each point starts near its final value ...
    while True:
        take = known[b] & ~known[a]
        if not take.any():
            break
        total = np.zeros(len(W))
        summed = np.zeros_like(W)
        np.add.at(total, a[take], pull[take])
        np.add.at(summed, a[take], W[b[take]] * pull[take, None])
        new = total > 0
        W[new] = summed[new] / total[new, None]
        known |= new
    # ... then relax, which removes the streaks the front leaves.
    free = empty & known
    reach = known[a] & known[b]
    a, b, pull = a[reach], b[reach], pull[reach]
    total = np.zeros(len(W))
    np.add.at(total, a, pull)
    for _ in range(500):
        summed = np.zeros_like(W)
        np.add.at(summed, a, W[b] * pull[:, None])
        new = summed[free] / total[free, None]
        moved = float(np.abs(new - W[free]).max(initial=0))
        W[free] = new
        if moved < 1e-4:
            break


def _fill_from_surface(parts, weights):
    """Pieces with no weight at all take those of the nearest weighted triangle, of any mesh."""
    points, tris, values, base = [], [], [], 0
    for part, W in zip(parts, weights):
        good = (W.sum(1) > 0)
        t = part["tris"][good[part["tris"]].all(axis=1)] if len(part["tris"]) else part["tris"]
        points.append(part["world"])
        tris.append(t + base)
        values.append(W)
        base += len(W)
    points, tris, values = np.vstack(points), np.vstack(tris), np.vstack(values)
    if not len(tris):
        return
    tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
    for part, W in zip(parts, weights):
        for v in np.nonzero(W.sum(1) <= 0)[0]:
            hit, _normal, face, _distance = tree.find_nearest(Vector(part["world"][v]))
            if face is None:
                continue
            corners = [Vector(points[i]) for i in tris[face]]
            bary = barycentric_transform(hit, *corners, Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
            share = np.clip(np.array(bary), 0, 1)
            if not np.isfinite(share).all() or share.sum() <= 0:
                share = np.ones(3)
            W[v] = (share / share.sum()) @ values[tris[face]]


def _fill_from_bones(parts, weights, arm_obj, names):
    """Last resort, when nothing anywhere could be solved: the nearest bone takes the point."""
    mw = arm_obj.matrix_world
    bones = [arm_obj.data.bones[n] for n in names]
    a = np.array([(mw @ b.head_local)[:] for b in bones])
    u = np.array([(mw @ b.tail_local)[:] for b in bones]) - a
    count = 0
    for part, W in zip(parts, weights):
        for v in np.nonzero(W.sum(1) <= 0)[0]:
            p = part["world"][v].astype(np.float64)
            lam = np.clip(((p - a) * u).sum(1) / np.maximum((u * u).sum(1), 1e-30), 0, 1)
            W[v, int(np.argmin(np.linalg.norm(a + u * lam[:, None] - p, axis=1)))] = 1.0
            count += 1
    return count


# ------------------------------------------------------------------ writing and cleaning up

def _write(obj, arm_obj, names, W):
    every = list(range(len(W)))
    for j, name in enumerate(names):
        group = obj.vertex_groups.get(name)
        if group is None:
            group = obj.vertex_groups.new(name=name)
        else:
            group.remove(every)  # an earlier run or a painted group must not shine through
        for v in np.nonzero(W[:, j] > 0)[0]:
            group.add([int(v)], float(W[v, j]), "REPLACE")
    # A second run must not deform twice: use the modifier that already points at this armature.
    mod = next((m for m in obj.modifiers if m.type == "ARMATURE" and m.object == arm_obj), None)
    if mod is None:
        mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True
    mod.use_bone_envelopes = False


def _remember_selection():
    layer = bpy.context.view_layer
    return [(o, o.select_get()) for o in layer.objects], layer.objects.active


def _restore_selection(keep):
    states, active = keep
    for o, state in states:
        o.select_set(state)
    bpy.context.view_layer.objects.active = active


def _remove(temps):
    datas = [(o.type, o.data) for o in temps]
    for o in temps:
        bpy.data.objects.remove(o)
    for kind, data in datas:
        if kind == "MESH" and data.users == 0:
            bpy.data.meshes.remove(data)
    for me in [m for m in bpy.data.meshes if m.users == 0 and m.name.startswith("repair_piece")]:
        bpy.data.meshes.remove(me)
