import sys
D=sys.argv[1]
def edit(f, pairs):
    p=D+"/"+f; s=open(p,newline='').read()
    for a,b in pairs:
        assert s.count(a)==1,(f,s.count(a),a)
        s=s.replace(a,b)
    open(p,'w',newline='').write(s)
edit("flat.py",[
('''BIG_VERTS = 20000 ''','''REGION = 6.0               # a piece longer than this many times the middle-sized one is a background: it does not set the grid, and only its part behind the others is read
BIG_VERTS = 20000 '''),
('''        size = 1.0
        if every:
            all_ = np.concatenate(every)
''','''        size = 1.0
        self.region = None          # BFA #7394 - a large picture behind the character made the cells coarse (22 mm with a 20 m backdrop) and the reading wrong
        if every:
            small = [q for q in every if max(float(np.ptp(q @ self.u)), float(np.ptp(q @ self.v))) <= REGION * sides[len(sides) // 2]]
            all_ = np.concatenate(small)
            if len(small) < len(every):
                q = self.uv2(all_)
                pad = 0.1 * float(np.ptp(q, axis=0).max())
                self.region = (q.min(axis=0) - pad, q.max(axis=0) + pad)
'''),
('''        used = Q[np.unique(tri)]
        lo = np.floor(used.min(axis=0) / c).astype(int)
        hi = np.ceil(used.max(axis=0) / c).astype(int)
''','''        used = Q[np.unique(tri)]
        lo, hi = used.min(axis=0), used.max(axis=0)
        if self.region is not None:
            lo, hi = np.minimum(np.maximum(lo, self.region[0]), self.region[1]), np.maximum(np.minimum(hi, self.region[1]), self.region[0])
        lo, hi = np.floor(lo / c).astype(int), np.ceil(hi / c).astype(int)
'''),
])
edit("flat_chain.py",[
('''def median_half(F):
''','''def backdrops(F):
    """BFA #7394 - ids of the pieces that fill most of the picture (a background behind the character): never the body, never a link between pieces"""
    if "back" not in F.cache:
        box = F.union(F.pieces).mask.size * F.cell ** 2 if len(F.pieces) > 1 else 0.0
        F.cache["back"] = {p.id for p in F.pieces if F.shape(p)["area"] > 0.5 * box} if len(F.pieces) >= 4 else set()
    return F.cache["back"]


def largest_area(F):
    if "big" not in F.cache:
        F.cache["big"] = max((F.shape(p)["area"] for p in F.pieces if p.id not in backdrops(F)), default=0.0)
    return F.cache["big"]


def median_half(F):
'''),
('''least = SMALL * max(F.shape(p)["area"] for p in F.pieces)''','''least = SMALL * largest_area(F)'''),
('''    if len(F.pieces) < 4 or F.shape(p)["half"] <= BODY_WIDTH * median_half(F):
        return False
    return F.shape(p)["area"] >= BODY_AREA * max(F.shape(q)["area"] for q in F.pieces)
''','''    if len(F.pieces) < 4 or p.id in backdrops(F) or F.shape(p)["half"] <= BODY_WIDTH * median_half(F):
        return False
    return F.shape(p)["area"] >= BODY_AREA * largest_area(F)
'''),
('''        a = todo.pop()
        A = F.shape(a)
        for b in F.pieces:
            if b.id in seen:
                continue
''','''        a = todo.pop()
        A = F.shape(a)
        for b in F.pieces:
            if b.id in seen or b.id in backdrops(F):          # BFA #7394 - two characters in front of one picture are two characters
                continue
'''),
('''    piece = choose_under_cursor(F, hits, leg)

    def no(reason):
        return dict(ok=False, reason=reason, piece=piece)
''','''    piece = choose_under_cursor(F, hits, leg)

    def no(reason):
        return dict(ok=False, reason=reason, piece=piece)
    if piece.id in backdrops(F):          # BFA #7394
        return dict(ok=False, reason="this is the background: drop on a piece of the character", piece=None)
'''),
('''    cand = [p for p in F.pieces if p.id not in excluded and not is_body(F, p) and''','''    cand = [p for p in F.pieces if p.id not in excluded and p.id not in backdrops(F) and not is_body(F, p) and'''),
('''    piece = max((h[1] for h in hits), key=lambda p: F.shape(p)["area"])
    S = F.shape(piece)
''','''    hits = [h for h in hits if h[1].id not in backdrops(F)]          # BFA #7394 - the largest thing under the cursor was the background
    if not hits:
        return dict(ok=False, reason="this is the background: drop on the torso", piece=None)
    piece = max((h[1] for h in hits), key=lambda p: F.shape(p)["area"])
    S = F.shape(piece)
'''),
])
edit("flat_attach.py",[
('''def questions(model, rig_name=None):
    """[(object, its parent)] of the pieces whose parent would be replaced"""
    out = []
    for piece, segs in pieces_of(model):
        ob = bpy.data.objects.get(piece.obj)
''','''def holding(ob):
    """BFA #7394 - the Child Of constraints that carry an object: a second parent. Kept next to a bone parent they would count twice (the piece jumps when the target has moved)"""
    return [c for c in ob.constraints if c.type == 'CHILD_OF' and c.target is not None and not c.mute and c.influence > 0.0]


def unusable(model):
    """BFA #7394 - why the limb's pieces cannot be attached (said at the drop, not as an error at Build), or None"""
    dg = bpy.context.evaluated_depsgraph_get()
    for piece, _segs in pieces_of(model):
        ob = bpy.data.objects.get(piece.obj)
        if ob is None:
            continue
        if ob.library is not None and ob.override_library is None:
            return "%s is linked from another file: make a library override first" % ob.name
        if piece.part is not None and len(ob.evaluated_get(dg).data.vertices) != len(ob.data.vertices):
            return "a modifier adds geometry to %s: apply it first" % ob.name
    return None


def questions(model, rig_name=None):
    """[(object, its parent)] of the pieces whose parent would be replaced"""
    out = []
    for piece, segs in pieces_of(model):
        ob = bpy.data.objects.get(piece.obj)
        if ob is not None and not weighted(piece, segs) and ob.parent is None and holding(ob):
            out.append((ob.name, holding(ob)[0].target.name))
'''),
('''data=None, groups=[], modifier=None, was_parented=False)''','''data=None, groups=[], modifier=None, was_parented=False, muted=[], fake=False)'''),
('''            if ob.parent is not None and ob.parent != rig and not replace:
''','''            if ((ob.parent is not None and ob.parent != rig) or holding(ob)) and not replace:
'''),
('''            parent_keep(ob, rig, bones[segs[0]])
''','''            mw = ob.matrix_world.copy()
            for c in holding(ob):
                c.mute = True
                rec["muted"].append(c.name)
            parent_keep(ob, rig, bones[segs[0]], mw)
'''),
('''def parent_keep(obj, rig, bone):
    mw = obj.matrix_world.copy()
''','''def parent_keep(obj, rig, bone, mw):
'''),
('''                rec["data"] = ob.data.name          # the''','''                rec["fake"] = ob.data.use_fake_user
                rec["data"] = ob.data.name          # the'''),
('''            ob.data.use_fake_user = False
            if cut''','''            ob.data.use_fake_user = rec["fake"]
            if cut'''),
('''        if rec["was_parented"]:
''','''        for n in rec["muted"]:
            if n in ob.constraints:
                ob.constraints[n].mute = False
        if rec["was_parented"]:
'''),
])
edit("flat_ui.py",[
('''    n = flat.normal_for(depsgraph, mesh_hits, d)
    if n is None:
        return None
''','''    n = flat.normal_for(depsgraph, mesh_hits, d)
    if n is None:
        if flat.flat_parts(depsgraph, mesh_hits[0]["obj"]):          # BFA #7394 - a cutout seen from the edge: no 3D guess either
            return no("seen too much from the side: turn the view to the front of the character")
        return None
'''),
('''    model = res["model"]
    model["rev"] = next(_serial)
    pts = world_joints(model)
''','''    model = res["model"]
    why = flat_attach.unusable(model)          # BFA #7394
    if why:
        return no(why, F, res["model"]["F"].by_id[res["model"]["picked"]])
    model["rev"] = next(_serial)
    pts = world_joints(model)
'''),
])
edit("drop.py",[
('''    if (state.get("guess") or {}).get("kind") in ("tree", "group", "shape", "default", "flat"):          # BFA #7394 - flat
''','''    if state.get("flat") is not None:          # BFA #7394 - which side of its own body: a character away from the world origin had two left arms (Arm.L and Arm.L.001)
        from . import flat_chain
        side = flat_chain.side_of(state["flat"])
        if side:
            return side
    if (state.get("guess") or {}).get("kind") in ("tree", "group", "shape", "default", "flat"):          # BFA #7394 - flat
'''),
])
p=D+"/flat_chain.py"; s=open(p,newline='').read()
s=s.replace('''def choose_under_cursor(F, hits, leg):''','''def side_of(model):
    """BFA #7394 - L or R of the character: its left is +X (or the viewer's right where the plane has no X). None without a body, or when the root is on its middle."""
    F = model["F"]
    body = [q for q in bodies(F) if q.id in model["comp"]]
    if not body or not model["joints"]:
        return None
    q = max(body, key=lambda q: F.shape(q)["area"])
    off = float(model["joints"][0][0] - F.shape(q)["centre"][0]) * (-1.0 if F.u[0] < -0.1 else 1.0)
    return None if abs(off) < 0.15 * F.shape(q)["half"] else "L" if off > 0 else "R"


def choose_under_cursor(F, hits, leg):''',1)
open(p,'w',newline='').write(s)
