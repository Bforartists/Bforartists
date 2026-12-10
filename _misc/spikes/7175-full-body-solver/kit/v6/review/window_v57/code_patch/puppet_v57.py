"""V57 NEW FILE (window edition v5.7). Everything new in v5.7 that is not a hook inside puppet_window.py.
Feature A (mesh sections): SkinMap (weights per puppet joint, BVH of the evaluated mesh, pick, per joint section arrays), SectionDraw (GPU batches, one per joint and kind),
  SurfaceGrab + surface_drag_target() (THE one function that turns "the animator holds a point of the skin and moves the mouse" into a solver target: kit v6's grab point API replaces it).
Feature B (pins over time): Tracks (frame ranges per joint, stored with the pins, mirrored into keyed custom properties `puppet_pin_<joint>` on the armature object),
  bake_pins() (solve the puppet at every frame of the ranges and write GENERATED keys), remove_baked().
No file of the kit (puppet.py, solver/) is touched: only the public API of puppet.Rig / DragSession is used.
"""
import math, json, time
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PROP_PREFIX = "puppet_pin_"          # V57 (B1): custom property on the armature object, one per joint with ranges (0 / 1, constant interpolation)
IK_KEY = "_puppet_ik_v57"; HOLD_KEY = "_puppet_hold_v57"; HOLD_CON = "Puppet Hold"; HOLD_ROT = "Puppet Hold Rot"; HOLD_COLL = "Puppet Holders"   # V57 (B3): records of the rig IK keys and of the added holders
BAKE_KEY = "_puppet_bake_v57"        # V57 (B2): ID property on the armature object: what the last bake wrote / replaced, so that "Remove baked keys" can undo exactly that
SEC_THR = 0.02                       # V57 (A1): vertices with a weight below this are not part of a section
HOVER_TINT = (1.0, 0.82, 0.12); PIN_TINT = (0.93, 0.18, 0.12); LOCK_TINT = (0.16, 0.38, 0.95); DRAG_TINT = (1.0, 0.55, 0.0)  # V57 (A1): yellow = hover, orange = being dragged, red = pin, blue = lock (the colours of the dots and bone tints)
TWIST_RHO_MIN = 0.04; TRACK_RHO_MIN = 0.10   # V57 (A2): smallest radius (fraction of the character height) used to turn mouse travel into an angle
MAX_ANGLE = math.radians(150.0)


# ======================================================================================================================================================
# Feature A: mesh sections
# ======================================================================================================================================================
class SkinMap:
    """V57 (A1): the character's meshes as the depsgraph evaluates them (deformed by the armature), the weight of every vertex per PUPPET joint (deform bone -> joint through the map's
    mesh_follow, so twist halves are folded into their joint), a BVH for the mouse ray. The positions / BVH are rebuilt only when `invalidate()` was called (the window's depsgraph handler does it
    when the pose changed) and somebody asks for them again; the weights only when the mesh topology changes."""
    def __init__(self, R):
        self.R = R; self.items = []; self.valid = False; self.stamp = 0; self.t_refresh_ms = 0.0; self.t_section_ms = 0.0; self._sec = {}
        for mn in R.map["meshes"]: self.items.append(dict(name=mn, topo=None, Wj=None, tri=None, tri_poly=None))

    def invalidate(self): self.valid = False

    def _weights(self, ob, me, S, b2j):  # V57: from the evaluated mesh itself (identical to the original when only the armature modifier is on; a subdivided mesh carries interpolated weights)
        n = len(me.vertices); Wj = np.zeros((n, S.N), np.float32); gname = {g.index: g.name for g in ob.vertex_groups}
        for v in me.vertices:
            for g in v.groups:
                j = b2j.get(gname.get(g.group))
                if j is not None: Wj[v.index, j] += g.weight
        return Wj

    def refresh(self, force=False):
        """positions, normals (world), BVH of every mesh; returns True when it rebuilt"""
        if self.valid and not force: return False
        t0 = time.perf_counter(); R = self.R; S = R.S; dg = bpy.context.evaluated_depsgraph_get(); b2j = {b: S.idx[j] for b, j in R.map["mesh_follow"].items()}
        for it in self.items:
            ob = bpy.data.objects.get(it["name"]); it["skip"] = ob is None or not ob.visible_get()  # RV57 (finding A3): a hidden mesh (eye: picked and tinted although nobody sees it; monitor icon: ValueError at every pick and draw, a red error line for good) or a missing one is left out
            if it["skip"]: continue
            ev = ob.evaluated_get(dg); me = ev.data; n = len(me.vertices); npoly = len(me.polygons)
            if it["topo"] != (n, npoly):
                it["Wj"] = self._weights(ob, me, S, b2j); it["topo"] = (n, npoly)
                me.calc_loop_triangles(); nt = len(me.loop_triangles); tri = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", tri); it["tri"] = tri.reshape(-1, 3)
                tp = np.empty(nt, np.int32); me.loop_triangles.foreach_get("polygon_index", tp); it["tri_poly"] = tp
            co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
            nr = np.empty(n * 3, np.float32); me.vertex_normals.foreach_get("vector", nr)
            Mo = np.array(ob.matrix_world); Rm = Mo[:3, :3]
            it["world"] = (co.reshape(-1, 3).astype(float) @ Rm.T + Mo[:3, 3]); nw = nr.reshape(-1, 3).astype(float) @ Rm.T
            it["nrm"] = nw / np.maximum(np.linalg.norm(nw, axis=1, keepdims=True), 1e-12); it["Mo"] = Mo; it["Mi"] = np.linalg.inv(Mo)
            it["bvh"] = BVHTree.FromObject(ob, dg); it["me_polys"] = None
        self.valid = True; self.stamp += 1; self._sec = {}; self.t_refresh_ms = (time.perf_counter() - t0) * 1e3
        return True

    def pick(self, origin, direction):
        """ray (scene units, world) against the evaluated meshes. Returns None or dict(joint=index of the joint with the largest weight at the hit, w=(N,) weights there, hit=world point, normal, mesh, poly, dist).
        The weight at the hit is the inverse-distance mean of the weights of the hit polygon's vertices (the largest weight of the face, as asked)"""
        self.refresh(); best = None
        for k, it in enumerate(self.items):
            if it.get("skip", True): continue  # RV57 (finding A3)
            o = it["Mi"] @ np.append(np.asarray(origin, float), 1.0); d = it["Mi"][:3, :3] @ np.asarray(direction, float); nd = np.linalg.norm(d)
            r = it["bvh"].ray_cast(Vector(o[:3]), Vector(d / nd))
            if r[0] is None: continue
            hit_w = it["Mo"] @ np.append(np.array(r[0]), 1.0); dist = float(np.linalg.norm(hit_w[:3] - np.asarray(origin, float)))
            if best is None or dist < best["dist"]: best = dict(mesh=k, poly=int(r[2]), hit=hit_w[:3].copy(), dist=dist, local=np.array(r[0]))
        if best is None: return None
        it = self.items[best["mesh"]]; ob = bpy.data.objects[it["name"]]; me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        vs = list(me.polygons[best["poly"]].vertices); X = it["world"][vs]; dd = np.linalg.norm(X - best["hit"], axis=1); wv = 1.0 / np.maximum(dd, 1e-6); wv /= wv.sum()
        w = (it["Wj"][vs] * wv[:, None]).sum(0); best["w"] = w; best["normal"] = it["nrm"][vs].mean(0)
        best["joint"] = int(np.argmax(w)) if float(w.max()) > 0.05 else None
        return best

    def section(self, j, offset):
        """triangle soup of the section of joint j: (pos (M,3) float32 pushed `offset` along the normal, weight (M,) float32 of joint j at each corner). Cached until the next refresh"""
        self.refresh(); key = (j, round(float(offset), 6))
        if key in self._sec: return self._sec[key]
        t0 = time.perf_counter(); P = []; W = []
        for it in self.items:
            if it.get("skip", True): continue  # RV57 (finding A3)
            w = it["Wj"][:, j]; tri = it["tri"]; keep = w[tri].max(1) > SEC_THR; idx = tri[keep].ravel()
            P.append((it["world"][idx] + it["nrm"][idx] * offset).astype(np.float32)); W.append(w[idx].astype(np.float32))
        out = (np.concatenate(P) if P else np.zeros((0, 3), np.float32), np.concatenate(W) if W else np.zeros(0, np.float32))
        self._sec[key] = out; self.t_section_ms = (time.perf_counter() - t0) * 1e3; return out

    def data_bytes(self, j, offset):
        p, w = self.section(j, offset); return int(p.nbytes + w.nbytes + w.shape[0] * 4 * 4)   # position + vertex colour (RGBA float) as handed to the GPU


class SectionDraw:
    """V57 (A1): the GPU side. One batch per (joint, kind, strength, mesh stamp); built once, drawn many times. Needs a GL context (never created headless: the tests use stand-ins)"""
    def __init__(self): self.cache = {}; self.shader = None; self.n_built = 0; self.n_drawn = 0

    def draw(self, skin, entries, strength, offset, gpu, batch_for_shader):
        """entries: [(joint index, tint rgb, base alpha)]. Called from a POST_VIEW draw handler"""
        if self.shader is None: self.shader = gpu.shader.from_builtin('SMOOTH_COLOR')
        skin.refresh(); live = set()
        gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(False)
        try:
            for j, rgb, a0 in entries:
                key = (j, tuple(round(c, 3) for c in rgb), round(float(a0) * strength, 3), skin.stamp, round(float(offset), 6)); live.add(key)
                b = self.cache.get(key)
                if b is None:
                    pos, w = skin.section(j, offset)
                    if len(w) == 0: self.cache[key] = False; continue
                    col = np.empty((len(w), 4), np.float32); col[:, 0], col[:, 1], col[:, 2] = rgb; col[:, 3] = np.minimum(1.0, w) * min(1.0, float(a0) * strength)   # per-vertex colour = tint x weight: fades at the borders
                    b = batch_for_shader(self.shader, 'TRIS', {"pos": pos, "color": col}); self.cache[key] = b; self.n_built += 1
                if b is False: continue
                b.draw(self.shader); self.n_drawn += 1
        finally:
            gpu.state.depth_mask_set(True); gpu.state.blend_set('NONE'); gpu.state.depth_test_set('LESS_EQUAL')
        for k in [k for k in self.cache if k not in live]: del self.cache[k]       # old stamps and kinds are dropped


def section_offset(R): return max(0.0015, 0.0011 * R.height_world)  # V57 (A1): "small depth offset": the section is pushed 1.5 mm (2 mm for a 1.75 m character) along the skin normal so that it never z-fights with the mesh


def section_entries(core, hover_joint, dragging=None, strength=0.6):
    """V57 (A1): what the overlay draws: hovered section (yellow), dragged section (orange), faint tint of every section that is held (red pin, blue lock). [(joint index, rgb, base alpha)]"""
    S = core.R.S; out = []
    for jn, st in core.pins.items():
        j = S.idx.get(jn)
        if j is None: continue
        if st["stop"] or st["lrot"]: out.append((j, LOCK_TINT, 0.30))
        if st["loc"] is not None or st["rot"] is not None: out.append((j, PIN_TINT, 0.30))
    if hover_joint is not None and hover_joint != dragging: out.append((hover_joint, HOVER_TINT, 0.75))
    if dragging is not None: out.append((dragging, DRAG_TINT, 0.85))
    return out


# ======================================================================================================================================================
# A2: dragging by the skin
# ======================================================================================================================================================
def _rot_axis_angle(axis, ang):
    a = np.asarray(axis, float); n = np.linalg.norm(a)
    if n < 1e-12 or abs(ang) < 1e-12: return np.eye(3)
    a = a / n; K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * (K @ K)


def _rot_between(a, b):
    """minimal rotation that takes direction a onto direction b"""
    a = np.asarray(a, float) / max(np.linalg.norm(a), 1e-12); b = np.asarray(b, float) / max(np.linalg.norm(b), 1e-12); c = float(np.clip(a @ b, -1, 1)); ax = np.cross(a, b); s = np.linalg.norm(ax)
    if s < 1e-9:
        if c > 0: return np.eye(3)
        p = np.cross(a, [1.0, 0, 0]);  p = p if np.linalg.norm(p) > 1e-6 else np.cross(a, [0, 1.0, 0])
        return _rot_axis_angle(p, math.pi)
    return _rot_axis_angle(ax / s, math.atan2(s, c))


def main_child(S, J):
    """the child joint that carries the bone that starts at J: the child whose direction in the rest pose is nearest to the bone's own axis (Q[:,1]); None for a joint without children"""
    kids = [c for c in range(S.N) if S.parent[c] == J]
    if not kids: return None
    ax = S.Q[J][:, 1]
    return max(kids, key=lambda c: float((S.P0[c] - S.P0[J]) @ ax) / max(np.linalg.norm(S.P0[c] - S.P0[J]), 1e-9))


def lever_child(S, J, toward=None):
    """the child joint the kit is made to drag when the section of J is turned: the child farthest from the bone's axis (a turn about the axis moves it; the main child sits on the axis and does not move
    at all under a twist, so the kit's staged solver, which calls the trunk in only for what the dragged joint cannot reach, would never turn the spine). A single child: that one. toward: tie-break (point)"""
    kids = [c for c in range(S.N) if S.parent[c] == J and not S.is_end[c]] or [c for c in range(S.N) if S.parent[c] == J]
    if not kids: return None
    ax = S.Q[J][:, 1]
    def perp(c): r = S.P0[c] - S.P0[J]; return float(np.linalg.norm(r - (r @ ax) * ax))
    best = max(kids, key=perp); m = main_child(S, J)
    return best if perp(best) > 0.12 * float(np.linalg.norm(S.P0[best] - S.P0[J])) and perp(best) > 0.008 * (S.P0[:, 2].max() - S.P0[:, 2].min() + 1e-9) else (m if m is not None else best)


def _branch_below(S, c):  # RV57 (finding A4): is there a branching joint (two or more children) at c or below it
    todo = [c]
    while todo:
        k = todo.pop(); kids = [x for x in range(S.N) if S.parent[x] == k]
        if len(kids) > 1: return True
        todo += kids
    return False


def plan_surface(S, Pw, J, hit, mode="auto"):
    """V57 (A2): decide at the press how the section of J is dragged. Pw = joint positions in the rig (scene units). Returns dict(kind, dj, main):
    kind "child": the touched point is clearly along the bone, near its child joint: that child joint follows the mouse (the old joint drag);
    kind "rot": the section turns: swing + twist from the touched point. The kit's dragged joint is J itself (held where it is, so the chest frame carries the free arms and the head rigidly) and the section is
    turned by (1) a moving rotation target on J (the kit's PIN rotation, replaced every mouse move) and (2) a moving position pin on the lever child (see lever_child): the lever child's miss makes the kit's
    staged solver call the spine in, which a rotation target alone never does (it only looks at the dragged joint and the pins). kind "joint": J has no child: J itself is pulled."""
    main = main_child(S, J)
    if main is None: return dict(kind="joint", dj=J, main=None)
    a0 = np.asarray(hit, float) - Pw[J]; L = Pw[main] - Pw[J]; ll = float(np.linalg.norm(L)); t = float(a0 @ L) / max(ll * ll, 1e-12); perp = float(np.linalg.norm(a0 - t * L))
    branching = len([c for c in range(S.N) if S.parent[c] == J]) > 1  # RV57 (finding A1): at a branching joint (chest, hips) the skin often lies beyond the short bone (plain chest: t 1.09): 57-80 % of the chest skin became a neck drag (a lean, no twist)
    if mode == "auto" and t > 0.8 and perp < 0.4 * ll and not branching: return dict(kind="child", dj=main, main=main)
    if mode in ("auto", "trackball") and not branching and _branch_below(S, main): return dict(kind="child", dj=main, main=main)  # RV57 (finding A4): a lower spine section (single child, the chest above it) turned by swing / trackball made the kit over-turn the chest (48 deg in one frame while the section turned 7.5): hands thrown 264-654 mm in one frame in 10 of 12 Rigify and 9 of 12 Mixamo drags. Until kit v6 it is the old drag of the joint above; Ctrl (twist) still turns it
    return dict(kind="rot", dj=J, main=main, lever=lever_child(S, J))


class SurfaceGrab:
    """V57 (A2): the point the animator holds. Everything in scene units, in the solver's frame (rig frame + the press offset of the joint). J = the joint whose section it is, dj = the joint the kit drags,
    P0 = the grabbed point at press (lies on the plane the mouse moves in), a0 = P0 - J, W0 / Jpos / Cpos = orientation and positions at press."""
    def __init__(self, R, pose0, J, P0_solver, view_dir, plan):
        S = R.S; self.R = R; self.J = J; self.view = np.asarray(view_dir, float) / np.linalg.norm(view_dir); self.kind = plan["kind"]; self.dj = plan["dj"]
        self.Jpos = R.to_world(pose0.P[J]); self.W0 = pose0.W[J].copy(); self.P0 = np.asarray(P0_solver, float); self.a0 = self.P0 - self.Jpos
        self.axis = self.W0 @ S.Q[J][:, 1]; self.axis = self.axis / np.linalg.norm(self.axis); self.H = R.height_world
        self.lever = plan.get("lever") if self.kind == "rot" else None; self.Cj = self.dj if self.kind != "rot" else self.lever      # Cj: the child whose place follows the rotation
        self.Cpos = R.to_world(pose0.P[self.Cj]) if self.Cj is not None else None; self.last = None
        self.Toff = np.zeros(3)  # RV57 (finding A2): mouse point minus held point at the last mode switch (zero until a switch)

    def rebase(self, W_now, Rm, T_now=None):
        """the mode changed during the drag: the held point is where the last target put it, the mouse start is that point (no jump)"""
        self.W0 = W_now.copy(); self.a0 = Rm @ self.a0; self.axis = Rm @ self.axis
        if self.Cpos is not None: self.Cpos = self.Jpos + Rm @ (self.Cpos - self.Jpos)
        self.P0 = self.Jpos + self.a0
        if T_now is not None: self.Toff = np.asarray(T_now, float) - self.P0  # RV57 (finding A2): after a turn the mouse is not on the held point (auto: the point lies on a sphere, the mouse on the drag plane); measured from P0 the next target turned the section again (22-770 mm jump with the mouse still). Now the mouse point at the switch maps onto the held point


def surface_drag_target(grab, T, mode="auto"):
    """V57 (A2) THE ONE FUNCTION behind the surface drag (kit v6's grab point API replaces its body, and the call in the window stays the same).
    grab: SurfaceGrab. T: the mouse ray's point on the plane through the grabbed point P0, perpendicular to the view (scene units, solver frame). mode: "auto" (swing + twist: the minimal rotation of the
    section's joint that brings the held point to the mouse ray point), "twist" (Ctrl: only the turn about the bone's own axis), "trackball" (R / sidebar switch: the section turns about its joint like a
    trackball, whatever point was grabbed). A point near the child joint is a plain child joint drag (grab.kind == "child") unless twist / trackball is asked.
    Returns dict(dj=joint the kit drags, target=its target (scene units), rot=(J index, 3x3 world orientation target of J) or None, angle_deg, mode)."""
    g = grab; T = np.asarray(T, float) - getattr(g, "Toff", 0.0); v = T - g.P0  # RV57 (finding A2): the mouse measured from where it was at the last mode switch
    if g.kind == "joint" or g.kind == "child":
        base = g.Cpos if g.kind == "child" else g.Jpos
        return dict(dj=g.dj, target=base + v, rot=None, angle_deg=0.0, mode=g.kind, Rm=np.eye(3))
    if mode == "twist":
        ap = g.a0 - (g.a0 @ g.axis) * g.axis; rho = max(float(np.linalg.norm(ap)), TWIST_RHO_MIN * g.H)
        tdir = np.cross(g.axis, ap); tn = np.linalg.norm(tdir)
        if tn < 1e-9: tdir = np.cross(g.axis, g.view); tn = max(np.linalg.norm(tdir), 1e-12)   # the point is on the axis: the mouse turns the bone as seen from the view
        ang = float(np.clip((v @ (tdir / tn)) / rho, -MAX_ANGLE, MAX_ANGLE)); Rm = _rot_axis_angle(g.axis, ang)
    elif mode == "trackball":
        rho = max(float(np.linalg.norm(g.a0)), TRACK_RHO_MIN * g.H); ax = np.cross(g.view, v); n = np.linalg.norm(ax)
        ang = min(float(np.linalg.norm(v)) / rho, MAX_ANGLE); Rm = _rot_axis_angle(ax / n, ang) if n > 1e-12 else np.eye(3)
    else:
        b = T - g.Jpos; Rm = _rot_between(g.a0, b); ang = float(math.acos(np.clip((np.trace(Rm) - 1) / 2, -1, 1)))
        if ang > MAX_ANGLE: Rm = _rot_axis_angle(*_axis_of(Rm), MAX_ANGLE)
    pin = None if g.Cpos is None else (g.Cj, g.Jpos + Rm @ (g.Cpos - g.Jpos))                  # where the lever child has to be
    return dict(dj=g.dj, target=g.Jpos.copy(), rot=(g.J, Rm @ g.W0), pin=pin, angle_deg=math.degrees(ang), mode=mode, Rm=Rm)


def _axis_of(Rm):
    ang = math.acos(np.clip((np.trace(Rm) - 1) / 2, -1, 1)); ax = np.array([Rm[2, 1] - Rm[1, 2], Rm[0, 2] - Rm[2, 0], Rm[1, 0] - Rm[0, 1]]); n = np.linalg.norm(ax)
    return (ax / n if n > 1e-12 else np.array([0, 0, 1.0])), ang


def twist_about_axis_deg(S, Wa, Wb, J):
    """signed twist (degrees) of joint J's orientation from Wa to Wb about the bone axis of Wa (for the tests and the report)"""
    ax = Wa @ S.Q[J][:, 1]; Rm = Wb @ Wa.T; a, ang = _axis_of(Rm)
    if abs(ang) < 1e-9: return 0.0
    q = np.array([math.cos(ang / 2), *(a * math.sin(ang / 2))]); proj = ax * (q[1:] @ ax); tw = np.array([q[0], *proj]); n = np.linalg.norm(tw)
    if n < 1e-12: return 0.0
    tw = tw / n; t = 2 * math.atan2(np.linalg.norm(tw[1:]), tw[0]) * (1 if (tw[1:] @ ax) >= 0 else -1)
    return math.degrees(t if abs(t) <= math.pi else t - math.copysign(2 * math.pi, t))


# ======================================================================================================================================================
# Feature B1: pins and locks over time
# ======================================================================================================================================================
# core.tracks = {joint name: [range, ...]}, range = dict(a=first frame, b=last frame or None (open ended), loc=held world position or None, rot=held orientation or None, stop=bool, lrot=bool)
# A range keeps ONE place (and orientation) for its whole length. core.pins (what the solver and the overlay use) is the state at the current frame: the range that contains the frame (timeless pins stay as they are).
def range_at(core, jn, f):
    for r in core.tracks.get(jn, ()):
        if r["a"] <= f and (r["b"] is None or f <= r["b"]): return r
    return None


def _state_of(st):
    return None if st is None else dict(loc=None if st["loc"] is None else np.array(st["loc"], float), rot=None if st["rot"] is None else np.array(st["rot"], float), stop=bool(st["stop"]), lrot=bool(st["lrot"]))


def _any(st): return st is not None and (st["loc"] is not None or st["rot"] is not None or st["stop"] or st["lrot"])


def _same_flags(r, st): return (r["loc"] is not None) == (st["loc"] is not None) and (r["rot"] is not None) == (st["rot"] is not None) and bool(r["stop"]) == bool(st["stop"]) and bool(r["lrot"]) == bool(st["lrot"])


def apply_frame(core, f=None):
    """the pins and locks of the joints that have ranges, as they are at frame f: in a range the held place of that range, outside none. Timeless pins (no ranges) are not touched. Returns the joints whose state changed"""
    f = bpy.context.scene.frame_current if f is None else f; ch = []
    for jn in list(core.tracks):
        if jn not in core.R.S.idx: continue
        r = range_at(core, jn, f); cur = core.pins.get(jn)
        if r is None:
            if cur is not None: core.pins.pop(jn, None); ch.append(jn)
        else:
            new = dict(loc=None if r["loc"] is None else np.array(r["loc"], float), rot=None if r["rot"] is None else np.array(r["rot"], float), stop=bool(r["stop"]), lrot=bool(r["lrot"]))
            if cur is None or not _same_state(cur, new): core.pins[jn] = new; ch.append(jn)
    return ch


def _same_state(a, b):
    for k in ("loc", "rot"):
        if (a[k] is None) != (b[k] is None): return False
        if a[k] is not None and float(np.abs(np.asarray(a[k]) - np.asarray(b[k])).max()) > 1e-12: return False
    return bool(a["stop"]) == bool(b["stop"]) and bool(a["lrot"]) == bool(b["lrot"])


def note_switch(core, jn, f):
    """a switch of joint jn was flipped at frame f while Auto key is on: its ranges follow. All off now: the range that holds f ends the frame before f (starts at f: it vanishes). Something on: a new range opens at f
    (open ended, or until the end of the range it cuts), or the range that holds f gets the new state"""
    st = core.pins.get(jn); rs = core.tracks.setdefault(jn, []); rc = range_at(core, jn, f)
    if not _any(st):
        if rc is not None:
            if rc["a"] >= f: rs.remove(rc)
            else: rc["b"] = f - 1
        if not rs: core.tracks.pop(jn, None)
        return
    new = _state_of(st)
    if rc is not None and _same_flags(rc, st): rc.update(loc=new["loc"], rot=new["rot"]); return
    b_end = None
    if rc is not None:
        b_end = rc["b"]
        if rc["a"] >= f: rs.remove(rc)
        else: rc["b"] = f - 1
    nxt = [r for r in rs if r["a"] > f]
    if b_end is None and nxt: b_end = min(r["a"] for r in nxt) - 1                 # a new range never swallows the next one
    rs.append(dict(a=int(f), b=b_end, loc=new["loc"], rot=new["rot"], stop=new["stop"], lrot=new["lrot"])); rs.sort(key=lambda r: r["a"])


def replant_range(core, jn, f):
    """the dragged joint's pin was captured again where the drag ended: the range that holds f keeps that place"""
    rc = range_at(core, jn, f); st = core.pins.get(jn)
    if rc is None or st is None: return
    if st["loc"] is not None and rc["loc"] is not None: rc["loc"] = np.array(st["loc"], float)
    if st["rot"] is not None and rc["rot"] is not None: rc["rot"] = np.array(st["rot"], float)


def tracks_json(core):
    out = {}
    for jn, rs in core.tracks.items():
        out[jn] = [dict(a=int(r["a"]), b=None if r["b"] is None else int(r["b"]), loc=None if r["loc"] is None else [float(x) for x in r["loc"]], rot=None if r["rot"] is None else np.asarray(r["rot"], float).tolist(),
                        stop=bool(r["stop"]), lrot=bool(r["lrot"])) for r in rs]
    return out


def tracks_load(core, d):
    S = core.R.S; core.tracks = {}
    for jn, rs in (d or {}).items():
        if jn not in S.idx: continue
        core.tracks[jn] = [dict(a=int(r["a"]), b=None if r["b"] is None else int(r["b"]), loc=None if r["loc"] is None else np.array(r["loc"], float), rot=None if r["rot"] is None else np.array(r["rot"], float),
                                stop=bool(r["stop"]), lrot=bool(r["lrot"])) for r in rs]


def range_text(r): return ("%d-%d" % (r["a"], r["b"])) if r["b"] is not None else ("from %d" % r["a"])


def merged(ranges):
    """[(a, b|None)] of the union of the ranges (adjacent ranges joined)"""
    out = []
    for r in sorted(ranges, key=lambda r: r["a"]):
        if out and (out[-1][1] is None or r["a"] <= out[-1][1] + 1):
            if out[-1][1] is not None: out[-1] = (out[-1][0], None if r["b"] is None else max(out[-1][1], r["b"]))
        else: out.append((r["a"], r["b"]))
    return out


# ---- keyed custom properties (the Dope Sheet / Timeline view of the ranges) -----------------------------------------------------------------------------
def all_fcurves(ob):
    """[(fcurve, owner collection)] of the object's action (slotted action: layers / strips / channelbags; older builds: action.fcurves)"""
    ad = ob.animation_data
    if not ad or not ad.action: return []
    act = ad.action; out = []
    if hasattr(act, "fcurves"):
        try: return [(fc, act.fcurves) for fc in list(act.fcurves)]
        except Exception: pass
    try:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags: out += [(fc, cb.fcurves) for fc in list(cb.fcurves)]
    except Exception: pass
    return out


def prop_name(jn): return PROP_PREFIX + jn


def _prop_path(jn): return '["%s"]' % prop_name(jn)


def keys_of(ob, jn):
    """[(frame, value)] of the property's f-curve, or None when there is none"""
    p = _prop_path(jn)
    for fc, _ in all_fcurves(ob):
        if fc.data_path == p: return sorted((float(k.co.x), float(k.co.y)) for k in fc.keyframe_points)
    return None


def intervals_from_keys(keys):
    """constant interpolation: a key sets the value from its frame on. Returns [(a, b|None)] where the value is > 0.5 (b = the frame before the key that switches it off)"""
    out = []; cur = None
    for f, v in keys:
        if v > 0.5 and cur is None: cur = int(round(f))
        elif v <= 0.5 and cur is not None:
            if int(round(f)) - 1 >= cur: out.append((cur, int(round(f)) - 1))
            cur = None
    if cur is not None: out.append((cur, None))
    return out


def keys_for(ranges):
    """the keys that show the ranges: 0 one frame before, 1 at the start, 1 at the end (a bar between them), 0 the frame after the end. Open ended: no closing keys"""
    ks = {}
    for a, b in merged(ranges):
        ks.setdefault(a - 1, 0.0); ks[a] = 1.0
        if b is not None: ks[b] = 1.0; ks[b + 1] = 0.0
    return sorted(ks.items())


def write_keys(core):
    """mirror the ranges of every joint into the keyed property puppet_pin_<joint> (constant interpolation); a joint without ranges loses its property and curve. Only rewritten when the curve differs"""
    ob = core.R.ob; ch = 0
    have = {}
    for fc, owner in all_fcurves(ob):
        if fc.data_path.startswith('["' + PROP_PREFIX): have[fc.data_path] = (fc, owner)
    for jn in list(core.tracks):
        want = keys_for(core.tracks[jn]); cur = keys_of(ob, jn)
        if cur is not None and len(cur) == len(want) and all(abs(c[0] - w[0]) < 1e-6 and abs(c[1] - w[1]) < 1e-6 for c, w in zip(cur, want)): continue
        p = _prop_path(jn)
        if p in have: have[p][1].remove(have[p][0])
        ob[prop_name(jn)] = 0.0
        for f, v in want:
            ob[prop_name(jn)] = float(v); ob.keyframe_insert(data_path=p, frame=f)
        for fc, _ in all_fcurves(ob):
            if fc.data_path == p:
                for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
                fc.update()
        ch += 1
    for p, (fc, owner) in have.items():
        jn = p[2 + len(PROP_PREFIX):-2]
        if jn not in core.tracks:
            owner.remove(fc); ch += 1
            try: del ob[prop_name(jn)]
            except Exception: pass
    return ch


def read_keys(core):
    """the property keys are the source of truth for WHEN a joint is held: when the curve of a joint says something other than the stored ranges (the animator moved, added or deleted keys), the ranges are made to match;
    each new interval takes the held place of the stored range it overlaps most. Returns the joints that changed"""
    ob = core.R.ob; ch = []
    for jn in list(core.tracks):
        ks = keys_of(ob, jn)
        if ks is None: core.tracks.pop(jn); ch.append(jn); continue        # the curve was deleted by hand: the joint has no ranges any more
        want = intervals_from_keys(ks); have = merged(core.tracks[jn])
        if want == have: continue
        old = core.tracks[jn]; new = []
        for a, b in want:
            def ov(r):
                lo = max(a, r["a"]); hi = min(b if b is not None else 10 ** 9, r["b"] if r["b"] is not None else 10 ** 9); return hi - lo
            src = max(old, key=ov) if old else None
            if src is None: continue
            new.append(dict(a=a, b=b, loc=None if src["loc"] is None else np.array(src["loc"], float), rot=None if src["rot"] is None else np.array(src["rot"], float), stop=src["stop"], lrot=src["lrot"]))
        if new: core.tracks[jn] = new
        else: core.tracks.pop(jn)
        ch.append(jn)
    return ch


# ======================================================================================================================================================
# Feature B2: bake pins to the rig
# ======================================================================================================================================================
def _kd(k):
    return dict(x=float(k.co.x), y=float(k.co.y), interp=k.interpolation, hlt=k.handle_left_type, hrt=k.handle_right_type, hl=[float(k.handle_left.x), float(k.handle_left.y)], hr=[float(k.handle_right.x), float(k.handle_right.y)], type=k.type, easing=k.easing)


def _kset(k, d):
    k.co.y = d["y"]; k.interpolation = d["interp"]; k.handle_left_type = d["hlt"]; k.handle_right_type = d["hrt"]; k.handle_left = d["hl"]; k.handle_right = d["hr"]; k.type = d["type"]; k.easing = d["easing"]


def rig_fcurves(core):
    """the rig's own control curves (not the puppet_pin_ properties): [(fcurve, owner)]"""
    return [(fc, ow) for fc, ow in all_fcurves(core.R.ob) if fc.data_path.startswith("pose.bones[")]


def snapshot_curves(core, frames):
    """before a bake: every control curve (data path, index), and the keys that sit on the frames that will be baked"""
    fs = set(int(f) for f in frames); out = dict(curves=[], keys={})
    for fc, _ in rig_fcurves(core):
        key = "%s|%d" % (fc.data_path, fc.array_index); out["curves"].append(key)
        for k in fc.keyframe_points:
            if int(round(k.co.x)) in fs and abs(k.co.x - round(k.co.x)) < 1e-4: out["keys"].setdefault(key, {})[str(int(round(k.co.x)))] = _kd(k)
    return out


def remove_baked(core, rec_key=None):
    """"Remove baked keys": delete exactly the keys the last bake wrote and put back the keys it replaced or deleted (type, value, handles); curves the bake created go too. Returns dict(removed, restored, curves_removed)"""
    ob = core.R.ob; removed = restored = cr = 0; kept = 0
    for rk in ([rec_key] if rec_key else [BAKE_KEY, IK_KEY]):
        txt = ob.get(rk)
        if not txt: continue
        rec = json.loads(txt); by = {"%s|%d" % (fc.data_path, fc.array_index): (fc, ow) for fc, ow in rig_fcurves(core)}
        for key, frames in rec["baked"].items():
            if key not in by: continue
            fc, ow = by[key]; orig = rec["orig"].get(key, {})
            for fr_ in sorted(int(x) for x in frames):
                pt = next((k for k in fc.keyframe_points if abs(k.co.x - fr_) < 1e-4), None)
                bv = frames[str(fr_)] if isinstance(frames, dict) else None
                if pt is not None and isinstance(bv, list) and abs(pt.co.y - bv[1]) > 1e-6: kept += 1; continue   # RV57 (finding B2): the animator changed this key after the bake (edited it or keyed over it): it is his now, Remove leaves it
                if str(fr_) in orig:
                    if pt is None: pt = fc.keyframe_points.insert(fr_, orig[str(fr_)]["y"], options={'FAST'}); pt.co.x = fr_
                    _kset(pt, orig[str(fr_)]); restored += 1
                elif pt is not None: fc.keyframe_points.remove(pt); removed += 1
            fc.update()
            if key not in rec["curves"] and len(fc.keyframe_points) == 0: ow.remove(fc); cr += 1
        if rec.get("static"):  # RV57 (finding B1): controls that had no keys before the bake keep the value of the last evaluated baked frame once their curves are gone: put back their values from before the bake
            snap = {c: tuple(tuple(x) for x in v) for c, v in rec["static"].items() if c in core.R.pb}
            if snap: core.R.restore(snap)
        del ob[rk]
    if removed or restored:  # RV57 (finding B1): keyed channels evaluated again at this frame (the restore above wrote static values into them too)
        sc_ = bpy.context.scene; sc_.frame_set(sc_.frame_current); core.R.rebind()
    return dict(removed=removed, restored=restored, curves_removed=cr, kept_edited=kept)


def settle_all(d, limit=400):
    n = 0
    while d.pending and n < limit: d.settle(); n += 1
    m = 0
    while not d.is_tight and not d.pending and m < 300: d.polish(); m += 1


def pick_bake_joint(core):
    """the joint the kit is told to 'drag' during a bake (to the place it already is): the first joint without a pin or lock, root first"""
    S = core.R.S
    for j in [0] + [k for k in range(S.N) if k not in S.dof_joints] + list(S.dof_joints):
        jn = S.names[j]
        if jn not in core.pins and j in S.dof_joints: return j
    return 0


def default_range(core):
    ivs = merged([r for rs in core.tracks.values() for r in rs])
    if not ivs: return None
    sc = bpy.context.scene; a = min(x[0] for x in ivs); ends = [x[1] for x in ivs]
    last_key = 0
    for fc, _ in rig_fcurves(core):
        for k in fc.keyframe_points: last_key = max(last_key, int(round(k.co.x)))
    b = max([e for e in ends if e is not None] + [max(last_key, a) if any(e is None for e in ends) else a])
    return a, b


def bake_pins(core, start=None, end=None, step=1, key_type='GENERATED', progress=None, only=None):
    """Solve the puppet at every frame of the range with the pins and locks of that frame held at their stored places, starting from the pose the animation has there (everything else stays where the animation
    put it, the solver holds it softly), and key the controls the solve changed. Keys are ordinary keys of type GENERATED on the rig's own controls: nothing evaluates the puppet at render time.
    Returns dict(frames, ms_per_frame, controls, keys, ...)."""
    import puppet_window as PW
    R = core.R; ob = R.ob; sc = bpy.context.scene; f0 = sc.frame_current; t_all = time.perf_counter()
    if not core.tracks: return dict(error="no pin has a frame range (switch a pin on with Auto key on)")
    all_tracks = core.tracks
    if only is not None: core.tracks = {k: v for k, v in all_tracks.items() if k in only}
    try: return _bake(core, start, end, step, key_type, only, f0, t_all)
    finally: core.tracks = all_tracks; core.save_pins()


def _bake(core, start, end, step, key_type, only, f0, t_all):
    import puppet_window as PW
    R = core.R; ob = R.ob; sc = bpy.context.scene
    if not core.tracks: return dict(error="nothing to bake")
    a0, b0 = default_range(core); start = a0 if start is None else int(start); end = b0 if end is None else int(end)
    rem = remove_baked(core, BAKE_KEY)                                              # a re-bake replaces the old baked keys
    frames = list(range(start, end + 1, max(1, int(step))))
    if frames[-1] != end: frames.append(end)
    read_keys(core)
    mode = core.mode; items = R.plan(mode); controls = [it[0] for it in items]
    static = {c: [list(x) for x in v] for c, v in R.snapshot(controls).items() if not isinstance(c, tuple)}  # RV57 (finding B1): channel values before the bake (the un-keyed ones are what Remove must give back)
    # pass 1: what the animation does (before anything is keyed)
    anim = {}; t1 = time.perf_counter()
    for f in frames: sc.frame_set(f); R.rebind(); anim[f] = R.snapshot(controls)
    pre = snapshot_curves(core, frames)
    # pass 2: one solve per frame
    held = core.pins; core.pins = {}; solved = {}; changed = set(); per = []; slip = {}; mem0 = core.mem; solved_frames = []
    try:
        for f in frames:
            t0 = time.perf_counter(); sc.frame_set(f); R.rebind(); R.restore(anim[f])
            core.pins = {}; apply_frame(core, f); core.pins = {jn: st for jn, st in core.pins.items() if jn in core.tracks}; core.mem = None; core.dirty = True
            if not core.pins: solved[f] = anim[f]; per.append((time.perf_counter() - t0) * 1e3); continue
            pose, its, ctrls, key, fm = core.get_pose(); jd = pick_bake_joint(core)
            d = PW.Drag(core, jd, pose, its, ctrls, key, fm); core.drag = d
            d.sess.w57_vec = np.array([0.0, 0.0, 1.0]); d.sess._dirty = True   # a virtual travel of 1 m: the kit's 'a press that did not move writes nothing' rule must not discard the solve
            d.move(R.to_world(d.pose0.P[jd])); settle_all(d)
            d.finish(False, f); core.end_drag()
            R.pending_key_filter = None
            solved[f] = R.snapshot(controls); changed |= set(R.changed) | set(c for c in controls if _differs(anim[f].get(c), solved[f].get(c)))
            for jn, st in core.pins.items():
                if st["loc"] is not None: j = R.S.idx[jn]; slip[jn] = max(slip.get(jn, 0.0), float(np.linalg.norm(R.to_world(R.joint_world()[0][j]) - R.to_world(st["loc"])) * 1e3))
            solved_frames.append(f); per.append((time.perf_counter() - t0) * 1e3)
    finally:
        core.pins = held; core.mem = mem0
    # pass 3: key every control that changed anywhere, on every baked frame (so the curve between baked frames is the solved one)
    ctl = sorted(changed, key=lambda c: controls.index(c)) if changed else []; n = 0
    for f in frames:
        if not ctl: break
        sub = {c: solved[f][c] for c in ctl}; R.restore(sub); R.pending_key_filter = None
        n += R.key_controls(ctl, f, key_type=key_type, switch_props=False)
    sc.frame_set(f0); R.rebind(); R.vl.update()
    baked = {}
    for fc, _ in rig_fcurves(core):
        key = "%s|%d" % (fc.data_path, fc.array_index)
        fl = []
        for k in fc.keyframe_points:
            fr_ = int(round(k.co.x))
            if fr_ in frames and abs(k.co.x - fr_) < 1e-4 and (k.type == key_type or str(fr_) in pre["keys"].get(key, {})):
                if k.type != key_type: k.type = key_type                         # an original key the bake replaced: marked as baked too (the removal puts its old value and type back)
                fl.append((str(fr_), float(k.co.y)))
        if fl: baked[key] = {x: ["b", y] for x, y in fl}  # RV57 (finding B2): the baked value is kept, so that Remove can tell a key the animator changed afterwards
    ob[BAKE_KEY] = json.dumps(dict(frames=frames, curves=pre["curves"], orig=pre["keys"], baked=baked, controls=ctl, step=int(step), static={c: static[c] for c in ctl if c in static}))
    core.wp = tuple(a.copy() for a in R.joint_world()); core.dirty = True; core.check_due = True; core.save_pins()
    return dict(frames=frames, solved_frames=len(solved_frames), ms_per_frame=float(np.mean(per)) if per else 0.0, ms_total=(time.perf_counter() - t_all) * 1e3, controls=ctl, keys_inserted=n, fcurve_keys=sum(len(v) for v in baked.values()), fcurves_touched=len(baked), replaced_old_bake=rem, pin_slip_mm=slip, step=int(step))


def _differs(a, b):
    if a is None or b is None: return False
    return any(abs(x - y) > 1e-7 for ta, tb in zip(a, b) for x, y in zip(ta, tb))


# ======================================================================================================================================================
# Feature B3: how to hold animated pins (1: the rig's own IK, 2: added holders, 3: bake)
# ======================================================================================================================================================
def _solve_frame(core, f, jd=None):
    """the puppet solved at frame f with the pins of that frame (core.pins as set by the caller); returns the controls' snapshot after the solve"""
    import puppet_window as PW
    R = core.R; pose, its, ctrls, key, fm = core.get_pose(); jd = pick_bake_joint(core) if jd is None else jd
    d = PW.Drag(core, jd, pose, its, ctrls, key, fm); core.drag = d; d.sess.w57_vec = np.array([0.0, 0.0, 1.0]); d.sess._dirty = True
    d.move(R.to_world(d.pose0.P[jd])); settle_all(d); d.finish(False, f); core.end_drag(); R.pending_key_filter = None
    return R.snapshot(ctrls)


def ik_limb_of(core, jn):
    for ln, lm in core.R.limbs.items():
        t = (lm.get("ik") or {}).get("target")
        if t and t["joint"] == jn: return ln
    return None


def hold_with_ik(core, jn):
    """method 1: the rig's own IK control of the limb whose IK target is joint jn. Only when the limb is in IK over every range (never switches IK / FK). Per range: two keys on the IK control at the pinned place (the first one
    CONSTANT: the control holds until the second), the keys of that control inside the range are removed. Returns (ok, message, info)"""
    R = core.R; ln = ik_limb_of(core, jn)
    if ln is None: return False, "%s: the map knows no IK control for it" % short_(jn), {}
    sc = bpy.context.scene; f0 = sc.frame_current; lm = R.limbs[ln]; ctrl = lm["ik"]["target"]["control"]
    for r in core.tracks[jn]:
        b = r["b"] if r["b"] is not None else max(r["a"], default_range(core)[1])
        for f in range(r["a"], b + 1):  # RV57 (finding B5): every frame of the range (the first, middle and last frame missed a switch to FK inside the range: 34-55 mm slide, reported as held)
            sc.frame_set(f); R.rebind()
            if R.limb_mode_found(ln) != "ik": sc.frame_set(f0); R.rebind(); return False, "%s: this limb is in FK at frame %d: switch it to IK to hold without baking" % (short_(jn), f), {}
    out = dict(ctrl=ctrl, ranges=[]); frames_all = []
    for r in core.tracks[jn]:
        b = r["b"] if r["b"] is not None else max(r["a"], default_range(core)[1]); frames_all += list(range(r["a"], b + 1))
    pre = snapshot_curves(core, frames_all); mine = {k: v for k, v in pre["keys"].items() if ('pose.bones["%s"].' % ctrl) in k}
    pre_c = pre["curves"]; held = core.pins; baked = {}
    try:
        for r in core.tracks[jn]:
            b = r["b"] if r["b"] is not None else max(r["a"], default_range(core)[1])
            sc.frame_set(r["a"]); R.rebind(); core.pins = {}; apply_frame(core, r["a"]); core.pins = {k: v for k, v in core.pins.items() if k in core.tracks}; core.mem = None
            snap = _solve_frame(core, r["a"]); val = {ctrl: snap[ctrl]}
            for fc, ow in rig_fcurves(core):                                     # the control's own keys inside the range go (recorded; "Remove baked keys" puts them back)
                if ('pose.bones["%s"].' % ctrl) in fc.data_path:
                    for k in list(fc.keyframe_points):
                        if r["a"] <= k.co.x <= b: fc.keyframe_points.remove(k)
            for f in (r["a"], b):
                sc.frame_set(f); R.rebind(); R.restore(val); R.pending_key_filter = None; R.key_controls([ctrl], f, key_type='GENERATED', switch_props=False)
            for fc, _ in rig_fcurves(core):
                if ('pose.bones["%s"].' % ctrl) in fc.data_path:
                    for k in fc.keyframe_points:
                        if abs(k.co.x - r["a"]) < 1e-4: k.interpolation = 'CONSTANT'
                    fc.update()
            out["ranges"].append((r["a"], b))
    finally: core.pins = held; core.save_pins()
    for fc, _ in rig_fcurves(core):
        key = "%s|%d" % (fc.data_path, fc.array_index)
        if ('pose.bones["%s"].' % ctrl) in fc.data_path:
            fl = set(str(int(round(k.co.x))) for k in fc.keyframe_points if k.type == 'GENERATED') | set(pre["keys"].get(key, {}))
            if fl: baked[key] = {x: 1 for x in fl}
    prev = json.loads(core.R.ob[IK_KEY]) if core.R.ob.get(IK_KEY) else dict(curves=pre_c, orig={}, baked={})
    prev["orig"].update(pre["keys"]); prev["baked"].update(baked); core.R.ob[IK_KEY] = json.dumps(prev)
    sc.frame_set(f0); R.rebind(); R.vl.update()
    return True, "%s: held by the rig's IK control %s (two keys per range)" % (short_(jn), ctrl), out


def short_(n): return n.split(":")[-1]


# ---- method 2: added holders (an Empty, an IK constraint, optional Copy Rotation, keyed influence) ----------------------------------------------------------
def tip_bone(R, j):
    """the bone whose tail is puppet joint j (the bone an IK constraint must sit on to bring j to a target)"""
    org = R.org[j]; b = R.bones[org]
    if R.ends[j] == "tail": return org
    p = b.parent
    if p is not None and float(np.linalg.norm(np.array(p.tail_local) - np.array(b.head_local))) < 1e-3 * max(R.height_arm, 1.0): return p.name
    return None


def chain_count(core, jn, tip):
    """bones from the tip bone up to the next pinned / locked joint, the chain's start, a branch point, or the limb's own length (a hand or foot: 2)"""
    R = core.R; S = R.S; held_bones = set()
    for k in set(core.pins) | set(core.tracks):
        if k != jn and k in S.idx: held_bones.add(R.org[S.idx[k]])
    cap = 99
    for pid, js in R.map["pins"]["parts"].items():
        if jn in js: cap = min(cap, max(2, len([x for x in js if x in S.idx and not S.is_end[S.idx[x]]])))
    for lm in R.limbs.values():
        if len(lm["joints"]) >= 3 and lm["joints"][2] == jn: cap = min(cap, 2)
    n = 1; b = R.bones[tip]
    while n < min(cap, 24):
        p = b.parent
        if p is None or b.name in held_bones or len(p.children) > 1: break
        n += 1; b = p
    return n


def holders_blocked(core, allow_generated=False):
    """why holders must not be added to this rig (None: fine)"""
    ob = core.R.ob
    if ob.library is not None or ob.data.library is not None: return "the armature is linked from a library"
    if ob.override_library is not None: return "the armature is a library override"
    if ("rig_id" in ob.data or "rig_ui" in ob.data or any(k.startswith("rig_ui") for k in ob.data.keys())): return "a generated (Rigify) control rig: use the rig's IK or bake"  # RV57 (finding B6): always blocked; with "Allow on generated rigs" the IK went on the two DEF shin segments: the shin bent 40-52 deg in its middle and the controls stayed 301 mm away
    return None


def add_holders(core, joints, ramp=0, allow_generated=False):
    """method 2. Returns dict(added=[...], skipped=[(joint, why)], record)"""
    R = core.R; S = R.S; ob = R.ob; sc = bpy.context.scene; rep = dict(added=[], skipped=[])
    why = holders_blocked(core, allow_generated)
    if why: rep["skipped"] = [(j, why) for j in joints]; return rep
    rec = json.loads(ob[HOLD_KEY]) if ob.get(HOLD_KEY) else dict(joints={}, collection_created=False, curves=[])
    coll = bpy.data.collections.get(HOLD_COLL)
    if coll is None: coll = bpy.data.collections.new(HOLD_COLL); sc.collection.children.link(coll); rec["collection_created"] = True
    used = set()
    for jn in joints:
        j = S.idx[jn]; tip = tip_bone(R, j)
        if tip is None: rep["skipped"].append((jn, "no bone ends at this joint")); continue
        pbn = R.pb[tip]
        if any(c.type == 'IK' for c in pbn.constraints): rep["skipped"].append((jn, "the bone %s already has an IK constraint" % tip)); continue
        n = chain_count(core, jn, tip); chain = []; b = R.bones[tip]
        for _ in range(n): chain.append(b.name); b = b.parent
        if used & set(chain): rep["skipped"].append((jn, "its chain %s is used by another hold" % chain)); continue
        used |= set(chain)
        rs = core.tracks[jn]; has_loc = any(r["loc"] is not None for r in rs); has_rot = any(r["rot"] is not None for r in rs)
        if not has_loc and not has_rot: rep["skipped"].append((jn, "only locks: a lock cannot be held by a target")); continue
        e = bpy.data.objects.new("PuppetHold_" + jn.replace(":", "_"), None); e.empty_display_type = 'SPHERE'; e.empty_display_size = 0.04 * R.height_world; coll.objects.link(e)
        e.rotation_mode = 'QUATERNION'; ent = dict(bone=tip, chain=chain, empty=e.name, rot_bone=None)
        if has_loc:
            con = pbn.constraints.new('IK'); con.name = HOLD_CON; con.target = e; con.chain_count = n; con.use_tail = True; con.use_stretch = False; con.iterations = 100
        if has_rot:
            rb = R.org[j]; ent["rot_bone"] = rb; cr = R.pb[rb].constraints.new('COPY_ROTATION'); cr.name = HOLD_ROT; cr.target = e; cr.target_space = 'WORLD'; cr.owner_space = 'WORLD'
        Rn = R.Rn; Rrest = R.R3[R.org[j]] / np.maximum(np.linalg.norm(R.R3[R.org[j]], axis=0), 1e-12)
        from mathutils import Matrix
        def key_infl(cname, bname, a, b_):
            c = R.pb[bname].constraints[cname]; dp = 'pose.bones["%s"].constraints["%s"].influence' % (bname, cname); pts = [(a - 1, 0.0), (a, 1.0)]
            if b_ is not None: pts += [(b_, 1.0), (b_ + 1 + ramp, 0.0)]
            for f, v in pts: c.influence = v; c.keyframe_insert("influence", frame=f)
            for fc, _ in all_fcurves(ob):
                if fc.data_path == dp:
                    for k in fc.keyframe_points: k.interpolation = 'CONSTANT' if (ramp == 0 or k.co.x <= a) else 'LINEAR'
            return dp
        for r in rs:
            if r["loc"] is not None:
                e.location = R.to_world(r["loc"]); e.keyframe_insert("location", frame=r["a"])
                if r["rot"] is not None: q = Matrix((np.asarray(r["rot"]) @ Rn @ Rrest).tolist()).to_quaternion(); e.rotation_quaternion = q; e.keyframe_insert("rotation_quaternion", frame=r["a"])
            elif r["rot"] is not None:
                q = Matrix((np.asarray(r["rot"]) @ Rn @ Rrest).tolist()).to_quaternion(); e.rotation_quaternion = q; e.keyframe_insert("rotation_quaternion", frame=r["a"])
            if has_loc: rec["curves"].append(key_infl(HOLD_CON, tip, r["a"], r["b"]))
            if has_rot: rec["curves"].append(key_infl(HOLD_ROT, ent["rot_bone"], r["a"], r["b"]))
        if e.animation_data and e.animation_data.action:
            for fc, _ in all_fcurves(e):
                for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
        rec["joints"][jn] = ent; rep["added"].append((jn, tip, n, e.name))
    ob[HOLD_KEY] = json.dumps(rec); return rep


def remove_holders(core):
    """remove exactly what add_holders added: the constraints, their influence curves, the empties with their actions, the collection when it was ours and is empty"""
    ob = core.R.ob; txt = ob.get(HOLD_KEY)
    if not txt: return dict(constraints=0, empties=0, curves=0)
    rec = json.loads(txt); nc = ne = ncu = 0
    for fc, ow in all_fcurves(ob):
        if fc.data_path in rec["curves"]: ow.remove(fc); ncu += 1
    for jn, ent in rec["joints"].items():
        for bname, cname in ((ent["bone"], HOLD_CON), (ent["rot_bone"], HOLD_ROT)):
            if bname and bname in core.R.pb and cname in core.R.pb[bname].constraints: core.R.pb[bname].constraints.remove(core.R.pb[bname].constraints[cname]); nc += 1
        e = bpy.data.objects.get(ent["empty"])
        if e is not None:
            act = e.animation_data.action if e.animation_data else None
            bpy.data.objects.remove(e, do_unlink=True); ne += 1
            if act is not None and act.users == 0: bpy.data.actions.remove(act)
    c = bpy.data.collections.get(HOLD_COLL)
    if c is not None and rec.get("collection_created") and not c.objects: bpy.data.collections.remove(c)
    del ob[HOLD_KEY]; core.R.vl.update(); return dict(constraints=nc, empties=ne, curves=ncu)


def holder_miss(core, joints):
    """RV57 (finding B4): worst distance (mm, frame) between each held joint and its held place over the frames of its ranges, with the holders in place"""
    R = core.R; sc = bpy.context.scene; f0 = sc.frame_current; out = {}
    try:
        for jn in joints:
            for r in core.tracks.get(jn, []):
                if r["loc"] is None: continue
                b = r["b"] if r["b"] is not None else max(r["a"], default_range(core)[1])
                for f in range(r["a"], min(b, r["a"] + 400) + 1):
                    sc.frame_set(f); R.rebind(); d = float(np.linalg.norm(R.to_world(R.joint_world()[0][R.S.idx[jn]]) - R.to_world(r["loc"])) * 1e3)
                    if d > out.get(jn, (-1, 0))[0]: out[jn] = (d, f)
    finally: sc.frame_set(f0); R.rebind()
    return out


def hold_pins(core, method="AUTO", start=None, end=None, step=1, ramp=0, allow_generated=False):
    """how to hold animated pins: AUTO = rig IK, then holders, then bake; IK = only the rig's IK; HOLDERS = holders (bake never); BAKE = bake everything.
    Returns dict(per_joint={joint: (method used, message)}, bake=result or None, holders=report)"""
    remove_baked(core); remove_holders(core)
    joints = [jn for jn in core.tracks if jn in core.R.S.idx]; per = {}; todo = []
    for jn in joints:
        if method in ("AUTO", "IK"):
            ok, msg, _ = hold_with_ik(core, jn)
            if ok: per[jn] = ("IK", msg); continue
            per[jn] = ("none", msg)
        todo.append(jn)
    if method == "IK": return dict(per_joint=per, bake=None, holders=None)
    hrep = None; rest = todo
    if method in ("AUTO", "HOLDERS"):
        hrep = add_holders(core, todo, ramp=ramp, allow_generated=allow_generated)
        for jn, bone, n, en in hrep["added"]: per[jn] = ("HOLDER", "%s: holder %s: IK constraint '%s' on %s (chain of %d), target %s" % (short_(jn), en, HOLD_CON, bone, n, en))
        miss = holder_miss(core, [x[0] for x in hrep["added"]])  # RV57 (finding B4): a holder whose chain cannot reach says so (it was reported as held when it missed by 647 mm)
        for jn, (mm_, f_) in miss.items():
            if mm_ > 2.0: per[jn] = ("HOLDER", "%s: holder misses by %.0f mm at frame %d (its chain cannot reach): bake it instead. " % (short_(jn), mm_, f_) + per[jn][1])
        rest = [jn for jn, why in hrep["skipped"]]
        for jn, why in hrep["skipped"]: per[jn] = ("none", "%s: no holder: %s" % (short_(jn), why))
    br = None
    if method == "BAKE" or (method == "AUTO" and rest):
        br = bake_pins(core, start, end, step, only=set(rest) if method == "AUTO" else None)
        for jn in (rest if method == "AUTO" else joints): per[jn] = ("BAKE", "%s: baked (%d frames, step %d)" % (short_(jn), len(br.get("frames", [])), step))
    return dict(per_joint=per, bake=br, holders=hrep)
