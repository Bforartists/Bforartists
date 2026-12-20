"""V57 NEW FILE (window edition v5.7). Everything new in v5.7 that is not a hook inside puppet_window.py.
Feature A (mesh sections): SkinMap (weights per puppet joint, BVH of the evaluated mesh, pick, per joint section arrays), SectionDraw (GPU batches, one per joint and kind),
  SurfaceGrab + surface_drag_target() (THE one function that turns "the animator holds a point of the skin and moves the mouse" into a solver target: kit v6's grab point API replaces it).
Feature B (pins over time): Tracks (frame ranges per joint, stored with the pins, mirrored into keyed custom properties `puppet_pin_<joint>` on the armature object),
  bake_pins() (solve the puppet at every frame of the ranges and write GENERATED keys), remove_baked().
No file of the kit (puppet.py, solver/) is touched: only the public API of puppet.Rig / DragSession is used.
"""
import math, json, time, os  # V63 (item 1): os
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PROP_PREFIX = "puppet_pin_"          # V57 (B1): custom property on the armature object, one per joint with ranges (0 / 1, constant interpolation)
IK_KEY = "_puppet_ik_v57"; HOLD_KEY = "_puppet_hold_v57"; HOLD_CON = "Puppet Hold"; HOLD_ROT = "Puppet Hold Rot"; HOLD_COLL = "Puppet Contacts"   # V59 (item 8): the collection of the IK holder targets   # V57 (B3): records of the rig IK keys and of the added holders
EK_KEY = "_puppet_endkeys_v58"      # V58 (item 3): the end keys of a holder (same record layout as the bake)
BAKE_KEY = "_puppet_bake_v57"        # V57 (B2): ID property on the armature object: what the last bake wrote / replaced, so that "Remove baked keys" can undo exactly that
SEC_THR = 0.02                       # V57 (A1): vertices with a weight below this are not part of a section
HOVER_ALPHA = 0.75  # V65 (note 8): peak alpha of the hover tint (puppet_window sets it lower: 0.55)
HOVER_TINT = (1.0, 0.82, 0.12); PIN_TINT = (0.93, 0.18, 0.12); LOCK_TINT = (0.16, 0.38, 0.95); DRAG_TINT = (1.0, 0.55, 0.0)  # V57 (A1): yellow = hover, orange = being dragged, red = pin, blue = lock (the colours of the dots and bone tints)
TWIST_RHO_MIN = 0.04; TRACK_RHO_MIN = 0.10   # V57 (A2): smallest radius (fraction of the character height) used to turn mouse travel into an angle
MAX_ANGLE = math.radians(150.0)
SCREEN_ROT = [os.environ.get("PUPPET_ROT_MAP", "1") != "0"]  # V63 (item 1): Ctrl rotate and Alt twist turn the bone by what the mouse does ON THE SCREEN (the grabbed point follows the mouse around the joint's pivot; the twist follows the near side of the bone), from every camera. [False] = the V6.2 mapping (mouse travel as a trackball, twist sign by the bone's own axis), for comparing
ROT_DEAD = 0.025   # V63 (item 1): dead zone of the rotate around the pivot, in character heights (about 17 px on a default view): nearer than this the mouse angle about the pivot is not defined, nothing turns
ROT_DEAD_PX = 17.0   # RV63 (finding 13): the same dead zone in SCREEN pixels (x UI scale). ROT_DEAD above is in character heights, so it grew with the zoom: 68 px at 4x zoom, 125 px on a close up of a hand, and a Ctrl drag within that radius of the joint did nothing. The window measures the pixel size on the drag plane at the press and sets SurfaceGrab.dead (scene units); ROT_DEAD stays the fallback when it is not set (headless tests)


# ======================================================================================================================================================
# Feature A: mesh sections
# ======================================================================================================================================================
class SkinMap:
    """V57 (A1): the character's meshes as the depsgraph evaluates them (deformed by the armature), the weight of every vertex per PUPPET joint (deform bone -> joint through the map's
    mesh_follow, so twist halves are folded into their joint), a BVH for the mouse ray.
    V58 (item 7): the work is split by who needs it. `refresh_geo()` (every redraw that follows a pose change): ONE foreach_get of the evaluated positions and normals per mesh into numpy, nothing else
    (no BVH, no transform of the whole mesh: only the vertices of the section that is drawn are moved to world space). `refresh_bvh()` (only a pick or a press needs it, once per pose change). The index
    list and the weights of a section are built once per topology (`_static`), not after every pose change; the weights table only when the topology changes."""
    def __init__(self, R):
        self.R = R; self.items = []; self.geo_valid = False; self.bvh_valid = False; self.stamp = 0; self.topo_stamp = 0; self.t_refresh_ms = 0.0; self.t_geo_ms = 0.0; self.t_bvh_ms = 0.0; self.t_section_ms = 0.0
        self._sec = {}; self._static = {}; self.budget = 60000; self.nverts = 0
        for mn in R.map["meshes"]:
            self.items.append(dict(name=mn, topo=None, Wj=None, tri=None, tri_poly=None))
            ob = bpy.data.objects.get(mn)
            if ob is not None and ob.type == 'MESH': self.nverts += len(ob.data.vertices)  # V58 (item 7): a first guess (the original mesh); the first refresh counts the evaluated one

    @property
    def valid(self): return self.geo_valid and self.bvh_valid  # V58 (item 7): the v5.7 name (a pose-independent summary)

    def invalidate(self): self.geo_valid = False; self.bvh_valid = False

    def reset_items(self):  # V58 (item 7): after an undo the Blender data are new objects: forget the topology (weights are read again), the section index lists too
        self.items = [dict(name=it["name"], topo=None, Wj=None, tri=None, tri_poly=None) for it in self.items]; self._static = {}; self.invalidate()

    def over_budget(self): return self.nverts > self.budget  # V58 (item 7): above the vertex budget the section tint is not drawn (the bone segment of the section is)

    def _weights(self, ob, me, S, b2j):  # V57: from the evaluated mesh itself (identical to the original when only the armature modifier is on; a subdivided mesh carries interpolated weights)
        n = len(me.vertices); Wj = np.zeros((n, S.N), np.float32); gname = {g.index: g.name for g in ob.vertex_groups}
        for v in me.vertices:
            for g in v.groups:
                j = b2j.get(gname.get(g.group))
                if j is not None: Wj[v.index, j] += g.weight
        return Wj

    def refresh_geo(self):
        """V58 (item 7): positions and normals of the evaluated meshes (object space, numpy), when the pose changed. Returns True when it did work"""
        if self.geo_valid and getattr(self, "frame", None) == bpy.context.scene.frame_current: return False  # V58 (items 6, 7): also stale when the frame is not the one the arrays were read at (a scrub the handler missed)
        t0 = time.perf_counter(); R = self.R; S = R.S; dg = bpy.context.evaluated_depsgraph_get(); b2j = {b: S.idx[j] for b, j in R.map["mesh_follow"].items()}; nv = 0
        for it in self.items:
            ob = bpy.data.objects.get(it["name"]); it["skip"] = ob is None or not ob.visible_get()  # RV57 (finding A3): a hidden mesh (eye: picked and tinted although nobody sees it; monitor icon: ValueError at every pick and draw, a red error line for good) or a missing one is left out
            if it["skip"]: continue
            ev = ob.evaluated_get(dg); me = ev.data; n = len(me.vertices); npoly = len(me.polygons); nv += n
            if it["topo"] != (n, npoly):
                it["Wj"] = self._weights(ob, me, S, b2j); it["topo"] = (n, npoly); self._static = {}; self.topo_stamp += 1
                me.calc_loop_triangles(); nt = len(me.loop_triangles); tri = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", tri); it["tri"] = tri.reshape(-1, 3)
                tp = np.empty(nt, np.int32); me.loop_triangles.foreach_get("polygon_index", tp); it["tri_poly"] = tp
            co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); it["co"] = co.reshape(-1, 3)
            nr = np.empty(n * 3, np.float32); me.vertex_normals.foreach_get("vector", nr); it["nr"] = nr.reshape(-1, 3)
            Mo = np.array(ob.matrix_world); it["Mo"] = Mo; it["Mi"] = np.linalg.inv(Mo); it["Rm"] = Mo[:3, :3]; it["tv"] = Mo[:3, 3]
        self.frame = bpy.context.scene.frame_current; self.nverts = nv; self.geo_valid = True; self.bvh_valid = False; self.stamp += 1; self._sec = {}; self.t_geo_ms = (time.perf_counter() - t0) * 1e3; self.t_refresh_ms = self.t_geo_ms
        return True

    def refresh_bvh(self):
        """V58 (item 7): the BVH of every evaluated mesh, only when a pick asks and the pose changed since the last one"""
        self.refresh_geo()
        if self.bvh_valid: return False
        t0 = time.perf_counter(); dg = bpy.context.evaluated_depsgraph_get()
        for it in self.items:
            if it.get("skip", True): continue
            it["bvh"] = BVHTree.FromObject(bpy.data.objects[it["name"]], dg)
        self.bvh_valid = True; self.t_bvh_ms = (time.perf_counter() - t0) * 1e3; self.t_refresh_ms += self.t_bvh_ms
        return True

    def refresh(self, force=False):  # V58 (item 7): the v5.7 call (geometry and BVH both); the tests and the pick use it
        if force: self.invalidate()
        a = self.refresh_geo(); b = self.refresh_bvh(); return a or b

    def world_pts(self, it, idx):
        """V58 (item 7): world positions of the vertices idx of a mesh item (only those)"""
        return it["co"][idx].astype(float) @ it["Rm"].T + it["tv"]

    def world_nrm(self, it, idx):
        nw = it["nr"][idx].astype(float) @ it["Rm"].T; return nw / np.maximum(np.linalg.norm(nw, axis=-1, keepdims=True), 1e-12)

    def pick(self, origin, direction):
        """ray (scene units, world) against the evaluated meshes. Returns None or dict(joint=index of the joint with the largest weight at the hit, w=(N,) weights there, hit=world point, normal, mesh, poly, dist).
        The weight at the hit is the inverse-distance mean of the weights of the hit polygon's vertices (the largest weight of the face, as asked)"""
        self.refresh_bvh(); best = None
        for k, it in enumerate(self.items):
            if it.get("skip", True): continue  # RV57 (finding A3)
            o = it["Mi"] @ np.append(np.asarray(origin, float), 1.0); d = it["Mi"][:3, :3] @ np.asarray(direction, float); nd = np.linalg.norm(d)
            r = it["bvh"].ray_cast(Vector(o[:3]), Vector(d / nd))
            if r[0] is None: continue
            hit_w = it["Mo"] @ np.append(np.array(r[0]), 1.0); dist = float(np.linalg.norm(hit_w[:3] - np.asarray(origin, float)))
            if best is None or dist < best["dist"]: best = dict(mesh=k, poly=int(r[2]), hit=hit_w[:3].copy(), dist=dist, local=np.array(r[0]))
        if best is None: return None
        it = self.items[best["mesh"]]; ob = bpy.data.objects[it["name"]]; me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        vs = list(me.polygons[best["poly"]].vertices); X = self.world_pts(it, vs); dd = np.linalg.norm(X - best["hit"], axis=1); wv = 1.0 / np.maximum(dd, 1e-6); wv /= wv.sum()
        w = (it["Wj"][vs] * wv[:, None]).sum(0); best["w"] = w; best["normal"] = self.world_nrm(it, vs).mean(0)
        best["joint"] = int(np.argmax(w)) if float(w.max()) > 0.05 else None
        return best

    def _static_of(self, j):
        """V58 (item 7): per mesh the corner vertex indices of the triangles of section j and the weight of j at them: depends on the weights only, built once per topology"""
        st = self._static.get(j)
        if st is None:
            st = []
            for k, it in enumerate(self.items):
                if it.get("skip", True): continue  # RV57 (finding A3)
                w = it["Wj"][:, j]; tri = it["tri"]; keep = w[tri].max(1) > SEC_THR; idx = tri[keep].ravel(); st.append((k, idx, w[idx].astype(np.float32)))
            self._static[j] = st
        return st

    def section(self, j, offset):
        """triangle soup of the section of joint j: (pos (M,3) float32 pushed `offset` along the normal, weight (M,) float32 of joint j at each corner). Cached until the next pose change"""
        self.refresh_geo(); key = (j, round(float(offset), 6))
        if key in self._sec: return self._sec[key]
        t0 = time.perf_counter(); P = []; W = []
        for k, idx, w in self._static_of(j):
            it = self.items[k]; P.append((self.world_pts(it, idx) + self.world_nrm(it, idx) * offset).astype(np.float32)); W.append(w)
        out = (np.concatenate(P) if P else np.zeros((0, 3), np.float32), np.concatenate(W) if W else np.zeros(0, np.float32))
        self._sec[key] = out; self.t_section_ms = (time.perf_counter() - t0) * 1e3; return out

    def data_bytes(self, j, offset):
        p, w = self.section(j, offset); return int(p.nbytes + w.nbytes + w.shape[0] * 4 * 4)   # position + vertex colour (RGBA float) as handed to the GPU


class SectionDraw:
    """V57 (A1): the GPU side. One batch per (joint, kind, strength, mesh stamp); built once, drawn many times. Needs a GL context (never created headless: the tests use stand-ins).
    V58 (item 7): the colour array of a section is built once per (joint, tint, strength, topology) and kept over pose changes; a pose change only recomputes the positions"""
    def __init__(self): self.cache = {}; self.colors = {}; self.shader = None; self.n_built = 0; self.n_drawn = 0

    def draw(self, skin, entries, strength, offset, gpu, batch_for_shader):
        """entries: [(joint index, tint rgb, base alpha)]. Called from a POST_VIEW draw handler"""
        import look   # V611 (B2): the sections use the same skin shader as the face areas: style, tightness and opacity props apply to them too
        if self.shader is None: self.shader = look.weight_shader()
        mvp = gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()
        skin.refresh_geo(); live = set(); live_ck = set()  # V65 (note 9): live_ck = the colour arrays in use  # V58 (item 7): no BVH in the draw path
        gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(False)
        try:
            for j, rgb, a0 in entries:
                key = (j, tuple(round(c, 3) for c in rgb), round(float(a0) * strength, 3), skin.stamp, round(float(offset), 6)); live.add(key); live_ck.add((j, key[1], key[2], skin.topo_stamp))
                b = self.cache.get(key)
                if b is None:
                    pos, w = skin.section(j, offset)
                    if len(w) == 0: self.cache[key] = False; continue
                    ck = (j, key[1], key[2], skin.topo_stamp); col = self.colors.get(ck)
                    if col is None:
                        col = np.empty((len(w), 4), np.float32); col[:, 0], col[:, 1], col[:, 2] = rgb; col[:, 3] = np.minimum(1.0, w)   # V611 (B2): the alpha is now the skin weight alone (smooth over the section border); the shader turns it into opacity, the strength goes in as a uniform
                        self.colors[ck] = col
                    b = batch_for_shader(self.shader, 'TRIS', {"pos": pos, "color": col}); self.cache[key] = b; self.n_built += 1
                if b is False: continue
                self.shader.bind(); look.set_style(self.shader, min(1.0, float(a0) * strength), 1.0, mvp, line=min(1.0, float(a0) * strength)); b.draw(self.shader); self.n_drawn += 1   # V611 (B2); V611 (S5): line= the same factor as the fill (hover fade, tint strength and gizmo opacity are in a0 * strength), it was full strength
        finally:
            gpu.state.depth_mask_set(True); gpu.state.blend_set('NONE'); gpu.state.depth_test_set('LESS_EQUAL')
        for k in [k for k in self.cache if k not in live]: del self.cache[k]       # old stamps and kinds are dropped
        for k in [k for k in self.colors if k not in live_ck]: del self.colors[k]  # V65 (note 9): was `k[3] != topo_stamp`; with a Gizmo opacity slider (and a theme colour) the strength / colour changes often, so arrays that are no longer used are dropped too (kept: only the ones of this draw)


def section_offset(R): return max(0.0015, 0.0011 * R.height_world)  # V57 (A1): "small depth offset": the section is pushed 1.5 mm (2 mm for a 1.75 m character) along the skin normal so that it never z-fights with the mesh


class TintFade:
    """V58 (item 11): alpha over time of the hover tint. The target is the hovered section (or None): its alpha rises in `t_in` s, every other section's falls in `t_out` s (a move to another section is a cross-fade;
    a move inside the same section changes nothing, the fade does not restart). t = 0 switches that direction off (instant). Pure function of (target, time): `update(target, now)` returns the dict joint -> alpha (0..1,
    quantised to eighths so the cached colour arrays are reused), `active()` says whether the alphas are still moving (a short timer runs only then)."""
    def __init__(self, t_in=0.12, t_out=0.18): self.t_in = t_in; self.t_out = t_out; self.alpha = {}; self.target = None; self.t_last = None

    def update(self, target, now):
        dt = 0.0 if self.t_last is None else max(0.0, now - self.t_last); self.t_last = now; self.target = target
        for j in list(self.alpha):
            if j != target: self.alpha[j] = max(0.0, self.alpha[j] - (dt / self.t_out if self.t_out > 0 else 1.0))
            if self.alpha[j] <= 0.0 and j != target: del self.alpha[j]
        if target is not None: self.alpha[target] = min(1.0, self.alpha.get(target, 0.0) + (dt / self.t_in if self.t_in > 0 else 1.0))
        return {j: round(a * 8) / 8.0 for j, a in self.alpha.items() if round(a * 8) > 0}

    def active(self): return any((a < 1.0 if j == self.target else True) for j, a in self.alpha.items())


def section_entries(core, hover_joint, dragging=None, strength=0.6, fade=None):
    """V57 (A1): what the overlay draws: hovered section (yellow), dragged section (orange), faint tint of every section that is held (red pin, blue lock). [(joint index, rgb, base alpha)]
    V58 (item 11): `fade` = dict joint -> alpha of TintFade: the hovered section and the ones that are fading out are drawn with their alpha"""
    S = core.R.S; out = []
    import v611a_mirror as MIR_; mir_ = MIR_.on()   # V611 (A5): with Mirror on the partner section is tinted like the one under the mouse
    if dragging is not None: return [(dragging, DRAG_TINT, 0.85)] + ([(MIR_.partner(core, dragging), DRAG_TINT, 0.85)] if mir_ and MIR_.partner(core, dragging) is not None else [])  # V58 (item 7): during a drag only the dragged section is drawn (the faint pin / lock tints of the others were rebuilt at every move: 5 sections per redraw); V611 (A5): and its partner
    for jn, st in core.pins.items():
        j = S.idx.get(jn)
        if j is None: continue
        if st["stop"] or st["lrot"]: out.append((j, LOCK_TINT, 0.30))
        if st["loc"] is not None or st["rot"] is not None: out.append((j, PIN_TINT, 0.30))
    if fade is not None:
        for j, a in fade.items():
            out.append((j, HOVER_TINT, HOVER_ALPHA * a))  # V65 (note 8): peak from HOVER_ALPHA
            if mir_ and MIR_.partner(core, j) is not None: out.append((MIR_.partner(core, j), HOVER_TINT, HOVER_ALPHA * a))  # V611 (A5): the partner section lights up too
    elif hover_joint is not None: out.append((hover_joint, HOVER_TINT, HOVER_ALPHA))  # V65 (note 8)
    if mir_ and fade is None and hover_joint is not None and MIR_.partner(core, hover_joint) is not None: out.append((MIR_.partner(core, hover_joint), HOVER_TINT, HOVER_ALPHA))  # V611 (A5)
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


def plan_surface(S, Pw, J, hit, mode="auto", grab_ok=False):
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
    if mode in (("trackball",) if grab_ok else ("auto", "trackball")) and not branching and _branch_below(S, main) and not SCREEN_ROT[0]:  # V63 (item 1): with the screen rotation a lower spine bone turns about the view axis like every other bone (its section is a rotate, not a pull of the joint above)  #  # V58 (item 1): with the kit's grab point the lower spine "auto" drag no longer needs the stop-gap (to be confirmed by the pop test)
        return dict(kind="child", dj=main, main=main)  # RV57 (finding A4): a lower spine section (single child, the chest above it) turned by swing / trackball made the kit over-turn the chest (48 deg in one frame while the section turned 7.5): hands thrown 264-654 mm in one frame in 10 of 12 Rigify and 9 of 12 Mixamo drags. Until kit v6 it is the old drag of the joint above; Ctrl (twist) still turns it
    return dict(kind="rot", dj=J, main=main, lever=lever_child(S, J))


class SurfaceGrab:
    """V57 (A2): the point the animator holds. Everything in scene units, in the solver's frame (rig frame + the press offset of the joint). J = the joint whose section it is, dj = the joint the kit drags,
    P0 = the grabbed point at press (lies on the plane the mouse moves in), a0 = P0 - J, W0 / Jpos / Cpos = orientation and positions at press."""
    def __init__(self, R, pose0, J, P0_solver, view_dir, plan, eye=None):  # V63 (item 1): eye = the camera position in the solver frame (None: orthographic view)
        S = R.S; self.R = R; self.J = J; self.view = np.asarray(view_dir, float) / np.linalg.norm(view_dir); self.kind = plan["kind"]; self.dj = plan["dj"]
        self.Jpos = R.to_world(pose0.P[J]); self.W0 = pose0.W[J].copy(); self.P0 = np.asarray(P0_solver, float); self.a0 = self.P0 - self.Jpos
        self.axis = self.W0 @ S.Q[J][:, 1]; self.axis = self.axis / np.linalg.norm(self.axis); self.H = R.height_world
        self.lever = plan.get("lever") if self.kind == "rot" else None; self.Cj = self.dj if self.kind != "rot" else self.lever      # Cj: the child whose place follows the rotation
        self.Cpos = R.to_world(pose0.P[self.Cj]) if self.Cj is not None else None; self.last = None
        self.Toff = np.zeros(3)  # RV57 (finding A2): mouse point minus held point at the last mode switch (zero until a switch)
        self.eye = None if eye is None else np.asarray(eye, float); self.rs = None  # V63 (item 1): camera position; the screen sweep state (see _sweep)
        self.dead = None  # RV63 (finding 13): dead zone radius in scene units on the drag plane (set by the window from ROT_DEAD_PX); None = ROT_DEAD x character height

    def rebase(self, W_now, Rm, T_now=None):
        """the mode changed during the drag: the held point is where the last target put it, the mouse start is that point (no jump)"""
        self.W0 = W_now.copy(); self.a0 = Rm @ self.a0; self.axis = Rm @ self.axis
        if self.Cpos is not None: self.Cpos = self.Jpos + Rm @ (self.Cpos - self.Jpos)
        self.P0 = self.Jpos + self.a0
        self.rs = None  # V63 (item 1): the sweep starts again from the mouse where it is now
        if T_now is not None: self.Toff = np.asarray(T_now, float) - self.P0  # RV57 (finding A2): after a turn the mouse is not on the held point (auto: the point lies on a sphere, the mouse on the drag plane); measured from P0 the next target turned the section again (22-770 mm jump with the mouse still). Now the mouse point at the switch maps onto the held point


def _screen_basis(view):  # V63 (item 1)
    """two unit vectors e1, e2 in the plane across the view, e1 x e2 = -view. RV63 (finding 12): the builder's text said "e1 to the right, e2 up"; the maths is e1 = world up (Z) projected into the plane (screen UP for an upright camera), e2 = -right (screen LEFT); the pair is right handed about -view, so the angle atan2(u.e2, u.e1) grows COUNTER clockwise on the screen from the vertical, and a counter clockwise turn on the screen is a positive turn about -view. The sign convention was right, only the description was wrong"""
    v = np.asarray(view, float); n = -v / np.linalg.norm(v); a = np.array([0.0, 0.0, 1.0])
    if abs(a @ n) > 0.98: a = np.array([0.0, 1.0, 0.0])
    e1 = a - (a @ n) * n; e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1); return e1, e2


def _pivot_on_plane(g):  # V63 (item 1)
    """where the pivot (joint J) is seen on the drag plane (the plane through the held point across the view): the line from the eye through J, or straight along the view for an orthographic camera"""
    v = g.view; J = g.Jpos
    if g.eye is None: return J - v * float((J - g.P0) @ v)
    d = J - g.eye; den = float(d @ v)
    if abs(den) < 1e-9: return J - v * float((J - g.P0) @ v)
    return g.eye + d * (float((g.P0 - g.eye) @ v) / den)


def _sweep(g, Tm):  # V63 (item 1)
    """the angle (radians, counter clockwise on the screen, unwrapped) that the mouse point Tm has swept around the pivot since the first sample outside the dead zone. State in g.rs: last = the angle of the previous sample, acc = the sum.
    Inside the dead zone (ROT_DEAD character heights around the pivot) nothing changes and the next sample outside takes up where the sweep was: no jump, however the mouse crosses the middle."""
    e1, e2 = _screen_basis(g.view); u = np.asarray(Tm, float) - _pivot_on_plane(g); r = float(np.linalg.norm(u)); th = math.atan2(float(u @ e2), float(u @ e1))
    if g.rs is None: g.rs = dict(last=None, acc=0.0, T0=np.array(Tm, float))   # T0: the mouse point of the first sample: every turn is measured from there, so a press (on the dot or on the skin) without a move turns nothing
    st = g.rs
    if r < (ROT_DEAD * g.H if g.dead is None else g.dead): st["last"] = None; return st["acc"]  # RV63 (finding 13): g.dead = ROT_DEAD_PX pixels on the drag plane
    if st["last"] is not None:
        d = th - st["last"]; d = (d + math.pi) % (2 * math.pi) - math.pi; st["acc"] += d
    st["last"] = th; return st["acc"]


def _screen_rotate(g, Tm):  # V63 (item 1)
    """Ctrl: the section turns about the view axis through its pivot J by the angle the mouse sweeps around the pivot on the screen (clockwise mouse = clockwise bone, like R in Blender)"""
    acc = float(np.clip(_sweep(g, Tm), -MAX_ANGLE, MAX_ANGLE)); return acc, _rot_axis_angle(-np.asarray(g.view, float), acc)


def _screen_twist(g, Tm):  # V63 (item 1)
    """Alt: the turn about the bone's own axis. Across the view: the near side of the bone follows the mouse (mouse travel across the bone on the screen / radius), the same from every side. Along the view (the bone points at the camera): the bone
    turns like the mouse sweeps around it, clockwise = clockwise. The two blend with sin^2 / cos^2 of the angle between bone and view"""
    v = np.asarray(g.view, float); v = v / np.linalg.norm(v); ax = g.axis; c = float(ax @ v); sd = np.cross(v, ax)
    ap = g.a0 - (g.a0 @ ax) * ax; rho = max(float(np.linalg.norm(ap)), TWIST_RHO_MIN * g.H)
    sw = _sweep(g, Tm); mv = np.asarray(Tm, float) - g.rs["T0"]
    th1 = float(np.sqrt(max(1.0 - c * c, 0.0))) * float(mv @ sd) / rho; th2 = -sw * (1.0 if c >= 0 else -1.0)
    ang = float(np.clip(th1 + c * c * th2, -MAX_ANGLE, MAX_ANGLE)); return ang, _rot_axis_angle(ax, ang)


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
    if SCREEN_ROT[0] and g.kind == "rot" and mode in ("twist", "trackball"):  # V63 (item 1): the screen-true mappings
        ang, Rm = (_screen_twist(g, T) if mode == "twist" else _screen_rotate(g, T))
        pin = None if g.Cpos is None else (g.Cj, g.Jpos + Rm @ (g.Cpos - g.Jpos))
        return dict(dj=g.dj, target=g.Jpos.copy(), rot=(g.J, Rm @ g.W0), pin=pin, angle_deg=math.degrees(ang), mode=mode, Rm=Rm)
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
    return []  # V59 (item 3): the contact keys are the truth and are read by puppet_v59; the ranges handed to the v5.8 hold code are made from them for one call and must not be re-read from the old puppet_pin_ properties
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
            hit = sorted([r for r in old if ov(r) >= 0], key=lambda r: r["a"]) or ([max(old, key=ov)] if old else [])
            src = hit[0] if hit else None   # V58 (item 4): the FIRST range that the new interval covers gives the place (v5.7 took the biggest overlap: joining two ranges moved a foot 290 mm without a word)
            if src is None: continue
            if len(hit) > 1 and any(r["loc"] is not None and src["loc"] is not None and float(np.linalg.norm(core.R.to_world(r["loc"]) - core.R.to_world(src["loc"]))) * 1000.0 > 1.0 for r in hit[1:]):
                core.edit_note = "%s: the ranges %s were joined: it keeps the place of the first one (%s), the other place was dropped" % (short_(jn), " and ".join(range_text(r) for r in hit), range_text(hit[0])); core.say(core.edit_note)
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
    return [(fc, ow) for fc, ow in all_fcurves(core.R.ob) if fc.data_path.startswith("pose.bones[") and '["contact' not in fc.data_path]  # V59 (item 2): the contact keys are not rig controls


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
    ob = core.R.ob; removed = restored = cr = 0; kept = 0; kept_list = []
    for rk in ([rec_key] if rec_key else [EK_KEY, BAKE_KEY, IK_KEY]):  # V58 (item 3): last in, first out
        txt = ob.get(rk)
        if not txt: continue
        rec = json.loads(txt); by = {"%s|%d" % (fc.data_path, fc.array_index): (fc, ow) for fc, ow in rig_fcurves(core)}
        for key, frames in rec["baked"].items():
            if key not in by: continue
            fc, ow = by[key]; orig = rec["orig"].get(key, {})
            for fr_ in sorted(int(x) for x in frames):
                pt = next((k for k in fc.keyframe_points if abs(k.co.x - fr_) < 1e-4), None)
                bv = frames[str(fr_)] if isinstance(frames, dict) else None
                if pt is not None and isinstance(bv, list) and abs(pt.co.y - bv[1]) > 1e-6: kept += 1; kept_list.append((key, fr_)); continue   # RV57 (finding B2): the animator changed this key after the bake (edited it or keyed over it): it is his now, Remove leaves it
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
    return dict(removed=removed, restored=restored, curves_removed=cr, kept_edited=kept, kept_list=kept_list)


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


def last_key(core):  # V58 (item 3)
    m = 0
    for fc, _ in rig_fcurves(core):
        for k in fc.keyframe_points: m = max(m, int(round(k.co.x)))
    return m


def eff_b(core, r): return r["b"] if r["b"] is not None else max(r["a"], last_key(core))  # V58 (item 3): the last frame of a range (an open ended one runs to the last key of the rig)


def _ease(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)


def plan_frames(core, joints, mode, blend, step=1):
    """V58 (item 3): {frame: weight} of the frames a hold touches. weight 1 = solved with the pins (the ranges: every frame for BAKE, the two ends for ENDKEYS), 0 = an anchor that keeps the animation (written as the animation's own value),
    in between = blend zone (BAKE only): `blend` frames before a and after b, eased from the anchor (frame a - blend, b + blend) to the range. Nothing outside range +- blend is touched"""
    fs0 = bpy.context.scene.frame_start; plan = {}
    for jn in joints:
        for r in core.tracks.get(jn, []):
            a = r["a"]; b = eff_b(core, r)
            if mode == "BAKE":
                fr = list(range(a, b + 1, max(1, int(step))))
                if fr[-1] != b: fr.append(b)
            else: fr = sorted({a, b})
            for f in fr: plan[f] = 1.0
            for k in range(int(blend)):
                if mode != "BAKE" and k > 0: break
                w = k / blend   # linear: the smallest largest-step for a given number of frames (a smoothstep peaks 1.5 times higher)
                for f in (a - blend + k, b + blend - k):
                    if f >= fs0 and (f < a or f > b): plan[f] = max(plan.get(f, 0.0), w)
    return plan


def pins_for_frame(core, f, joints, blend):
    """V58 (item 3): the pins and locks the solve at frame f holds: the range of each joint that contains f, or that f is within `blend` frames of (the blend zone is solved with the same plant)"""
    out = {}
    for jn in joints:
        for r in core.tracks.get(jn, []):
            if r["a"] - blend <= f <= eff_b(core, r) + blend: out[jn] = _state_of(r); break
    return out


def _lerp_snap(a, b, w):
    """blend two control snapshots tuples (location, quaternion, euler, axis angle, scale): linear, the quaternion normalised (and sign aligned)"""
    out = []
    for i, (ta, tb) in enumerate(zip(a, b)):
        ta = np.asarray(ta, float); tb = np.asarray(tb, float)
        if i == 1 and float(ta @ tb) < 0: tb = -tb
        v = ta * (1 - w) + tb * w
        if i == 1: v = v / max(np.linalg.norm(v), 1e-12)
        out.append(tuple(float(x) for x in v))
    return tuple(out)


def _has_key(pre, ctrl, f):
    tag = 'pose.bones["%s"].' % ctrl
    return any(tag in k and str(int(f)) in fr for k, fr in pre["keys"].items())


def bake_pins(core, joints=None, mode="BAKE", blend=4, step=1, rec_key=None, key_type='GENERATED', progress=None):
    """V58 (item 3): the bake and the end keys of a holder, one function. mode BAKE: solve the puppet on every frame of the ranges (and the blend zones) and key the controls it changes; mode ENDKEYS: solve only the first and last
    frame of each range and key those, plus the anchors. Both write the animation's own value as an anchor at range -+ blend (no change outside) and blend the zone between anchor and range. Keys are ordinary keys of type GENERATED.
    progress(done, total) is called per solved frame and returns False to cancel (the rig is restored). Returns dict(frames, ms_per_frame, controls, keys_inserted, ...)"""
    import puppet_window as PW
    R = core.R; sc = bpy.context.scene; f0 = sc.frame_current; t_all = time.perf_counter(); rec_key = rec_key or (BAKE_KEY if mode == "BAKE" else EK_KEY)
    joints = [j for j in (joints if joints is not None else list(core.tracks)) if j in core.tracks]
    if not joints: return dict(error="no pin has a frame range (switch a pin on with Auto key on)")
    plan = plan_frames(core, joints, mode, blend, step); frames = sorted(plan); read_keys(core)
    items = R.plan(core.mode); controls = [it[0] for it in items]
    static = {c: [list(x) for x in v] for c, v in R.snapshot(controls).items() if not isinstance(c, tuple)}  # RV57 (finding B1): channel values before the bake (the un-keyed ones are what Remove must give back)
    anim = {}
    for f in frames: sc.frame_set(f); R.rebind(); anim[f] = R.snapshot(controls)
    pre = snapshot_curves(core, frames)
    held = core.pins; mem0 = core.mem; solved = {}; changed = set(); per = []; slip = {}; todo = [f for f in frames if plan[f] > 0.0]; cancelled = False
    try:
        for n_, f in enumerate(todo):
            if progress is not None and progress(n_, len(todo)) is False: cancelled = True; break
            t0 = time.perf_counter(); sc.frame_set(f); R.rebind(); R.restore(anim[f])
            core.pins = pins_for_frame(core, f, joints, blend); core.mem = None; core.dirty = True
            if not core.pins: solved[f] = anim[f]; continue
            pose, its, ctrls, key, fm = core.get_pose(); jd = pick_bake_joint(core)
            d = PW.Drag(core, jd, pose, its, ctrls, key, fm); core.drag = d
            d.sess.w57_vec = np.array([0.0, 0.0, 1.0]); d.sess._dirty = True   # a virtual travel of 1 m: the kit's 'a press that did not move writes nothing' rule must not discard the solve
            d.move(R.to_world(d.pose0.P[jd])); settle_all(d)
            d.finish(False, f); core.end_drag(); R.pending_key_filter = None
            solved[f] = R.snapshot(controls); changed |= set(R.changed) | set(c for c in controls if _differs(anim[f].get(c), solved[f].get(c)))
            for jn, st in core.pins.items():
                if st["loc"] is not None and plan[f] >= 1.0:
                    j = R.S.idx[jn]; slip[jn] = max(slip.get(jn, 0.0), float(np.linalg.norm(R.to_world(R.joint_world()[0][j]) - R.to_world(st["loc"])) * 1e3))
            per.append((time.perf_counter() - t0) * 1e3)
    finally:
        core.pins = held; core.mem = mem0
    if cancelled:  # Esc: the rig is exactly as before (nothing was keyed yet)
        sc.frame_set(f0); R.rebind(); R.restore(static_to_snap(static)); R.vl.update(); core.dirty = True
        return dict(cancelled=True, frames=[], controls=[], keys_inserted=0, ms_per_frame=0.0)
    def value(f, c):
        w = plan[f]; a_ = anim[f][c]
        if w <= 0.0 or f not in solved: return a_
        return solved[f][c] if w >= 1.0 else _lerp_snap(a_, solved[f][c], w)
    ctl = sorted(changed, key=lambda c: controls.index(c)) if changed else []; n = 0
    anch = [f for f in frames if plan[f] <= 0.0]; sl = anchor_slopes(core, ctl, anch) if anch else {}
    for f in frames:
        if not ctl: break
        cf = [c for c in ctl if not (plan[f] <= 0.0 and _has_key(pre, c, f))]   # an anchor does not replace the animator's own key
        if not cf: continue
        R.restore({c: value(f, c) for c in cf}); R.pending_key_filter = None
        n += R.key_controls(cf, f, key_type=key_type, switch_props=False)
    if sl: set_anchor_handles(core, sl, set(anch))
    sc.frame_set(f0); R.rebind(); R.vl.update()
    baked = {}
    for fc, _ in rig_fcurves(core):
        key = "%s|%d" % (fc.data_path, fc.array_index); fl = []
        for k in fc.keyframe_points:
            fr_ = int(round(k.co.x))
            if fr_ in plan and abs(k.co.x - fr_) < 1e-4 and (k.type == key_type or str(fr_) in pre["keys"].get(key, {})):
                if k.type != key_type: k.type = key_type                         # an original key the bake replaced: marked as baked too (the removal puts its old value and type back)
                fl.append((str(fr_), float(k.co.y)))
        if fl: baked[key] = {x: ["b", y] for x, y in fl}  # RV57 (finding B2): the baked value is kept, so that Remove can tell a key the animator changed afterwards
    core.R.ob[rec_key] = json.dumps(dict(frames=frames, curves=pre["curves"], orig=pre["keys"], baked=baked, controls=ctl, step=int(step), mode=mode, blend=int(blend), static={c: static[c] for c in ctl if c in static}))
    core.wp = tuple(a.copy() for a in R.joint_world()); core.dirty = True; core.check_due = True; core.save_pins()
    return dict(frames=frames, solved_frames=len(todo), ms_per_frame=float(np.mean(per)) if per else 0.0, ms_total=(time.perf_counter() - t_all) * 1e3, controls=ctl, keys_inserted=n, fcurve_keys=sum(len(v) for v in baked.values()), fcurves_touched=len(baked), pin_slip_mm=slip, step=int(step), mode=mode, blend=int(blend))


def anchor_slopes(core, ctrls, frames):
    """V58 (item 3): the slope of every curve of the controls at the anchor frames, before any key is written (an anchor key must not bend the animation outside range +- blend)"""
    out = {}
    for fc, _ in rig_fcurves(core):
        if any(('pose.bones["%s"].' % c) in fc.data_path for c in ctrls) and len(fc.keyframe_points) > 0:
            out["%s|%d" % (fc.data_path, fc.array_index)] = {f: (fc.evaluate(f + 0.01) - fc.evaluate(f - 0.01)) / 0.02 for f in frames}
    return out


def set_anchor_handles(core, sl, frames):
    """V58 (item 3): the anchor keys we wrote get the slope the animation had there (free handles, a third of the way to the neighbour keys), so the animation outside range +- blend stays where it was (a new key with automatic handles bent it by up to 17 mm)"""
    for fc, _ in rig_fcurves(core):
        key = "%s|%d" % (fc.data_path, fc.array_index)
        if key not in sl: continue
        pts = sorted(fc.keyframe_points, key=lambda k: k.co.x)
        for i, k in enumerate(pts):
            f = int(round(k.co.x))
            if f in frames and f in sl[key] and k.type == 'GENERATED' and abs(k.co.x - f) < 1e-4:
                xp = pts[i - 1].co.x if i > 0 else f - 3.0; xn = pts[i + 1].co.x if i + 1 < len(pts) else f + 3.0; dl = max((f - xp) / 3.0, 0.1); dr = max((xn - f) / 3.0, 0.1); sv = sl[key][f]
                k.handle_left_type = 'FREE'; k.handle_right_type = 'FREE'; k.handle_left = (f - dl, k.co.y - sv * dl); k.handle_right = (f + dr, k.co.y + sv * dr)
        fc.update()


def static_to_snap(static): return {c: tuple(tuple(x) for x in v) for c, v in static.items()}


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


def hold_with_ik(core, jn, blend=4):
    """method 1: the rig's own IK control of the limb whose IK target is joint jn. Only when the limb is in IK over every range (never switches IK / FK). Per range: two keys on the IK control at the pinned place (the first one
    CONSTANT: the control holds until the second), the keys of that control inside the range are removed. V58 (item 3): plus an anchor key with the animation's own value `blend` frames before and after the range, so that the
    control blends in and out (nothing changes outside range +- blend). Returns (ok, message, info)"""
    R = core.R; ln = ik_limb_of(core, jn)
    if ln is None: return False, "%s: the map knows no IK control for it" % short_(jn), {}
    sc = bpy.context.scene; f0 = sc.frame_current; lm = R.limbs[ln]; ctrl = lm["ik"]["target"]["control"]; fs0 = sc.frame_start
    bad = ik_scan(core, jn)
    if bad is not None: return False, "%s: this limb is in FK at frame %d: switch it to IK to hold without extra keys" % (short_(jn), bad), {}
    out = dict(ctrl=ctrl, ranges=[]); frames_all = []; anchors = {}
    for r in core.tracks[jn]:
        b = eff_b(core, r); frames_all += list(range(r["a"], b + 1))
        for f in (r["a"] - blend, b + blend):
            if blend > 0 and f >= fs0 and (f < r["a"] or f > b): frames_all.append(f); anchors[f] = None
    for f in anchors: sc.frame_set(f); R.rebind(); anchors[f] = R.snapshot([ctrl])[ctrl]   # the animation's own value there, before anything is changed
    sl = anchor_slopes(core, [ctrl], list(anchors)) if anchors else {}
    pre = snapshot_curves(core, frames_all); pre_c = pre["curves"]; held = core.pins; baked = {}
    try:
        for r in core.tracks[jn]:
            b = eff_b(core, r)
            sc.frame_set(r["a"]); R.rebind(); core.pins = {}; apply_frame(core, r["a"]); core.pins = {k: v for k, v in core.pins.items() if k in core.tracks}; core.mem = None
            snap = _solve_frame(core, r["a"]); val = {ctrl: snap[ctrl]}
            for fc, ow in rig_fcurves(core):                                     # the control's own keys inside the range go (recorded; "Remove baked keys" puts them back)
                if ('pose.bones["%s"].' % ctrl) in fc.data_path:
                    for x_ in [k.co.x for k in fc.keyframe_points if r["a"] <= k.co.x <= b]:  # V58 (item 3): the points are looked up again after every removal (a removal invalidated the other references: "Keyframe not in F-Curve")
                        k_ = next((k for k in fc.keyframe_points if abs(k.co.x - x_) < 1e-6), None)
                        if k_ is not None: fc.keyframe_points.remove(k_)
            for f in (r["a"], b):
                sc.frame_set(f); R.rebind(); R.restore(val); R.pending_key_filter = None; R.key_controls([ctrl], f, key_type='GENERATED', switch_props=False)
            for fc, _ in rig_fcurves(core):
                if ('pose.bones["%s"].' % ctrl) in fc.data_path:
                    for k in fc.keyframe_points:
                        if abs(k.co.x - r["a"]) < 1e-4: k.interpolation = 'CONSTANT'
                    fc.update()
            out["ranges"].append((r["a"], b))
        for f, v in anchors.items():
            if _has_key(pre, ctrl, f): continue
            sc.frame_set(f); R.rebind(); R.restore({ctrl: v}); R.pending_key_filter = None; R.key_controls([ctrl], f, key_type='GENERATED', switch_props=False)
    finally: core.pins = held; core.save_pins()
    if sl: set_anchor_handles(core, sl, set(anchors))
    for fc, _ in rig_fcurves(core):
        key = "%s|%d" % (fc.data_path, fc.array_index)
        if ('pose.bones["%s"].' % ctrl) in fc.data_path:
            fl = set(str(int(round(k.co.x))) for k in fc.keyframe_points if k.type == 'GENERATED') | set(pre["keys"].get(key, {}))
            if fl: baked[key] = {x: 1 for x in fl}
    prev = json.loads(core.R.ob[IK_KEY]) if core.R.ob.get(IK_KEY) else dict(curves=pre_c, orig={}, baked={})
    for k_, v_ in pre["keys"].items():
        for f_, d_ in v_.items(): prev["orig"].setdefault(k_, {}).setdefault(f_, d_)
    prev["baked"].update(baked); core.R.ob[IK_KEY] = json.dumps(prev)
    sc.frame_set(f0); R.rebind(); R.vl.update()
    return True, "%s: held by the rig's IK control %s (two keys per range)" % (short_(jn), ctrl), out


def ik_scan(core, jn):
    """V58 (item 3): None when the limb of jn is in IK on every frame of every range, else the first frame where it is not (RV57 finding B5: every frame)"""
    R = core.R; ln = ik_limb_of(core, jn); sc = bpy.context.scene; f0 = sc.frame_current
    try:
        for r in core.tracks.get(jn, []):
            for f in range(r["a"], eff_b(core, r) + 1):
                sc.frame_set(f); R.rebind()
                if R.limb_mode_found(ln) != "ik": return f
    finally: sc.frame_set(f0); R.rebind()
    return None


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
            c = R.pb[bname].constraints[cname]; dp = 'pose.bones["%s"].constraints["%s"].influence' % (bname, cname); pts = [(a - 1, 0.0), (a, 1.0)]  # V58 (item 3): the FK end keys (see bake_pins mode ENDKEYS) carry the blend in and out: the influence switches at the range ends (ramp 0)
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


# ======================================================================================================================================================
# V58 (item 3): holds are OFFERED, one per joint, and recorded with the pins (core.holds); apply_all() rebuilds every hold from scratch (last in, first out removal, then the three methods in a fixed order)
# ======================================================================================================================================================
def range_sig(core, jn):
    """what a hold of joint jn depends on: every range (first, last frame, held place in mm, flags). A hold whose signature differs from the ranges now is out of date"""
    out = []
    for r in core.tracks.get(jn, []):
        out.append([int(r["a"]), None if r["b"] is None else int(r["b"]), None if r["loc"] is None else [round(float(x) * 1000.0, 1) for x in core.R.to_world(r["loc"])],
                    None if r["rot"] is None else [round(float(x), 3) for x in np.asarray(r["rot"]).ravel()], bool(r["stop"]), bool(r["lrot"])])
    return out


def limb_word(core, jn):
    for ln, lm in core.R.limbs.items():
        if jn in lm["joints"]: return ln.split("_")[0], ln
    return "chain", None


def pretty(jn):
    n = jn.split(":")[-1].replace("mixamorig", "").replace("_", " ").replace(".", " ")
    return n.strip()


def classify(core, jn):
    """V58 (item 3): what can hold joint jn over its ranges. kind: "locks" (only locks: nothing to hold), "ik" (the rig's IK, limb in IK all the time), "fk" (the limb has rig IK but is in FK at frame `frame`), "noik" (no rig IK)
    plus the word of the limb for the sidebar text and whether holders are blocked (and why)"""
    word, ln = limb_word(core, jn); rs = core.tracks.get(jn, [])
    out = dict(word=word, limb=ln, blocked=holders_blocked(core), chain=free_chain_len(core, jn)); out["recommend"] = "BAKE" if out["chain"] >= 4 else "HOLDER"  # V58 (item 12e): a long chain: Blender's IK chooses its own bend between the keys (tentacle middle up to 207 mm from the posed shape), a bake keeps the shape
    if out["blocked"] is None and jn in core.R.S.idx and tip_bone(core.R, core.R.S.idx[jn]) is None: out["blocked"] = "no bone of the rig ends at this joint"  # V58 (item 3): found out before the offer, not when the button is pressed
    if not any(r["loc"] is not None or r["rot"] is not None for r in rs): out["kind"] = "locks"; return out
    if ik_limb_of(core, jn) is None: out["kind"] = "noik"; return out
    bad = ik_scan(core, jn)
    out["kind"] = "ik" if bad is None else "fk"; out["frame"] = bad
    return out


def free_chain_len(core, jn):
    """V58 (item 12e): bones from the tip bone of joint jn up to the next pinned joint, a branch point or the chain root (no cap): 2 for a leg or an arm, 12 for the tentacle"""
    R = core.R; tip = tip_bone(R, R.S.idx[jn]) if jn in R.S.idx else None
    if tip is None: return 0
    held = set(R.org[R.S.idx[k]] for k in set(core.pins) | set(core.tracks) if k != jn and k in R.S.idx); n = 1; b = R.bones[tip]
    while n < 40:
        p = b.parent
        if p is None or b.name in held or len(p.children) > 1: break
        n += 1; b = p
    return n


def remove_all(core):
    """take back everything the holds added, in the reverse order they were added: holders and their end keys, the bake, the IK keys"""
    r1 = remove_baked(core, EK_KEY); h = remove_holders(core); r2 = remove_baked(core, BAKE_KEY); r3 = remove_baked(core, IK_KEY)
    kl = r1["kept_list"] + r2["kept_list"] + r3["kept_list"]
    return dict(kept_edited=len(kl), kept_list=kl, removed=r1["removed"] + r2["removed"] + r3["removed"], restored=r1["restored"] + r2["restored"] + r3["restored"], curves_removed=r1["curves_removed"] + r2["curves_removed"] + r3["curves_removed"], holders=h)


def apply_all(core, blend=4, step=1, progress=None):
    """rebuild every hold in core.holds ({joint: dict(method IK|HOLDER|BAKE)}): remove all, then IK -> bake -> end keys + holders. A joint whose method cannot be applied is dropped with the reason in the report.
    Returns dict(per={joint: (method, message)}, bake, endkeys, holders)"""
    methods = {jn: h["method"] for jn, h in core.holds.items() if jn in core.tracks}; rm = remove_all(core); per = {}; rep = dict(per=per, removed=rm, bake=None, endkeys=None, holders=None)
    for jn in [j for j, m in methods.items() if m == "IK"]:
        ok, msg, _ = hold_with_ik(core, jn, blend)
        if ok: per[jn] = ("IK", msg)
        else: per[jn] = ("none", msg); methods.pop(jn)
    bj = [j for j, m in methods.items() if m == "BAKE"]
    if bj:
        rep["bake"] = br = bake_pins(core, bj, "BAKE", blend, step, progress=progress)
        if br.get("cancelled"): rep["cancelled"] = True; methods = {}; remove_all(core)
        else:
            for jn in bj: per[jn] = ("BAKE", "%s: baked %d frames" % (pretty(jn), len(br.get("frames", []))))
    hj = [j for j, m in methods.items() if m == "HOLDER"]
    if hj and not rep.get("cancelled"):
        why = holders_blocked(core)
        if why:
            for jn in hj: per[jn] = ("none", "%s: no holder: %s" % (pretty(jn), why)); methods.pop(jn)
        else:
            rep["endkeys"] = ek = bake_pins(core, hj, "ENDKEYS", blend, 1, progress=progress)
            if ek.get("cancelled"): rep["cancelled"] = True; methods = {}; remove_all(core)
            else:
                rep["holders"] = hr = add_holders(core, hj, ramp=0)
                for jn, bone, n, en in hr["added"]: per[jn] = ("HOLDER", "%s: holder %s, IK constraint on %s (chain of %d)" % (pretty(jn), en, bone, n))
                for jn, why2 in hr["skipped"]: per[jn] = ("none", "%s: no holder: %s" % (pretty(jn), why2)); methods.pop(jn, None)
                for jn, (mm_, f_) in holder_miss(core, [x[0] for x in hr["added"]]).items():
                    if mm_ > 2.0: per[jn] = ("HOLDER", per[jn][1] + " - it misses by %.0f mm at frame %d (its chain cannot reach): use Bake instead" % (mm_, f_))
    core.holds = {jn: dict(method=m, sig=range_sig(core, jn), blend=int(blend)) for jn, m in methods.items()}; core.save_pins()
    return rep


def hold_state(core, jn):
    """"none" | "held" | "stale" (the ranges or the held place changed since the hold was made)"""
    h = core.holds.get(jn)
    if h is None: return "none"
    return "held" if (h["sig"] == range_sig(core, jn) and not h.get("dirty")) else "stale"  # V58 (item 12): a drag of the tool inside the held frames (dirty) makes it out of date too


def hold_info(core, jn):
    """V58 (item 12): what a hold of jn added, for the sidebar text: dict(method, n_keys, n_bones, a, b, bones, empty, constraint_bones) (empty strings / zero when it does not apply)"""
    h = core.holds.get(jn)
    if h is None: return None
    ob = core.R.ob; out = dict(method=h["method"], n_keys=0, n_bones=0, a=None, b=None, empty="", chain=[], tip="")
    keys = {"IK": IK_KEY, "BAKE": BAKE_KEY, "HOLDER": EK_KEY}[h["method"]]
    if ob.get(keys):
        rec = json.loads(ob[keys]); fr = rec.get("frames") or []
        out.update(n_keys=sum(len(v) for v in rec["baked"].values()), n_bones=len(set(k.split('"')[1] for k in rec["baked"] if k.startswith("pose.bones["))), a=min(fr) if fr else None, b=max(fr) if fr else None)
    if h["method"] == "HOLDER" and ob.get(HOLD_KEY):
        ent = json.loads(ob[HOLD_KEY])["joints"].get(jn)
        if ent: out.update(empty=ent["empty"], chain=ent["chain"], tip=ent["bone"])
    return out


def hold_text(core, jn):
    """V58 (item 12a): the one-line state of the pin range of jn, in words"""
    st = hold_state(core, jn)
    if st == "none": return "Not held yet"
    i = hold_info(core, jn); h = core.holds[jn]
    if st == "stale": return "Out of date: the pose or range changed since"
    if h["method"] == "IK": return "Held by the rig's IK"
    if h["method"] == "HOLDER": return "Held by a holder (%d constraint%s + 1 target added)" % (1 + (1 if any(r["rot"] is not None for r in core.tracks.get(jn, [])) else 0), "s" if any(r["rot"] is not None for r in core.tracks.get(jn, [])) else "")
    return "Baked (%d keys on frames %s-%s)" % (i["n_keys"], i["a"], i["b"])


def what_happened(core, jn):
    """V58 (item 12b): three lines under a hold, plain words"""
    h = core.holds.get(jn); i = hold_info(core, jn)
    if h is None or i is None: return []
    rs = core.tracks.get(jn, []); fr = "%d-%d" % (rs[0]["a"], eff_b(core, rs[-1])) if rs else "?"; nm = pretty(jn)
    if h["method"] == "HOLDER":
        return ["Added: target '%s' and an IK constraint on bone %s." % (i["empty"], short_(i["tip"])), "Between frames %s Blender's IK keeps %s in place; your own keys still shape the rest." % (fr, nm), "To change the pose inside the range: pose as usual, then Refresh."]
    if h["method"] == "BAKE":
        return ["Wrote %d keys (small diamonds) on %d bones, frames %s." % (i["n_keys"], i["n_bones"], fr), "To change the pose inside the range: Go back, pose, hold again,", "or edit the baked keys directly; Go back keeps keys you edited."]
    return ["Wrote %d keys on the rig's IK control, frames %s (type Generated)." % (i["n_keys"], fr), "Between those frames the rig's own IK keeps %s in place." % nm, "To change it: pose as usual, then Refresh; Go back puts the keys as they were."]


def _holder_cons(core):
    """[(bone name, constraint name)] of the added holder constraints"""
    out = []; txt = core.R.ob.get(HOLD_KEY)
    if not txt: return out
    for jn, ent in json.loads(txt)["joints"].items():
        if ent.get("bone"): out.append((ent["bone"], HOLD_CON))
        if ent.get("rot_bone"): out.append((ent["rot_bone"], HOLD_ROT))
    return out


def mute_holders(core, on):
    """V58 (item 12c): switch the holder constraints off while the tool drags (they would pull against the puppet) and on again after. Returns the number of constraints changed"""
    n = 0
    for bn, cn in _holder_cons(core):
        pb = core.R.pb.get(bn)
        if pb is not None and cn in pb.constraints and pb.constraints[cn].mute != bool(on): pb.constraints[cn].mute = bool(on); n += 1
    if n: core.R.ob.update_tag(); core.R.vl.update()
    return n


def holder_marks(core):
    """V58 (item 12d): what the 3D view shows of the holders: [dict(joint, target (world), joint_pos (world), text, chain=[(head, tail) world])]; positions of the current frame (evaluated)"""
    out = []; R = core.R
    if not core.R.ob.get(HOLD_KEY): return out
    rec = json.loads(core.R.ob[HOLD_KEY]); Mw = np.array(R.ob.matrix_world); sc = bpy.context.scene
    for jn, ent in rec["joints"].items():
        e = bpy.data.objects.get(ent["empty"])
        if e is None or jn not in R.S.idx: continue
        tgt = np.array(e.matrix_world.translation); chain = []
        for bn in ent["chain"]:
            pb = R.pb.get(bn)
            if pb is not None: chain.append(((Mw @ np.append(np.array(pb.head), 1))[:3], (Mw @ np.append(np.array(pb.tail), 1))[:3]))
        rs = core.tracks.get(jn, []); rr = range_at(core, jn, sc.frame_current)
        out.append(dict(joint=jn, target=tgt, joint_idx=R.S.idx[jn], text=("holder " + (range_text(rr) if rr else (range_text(rs[0]) if rs else ""))), chain=chain, active=rr is not None))
    return out
