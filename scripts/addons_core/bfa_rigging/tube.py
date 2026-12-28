# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
What the finders know about a limb of each kind (SPECS: its landmarks and number of elbows) and the joints along its
centre line: the line runs from the root to the tip, joints go to its strongest bends or to the proportions of the limb.
Pure functions, no UI, no GPU. The name comes from the tube the line is the middle of; limb.py measures that tube.
"""
import math
import statistics
from mathutils import Vector

BEND_MIN_DEG = 15.0
# what the finders need to know about each kind of limb (data, not code); assets of the artist add their own entries
SPECS = {
    "arm": dict(landmarks=["shoulder", "elbow", "wrist", "hand_tip"], elbows=1,
                root_kind="limb_root", tip_kind="digit_root"),
    "chain2": dict(landmarks=["root", "e1", "e2", "wrist", "hand_tip"], elbows=2,
                   root_kind="limb_root", tip_kind="digit_root"),
    "chain3": dict(landmarks=["root", "e1", "e2", "e3", "wrist", "hand_tip"], elbows=3,
                   root_kind="limb_root", tip_kind="digit_root"),
    # hip, knee, ankle, toe tip; the heel and ball of the foot roll are derived where the bones are built (the finder
    # cannot see them)
    "leg": dict(landmarks=["hip", "knee", "ankle", "toe_tip"], elbows=1, root_kind="leg_root", tip_kind="-"),
}
# proportions of an arm: where the elbow lies between shoulder and wrist, and the share of the hand in the whole
COMMON = dict(elbow_frac=0.545, hand_frac=0.279)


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
        # an asset made from the artist's own bones (a tail, a chain) says where its joints lie along its length:
        # they go there, whatever the bends are
        return list(zip(names, [p * L for p in spec["proportions"]])), []
    s_w = L * (1.0 - hand_frac)
    r_med = statistics.median(radii) if radii else 0.03
    # a single elbow lies in the middle of the limb; more elbows may lie closer to the ends
    lo, hi = (0.3, 0.8) if n_el == 1 else (0.12, 0.9)
    # a leg's knee is not taken from a bend: the bend at the ankle would be taken for it
    bends = [(s, a) for s, a in _bends(points, arc, r_med) if lo * s_w <= s <= hi * s_w] if use_bends else []
    picked = []
    for s, a in sorted(bends, key=lambda x: -x[1]):
        if a < BEND_MIN_DEG or len(picked) >= n_el:
            break
        if all(abs(s - q) > 0.12 * s_w for q, _a in picked):
            picked.append((s, a))
    if n_el == 1 and not picked:
        elbows = [elbow_frac * s_w]
    elif not picked:        # no bend found: N elbows evenly (halving the largest gap would not be even for two)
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
    """
    The knee of a leg is a local minimum of the thickness along the centre line. Within 10 % of the leg either side of
    the first guess (a bend, or the proportion) the point that is thinner than both of its sides (a window of 8 % of the
    leg on each side) by more than 8 % wins; no such point: the guess stays. -> (plan, found)
    """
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


def with_root(out, pos, part=None, spec=None, common=None):
    """
    The same result with its root joint moved to `pos` (a socket): the line starts at pos, runs on through the points
    that lie beyond it, and the joints are planned again on the shorter line. Returns a new result dict.
    """
    if not out.get("ok"):
        return out
    spec = spec or SPECS[part or out["part"]]
    com = dict(COMMON, **(common or {}))
    pts, rad = out["points"], out["radii"]
    pos = Vector(pos)
    k = min(range(len(pts)), key=lambda i: (pts[i] - pos).length)
    d = (pts[min(k + 3, len(pts) - 1)] - pts[k]).normalized() if k + 1 < len(pts) else (pts[-1] - pts[0]).normalized()
    while k + 1 < len(pts) and (pts[k] - pos).dot(d) <= 0.0:       # skip the points that lie before the socket
        k += 1
    new_pts = [pos] + pts[k:]
    new_rad = [rad[min(k, len(rad) - 1)]] + rad[k:]
    arc = _arc(new_pts)
    plan, bends = plan_joints(new_pts, arc, new_rad, spec, com["hand_frac"], com["elbow_frac"],
                              use_bends=(part or out.get("part")) != "leg")
    if (part or out.get("part")) == "leg" and len(plan) >= 3:
        plan, _found = refine_knee(plan, arc, new_rad)
    r = dict(out)
    r.update(points=new_pts, radii=new_rad, arc=arc, length=arc[-1], bends=bends,
             joints=[(n, point_at(new_pts, arc, s), s) for n, s in plan], socket=pos.copy())
    return r
