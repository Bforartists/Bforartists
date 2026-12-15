# SPDX-License-Identifier: GPL-2.0-or-later
"""Find the limb under the cursor: a tube (centre line with radii) in a mesh, from one ray and a part spec.

Pure functions, no UI, no GPU. Used by the drop operator (every mouse move) and by the headless tests.
All ray casts go to ONE evaluated mesh object (the body chosen at the seed), through Object.ray_cast, and are counted.

Steps (same names as the brief, round 2):
  A  seed: the thickness centre c0 and thickness t0 on the cursor ray (placement.thickness_centre, round 1 body rule).
  B  axis: directions every 10 degrees in the plane perpendicular to the view ray; a run steps from c0 along a direction
     and casts a view-parallel chord at every step while the thickness stays in 0.3..2.5 x t0 and does not jump by more
     than 1.6 x between steps. The direction with the longest two-sided run is the axis; refined by +-5 and +-2.5 degrees.
  C  medial line: walk from c0 to both ends; at every step the chord midpoint along the view, then the midpoint of two
     side rays along (walking direction x view); the walking direction follows the last centres, so bends are followed.
     A walk stops at a thickness jump (1.8 x the running median: the body) or when the chord is gone (the tip).
  Root rule: the end that opens into a bigger volume; else the thicker end. `flip` swaps it.
  Joints: root end, wrist at the part's hand proportion from the tip, elbows at the strongest bends (above 15 degrees)
  first, then evenly. A "chord" is the pair of surface points around a point p along the view ray.
"""
import math
import time
import statistics
from mathutils import Vector

from . import placement

STEP_RATIO = 0.25          # step = this x the seed radius (not below MIN_STEP)
MIN_STEP = 0.004           # metres
MAX_RUN = 3.0              # metres, longest run or walk on one side
THICK_LO, THICK_HI, THICK_JUMP = 0.3, 2.5, 1.6      # axis search limits (x seed thickness; step to step)
BODY_WINDOW = 12          # the running median of the walk covers the last steps (about 12 x step)
BODY_JUMP = 1.8            # walk: thickness above this x the running median = the body
TIP_RATIO = 0.06           # walk: thickness below this x the running median = the tip (fingers)
BEND_MIN_DEG = 15.0
EPS = 1e-4
BEYOND_MIN = 0.15         # a jump in thickness is the body only when the volume goes on for this long (metres); a palm does not
BEYOND_MAX = 0.3

# a part spec: what the finder needs to know about the part (data, not code)
SPECS = {
    "arm": dict(landmarks=["shoulder", "elbow", "wrist", "hand_tip"], elbows=1, root_kind="limb_root", tip_kind="digit_root"),
    "chain2": dict(landmarks=["root", "e1", "e2", "wrist", "hand_tip"], elbows=2, root_kind="limb_root", tip_kind="digit_root"),
    "chain3": dict(landmarks=["root", "e1", "e2", "e3", "wrist", "hand_tip"], elbows=3, root_kind="limb_root", tip_kind="digit_root"),
    # round 4: the leg. hip, knee, ankle, toe tip; the foot roll's heel and ball are derived in the recipe (the finder cannot see them)
    "leg": dict(landmarks=["hip", "knee", "ankle", "toe_tip"], elbows=1, root_kind="leg_root", tip_kind="-"),
}
# proportions measured on the light biped's arm (shoulder -> wrist -> fingertip, see FINDINGS); max_radius: a seed thicker than this is no limb
COMMON = dict(elbow_frac=0.545, hand_frac=0.279, root_inset=0.0, max_radius=0.12, min_length=0.18, max_length=1.4)


class Cast:
    """Ray casts against one evaluated object, world space in and out, counted."""

    def __init__(self, depsgraph, obj):
        self.dg, self.obj = depsgraph, obj
        self.scene = depsgraph.scene
        self.n = 0

    def ray(self, o, d):
        """first surface of the object along d from o: (point, unit normal), world space, or None. Surfaces of other objects are
        passed through. (Scene.ray_cast, not Object.ray_cast: the second one crashed on a mesh with an armature modifier.)"""
        for _ in range(8):
            self.n += 1
            hit, loc, nor, _f, ob, _m = self.scene.ray_cast(self.dg, o, d, distance=1.0e7)
            if not hit:
                return None
            if ob == self.obj:
                return loc, nor
            o = loc + d * EPS
        return None

    def chord(self, p, d):
        """(entry, exit) around p along d; None when p is not inside the mesh (the first surface faces the ray)"""
        f = self.ray(p, d)
        if f is None or f[1].dot(d) <= 0.0:
            return None
        b = self.ray(p, -d)
        if b is None or b[1].dot(-d) <= 0.0:
            return None
        return b[0], f[0]

    def chord_line(self, p, v, depth_ref, tol):
        """(entry, exit) of the chord along v through the image position of p, taken at the depth nearest to depth_ref
        (within tol). Unlike chord(), p need not lie inside: a limb that points towards or away from the viewer leaves the
        parallel ray of the previous step, and this follows it in depth. None when no chord lies at that depth."""
        q = p + v * (depth_ref - p.dot(v))
        o = q - v * (tol + 0.1)
        entry, best = None, None
        for _ in range(10):
            h = self.ray(o, v)
            if h is None or h[0].dot(v) > depth_ref + tol + 0.4:
                break
            if h[1].dot(v) < 0.0:
                entry = h[0]
            elif entry is not None:
                mid = (entry + h[0]) / 2
                dd = abs(mid.dot(v) - depth_ref)
                if dd <= tol and (best is None or dd < best[0]):
                    best = (dd, (entry, h[0]))
                    break
                entry = None
            o = h[0] + v * EPS
        return best[1] if best else None

    def side(self, p, n):
        """(midpoint, width) of the cross-section chord through p along n, or None"""
        a = self.ray(p, n)
        b = self.ray(p, -n)
        if a is None or b is None or a[1].dot(n) <= 0.0 or b[1].dot(-n) <= 0.0:
            return None
        return (a[0] + b[0]) / 2, (a[0] - b[0]).length


def _plane_basis(v):
    z = Vector((0, 0, 1))
    e1 = z - v * z.dot(v)
    if e1.length < 0.2:
        e1 = Vector((1, 0, 0)) - v * v.x
    e1.normalize()
    return e1, v.cross(e1).normalized()


def _perp(d, v):
    n = d.cross(v)
    if n.length < 0.25:
        n = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0)))
    return n.normalized()


def _run(C, c0, v, u, step, t0):
    """length of the run from c0 along u (view-parallel chords stay limb-like)"""
    prev, k, depth = t0, 1, c0.dot(v)
    while k * step <= MAX_RUN:
        ch = C.chord_line(c0 + u * (k * step), v, depth, 2.0 * step + 0.5 * prev)
        if ch is None:
            break
        t = (ch[1] - ch[0]).length
        if not (THICK_LO * t0 <= t <= THICK_HI * t0) or max(t / prev, prev / t) > THICK_JUMP:
            break
        prev = t
        depth = ((ch[0] + ch[1]) / 2).dot(v)
        k += 1
    return (k - 1) * step


def find_axis(C, c0, v, t0, step):
    """image-plane direction of the limb through c0 (unit, perpendicular to v) and its two-sided run length"""
    e1, e2 = _plane_basis(v)
    cache = {}

    def score(deg):
        deg = round(deg % 180.0, 3)
        if deg not in cache:
            u = e1 * math.cos(math.radians(deg)) + e2 * math.sin(math.radians(deg))
            cache[deg] = (_run(C, c0, v, u, step, t0) + _run(C, c0, v, -u, step, t0), u)
        return cache[deg]
    best = max(range(0, 180, 10), key=lambda a: score(a)[0])
    for h in (5.0, 2.5):
        best = max((best - h, best, best + h), key=lambda a: score(a)[0])
    s, u = score(best)
    return u, s


def _walk(C, c, d, v, step, hist_t, hist_w, limit, max_t):
    """walk from centre c along d; returns (points, thickness, widths, end kind 'body'|'tip'|'limit', stop ratio).
    A chord thicker than BODY_JUMP x the running median starts a pending stretch: if the thickness comes back to normal or the
    tube ends within BEYOND_MIN metres it was a bump (a palm, a paw) and the stretch is kept; if it stays thick for BEYOND_MIN
    metres, or passes max_t, the tube opened into the body and the stretch is dropped."""
    pts, ts, ws = [], [], []
    pend = []            # (centre, t, w) of the thick stretch
    d = d.normalized()
    kind, ratio = "limit", 0.0
    for it in range(int(limit / step)):
        p = c + d * step
        t_prev = ts[-1] if ts else hist_t[0]
        ch = C.chord_line(p, v, p.dot(v), 2.0 * step + 0.3 * (pend[-1][1] if pend else t_prev))
        if ch is None:
            kind = "tip"
            break
        t = (ch[1] - ch[0]).length
        m1 = (ch[0] + ch[1]) / 2
        sd = C.side(m1, _perp(d, v))
        m2, w = (sd if sd is not None else (m1, None))
        mt = statistics.median((hist_t + ts)[-BODY_WINDOW:])
        wl = [x for x in hist_w + ws if x][-BODY_WINDOW:]
        mw = statistics.median(wl) if wl else None
        big = t > BODY_JUMP * mt or (w is not None and mw and w > BODY_JUMP * mw) or t > max_t
        if big:
            pend.append((m2.copy(), t, w))
            c = m2
            if len(pend) * step >= BEYOND_MIN or t > max_t:
                kind, ratio = "body", max(max(x[1] / mt for x in pend), max((x[2] / mw) for x in pend if x[2] and mw) if (mw and any(x[2] for x in pend)) else 0.0)
                pend = []
                break
            continue
        if pend:
            for q, tq, wq in pend:
                pts.append(q); ts.append(tq); ws.append(wq)
            pend = []
        if t < TIP_RATIO * mt:
            kind = "tip"
            break
        c = m2
        pts.append(c.copy()); ts.append(t); ws.append(w)
        if len(pts) >= 2:
            k = min(len(pts) - 1, 4)
            dn = pts[-1] - pts[-1 - k]
            if dn.length > 1e-9:
                d = (d * 0.5 + dn.normalized() * 0.5).normalized()
    for q, tq, wq in pend:           # the tube ended inside a thick stretch: a bump at the tip
        pts.append(q); ts.append(tq); ws.append(wq)
    return pts, ts, ws, kind, ratio


def _trim_growth(ts, step, span=0.14):
    """The walk stopped at the body. The thickness of a limb that opens into a body rises in a ramp just before the stop; the joint
    (shoulder, hip) is the thickest point just before that ramp. From the end go back while the smoothed thickness falls (the ramp),
    then take the largest thickness within 10 cm before the ramp's foot. Returns the number of points to keep."""
    if len(ts) < 6:
        return len(ts)
    sm = [sum(ts[max(0, i - 2):i + 3]) / len(ts[max(0, i - 2):i + 3]) for i in range(len(ts))]
    n = max(2, int(span / step))
    j = len(ts) - 1
    while j > len(ts) - 1 - n and j > 0 and sm[j - 1] < sm[j]:
        j -= 1
    lo = max(0, j - max(2, int(0.10 / step)))
    return lo + max(range(j - lo + 1), key=lambda i: sm[lo + i]) + 1


def _arc(points):
    s = [0.0]
    for a, b in zip(points, points[1:]):
        s.append(s[-1] + (b - a).length)
    return s


def point_at(points, arc, s):
    s = max(0.0, min(arc[-1], s))
    for i in range(1, len(arc)):
        if arc[i] >= s:
            f = (s - arc[i - 1]) / max(arc[i] - arc[i - 1], 1e-12)
            return points[i - 1].lerp(points[i], f)
    return points[-1].copy()


def _bends(points, arc, radius):
    """[(s, angle_deg)] turning angle of the line at every point, over a window of about 3 radii each side"""
    W = min(max(3.0 * radius, 0.05), 0.12)
    out = []
    for i in range(len(points)):
        if arc[i] < W or arc[-1] - arc[i] < W:
            continue
        a = point_at(points, arc, arc[i] - W)
        b = point_at(points, arc, arc[i] + W)
        d1, d2 = points[i] - a, b - points[i]
        if d1.length > 1e-9 and d2.length > 1e-9:
            out.append((arc[i], math.degrees(d1.angle(d2))))
    return out


def plan_joints(points, arc, radii, spec, hand_frac=None, elbow_frac=None, use_bends=True):
    """joint positions along the line from root (s = 0) to tip. -> (list of (name, s), bends)"""
    hand_frac = COMMON["hand_frac"] if hand_frac is None else hand_frac
    elbow_frac = COMMON["elbow_frac"] if elbow_frac is None else elbow_frac
    L = arc[-1]
    names = spec["landmarks"]
    n_el = spec["elbows"]
    if spec.get("proportions") and len(spec["proportions"]) == len(names):
        # BFA #7324: a part made in Part Edit (a tail, a chain) says where its joints lie along its length: the joints go there, whatever the bends are
        return list(zip(names, [p * L for p in spec["proportions"]])), []
    s_w = L * (1.0 - hand_frac)
    r_med = statistics.median(radii) if radii else 0.03
    lo, hi = (0.3, 0.8) if n_el == 1 else (0.12, 0.9)      # a single elbow lies in the middle of the limb; more elbows may lie closer to the ends
    bends = [(s, a) for s, a in _bends(points, arc, r_med) if lo * s_w <= s <= hi * s_w] if use_bends else []      # a leg's knee is not taken from a bend (review round 4: the ankle's bend was taken for it)
    picked = []
    for s, a in sorted(bends, key=lambda x: -x[1]):
        if a < BEND_MIN_DEG or len(picked) >= n_el:
            break
        if all(abs(s - q) > 0.12 * s_w for q, _a in picked):
            picked.append((s, a))
    if n_el == 1 and not picked:
        elbows = [elbow_frac * s_w]
    elif not picked:        # review patch: no bend found: N elbows evenly (bisecting the largest gap gave 1/4, 1/2 for two elbows)
        elbows = [s_w * (k + 1) / (n_el + 1) for k in range(n_el)]
    else:
        elbows = sorted(q for q, _a in picked)
        while len(elbows) < n_el:           # the rest evenly: into the largest gap
            marks = [0.0] + elbows + [s_w]
            gap = max(range(len(marks) - 1), key=lambda i: marks[i + 1] - marks[i])
            elbows = sorted(elbows + [(marks[gap] + marks[gap + 1]) / 2])
    sv = [0.0] + elbows + [s_w, L]
    return list(zip(names, sv)), [dict(s=s, angle_deg=a) for s, a in picked]


def refine_knee(plan, arc, rad):
    """review round 4 (the male's knees were 111 to 120 mm too low): the knee of a leg is a local minimum of the thickness along the centre line. Within 10 % of the leg
    either side of the first guess (a bend, or the proportion) the point that is thinner than both of its sides (the window of 8 % of the leg on each side) by more than 8 %
    wins; no such point: the guess stays. -> (plan, found)"""
    L = arc[-1]
    sk = plan[1][1]
    wdw = 0.08 * L
    best = None
    for i, a_ in enumerate(arc):
        if not (sk - 0.10 * L <= a_ <= sk + 0.10 * L):
            continue
        left = [rad[j] for j in range(len(rad)) if a_ - wdw <= arc[j] <= a_]
        right = [rad[j] for j in range(len(rad)) if a_ <= arc[j] <= a_ + wdw]
        if len(left) < 2 or len(right) < 2:
            continue
        ratio = rad[i] / max(min(max(left), max(right)), 1e-9)
        if ratio < 0.92 and (best is None or ratio < best[0]):
            best = (ratio, i)
    if best is None:
        return plan, False
    return [plan[0], (plan[1][0], arc[best[1]])] + list(plan[2:]), True


WEAK_SNAP = False          # tried: also look around when the tube opens into no body or two (measured: helped one A-pose view, hurt several others, and cost 4 x the time)
SNAP_RADII = (0.02, 0.04, 0.07)     # metres at the view plane: where to look for a limb when the cursor is not on one
SNAP_ANGLES = 12
SNAP_TRIES = 4


def find_tube(depsgraph, origin, direction, target=None, part="arm", flip=False, spec=None, common=None, snap=True):
    """The limb under the cursor ray. `part` selects SPECS; `flip` makes the other end the root.
    When the cursor ray finds no limb (it misses, is a junction too thick for a limb, or runs along the limb), rays parallel to it
    on rings of 2, 4 and 7 cm are tried, nearest first, and the first that gives a tube is used (`snapped_cm` tells how far).
    -> dict(ok, reason, ...). ok False: no tube (the preview shows doubtful, a release builds nothing)."""
    t0_all = time.perf_counter()
    com = dict(COMMON, **(common or {}))
    v = Vector(direction).normalized()
    out = _try(depsgraph, origin, v, target, part, flip, spec, com)
    casts, tries = out["casts"] + out.get("seed_casts", 0), 1
    weak = WEAK_SNAP and out["ok"] and out.get("ends_at_body") != 1       # a tube that opens into no body or into two (a torso, a hand against a thigh)
    if (not out["ok"] or weak) and snap:
        e1, e2 = _plane_basis(v)
        cands = []
        for rho in SNAP_RADII:
            for k in range(SNAP_ANGLES):
                a = 2 * math.pi * k / SNAP_ANGLES
                o2 = Vector(origin) + (e1 * math.cos(a) + e2 * math.sin(a)) * rho
                n0 = placement.CASTS[0]
                c, _en, ex, th, obj, _cf = placement.thickness_centre(depsgraph, o2, v, 1.0e7, target, None)
                casts += placement.CASTS[0] - n0
                if c is not None and ex is not None and 0.01 <= th / 2 <= com["max_radius"]:
                    cands.append((rho, o2))
        best = None
        for rho, o2 in cands[:SNAP_TRIES]:
            alt = _try(depsgraph, o2, v, target, part, flip, spec, com)
            casts += alt["casts"] + alt.get("seed_casts", 0)
            tries += 1
            if alt["ok"] and (not weak or alt.get("ends_at_body") == 1):
                # the tube that passes nearest to the cursor ray
                dist = min(((p - Vector(origin)) - v * (p - Vector(origin)).dot(v)).length for p in alt["points"])
                if best is None or dist < best[0]:
                    alt["snapped_cm"] = rho * 100
                    best = (dist, alt)
        if best is not None:
            out = best[1]
    out["casts"], out["seed_casts"], out["tries"], out["weak"] = casts, 0, tries, bool(out["ok"] and out.get("ends_at_body") != 1)
    out["ms"] = (time.perf_counter() - t0_all) * 1000.0
    return out


def _try(depsgraph, origin, v, target, part, flip, spec, com):
    t_start = time.perf_counter()
    spec = spec or SPECS[part]
    out = dict(ok=False, reason="", part=part, casts=0, ms=0.0, points=[], radii=[], joints=[], bends=[], obj=None, c0=None, r0=0.0,
               root_end="", tip_end="", length=0.0, flipped=bool(flip), axis=None, inside_volume=False)
    n_seed = placement.CASTS[0]
    c0, en, ex, t0, obj, _conf = placement.thickness_centre(depsgraph, origin, v, 1.0e7, target, None)
    out["seed_casts"] = placement.CASTS[0] - n_seed
    if c0 is None or obj is None:
        out["reason"] = "the ray hits no mesh"
        return _done(out, t_start, None)
    out["obj"] = obj
    if ex is None or t0 < 1e-3:
        out["reason"] = "no back surface on the ray"
        return _done(out, t_start, None)
    out["c0"], out["r0"] = Vector(c0), t0 / 2
    out["seed_t"] = ((Vector(en) - Vector(origin)).dot(v), (Vector(ex) - Vector(origin)).dot(v))      # depth of the seed's chord along the ray
    if t0 / 2 > com["max_radius"]:
        out["reason"] = "too thick for a limb (%.0f cm along the ray)" % (t0 * 100)
        return _done(out, t_start, None)
    C = Cast(depsgraph, obj)
    step = max(STEP_RATIO * t0 / 2, MIN_STEP)
    ch0 = C.chord(c0, v)
    if ch0 is None:
        out["reason"] = "the seed is not inside the mesh"
        return _done(out, t_start, C)
    u, run = find_axis(C, c0, v, t0, step)
    out["axis"] = u
    if run < com["min_length"] * 0.5:
        out["reason"] = "no limb direction under the cursor"
        return _done(out, t_start, C)
    sd = C.side(c0, _perp(u, v))
    cc = sd[0] if sd else c0
    w0 = sd[1] if sd else None
    hist_t, hist_w = [t0], ([w0] if w0 else [])
    max_t = 2.0 * com["max_radius"]
    fp, ft, fw, fk, fr = _walk(C, cc, u, v, step, hist_t, hist_w, MAX_RUN, max_t)
    bp, bt, bw, bk, br = _walk(C, cc, -u, v, step, hist_t, hist_w, MAX_RUN, max_t)
    med_t = statistics.median(hist_t + ft + bt)
    ws_all = [x for x in hist_w + fw + bw if x]
    med_w = statistics.median(ws_all) if ws_all else None
    ends = []
    for name, (p, t, w, k) in (("fwd", (fp, ft, fw, fk)), ("back", (bp, bt, bw, bk))):
        j = _trim_growth(t, step) if k == "body" else len(p)
        ends.append(dict(name=name, pts=p[:j], ts=t[:j], ws=w[:j], kind=k, grew=len(p) - j, ratio=(fr if name == "fwd" else br)))
    # line from the back end to the forward end
    pts = list(reversed(ends[1]["pts"])) + [cc] + ends[0]["pts"]
    ts = list(reversed(ends[1]["ts"])) + [t0] + ends[0]["ts"]
    ws = list(reversed(ends[1]["ws"])) + [w0] + ends[0]["ws"]
    rad = [(0.5 * w if w else 0.5 * t) for t, w in zip(ts, ws)]
    if len(pts) < 3 or _arc(pts)[-1] < com["min_length"]:
        out.update(points=pts, radii=rad)
        out["reason"] = "no limb found (tube %.0f cm)" % (_arc(pts)[-1] * 100 if len(pts) > 1 else 0.0)
        return _done(out, t_start, C)
    if _arc(pts)[-1] > com["max_length"]:
        out.update(points=pts, radii=rad)
        out["reason"] = "too long for a limb (%.0f cm: the line ran on into the body)" % (_arc(pts)[-1] * 100)
        return _done(out, t_start, C)
    # root: the end that opens into a bigger volume; else the thicker end
    n_back = len(ends[1]["pts"])
    kind_a, kind_b = ends[1]["kind"], ends[0]["kind"]        # line start (back), line end (fwd)
    if kind_a == "body" and kind_b != "body":
        root_at_start = True
    elif kind_b == "body" and kind_a != "body":
        root_at_start = False
    else:      # both ends open into a volume (an A-posed hand against the thigh), or neither (a floating limb): the thicker end
        k = max(2, len(pts) // 6)
        root_at_start = statistics.mean(rad[:k]) >= statistics.mean(rad[-k:])
    out["root_end"] = ("body" if (kind_a if root_at_start else kind_b) == "body" else "thicker end")
    if kind_a == "body" and kind_b == "body":
        out["root_end"] = "thicker end"
    out["tip_end"] = kind_b if root_at_start else kind_a
    out["inside_volume"] = out["root_end"] == "body"
    out["ends_at_body"] = int(kind_a == "body") + int(kind_b == "body")      # a limb opens into exactly one body; 0 or 2 is a weak find
    if flip:
        root_at_start = not root_at_start
        out["root_end"] = "flipped"
        out["tip_end"] = "-"
    if not root_at_start:
        pts, rad = pts[::-1], rad[::-1]
    if out["root_end"] == "body" and com["root_inset"] > 0:
        # the joint of a limb that opens into a body lies inside the body: extend the line inwards by a part proportion
        arc0 = _arc(pts)
        k = next((i for i, a in enumerate(arc0) if a >= 0.05), len(pts) - 1)
        dr = pts[0] - pts[k]
        if dr.length > 1e-9:
            pts = [pts[0] + dr.normalized() * (com["root_inset"] * arc0[-1])] + pts
            rad = [rad[0]] + rad
    arc = _arc(pts)
    plan, bends = plan_joints(pts, arc, rad, spec, com["hand_frac"], com["elbow_frac"])
    out.update(ok=True, points=pts, radii=rad, length=arc[-1], arc=arc, bends=bends,
               joints=[(n, point_at(pts, arc, s), s) for n, s in plan])
    return _done(out, t_start, C)


def _done(out, t_start, C):
    out["casts"] = C.n if C is not None else 0
    out["ms"] = (time.perf_counter() - t_start) * 1000.0
    return out


def with_root(out, pos, part=None, spec=None, common=None):
    """The same tube with its root joint moved to `pos` (a socket): the line starts at pos, runs on through the tube points that lie
    beyond it, and the joints are planned again on the shorter line. Returns a new result dict."""
    if not out.get("ok"):
        return out
    spec = spec or SPECS[part or out["part"]]
    com = dict(COMMON, **(common or {}))
    pts, rad = out["points"], out["radii"]
    pos = Vector(pos)
    k = min(range(len(pts)), key=lambda i: (pts[i] - pos).length)
    d = (pts[min(k + 3, len(pts) - 1)] - pts[k]).normalized() if k + 1 < len(pts) else (pts[-1] - pts[0]).normalized()
    while k + 1 < len(pts) and (pts[k] - pos).dot(d) <= 0.0:       # skip tube points that lie before the socket
        k += 1
    new_pts = [pos] + pts[k:]
    new_rad = [rad[min(k, len(rad) - 1)]] + rad[k:]
    arc = _arc(new_pts)
    plan, bends = plan_joints(new_pts, arc, new_rad, spec, com["hand_frac"], com["elbow_frac"], use_bends=(part or out.get("part")) != "leg")
    if (part or out.get("part")) == "leg" and len(plan) >= 3:
        plan, _found = refine_knee(plan, arc, new_rad)
    r = dict(out)
    r.update(points=new_pts, radii=new_rad, arc=arc, length=arc[-1], bends=bends, joints=[(n, point_at(new_pts, arc, s), s) for n, s in plan], socket=pos.copy())
    return r
