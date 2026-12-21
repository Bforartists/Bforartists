"""hand_bend.py - v6.9: grabs that several channels share.
Elastic finger: every control under the mouse (tip joint ... whole finger, palm) turns a little, the pulled finger most; neighbours copy a share of it.
Bendy bone: the grabbed skin point is reached with the bone's own curve channels (bbone_curvein / curveout), which are ordinary keys and play in plain Blender.
Same interface as face_grab.Drag. Invariant: only channels listed in self.items and self.follow are ever written, cancel() restores them exactly."""
import bpy, re
import numpy as np
import face_grab as fg
FINGER = re.compile(r"(thumb|index|middle|ring|pinky|finger|palm)", re.I); ORDER = ("index", "middle", "ring", "pinky")
BB = ("bbone_curveinx", "bbone_curveinz", "bbone_curveoutx", "bbone_curveoutz")

class MultiDrag:
    def __init__(self, op, v, n, name, items, follow=(), glow=None, limit=1.2):
        """items: [(bone name, fg.Chan or a property name, weight)]; follow: [(bone name, source bone name, share)] copies the source's turn."""
        self.rig = bpy.data.objects[op.S["rig"]]; B = self.rig.pose.bones; self.world = op.world; self.lay = bpy.context.view_layer; self.v = v; self.n = n; self.name = name; self.lim = limit
        self.items = items; self.follow = follow; self.w = np.array([i[2] for i in items]); self.x = np.zeros(len(items)); self.hh = fg.head_height(op.world, op.P)
        self.names = list(dict.fromkeys([i[0] for i in items] + [f[0] for f in follow])); self.pb = B[items[0][0]]
        self.s = {k: (fg.snapshot(B[k]), [getattr(B[k], a) for a in BB]) for k in self.names}
        self.p = self.point(); self.p0 = self.p.copy(); self.J = None; self.glow = glow if glow is not None else op.sc.W[op.S["choice"]]; self.key_ = ("multi", name)
    def point(self): self.lay.update(); self.P = self.world.read(); return self.P[self.v].copy()
    def write(self, x):
        B = self.rig.pose.bones; rot = {}
        for (bone, c, w), val in zip(self.items, x):
            if isinstance(c, str): setattr(B[bone], c, self.s[bone][1][BB.index(c)] + float(val))
            else: rot.setdefault(bone, []).append((c, float(val)))
        for bone, l in rot.items(): fg.apply_x(B[bone], self.s[bone][0], [c for c, _ in l], [a for _, a in l])
        for bone, src, share in self.follow:
            l = rot.get(src)
            if l: fg.apply_x(B[bone], self.s[bone][0], [c for c, _ in l], [a * share for _, a in l])
        self.x = np.array(x, float)
    def measure(self):
        x0 = self.x.copy(); p0 = self.p; J = np.zeros((3, len(x0)))
        for j in range(len(x0)): x = x0.copy(); x[j] += self.h(j); self.write(x); J[:, j] = (self.point() - p0) / self.h(j)
        self.write(x0); self.p = self.point(); self.J = J
    def h(self, j): return 0.03 if not isinstance(self.items[j][1], str) else 0.02 * self.hh
    def solve(self, target, max_iter=3, tol=2e-4):
        """Damped least squares in the view plane, each channel weighted by how willing it is to give."""
        if self.J is None: self.measure()
        miss = lambda p: (target - p) - self.n * float((target - p) @ self.n); e = miss(self.p)
        for _ in range(max_iter):
            if np.linalg.norm(e) < tol: break
            A = (self.J - np.outer(self.n, self.n @ self.J)) * self.w; lam = (0.02 * np.linalg.norm(A)) ** 2 + 1e-12
            dx = self.w * (A.T @ np.linalg.solve(A @ A.T + lam * np.eye(3), e)); top = np.abs(dx).max(); cap = 0.35 if not isinstance(self.items[0][1], str) else self.lim
            if top > cap: dx *= cap / top
            x1 = np.clip(self.x + dx, -self.lim, self.lim); dx = x1 - self.x; old, pold, eold = self.x.copy(), self.p, np.linalg.norm(e)
            if np.abs(dx).max() < 1e-7: break
            self.write(x1); self.p = self.point()
            if np.linalg.norm(miss(self.p)) > eold * 1.02: self.write(old); self.p = self.point(); self.measure(); e = miss(self.p); continue
            self.J += np.outer(self.p - pold - self.J @ dx, dx) / (dx @ dx); e = miss(self.p)
        return float(np.linalg.norm(e))
    def scale_to(self, f): pass
    def changed(self):
        out = []
        for k in self.names:
            pb = self.rig.pose.bones[k]; s, bb = self.s[k]; path = "rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler"; a = s["q"] if pb.rotation_mode == 'QUATERNION' else s["e"]
            if any(abs(x - y) > 1e-9 for x, y in zip(getattr(pb, path), a)): out += [(k, path)]
            out += [(k, p) for p, y in zip(BB, bb) if abs(getattr(pb, p) - y) > 1e-9]
        return out
    def cancel(self):
        for k, (s, bb) in self.s.items():
            pb = self.rig.pose.bones[k]; fg.restore(pb, s)
            for p, y in zip(BB, bb): setattr(pb, p, y)
        self.lay.update()
    def key(self, frame):
        ch = self.changed()
        import v611_keys as VK; kb = VK.KeyBatch(self.rig)   # V611 (K1): first key ever on a finger / palm channel also holds the pre-drag value from the first frame
        for k, p in ch:
            s_, bb_ = self.s[k]; kb.key(self.rig.pose.bones[k], p, frame, VK.before_from_snap(s_, p) if p in VK.SNAP_KEY else (bb_[BB.index(p)] if p in BB else None), group=k)
        kb.done(); return ch

KEEP_CHILD_SIZE = True   # V611 (SC-4): tests switch the children's compensation off as a negative control

class ScaleDrag(MultiDrag):
    """Scale mode on a body limb: the joint's own control is scaled (unlocked axes), nothing is solved.
    V611 (SC-4) THE RULE: scaling a limb segment makes THAT segment bigger (longer, thicker); the segments after it MOVE with its end but KEEP their size. Rigs differ in what the children do with a scaled parent
    (Mixamo / biped_light: the whole rest of the chain grows, Rigify body: the hand stays but the shin grows, see inherit_scale), so the rule is made true by measuring: after every scale the direct child controls are
    scaled by the inverse of the growth their read bone shows. With Mirror on the partner joint is scaled the same way. When a rig will not do it (locked scale, no effect), `self.note` says so (HUD and status)."""
    def __init__(self, op, n, bone, label):
        self.rig = bpy.data.objects[op.S["rig"]]; pb = self.rig.pose.bones[bone]; self.world = op.world; self.lay = bpy.context.view_layer; self.v = op.v if op.v is not None else 0; self.n = n
        self.name = label; self.items = []; self.follow = []; self.names = [bone]; self.pb = pb; self.s = {bone: (fg.snapshot(pb), [getattr(pb, a) for a in BB])}
        self.p = self.point(); self.p0 = self.p.copy(); self.glow = None; self.key_ = None; self.body = True
        self.note = ""; self.groups = [self._group(label, bone)]   # V611 (SC-4): [(own control, [(child control, read bone, evaluated size before)], own read bone)]: this joint, then its mirror partner
        if bpy.context.window_manager.puppet_mirror:   # V611 (SC-4): Mirror on: the partner joint is scaled with it (it was left alone: left and right limbs no longer matched)
            try:
                import puppet_window as PW, v611a_mirror as MIR_
                S_ = PW.CORE.R.S; pj = MIR_.partner(PW.CORE, S_.idx[label]); pn = S_.names[pj] if pj is not None else None; pc = PW.CORE.R.map["fk"].get(pn, {}).get("control") if pn else None
                if pc and pc in self.rig.pose.bones and pc != bone: self.groups.append(self._group(pn, pc))
            except Exception: pass
        self.names = [x for g in self.groups for x in [g[0]] + [c[0] for c in g[1]]]
        for k in self.names:
            if k not in self.s: self.s[k] = (fg.snapshot(self.rig.pose.bones[k]), [getattr(self.rig.pose.bones[k], a) for a in BB])
    def _size(self, rb):   # V611 (SC-4): the size the rig evaluates a bone with: mean length of the matrix columns (object scale cancels in the ratios)
        return float(np.mean(np.linalg.norm(np.array(self.rig.pose.bones[rb].matrix)[:3, :3], axis=0)))
    def _group(self, jn, ctl):
        import puppet_window as PW
        R = PW.CORE.R; S_ = R.S; j = S_.idx[jn]; kids = []
        for i in range(S_.N):
            if int(S_.parent[i]) != j or i == j: continue
            c = R.map["fk"].get(S_.names[i], {}).get("control")
            if c and c != ctl and c in self.rig.pose.bones and not all(self.rig.pose.bones[c].lock_scale): kids.append((c, R.rorg[i], self._size(R.rorg[i])))
        return (ctl, kids, R.rorg[j], jn, self._size(R.rorg[j]))
    def scale_to(self, f):
        self.note = ""
        for ctl, kids, rb, jn, o0 in self.groups:
            pb = self.rig.pose.bones[ctl]; s0 = self.s[ctl][0]["sc"]
            pb.scale = [s * (1.0 if pb.lock_scale[i] else f) for i, s in enumerate(s0)]
        self.lay.update()
        for ctl, kids, rb, jn, o0 in self.groups:
            pb = self.rig.pose.bones[ctl]
            if all(pb.lock_scale): self.note = "%s cannot be scaled (locked by the rig)" % jn
            elif abs(f - 1.0) > 0.05 and abs(self._size(rb) / max(o0, 1e-9) - 1.0) < 0.02 and not self.note: self.note = "%s: the rig ignores the scale of %s (limb in IK?)" % (jn, ctl)
            for c, crb, e0 in (kids if KEEP_CHILD_SIZE else ()):
                cb = self.rig.pose.bones[c]
                for _ in range(2):   # the child control takes back the growth its read bone shows (once is exact when the child inherits fully, the second round catches rigs that average or align the inherited scale)
                    r = self._size(crb) / max(e0, 1e-9)
                    if abs(r - 1.0) < 0.01: break
                    cb.scale = [x if cb.lock_scale[i] else x / r for i, x in enumerate(cb.scale)]; self.lay.update()
                r = self._size(crb) / max(e0, 1e-9)
                if abs(r - 1.0) > 0.03 and not self.note: self.note = "%s keeps %.0f %% of its size: the rig does not let its control hold it" % (c, 100 * r)
        self.p = self.point()
    def solve(self, *a, **k): return 0.0
    def changed(self): return [(k, "scale") for k in self.names if any(abs(a - b) > 1e-9 for a, b in zip(self.rig.pose.bones[k].scale, self.s[k][0]["sc"]))]

def finger_drag(op, n):
    """An elastic pull when the mouse is on a finger, else None."""
    S = op.S; sc = op.sc; el = bpy.context.window_manager.facegrab_elastic; cands = [c for c in S["cands"] if c != fg.BODY and FINGER.search(sc.names[c])]
    if not cands: return None
    items = []; roots = []
    for c in cands:
        nm = sc.names[c]; rot = [x for x in sc.chans[c] if x.kind == 'rot']; w = 0.35 * el if "palm" in nm.lower() else 1.0
        if rot and w > 0: items += [(nm, x, w) for x in rot]; roots.append(nm)
    if not items: return None
    follow = []; have = set(bpy.data.objects[S["rig"]].pose.bones.keys())
    for nm in roots:
        t = next((o for o in ORDER if o in nm.lower()), None)
        if t is None: continue
        for o in ORDER:
            other = re.sub(t, o, nm); d = abs(ORDER.index(o) - ORDER.index(t))
            if d and other in have: follow.append((other, nm, el * 0.6 ** d))
    return MultiDrag(op, op.v, n, "finger", items, follow, glow=sc.W[cands].max(axis=0) * 0.9)

def _bend_target_v610(op, v):   # V611 (BB): the v6.10 single-bone version, kept as the fallback when bend2 fails
    """The bendy bone that carries this skin point most: (bone name, place along it 0..1, glow per vertex) or None."""
    name = next((k for k in op.world.names if op.world.obj_of(k)[0] <= v < op.world.obj_of(k)[1]), None)
    if name is None: return None
    a, b = op.world.obj_of(name); ob = bpy.data.objects[name]; rig = bpy.data.objects[op.S["rig"]]
    if len(ob.data.vertices) != b - a: return None   # the view shows more points than the mesh has (subdivision): no weights to read
    gs = [(g.weight, ob.vertex_groups[g.group].name) for g in ob.data.vertices[v - a].groups]
    gs = [(w, g) for w, g in gs if g in rig.pose.bones and rig.pose.bones[g].bone.bbone_segments > 1]
    if not gs: return None
    g = max(gs)[1]; pb = rig.pose.bones[g]; M = np.array(rig.matrix_world); h = M[:3, :3] @ np.array(pb.head) + M[:3, 3]; t = M[:3, :3] @ np.array(pb.tail) + M[:3, 3]; d = t - h
    at = lambda P: np.clip(((P - h) @ d) / (d @ d), 0, 1); u = float(at(op.P[v])); gi = ob.vertex_groups[g].index
    W = np.zeros(len(op.P)); W[a:b] = [next((x.weight for x in vv.groups if x.group == gi), 0.0) for vv in ob.data.vertices]; along = at(op.P)
    W *= (1 - along) if u < 0.35 else along if u > 0.65 else 1 - np.abs(2 * along - 1) * 0.6
    return g, u, W

def _bend_drag_v610(op, bt, n):   # V611 (BB): v6.10 version, fallback
    g, u, W = bt; use = BB[:2] if u < 0.35 else BB[2:] if u > 0.65 else BB; rig = bpy.data.objects[op.S["rig"]]
    return MultiDrag(op, op.v, n, "%s %s" % (g, "start" if u < 0.35 else "end" if u > 0.65 else "middle"), [(g, p, 1.0) for p in use], glow=W, limit=0.5 * rig.pose.bones[g].bone.length)   # more than half the bone length folds the skin into a ball

def bend_target(op, v):
    """V611 (BB1-3): the bendy CHAIN under the shown point v (BendTarget = (bone, place, W) + chain, part, chain_W): see bend2.py. Falls back to the v6.10 single bone when bend2 fails."""
    try:
        import bend2; return bend2.bend_target(op, v)
    except Exception:
        import traceback; op.S["bend2_fallback"] = op.S.get("bend2_fallback", 0) + 1   # V611 (R2-S9): count every fallback to the v6.10 single-bone target (the bend checks FAIL when it is above 0) and log the first traceback only, so a bend2 regression is no longer "Bend works, a bit worse"
        if op.S["bend2_fallback"] == 1: print("BEND2 target failed (first of its kind, later ones only counted in S['bend2_fallback']):", traceback.format_exc(), flush=True)
        return _bend_target_v610(op, v)

def bend_drag(op, bt, n):
    """V611 (BB4): the grabbed skin point follows the mouse through the chain's knobs (bend2.ChainDrag); a v6.10 target (plain tuple) still gets the v6.10 drag."""
    if hasattr(bt, "chain"): import bend2; return bend2.bend_drag(op, bt, n)
    return _bend_drag_v610(op, bt, n)

def bend_parts(op, v):
    """V611 (BB6): for the highlight: BendTarget with .chain (bones), .part ('start' / 'middle' / 'end' / 'elbow'), .W (changed skin), .chain_W (whole chain skin)."""
    import bend2; return bend2.bend_parts(op, v)

def reset_bend_at(op, context, event, core):
    """V611 (BB5): Backspace over a bent chain: what Bend changed there goes back, nothing else (bend2.reset_bend_at). False when nothing is bent there."""
    import bend2; return bend2.reset_bend_at(op, context, event, core)
