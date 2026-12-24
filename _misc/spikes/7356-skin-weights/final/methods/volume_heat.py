# What it is: "Volume Weights" prototype (issue #7356): weights from heat spreading through cubes inside the body.
# Must never: derive weights from distances through the cubes, change mesh
# geometry, transforms or selection, or save files.
"""compute_weights(mesh_obj, arm_obj, options=None) -> dict

Options (all optional):
  resolution     cubes along the longest side; None = choose from how thin the mesh is
  across         cubes wanted across a thin part when choosing (3)
  thin_percentile  which part of the thickness values counts as "thin" (5)
  min_resolution, max_resolution  limits of the automatic choice (64, 320)
  max_cubes      solid cube budget; the cube size grows until it fits (1.5 million)
  votes          rays (of 6) that must agree for "inside" on holed meshes (4); 0 = flood only
  solid_rule     "touch" (design) or "centre" (test variant)
  precond        "multigrid" or "jacobi";  tol (1e-4);  batch (16);  threads (1);  coarse_start
  region         threshold: solve each bone only where its coarse heat exceeds it (None)
  sharpness      1 = as solved; above 1 tighter joints, below 1 wider
  core           thickness of a bone core as a share of the local body radius (None = one-cube wire); review experiment
  tie            how hard the core is held (30)
  limit, drop    most bones per point (4), smallest weight kept (0.005)
  write          False = compute only, create nothing
  keep           True = also return the arrays under "_data" (for tests); "field" adds cubes x bones
"""
import os
import sys
import threading
import time

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vh_core
import vh_cubes
import vh_graph
import vh_solve
import vh_transfer
import vh_walls      # 7356-walls: the surface as a wall
import vh_spheres    # 7356-walls: spheres per bone and skeleton walls

DEFAULTS = dict(resolution=None, across=3.0, thin_percentile=5, min_resolution=64, max_resolution=320,
                max_cubes=1_500_000, votes=4, solid_rule="touch", precond="multigrid", tol=1e-4,
                maxit=3000, batch=16, threads=1, coarse_start=False, region=None, sharpness=1.0,
                limit=4, drop=0.005, core=None, tie=30.0, write=True, keep=False,
                # 7356-walls: all off by default, so the core behaves as before
                surface_walls=False, wall_eps=0.02, skeleton_walls=False, hops=2, reach=float("inf"),
                wall_strength=0.0,
                # 7356-review: smallest bone distance (steps in the skeleton) a wall may separate, 0 = every wall;
                # overlap depth in cubes that still gets a wall, and its own bone distance; turn inside out pieces
                gate=0, overlap=0.0, overlap_hops=3, orient=False,
                grid_offset=(0.0, 0.0, 0.0))


def peak_memory_mb():
    """Peak working set of the whole process (Windows), else None."""
    try:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (n, ctypes.c_size_t) for n in ("peak", "ws", "a", "b", "c", "d", "e", "f")]
        c = Counters()
        c.cb = ctypes.sizeof(c)
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return round(c.peak / 2**20, 1)
    except Exception:
        return None


def collect(objects):
    """World space points, normals and triangles of all meshes (the base mesh, without modifiers)."""
    points, normals, tris, counts, base = [], [], [], [], 0
    for ob in objects:
        me = ob.data
        m = np.array(ob.matrix_world, np.float64)
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        no = np.empty(n * 3, np.float32)
        me.vertex_normals.foreach_get("vector", no)
        p = co.reshape(n, 3) @ m[:3, :3].T + m[:3, 3]
        q = no.reshape(n, 3) @ np.linalg.inv(m[:3, :3])
        q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-20)
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", t)
        t = t.reshape(-1, 3).astype(np.int64)
        if np.linalg.det(m[:3, :3]) < 0:          # mirrored object: keep faces pointing outwards
            t, q = t[:, ::-1], -q
        points.append(p)
        normals.append(q)
        tris.append(t + base)
        counts.append(n)
        base += n
    return np.concatenate(points), np.concatenate(normals), np.concatenate(tris), counts


def choose_cube_size(points, normals, tris, counts, lo, hi, o):
    longest = float((hi - lo).max())
    if o["resolution"]:
        return longest / o["resolution"], {"rule": "given"}
    from mathutils import Vector
    total, base, found = len(points), 0, []
    for n in counts:
        # One tree per object: an inward ray from a shirt must not report the air gap to the skin.
        sel = tris[(tris[:, 0] >= base) & (tris[:, 0] < base + n)] - base
        p, q = points[base:base + n], normals[base:base + n]
        base += n
        if not len(sel):
            continue
        tree = BVHTree.FromPolygons(p.tolist(), sel.tolist())
        step = max(1, total // 4000)
        found.append(vh_cubes.thickness([Vector(v) for v in p[::step]], [Vector(v) for v in q[::step]], tree, longest))
    t = np.concatenate(found) if found else np.empty(0)
    t = t[t > longest * 0.002]        # doubled skins and hits on the next face are not thickness
    thin = float(np.percentile(t, o["thin_percentile"])) if len(t) else longest / 64
    h = thin / o["across"]
    h = min(max(h, longest / o["max_resolution"]), longest / o["min_resolution"])
    # Whole multiples of 4 cubes along the longest side: rounding noise in the mesh then
    # does not change the cube size, and it stays independent of the character's scale.
    h = longest / (4 * round(longest / h / 4))
    return h, {"rule": "thickness", "thin_part": thin, "cubes_across_thin_part": thin / h}


def compute_weights(mesh_obj, arm_obj, options=None):
    o = dict(DEFAULTS)
    o.update(options or {})
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    start = last = time.perf_counter()
    times = {}

    def lap(name):
        nonlocal last
        now = time.perf_counter()
        times[name] = round(now - last, 4)
        last = now

    bones = [b for b in arm_obj.data.bones if b.use_deform]
    if not bones or not meshes:
        return {"ok": False, "seconds": 0.0, "message": "no deform bones or no mesh"}
    am = np.array(arm_obj.matrix_world, np.float64)
    segments = [tuple(am[:3, :3] @ np.array(v) + am[:3, 3] for v in (b.head_local, b.tail_local)) for b in bones]
    points, normals, tris, counts = collect(meshes)
    turned = 0
    if o["orient"]:                                # 7356-review
        tris, normals, turned = vh_walls.orient_pieces(tris, points, normals)
    if not len(tris):
        return {"ok": False, "seconds": 0.0, "message": "no faces to fill"}
    # Everything below works around the middle of the bounding box, so that a character standing
    # far from the world origin gives the same cubes (the ray tree stores single precision).
    centre = (points.min(0) + points.max(0)) / 2
    points = points - centre
    segments = [(head - centre, tail - centre) for head, tail in segments]
    lo, hi = points.min(0), points.max(0)
    lap("collect")

    h, res_info = choose_cube_size(points, normals, tris, counts, lo, hi, o)
    while True:                                    # stay inside the memory budget
        grid = vh_cubes.Grid(lo, hi, h)
        grid.origin = grid.origin - np.array(o["grid_offset"]) * h    # 7356-walls: tests move the grid (under 1 cube)
        if grid.size <= 60_000_000:
            solid, surface, fill_info = vh_cubes.fill(grid, points[tris], o["votes"], o["solid_rule"])
            if fill_info["cubes_solid"] <= o["max_cubes"]:
                break
        h *= 1.2
    lap("fill")

    cubes = vh_graph.Cubes(solid)
    # 7356-walls: walls are link weights, set before sources and connectivity are looked at
    wall_info = add_walls(o, grid, cubes, points, tris, segments, arm_obj, [b.name for b in bones], h)
    sources, src_info = vh_graph.bone_sources(grid, cubes, segments)
    fixed, val = vh_graph.fixed_values(cubes.n, sources)
    ties = None
    if o["core"]:
        tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
        radii = vh_core.local_radius(tree, segments)
        ties = vh_core.ties(grid, cubes, segments, radii, o["core"], o["tie"])
        # A bone outside the body has no core; it keeps its clamped cube with a unit tie.
        ties = [t if len(t[0]) else (hit, np.ones(len(hit), np.float32)) for t, hit in zip(ties, sources)]
        fixed, val = np.empty(0, np.int64), np.zeros((0, len(bones)), np.float32)
        heated = cubes.heated(np.unique(np.concatenate([t[0] for t in ties])))
    else:
        heated = cubes.heated(fixed)
    lap("sources")

    nodes, top, rhs = vh_solve.system(cubes, fixed, val, heated, ties)
    levels = vh_solve.hierarchy(top) if o["precond"] == "multigrid" or o["region"] else [top]
    stencil = vh_transfer.Stencil(grid, cubes, heated, points, normals)
    lap("setup")
    nb_bones = len(bones)
    raw = np.zeros((len(points), nb_bones), np.float32)
    sums = np.zeros(cubes.n, np.float32)
    span = np.array([np.inf, -np.inf])
    field = np.zeros((cubes.n, nb_bones), np.float32) if o["keep"] == "field" else None
    lock = threading.Lock()
    above = np.zeros(3)                  # cube/bone pairs above 1e-2, 1e-3, 1e-4: how local is a bone?

    def consume(sel, x):
        """Read one batch of bones back to the points, then forget its cube values."""
        part = np.zeros((cubes.n, x.shape[1]), np.float32)
        part[nodes] = x
        part[fixed] = val[:, sel]
        raw[:, sel] = stencil.apply(part)
        with lock:
            sums[:] += part.sum(1)
            above[:] += [(part > t).sum() for t in (1e-2, 1e-3, 1e-4)]
            span[0], span[1] = min(span[0], part.min()), max(span[1], part.max())
        if field is not None:
            field[:, sel] = part

    region_fraction = None
    if o["region"]:
        everything = rhs(slice(None))
        x, iters, region_fraction = vh_solve.solve_region(top, everything, levels, o["region"], o["tol"],
                                                          o["maxit"], o["precond"])
        resid = np.zeros(nb_bones)
        consume(slice(0, nb_bones), x)
    else:
        iters, resid = vh_solve.solve(levels, rhs, nb_bones, consume, o["tol"], o["maxit"], o["precond"],
                                      o["batch"], o["threads"], o["coarse_start"])
    lap("solve")

    sums = sums[heated]
    lost = stencil.lost
    w = vh_transfer.clean(raw, o["sharpness"], o["limit"], o["drop"])
    lap("transfer")

    if o["write"]:
        write(meshes, counts, arm_obj, bones, w)
    lap("write")

    names = [b.name for b in bones]
    result = {
        "walls": wall_info,      # 7356-walls
        "ok": bool((w.sum(1) > 0.99).all() and (not len(resid) or resid.max() < o["tol"])),
        "seconds": time.perf_counter() - start,
        "points": len(points), "bones": len(bones), "cube_size": h, "grid": list(grid.shape),
        "grid_cells": grid.size, "resolution": int(round(float((hi - lo).max()) / h)), "resolution_info": res_info,
        "cubes": int(cubes.n), "cubes_unheated": int(cubes.n - heated.sum()), "unknowns": int(top.n),
        "levels": [lv.n for lv in levels], **fill_info,
        "bones_clamped": [(names[i], round(d, 4)) for i, d in src_info["clamped"]],
        "bones_partly_outside": {names[i]: f for i, f in src_info["partly_outside"].items()},
        "cubes_shared_by_bones": src_info["shared_cubes"],
        "iterations": {n: int(i) for n, i in zip(names, iters)}, "iterations_max": int(iters.max()),
        "residual_max": float(resid.max()), "region_fraction": region_fraction,
        "cube_sum_error_max": float(np.abs(sums - 1).max()),
        "cube_value_range": [float(span[0]), float(span[1])],
        "points_without_weight": int((w.sum(1) < 0.5).sum()), "points_from_nearest_cube": int(lost),
        "share_of_cubes_above": dict(zip(("0.01", "0.001", "0.0001"), (above / (heated.sum() * nb_bones)).tolist())),
        "stage_seconds": times, "peak_memory_mb": peak_memory_mb(),
    }
    result["message"] = ("%d points, %d bones, %d cubes, %.2f s" % (len(points), len(bones), cubes.n, result["seconds"]))
    if src_info["clamped"]:
        result["message"] += ", %d bones outside the body" % len(src_info["clamped"])
    if o["keep"]:
        result["_data"] = dict(grid=grid, cubes=cubes, heated=heated, field=field, raw=raw, weights=w,
                               names=names, points=points + centre, tris=tris, solid=solid, surface=surface,
                               levels=levels, rhs=rhs, nodes=nodes, fixed=fixed, val=val, sources=sources,
                               segments=segments, counts=counts)
    return result


def add_walls(o, grid, cubes, points, tris, segments, arm_obj, names, h):
    """7356-walls: cut or weaken links where parts only touch. Returns a small report."""
    info = {}
    t = time.perf_counter()
    if o["surface_walls"]:
        apart = None
        if o["gate"] or o["overlap"]:              # 7356-review: whose bone is on each side of the contact
            tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
            rad = vh_spheres.radii(tree, segments, 0.5 * h)
            hops = vh_spheres.skeleton_hops(arm_obj.data.bones, names)

            def apart(p, q, joined):
                a, b = (vh_spheres.owners(x, segments, rad)[0] for x in (p, q))
                return hops[a, b] >= (o["overlap_hops"] if joined else o["gate"])
        cuts, air, info = vh_walls.surface_cuts(grid, points[tris], o["wall_eps"], apart, o["overlap"])
        info["air_cubes"] = vh_walls.isolate(cubes, air >= 1)
        info["links_cut_surface"] = vh_walls.apply_cuts(cubes, cuts)
    if o["skeleton_walls"]:
        tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
        rad = vh_spheres.radii(tree, segments, 0.5 * h)
        who, depth = vh_spheres.owners(grid.centre(cubes.ijk), segments, rad)
        hops = vh_spheres.skeleton_hops(arm_obj.data.bones, names)
        info["links_cut_skeleton"] = vh_spheres.skeleton_walls(cubes, who, depth, hops, o["hops"], o["reach"],
                                                              o["wall_strength"])
    info["seconds"] = round(time.perf_counter() - t, 3)
    return info


def write(meshes, counts, arm_obj, bones, w):
    base = 0
    for ob, n in zip(meshes, counts):
        part = w[base:base + n]
        base += n
        for i, bone in enumerate(bones):
            group = ob.vertex_groups.get(bone.name)
            if group:                       # old weights of this bone must not survive
                group.remove(range(n))
            else:
                group = ob.vertex_groups.new(name=bone.name)
            for v in np.flatnonzero(part[:, i] > 0):
                group.add((int(v),), float(part[v, i]), "REPLACE")
        mod = next((m for m in ob.modifiers if m.type == "ARMATURE" and m.object == arm_obj), None)
        if mod is None:
            mod = ob.modifiers.new("Armature", "ARMATURE")
            mod.object = arm_obj
        mod.use_vertex_groups = True
        mod.use_bone_envelopes = False
        ob.data.update()
