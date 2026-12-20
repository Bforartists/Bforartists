"""face_grab.py  -  "grab a face by its skin" research prototype (an earlier work folder).

PURPOSE
  Hover the skin of a face rig: the area that the picked control would move lights up (soft filled skin highlight).
  Drag: the grabbed skin point follows the mouse, the rig's OWN control gets the change (location and/or rotation),
  keyed with ordinary keyframes on the channels that changed.
  No bone-name table, no hand map: the influence is MEASURED by nudging every candidate control once (the "scan").

DESIGN / INVARIANTS (so it can be ported to C++)
  * Targets = every mesh object parented to the rig (skin + eyes); one concatenated vertex array in WORLD space.
  * Scan: for each candidate control (pose bone: visible, not hidden, not deform, has a custom shape, free channels)
    nudge each free channel (loc x/y/z, rotation about local x/y/z), evaluate, record per-vertex displacement, restore.
    W[c][v] = max over channels of |displacement of v| / max over v  (0..1: how much of this control's reach is here).
    The pose is restored EXACTLY (stored property copies are written back). The scan never keys and never pushes undo.
  * Pick: controls with W[c][v] >= PICK_MIN at the hovered vertex, sorted local -> broad by mass sum(W)/N; wheel steps.
  * Drag: control channels x (loc deltas in metres, rotation as rotation-vector in radians, composed onto the start value).
    Damped least squares on the grabbed point in the VIEW PLANE (J rows projected), columns normalised so loc and rot
    channels cost the same per metre of skin movement. J is measured by finite differences at drag start and refreshed
    by Broyden updates; re-measured when a step makes the error worse (non-linear response).
  * One undo step per drag (ed.undo_push at the end of a drag), Esc / right click during a drag restores the saved
    channel values exactly. Keys: only on changed channels, only if auto key is on (or the key_always switch).
  * Never writes outside pose bone channels. No wireframe, no joint/line clutter: a filled skin highlight and one label.
"""
import bpy, bmesh, time, json, math, os, colorsys, re, fnmatch
import numpy as np
import gpu, blf
import look   # V611 (B): the shared drawing code of slice B
import re_cache as RE   # V611 (RE-2): the re-entry cache (fingerprint, kept scan) and the start's phase timer
from gpu_extras.batch import batch_for_shader
from mathutils import Vector, Quaternion, Euler, Matrix
from bpy_extras import view3d_utils

PICK_MIN = 0.35        # a control is offered at a vertex when W >= this
PICK_MIN_BROAD = 0.12  # a control with real reach (mass >= DEFAULT_MASS) is offered by the WHEEL from this influence on: the jaw at the lip corner. Never the first pick
DEFAULT_MASS = 0.03    # default pick = most local control reaching at least this share of all vertices (tweaks stay reachable with the wheel)
DEDUPE_COS = 0.995     # controls whose W vectors are this alike (and similar mass) count as one
LOC_NUDGE_REL = 0.01   # loc nudge = this * head height (metres); rot nudge below (radians)
ROT_NUDGE = 0.04
LIFT_M = 0.0015        # highlight lift towards the camera, metres (head about 0.3 m)
HEAD_NAME = re.compile(r'(^|[-_. :])head1?$', re.I)   # FK-Head, CTRL.Head, DEF-Head1, mixamorig:Head
# BRIDGE: set by face_bridge.py when this runs inside the Puppet Pose window, None on its own. The rule of the join: where a face control reaches the skin the face
# takes the mouse, everywhere else every event passes on to the body solver. BODY is the extra, broadest level over the face: it hands the grab to the solver.
BRIDGE = None; BODY = -1
LOG = []               # short timing/diagnostic lines, read by the tests

def log(*a):
    s = " ".join(str(x) for x in a); LOG.append(s); print("FG|" + s, flush=True)

# ------------------------------------------------------------------ rig access
def find_rig(context, rig_name=None):
    rig_name = rig_name or os.environ.get("FG_ARMATURE")
    if rig_name: return bpy.data.objects.get(rig_name)
    if os.environ.get("FG_FILE"):   # the animator's own file: the armature in this view layer with the most shaped controls that has skin
        rigs = [o for o in context.view_layer.objects if o.type == 'ARMATURE' and target_objects(o)]
        return max(rigs, key=lambda o: sum(1 for b in o.pose.bones if b.custom_shape), default=None)
    ob = context.object
    if ob is None or ob.type != 'ARMATURE':
        ob = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RIG")), None)
    return ob

def target_objects(rig):
    """Visible skin of the rig: deformed by it (Armature modifier) or parented to it, directly or through other objects (eyes, teeth)."""
    shapes = {b.custom_shape for b in rig.pose.bones if b.custom_shape}
    def on_rig(o):
        if any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers): return True
        p = o.parent
        while p is not None and p != rig: p = p.parent
        return p == rig
    return [o for o in bpy.context.view_layer.objects if o.type == 'MESH' and o not in shapes and len(o.data.polygons) and o.visible_get() and on_rig(o)]

class World:
    """Evaluated vertex positions of all target meshes in one (N,3) world array + triangle topology."""
    def __init__(self, rig):
        self.rig_name = rig.name
        objs = target_objects(rig)
        self.names = [o.name for o in objs]   # names, not pointers: undo reloads the data
        self.offs = []; self.tris = []; n = 0
        dg = bpy.context.evaluated_depsgraph_get()
        for o in objs:
            oe = o.evaluated_get(dg); me = oe.to_mesh(); me.calc_loop_triangles()
            t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32); me.loop_triangles.foreach_get("vertices", t)
            self.tris.append(t.reshape(-1, 3) + n); self.offs.append(n); n += len(me.vertices); oe.to_mesh_clear()
        self.N = n; self.offs.append(n); self.tris = np.concatenate(self.tris)
        self.buf = np.empty(n * 3, dtype=np.float32)
    def read(self):
        """Evaluated world positions (N,3). One depsgraph evaluation (view_layer.update is called by the caller)."""
        dg = bpy.context.evaluated_depsgraph_get(); out = np.empty((self.N, 3), dtype=np.float64)
        for k, nm in enumerate(self.names):
            oe = bpy.data.objects[nm].evaluated_get(dg); v = oe.data.vertices; a, b = self.offs[k], self.offs[k + 1]
            tmp = np.empty(len(v) * 3, dtype=np.float32); v.foreach_get("co", tmp)
            M = np.array(oe.matrix_world, dtype=np.float64)
            out[a:b] = tmp.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        return out
    def obj_of(self, name):
        k = self.names.index(name); return self.offs[k], self.offs[k + 1]

# ------------------------------------------------------------------ channel handling
class Chan:
    """One free channel of a pose bone: ('loc', i) or ('rot', i)."""
    __slots__ = ("kind", "axis")
    def __init__(s, kind, axis): s.kind = kind; s.axis = axis
    def __repr__(s): return "%s%d" % (s.kind, s.axis)

def free_channels(pb):
    ch = [Chan('loc', i) for i in range(3) if not pb.lock_location[i]]
    if pb.rotation_mode != 'AXIS_ANGLE':
        ch += [Chan('rot', i) for i in range(3) if not pb.lock_rotation[i]]
    return ch

def snapshot(pb):
    return dict(loc=tuple(pb.location), q=tuple(pb.rotation_quaternion), e=tuple(pb.rotation_euler), aa=tuple(pb.rotation_axis_angle), sc=tuple(pb.scale))

def restore(pb, s):
    pb.location = s["loc"]; pb.rotation_quaternion = s["q"]; pb.rotation_euler = s["e"]; pb.rotation_axis_angle = s["aa"]; pb.scale = s["sc"]

def rot_start(pb):
    return pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else pb.rotation_euler.to_quaternion()

def apply_x(pb, s, chans, x):
    """Write channel values: loc = start + delta, rotation = start composed with exp(rotation vector)."""
    loc = list(s["loc"]); rv = [0.0, 0.0, 0.0]; have_rot = False
    for c, v in zip(chans, x):
        if c.kind == 'loc': loc[c.axis] += float(v)
        else: rv[c.axis] += float(v); have_rot = True
    pb.location = loc
    if have_rot:
        ang = math.sqrt(sum(a * a for a in rv))
        dq = Quaternion((1, 0, 0, 0)) if ang < 1e-12 else Quaternion([a / ang for a in rv], ang)
        if pb.rotation_mode == 'QUATERNION':
            pb.rotation_quaternion = Quaternion(s["q"]) @ dq
        else:
            q = Quaternion(s["q"]) if False else Euler(s["e"], pb.rotation_mode).to_quaternion()
            pb.rotation_euler = (q @ dq).to_euler(pb.rotation_mode, Euler(s["e"], pb.rotation_mode))

# ------------------------------------------------------------------ the scan (influence by nudging)
class Scan:
    def __init__(self):
        self.names = []; self.chans = []; self.W = None; self.mass = None; self.strength = []; self.ms = 0.0; self.n_eval = 0

def candidate_controls(rig):
    show = [s.strip() for s in (os.environ.get("FG_SHOW") or "").split(",") if s.strip()]   # launcher -Show: hidden bone collections to use as well
    out = []; has_shapes = any(pb.custom_shape for pb in rig.pose.bones)
    for pb in rig.pose.bones:
        b = pb.bone
        if b.hide or (has_shapes and pb.custom_shape is None): continue   # a rig without control shapes: every visible bone is a control
        if BRIDGE and pb.name in BRIDGE["skip"]: continue   # the body solver writes these (neck, head): two writers on one control would fight
        if not any(c.is_visible_effectively or any(fnmatch.fnmatch(c.name, s) for s in show) for c in b.collections): continue   # effectively: a hidden parent hides its children
        if pb.name.lower().startswith(("root", "properties")): continue   # root / switch bones: never face controls
        if not free_channels(pb): continue
        out.append(pb.name)
    return out

def run_scan(rig, world, head_h, cache_path=None, only=None):
    g = scan_steps(rig, world, head_h, only)
    while True:
        try: next(g)
        except StopIteration as e: return e.value

def scan_steps(rig, world, head_h, only=None):
    """The scan as a generator: yields the share done (0..1) after each control, with the pose restored, so the window can draw progress and stay alive. Returns the Scan."""
    t0 = time.perf_counter(); sc = Scan()
    lay = bpy.context.view_layer
    lay.update(); P0 = world.read()
    names = candidate_controls(rig)
    if only: names = [n for n in names if n in only]
    floor = face_floor(P0); reg = slice(None) if floor is None else P0[:, 2] >= floor
    if floor is not None:   # own full character: only the controls at the head (production rigs show hundreds of body controls)
        n0 = len(names); names = [n for n in names if (rig.matrix_world @ rig.pose.bones[n].matrix).translation.z >= floor or (BRIDGE and n in BRIDGE["extra"])]
        log("face region: %d of %d controls, %d of %d verts" % (len(names), n0, int(reg.sum()), len(P0)))
    rows = []; kept = []
    for k_, name in enumerate(names):
        if k_: yield k_ / len(names)
        pb = rig.pose.bones[name]; s = snapshot(pb); chans = free_channels(pb); best = None
        for c in chans:
            h = LOC_NUDGE_REL * head_h if c.kind == 'loc' else ROT_NUDGE
            apply_x(pb, s, [c], [h]); lay.update(); sc.n_eval += 1
            d = np.linalg.norm(world.read() - P0, axis=1)
            best = d if best is None else np.maximum(best, d)
        restore(pb, s)
        m = float((best if BRIDGE and name in BRIDGE["extra"] else best[reg]).max())
        if m < 1e-6: continue
        rows.append((name, np.minimum(best / m, 1.0).astype(np.float32), m, chans))
    lay.update()
    if not rows and not BRIDGE: raise RuntimeError("Face Grab: no control of '%s' moves the visible skin (is another armature the one to animate? name it with -Armature)" % rig.name)
    # dedupe near-identical controls (cosine of W vectors and similar mass): keep the first seen
    keep = []; norms = []
    for r in rows:
        w = r[1]; nw = w / (np.linalg.norm(w) + 1e-9); dup = False
        for k, kn in zip(keep, norms):
            if float(nw @ kn) > DEDUPE_COS and abs(float(w.mean()) - float(k[1].mean())) < 0.05 * max(float(k[1].mean()), 1e-3): dup = True; break
        if not dup: keep.append(r); norms.append(nw)
    sc.names = [r[0] for r in keep]; sc.W = np.stack([r[1] for r in keep]) if keep else np.zeros((0, len(P0)), dtype=np.float32); sc.chans = [r[3] for r in keep]
    sc.strength = [r[2] for r in keep]; sc.mass = sc.W[:, reg].mean(axis=1); sc.dropped = len(rows) - len(keep)
    if BRIDGE:
        ex = [i for i, n in enumerate(sc.names) if n in BRIDGE["extra"]]
        if ex: hand = (sc.W[ex] > 0.5).any(axis=0); sc.mass[ex] = 2.0 * sc.W[ex][:, hand].mean(axis=1)   # two hands measured at once, each control sits in one
    sc.ms = (time.perf_counter() - t0) * 1e3
    return sc

def face_floor(P):
    """World height above which the face is, for the animator's own character (launcher -File). None = the whole rig is the subject (a head bust, or -Top 1).
    From the rig's head bone when it has one (a little below its pivot, for the chin), else the top 20 % of a standing figure; -Top overrides both.
    The name is only a hint for this region, never for picking. Everything relative (nudge size, reach, levels, framing) is measured in this region:
    against a whole body every face control would look equally tiny and the automatic level would fail."""
    if not os.environ.get("FG_FILE"): return None
    z1 = float(P[:, 2].max()); h = float(np.ptp(P[:, 2])); top = float(os.environ.get("FG_TOP") or 0)
    if top > 0: return None if top >= 1 else z1 - top * h
    rig = find_rig(bpy.context); zs = [(rig.matrix_world @ pb.matrix).translation.z for pb in rig.pose.bones if HEAD_NAME.search(pb.name)]
    zs = [z for z in zs if z1 - 0.8 * h < z < z1]
    if zs: z = min(zs); return z - 0.12 * (z1 - z)
    return z1 - 0.2 * h if h > 2.2 * float(np.ptp(P[:, 1])) else None

def head_height(world, P):
    f = face_floor(P); z = P[:, 2]
    return float(z.max() - (z.min() if f is None else f))

# ------------------------------------------------------------------ pick
def candidates_at(sc, v):
    w = sc.W[:, v]; idx = np.nonzero((w >= PICK_MIN) | ((w >= PICK_MIN_BROAD) & (sc.mass >= DEFAULT_MASS)))[0]
    out = [int(i) for i in sorted(idx, key=lambda i: sc.mass[i])]
    if BRIDGE and out:   # V611 (A3): puppet_hands = PUPPET and the rig's solver has finger joints: the fingers belong to the solver, the face grab does not offer their controls (CONTROLS keeps the direct grab)
        import v611a_hands as H_; out = [i for i in out if not H_.finger_to_solver(sc.names[i])]
    return out + [BODY] if BRIDGE and out else out

def default_pos(sc, cands, v):
    """Default pick = best of: W at the vertex * sqrt(mass) (a control with real reach beats a tiny tweak), damped when the
    control moves most of the head (mass > 0.15). Measured numbers only, no names. The wheel still reaches everything."""
    if not cands: return 0
    sc_ = [float(sc.W[i, v]) * math.sqrt(float(sc.mass[i])) * min(1.0, 0.15 / float(sc.mass[i])) ** 2 if i != BODY and sc.W[i, v] >= PICK_MIN else -1.0 for i in cands]
    return int(np.argmax(sc_))

def level_pos(sc, cands, v, level, current=None):
    """The held level is a SHARE of the controls offered under the mouse: 1 = the broadest, 0.5 = the middle, 0 = the smallest (hands-on 2026-12-16).
    The number of offered controls changes from point to point, so the control already chosen stays while it is within one step of the share (no flicker);
    the two ends are exact. level None = automatic first pick."""
    if not cands or level is None: return default_pos(sc, cands, v)
    n = len(cands); want = level * (n - 1)
    if current in cands and 0.0 < level < 1.0 and abs(cands.index(current) - want) <= 1.0: return cands.index(current)
    return int(math.floor(want + 0.5))

def level_share(pos, n): return pos / (n - 1) if n > 1 else 1.0

C_HIGH = np.array((1.0, 0.55, 0.0)); C_MID = np.array((0.78, 0.50, 0.62)); C_LOW = np.array((0.20, 0.45, 0.95))   # C_HIGH = the puppet selector's orange
def level_color(pos, n):
    """One calm scale: blue = the smallest control here, orange = the broadest, the same orange as the full body puppet. C_MID keeps the half way point from going grey."""
    t = level_share(pos, n); c = C_LOW + (C_MID - C_LOW) * (2 * t) if t < 0.5 else C_MID + (C_HIGH - C_MID) * (2 * t - 1)
    return tuple(float(x) for x in c)

# ------------------------------------------------------------------ drag solve
class Drag:
    def __init__(self, rig, world, ci, sc, v, plane_n, lay=None, turn=False):
        self.rig = rig; self.world = world; self.sc = sc; self.v = v; self.ci = ci
        self.pb = rig.pose.bones[sc.names[ci]]; self.name = self.pb.name; self.s = snapshot(self.pb)
        self.chans = list(sc.chans[ci]); self.x = np.zeros(len(self.chans)); self.lay = bpy.context.view_layer
        self.n = plane_n  # unit view direction (world)
        self.hh = head_height(world, world.read())
        self.iters = 0; self.evals = 0; self.remeasures = 0; self.J = None
        self.p = self.eval_point(); self.p0 = self.p.copy()
        self.turn = turn; self.reach0 = 0.0; self.measure(); self.cn0 = np.maximum(np.linalg.norm(self.J, axis=0), 1e-3); self.choose()
    def choose(self):
        """Pick the 1-2 channels that span the view plane best (largest smallest singular value of the plane-projected,
        column-normalised pair; rotation counts 0.7). The others stay untouched, so a drag keys few channels."""
        cn = np.linalg.norm(self.J, axis=0); ok = [j for j in range(len(cn)) if cn[j] > 1e-3 * max(cn.max(), 1e-12)]
        if self.turn:   # Ctrl-drag: turn the control about its own pivot (the jaw on its hinge) instead of sliding it; a control that cannot turn slides
            rot = [j for j in ok if self.chans[j].kind == 'rot']; ok = rot or ok
        else:   # Move slides when the control can slide: an eyelid must not answer with a turn (hands-on 2026-12-17). Location columns are metres per metre; under 0.1 the skin barely follows
            loc = [j for j in range(len(cn)) if self.chans[j].kind == 'loc' and cn[j] > 0.1]
            if len(loc) >= 2:
                L = (np.eye(3) - np.outer(self.n, self.n)) @ (self.J[:, loc] / cn[loc])
                if np.linalg.svd(L, compute_uv=False)[1] > 0.3: ok = loc
        Pj = np.eye(3) - np.outer(self.n, self.n); best = (-1.0, None)
        if len(ok) == 1: best = (1.0, (ok[0],))
        for a in range(len(ok)):
            for b in range(a + 1, len(ok)):
                ja, jb = ok[a], ok[b]; M = Pj @ np.stack([self.J[:, ja] / cn[ja], self.J[:, jb] / cn[jb]], axis=1)
                sv = np.linalg.svd(M, compute_uv=False)[-1]
                for j in (ja, jb):
                    if self.chans[j].kind == 'rot': sv *= 0.7
                if sv > best[0]: best = (sv, (ja, jb))
        self.act = np.zeros(len(cn), dtype=bool)
        if best[1] is not None: self.act[list(best[1])] = True
    def eval_point(self):
        self.lay.update(); self.evals += 1
        # read only the grabbed vertex's object slice would be faster, the full read keeps it simple (see timing)
        self.P = self.world.read(); return self.P[self.v].copy()
    def set_x(self, x): self.x = x; apply_x(self.pb, self.s, self.chans, x)
    def measure(self):
        """Finite difference Jacobian (3, nch) at the current x."""
        self.remeasures += 1; J = np.zeros((3, len(self.chans))); x0 = self.x.copy(); p0 = self.eval_point()
        for j, c in enumerate(self.chans):
            h = (LOC_NUDGE_REL * self.hh if c.kind == 'loc' else ROT_NUDGE) * 0.5
            xx = x0.copy(); xx[j] += h; self.set_x(xx); J[:, j] = (self.eval_point() - p0) / h
        self.set_x(x0); self.p = self.eval_point(); self.J = J
    def limit(self, x, target):
        """A very sensitive control must not spin or fly off: at most 80 degrees per drag, and and along a location channel at most 4 times the travel its measured sensitivity asks for (an eye target has to go much further than the skin it turns)."""
        self.reach0 = max(self.reach0, float(np.linalg.norm(target - self.p0))); lim = 4.0 * self.reach0 + 1e-4; x = x.copy(); cn0 = self.cn0
        for j, c in enumerate(self.chans): x[j] = np.clip(x[j], -1.4, 1.4) if c.kind == 'rot' else np.clip(x[j], -lim / cn0[j], lim / cn0[j])
        return x
    def scale_to(self, f):
        """Scale mode: the unlocked scale channels times f."""
        self.pb.scale = [s * (1.0 if self.pb.lock_scale[i] else f) for i, s in enumerate(self.s["sc"])]; self.p = self.eval_point()
    def solve(self, target, max_iter=3, tol=2e-4):
        """Move the grabbed vertex towards `target` (world) within the view plane. Returns the in-plane miss in metres."""
        n = self.n
        def miss(p): e = target - p; return e - n * float(e @ n)
        e = miss(self.p)
        for it in range(max_iter):
            if np.linalg.norm(e) < tol: break
            cn = np.linalg.norm(self.J, axis=0); act = self.act & (cn > 1e-9)
            if not act.any(): break
            Jn = self.J[:, act] / cn[act]
            lam2 = (0.004 * self.hh) ** 2           # damping in metres of skin movement
            xn = Jn.T @ np.linalg.solve(Jn @ Jn.T + lam2 * np.eye(3), e)
            dx = np.zeros(len(self.chans)); dx[act] = xn / cn[act]
            if np.linalg.norm(Jn @ xn) > 0.15 * self.hh: dx *= 0.15 * self.hh / np.linalg.norm(Jn @ xn)   # one step never throws the skin
            xold = self.x.copy(); pold = self.p; eold = np.linalg.norm(e)
            self.set_x(self.limit(xold + dx, target)); dx = self.x - xold; pnew = self.eval_point(); self.iters += 1; enew = np.linalg.norm(miss(pnew))
            if enew > eold * 1.02:                       # got worse: non-linear response, go back, re-measure J, retry once
                self.set_x(xold); self.p = self.eval_point(); self.measure(); e = miss(self.p); continue
            dp = pnew - pold; d = dx
            if d @ d > 0: self.J += np.outer(dp - self.J @ d, d) / (d @ d)    # Broyden rank-1 update
            self.p = pnew; e = miss(pnew)
        return float(np.linalg.norm(e))
    def changed(self):
        pb = self.pb; out = []
        for c in self.chans:
            if c.kind == 'loc' and abs(pb.location[c.axis] - self.s["loc"][c.axis]) > 1e-9: out.append(("location", c.axis))
        out += [("scale", i) for i in range(3) if abs(pb.scale[i] - self.s["sc"][i]) > 1e-9]
        rot = [c for c in self.chans if c.kind == 'rot']
        if rot:
            if pb.rotation_mode == 'QUATERNION':
                for i in range(4):
                    if abs(pb.rotation_quaternion[i] - self.s["q"][i]) > 1e-9: out.append(("rotation_quaternion", i))
            else:
                for i in range(3):
                    if abs(pb.rotation_euler[i] - self.s["e"][i]) > 1e-9: out.append(("rotation_euler", i))
        return out
    def cancel(self):
        restore(self.pb, self.s); self.lay.update()
    def key(self, frame):
        ch = self.changed()
        import v611_keys as VK; kb = VK.KeyBatch(bpy.data.objects[self.pb.id_data.name])   # V611 (K1): the first key ever on a channel also holds its pre-drag value from the first frame (v611_keys.py has the rule)
        for dp, i in ch: kb.key(self.pb, dp, frame, VK.before_from_snap(self.s, dp, i), index=i, group=self.pb.name)
        kb.done(); return ch

# ------------------------------------------------------------------ drawing
def skin_shader():
    return look.weight_shader()   # V611 (B1, B2): one shader (vertex alpha = influence weight, Soft / Crisp in the fragment shader) shared with the body sections; the old copy here is gone

FADE_IN = 0.22; FADE_OUT = 0.30; SLIDER_HOLD = 1.6   # seconds
SKIN_ALPHA = 0.34   # at 100 % opacity; was 0.6, which hid the pupils (hands-on 2026-12-17)
_shape_cache = {}
def control_shape_lines(rig, pb):
    """World-space line end points of the control's own shape, placed as the viewport places it. None when the control has no shape."""
    ob = pb.custom_shape
    if ob is None: return None
    L = _shape_cache.get(ob.name)
    if L is None:
        try:
            me = ob.to_mesh(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); ed = np.empty(len(me.edges) * 2, dtype=np.int32); me.edges.foreach_get("vertices", ed)
            L = co.reshape(-1, 3)[ed]; ob.to_mesh_clear()
        except RuntimeError: L = np.zeros((0, 3))
        _shape_cache[ob.name] = L
    if not len(L): return None
    at = pb.custom_shape_transform or pb; k = pb.bone.length if pb.use_custom_shape_bone_size else 1.0
    M = np.array(rig.matrix_world @ at.matrix @ Matrix.LocRotScale(pb.custom_shape_translation, pb.custom_shape_rotation_euler, Vector(pb.custom_shape_scale_xyz) * k))
    return L @ M[:3, :3].T + M[:3, 3]

class Overlay:
    def __init__(self):
        self.h = None; self.h2 = None; self.layers = []; self.key = None; self.label = ""; self.label_col = (1, 1, 1); self.label_xy = (0, 0); self.msg = ""
        self.S_ref = {}; self.area = None; self.ticking = False; self.slider = None; self.slider_t = -10.0; self.progress = None; self.shape = None; self.outl = {}; self.near = []; self.sub = None; self.share = None; self.mouse_xy = None; self.mouse_in = False   # V611 (B): outl stays an empty dict only so older callers (.outl.clear()) keep working; sub = blue sub-highlight; share = level share set by the header slider
    def install(self):
        self.h = bpy.types.SpaceView3D.draw_handler_add(self.guard(self.draw3d), (), 'WINDOW', 'POST_VIEW')   # V611 (R-S1): both callbacks are guarded: an error in a draw ends the tool cleanly instead of leaving a frozen highlight behind
        self.h2 = bpy.types.SpaceView3D.draw_handler_add(self.guard(self.draw2d), (), 'WINDOW', 'POST_PIXEL')
    def guard(self, fn):
        def run():
            try: fn()
            except Exception: fail_tool(self.S_ref, "draw")
        return run
    def remove(self):
        for h in (self.h, self.h2):
            if h: bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
        self.h = self.h2 = None
    # A layer = [batch, time it started, strength then, strength it goes to, seconds]. The last layer is the current control, the others fade out.
    def strength(self, l):
        t = min(1.0, (time.perf_counter() - l[1]) / l[4]); t = t * t * (3 - 2 * t); return l[2] + (l[3] - l[2]) * t
    def busy(self):
        now = time.perf_counter(); return any(now - l[1] < l[4] for l in self.layers) or now - self.slider_t < SLIDER_HOLD + 0.4
    def tick(self):   # redraws only while something fades; no timer runs otherwise
        self.layers = [l for l in self.layers if l[3] > 0 or time.perf_counter() - l[1] < l[4]]; live = {id(l[0]) for l in self.layers}
        for k_ in [k_ for k_ in self.outl if k_ not in live]: del self.outl[k_]
        try: self.area.tag_redraw()
        except (ReferenceError, AttributeError): self.ticking = False; return None
        if self.h is None or not self.busy(): self.ticking = False; return None
        return 1 / 60
    def wake(self):
        if not self.ticking: self.ticking = True; bpy.app.timers.register(self.tick, first_interval=0.0)
    def set_sub(self, P, tris, w, color):
        """V611 (B4): a second, blue highlight drawn on top of the layers (the part of the bendy bone a drag changes). None removes it."""
        if w is None: self.sub = None; return
        col = np.empty((len(P), 4), dtype=np.float32); col[:, :3] = color; col[:, 3] = np.clip(w, 0, 1); tm = (col[:, 3] > 0.02)[tris].any(axis=1)
        old = self.sub; self.sub = [batch_for_shader(skin_shader(), 'TRIS', {"pos": P.astype(np.float32), "color": col}, indices=tris[tm]), old[1] if old else time.perf_counter()]; self.wake()
    def fade_all(self, now):
        self.sub = None   # V611 (B4): a new highlight takes the blue part away
        for l in self.layers:
            if l[3] > 0: l[1:] = [now, self.strength(l), 0.0, FADE_OUT]
    def set_area(self, P, tris, w, color=(1.0, 0.55, 0.1), key=None):
        """Filled soft highlight of ONE control. A new key (control or level) cross-fades; the same key (a drag step) replaces the surface in place."""
        now = time.perf_counter()
        if w is None:
            self.fade_all(now); self.key = None; self.wake(); return
        col = np.empty((len(P), 4), dtype=np.float32); col[:, 0] = color[0]; col[:, 1] = color[1]; col[:, 2] = color[2]
        col[:, 3] = np.clip(w, 0, 1)   # V611 (B1): the alpha carries the 0..1 influence weight; the shader turns it into opacity (Soft or Crisp), so every lit area comes from interpolated vertex weights
        tm = (col[:, 3] > 0.02)[tris].any(axis=1)
        batch = batch_for_shader(skin_shader(), 'TRIS', {"pos": P.astype(np.float32), "color": col}, indices=tris[tm])
        if self.layers and key == self.key and self.layers[-1][3] > 0: self.layers[-1][0] = batch; return
        self.fade_all(now)
        self.layers = self.layers[-2:] + [[batch, now, 0.0, 1.0, FADE_IN]]; self.key = key; self.wake()
    def draw3d(self):
        self.draw_shape()
        if not self.layers: return
        # No clipping into the skin: the surface is lifted towards the CAMERA in view space (it stays on the same pixels), not along a normal, which ran into the skin on ears and lips.
        # No stacked layers: a depth-only pass first, so only the front-most skin is tinted, once.
        rv = bpy.context.region_data; k = LIFT_M
        lift = Matrix.Scale(1.0 - k / max(rv.view_distance, 1e-3), 4) if rv.is_perspective else Matrix.Translation((0.0, 0.0, k))
        if rv.is_perspective: lift[3][3] = 1.0
        sh = skin_shader(); sh.bind(); look.set_style(sh, SKIN_ALPHA, 1.0, gpu.matrix.get_projection_matrix() @ lift @ gpu.matrix.get_model_view_matrix())   # V611 (B1): style, tightness and opacity are read at every draw
        for l in self.layers:   # each layer repeats both passes, pulled towards the camera as one surface
            sh.uniform_float("u_fade", self.strength(l))
            gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True); gpu.state.color_mask_set(False, False, False, False)
            l[0].draw(sh)
            gpu.state.color_mask_set(True, True, True, True); gpu.state.depth_mask_set(False); gpu.state.blend_set('ALPHA')
            l[0].draw(sh)
        if self.sub:   # V611 (B4): blue sub-highlight on top, stronger so it reads over the orange
            look.set_style(sh, SKIN_ALPHA * 1.7, min(1.0, (time.perf_counter() - self.sub[1]) / FADE_IN)); gpu.state.depth_mask_set(False); gpu.state.blend_set('ALPHA'); self.sub[0].draw(sh)
        gpu.state.blend_set('NONE'); gpu.state.depth_mask_set(True); gpu.state.depth_test_set('NONE')
    def draw_shape(self):
        """Opt-in bridge to the classic workflow: the shape the rigger gave this control, in the colour of the level."""
        if self.shape is None or not bpy.context.window_manager.facegrab_show_control: return
        ob = bpy.data.objects.get(self.shape[0]); pb = ob and ob.pose.bones.get(self.shape[1]); L = pb and control_shape_lines(ob, pb)
        if L is None or not len(L): return
        sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR'); bt = batch_for_shader(sh, 'LINES', {"pos": L.reshape(-1, 3).astype(np.float32)})
        vp = gpu.state.viewport_get(); sh.bind(); sh.uniform_float("viewportSize", (vp[2], vp[3])); gpu.state.blend_set('ALPHA')
        for w, c in ((4.5, (0, 0, 0, 0.35)), (2.2, (*self.label_col, 0.95))): sh.uniform_float("lineWidth", w); sh.uniform_float("color", c); bt.draw(sh)
        if bpy.context.window_manager.facegrab_nearby:   # ghosts of the controls around it: where else could I grab
            G = [control_shape_lines(ob, ob.pose.bones[n]) for n in self.near if n in ob.pose.bones]; G = [g.reshape(-1, 3) for g in G if g is not None and len(g)]
            if G: sh.uniform_float("lineWidth", 1.4); sh.uniform_float("color", (1, 1, 1, 0.28)); batch_for_shader(sh, 'LINES', {"pos": np.concatenate(G).astype(np.float32)}).draw(sh)
        gpu.state.blend_set('NONE')
    def rect(self, x0, y0, x1, y1, c):
        gpu.state.blend_set('ALPHA')   # text drawing leaves blending off
        sh = gpu.shader.from_builtin('UNIFORM_COLOR'); sh.bind(); sh.uniform_float("color", c)
        batch_for_shader(sh, 'TRI_FAN', {"pos": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]}).draw(sh)
    def text(self, s, x, y, size, c, centre=False):
        blf.size(0, size)
        if centre: x -= blf.dimensions(0, s)[0] / 2
        blf.color(0, *c); blf.position(0, x, y, 0); blf.draw(0, s)
    def draw2d(self):
        r = bpy.context.region; ui = max(0.8, bpy.context.preferences.system.ui_scale); cx = r.width / 2
        top = r.height - sum(o.height for o in bpy.context.area.regions if o.type in {'HEADER', 'TOOL_HEADER'} and o.height > 1 and o.alignment == 'TOP') - 46 * ui
        w = 150 * ui
        if self.progress is not None:   # the rig is measured once; after that every grab is quick
            look.panel(cx - w - 14 * ui, top - 16 * ui, 2 * w + 28 * ui, 48 * ui, 0.75)   # V611 (B8): rounded themed panel
            self.rect(cx - w, top - 4 * ui, cx + w, top + 2 * ui, (1, 1, 1, 0.18)); self.rect(cx - w, top - 4 * ui, cx - w + 2 * w * self.progress, top + 2 * ui, (*C_HIGH, 1))
            self.text("Building Puppet   %d %%" % round(100 * self.progress), cx, top + 11 * ui, 13 * ui, (1, 1, 1, 0.95), True); gpu.state.blend_set('NONE'); return  # V611 (M13): the warm-up measures face, hands and the rest, so the text no longer speaks of the face only
        a = 1.0 - max(0.0, min(1.0, (time.perf_counter() - self.slider_t - SLIDER_HOLD) / 0.4))
        if self.slider and a > 0:   # drawn like the pose slide tools' header slider, with one tick per control under the mouse
            look.draw_level(self, cx, top, ui, a, self.S_ref)   # V611 (B7): wedge icon instead of the text read-out (no 'held'), rounded panel (B8)
        # V611 (U2): the text label next to the pointer ("control  NN %", the bend chain and its part) is no longer drawn (the lead's decision: the level is shown by the header slider and the wedge in the navigation row only). self.label is still set: the tests and the highlight key read it
        if self.msg and not BRIDGE: self.text(self.msg, 30, 28, 13 * ui, (1, 0.9, 0.6, 1))
        look.draw_extras(self, self.S_ref, BRIDGE, bpy.context)   # V611 (B5, B6): hover glyph, drag line + glyph, mode badge
        gpu.state.blend_set('NONE')

# ------------------------------------------------------------------ the operator
def region_ray(context, co):
    r, rv = context.region, context.region_data
    o = view3d_utils.region_2d_to_origin_3d(r, rv, co); d = view3d_utils.region_2d_to_vector_3d(r, rv, co)
    return np.array(o), np.array(d)

class FACEGRAB_OT_run(bpy.types.Operator):
    """Hover the face skin to see what a control would move, drag to move it, wheel = local/broad, Esc = leave"""
    bl_idname = "facegrab.run"; bl_label = "Face Grab"; bl_options = {'REGISTER'}
    rig_name: bpy.props.StringProperty(default="")
    key_always: bpy.props.BoolProperty(name="Key always", default=False)
    S = {}   # shared state (also read by the tests): rig, world, scan, hover, drag, stats

    def invoke(self, context, event):
        if context.area is None or context.area.type != 'VIEW_3D':
            self.report({'ERROR'}, "run in a 3D view"); return {'CANCELLED'}
        rig = find_rig(context, self.rig_name or None)
        if rig is None or not target_objects(rig): self.report({'ERROR'}, "Face Grab: no armature with a visible skin mesh found (name it with -Armature)"); log("no rig found"); return {'CANCELLED'}
        if rig.library is not None: self.report({'ERROR'}, "Face Grab: this rig is linked; make a library override first"); log("linked rig"); return {'CANCELLED'}
        if bpy.context.object is not rig:
            for o in bpy.context.view_layer.objects: o.select_set(False)
            bpy.context.view_layer.objects.active = rig; rig.select_set(True)
        if rig.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
        import re_cache as RE; RE.ph_start()   # V611 (RE-1): phase timer of the start (re_cache.PH), read by the tests
        if not RE.enabled():   # V611 (RE-3): with the re-entry cache the bend caches are reset below, only when the rig's fingerprint changed (a Restart clears everything)
            try: import bend2; bend2.reset_state()   # V611 (R2-S4): a Restart starts with clean bend caches (a rename or a deleted bone left stale chains, and Restart did not help)
            except Exception: pass
        if os.environ.get("R2_DIAG"): print("R2DIAG invoke", flush=True)
        S = self.S; S.clear(); S["rig"] = rig.name; RE.ph("reset"); look.preload_icons(); RE.ph("icons")   # V611 (R-S13): the icon textures are made here, never inside a draw callback
        if BRIDGE and BRIDGE.get("on_start"): BRIDGE["on_start"]()   # V611 (R-N4): the header wrap is back after a Restart
        RE.ph("on_start")
        self.world = World(rig); bpy.context.view_layer.update(); P = self.world.read()
        S["head_h"] = head_height(self.world, P); RE.ph("world")
        self.gen = scan_steps(rig, self.world, S["head_h"]); self.sc = None
        self.re_fp = None; hit_ = None   # V611 (RE-2): the fingerprint of everything the scan depends on; an unchanged one gives the scan of the last entry back at once (re_cache.py): no 'Building Puppet', no measuring
        if RE.enabled():
            try: self.re_fp = RE.fingerprint(rig, target_objects(rig)); hit_ = RE.lookup(rig, self.re_fp)
            except Exception as e_: print("RE| fingerprint failed, scanning:", repr(e_)); self.re_fp = None   # a cache that cannot be trusted is never used: the old scan runs
            RE.ph("cache")
            if hit_ is None:   # V611 (RE-3): changed or first rig: the bend chains, mechanisms and ties are measured again (R2-S4); on a hit they are still true and the first Bend hover does not measure them again
                try: import bend2; bend2.reset_state()
                except Exception: pass
        S.update(world=self.world, hover=None, drag=None, cands=[], ci_pos=0, ops=self, ready=False, area=context.area, held=None, held_fine=None, last=None)
        self.ov = Overlay(); self.ov.install(); self.ov.area = context.area; self.ov.progress = 0.0; S["ov"] = self.ov; self.ov.S_ref = S
        self.region = context.region; self.area = context.area; self.P = P; self.v = None; self.dr = None
        self.hover_ms = []; self.step_ms = []; self.timer = context.window_manager.event_timer_add(0.01, window=context.window)
        context.window_manager.modal_handler_add(self); context.area.tag_redraw()
        if hit_ is not None: self.ready_from_cache(context, rig, hit_)   # V611 (RE-2): the scan of the last entry is still valid: ready now
        return {'RUNNING_MODAL'}

    def ready_from_cache(self, context, rig, e):
        """V611 (RE-2): the same end as scan_slice's StopIteration branch, with the cached Scan: nothing is measured. The pose is NOT in the fingerprint: the body solver and the pins read the current pose by themselves (puppet_window.tool_sync), the face
        controls are posed from their current values at drag start. With env RE_VERIFY=1 a fresh scan runs after this and the difference is reported (re_cache.verify)."""
        S = self.S; self.gen.close(); self.sc = e["scan"]; look.prime_weights(self.world); RE.ph("prime"); S["scan"] = self.sc; S["scan_ms"] = self.sc.ms; S["scan_reused"] = True; self.P = self.world.read(); RE.ph("read")
        self.ov.progress = None; self.ov.msg = self.HINT; S["ready"] = True; S["running"] = True
        context.window_manager.event_timer_remove(self.timer); self.timer = None
        log("scan reused from the re-entry cache (%d controls, measured %.0f ms when it was made), %d verts" % (len(self.sc.names), self.sc.ms, self.world.N))
        if RE.verify_on(): S["re_verify"] = RE.verify(self, rig, self.sc); bpy.context.view_layer.update(); self.P = self.world.read()

    HINT = "Puppet Pose, body and face:  drag = move   Ctrl = rotate   Shift = fine   Ctrl + wheel = level   Backspace = reset face control"
    def scan_slice(self, context):
        """Measure for a short while, then let the window draw the progress."""
        S = self.S; t0 = time.perf_counter()
        try:
            while time.perf_counter() - t0 < 0.12: self.ov.progress = next(self.gen)
        except StopIteration as e:
            import re_cache as RE; RE.ph("scan_wall"); RE.PH["scan_cpu"] = e.value.ms   # V611 (RE-1): scan_wall = the wall time of the scan incl. the 0.12 s slices the window draws between, scan_cpu = the measuring itself
            self.sc = e.value
            if self.re_fp is not None and RE.enabled(): RE.store(bpy.data.objects[S["rig"]], self.re_fp, scan=self.sc)   # V611 (RE-2): kept for the next entry (a scan that raised never gets here)
            look.prime_weights(self.world); RE.ph("prime"); S["scan"] = self.sc; S["scan_ms"] = self.sc.ms; self.P = self.world.read(); RE.ph("read"); self.ov.progress = None; self.ov.msg = self.HINT; S["ready"] = True   # V611 (R-S12): look.prime_weights above reads every vertex group weight once, not at the first Bend hover
            context.window_manager.event_timer_remove(self.timer); self.timer = None
            log("scan: %d controls kept (%d duplicates dropped), %d depsgraph evals, %.0f ms, head %.3f m, %d verts" % (len(self.sc.names), self.sc.dropped, self.sc.n_eval, self.sc.ms, S["head_h"], self.world.N))
        except RuntimeError as e: self.report({'ERROR'}, str(e)); log(str(e)); self.finish(context); return {'CANCELLED'}
        context.area.tag_redraw(); return {'RUNNING_MODAL'}

    # -------- helpers
    def inside(self, event):
        r = self.region
        for o in self.area.regions:   # sidebar, tool shelf and headers lie over the 3D view: their clicks are theirs
            if o.type != 'WINDOW' and o.width > 1 and o.height > 1 and o.x <= event.mouse_x < o.x + o.width and o.y <= event.mouse_y < o.y + o.height: return False
        return 0 <= event.mouse_region_x < r.width and 0 <= event.mouse_region_y < r.height
    def pick_vertex(self, context, co):
        o, d = region_ray(context, co)
        ok, loc, nrm, idx, ob, mat = context.scene.ray_cast(context.evaluated_depsgraph_get(), Vector(o), Vector(d))
        if not ok or ob is None: return None
        name = ob.name
        if name not in self.world.names: return None
        a, b = self.world.obj_of(name); loc = np.array(loc)
        k = int(np.argmin(np.linalg.norm(self.P[a:b] - loc, axis=1))) + a
        return k
    def refresh_overlay(self, ci):
        S = self.S
        if ci is None: self.ov.set_area(self.P, self.world.tris, None); return
        bc = look.bone_color(S["rig"], self.sc.names[ci])   # V611 (P8): Bone Colors: the control's own bone colour instead of the blue-to-orange level colour (None = off or default colour)
        self.ov.set_area(self.P, self.world.tris, self.sc.W[ci], bc if bc is not None else level_color(S.get("ci_pos", 0), len(S["cands"])), key=(ci, S.get("ci_pos", 0), len(S["cands"]), bc))
    def set_choice(self, context, pos):
        S = self.S; cands = S["cands"]
        if not cands: S["choice"] = None; self.refresh_overlay(None); self.ov.label = ""; self.ov.shape = None; return
        pos = max(0, min(len(cands) - 1, pos)); S["ci_pos"] = pos; ci = cands[pos]; S["choice"] = ci
        if ci == BODY:
            S["choice"] = None; self.refresh_overlay(None); self.ov.shape = None; self.ov.slider = (pos, len(cands), "Full body"); self.ov.label_col = (1.0, 0.8, 0.45)
            self.ov.label = ""; return   # the body tool names its joint itself
        n = len(cands); col = look.bone_color(S["rig"], self.sc.names[ci]) or level_color(pos, n); self.ov.label_col = tuple(0.45 + 0.55 * x for x in col)   # a light tint of the level colour: readable on skin
        self.ov.label = "%s   %d %%%s" % (self.sc.names[ci], round(100 * level_share(pos, n)), "")   # V611 (B7): the word "held" is gone (the level gizmo shows a pin dot)
        self.ov.shape = (S["rig"], self.sc.names[ci]); self.ov.near = self.near_controls(ci); self.ov.slider = (pos, n, self.sc.names[ci])
        self.refresh_overlay(ci)
    def near_controls(self, ci):
        if self.v is None or not bpy.context.window_manager.facegrab_nearby: return []
        rig = bpy.data.objects[self.S["rig"]]; M = np.array(rig.matrix_world); here = self.P[self.v]; rad = bpy.context.window_manager.facegrab_near_radius * self.S["head_h"]
        return [n for i, n in enumerate(self.sc.names) if i != ci and np.linalg.norm(M[:3, :3] @ np.array(rig.pose.bones[n].matrix.translation) + M[:3, 3] - here) < rad]
    def show_slider(self):
        self.ov.slider_t = time.perf_counter(); self.ov.wake()
        if self.S["cands"]: self.ov.share = None
        else: self.ov.share = bpy.context.window_manager.facegrab_level / 100; self.ov.slider = (0, 0, "Full body" if bpy.context.window_manager.facegrab_body else "Level")   # V611 (R-B1): with Full Body on the gizmo shows the body silhouette, so the state is seen   # V611 (B7): the header slider with nothing under the mouse also shows the gizmo
    def step_level(self, context, d):
        """One control broader (d = 1) or smaller (d = -1), stopping at both ends; d = 0 = automatic again, the only way back to it."""
        S = self.S; n = len(S["cands"])
        wm_ = context.window_manager
        if d == 0: self.set_level(context, None); return
        if d > 0 and (n == 0 or S.get("ci_pos", 0) >= n - 1): wm_.facegrab_body = True; self.ov.msg = "Full Body on  (Ctrl + wheel down or Page Down leaves it)"; self.show_slider(); self.redraw_headers(); return   # V611 (P1): one step up from the top (or with nothing on offer under the mouse) is Full Body: Ctrl + wheel up reaches it
        if n: p = max(0, min(n - 1, S.get("ci_pos", 0) + d)); S["choice"] = None; self.set_level(context, level_share(p, n) if n > 1 else (1.0 if d > 0 else 0.0))
    def set_level(self, context, level):
        S = self.S; S["level"] = level; cands = S["cands"]; wm = context.window_manager
        # V611 (M): C5's S["level_t"] stamp is gone: B's overlay stamp ov.slider_t (set in show_slider below) is the one and only "level changed just now" mechanism; it already shows the gizmo with nothing under the mouse (B7)
        if cands: self.set_choice(context, level_pos(self.sc, cands, self.v, level, S.get("choice")))
        if cands and level is None and BRIDGE and BRIDGE.get("prefer_body") and S.get("pb_xy"):   # V611 (I2): back to the automatic level (Home / Auto): the body-first rule applies at once at the mouse, not only after the next mouse move
            S["prefer_body"] = bool(BRIDGE["prefer_body"](self, context, S["pb_xy"][0], S["pb_xy"][1], cands)); S["pb_v"] = self.v
            if S["prefer_body"]: self.set_choice(context, len(cands) - 1)
        S["quiet"] = True; wm.facegrab_level = 100 * (level if level is not None else level_share(S.get("ci_pos", 0), len(cands)) if cands else 0.5); S["quiet"] = False; (sync_body(wm) if level is not None else release_body(wm))   # V611 (M14): Full Body follows the level   # V611 (P1): the AUTOMATIC level never turns Full Body on (a spot with only the body on offer has share 1.0 and switched it on by itself, then nothing could leave it); only a held level at the top does   # the header slider follows
        self.show_slider(); self.redraw_headers()
        for w_ in wm.windows:   # V611 (C5): every 3D view redraws, not only the one of the tool (a second window showing the same scene would keep the old slider)
            for a_ in w_.screen.areas:
                if a_.type == 'VIEW_3D': a_.tag_redraw()
    def leave_full_body(self, context, event):
        """V611 (P1): Ctrl + wheel down while Full Body is on: Full Body goes off and the level steps to one control below the top of what is offered under the mouse (the offered list is empty while Full Body is on, so it is made first). With nothing offered there: 80 %."""
        S = self.S; wm = context.window_manager
        self.ov.msg = self.HINT; release_body(wm); S["level"] = None   # V611 (G5): Full Body off WITHOUT the property update (body_update ran set_level(None) here: the level was written twice per notch, once automatic and once final); the set_level below writes the final one
        S["let_go"] = None; self.v = None; self.hover(context, event); n = len(S["cands"])
        if n > 1: S["choice"] = None; self.set_level(context, level_share(n - 2, n))
        elif n == 0: S["choice"] = None; self.set_level(context, 0.8)
        else: self.show_slider(); self.redraw_headers()
    def reset_control(self, context):
        """The control under the mouse (or the last one moved) back to the rig's rest values: the way out of a lock or a twist."""
        S = self.S; name = self.sc.names[S["choice"]] if S.get("choice") is not None else S.get("last")
        if name is None: return
        pb = bpy.data.objects[S["rig"]].pose.bones[name]; qm = pb.rotation_mode; import v611_keys as VK; snap0_ = snapshot(pb)   # V611 (K1): the values before the reset, for the hold key of a never keyed channel
        pb.location = [x if pb.lock_location[i] else 0.0 for i, x in enumerate(pb.location)]; pb.scale = [x if pb.lock_scale[i] else 1.0 for i, x in enumerate(pb.scale)]
        if qm == 'QUATERNION': pb.rotation_quaternion = (1, 0, 0, 0)
        elif qm != 'AXIS_ANGLE': pb.rotation_euler = [x if pb.lock_rotation[i] else 0.0 for i, x in enumerate(pb.rotation_euler)]
        if context.scene.tool_settings.use_keyframe_insert_auto or self.key_always:
            kb_ = VK.KeyBatch(bpy.data.objects[S["rig"]])   # V611 (K1)
            for path in ("location", "rotation_quaternion" if qm == 'QUATERNION' else "rotation_euler", "scale"):
                kb_.key(pb, path, context.scene.frame_current, VK.before_from_snap(snap0_, path), group=name)
            kb_.done()
        bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="Face Grab: reset " + name); self.P = self.world.read(); self.ov.msg = name + " is back to its rest values"
        self.refresh_overlay(S.get("choice")); self.area.tag_redraw()
    def hover(self, context, event):
        t0 = time.perf_counter(); S = self.S
        hm_ = getattr(context.window_manager, "puppet_hands", None)   # V611 (P9): switching Puppet / Controls for the hands under a parked mouse left the old candidate list until the pointer reached another skin point (hover only recomputes on a new vertex): the mode change forgets the vertex
        if hm_ != S.get("hands_seen"): S["hands_seen"] = hm_; self.v = None
        if S.get("let_go"):   # just released: the moved control stays chosen until the mouse really leaves, so Backspace means that one
            if math.hypot(event.mouse_region_x - S["let_go"][0], event.mouse_region_y - S["let_go"][1]) < 12: return
            S["let_go"] = None
        v = self.pick_vertex(context, (event.mouse_region_x, event.mouse_region_y))
        if v != self.v:
            self.v = v; S["hover"] = v
            if v is None: S["cands"] = []; self.set_choice(context, 0)
            else:
                cands = candidates_at(self.sc, v); S["cands"] = cands
                self.set_choice(context, level_pos(self.sc, cands, v, S.get("level"), S.get("choice")))
        if BRIDGE and BRIDGE.get("prefer_body") and v is not None and S["cands"]:   # V611 (I2): Puppet hands mode: a press on or near a solver joint dot, or on hand skin whose controls are only palm / master controls, belongs to the body tool by default; the highlight follows the same rule (the body tool's own highlight shows, nothing of the face grab), so a press never surprises. Ctrl + wheel (a held level) still reaches the palm and master controls
            S["pb_xy"] = (event.mouse_region_x, event.mouse_region_y); pf_ = bool(BRIDGE["prefer_body"](self, context, S["pb_xy"][0], S["pb_xy"][1], S["cands"]))
            if pf_ != S.get("prefer_body") or (pf_ and v != S.get("pb_v")):   # a new skin point re-chose with the level rule just above: the body rule is applied again on top
                S["prefer_body"] = pf_; S["pb_v"] = v; self.set_choice(context, len(S["cands"]) - 1 if pf_ else level_pos(self.sc, S["cands"], v, S.get("level"), S.get("choice")))
        elif S.get("prefer_body"): S["prefer_body"] = False
        self.ov.label_xy = (event.mouse_region_x, event.mouse_region_y)
        self.hover_ms.append((time.perf_counter() - t0) * 1e3); S["hover_ms"] = self.hover_ms; context.area.tag_redraw()

    def start_drag(self, context, event):
        S = self.S
        multi = BRIDGE["multi"](self, context, event) if BRIDGE else None   # an elastic finger pull or a bendy bone: several channels share the grab
        if multi is None and (self.v is None or S.get("choice") is None): return False
        rig = bpy.data.objects[S["rig"]]
        o, d = region_ray(context, (event.mouse_region_x, event.mouse_region_y)); n = d / np.linalg.norm(d)
        self.dr = multi(n) if multi else Drag(rig, self.world, S["choice"], self.sc, self.v, n, turn=context.window_manager.facegrab_mode in {'ROTATE', 'TWIST'})
        self.mode = context.window_manager.facegrab_mode; S["last"] = self.dr.name; self.mouse0 = (event.mouse_region_x, event.mouse_region_y); self.fine_pt = None
        if self.mode == 'SCALE' and all(self.dr.pb.lock_scale): self.ov.msg = self.dr.name + " cannot be scaled (locked by the rig)"; self.dr = None; return True
        self.dr.v_world0 = self.P[self.v if self.v is not None else 0].copy(); self.step_ms = []
        den = float(d @ n); self.dr.pt0 = o + d * (float((self.dr.v_world0 - o) @ n) / den)
        S["drag"] = self.dr; S["start_snapshot"] = snapshot(self.dr.pb)
        self.ov.msg = "%s %s  (Esc / right click = cancel)" % ({"MOVE": "moving", "ROTATE": "rotating", "SCALE": "scaling", "BEND": "shaping", "TWIST": "rotating"}[self.mode], self.dr.name)
        return True
    def drag_to(self, context, event):
        t0 = time.perf_counter(); dr = self.dr
        o, d = region_ray(context, (event.mouse_region_x, event.mouse_region_y))
        n = dr.n; denom = float(d @ n)
        if abs(denom) < 1e-6: return
        t = float((dr.v_world0 - o) @ n) / denom; pt = o + d * t         # mouse ray hits the view plane through the grabbed point's start
        target = dr.v_world0 + (pt - dr.pt0)                           # relative motion: the grab never jumps (the mouse may be a few mm off the vertex)
        fine = 0.25 if context.window_manager.facegrab_fine else 1.0   # Fine: a quarter of the mouse travel, switchable in the middle of a drag
        if self.fine_pt is None: self.fine_pt = dr.v_world0.copy(); self.fine_acc = dr.v_world0.copy(); self.m_pt = self.mouse0; self.m_acc = 0.0
        self.fine_acc += (target - self.fine_pt) * fine; self.fine_pt = target.copy(); target = self.fine_acc.copy()
        if self.mode == 'SCALE':   # right or up = bigger, 200 px = double
            m = (event.mouse_region_x, event.mouse_region_y); self.m_acc += (m[0] - self.m_pt[0] + m[1] - self.m_pt[1]) * fine; self.m_pt = m
            dr.scale_to(min(8.0, max(0.1, 2.0 ** (self.m_acc / 200.0)))); miss = 0.0
            if getattr(dr, 'note', ''): self.ov.msg = dr.note   # V611 (SC-4): a rig that will not hold the rule (children keep their size) or ignores the scale says so on the HUD instead of leaving offsets
        else: miss = dr.solve(target)
        self.P = dr.P
        self.S["miss_m"] = miss; self.S["target"] = target; S_ = self.S
        if hasattr(dr, "glow") and self.mode == 'BEND' and S_.get("bend"): look.bend_look(self, S_["bend"], dr.key_)   # V611 (B4): the same two colours while the bend drag runs
        elif hasattr(dr, "glow"): self.ov.set_area(self.P, self.world.tris, dr.glow, look.bone_color(S_["rig"], self.dr.name) or tuple(C_HIGH), key=dr.key_)   # V611 (P8)
        else: self.refresh_overlay(self.S["choice"])
        self.step_ms.append((time.perf_counter() - t0) * 1e3); self.S["step_ms"] = self.step_ms
        context.area.tag_redraw()
    def end_drag(self, context, commit):
        S = self.S; dr = self.dr; self.dr = None; S["drag"] = None
        if commit:
            keyed = []
            if context.scene.tool_settings.use_keyframe_insert_auto or self.key_always: keyed = dr.key(context.scene.frame_current)
            S["keyed"] = keyed; S["changed"] = dr.changed()
            bpy.ops.ed.undo_push(message="Face Grab: " + dr.name)
        else:
            dr.cancel(); S["changed"] = []
        bpy.context.view_layer.update(); self.P = self.world.read()
        self.ov.msg = self.HINT
        if BRIDGE: BRIDGE["after"](dr, commit)
        self.refresh_overlay(S.get("choice")); context.area.tag_redraw()

    def cancel(self, context):   # V611 (R2-S2): Blender calls this when the modal is removed while it runs (window closed, quit, File > Open): the same clean-up as every other exit (the tool never wrote anything that needs it later, but the muted constraints and Simplify must go back)
        self.finish_safe(context)
    def finish(self, context):
        if getattr(self, "_finished", False): return   # V611 (R2-S3): idempotent: a draw error ran it from a timer AND from the modal's dead branch (and a cancel() can follow a finish): the second run overwrote KEEP["muted"] with False, so a Restart did not mute again
        self._finished = True; self.gone = True   # V611 (R2-S3): a finished operator must leave at its next event. After a draw error the clean-up ran from a timer and the old modal stayed registered; a Restart cleared the shared state (no more "dead"), so this zombie came back to life, set running = True again and the watch never relaunched the tool after a later tool or mode switch
        if self.dr: self.end_drag(context, False)
        look.release_icons()   # V611 (R-S13): the icon textures go with the tool (no image data was ever made, see look.preload_icons)
        if BRIDGE and BRIDGE.get("on_finish"): BRIDGE["on_finish"]()   # V611 (R-S13, R-N4): scene Simplify, the GPU subdivision preference and the header's mode settings go back to what they were
        if self.timer: context.window_manager.event_timer_remove(self.timer); self.timer = None
        self.hold_keys(context, False, False, False)
        self.ov.remove(); context.area.tag_redraw(); self.S["running"] = False

    def hold_keys(self, context, ctrl, shift, alt=False):
        """Holding a key lights its button in the tool settings for that moment; letting go brings the chosen button back. Clicking the button keeps it, so a pen alone is enough."""
        S = self.S; wm = context.window_manager
        if S.get("rmb"): return   # an Alt / Ctrl + right button drag owns the mode until it ends
        if BRIDGE:   # Alt = twist, on the body
            import v611_gestures as G_   # V611 (H2): Alt lights Twist only when Alt + left drag is the tool's on this keymap
            if alt and not ctrl and G_.is_live("twist") and S.get("held_t") is None and S.get("held") is None: S["held_t"] = wm.facegrab_mode; wm.facegrab_mode = 'TWIST'; self.redraw_headers()
            elif not alt and S.get("held_t") is not None:
                if wm.facegrab_mode == 'TWIST': wm.facegrab_mode = S["held_t"]
                S["held_t"] = None; self.redraw_headers()
            if S.get("held_t") is not None: ctrl = False
        if ctrl and S.get("held") is None: S["held"] = wm.facegrab_mode; wm.facegrab_mode = 'ROTATE'; self.redraw_headers()
        elif not ctrl and S.get("held") is not None:
            if wm.facegrab_mode == 'ROTATE': wm.facegrab_mode = S["held"]   # a mode clicked meanwhile wins
            S["held"] = None; self.redraw_headers()
        if shift and S.get("held_fine") is None: S["held_fine"] = wm.facegrab_fine; wm.facegrab_fine = True; self.redraw_headers()
        elif not shift and S.get("held_fine") is not None: wm.facegrab_fine = S["held_fine"]; S["held_fine"] = None; self.redraw_headers()
    def redraw_headers(self):
        for r in self.area.regions: r.tag_redraw()
    def gate(self, context, event):
        """Inside the Puppet Pose window: who gets this event? Returns None when the face goes on with it, else the modal result."""
        S = self.S; on_body = lambda: not S["cands"] or S["cands"][S.get("ci_pos", 0)] == BODY
        if not self.inside(event) or BRIDGE["busy"](): S["stale"] = True; return {'PASS_THROUGH'}
        if not BRIDGE["tool"](context):   # another tool is active: no keys, no highlight
            if self.ov.layers or self.ov.label: S["cands"] = []; self.v = None; S["bend"] = None; self.set_choice(context, 0); self.ov.outl.clear()
            S["stale"] = True; return {'PASS_THROUGH'}
        r_ = BRIDGE["first"](self, context, event)   # Bend mode, Full Body mode and Backspace on the body
        if r_: return r_
        if event.type == 'MOUSEMOVE':
            if S.get("stale"): bpy.context.view_layer.update(); self.P = self.world.read(); self.ov.key = None; S["stale"] = False   # the body moved since: the skin is somewhere else
            self.hover(context, event)
            if on_body(): return {'PASS_THROUGH'}
            BRIDGE["clear_hover"](); return {'RUNNING_MODAL'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.ctrl and not event.alt and (S["cands"] or event.type == 'WHEELUPMOUSE'): return None   # the level also steps back down from the full body   # V611 (P1): Ctrl + wheel up with nothing on offer reaches Full Body
        if event.type in {'HOME', 'PAGE_UP', 'PAGE_DOWN'} and S["cands"]: return None
        if on_body() or event.type not in {'LEFTMOUSE', 'BACK_SPACE'}: S["stale"] = event.type not in {'TIMER', 'LEFTMOUSE'} or event.value == 'RELEASE' or S.get("stale"); return {'PASS_THROUGH'}
        return None
    def modal(self, context, event):
        """V611 (R-S1): every error inside the modal ends the tool cleanly (fail_tool): no zombie with frozen draw handlers, a running stroke or drag is cancelled, and the header offers Restart."""
        if getattr(self, "gone", False): return {'CANCELLED'}   # V611 (G2): the tool was ended from outside (another toolbar tool, Object Mode, File > Open: face_bridge.end_tool did the clean-up); this old modal only leaves, a new run has its own state
        if self.S.get("dead"): self.finish_safe(context); return {'CANCELLED'}
        try: return self._modal(context, event)
        except Exception:
            fail_tool(self.S, "modal"); self.finish_safe(context); return {'CANCELLED'}
    def finish_safe(self, context):
        S = self.S; S["smooth"] = None
        try:
            if self.dr: self.end_drag(context, False)
        except Exception: self.dr = None; S["drag"] = None
        try: self.finish(context)
        except Exception: S["running"] = False
    def _modal(self, context, event):
        S = self.S; S["running"] = True
        if self.sc is None:   # still measuring: the window draws, Esc leaves, everything else waits
            if event.type == 'ESC': self.gen.close(); self.finish(context); return {'CANCELLED'}
            return self.scan_slice(context) if event.type == 'TIMER' else {'RUNNING_MODAL'}
        if S.get("smooth"): import c_input; return c_input.smooth_event(self, context, event)   # V611 (C3): a Smooth stroke owns every event until the button is let go (also outside the view), before the gate and the keys
        if S.get("rmb") and not self.dr: context.window_manager.facegrab_mode = S.pop("rmb"); self.redraw_headers()
        if event.type == 'RIGHTMOUSE' and event.value == 'RELEASE' and self.dr and S.get("rmb"): self.end_drag(context, True); return {'RUNNING_MODAL'}
        self.hold_keys(context, event.ctrl, event.shift, event.alt)
        if event.type == 'MOUSEMOVE': self.ov.mouse_xy = (event.mouse_region_x, event.mouse_region_y); self.ov.mouse_in = self.inside(event)   # V611 (B5): where the mode glyph and the drag line end
        if BRIDGE and not self.dr:
            g = self.gate(context, event)
            if g: return g
        wheel = {'WHEELUPMOUSE': 1, 'WHEELDOWNMOUSE': -1}.get(event.type)
        if wheel and self.inside(event) and event.ctrl and not event.alt:   # Ctrl + wheel = level; the plain wheel stays navigation (hands-on 2026-12-17)
            if not self.dr: self.step_level(context, wheel)
            return {'RUNNING_MODAL'}
        if wheel and self.dr: return {'PASS_THROUGH'}   # V611 (G2): the plain wheel is navigation also during a face drag (it was swallowed). Ctrl + wheel was taken above and does nothing mid-drag. The drag takes the view of each mouse move, so a zoom in between does not make it jump
        if event.type == 'MIDDLEMOUSE' or wheel or event.type.startswith("NUMPAD"): return {'RUNNING_MODAL'} if self.dr else {'PASS_THROUGH'}
        if event.type == 'BACK_SPACE' and event.value == 'PRESS' and self.inside(event) and not self.dr: self.reset_control(context); return {'RUNNING_MODAL'}
        if event.type == 'ESC' and event.value == 'PRESS':
            if self.dr: self.end_drag(context, False); return {'RUNNING_MODAL'}
            return {'PASS_THROUGH'}   # V611 (G4): Esc at idle does nothing to the tool (it ended the face / header layer for the rest of the session, spec M20); an Esc during a drag cancels the drag (above)
        if event.type == 'RIGHTMOUSE' and event.value == 'PRESS' and self.dr and not S.get("rmb"):
            self.end_drag(context, False); return {'RUNNING_MODAL'}
        if not self.inside(event) and not self.dr: S["stale"] = True; return {'PASS_THROUGH'}   # outside (timeline, sidebar) the pose may change: read it again on return
        if event.type == 'MOUSEMOVE':
            if self.dr: self.drag_to(context, event)
            else:
                bpy.context.view_layer.update(); self.P = self.world.read() if S.get("stale") else self.P; S["stale"] = False
                self.hover(context, event)
            return {'RUNNING_MODAL'}
        if event.type in {'PAGE_UP', 'PAGE_DOWN', 'HOME'} and event.value == 'PRESS' and not self.dr:   # the same steps without a wheel
            self.step_level(context, {'PAGE_UP': 1, 'PAGE_DOWN': -1, 'HOME': 0}[event.type]); return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS' and not self.dr:
            if self.start_drag(context, event): return {'RUNNING_MODAL'}
            return {'PASS_THROUGH'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and self.dr:
            self.end_drag(context, True); S["let_go"] = (event.mouse_region_x, event.mouse_region_y); return {'RUNNING_MODAL'}
        if event.type == 'Z' and event.ctrl: S["stale"] = True   # data is reloaded by undo: re-read positions at the next mouse move
        return {'PASS_THROUGH'}

def fail_tool(S, where):
    """V611 (R-S1): a Python error in the modal or in a draw callback: print it once, remember it (the header then offers Restart) and mark the tool dead; the modal (or a timer, when it was a draw) cleans up."""
    import traceback
    if not S.get("dead"):
        S["dead"] = True; S["error"] = traceback.format_exc(); print("PUPPET ERROR (face grab, %s):\n%s" % (where, S["error"]), flush=True)
        if where == "draw":
            def clean():
                try:   # V611 (R2-S3): the timer has no area: finish() raised at context.area.tag_redraw() after the overlay was removed; run it with the tool's own window, area and region
                    op_ = S["ops"]; win_ = next((w_ for w_ in bpy.context.window_manager.windows if S.get("area") in list(w_.screen.areas)), bpy.context.window_manager.windows[0])
                    with bpy.context.temp_override(window=win_, area=S.get("area"), region=op_.region): op_.finish_safe(bpy.context)
                except Exception: S["running"] = False
                return None
            bpy.app.timers.register(clean, first_interval=0.0)

class FACEGRAB_OT_restart(bpy.types.Operator):
    """The Puppet grab stopped after an error (see the console): start it again"""
    bl_idname = "facegrab.restart"; bl_label = "Restart Puppet"; bl_options = {'INTERNAL'}
    def execute(self, context):
        rig = FACEGRAB_OT_run.S.get("rig", ""); RE.clear("restart"); return bpy.ops.facegrab.run('INVOKE_DEFAULT', rig_name=rig)   # V611 (RE-3): Restart = everything is measured again

class FACEGRAB_OT_reset(bpy.types.Operator):
    """Put the WHOLE character back to rest: every body joint, face and finger control, bendy curve and scale, in one undo step (pins stay). Backspace over a part resets only that part"""
    bl_idname = "facegrab.reset"; bl_label = "Reset"; bl_options = {'INTERNAL'}
    def execute(self, context):
        S = FACEGRAB_OT_run.S
        if not S.get("running") or not S.get("ready") or S.get("dead"): return {'CANCELLED'}   # V611 (R-S1): never touch a dead operator
        # V611 (C2): the header button cannot know a hovered part (the mouse is on the header), so it resets everything; it only reset the last moved control before
        import c_input, puppet_window as PW; c_input.reset_all(context, S, PW.CORE); S["stale"] = True; S["last"] = None; S["ops"].P = S["ops"].world.read(); S["ops"].refresh_overlay(S.get("choice")); S["ops"].area.tag_redraw(); return {'FINISHED'}
class FACEGRAB_OT_auto(bpy.types.Operator):
    """Let the tool choose the level again"""
    bl_idname = "facegrab.auto"; bl_label = "Automatic Level"; bl_options = {'INTERNAL'}
    def execute(self, context):
        S = FACEGRAB_OT_run.S
        if not S.get("running") or not S.get("ready") or S.get("dead"): return {'CANCELLED'}   # V611 (R-S1)
        S["ops"].set_level(context, None); return {'FINISHED'}
_SYNC = [False]
def sync_body(wm):
    """V611 (M14): ONE state for Full Body and the top of the level: Full Body is on exactly when the level is 100 %. The Full Body button is the property facegrab_body (every old reader keeps working) and both sides keep each other in step here."""
    if _SYNC[0]: return
    _SYNC[0] = True
    try: wm.facegrab_body = wm.facegrab_level >= 99.5
    finally: _SYNC[0] = False
def release_body(wm):
    """V611 (P1): Full Body off without touching the level (the automatic level, a held level below the top)."""
    if _SYNC[0]: return
    _SYNC[0] = True
    try: wm.facegrab_body = False
    finally: _SYNC[0] = False
def body_update(wm, context):
    if _SYNC[0]: return
    S = FACEGRAB_OT_run.S; _SYNC[0] = True
    try:
        if wm.facegrab_body: wm.facegrab_level = 100.0   # the level's own update below moves the grab to the top
        elif wm.facegrab_level >= 99.5 and S.get("running") and S.get("ready"): S["ops"].set_level(context, None)   # off again: back to the automatic level
    finally: _SYNC[0] = False
def level_update(wm, context):
    S = FACEGRAB_OT_run.S; sync_body(wm)   # V611 (M14)
    if S.get("running") and S.get("ready") and not S.get("quiet") and not S.get("dead"): S["choice"] = None; S["ops"].set_level(context, wm.facegrab_level / 100)
def look_update(wm, context):
    """V611 (B1): style, tightness and opacity are read at every draw, so a change only needs a redraw (the old redraw_update rebuilt the highlight from the chosen control, which faded away the Full Body hand and the bend highlight, as they have no chosen control)."""
    S = FACEGRAB_OT_run.S
    if S.get("running") and S.get("ready"): S["ops"].area.tag_redraw()
def redraw_update(wm, context):
    S = FACEGRAB_OT_run.S
    if S.get("running") and S.get("ready"):
        o = S["ops"]; o.ov.outl.clear()
        if S.get("choice") is not None: o.ov.near = o.near_controls(S["choice"])
        o.refresh_overlay(S.get("choice")); o.area.tag_redraw()

classes = (FACEGRAB_OT_run, FACEGRAB_OT_restart, FACEGRAB_OT_reset, FACEGRAB_OT_auto)
def register():
    for c in classes:
        try: bpy.utils.register_class(c)
        except ValueError: pass
    W = bpy.types.WindowManager; P = bpy.props
    W.facegrab_mode = P.EnumProperty(name="Mode", items=[('MOVE', "Move", "Push and pull the skin", 'TRANSFORM_MOVE', 0), ('ROTATE', "Rotate", "Turn the control on its pivot (hold Ctrl)", 'TRANSFORM_ROTATE', 1), ('SCALE', "Scale", "Scale the control or the limb: drag right or up to make it bigger (Ctrl + right mouse button)", 'TRANSFORM_SCALE', 2), ('BEND', "Bend", "Shape a bendy bone: grab near one of its ends to curve that end, the middle to bow all of it (Alt + right mouse button)", 'BEND', 3), ('TWIST', "Twist", "Twist a body part about its own length (hold Alt)", 'MOD_SCREW', 4), ('SMOOTH', "Smooth", "Drag over a part to relax it gradually towards its rest pose, strongest under the centre of the brush, like sculpting (hold Shift before you press)", 'MOD_SMOOTH', 5)], default='MOVE', update=lambda wm, c: BRIDGE and BRIDGE["mode"](wm.facegrab_mode))   # V611 (H1): Scale is Ctrl + right button, Bend is Alt + right button (v611_gestures.TABLE is the one list)
    W.facegrab_body = P.BoolProperty(name="Full Body", description="Pull the whole body from anywhere, also from the face and the fingers: the top of the Level slider (moving the slider below the top releases it)", default=False, update=body_update)   # V611 (M14): one state with the level
    W.facegrab_elastic = P.FloatProperty(name="Elastic", description="How much the neighbouring fingers and the palm follow a pulled finger", default=0.4, min=0.0, max=1.0, subtype='FACTOR')
    W.facegrab_style = P.EnumProperty(name="Highlight Style", items=[('SOFT', "Soft", "A gradient: stronger where the control moves the skin more"), ('CRISP', "Crisp", "The same gradient with a tighter, firmer edge (set with Tightness)")], default='SOFT', update=look_update)
    W.facegrab_tight = P.FloatProperty(name="Tightness", description="Crisp style: how firm the edge of the highlight is (0 = like Soft, 1 = an almost hard but smooth edge)", default=0.6, min=0.0, max=1.0, subtype='FACTOR', update=look_update)   # V611 (B1)
    W.facegrab_nearby = P.BoolProperty(name="Nearby Controls", description="Also show the shapes of the controls around the one that takes the grab", default=False, update=redraw_update)
    W.facegrab_near_radius = P.FloatProperty(name="Radius", description="How far around the grabbed point controls are shown, as a share of the head height", default=0.35, min=0.05, max=2.0, subtype='FACTOR', update=redraw_update)
    W.facegrab_fine = P.BoolProperty(name="Fine", description="Move at a quarter of the mouse travel (hold Shift)", default=False)
    W.facegrab_level = P.FloatProperty(name="Level", description="Which control takes the grab: 0 % is the smallest under the mouse, 100 % the broadest", default=50, min=0, max=100, precision=0, subtype='PERCENTAGE', update=level_update)
    W.puppet_bone_colors = P.BoolProperty(name="Bone Colors", description="Draw the highlight and the lines of a joint or control in that bone's own colour (its colour set in the rig) instead of the blue-to-orange level colour. Bones with the default colour keep the level colour", default=False, update=redraw_update)   # V611 (P8)
    W.facegrab_show_control = P.BoolProperty(name="Show Control", description="Show the rig's own shape of the control that takes the grab", default=False, update=redraw_update)
    W.facegrab_opacity = P.FloatProperty(name="Highlight", description="Strength of the highlight", default=1.0, min=0.0, max=2.0, update=look_update)
    import v611a_props; v611a_props.register()   # V611 (A3, A4, A5): puppet_hands, puppet_body_elastic, puppet_mirror, registered with the other window manager props (their UI is drawn by other slices)
