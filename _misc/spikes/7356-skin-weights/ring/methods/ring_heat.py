# What it is: "Volume Weights" with the artist's controls (issue #7356): joint ring, cut, protect, clothes.
#   Uses the copied core modules (volume_heat, vh_cubes, vh_graph, vh_solve, vh_transfer) without editing them.
# Must never: derive weights from distances through the cubes, change geometry, transforms or selection,
#   switch envelope deformation on, or save files.
"""compute_weights(mesh_obj, arm_obj, options=None) for the bench, and Session for the ring gesture.

Options on top of the core ones:
  ring        True: the joint ring (envelope radius) sets the blend width
  radii       "auto": keep rings that are neither a Blender default nor equal to what is measured now
              "measure": measure the body at each joint and write it (first run)
              "keep": use the bone's head_radius as it is
  write_radii write measured radii to the bones (not when a modifier deforms by envelopes)
  ring_scale  every ring radius times this (for tests and for a global slider)
  cut, protect  use the vertex groups "weights_cut" / "weights_protect"
  protect_depth  0 = hold the skin only; 0.5 = hold half way through the body under the protected area
  cut_depth   None = through the body;  cut_seams  mesh seams are cut lines too
  clothes     names of objects whose weights are copied from the skin below them
"""
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vh_core
import vh_cubes
import vh_graph
import vh_marks
import vh_ring
import vh_solve
import vh_transfer
import volume_heat

DEFAULTS = dict(volume_heat.DEFAULTS, ring=True, radii="auto", write_radii=True, ring_scale=1.0,
                cut=True, protect=True, core=0.6, tie=100.0, grid_shift=0.0, cut_depth=None, cut_seams=False, protect_depth=0.5, clothes=(), threads=1)


def read_groups(meshes, names):
    index = {n: i for i, n in enumerate(names)}
    rows = []
    for ob in meshes:
        col = {g.index: index[g.name] for g in ob.vertex_groups if g.name in index}
        w = np.zeros((len(ob.data.vertices), len(names)), np.float32)
        for v in ob.data.vertices:
            for g in v.groups:
                if g.group in col:
                    w[v.index, col[g.group]] = g.weight
        rows.append(w)
    return np.concatenate(rows)


def looks_default(bone, parent, joined):
    """The radii Blender gives by itself: 0.10 (new bone, import), 0.1 or 0.25 x length (add, extrude), or, on a
    connected bone, the default tail radius of the parent (0.05, or 0.05 / 0.1 x its length)."""
    def close(a, b):
        return abs(a - b) < 1e-4 * max(b, 1e-9)
    r = bone.head_radius
    own = close(r, 0.1) or close(r, 0.1 * bone.length) or close(r, 0.25 * bone.length)
    return own or (joined and any(close(r, x) for x in (0.05, 0.05 * parent.length, 0.1 * parent.length)))


class Session:
    """Everything that does not change while a ring is dragged, and the current field."""

    def __init__(self, mesh_obj, arm_obj, options=None):
        self.o = o = dict(DEFAULTS)
        o.update(options or {})
        self.times = {}
        self.warnings = []
        t = time.perf_counter()

        def lap(name):
            nonlocal t
            now = time.perf_counter()
            self.times[name] = self.times.get(name, 0) + now - t
            t = now

        self.meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
        self.arm = arm_obj
        self.bones = [b for b in arm_obj.data.bones if b.use_deform]
        self.names = [b.name for b in self.bones]
        am = np.array(arm_obj.matrix_world, np.float64)
        self.scale = float(abs(np.linalg.det(am[:3, :3])) ** (1 / 3))
        segments = [tuple(am[:3, :3] @ np.array(v) + am[:3, 3] for v in (b.head_local, b.tail_local))
                    for b in self.bones]
        points, normals, tris, counts = volume_heat.collect(self.meshes)
        centre = (points.min(0) + points.max(0)) / 2
        points = points - centre
        self.segments = [(a - centre, b - centre) for a, b in segments]
        self.points, self.normals, self.tris, self.counts = points, normals, tris, counts
        lo, hi = points.min(0), points.max(0)

        h, _ = volume_heat.choose_cube_size(points, normals, tris, counts, lo, hi, o)
        while True:
            grid = vh_cubes.Grid(lo, hi, h)
            grid.origin = grid.origin + o["grid_shift"] * h          # for tests: does the grid's place matter?
            if grid.size <= 60_000_000:
                solid, _, fill = vh_cubes.fill(grid, points[tris], o["votes"], o["solid_rule"])
                if fill["cubes_solid"] <= o["max_cubes"]:
                    break
            h *= 1.2
        self.grid, self.h = grid, h
        lap("fill")

        self.cubes = cubes = vh_graph.Cubes(solid)
        self.centres = grid.centre(cubes.ijk)
        self.cut_links = 0
        marked = vh_marks.marked_points(self.meshes, vh_marks.CUT) if o["cut"] else np.zeros(len(points), bool)
        if marked.any() or o["cut_seams"]:
            face_tris, edges = vh_marks.cut_walls(self.meshes, counts, marked, o["cut_seams"])
            skin = BVHTree.FromPolygons(points.tolist(), tris.tolist())
            turned = vh_marks.outward(points, normals, skin, np.union1d(np.unique(edges), np.flatnonzero(marked)), h)
            walls = vh_marks.ribbons(points, turned, tris, edges, h, o["cut_depth"])
            lone = vh_marks.faces_without_partner(points, turned, face_tris, skin, h)
            if lone:
                self.warnings.append("%d marked faces have no other skin near them: a painted band does not cut, "
                                     "mark a single line of edges" % lone)
            if len(face_tris):
                walls = np.concatenate([walls, points[face_tris]])
            self.cut_links = vh_marks.cut_links(grid, cubes, walls)
        lap("cut")

        self.sources, self.src_info = vh_graph.bone_sources(grid, cubes, self.segments)
        tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
        radii = vh_core.local_radius(tree, self.segments)
        ties = vh_core.ties(grid, cubes, self.segments, radii, o["core"], o["tie"])
        # A bone outside the body has no core: its clamped cube is tied instead.
        self.ties = [t if len(t[0]) else (hit, np.ones(len(hit), np.float32)) for t, hit in zip(ties, self.sources)]
        nb = len(self.bones)
        self.known = np.zeros((cubes.n, nb), np.float32)        # held (protected) values only
        self.fixed = np.zeros(cubes.n, bool)

        self.protected = vh_marks.marked_points(self.meshes, vh_marks.PROTECT) if o["protect"] \
            else np.zeros(len(points), bool)
        self.painted = None
        self.held_protect = np.zeros(cubes.n, bool)
        taper_points = None
        if self.protected.any():
            self.painted = read_groups(self.meshes, self.names)
            total = self.painted.sum(1)
            use = self.protected & (total > 1e-4)               # marked but never painted: nothing to hold
            if (self.protected & ~use).any():
                self.warnings.append("%d protected points have no weights: solved like the rest" % (self.protected & ~use).sum())
            self.protected = use                                # ... so they must also be written
            if use.any():
                norm = self.painted / np.maximum(total, 1e-20)[:, None]
                samples, values = vh_marks.surface_samples(points, np.concatenate([norm, normals], 1), tris, use, h)
                values, down = values[:, :-3], values[:, -3:]
                if o["protect_depth"] > 0:
                    down /= np.maximum(np.linalg.norm(down, axis=1, keepdims=True), 1e-20)
                    skin = BVHTree.FromPolygons(points.tolist(), tris.tolist())
                    samples, values = vh_marks.inward(samples, down, skin, values, h, o["protect_depth"])
                nodes, held = vh_marks.hold_values(grid, cubes, vh_transfer.Stencil, samples, values)
                self.known[nodes] = held
                self.fixed[nodes] = True
                self.held_protect[nodes] = True
                taper_points = samples
        seeds = np.unique(np.concatenate([t[0] for t in self.ties] + [np.flatnonzero(self.fixed)]))
        self.heated = cubes.heated(seeds)
        lap("sources")

        self.stencil = self.make_stencil(marked)
        self.w0 = self.solve_natural()
        lap("natural")

        self.joints = vh_ring.find_joints(self.bones, self.segments, lambda v: am[:3, :3] @ np.array(v) + am[:3, 3] - centre)
        for joint in self.joints:
            joint["body"] = max(vh_ring.body_radius(tree, joint), 0.5 * h)
        self.radii = self.first_radii()
        self.owner = vh_ring.zones(self.centres, self.joints, self.w0)
        self.taper = self.protect_taper(taper_points)
        lap("joints")

        self.field = self.w0.copy()
        self.released = []
        if o["ring"] and self.joints:
            self.resolve()
        lap("ring")

    # ---- set-up pieces ----

    def make_stencil(self, marked):
        anchor = self.points
        if marked.any():
            # A point on a wall has to read its own side: look from half a cube inside its own skin.
            anchor = self.points.copy()
            anchor[marked] -= self.normals[marked] * 0.6 * self.h
        return vh_transfer.Stencil(self.grid, self.cubes, self.heated, anchor, self.normals)

    def solve_natural(self):
        unknown = self.heated & ~self.fixed
        K, S = vh_ring.core_terms(self.centres, self.h, [], self.ties, [])
        field = self.known.copy()
        vh_ring.solve_columns(self.cubes, unknown, field, K, S, np.arange(len(self.bones)), None,
                              self.o["tol"], self.o["batch"], self.o["maxit"])
        return field

    def first_radii(self):
        o, out = self.o, []
        deforms_by_envelope = any(m.type == "ARMATURE" and m.use_bone_envelopes
                                  for ob in self.meshes for m in ob.modifiers)
        self.radius_disagreements, self.rings_kept = [], 0
        for joint in self.joints:
            bone = self.bones[joint["child"]]
            parent = self.bones[joint["parent"]]
            joined = joint["connected"] and bone.parent == parent
            if o["radii"] == "auto":
                own = bone.head_radius * self.scale
                dragged = not (looks_default(bone, parent, joined) or abs(own / joint["body"] - 1) < 0.01)
                r = own if dragged else joint["body"]
                self.rings_kept += dragged
                if not dragged and o["write_radii"] and not deforms_by_envelope:
                    self.write_radius(joint, r)
            elif o["radii"] == "measure":
                r = joint["body"]
                if o["write_radii"] and not deforms_by_envelope:
                    self.write_radius(joint, r)
            else:
                r = bone.head_radius * self.scale
                if joined and abs(parent.tail_radius - bone.head_radius) > 1e-5:
                    self.radius_disagreements.append(bone.name)       # the child's head radius counts
            out.append(r * o["ring_scale"])
        return out

    def write_radius(self, joint, r):
        """The ring is the child's head radius; a connected parent's tail is the same ring."""
        bone = self.bones[joint["child"]]
        bone.head_radius = r / self.scale
        if joint["connected"] and bone.parent == self.bones[joint["parent"]]:
            bone.parent.tail_radius = r / self.scale

    def protect_taper(self, samples):
        """0 next to protected samples, 1 from two body radii away (straight distance)."""
        if samples is None:
            return None
        from mathutils import kdtree
        tree = kdtree.KDTree(len(samples))
        for i, p in enumerate(samples):
            tree.insert(p, i)
        tree.balance()
        out = np.ones(self.cubes.n, np.float32)
        for j, joint in enumerate(self.joints):
            sel = np.flatnonzero(self.owner == j)
            d = np.array([tree.find(p)[2] for p in self.centres[sel]])
            out[sel] = np.clip((d - self.h) / (2 * joint["body"]), 0, 1)
        return out

    # ---- solving ----

    def terms(self):
        release = vh_ring.releases(self.joints, self.radii)
        K, S = vh_ring.core_terms(self.centres, self.h, self.joints, self.ties, release)
        vh_ring.add_rings(self.centres, self.h, self.w0, self.joints, self.owner, self.radii, K, S, self.taper)
        return K, S, release

    def resolve(self, cols=None, box=None, warm=True, field=None):
        """Solve the ring balance. cols: bones to solve (None = all); box: cube mask to limit it to."""
        K, S, release = self.terms()
        start = self.field
        out = self.field.copy() if field is None else field
        out[self.fixed] = self.known[self.fixed]
        unknown = self.heated & ~self.fixed
        if box is not None:
            unknown &= box
        if not warm:
            out[self.heated & ~self.fixed] = 0
            start = None
        if cols is None:
            cols = np.arange(len(self.bones))
        iters = vh_ring.solve_columns(self.cubes, unknown, out, K, S, cols, start, self.o["tol"], self.o["batch"],
                                      self.o["maxit"])
        self.field, self.released = out, release
        return {"iterations": iters, "unknowns": int(unknown.sum()), "columns": len(cols)}

    def drag(self, bone_name, radius, local=True, write=True):
        """The gesture: one ring radius changes. Returns times in seconds and what was solved."""
        t0 = time.perf_counter()
        j = next(i for i, joint in enumerate(self.joints) if joint["name"] == bone_name)
        joint = self.joints[j]
        widest = max(self.radii[j], radius)              # narrowing a wide ring must reach as far as the wide one did
        self.radii[j] = radius
        if write:
            self.write_radius(joint, radius)
        cols = box = None
        if local:
            wide = max(0.0, vh_ring.TODAY_WIDTH * widest - vh_ring.NATURAL_WIDTH * joint["body"])      # wider bends
            reach = vh_ring.ZONE * joint["body"] * 1.25 + wide
            box = np.linalg.norm(self.centres - joint["centre"], axis=1) < reach
            cols = np.flatnonzero(self.field[box].max(0) > 0.02)
            cols = np.union1d(cols, [joint["parent"], joint["child"]])
        info = self.resolve(cols, box)
        if local:                                        # solved a few bones only: keep the sum at 1
            rest = np.setdiff1d(np.arange(len(self.bones)), cols)
            have = self.field[np.ix_(box, cols)]
            room = np.maximum(1 - self.field[np.ix_(box, rest)].sum(1), 0)
            have *= (room / np.maximum(have.sum(1), 1e-20))[:, None]
            have = np.where(self.fixed[box][:, None], self.field[np.ix_(box, cols)], have)
            self.field[np.ix_(box, cols)] = have
        t1 = time.perf_counter()
        if local:
            points = np.flatnonzero(np.append(box, False)[self.stencil.node].any(1))
        else:
            points = np.arange(len(self.points))
        w = self.weights(points=points)
        t2 = time.perf_counter()
        if write:
            self.write(w, points)
        info.update(solve_s=t1 - t0, read_s=t2 - t1, write_s=time.perf_counter() - t2,
                    total_s=time.perf_counter() - t0, points=len(points))
        return info

    # ---- out ----

    def weights(self, field=None, points=None):
        field = self.field if field is None else field
        node, tw = self.stencil.node, self.stencil.tw
        if points is not None:
            node, tw = node[points], tw[points]
        padded = np.concatenate([field, np.zeros((1, field.shape[1]), field.dtype)])
        raw = np.zeros((len(node), field.shape[1]), np.float32)
        for c in range(8):
            raw += tw[:, c:c + 1] * np.take(padded, node[:, c], axis=0)
        w = vh_transfer.clean(raw, self.o["sharpness"], self.o["limit"], self.o["drop"])
        if self.painted is not None:                    # protected points are what the artist painted
            sel = np.arange(len(self.points)) if points is None else points
            keep = self.protected[sel] & (self.painted[sel].sum(1) > 1e-4)
            w[keep] = self.painted[sel][keep]
        return w

    def write(self, w, points=None):
        """Replace the deform weights of the given points. Protected points are never touched."""
        points = np.arange(len(self.points)) if points is None else points
        base = 0
        for ob, n in zip(self.meshes, self.counts):
            mine = np.flatnonzero((points >= base) & (points < base + n))
            local = points[mine] - base
            free = ~self.protected[points[mine]] if self.painted is not None else np.ones(len(mine), bool)
            for i, name in enumerate(self.names):
                group = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
                value = w[mine, i]
                gone = local[free & (value <= 0)]
                if len(gone):
                    group.remove(gone.tolist())
                for k in np.flatnonzero(free & (value > 0)):
                    group.add((int(local[k]),), float(value[k]), "REPLACE")
            mod = next((m for m in ob.modifiers if m.type == "ARMATURE" and m.object == self.arm), None)
            if mod is None:
                mod = ob.modifiers.new("Armature", "ARMATURE")
                mod.object = self.arm
                mod.use_vertex_groups, mod.use_bone_envelopes = True, False
            ob.data.update()
            base += n


def compute_weights(mesh_obj, arm_obj, options=None):
    start = time.perf_counter()
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    o = dict(options or {})
    cloth = [m for m in meshes if m.name in set(o.get("clothes", ()))]
    skin = [m for m in meshes if m not in cloth]
    s = Session(skin, arm_obj, o)
    w = s.weights()
    s.write(w)
    if cloth:
        import vh_clothes
        vh_clothes.copy_from_skin(cloth, skin, arm_obj, s.names, w, read_groups)
    lost = int((w.sum(1) < 1e-4).sum())             # Blender divides by the sum, so a small sum still deforms
    return {"ok": lost == 0, "seconds": time.perf_counter() - start,
            "message": "%d points, %d bones, %d cubes, %d joint rings" % (len(s.points), len(s.bones), s.cubes.n,
                                                                          len(s.joints)),
            "cube_size": s.h, "cubes": int(s.cubes.n), "joints": len(s.joints), "cut_links": s.cut_links,
            "protected_points": int(s.protected.sum()), "wide_rings": int(len(s.released)),
            "points_without_weight": lost, "points_from_nearest_cube": int(s.stencil.lost),
            "stage_seconds": {k: round(v, 3) for k, v in s.times.items()},
            "radius_disagreements": s.radius_disagreements, "rings_kept": s.rings_kept, "warnings": s.warnings}
