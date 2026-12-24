# What it is: "Volume Weights", the artist's controls on top of the walls core (issue #7356): joint ring, cut,
#   protect, and the Session that keeps one solve alive while a ring is dragged.
# Must never: derive weights, falloffs or wall positions from distances through the cubes, change geometry,
#   transforms or selection, switch envelope deformation on, or save files.
"""Merged from the reviewed ring prototype; the cubes, walls, cores, solver and read-back are the core's own.

The natural field is solved by the very calls the core makes, so a control that is not used changes nothing.
"""
import time

import bpy
import numpy as np
from mathutils import kdtree
from mathutils.bvhtree import BVHTree

import vh_core
import vh_cubes
import vh_graph
import vh_marks
import vh_ring
import vh_solve
import vh_transfer
import volume_heat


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


# 7356-review: what a ring drag leaves on the bone: the ring as a factor on the measured size. A custom property is
# plain data: it stays in the file and plain Blender keeps it. The envelope radius alone cannot tell a dragged ring
# from a radius that a rig builder, a rescale or an Edit Mode move wrote.
MARK = "volume_ring"


def marked_factor(bone):
    """The factor a drag stored on this bone, or None. Nonsense in the property counts as no mark."""
    value = bone.get(MARK)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if np.isfinite(value) and value > 0 else None


def looks_default(bone, parent, joined):
    """The radii Blender gives by itself: 0.10 (new bone, import), 0.1 or 0.25 x length (add, extrude), or, on a
    connected bone, the default tail radius of the parent (0.05, or 0.05 / 0.1 x its length)."""
    def close(a, b):
        return abs(a - b) < 1e-4 * max(b, 1e-9)
    r = bone.head_radius
    own = close(r, 0.1) or close(r, 0.1 * bone.length) or close(r, 0.25 * bone.length)
    return own or (joined and any(close(r, x) for x in (0.05, 0.05 * parent.length, 0.1 * parent.length)))


class Rings:
    """The joint rings of one character: where they are, how big the body is there, and what the bones say."""

    def __init__(self, meshes, arm, o):
        self.o = o
        self.bones = [b for b in arm.data.bones if b.use_deform]
        am = np.array(arm.matrix_world, np.float64)
        self.scale = float(abs(np.linalg.det(am[:3, :3])) ** (1 / 3))
        points, normals, tris, counts = volume_heat.collect(meshes)
        centre = (points.min(0) + points.max(0)) / 2
        points = points - centre
        segments = [tuple(am[:3, :3] @ np.array(v) + am[:3, 3] - centre for v in (b.head_local, b.tail_local))
                    for b in self.bones]
        h, _ = volume_heat.choose_cube_size(points, normals, tris, counts, points.min(0), points.max(0), o)
        tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
        self.joints = vh_ring.find_joints(self.bones, segments, lambda v: am[:3, :3] @ np.array(v) + am[:3, 3] - centre)
        for joint in self.joints:
            joint["body"] = max(vh_ring.body_radius(tree, joint), 0.5 * h)
        self.shared_values()
        self.envelope_modifier = any(m.type == "ARMATURE" and m.use_bone_envelopes
                                     for ob in meshes for m in ob.modifiers)
        self.read()

    def joined(self, joint):
        return joint["connected"] and self.bones[joint["child"]].parent == self.bones[joint["parent"]]

    def shared_values(self):
        """Connected children of one tip share the parent's tail radius: Edit Mode makes their head radii equal.
        So they are all given ONE written value, or the next run would take that equalising for a drag."""
        groups = {}
        for joint in self.joints:
            joint["written"] = joint["body"]
            if self.joined(joint):
                groups.setdefault(joint["parent"], []).append(joint)
        for group in groups.values():
            value = float(np.median([j["body"] for j in group]))
            for joint in group:
                joint["written"] = value

    def read(self):
        """factor per joint: 1 = untouched, else the bone's radius as a share of the measured one."""
        o = self.o
        self.factors, self.kept, self.disagreements = [], [], []
        for joint in self.joints:
            bone, parent = self.bones[joint["child"]], self.bones[joint["parent"]]
            own = bone.head_radius * self.scale
            factor = 1.0
            if o["radii"] == "marked":                           # 7356-review: only what the ring drag stored
                factor = marked_factor(bone) or 1.0
                if abs(factor - 1) >= 0.01:
                    self.kept.append(bone.name)
                else:
                    factor = 1.0
            elif o["radii"] == "auto":
                measured = any(abs(own / joint[k] - 1) < 0.01 for k in ("written", "body"))
                if not (measured or looks_default(bone, parent, self.joined(joint))):
                    factor = own / joint["written"]
                    self.kept.append(bone.name)
            elif o["radii"] == "keep":
                factor = own / joint["written"]
                factor = 1.0 if abs(factor - 1) < 0.01 else factor
                if self.joined(joint) and abs(parent.tail_radius - bone.head_radius) > 1e-5:
                    self.disagreements.append(bone.name)         # the child's head radius counts
            self.factors.append(float(factor * o["ring_scale"]))

    def write_measured(self):
        """Show the rings: untouched ones get the measured size. A dragged sibling keeps the shared tail radius."""
        o = self.o
        if o["radii"] == "keep" or not o["write_radii"] or self.envelope_modifier:
            return
        if o["radii"] == "measure":                              # 7356-review: starting again forgets the drags
            for joint in self.joints:
                bone = self.bones[joint["child"]]
                if MARK in bone:
                    del bone[MARK]
        kept = set() if o["radii"] == "measure" else set(self.kept)
        hands_off = {j["parent"] for j in self.joints if j["name"] in kept and self.joined(j)}
        for joint in self.joints:
            if joint["name"] in kept:
                continue
            self.write(joint, joint["written"], tail=joint["parent"] not in hands_off)
        if o["radii"] == "marked":                               # show a dragged ring at its size on today's body
            for joint, factor in zip(self.joints, self.factors):
                if joint["name"] in kept:
                    self.write(joint, factor / o["ring_scale"] * joint["written"])

    def write(self, joint, radius, tail=True):
        """The ring is the child's head radius; a connected parent's tail is the same ring."""
        bone = self.bones[joint["child"]]
        bone.head_radius = radius / self.scale
        if tail and self.joined(joint):
            bone.parent.tail_radius = radius / self.scale

    def mark(self, joint, factor):
        """7356-review: remember the drag on the bone; a ring put back to its measured size loses its mark."""
        bone = self.bones[joint["child"]]
        if abs(factor - 1) >= 0.01:
            bone[MARK] = float(factor)
        elif MARK in bone:
            del bone[MARK]

    def changed(self):
        return any(abs(f - 1) > 1e-6 for f in self.factors)


class Session:
    """Everything that does not change while a ring is dragged, and the current field."""

    def __init__(self, mesh_obj, arm_obj, options, rings=None):
        self.o = o = options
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
        self.rings = rings
        if rings is None and o["ring"]:
            self.rings = Rings(self.meshes, arm_obj, o)
            self.rings.write_measured()
        self.bones = [b for b in arm_obj.data.bones if b.use_deform]
        self.names = [b.name for b in self.bones]
        nb = len(self.bones)
        am = np.array(arm_obj.matrix_world, np.float64)
        segments = [tuple(am[:3, :3] @ np.array(v) + am[:3, 3] for v in (b.head_local, b.tail_local))
                    for b in self.bones]
        points, normals, tris, counts = volume_heat.collect(self.meshes)
        if o["orient"]:
            tris, normals, _ = volume_heat.vh_walls.orient_pieces(tris, points, normals)
        centre = (points.min(0) + points.max(0)) / 2
        points = points - centre
        segments = [(a - centre, b - centre) for a, b in segments]
        self.points, self.normals, self.tris, self.counts = points, normals, tris, counts
        lo, hi = points.min(0), points.max(0)

        h, _ = volume_heat.choose_cube_size(points, normals, tris, counts, lo, hi, o)
        while True:                                    # as the core: stay inside the memory budget
            grid = vh_cubes.Grid(lo, hi, h)
            grid.origin = grid.origin - np.array(o["grid_offset"]) * h
            if grid.size <= 60_000_000:
                solid, _, fill = vh_cubes.fill(grid, points[tris], o["votes"], o["solid_rule"])
                if fill["cubes_solid"] <= o["max_cubes"]:
                    break
            h *= 1.2
        self.grid, self.h = grid, h
        lap("fill")

        self.cubes = cubes = vh_graph.Cubes(solid)
        self.centres = grid.centre(cubes.ijk)
        self.wall_info = volume_heat.add_walls(o, grid, cubes, points, tris, segments, arm_obj, self.names, h)
        lap("walls")

        self.cut_count = 0
        marked = vh_marks.marked_points(self.meshes, vh_marks.CUT) if o["cut"] else np.zeros(len(points), bool)
        if marked.any() or o["cut_seams"]:
            self.cut(marked, lo, hi)
        lap("cut")

        sources, _ = vh_graph.bone_sources(grid, cubes, segments)
        tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
        radii = vh_core.local_radius(tree, segments)
        ties = vh_core.ties(grid, cubes, segments, radii, o["core"], o["tie"])
        # A bone outside the body has no core: its clamped cube is tied instead.
        self.ties = [t_ if len(t_[0]) else (hit, np.ones(len(hit), np.float32)) for t_, hit in zip(ties, sources)]
        self.known = np.zeros((cubes.n, nb), np.float32)        # held (protected) values only
        self.fixed = np.zeros(cubes.n, bool)

        self.protected = vh_marks.marked_points(self.meshes, vh_marks.PROTECT) if o["protect"] \
            else np.zeros(len(points), bool)
        self.painted = None
        samples = self.hold_protected() if self.protected.any() else None
        seeds = np.unique(np.concatenate([t_[0] for t_ in self.ties] + [np.flatnonzero(self.fixed)]))
        self.heated = cubes.heated(seeds)
        lap("sources")

        self.stencil = self.make_stencil(marked)
        self.w0 = self.solve_natural()
        lap("natural")
        self.islands = None                            # 7356-review: made when the first ring is widened

        self.joints = self.rings.joints if self.rings else []
        self.radii = [f * j["body"] for f, j in zip(self.rings.factors, self.joints)] if self.rings else []
        self.owner = vh_ring.zones(self.centres, self.joints, self.w0)
        self.taper = self.protect_taper(samples)
        lap("joints")

        self.field = self.w0.copy()
        self.released = []
        if self.rings and self.rings.changed():       # untouched rings: the natural field is the answer
            self.resolve()
        lap("ring")

    # ---- set-up pieces ----

    def cut(self, marked, lo, hi):
        o, h, points = self.o, self.h, self.points
        face_tris, edges = vh_marks.cut_walls(self.meshes, self.counts, marked, o["cut_seams"])
        skin = BVHTree.FromPolygons(points.tolist(), self.tris.tolist())
        turned = vh_marks.outward(points, self.normals, skin, np.union1d(np.unique(edges), np.flatnonzero(marked)), h)
        walls = vh_marks.ribbons(points, turned, self.tris, edges, h, o["cut_depth"])
        lone = vh_marks.faces_without_partner(points, turned, face_tris, skin, h)
        if lone:
            self.warnings.append("%d marked faces have no other skin near them: a painted band does not cut, "
                                 "mark a single line of edges" % lone)
        if len(face_tris):
            walls = np.concatenate([walls, points[face_tris]])
        self.cut_count = vh_marks.cut_links(self.grid, self.cubes, walls)
        if marked.any() and not self.cut_count:
            self.warnings.append("the marked cut lines cut nothing")

    def hold_protected(self):
        """Cube values that read back as the painted weights under the protected area. Returns the samples."""
        o, h, points, tris = self.o, self.h, self.points, self.tris
        self.painted = read_groups(self.meshes, self.names)
        total = self.painted.sum(1)
        use = self.protected & (total > 1e-4)               # marked but never painted: nothing to hold
        if (self.protected & ~use).any():
            self.warnings.append("%d protected points have no weights: solved like the rest"
                                 % (self.protected & ~use).sum())
        self.protected = use                                # ... so they must also be written
        if not use.any():
            return None
        norm = self.painted / np.maximum(total, 1e-20)[:, None]
        samples, values = vh_marks.surface_samples(points, np.concatenate([norm, self.normals], 1), tris, use, h)
        values, down = values[:, :-3], values[:, -3:]
        if o["protect_depth"] > 0:
            down /= np.maximum(np.linalg.norm(down, axis=1, keepdims=True), 1e-20)
            skin = BVHTree.FromPolygons(points.tolist(), tris.tolist())
            samples, values = vh_marks.inward(samples, down, skin, values, h, o["protect_depth"])
        nodes, held = vh_marks.hold_values(self.grid, self.cubes, vh_transfer.Stencil, samples, values)
        self.known[nodes] = held
        self.fixed[nodes] = True
        return samples

    def make_stencil(self, marked):
        anchor = self.points
        if marked.any():
            # A point on a wall has to read its own side: look from half a cube inside its own skin.
            anchor = self.points.copy()
            anchor[marked] -= self.normals[marked] * 0.6 * self.h
        return vh_transfer.Stencil(self.grid, self.cubes, self.heated, anchor, self.normals)

    def solve_natural(self):
        """The core's own balance and solver, with the protected cubes as fixed values."""
        o = self.o
        fixed = np.flatnonzero(self.fixed)
        val = self.known[fixed]
        nodes, top, rhs = vh_solve.system(self.cubes, fixed, val, self.heated, self.ties)
        levels = vh_solve.hierarchy(top) if o["precond"] == "multigrid" else [top]
        field = self.known.copy()

        def consume(sel, x):
            field[np.ix_(nodes, np.arange(sel.start, sel.stop))] = x
        _, resid = vh_solve.solve(levels, rhs, len(self.bones), consume, o["tol"], o["maxit"], o["precond"],
                                  o["batch"], o["threads"])
        self.residual = float(resid.max())
        return field

    def protect_taper(self, samples):
        """0 next to protected samples, 1 from two body radii away (straight distance)."""
        if samples is None:
            return None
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

    def label_islands(self):
        """7356-review: a number per cube, the same for cubes with a link path between them (yes/no only)."""
        label = np.full(self.cubes.n, -1, np.int64)
        lone = np.flatnonzero(self.heated & (self.cubes.w.sum(1) <= 0))
        label[lone] = np.arange(len(lone))
        rest, count = np.flatnonzero(self.heated & (label < 0)), len(lone)
        while len(rest):
            label[self.cubes.heated(rest[:1])] = count
            rest, count = rest[label[rest] < 0], count + 1
        return label

    def fed(self, K):
        """7356-review: cubes that some core or held cube still feeds. Walls cut single cubes off the body; when a wide
        ring lets go of the core inside such a cube nothing holds it, its balance is 0 = 0 and the solver, which works
        on all cubes at once, stopped for every bone without a word. Such cubes keep their natural value."""
        if self.islands is None:
            self.islands = self.label_islands()
        held = self.heated & ((K > 0) | self.fixed)
        alive = np.zeros(self.islands.max() + 2, bool)        # the last entry: cubes that are not heated (label -1)
        alive[self.islands[held]] = True
        return alive[self.islands]

    def resolve(self, cols=None, box=None, warm=True, field=None):
        """Solve the ring balance. cols: bones to solve (None = all); box: cube mask to limit it to."""
        K, S, release = self.terms()
        start = self.field
        out = self.field.copy() if field is None else field
        out[self.fixed] = self.known[self.fixed]
        unknown = self.heated & ~self.fixed
        if release:
            unknown &= self.fed(K)
        if box is not None:
            unknown &= box
        if not warm:
            out[unknown] = 0
            start = None
        if cols is None:
            cols = np.arange(len(self.bones))
        iters, residual = vh_ring.solve_columns(self.cubes, unknown, out, K, S, cols, start, self.o["tol"], self.o["batch"],
                                      self.o["maxit"])
        if not residual < self.o["tol"]:              # 7356-review: also true for "not a number"
            self.warnings.append("the ring balance was not solved: the rings may not show in the weights")
            self.residual = float("inf")
        self.field, self.released = out, release
        return {"iterations": iters, "unknowns": int(unknown.sum()), "columns": len(cols)}

    def drag(self, bone_name, radius, local=True, write=True):
        """The gesture: one ring changes. `radius` in world units, the measured size being joint["body"].
        Returns times in seconds and what was solved."""
        t0 = time.perf_counter()
        j = next(i for i, joint in enumerate(self.joints) if joint["name"] == bone_name)
        joint = self.joints[j]
        widest = max(self.radii[j], radius)              # narrowing a wide ring must reach as far as the wide one did
        self.radii[j] = radius
        if write:                                        # stored as a factor on the written value, see Rings.read
            factor = radius / joint["body"] / self.o["ring_scale"]    # 7356-review: read() applies ring_scale again
            self.rings.write(joint, factor * joint["written"])
            self.rings.mark(joint, factor)
        cols = box = None
        if local:
            wide = vh_ring.NATURAL_WIDTH * max(0.0, widest - joint["body"])                     # wider bends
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
