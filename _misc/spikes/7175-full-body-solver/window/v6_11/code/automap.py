"""V6 (item 8): the kit's automatic map, the rules of the quadruped review's auto_map2.py (copied unchanged except the marked lines; the limit numbers LIM may be tuned, see FIX_REPORT_V6.md). Entry point: auto_map(arm, mesh_names, subject).
Reviewer's improved automatic map ("auto2") for a PLAIN skeleton (deform bones only): everything is read from the bones and the mesh, nothing is typed in per character.
Same output format as plain5.auto_map (map format 2, kit v5_3 unchanged). The original (an earlier work folder, v5_3_window/code/plain5.py) is not modified.

Rules (each one is reported in the guesses list with the numbers it used):
 R1 twist halves: child c of p is merged into p when c is p's only deform child, connected (gap < 0.2 % of size), straight in line with p (rest bend < TWIST_DEG),
    of the same length (within 10 %), has a child of its own, and the joints before p and after c are clearly bent (>= 3 deg): a single zero-bend joint between two bent joints.
    A run of straight joints (a tube, a stretched arm in T-pose) is never merged. Vertex weight sharing was measured and does NOT tell a twist half from a real joint (see REVIEW.md).
 R2 main path: from the root along the child with the biggest subtree, to a leaf (head end = the end of that path).
 R3 limb branches: a child of a path joint that is not the next path joint and whose subtree has >= 2 segments. Single leaf bones hanging from the trunk path
    (breast, pelvis markers) are folded into their parent (no joint; their vertices follow the parent).
 R4 chest: the path joint (not the root) with the most limb branches, >= 2; ties go to the one nearest the head end. Hind carrier (reported only, the kit has no slot): the path joint nearest the root
    with >= 2 limb branches. No chest found (a tube): no stages are written, the kit derives them as before.
 R5 stages: g4 = root, g3 = path joints after the root up to the chest, g2 = neck joints (path after the chest without the last one = head) + first joints of the chest's limb branches when the
    branch has >= 4 segments (a girdle: clavicle / scapula). trunk = root..chest + neck joints.
 R6 limb classes: a branch is PAIRED when a mirror branch (x -> -x) exists, MIDLINE when all its joints lie in the midline plane (x of the root joint, V61). Paired branches are limbs (hinge rules), midline branches are
    tails (ball joints, wide box), anything else is a free chain (no limits).
 R7 hinges: in a paired limb, every joint between the limb root and the end segment with a rest bend >= HINGE_DEG becomes a hinge in the plane of the rest bend, bending only further
    in the rest direction (bend 0..150 deg). A straighter joint keeps 3 axes with a box that lets it bend both ways about the joint's x axis (+-150 deg) but not sideways or twist
    (+-20 deg): the bend direction of a straight joint is not in the bones (listed as a fact the tool must be told).
 R8 limits by class: root free, spine +-20 deg per joint, neck/head (35, 45, 35) deg, girdle +-30 deg, limb root (110, 60, 60) deg (110 found on Q12, hind paw to the belly: 75 deg missed by 68/168 mm, 90 by 47/115, 110 by 11/3), end segment and first foot joint (80, 45, 45) deg (v3: biped crouch and sideways hips), tail (50, 57, 50) deg.
 R9b foot: in a ground-touching limb the joints within 6 % of the size above the ground are the foot; its first joint keeps 3 axes (box +-45 deg), the pin part is the whole foot.
 R9 pins: a leaf whose tip is on the ground plane (z = 0 band, 3 % of the size, only when the lowest vertex of the mesh is in that band) is a foot: part = end-segment joint + tip, pinned by default.
 R10 size: longest dimension of the joint box (not the height: a quadruped is 0.85 m tall and 1.34 m long, a tube lies flat). scale_m = 0.7 x longest. K (puppet units) = 1 unless the
    longest dimension is outside 0.25 to 10 m (a unit problem), then 1.75 m / longest. K is a stiffness knob (prior vs position terms), measured in REVIEW.md Q2.
"""
import math
import numpy as np

TWIST_DEG = 0.2
TWIST_NEIGHBOUR_DEG = 3.0
FOOT_BAND = 0.06
HINGE_DEG = 3.0
D2R = math.pi / 180.0


def _box(x, y=None, z=None):
    y = x if y is None else y; z = x if z is None else z
    return [[-x * D2R, -y * D2R, -z * D2R], [x * D2R, y * D2R, z * D2R]]


# V6 (item 8): the limit numbers. The quadruped review's final v3 numbers (spine 20, girdle 30, limb root (110, 60, 60), end (80, 45, 45)) made the plain biped's sideways hips cases worse than the old map without limits
# (T16 hips sideways with a hand pinned: 148 / 179 mm short against 26 / 39; C1 120 against 26; C5 chest arc 72 against 14). With soft limits they still resisted. These numbers (spine 50, girdle 90, limb root (176, 96, 96), end (120, 68, 68) deg)
# give T16 26 / 43, C1 26, C5 8 on the plain biped (measured, see FIX_REPORT_V6.md); the elbow, knee and wrist hinge rules stay what keeps a limb from flipping
LIM = dict(root=[[-3.0] * 3, [3.0] * 3], spine=_box(50), neck=_box(35, 45, 35), head=_box(35, 45, 35), girdle=_box(90), limb_root=_box(176, 96, 96), end=_box(120, 68, 68),
           tail=_box(50, 57, 50), straight=_box(150, 20, 20))


DEAD_REL = 0.10   # V611 (R-S14): a leaf bone is dead only when its total weight is below this share of its parent's (Mixamo finger tips: 3 to 4 %, toe ends 0.1 %)
import os as _os
if _os.environ.get("PUPPET_TUNING") == "1" and _os.environ.get("PUPPET_AUTO_LIM"):  # V6 (item 8): tuning only: PUPPET_AUTO_LIM="spine:2,girdle:2" multiplies the boxes of those classes
    for _kv in _os.environ["PUPPET_AUTO_LIM"].split(","):
        _k, _v = _kv.split(":"); LIM[_k] = [[x * float(_v) for x in LIM[_k][0]], [x * float(_v) for x in LIM[_k][1]]]


def _character_yaw(pts, min_deg=3.0):
    """V611 (R-S9): the angle (rad, about Z) by which the character is turned from the usual pose (lateral axis = world X), found from the skeleton's mirror symmetry: the turn whose mirror plane (x = centroid after turning back) maps the bone points best onto
    themselves. 0 unless a turn of at least `min_deg` is clearly better than none (a rig that is not symmetric, a tube, a quadruped lying along x keeps 0: nothing changes for the rigs that worked before). Range -90 .. 90 degrees."""
    P = np.array(pts, float)[:, :2]
    if len(P) < 12: return 0.0
    ext = float(np.ptp(np.array(pts, float), axis=0).max())
    def score(th):
        c, s_ = math.cos(th), math.sin(th); Q = P @ np.array([[c, -s_], [s_, c]]); x0 = float(Q[:, 0].mean()); M = Q.copy(); M[:, 0] = 2 * x0 - M[:, 0]
        d = np.linalg.norm(Q[:, None, :] - M[None, :, :], axis=2).min(axis=1); return float(d.mean())
    s0 = score(0.0); best = min((score(math.radians(t)), t) for t in range(-89, 91)); sb, tb = best
    if abs(tb) < min_deg or sb > 0.5 * s0 or s0 < 0.004 * ext: return 0.0
    fine = min((score(math.radians(tb + dt)), tb + dt) for dt in np.arange(-1.0, 1.01, 0.25))
    return math.radians(fine[1])


def auto_map2(arm, mesh_objs, subject, opts=None):
    o = dict(twist_deg=TWIST_DEG, hinge_deg=HINGE_DEG, merge=True, fold=True, hinges=True, limits=True, stages=True, pins=True, size=True)
    o.update(opts or {})
    Mw = np.array(arm.matrix_world)
    bones = [b for b in arm.data.bones if b.use_deform]; names = [b.name for b in bones]; nset = set(names)

    def dpar(b):
        p = b.parent
        while p is not None and p.name not in nset: p = p.parent
        return p.name if p else None
    par = {b.name: dpar(b) for b in bones}
    kids = {n: [m for m in names if par[m] == n] for n in names}
    H = {b.name: Mw[:3, :3] @ np.array(b.head_local) + Mw[:3, 3] for b in bones}
    T = {b.name: Mw[:3, :3] @ np.array(b.tail_local) + Mw[:3, 3] for b in bones}
    yaw = _character_yaw([H[n] for n in names] + [T[n] for n in names])   # V611 (R-S9): a character turned about Z (object rotated, or modelled facing sideways) is worked on in a copy turned back so its sagittal plane is x = const; the frame written below is turned forward again
    if yaw:
        cy_, sy_ = math.cos(yaw), math.sin(yaw); Rz_ = np.array([[cy_, sy_, 0.0], [-sy_, cy_, 0.0], [0.0, 0.0, 1.0]])
        H = {k: Rz_ @ v for k, v in H.items()}; T = {k: Rz_ @ v for k, v in T.items()}
    D = {n: T[n] - H[n] for n in names}; Ln = {n: float(np.linalg.norm(D[n])) for n in names}
    def ang(a, b): return math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)))))
    bend = {n: (ang(D[par[n]], D[n]) if par[n] else None) for n in names}
    roots = [n for n in names if par[n] is None]
    sub = {}
    def subsize(n):
        if n not in sub: sub[n] = 1 + sum(subsize(k) for k in kids[n])
        return sub[n]
    root = max(roots, key=subsize)
    pts = np.array([H[n] for n in names] + [T[n] for n in names])
    ext = pts.max(0) - pts.min(0); longest = float(ext.max()); height = float(ext[2])
    x0 = float(H[root][0]); xb = float(0.5 * (pts[:, 0].max() + pts[:, 0].min()))  # V61 (item 6): the midline of the skeleton: the x of the root joint (the bounding box centre when the root is far from it), not world x = 0 (the bare Mixamo armature sits at x = 4.5 m: the left arm became the spine path, the neck a limb)
    if abs(x0 - xb) > 0.05 * longest: x0 = xb  # V61 (item 6)
    G = []
    G.append(dict(item="root", what="%s (biggest of %d deform roots)" % (root, len(roots)), certain=len(roots) == 1))

    # ---- R1 twist halves
    merged = {}                                         # bone -> head bone of its segment
    why = []
    if o["merge"]:
        for n in names:
            p = par[n]
            if p is None: continue
            if kids[p] != [n] or not kids[n] or par[p] is None: continue
            gap = float(np.linalg.norm(H[n] - T[p]))
            if gap > 0.002 * longest or bend[n] >= o["twist_deg"] or abs(Ln[n] / max(Ln[p], 1e-9) - 1.0) > 0.10: continue
            if bend[p] < TWIST_NEIGHBOUR_DEG: continue
            if min(bend[k] for k in kids[n]) < TWIST_NEIGHBOUR_DEG: continue
            merged[n] = p; why.append("%s into %s (bend %.2f deg, lengths %.3f/%.3f, joint before %.1f deg, after %.1f deg)" % (n, p, bend[n], Ln[p], Ln[n], bend[p], min(bend[k] for k in kids[n])))
    def seg_head(n):
        while n in merged: n = merged[n]
        return n
    segs = [n for n in names if n not in merged]
    seg_bones = {s: [n for n in names if seg_head(n) == s] for s in segs}
    seg_last = {s: [n for n in seg_bones[s] if not any(k in seg_bones[s] for k in kids[n])][0] for s in segs}
    spar = {s: (seg_head(par[s]) if par[s] else None) for s in segs}
    skids = {s: [k for k in segs if spar[k] == s] for s in segs}
    G.append(dict(item="twist halves", what="%d merged: %s" % (len(merged), why), certain=False,
                  note="rule R1: a zero-bend joint (< %.1f deg) between two bent joints, equal halves, connected" % o["twist_deg"]))
    ssub = {}
    def ssize(s):
        if s not in ssub: ssub[s] = 1 + sum(ssize(k) for k in skids[s])
        return ssub[s]

    # ---- R2 main path
    # the spine of a mirror-symmetric character runs in the x = 0 plane: follow the midline child with the biggest subtree; no midline child: the biggest subtree (old rule)
    mid = lambda s: abs(H[s][0] - x0) < 0.02 * longest and abs(T[seg_last[s]][0] - x0) < 0.02 * longest  # V61 (item 6): relative to the skeleton's midline
    path = [root]
    while skids[path[-1]]:
        ks = skids[path[-1]]; km = [k for k in ks if mid(k)]
        path.append(max(km if (km and mid(path[-1])) else ks, key=ssize))
    onpath = set(path)
    def branches(s):
        return [k for k in skids[s] if k not in onpath and ssize(k) >= 2]
    nlimb = {s: len(branches(s)) for s in path}
    # ---- R3 fold single leaf bones off the trunk path (markers)
    folded = {}
    # ---- R4 chest
    cand = [(nlimb[s], i, s) for i, s in enumerate(path) if i > 0 and nlimb[s] >= 2 and i < len(path) - 1]
    chest = max(cand)[2] if cand else None
    hind = None
    for i, s in enumerate(path):
        if nlimb[s] >= 2 and s != chest: hind = s; break
    G.append(dict(item="chest", what=("%s (limb branches along the path: %s)" % (chest, {s: nlimb[s] for s in path if nlimb[s]})) if chest else "none (no path joint with 2 limb branches): stages left to the kit",
                  certain=False, note="rule R4: most limb branches, ties to the head end"))
    G.append(dict(item="hind carrier", what=str(hind), certain=False, note="the path joint nearest the root where >= 2 limbs branch; the kit v5_3 has no slot for it (one carrier: the chest)"))
    # skin weights per segment: a path end without weights is a marker (Mixamo HeadTop_End): the head is the last weighted path segment
    wsum_ = {n: 0.0 for n in names}; amax_ = {n: 0 for n in names}   # V611 (R-S14)
    wcount = {n: 0 for n in names}; dom = {n: 0 for n in names}  # V611 (A2): dom = vertices owned by the bone (weight >= 0.5)
    for ob in mesh_objs:
        gi = {g.index: g.name for g in ob.vertex_groups}
        for v in ob.data.vertices:
            bw_ = 0.0; bn_ = None   # V611 (R-S14): the dominant (max weight) bone of this vertex
            for g in v.groups:
                if g.weight > 1e-4 and gi.get(g.group) in wcount: wcount[gi[g.group]] += 1
                if g.weight >= 0.5 and gi.get(g.group) in dom: dom[gi[g.group]] += 1  # V611 (A2): the vertices this bone really owns (weight 0.5 or more)
                if gi.get(g.group) in wsum_: wsum_[gi[g.group]] += g.weight   # V611 (R-S14): the total weight of the bone
                if g.weight > bw_ and gi.get(g.group) in amax_: bw_ = g.weight; bn_ = gi[g.group]
            if bn_ is not None: amax_[bn_] += 1   # V611 (R-S14): vertices where this bone has the largest weight
    segw = {s: sum(wcount[b] for b in seg_bones[s]) for s in segs}
    ci = path.index(chest) if chest else None
    trunk_path = path[:ci + 1] if chest else []
    hi_ = len(path) - 1
    while chest and hi_ > ci + 1 and segw[path[hi_]] == 0: hi_ -= 1
    neck = path[ci + 1:hi_] if chest else []
    headj = path[hi_] if chest else None
    if o["fold"] and chest:
        for s in trunk_path:
            for k in skids[s]:
                if k not in onpath and ssize(k) == 1: folded[k] = s
    G.append(dict(item="marker bones folded", what="%s" % folded, certain=False, note="rule R3: single leaf bones hanging from the trunk path; their vertices follow the parent joint"))
    # V611 (A2): a leaf bone that owns no vertex (Mixamo LeftHandMiddle4: 13 vertices, none above weight 0.5, and the tip bones of the toes and thumbs) deforms nothing: it must not be a joint with a section of its own
    # (it could not be grabbed or pinned). It is folded into its parent like the markers above, and the parent's .tip joint is taken at the folded bone's tail: the fingertip of the last bone that deforms
    dead_tip = {}; dead_sc_ = {}   # V611 (R-S14)
    again = True
    while again:
        again = False
        for s_ in segs:
            if s_ in folded or s_ in onpath or spar[s_] is None or spar[s_] in folded: continue
            if [k for k in skids[s_] if k not in folded]: continue   # not a leaf (any more)
            if sum(dom[b] for b in seg_bones[s_]) > 0: continue       # it owns skin: a real bone
            if sum(amax_[b] for b in seg_bones[s_]) > 0: continue     # V611 (R-S14): it is the dominant bone of a vertex (smooth skinning: a real fingertip or jaw bone often has no weight >= 0.5 but is still the largest one somewhere): a real bone
            if sum(wsum_[b] for b in seg_bones[s_]) >= DEAD_REL * max(sum(wsum_[b] for b in seg_bones[spar[s_]]), 1e-9): continue   # V611 (R-S14): its total weight is not negligible next to its parent's: a real bone
            folded[s_] = spar[s_]; again = True
            cand_ = dead_tip.get(s_, seg_last[s_]); par_ = spar[s_]   # V611 (R-S14): with several dead leaves on one parent the tip is the tail of the one that lies along the parent's own direction (it was the last one visited)
            d_ = T[seg_last[par_]] - H[par_]; e_ = T[cand_] - H[par_]; sc_ = float(d_ @ e_) / (np.linalg.norm(d_) * np.linalg.norm(e_) + 1e-12)
            if par_ not in dead_tip or sc_ > dead_sc_[par_]: dead_tip[par_] = cand_; dead_sc_[par_] = sc_
    if dead_tip: G.append(dict(item="dead leaf bones folded", what="%d: %s" % (len(dead_tip), sorted(dead_tip.values())), certain=False, note="V611 (A2): leaf bones that own no vertex (no weight >= 0.5) are folded into their parent; the parent's tip is the folded bone's tail"))
    keep = [s for s in segs if s not in folded]

    # ---- R6 branch classes
    def chain_of(k):
        c = [k]
        while [q for q in skids[c[-1]] if q not in folded]: c.append(max([q for q in skids[c[-1]] if q not in folded], key=ssize))  # V611 (A2): a folded (dead) leaf never ends a chain
        return c
    def mirror_ok(c):
        P = np.array([H[s] for s in c] + [T[seg_last[c[-1]]]])
        for b0 in keep:
            if b0 == c[0] or b0 in onpath: continue
            c2 = chain_of(b0)
            if len(c2) != len(c): continue
            P2 = np.array([H[s] for s in c2] + [T[seg_last[c2[-1]]]]); P2[:, 0] = 2.0 * x0 - P2[:, 0]  # V61 (item 6): mirror about the midline
            if float(np.abs(P2 - P).max()) < 0.01 * longest: return True
        return False
    bran = []                                           # (attach, chain, cls)
    for s in (path if chest else []):
        for k in skids[s]:
            if k in onpath or k in folded: continue
            c = chain_of(k)
            P = np.array([H[q] for q in c] + [T[seg_last[c[-1]]]])
            if mirror_ok(c): cls = "limb"
            elif float(np.abs(P[:, 0] - x0).max()) < 0.02 * longest: cls = "tail"  # V61 (item 6)
            else: cls = "free"
            bran.append((s, c, cls))
    G.append(dict(item="branches", what=["%s -> %s (%s, %d segments)" % (s, c[0], cls, len(c)) for s, c, cls in bran], certain=False, note="rule R6: paired = limb, midline = tail"))

    # ---- ground (R9)
    zmin = None
    for ob in mesh_objs:
        Mo = np.array(ob.matrix_world); a = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertices.foreach_get("co", a)
        z = (a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])[:, 2].min(); zmin = z if zmin is None else min(zmin, z)
    band = 0.03 * longest
    ground_ok = zmin is not None and abs(zmin) <= band

    # ---- joints
    J = {}
    cls = {}
    for s in keep:
        J[s] = dict(parent=spar[s], bone=s, end="head", kind="ball")
    leaves = [s for s in keep if not [k for k in skids[s] if k not in folded]]
    for s in leaves: J[s + ".tip"] = dict(parent=s, bone=dead_tip.get(s, seg_last[s]), end="tail", kind="tip")  # V611 (A2): the tip of a bone whose weightless leaf was folded is the leaf's tail
    if chest:
        cls[root] = "root"
        for s in trunk_path[1:]: cls[s] = "spine"
        for s in neck: cls[s] = "neck"
        for s in path[path.index(headj):]: cls[s] = "head"
    girdles = []; limb_info = []
    for s, c, cl in bran:
        if cl == "tail":
            for q in c: cls[q] = "tail"
            continue
        if cl != "limb": continue
        cc = list(c)
        if s == chest and len(cc) >= 4: cls[cc[0]] = "girdle"; girdles.append(cc[0]); cc = cc[1:]
        cls[cc[0]] = "limb_root"; cls[cc[-1]] = "end"
        # R9b foot: the joints of a ground-touching limb that lie within the foot band (6 % of the size above the ground). The FIRST of them keeps 3 axes (class "end"):
        # a foot pinned flat needs roll and yaw there, a hinge would lock the leg's sideways tilt (found on the plain biped: hips sideways 6 -> 99 mm short with a hinged ankle)
        gnd = bool(ground_ok and T[seg_last[c[-1]]][2] - zmin <= band)
        foot = [q for q in cc[1:] if gnd and H[q][2] - zmin <= FOOT_BAND * longest]
        if foot: cls[foot[0]] = "end"
        for q in cc[1:-1]:
            if foot and q == foot[0]: continue
            ch = [k for k in skids[q] if k not in folded]
            if not ch: continue
            # rest bend AT the joint q = angle between the incoming segment (parent joint -> q) and the outgoing one (q -> child joint)
            d_in = H[q] - H[spar[q]]; d_out = H[ch[0]] - H[q]
            b_ = ang(d_in, d_out)
            if o["hinges"] and b_ >= o["hinge_deg"]:
                cls[q] = "hinge"; J[q]["kind"] = "hinge"; J[q]["hinge"] = dict(axis="chain_normal", child=ch[0], bend_deg=[0, 150]); J[q]["_rest_bend_deg"] = round(b_, 2)
            else:
                cls[q] = "straight"; J[q]["_rest_bend_deg"] = round(b_, 2)
        limb_info.append(dict(attach=s, chain=c, girdle=c[0] in girdles, ground=gnd, foot=foot))
    if o["limits"]:
        for s in keep:
            k = cls.get(s)
            if k in LIM and J[s]["kind"] == "ball": J[s]["box_rad"] = LIM[k]
    G.append(dict(item="joint classes", what={k: sorted(s for s in keep if cls.get(s) == k) for k in sorted(set(cls.values()))}, certain=False, note="rules R7, R8"))

    # ---- pins (R9)
    parts = {}; default = []
    for li in limb_info + [dict(attach=s, chain=c, ground=bool(ground_ok and T[seg_last[c[-1]]][2] - zmin <= band)) for s, c, cl in bran if cl != "limb"]:
        e = li["chain"][-1]; pid = "foot:" + e if li["ground"] else "end:" + e
        parts[pid] = (list(li.get("foot") or [e]) if li["ground"] else [e]) + [e + ".tip"]  # R9b: the whole foot (every joint in the foot band) + the tip
        if li["ground"] and o["pins"]: default.append(pid)
    for s in path: parts.setdefault("joint:" + s, [s])
    if path[-1] + ".tip" in J: parts["end:" + path[-1]] = [path[-1], path[-1] + ".tip"]
    G.append(dict(item="pins", what="ground plane z=0 band %.3f m, lowest vertex %.3f m (%s); default pins %s" % (band, zmin if zmin is not None else float("nan"), "on the ground" if ground_ok else "NOT on the ground: no default pins", default), certain=False))

    # ---- size (R10)
    if o["size"]:
        if 0.25 <= longest <= 10.0: nz = dict(height_m=1.75, accept=[0.0, 1e9]); K = 1.0
        else: nz = dict(height_m=1.75 * max(height, 1e-6) / longest, accept=[0.0, 0.0]); K = 1.75 / longest
        scale_m = 0.7 * longest
    else:
        nz = dict(height_m=1.75, accept=[0.0, 1e9]); K = 1.0; diag = float(np.linalg.norm(ext)); scale_m = 0.54 * diag
    G.append(dict(item="size", what="longest dimension %.3f m, height %.3f m -> K %.3f, scale_m %.3f" % (longest, height, K, scale_m), certain=False))

    mf = {}
    for s in keep:
        for b in seg_bones[s]: mf[b] = s
    for f, p in folded.items():
        for b in seg_bones[f]: mf[b] = p
    st = None
    if chest and o["stages"]:
        g2 = neck + girdles
        st = dict(trunk=trunk_path + neck, g4=[root], g3=trunk_path[1:], g2=g2)
    m = dict(format=2, engine="plain", subject=subject, note="generated by the reviewer's auto_map2 (bones + mesh only)", armature=arm.name, meshes=[ob.name for ob in mesh_objs], joints=J,
             frame=dict(up=[0, 0, 1.0], forward=[math.sin(yaw), -math.cos(yaw), 0.0] if yaw else [0, -1.0, 0]),   # V611 (R-S9): turned by the character's yaw
             size=dict(root=root, ground=[l + ".tip" for l in leaves][-1:], ratio=0.925, normalise=nz, scale_m=scale_m),
             mesh_follow=mf, fk={s: dict(control=s, gain=1.0) for s in keep if s != root}, limbs={}, pins=dict(default=default, parts=parts, orient=[]),
             solver=(dict(stages=st) if st else {}), scenarios={}, roles=(dict(hips=root, chest=chest) if chest else {}),
             translate=dict(control=root, anchor=root, rotates=True),
             _auto2=dict(path=path, chest=chest, hind_carrier=hind, neck=neck, head=headj, merged=merged, folded=folded, classes=cls, branches=[(s, c, cl) for s, c, cl in bran], K=K, longest=longest, height=height))
    return m, G


def auto_map(arm, mesh_names, subject="A", opts=None):  # V6 (item 8): the same call as plain5.auto_map (the window / test launcher call it for a skeleton without a map file); returns the map dict. The list of guesses (what each rule decided and how sure it is) is in map["_guesses"]
    import bpy
    objs = [bpy.data.objects[n] for n in mesh_names]
    m, G = auto_map2(arm, objs, subject, opts)
    m["_guesses"] = G
    m.setdefault("note", "generated by the kit's automatic map (bones + mesh only)")
    return m
