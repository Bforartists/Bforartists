"""bend2.py - V611 (BB): bendy bones as CHAINS, grabbed point follows the mouse, reset of exactly what Bend changed.
Used by hand_bend.bend_target / bend_drag / reset_bend_at / bend_parts (same interface as before).

Why (the findings behind it):
 * A Rigify limb is two or three bendy DEF bones in a row (upper_arm + upper_arm.001, forearm + forearm.001): bending ONE of them leaves a kink at the join and the other
   half does not follow, so Bend looked odd. Here the connected bendy bones with the same name stem are ONE chain (Chain); start / middle / end mean the whole chain.
 * A skin mesh with a Subsurf or Solidify modifier shows more points than it has vertices: the old code gave up ("bends None" on biped_heavy: shirt, trousers, shoes, hair are
   solidified). Here every shown point is mapped to the vertex it came from (first n shown points ARE the vertices, the rest take the nearest one).
 * The old test measured one fixed bone while the mouse grabbed its neighbour (the forearm's second half): that was the "[0. 0. 0. 0.]" of biped_light, not a dead property. The curve properties
   of the DEF bones are NOT driven in any test rig; a bone whose curve properties ARE driven (or that has custom handles) is bent through its tweak / handle control instead.
Mechanism per node, decided when the chain is read (scan time, cached per rig):
   CURVE  : the pose bone's own bbone_curvein/out x,z (keyed like any property). Tied at inner joins (nullspace of the measured tangent mismatch) so the tangents stay continuous.
   HANDLE : the custom handle bone of the bendy bone (bbone_custom_handle_*), its x/z location, when the curve properties are driven.
   TWEAK  : the control bone the DEF bone copies / stretches to (Rigify tweak), its x/z location: the middle of a multi-bone chain bows by it, and it is the fallback when CURVE is dead.
Parts: start / middle / end of the whole chain (thirds, hysteresis 0.03) and "elbow" = the join between two chains (symmetric rounding: end of the upper chain and start of the lower chain both bulge the same way).
Invariant: only properties listed in ChainDrag.props are written; cancel() restores them exactly; the first value of every written property is logged in LOG for reset_bend_at."""
import bpy, re
import numpy as np
import face_grab as fg

BB = ("bbone_curveinx", "bbone_curveinz", "bbone_curveoutx", "bbone_curveoutz")
STATE = dict(chains={}, part={}, ties={}, info={})
LOG = {}          # (rig session_uid, bone, path, index) -> [value before Bend first touched it, chains, last value written]   # V611 (R2-S4): keyed by the rig's session_uid, not its name: renaming the rig lost the log, and Backspace then left the tweak / handle controls Bend had moved while saying "the bend is cleared"
THIRD = 1.0 / 3.0; HYST = 0.03; NO_TWEAK = False; HYBRID = True   # NO_TWEAK: test switch, bend the middle with curve properties only
NO_JACOBIAN = False   # V611 (R2-B1): TEST SWITCH ONLY (negative control of bend_test): the measured Jacobian is zeroed, so the grabbed point cannot follow the mouse and the 'follows the mouse' check must FAIL

def reset_state():
    """V611 (R2-S4): forget every cache (chains, mechanisms, saturation, ties, hysteresis); LOG stays (it is what Backspace needs). Called when the tool starts or restarts."""
    STATE.clear(); STATE.update(chains={}, part={}, ties={}, info={})

# ------------------------------------------------------------------ chains
class Chain:
    """Connected bendy deform bones with one name stem, head to tail. nodes 0..m (m bones)."""
    def __init__(s, idx, bones): s.idx = idx; s.bones = bones; s.m = len(bones); s.prev = None; s.next = None   # prev / next = Chain joined by a connected bone with another stem (the elbow)

def _stem(n): return re.sub(r"\.\d{3}$", "", n)

def chains_of(rig):
    bones = rig.data.bones
    key = (rig.name, tuple((b.name, b.parent.name if b.parent else "", b.use_connect, b.bbone_segments) for b in bones if b.use_deform and b.bbone_segments > 1)); c = STATE["chains"].get(key)   # V611 (R2-S4): a fingerprint of the bendy deform bones, not their number: renaming a bone (same count) left stale names and the next Backspace died with a KeyError; adding or removing a bendy bone gives a new key
    if c is not None: return c
    bendy = [b.name for b in bones if b.use_deform and b.bbone_segments > 1]; bs = set(bendy)
    cont = lambda b: b.parent is not None and b.parent.name in bs and b.use_connect and _stem(b.parent.name) == _stem(b.name)
    kids = {}
    for n in bendy:
        b = bones[n]
        if cont(b): kids.setdefault(b.parent.name, []).append(n)
    used = set(); out = []
    for n in bendy:
        if n in used or cont(bones[n]) and n in kids.get(bones[n].parent.name, [])[:1]: continue   # a bone that continues its parent's chain is not a head (only the first child continues it)
        ch = [n]; used.add(n)
        while ch[-1] in kids: nx = sorted(kids[ch[-1]])[0]; ch.append(nx); used.add(nx)
        out.append(Chain(len(out), ch))
    for n in bendy:   # a bone that was a second child (not continued) still needs a chain
        if n not in used: out.append(Chain(len(out), [n])); used.add(n)
    last = {ch.bones[-1]: ch for ch in out}
    for ch in out:
        p = bones[ch.bones[0]].parent
        if p is not None and p.name in last and bones[ch.bones[0]].use_connect and last[p.name] is not ch: ch.prev = last[p.name]; last[p.name].next = ch
    STATE["chains"][key] = out; return out

def _driven(rig):
    key = ("drv", rig.name, len(rig.animation_data.drivers) if rig.animation_data else 0); d = STATE.get(key)
    if d is None:
        d = set()
        if rig.animation_data:
            for f in rig.animation_data.drivers:
                m = re.match(r'pose\.bones\["(.+?)"\]\.(\w+)', f.data_path)
                if m: d.add((m.group(1), m.group(2)))
        STATE[key] = d
    return d

def _tweak_of(rig, ch, i):
    """The control bone that places node i of chain ch (what the first bone copies / the last bone stretches to), or None. Needs a free x or z location."""
    B = rig.pose.bones; pb = B[ch.bones[i]] if i < ch.m else B[ch.bones[-1]]
    want = 'COPY_TRANSFORMS' if i < ch.m else 'STRETCH_TO'
    for c in pb.constraints:
        if c.type == want and getattr(c, "subtarget", "") in B and getattr(c, "target", None) == rig:
            t = B[c.subtarget]
            if (not t.lock_location[0] or not t.lock_location[2]) and not t.bone.use_deform: return t.name
    return None

def _handle_of(rig, ch, i):
    """Custom handle bone of node i (bbone_custom_handle_start of bone i / _end of bone i-1), or None."""
    bones = rig.data.bones
    if i < ch.m:
        b = bones[ch.bones[i]]
        if b.bbone_handle_type_start != 'AUTO' and b.bbone_custom_handle_start: return b.bbone_custom_handle_start.name
    if i > 0:
        b = bones[ch.bones[i - 1]]
        if b.bbone_handle_type_end != 'AUTO' and b.bbone_custom_handle_end: return b.bbone_custom_handle_end.name
    return None

def _saturates(rig, bone, end):
    """True when the bone's curve property at `end` ('in' | 'out') does NOT grow in proportion (measured on the bone's own curve: turn of a joint near that end for h and 3h, ratio < 2 where 3 is linear).
    Seen on Rigify's ease-0 ends: 0.005 gives 6 mm, 0.06 gives 11 mm of skin shift: a mouse cannot steer that, the tweak there (1 mm per mm) can."""
    key = ("sat", rig.name, bone, end); r = STATE.get(key)
    if r is None:
        pb = rig.pose.bones[bone]; prop = "bbone_curve%sx" % end; n = pb.bone.bbone_segments; jx = int(round(n * (0.2 if end == "in" else 0.8)));   # a joint near the bone end the property belongs to (the saturation shows there)
        h = 0.04 * pb.bone.length; base = getattr(pb, prop); d = []
        yaxis = lambda: np.array(_ev(rig).pose.bones[bone].bbone_segment_matrix(jx, rest=False).col[1][:3]); y0 = yaxis(); y0 /= np.linalg.norm(y0)
        for f in (1, 3):   # the turn of the joint at jx: skin around the bone follows the turn, and the turn is what saturates (positions alone keep growing)
            setattr(pb, prop, base + f * h); y = yaxis(); y /= np.linalg.norm(y); d.append(float(np.arccos(np.clip(y @ y0, -1, 1))))
        setattr(pb, prop, base); _ev(rig); r = STATE[key] = bool(d[1] < 2.0 * max(d[0], 1e-9))
    return r

def _node_saturates(rig, ch, i):
    return (i < ch.m and _saturates(rig, ch.bones[i], "in")) or (i > 0 and _saturates(rig, ch.bones[i - 1], "out"))

def node_mech(rig, ch, i):
    """'CURVE' | 'HANDLE' | 'TWEAK' | None for node i (None: nothing can bend there), chosen once per chain and cached."""
    key = ("mech", rig.name, tuple(ch.bones), i); m = STATE.get(key)   # V611 (R2-S4): keyed by the chain's bones, not its index: an added or deleted bendy bone renumbers the chains and chain k got the mechanism of the old chain k
    if m is not None: return m or None
    drv = _driven(rig); props = []
    if i < ch.m: props += [(ch.bones[i], p) for p in BB[:2]]
    if i > 0: props += [(ch.bones[i - 1], p) for p in BB[2:]]
    if not any(p in drv for p in props):
        m = "CURVE"
        if _node_saturates(rig, ch, i): m = "HANDLE" if _handle_of(rig, ch, i) else "TWEAK" if _tweak_of(rig, ch, i) else "CURVE"   # the curve properties saturate there: the control bone steers instead (CURVE stays when the rig has none)
    elif _handle_of(rig, ch, i): m = "HANDLE"
    elif _tweak_of(rig, ch, i): m = "TWEAK"
    else: m = None
    STATE[key] = m or ""; return m

def mechanisms(rig):
    """{chain bones tuple: [mechanism per node]} for reports."""
    return {tuple(ch.bones): [node_mech(rig, ch, i) for i in range(ch.m + 1)] for ch in chains_of(rig)}

# ------------------------------------------------------------------ mesh <-> shown points
def _src(op, name):
    """For the object `name`: (a, n, src) src[j] = original vertex of shown point j (None when the mesh shows fewer points than it has: no mapping)."""
    a, b = op.world.obj_of(name); ob = bpy.data.objects[name]; n = len(ob.data.vertices); m = b - a
    key = (name, n, m, ob.data.name); t = STATE["info"].get(key)
    if t is None:
        if m == n: src = np.arange(n)
        elif m > n:
            import mathutils
            P = op.P[a:b]; kd = mathutils.kdtree.KDTree(n)
            for i in range(n): kd.insert(P[i], i)
            kd.balance(); src = np.arange(m); src[n:] = [kd.find(P[j])[1] for j in range(n, m)]   # the first n shown points are the vertices themselves (Subsurf, Solidify keep that order); the rest take the nearest
        else: src = None
        t = STATE["info"][key] = (src,)
    return a, n, t[0]

def _weights_at(op, v):
    """{group name: weight} of the vertex the shown point v came from, and its mesh object name."""
    name = next((k for k in op.world.names if op.world.obj_of(k)[0] <= v < op.world.obj_of(k)[1]), None)
    if name is None: return None, {}
    a, n, src = _src(op, name)
    if src is None: return name, {}
    ob = bpy.data.objects[name]; vert = ob.data.vertices[int(src[v - a])]
    return name, {ob.vertex_groups[g.group].name: g.weight for g in vert.groups}

def _chain_weight(op, bones):
    """(N,) weight of the bones over every shown point (all meshes, mapped through src)."""
    import look
    out = np.zeros(op.world.N, np.float32); bones = list(bones)
    for nm in op.world.names:
        a, n, src = _src(op, nm)
        if src is None: continue
        g = look._mesh_groups(bpy.data.objects[nm]); w = np.zeros(n, np.float32)
        for bn in bones:
            if bn in g: np.add.at(w, g[bn][0], g[bn][1])
        out[a:a + len(src)] = np.minimum(1.0, w[src])
    return out

# ------------------------------------------------------------------ geometry of a chain (posed, world)
def _polyline(rig, ch):
    M = np.array(rig.matrix_world); B = rig.pose.bones; pts = []; L = [0.0]
    for k, bn in enumerate(ch.bones):
        h = M[:3, :3] @ np.array(B[bn].head) + M[:3, 3]; t = M[:3, :3] @ np.array(B[bn].tail) + M[:3, 3]
        if k == 0: pts.append(h)
        pts.append(t); L.append(L[-1] + float(np.linalg.norm(t - h)))
    return np.array(pts), np.array(L)

def chain_pos(rig, ch, P):
    """Place 0..1 along the whole chain of every point in P (nearest point of the posed chain line)."""
    pts, L = _polyline(rig, ch); P = np.atleast_2d(P); best = np.full(len(P), 1e18); pos = np.zeros(len(P))
    for k in range(ch.m):
        h, t = pts[k], pts[k + 1]; d = t - h; dd = float(d @ d) + 1e-18; s = np.clip(((P - h) @ d) / dd, 0, 1); dist = np.linalg.norm(P - (h + np.outer(s, d)), axis=1)
        better = dist < best; best = np.where(better, dist, best); pos = np.where(better, (L[k] + s * (L[k + 1] - L[k])) / max(L[-1], 1e-9), pos)
    return pos

def _node_pos(rig, ch):
    pts, L = _polyline(rig, ch); return L / max(L[-1], 1e-9)

# ------------------------------------------------------------------ target
class BendTarget(tuple):
    """(bone, place, W) like before (place is 0.15 / 0.5 / 0.85 so the old start / middle / end label still reads right) plus: chain (bone names), part, label, chain_W (whole chain skin), link (second chain of an elbow), mech."""
    def __new__(cls, g, u, W, **kw):
        o = tuple.__new__(cls, (g, u, W)); o.__dict__.update(kw); return o

def _field(op, rig, ch):
    """(chain skin weight over all shown points, place along the chain of each of them)."""
    cw = _chain_weight(op, ch.bones); u = np.zeros(op.world.N); on = cw > 0.01
    if on.any(): u[on] = chain_pos(rig, ch, op.P[on])
    return cw, u

def bend_target(op, v):
    """The chain under the shown point v: BendTarget or None."""
    rig = bpy.data.objects[op.S["rig"]]; name, ws = _weights_at(op, v)
    if not ws: return None
    cs = chains_of(rig)
    if not cs: return None
    score = [(sum(ws.get(b, 0.0) for b in ch.bones), ch) for ch in cs]; sc, ch = max(score, key=lambda x: x[0])
    if sc < 0.2: return None
    g = max(ch.bones, key=lambda b: ws.get(b, 0.0)); u = float(chain_pos(rig, ch, op.P[v])[0]); pts, L = _polyline(rig, ch); total = float(L[-1])
    key = (rig.name, ch.idx); part = None; link = None   # V611 (R2-N11): the hysteresis memory is keyed with the rig name too (two rigs in one scene shared it)
    zone = lambda other: 0.20 * min(total, float(_polyline(rig, other)[1][-1]))   # half width of the elbow zone: 20 % of the shorter of the two chains (the crease, not the whole third)
    if ch.next is not None and (1 - u) * total < zone(ch.next): part = "elbow"; link = ch.next
    elif ch.prev is not None and u * total < zone(ch.prev): part = "elbow"; link = ch.prev
    if part is None:
        old = STATE["part"].get(key)   # hysteresis: near a border the part does not flicker
        lo = THIRD + (HYST if old == "start" else -HYST if old in ("middle", "end") else 0.0); hi = 2 * THIRD + (HYST if old in ("start", "middle") else -HYST if old == "end" else 0.0)
        part = "start" if u < lo else "end" if u > hi else "middle"
    STATE["part"][key] = part if part != "elbow" else STATE["part"].get(key)
    cw, uv = _field(op, rig, ch); W = np.zeros(op.world.N, np.float32); on = cw > 0.01
    if part == "start": W[on] = cw[on] * np.clip(1 - uv[on] / 0.66, 0, 1)
    elif part == "end": W[on] = cw[on] * np.clip((uv[on] - 0.34) / 0.66, 0, 1)
    elif part == "middle": a = min(max(u, THIRD), 2 * THIRD); W[on] = cw[on] * np.clip(1 - np.abs(uv[on] - a) / 0.5, 0, 1)
    chain_W = cw.copy(); bones = list(ch.bones)
    if part == "elbow":
        cw2, uv2 = _field(op, rig, link); first = link is ch.next   # this chain's end meets link's start (or the other way round)
        e1 = cw * np.clip((uv - 0.5) / 0.5, 0, 1) if first else cw * np.clip(1 - uv / 0.5, 0, 1)
        e2 = cw2 * np.clip(1 - uv2 / 0.5, 0, 1) if first else cw2 * np.clip((uv2 - 0.5) / 0.5, 0, 1)
        W = np.maximum(e1, e2).astype(np.float32); chain_W = np.maximum(cw, cw2); bones += link.bones
    place = {"start": 0.15, "middle": 0.5, "end": 0.85, "elbow": 0.5}[part]
    return BendTarget(g, place, W, chain=bones, part=part, chain_idx=ch.idx, link=link, label="%s  %s" % (ch.bones[0] if ch.m == 1 else "%s ... %s" % (ch.bones[0], ch.bones[-1]), part),
                      chain_W=chain_W, u_true=u, scores={c_.idx: sc_ for sc_, c_ in score}, mech=[node_mech(rig, ch, i) for i in range(ch.m + 1)], vertex=v)

def bend_parts(op, v):
    """For the highlight: the BendTarget under shown point v (or None). .chain = every bone of the chain (both chains for an elbow), .part, .W = skin the drag changes (blue), .chain_W = the whole chain skin (orange)."""
    return bend_target(op, v)

# ------------------------------------------------------------------ properties
def _get(pb, path, idx): v = getattr(pb, path); return float(v) if idx is None else float(v[idx])
def _set(pb, path, idx, val):
    if idx is None: setattr(pb, path, val)
    else: v = list(getattr(pb, path)); v[idx] = val; setattr(pb, path, v)

def _frame(rig, name):
    """Rotation of the bone's own axes in world space (columns x, y, z)."""
    pb = rig.pose.bones[name]; M = np.array(rig.matrix_world)[:3, :3]; R = M @ np.array(pb.matrix.to_3x3()); n = np.linalg.norm(R, axis=0); return R / np.where(n > 1e-12, n, 1)

def _ev(rig):
    bpy.context.view_layer.update(); return rig.evaluated_get(bpy.context.evaluated_depsgraph_get())

def _tangents(rig, bA, bB):
    """World tangent of bone A at its tail and of bone B at its head."""
    e = _ev(rig); M = np.array(rig.matrix_world)[:3, :3]; out = []
    for bn, at_end in ((bA, True), (bB, False)):
        pb = e.pose.bones[bn]; n = pb.bone.bbone_segments; m = pb.bbone_segment_matrix(n if at_end else 0, rest=False)
        t = M @ (np.array(pb.matrix.to_3x3()) @ np.array(m.col[1][:3])); out.append(t / (np.linalg.norm(t) + 1e-18))
    return out

def _least_aligned(ax):
    """V611 (R2-N3): the world axis least parallel to `ax`: cross(ax, fixed vector) was zero (NaN after the division) when the bone axis was parallel to that vector."""
    return np.eye(3)[int(np.argmin(np.abs(np.asarray(ax, float))))]

def tie_basis(rig, bA, bB):
    """4x2: combos of (A.curveoutx, A.curveoutz, B.curveinx, B.curveinz) that move the tangent of both bones at the join by the same amount (nullspace of the measured mismatch)."""
    key = (rig.name, bA, bB); t = STATE["ties"].get(key)
    if t is not None: return t
    pa, pb = rig.pose.bones[bA], rig.pose.bones[bB]; props = [(pa, "bbone_curveoutx"), (pa, "bbone_curveoutz"), (pb, "bbone_curveinx"), (pb, "bbone_curveinz")]
    base = [getattr(p, q) for p, q in props]; h = 0.05 * (pa.bone.length + pb.bone.length) / 2
    t0 = _tangents(rig, bA, bB); ax = t0[0] + t0[1]; ax /= np.linalg.norm(ax); u1 = np.cross(ax, _least_aligned(ax)); u1 /= np.linalg.norm(u1); u2 = np.cross(ax, u1)
    mis = lambda t: np.array([(t[0] - t[1]) @ u1, (t[0] - t[1]) @ u2]); m0 = mis(t0); J = np.zeros((2, 4))
    for j, (p, q) in enumerate(props):
        setattr(p, q, base[j] + h); J[:, j] = (mis(_tangents(rig, bA, bB)) - m0) / h; setattr(p, q, base[j])
    _ev(rig); U, S, Vt = np.linalg.svd(J)
    if S[1] < 1e-3 * S[0]: Nb = np.array([[1, 0], [0, 1], [-1, 0], [0, -1]], float)   # degenerate: A out and B in opposite
    else: Nb = Vt[2:].T
    STATE["ties"][key] = Nb; return Nb

# ------------------------------------------------------------------ the drag
class ChainDrag:
    """Same interface as hand_bend.MultiDrag. Unknowns x (k): node knobs of the chain; props = written properties, N maps x to property offsets; solved so the grabbed shown point follows the mouse."""
    def __init__(self, op, bt, n):
        self.rig = bpy.data.objects[op.S["rig"]]; rig = self.rig; B = rig.pose.bones; self.world = op.world; self.lay = bpy.context.view_layer; self.v = bt.vertex; self.n = n
        self.bt = bt; ch = chains_of(rig)[bt.chain_idx]; self.ch = ch; self.name = "%s %s" % (bt[0], bt.part)
        self.name = "%s %s" % ("chain " + ch.bones[0] if ch.m > 1 else ch.bones[0], bt.part)
        self.props = []; cols = []; w = []; lim = []; pi = {}; self.tie = []; self.ties = []   # ties: (bone A, bone B, column indices) of tied inner joins, checked for the 5 degree rule
        def prop(bn, path, idx=None):
            k = (bn, path, idx)
            if k not in pi: pi[k] = len(self.props); self.props.append(k)
            return pi[k]
        def add(colmap, wt, lm): cols.append(colmap); w.append(wt); lim.append(lm)
        L = [rig.data.bones[b].length for b in ch.bones]; mean = float(np.mean(L)); pos = _node_pos(rig, ch)
        if bt.part == "elbow":
            X, Y = (ch, bt.link) if bt.link is ch.next else (bt.link, ch); bA, bB = X.bones[-1], Y.bones[0]; FA, FB = _frame(rig, bA), _frame(rig, bB); ax = FA[:, 1] + FB[:, 1]; ax /= np.linalg.norm(ax)
            ew = node_mech(rig, X, X.m); tw = _tweak_of(rig, X, X.m); tw = tw if tw and tw == _tweak_of(rig, Y, 0) else None   # one tweak places the elbow node of both chains (used only when the curve properties there are driven)
            u1 = np.cross(ax, _least_aligned(ax)); u1 /= np.linalg.norm(u1); u2 = np.cross(ax, u1)
            if tw and (ew in ("TWEAK", "HANDLE") or _saturates(rig, bA, "out") or _saturates(rig, bB, "in")) and not NO_TWEAK:   # curve props at the elbow are driven or saturate: bulge it by moving the node's tweak
                for ix in (0, 2):
                    if not B[tw].lock_location[ix]: add({prop(tw, "location", ix): 1.0}, 1.0, 0.5 * min(rig.data.bones[bA].length, rig.data.bones[bB].length))
                u1 = u2 = None
            for u in (u1, u2) if u1 is not None else ():
                cm = {}
                for bn, F, ps in ((bA, FA, ("bbone_curveoutx", "bbone_curveoutz")), (bB, FB, ("bbone_curveinx", "bbone_curveinz"))):
                    loc = F.T @ u; cm[prop(bn, ps[0])] = float(loc[0]); cm[prop(bn, ps[1])] = float(loc[2])
                add(cm, 1.0, 0.5 * min(rig.data.bones[bA].length, rig.data.bones[bB].length))
            self.mode = "elbow"; self.tie = []
        else:
            a = {"start": 0.0, "end": 1.0}.get(bt.part, min(max(bt.u_true, THIRD), 2 * THIRD)); s = {"start": 0.3, "end": 0.3}.get(bt.part, 0.5)
            wn = np.exp(-(((pos - a) / s) ** 2)); wn = wn / max(wn.max(), 1e-9)
            for i in range(ch.m + 1):
                if wn[i] < 0.08: continue
                mech = node_mech(rig, ch, i); lm = 0.5 * mean
                tw = _tweak_of(rig, ch, i) if (bt.part == "middle" and 0 < i < ch.m) else None
                if tw and not NO_TWEAK:   # the middle of a multi-bone chain bows by its tweak (curve props cannot move the node)
                    for ix in (0, 2):
                        if not B[tw].lock_location[ix]: add({prop(tw, "location", ix): 1.0}, float(wn[i]), lm)
                elif mech == "CURVE":
                    if i == 0: add({prop(ch.bones[0], "bbone_curveinx"): 1.0}, float(wn[i]), lm); add({prop(ch.bones[0], "bbone_curveinz"): 1.0}, float(wn[i]), lm)
                    elif i == ch.m: add({prop(ch.bones[-1], "bbone_curveoutx"): 1.0}, float(wn[i]), lm); add({prop(ch.bones[-1], "bbone_curveoutz"): 1.0}, float(wn[i]), lm)
                    else:
                        Nb = tie_basis(rig, ch.bones[i - 1], ch.bones[i]); names = [(ch.bones[i - 1], "bbone_curveoutx"), (ch.bones[i - 1], "bbone_curveoutz"), (ch.bones[i], "bbone_curveinx"), (ch.bones[i], "bbone_curveinz")]
                        self.ties.append((ch.bones[i - 1], ch.bones[i], [len(cols), len(cols) + 1]))
                        for c in range(2): add({prop(bn, p): float(Nb[r, c]) for r, (bn, p) in enumerate(names)}, float(wn[i]), lm)
                else:
                    ctl = _handle_of(rig, ch, i) if mech == "HANDLE" else _tweak_of(rig, ch, i) if mech == "TWEAK" else None
                    if ctl:
                        for ix in (0, 2):
                            if not B[ctl].lock_location[ix]: add({prop(ctl, "location", ix): 1.0}, float(wn[i]), lm)
                    if HYBRID and i in (0, ch.m) and not any(p in _driven(rig) for p in ([(ch.bones[0], q) for q in BB[:2]] if i == 0 else [(ch.bones[-1], q) for q in BB[2:]])):   # a saturating end: the curve properties still give the first, compact part of the bend, the control bone the rest
                        bn_, ps_ = (ch.bones[0], BB[:2]) if i == 0 else (ch.bones[-1], BB[2:])
                        for q in ps_: add({prop(bn_, q): 1.0}, 1.0 * float(wn[i]), lm)
            self.mode = "chain"
        self.k = len(cols); self.N = np.zeros((len(self.props), max(self.k, 1)))
        for j, cm in enumerate(cols):
            for r, c in cm.items(): self.N[r, j] = c
        self.w = np.array(w, float); self.lim = np.array(lim, float); self.x = np.zeros(self.k)
        self.base = np.array([_get(B[b], p, i) for b, p, i in self.props]); self.names = list(dict.fromkeys(b for b, _, _ in self.props)); self.pb = B[self.names[0]] if self.names else B[ch.bones[0]]
        for (b, p, i), val in zip(self.props, self.base):
            ent_ = LOG.setdefault((rig.session_uid, b, p, i), [float(val), set(), float(val)])
            if abs(ent_[2] - float(val)) > 1e-9: ent_[0] = ent_[2] = float(val)   # V611 (R2-N1): the control no longer has the value Bend last wrote (the user moved it by hand, or an undo did): THIS value is the one Backspace must give back, not the older first one (it wiped the hand edit)
            ent_[1].update({ch.idx} | ({bt.link.idx} if bt.link is not None else set()))   # first value + which chains bent it
        self.hh = float(np.mean(L)); self.glow = bt[2]; self.key_ = ("bend2", ch.idx, bt.part)
        self.ob_name, self.j = next((k, self.v - self.world.obj_of(k)[0]) for k in self.world.names if self.world.obj_of(k)[0] <= self.v < self.world.obj_of(k)[1])
        self.p = self.point(); self.p0 = self.p.copy(); self.J = None; self.moves = 0; self.last = 0.0; self.stalled = False; self.at_bound = False; self.nogain = False; self.trace = []   # V611 (R2-B1): at_bound = a knob really is at its limit (>= 0.97); nogain = a fresh measurement could not improve the miss; stalled (miss > 2 % of the span) stays as it was and is NOT a reason to accept a miss in the tests
        self.span = 0.3 * float(sum(L))   # span: size the point can travel, for 'ended far off'
    # --- reading
    def point(self): self.lay.update(); self.P = self.world.read(); return self.P[self.v].copy()
    def point1(self):
        self.lay.update(); oe = bpy.data.objects[self.ob_name].evaluated_get(bpy.context.evaluated_depsgraph_get()); co = np.array(oe.data.vertices[self.j].co); M = np.array(oe.matrix_world, dtype=np.float64); return M[:3, :3] @ co + M[:3, 3]
    def write(self, x):
        B = self.rig.pose.bones; val = self.base + self.N @ np.asarray(x, float)
        for (b, p, i), vv in zip(self.props, val): _set(B[b], p, i, float(vv)); LOG[(self.rig.session_uid, b, p, i)][2] = float(vv)   # last value Bend wrote (reset only touches a control that still has it)
        self.x = np.array(x, float)
    def measure(self):
        x0 = self.x.copy(); p0 = self.point1(); J = np.zeros((3, self.k))
        for j in range(self.k):
            h = 0.12 * self.lim[j]; x = x0.copy(); x[j] += h; self.write(x); J[:, j] = (self.point1() - p0) / h
        if NO_JACOBIAN: J[:] = 0.0   # V611 (R2-B1): test switch (negative control)
        self.write(x0); self.p = self.point(); self.J = J
    def solve(self, target, max_iter=8, tol=1e-4):
        """Damped least squares in the view plane: the grabbed point goes where the mouse is; channels weighted by how willing the part is to give.
        A step that does not get closer is halved (twice) before the measurement is redone; the measurement is also redone when the last move ended far off."""
        if self.k == 0: return 0.0
        if self.J is None or self.last > 0.04 * self.span: self.measure()
        n = self.n; miss = lambda p: (target - p) - n * float((target - p) @ n); e = miss(self.p); fresh = True
        self.stalled = False; self.nogain = False   # V611 (R2-B1): per move
        for _ in range(max_iter):
            if np.linalg.norm(e) < tol: break
            A = (self.J - np.outer(n, n @ self.J)) * self.w; lam = (0.03 * np.linalg.norm(A)) ** 2 + 1e-12
            dx = self.w * (A.T @ np.linalg.solve(A @ A.T + lam * np.eye(3), e)); top = np.abs(dx / self.lim).max(); cap = 0.5
            if top > cap: dx *= cap / top
            old, pold, eold = self.x.copy(), self.p, np.linalg.norm(e); done = False
            for sc in (1.0, 0.5, 0.25):
                x1 = np.clip(old + sc * dx, -self.lim, self.lim); st = x1 - old
                if np.abs(st / self.lim).max() < 1e-4: break
                self.write(x1); self.p = self.point()
                if np.linalg.norm(miss(self.p)) < eold * 0.999: done = True; break
            if not done:
                self.write(old); self.p = self.point()
                if fresh: self.stalled = float(np.linalg.norm(e)) > 0.02 * self.span; self.nogain = True; break   # a fresh measurement could not improve it: at the limit of what the curve allows (stalled)
                self.measure(); fresh = True; e = miss(self.p); continue
            self.J += np.outer(self.p - pold - self.J @ st, st) / (st @ st); e = miss(self.p); fresh = False
        self.keep_c1(); e = miss(self.p)
        self.moves += 1; self.last = float(np.linalg.norm(e)); self.stalled = self.last > 0.02 * self.span; self.at_bound = bool(np.any(np.abs(self.x) >= 0.97 * self.lim))   # V611 (R2-B1): the true flag, set from the knobs only. The point stays more than 2 % of the limb off: the curve's own reach is used up
        self.trace.append((round(self.last * 1e3, 2), np.round(self.x / self.lim, 2).tolist()))
        return self.last
    def jump(self):
        """Largest tangent angle (degrees) between the two bones at a tied inner join."""
        out = 0.0
        for bA, bB, _ in self.ties: t = _tangents(self.rig, bA, bB); out = max(out, float(np.degrees(np.arccos(np.clip(t[0] @ t[1], -1, 1)))))
        return out
    def keep_c1(self):
        """The tie is linear, the curve is not: when the tangents at an inner join drift apart by more than 4 degrees the tied knobs are pulled back (x0.85 steps), so the chain stays smooth."""
        if not self.ties: return
        for _ in range(8):
            if self.jump() < 4.0: break
            x = self.x.copy()
            for _, _, cs in self.ties: x[cs] *= 0.85
            self.write(x)
        self.p = self.point()
    def scale_to(self, f): pass
    def changed(self):
        B = self.rig.pose.bones; out = []
        for (b, p, i), val in zip(self.props, self.base):
            if abs(_get(B[b], p, i) - val) > 1e-9 and (b, p) not in out: out.append((b, p))
        return out
    def cancel(self):
        B = self.rig.pose.bones
        for (b, p, i), val in zip(self.props, self.base): _set(B[b], p, i, float(val))
        self.lay.update()
    def key(self, frame):
        ch = self.changed()
        import v611_keys as VK; kb = VK.KeyBatch(self.rig)   # V611 (K1): first key ever on a bendy curve property or tweak / handle control also holds the pre-drag value from the first frame
        for b, p in ch: kb.key(self.rig.pose.bones[b], p, frame, self._before(b, p), group=b)
        kb.done(); return ch
    def _before(self, b, p):
        """V611 (K1): the value(s) of (bone b, property p) before the drag: the start values of the knobs the drag moved, the current value for the rest of a vector"""
        pb = self.rig.pose.bones[b]; cur = getattr(pb, p)
        try: v = list(cur)
        except TypeError: v = None
        for (bb, pp, i), val in zip(self.props, self.base):
            if bb == b and pp == p:
                if v is None: return float(val)
                v[i] = float(val)
        return v if v is not None else float(cur)

def bend_drag(op, bt, n): return ChainDrag(op, bt, n)

# ------------------------------------------------------------------ reset
def reset_targets(rig, idxs):
    """[(bone, path, index, value)] a Bend of the chains `idxs` would have changed: their curve properties (to 0, also ones bent by hand: Backspace "straightens the bone", plainly) and every logged control that one of them bent (to its first value).
    V611 (R2-S5): the curve properties that are DRIVEN are skipped: the value read back is the driver's, never 0, so every Backspace over such a limb reported "cleared", pushed an undo step and tried to key a driven property (and the joint reset below could never be reached). The other curves stay zeroed on purpose (checked by c_input_test: a hand-bent curve is straightened too)."""
    B = rig.pose.bones; out = {}; cs = chains_of(rig); drv = _driven(rig)
    for ci in idxs:
        for bn in cs[ci].bones:
            for p in BB:
                if (bn, p) not in drv: out[(bn, p, None)] = 0.0
    for (rn, b, p, i), (val, who, last) in LOG.items():   # only what a Bend of these chains (alone or as an elbow) wrote, and only while the control still has the value Bend gave it
        if rn == rig.session_uid and b in B and who & set(idxs) and abs(_get(B[b], p, i) - last) < 1e-5: out[(b, p, i)] = val
    return [(b, p, i, v) for (b, p, i), v in out.items()]

def reset_bend_at(op, context, event, core):
    """Backspace over a bent chain: what Bend changed there goes back (curve properties to 0, tweak / handle controls to the value before the first bend), nothing else. False when nothing there is bent."""
    S = op.S
    if S.get("stale"): bpy.context.view_layer.update(); op.P = op.world.read(); S["stale"] = False
    v = op.pick_vertex(context, (event.mouse_region_x, event.mouse_region_y)); bt = bend_target(op, v) if v is not None else None
    if not bt: return False
    rig = bpy.data.objects[S["rig"]]; B = rig.pose.bones; idxs = sorted({bt.chain_idx} | {ci for ci, sc_ in bt.scores.items() if sc_ >= 0.15}); tg = reset_targets(rig, idxs)   # every chain the skin point is weighted to (the elbow belongs to both)
    todo = [(b, p, i, v_) for b, p, i, v_ in tg if abs(_get(B[b], p, i) - v_) > 1e-6]
    if not todo: return False
    paths = []; pre_ = {}   # V611 (K1): pre_ = value(s) of each (bone, property) before the reset
    for b, p, i, v_ in todo:
        if (b, p) not in pre_: c_ = getattr(B[b], p); pre_[(b, p)] = tuple(c_) if hasattr(c_, "__len__") else float(c_)
        _set(B[b], p, i, v_)
        if (b, p) not in paths: paths.append((b, p))
    if context.scene.tool_settings.use_keyframe_insert_auto:
        import v611_keys as VK; kb_ = VK.KeyBatch(rig)   # V611 (K1): the straighten keys a never keyed property too: its value before the reset is held from the first frame
        for b, p in paths: kb_.key(B[b], p, context.scene.frame_current, pre_.get((b, p)), group=b)
        kb_.done()
    bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="Puppet: straighten " + bt.chain[0]); op.P = op.world.read(); S["bend"] = None
    core.say("%s: the bend is cleared (%d values)" % (bt.chain[0], len(todo))); context.area.tag_redraw(); return True

def bend_look(op, bt, key=None):
    """Replacement for look.bend_look (hunk of the report): the orange skin is the WHOLE chain (bt.chain_W), the blue skin the part the drag changes. Same signature."""
    import look; ov = op.ov
    if bt is None: ov.set_area(op.P, op.world.tris, None); ov.set_sub(None, None, None, None); return
    g, u, W = bt; raw = getattr(bt, "chain_W", None); raw = np.maximum(raw if raw is not None else look.group_weight(op, {g}), W)
    ov.set_area(op.P, op.world.tris, raw, look.ORANGE, key=key if key is not None else (g, "bend", ov.label)); ov.set_sub(op.P, op.world.tris, W, look.BLUE)
