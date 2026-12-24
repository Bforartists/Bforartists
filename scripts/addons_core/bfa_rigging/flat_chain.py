# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7394 - flat rigs: from pieces to a limb. A limb is a row of SEGMENTS (upper, lower, end; more for longer chains); a segment is a set of pieces. The model below is
what the finder makes and what the artist corrects (click a piece in or out, move it to the next segment, click where an unclear joint is).

A model is a dict:
  F          the Flat reading (flat.py)          variant, names (joint names), leg
  chosen     ids of the limb's pieces            override  {id: segment} set by the artist
  clicked    {joint index: (u, v)}               flip      root end turned round
  slots      [[ids], ...] one list per segment, root first (from recompute); a piece that covers two segments is in both
  joints       [(u, v)] one per joint name         ask       [joint indices the drawing does not show: the artist is asked]

Invariants:
  * a joint inside a piece is never a silent guess: it comes from the piece's own bend or narrowing, or from a click (or a dragged handle);
  * two pieces with a body piece between them in depth are never joined (near and far limb);
  * a chain never folds back on itself (more than FOLD degrees at a joint), so a hand lying on a thigh does not start a leg;
  * the end segment holds the hand or foot;
  * a "character" is what hangs from one torso: two torsos side by side are two characters, even when their pieces touch.
"""
import itertools
import math
import numpy as np

BODY_WIDTH = 1.7           # a piece this many times wider than the middle-sized piece is the body
BODY_AREA = 0.15           # ... and at least this share of the largest piece's area
TWIN_AREA = 0.4            # a second torso is at least this share of the first one's area ...
TWIN_SHARED = 0.12         # ... overlaps it by less than this share (chest and hips of one body lie on each other) ...
TWIN_LEVEL = 0.35          # ... and stands level with it: centres apart in height by less than this share of the taller one
HORIZONTAL = 1.45          # a torso this many times longer across than up is a body on all fours
SMALL = 0.015              # pieces under this share of the largest one's area (eyes, fingers, buttons) do not count for the middle size
REACH = 1.2                # an overlap is at a piece's end when it reaches within this x the end radius of the outermost point
END_RATIO = 2.0            # the two ends of a joint have about the same radius (a glove is wider than the wrist)
END_RATIO_TIP = 3.5        # ... a short piece drawn over the end of a longer, thinner one may be wider still (a big shoe on a thin leg)
GAP = 1.0                  # pieces drawn a little short of each other still join: a gap up to this x the end radius
FOLD = 140.0               # degrees: the most a chain may turn at a joint
COVER = 0.6                # an accessory (sleeve, cuff, glove, shoe) lies with this share of its area on the piece it covers
BEND = 25.0                # degrees: a clear bend of a one-piece drawing
BEND_STRAIGHT = 10.0       # degrees: below this the limb counts as straight and the joint is nudged in the plane so the IK has a side
REACH_OUT = 0.5
BEND_NUDGE = 0.02          # ... by this share of the limb length


def _d(a, b):
    return float(np.linalg.norm(a - b))


def _angle(a, b):
    n = float(np.linalg.norm(a) * np.linalg.norm(b))
    return 0.0 if n < 1e-12 else math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / n))))


# --------------------------------------------------------------------------------------------- body, accessories
def backdrops(F):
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
    if "med" not in F.cache:
        # BFA #7394 - without the small details: a face with eyes and brows made the middle-sized piece so small that a thigh was taken for the body
        least = SMALL * largest_area(F)
        F.cache["med"] = float(np.median([F.shape(p)["half"] for p in F.pieces if F.shape(p)["area"] >= least]))
    return F.cache["med"]


def is_body(F, p):
    """the torso (or a head as wide): much wider than the middle-sized piece, and one of the large pieces (BFA #7394 - a big glove on a thin arm is wide too)"""
    if len(F.pieces) < 4 or p.id in backdrops(F) or F.shape(p)["half"] <= BODY_WIDTH * median_half(F):
        return False
    return F.shape(p)["area"] >= BODY_AREA * largest_area(F)


def bodies(F):
    if "bodies" not in F.cache:
        F.cache["bodies"] = [p for p in F.pieces if is_body(F, p)]
    return F.cache["bodies"]


def between(F, a, b):
    """a body piece lies between a and b in depth and under both: near limb and far limb"""
    lo, hi = sorted((a.depth, b.depth))
    for q in bodies(F):
        if q is not a and q is not b and lo + 1e-5 < q.depth < hi - 1e-5 and F.overlap(q, a)[0] and F.overlap(q, b)[0]:
            return True
    return False


def covers(F, a, b):
    """one of the two is an accessory of the other (sleeve on the arm, cuff on the wrist, glove over the hand, shoe over the foot)"""
    big, small = (a, b) if F.shape(a)["length"] >= F.shape(b)["length"] else (b, a)          # the longer one is the segment: a sleeve can be the wider
    if is_body(F, big) or is_body(F, small):
        return False
    n, _pts = F.overlap(big, small)
    if n < COVER * small.mask.sum():
        return False
    B, S = F.shape(big), F.shape(small)
    if B["half"] > 1.75 * max(S["half"], S["length"] / 2):
        return False
    if not any(F.at(small, e["c"], grow=2) for e in B["ends"]):          # an accessory sits on an END of the piece (a hand lying on the middle of a thigh does not)
        return False
    t = (F.cells(small) - B["centre"]) @ B["axis"] - B["t0"]
    outside = max(0.0, -float(t.min())) + max(0.0, float(t.max()) - B["length"])
    if outside > 0.2 * B["length"] or between(F, a, b):
        return False
    # a garment stays within the piece it dresses (a cuff), or sits well inside it (a sleeve, which may run a little past the shoulder); a hand or a foot sits AT the end
    # and sticks out past it: a segment of its own
    mid = float(t.mean())
    return outside <= 0.05 * S["length"] or (min(mid, B["length"] - mid) >= 0.15 * B["length"] and outside <= 0.3 * S["length"])


def groups(F, pieces):
    """pieces joined with their accessories: [[piece]]"""
    up = {p.id: p.id for p in pieces}

    def root(i):
        while up[i] != i:
            i = up[i]
        return i
    for i, a in enumerate(pieces):
        for b in pieces[i + 1:]:
            if F.overlap(a, b)[0] and root(a.id) != root(b.id) and covers(F, a, b):
                up[root(a.id)] = root(b.id)
    out = {}
    for p in pieces:
        out.setdefault(root(p.id), []).append(p)
    return list(out.values())


class Node:
    """a group of pieces as one segment candidate: main = the longest piece (joints are read from it: a sleeve can cover more area than the arm under it), all = the union mask"""
    def __init__(self, F, pieces):
        self.pieces = sorted(pieces, key=lambda p: -F.shape(p)["length"])
        self.main = self.pieces[0]
        self.all = F.union(self.pieces)
        self.depth = max(p.depth for p in self.pieces)
        self.ids = [p.id for p in self.pieces]


# --------------------------------------------------------------------------------------------- joining two nodes end to end
def _at_end(F, S, pts, end):
    """does the overlap (points) reach the end `end` of a shape, and lie mostly in that half"""
    t = (pts - S["centre"]) @ S["axis"] - S["t0"]
    if end == 1:
        t = S["length"] - t
    # (a piece may run a good way past the joint under its neighbour: the reach also counts as a share of the length)
    return float(t.min()) <= max(REACH * S["ends"][end]["r"], 0.15 * S["length"]) and float(t.mean()) <= 0.55 * S["length"]


def join(F, a, end, b):
    """can node b continue node a at a's end `end`? -> (score, b's far end) or None"""
    A, B = F.shape(a.main), F.shape(b.main)
    E = A["ends"][end]
    if between(F, a.main, b.main):
        return None
    n, pts = F.overlap(a.main, b.main)
    if n:
        if not _at_end(F, A, pts, end):
            return None
        mid = pts.mean(axis=0)
        fs = [f for f in (0, 1) if _at_end(F, B, pts, f)]
        if not fs:
            return None
        near = min(fs, key=lambda f: _d(mid, B["ends"][f]["c"]))
    else:
        gap, near = min((_d(E["tip"], B["ends"][f]["tip"]), f) for f in (0, 1))
        if gap > GAP * E["r"] or _d(B["ends"][near]["c"], E["c"]) <= E["r"]:
            return None
        mid = (E["tip"] + B["ends"][near]["tip"]) / 2
    r2 = B["ends"][near]["r"]
    (s_len, s_r), (l_len, l_r) = sorted(((A["length"], E["r"]), (B["length"], r2)))
    tip = n and s_len < 0.75 * l_len and s_r > l_r          # BFA #7394 - a hand or a foot, wider than its limb
    if max(r2, E["r"]) > (END_RATIO_TIP if tip else END_RATIO) * min(r2, E["r"]):
        return None
    far = 1 - near
    if _angle(E["c"] - A["ends"][1 - end]["c"], B["ends"][far]["c"] - mid) > FOLD:
        return None
    return (max(n, 1) / (1.0 + abs(a.main.depth - b.main.depth) / max(E["r"], 1e-6)), far)


def body_at(F, node, end):
    S = F.shape(node.main)
    for q in bodies(F):
        n, pts = F.overlap(node.main, q)
        if n and _at_end(F, S, pts, end):
            return True
    return False


def walk(F, nodes, start):
    """the chain of nodes through `start`, both ways -> [node]"""
    taken = [start]
    arms = []
    for end in (0, 1):
        cur, e, got = start, end, []
        for _ in range(6):
            found = [(j[0], j[1], q) for q in nodes if q not in taken for j in [join(F, cur, e, q)] if j]
            if not found:
                break
            _s, far, q = max(found, key=lambda x: x[0])
            taken.append(q)
            got.append(q)
            cur, e = q, far
        arms.append(got)
    return arms[0][::-1] + [start] + arms[1]


def is_plate(F, a, b, c):
    """BFA #7394 - b is a round piece, much shorter than both its neighbours, that lies on the end of each of them (they nearly meet under it)"""
    S = F.shape(b.main)
    if S["length"] > 1.4 * 2 * S["half"] or S["length"] > 0.6 * min(F.shape(a.main)["length"], F.shape(c.main)["length"]):
        return False
    ends = [min(F.shape(x.main)["ends"], key=lambda e: _d(e["tip"], S["centre"])) for x in (a, c)]
    return all(_d(e["tip"], S["centre"]) <= S["length"] / 2 for e in ends)


def window(F, chain, start, n_seg, leg):
    """a chain longer than the limb (the near arm lying over the thigh, say) is cut to n_seg nodes around the one under the cursor: the lowest such run for a leg,
    the highest for an arm"""
    # BFA #7394 - a round plate over an elbow or a knee is no segment: it does not count for the length of the row (merge_to puts it with a neighbour)
    plates = [nd for k, nd in enumerate(chain) if 0 < k < len(chain) - 1 and is_plate(F, chain[k - 1], nd, chain[k + 1])]
    bare = [nd for nd in chain if nd not in plates]
    if plates and start not in plates:
        run = window(F, bare, start, n_seg, leg)
        lo, hi = chain.index(run[0]), chain.index(run[-1])
        return chain[lo:hi + 1]
    if len(chain) <= n_seg:
        return chain
    i = chain.index(start)
    runs = [chain[k:k + n_seg] for k in range(max(0, i - n_seg + 1), min(i, len(chain) - n_seg) + 1)]

    def height(run):
        return sum(float(F.shape(nd.all)["centre"][1]) for nd in run)
    return (min if leg else max)(runs, key=height)


# --------------------------------------------------------------------------------------------- ordering the chosen pieces
def _order(F, nodes):
    """the row of nodes with the shortest jumps between their ends -> [(node, entry end)] (either way round)"""
    E = [[e["c"] for e in F.shape(n.main)["ends"]] for n in nodes]
    k = len(nodes)
    if k == 1:
        return [(nodes[0], 0)]
    if k > 6:          # a long pick: keep it cheap, in order of height
        nodes = sorted(nodes, key=lambda n: -F.shape(n.main)["centre"][1])
        return [(n, 0 if F.shape(n.main)["ends"][0]["c"][1] >= F.shape(n.main)["ends"][1]["c"][1] else 1) for n in nodes]
    touch = [[0 if F.overlap(a.main, b.main)[0] else 1 for b in nodes] for a in nodes]
    best = None
    for perm in itertools.permutations(range(k)):
        if perm[0] > perm[-1]:
            continue
        # shortest way through the ends for this order (two states per node)
        cost = [0.0, 0.0]
        back = []
        for i in range(1, k):
            a, b = perm[i - 1], perm[i]
            new, pick = [], []
            for entry in (0, 1):
                c, prev = min((cost[pe] + _d(E[a][1 - pe], E[b][entry]) + touch[a][b] * 10.0 * F.cell, pe) for pe in (0, 1))
                new.append(c)
                pick.append(prev)
            cost = new
            back.append(pick)
        for last in (0, 1):
            ends = [last]
            for pick in back[::-1]:
                ends.append(pick[ends[-1]])
            ends = ends[::-1]
            # a limb reaches out: of two rows with near the same jumps the one that ends further from where it starts wins (a hand lying far up the forearm is not between)
            total = cost[last] - REACH_OUT * _d(E[perm[0]][ends[0]], E[perm[-1]][1 - ends[-1]])
            if best is None or total < best[0]:
                best = (total, list(zip(perm, ends)))
    return [(nodes[i], e) for i, e in best[1]]


def _root_score(F, node, end, other_node, other_end, leg):
    """how much the end (node, end) looks like the root compared with the other end of the row"""
    a, b = F.shape(node.main)["ends"][end], F.shape(other_node.main)["ends"][other_end]
    higher = 1.0 if a["c"][1] > b["c"][1] else -1.0
    if leg:
        return higher * 10.0
    at, other = body_at(F, node, end), body_at(F, other_node, other_end)
    near = 0.0
    if not at and not other and bodies(F):          # BFA #7394 - an arm that hangs beside the body without touching it: the root is the end nearer the body, whatever the radii say
        d = [min(_d(e["c"], F.shape(q)["centre"]) for q in bodies(F)) for e in (a, b)]
        near = 2.0 if d[0] < d[1] else -2.0
    return near + 2.0 * (at - other) + (1.0 if a["r"] > 1.1 * b["r"] else (-1.0 if b["r"] > 1.1 * a["r"] else 0.0)) + 0.5 * higher


def orient(F, row, leg, flip):
    a, ea = row[0]
    b, eb = row[-1]
    xa, xb = ea, 1 - eb          # outer end of the first node, outer end of the last
    if _root_score(F, a, xa, b, xb, leg) < 0:
        row = [(n, 1 - e) for n, e in row[::-1]]
    if flip:
        row = [(n, 1 - e) for n, e in row[::-1]]
    return row


def merge_to(F, row, n_seg):
    """more nodes than segments: the two neighbours that lie most on each other become one (fingers into the hand, a loose sleeve into the arm)"""
    row = list(row)
    while len(row) > n_seg:
        share = [F.overlap(row[i][0].all, row[i + 1][0].all)[0] / max(1.0, min(row[i][0].all.mask.sum(), row[i + 1][0].all.mask.sum())) for i in range(len(row) - 1)]
        i = int(np.argmax(share))
        a, b = row[i], row[i + 1]
        m = Node(F, a[0].pieces + b[0].pieces)
        S = F.shape(m.main)
        entry_point = F.shape(a[0].main)["ends"][a[1]]["c"]
        row[i:i + 2] = [(m, 0 if _d(S["ends"][0]["c"], entry_point) <= _d(S["ends"][1]["c"], entry_point) else 1)]
    return row


# --------------------------------------------------------------------------------------------- the centre line of one drawing
def centre_line(F, piece, root_end):
    """walks the mask from one end -> (points (2D), half widths, arc lengths, distance field)"""
    S = F.shape(piece)
    step_ = max(1, int(math.ceil(max(piece.mask.shape) / 400.0)))          # a coarser walk for big masks
    mask = piece.mask[::step_, ::step_]
    cell = F.cell * step_
    m = np.pad(mask, 1)
    E = S["ends"][root_end]
    j, i = np.nonzero(mask)
    P = np.stack([(i * step_ + piece.i0 + 0.5) * F.cell, (j * step_ + piece.j0 + 0.5) * F.cell], axis=1)
    a = S["axis"] * (1.0 if root_end == 0 else -1.0)
    t = (P - E["tip"]) @ a
    start = t <= t.min() + 1.5 * cell
    d = np.full(m.shape, np.inf)
    d[j[start] + 1, i[start] + 1] = 0.0
    shifts = [(dy, dx, math.hypot(dy, dx) * cell) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
    for _ in range(3000):
        new = d.copy()
        for dy, dx, w in shifts:
            np.minimum(new, np.roll(d, (dy, dx), (0, 1)) + w, out=new)
        new[~m] = np.inf
        if np.array_equal(new, d):
            break
        d = new
    dv = d[j + 1, i + 1]
    ok = np.isfinite(dv)
    L = float(dv[ok].max())
    w = max(0.6 * S["half"], 3 * cell)
    nb = max(6, int(L / w))
    bi = np.minimum((dv[ok] / L * nb).astype(int), nb - 1)
    pts, half = [], []
    for k in range(nb):
        sel = bi == k
        if sel.sum() < 3:
            continue
        pts.append(P[ok][sel].mean(axis=0))
        half.append(float(sel.sum()) * cell ** 2 / (L / nb) / 2)
    keep = [(p, h) for p, h in zip(pts, half) if (p - E["c"]) @ a > 0.3 * E["r"] or _d(p, E["c"]) > E["r"]]
    far = S["ends"][1 - root_end]
    keep = [(p, h) for p, h in keep if _d(p, far["tip"]) > 0.6 * far["r"]]
    pts = [E["c"]] + [p for p, _h in keep] + [far["tip"]]
    half = [E["r"]] + [h for _p, h in keep] + [far["r"]]
    arc = [0.0]
    for p, q in zip(pts, pts[1:]):
        arc.append(arc[-1] + _d(p, q))
    return pts, half, arc, (d[1:-1, 1:-1], mask)


def branched(F, piece):
    """True when the drawing forks (a whole figure, a torso with limbs): at equal walking distance from one end it falls into separate parts, in the first three quarters"""
    from . import flat
    _pts, _half, _arc, (d, mask) = centre_line(F, piece, 0 if F.shape(piece)["ends"][0]["tip"][1] >= F.shape(piece)["ends"][1]["tip"][1] else 1)
    L = float(d[mask & np.isfinite(d)].max())
    forks = 0
    for k in range(2, 15):
        band = mask & (d >= L * k / 20.0) & (d < L * (k + 1) / 20.0)
        if not band.any():
            continue
        runs, n = flat.components(band)
        size = [0] * n
        for _j, a, b, c in runs:
            size[c] += b - a
        if sum(1 for s in size if s >= 0.2 * band.sum()) >= 2:
            forks += 1
    return forks >= 3


def _at_arc(pts, arc, s):
    for k in range(len(arc) - 1):
        if arc[k + 1] >= s:
            f = (s - arc[k]) / max(arc[k + 1] - arc[k], 1e-9)
            return pts[k] + (pts[k + 1] - pts[k]) * f
    return pts[-1]


def _bend_in(pts, arc, lo, hi, least):
    """(arc position, degrees) of the sharpest clear bend between lo and hi (shares of the length), else None"""
    L = arc[-1]
    step = 0.14 * L
    best = None
    for k in range(1, len(pts) - 1):
        if not lo * L <= arc[k] <= hi * L:
            continue
        a, b, c = _at_arc(pts, arc, arc[k] - step), pts[k], _at_arc(pts, arc, min(arc[k] + step, L))
        g = _angle(b - a, c - b)
        if g >= least and (best is None or g > best[1]):
            best = (arc[k], g)
    return best


def _narrow_in(pts, half, arc, lo, hi):
    """arc position of a narrow place with wider parts on both sides between lo and hi, else None"""
    L = arc[-1]
    win = [k for k in range(1, len(pts) - 1) if lo * L <= arc[k] <= hi * L]
    if not win:
        return None
    k = min(win, key=lambda k: half[k])
    after = max(half[k + 1:])
    before = max(half[max(0, k - 3):k])
    return arc[k] if after > 1.12 * half[k] and before > 1.03 * half[k] else None


def split_joints(F, node, entry, want):
    """the joints inside one drawing that covers several segments. want: list of kinds from 'bend' (elbow, knee) and 'end' (wrist, ankle). -> [(u, v) or None]"""
    pts, half, arc, _f = centre_line(F, node.all, entry)
    L = arc[-1]
    out = []
    end_at = None
    if "end" in want:
        lo, hi = (0.6, 0.9) if len(want) == 2 else (0.4, 0.9)
        end_at = _narrow_in(pts, half, arc, lo, hi)
        if end_at is None:
            b = _bend_in(pts, arc, 0.65 if len(want) == 2 else 0.45, 0.92, 35.0)
            end_at = b[0] if b else None
    for kind in want:
        if kind == "end":
            out.append(_at_arc(pts, arc, end_at) if end_at is not None else None)
        else:
            upto = (end_at / L if end_at is not None else 0.85) if len(want) == 2 else 1.0
            b = _bend_in(pts, arc, 0.3 * upto, 0.75 * upto, BEND)
            out.append(_at_arc(pts, arc, b[0]) if b else None)
    return out


def on_centre_line(F, node, entry, q):
    """the point of a drawing's centre line next to a click (the middle of the thickness), else the click itself"""
    pts, half, arc, _f = centre_line(F, node.all, entry)
    best = None
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        d = b - a
        t = max(0.0, min(1.0, float((q - a) @ d) / max(float(d @ d), 1e-12)))
        p = a + d * t
        if best is None or _d(p, q) < best[0]:
            best = (_d(p, q), p, max(half[k], half[k + 1]))
    return best[1] if best and best[0] <= 1.5 * best[2] else q


# --------------------------------------------------------------------------------------------- the joints of the model
def _between_joint(F, a, b, ea_exit, eb_entry):
    """the joint of two neighbouring segments: the middle of their overlap, kept between the two round ends of each piece along its axis"""
    for x, y in ((a.main, b.main), (a.all, b.all)):
        n, pts = F.overlap(x, y)
        if n:
            c = pts.mean(axis=0)
            for p in (x, y):
                S = F.shape(p)
                t = float((c - S["centre"]) @ S["axis"]) - S["t0"]
                along = (pts - S["centre"]) @ S["axis"]
                if float(along.max() - along.min()) <= S["ends"][0 if t < S["length"] / 2 else 1]["r"]:
                    continue          # pieces that barely overlap: the middle of the overlap is the joint, a round end's centre would lie well inside the piece
                lo, hi = min(S["ends"][0]["r"], S["length"] / 2), max(S["length"] - S["ends"][1]["r"], S["length"] / 2)
                c = c + S["axis"] * (min(max(t, lo), hi) - t)
            return c
    A, B = F.shape(a.main)["ends"][ea_exit], F.shape(b.main)["ends"][eb_entry]
    return (A["tip"] + B["tip"]) / 2


def question(model, k):
    n = len(model["names"]) - 1
    if k == n - 1:
        return "click where the foot starts" if model["leg"] else "click where the hand starts"
    if model["leg"] and k == 1:
        return "click where the knee is"
    return "click where it bends"


def recompute(model):
    """segments and joints from the chosen pieces, the artist's segment moves and clicks"""
    F = model["F"]
    n_seg = len(model["names"]) - 1
    chosen = [F.by_id[i] for i in model["chosen"] if i in F.by_id]
    model["slots"] = [[] for _ in range(n_seg)]
    model["joints"], model["ask"] = [], []
    if not chosen:
        return model
    row = orient(F, _order(F, [Node(F, g) for g in groups(F, chosen)]), model["leg"], model["flip"])
    row = merge_to(F, row, n_seg)
    if model["override"]:          # the artist put pieces into segments: that wins, the others keep theirs
        slot = {p: k for k, (node, _e) in enumerate(row) for p in node.ids}
        if len(row) < n_seg:
            slot = {p: min(n_seg - 1, k) for p, k in slot.items()}
        slot.update({p: s for p, s in model["override"].items() if p in slot})
        new = []
        for s in range(n_seg):
            ids = [p for p, k in slot.items() if k == s]
            if ids:
                node = Node(F, [F.by_id[i] for i in ids])
                S = F.shape(node.main)
                ref = new[-1] if new else None
                anchor = F.shape(ref[0].main)["ends"][1 - ref[1]]["c"] if ref else F.shape(row[0][0].main)["ends"][row[0][1]]["c"]
                new.append((node, 0 if _d(S["ends"][0]["c"], anchor) <= _d(S["ends"][1]["c"], anchor) else 1))
        row = new
    m = len(row)
    # how many segments each node covers
    spans = [1] * m
    lengths = [F.shape(nd.all)["length"] for nd, _e in row]
    for _ in range(n_seg - m):
        if m == 2 and n_seg == 3:
            i = 0 if lengths[0] >= 1.3 * lengths[1] else 1
        else:
            i = max(range(m), key=lambda k: lengths[k] / spans[k])
        spans[i] += 1
    s = 0
    for k, (node, _e) in enumerate(row):
        for _ in range(spans[k]):
            model["slots"][s] = node.ids
            s += 1
    # joints
    first, e0 = row[0]
    J = [F.shape(first.main)["ends"][e0]["c"]]
    s = 0
    unknown = {}
    for k, (node, e) in enumerate(row):
        if spans[k] > 1:
            kinds = []
            for i in range(1, spans[k]):
                kinds.append("end" if s + i == n_seg - 1 else "bend")
            found = split_joints(F, node, e, kinds) if (n_seg == 3 and len(kinds) <= 2) else [None] * len(kinds)
            for i, q in enumerate(found):
                jk = s + i + 1
                if jk in model["clicked"]:
                    q = on_centre_line(F, node, e, np.array(model["clicked"][jk]))
                if q is None:
                    unknown[jk] = (node, e, (i + 1.0) / spans[k])
                J.append(q)
        s += spans[k]
        if k + 1 < m:
            nxt, e2 = row[k + 1]
            J.append(_between_joint(F, node, nxt, 1 - e, e2))
    # the tip: the outermost point of the last segment, hand, glove or shoe included
    last, e = row[-1]
    S = F.shape(last.all)
    # the end of the last node that lies further from where the row enters it: the joint with the piece before when there is one (two pieces that overlap a lot have it
    # well inside the last piece), the node's own entry end when the last joint was split out of this node
    ref = J[-1] if len(row) > 1 and spans[-1] == 1 else F.shape(last.main)["ends"][e]["c"]
    end = max((0, 1), key=lambda i: _d(S["ends"][i]["c"], ref))
    J.append(S["ends"][end]["tip"])
    model["ask"] = sorted(unknown)
    for jk, (node, e, share) in unknown.items():          # a place to show the handle until the artist says: not a proposal, Build waits
        pts, _h, arc, _f = centre_line(F, node.all, e)
        J[jk] = _at_arc(pts, arc, share * arc[-1])
    model["straight"] = False
    if len(J) == 4 and not model["ask"]:
        a, b, c = J[0], J[1], J[2]
        if _angle(b - a, c - b) < BEND_STRAIGHT:          # straight: nudged in the plane, away from the body, so the IK knows its side
            ax = (c - a) / max(np.linalg.norm(c - a), 1e-12)
            perp = np.array((-ax[1], ax[0]))
            mid = np.mean([F.shape(q)["centre"][0] for q in bodies(F)]) if bodies(F) else a[0]
            side = perp[0] * (a[0] - mid)
            if side < 0:
                perp = -perp
            length = _d(a, b) + _d(b, c)
            J[1] = a + ax * float((b - a) @ ax) + perp * BEND_NUDGE * length
            model["straight"] = True
    model["joints"] = J
    return model


# --------------------------------------------------------------------------------------------- the finder
def touches(F, a, b):
    """overlap, or two ends a small gap apart"""
    if F.overlap(a, b)[0]:
        return True
    A, B = F.shape(a), F.shape(b)
    return any(_d(x["tip"], y["tip"]) <= GAP * min(x["r"], y["r"]) for x in A["ends"] for y in B["ends"])


def span(F, p):
    """(width, height) of a piece in the character's plane"""
    Q = F.cells(p)
    return float(np.ptp(Q[:, 0])), float(np.ptp(Q[:, 1]))


def torsos(F, ids):
    """the torsos among the pieces `ids`, one group per character: [[piece]]. Fewer than two groups means one character."""
    body = sorted((q for q in bodies(F) if q.id in ids), key=lambda q: -F.shape(q)["area"])
    if len(body) < 2:
        return []
    groups = [[body[0]]]
    for q in body[1:]:
        A = F.shape(q)
        if A["area"] < TWIN_AREA * F.shape(body[0])["area"]:
            continue
        twin = True
        for g in groups:
            B = F.shape(g[0])
            (wa, ha), (wb, hb) = span(F, q), span(F, g[0])
            level = abs(float(A["centre"][1] - B["centre"][1])) < TWIN_LEVEL * max(ha, hb)
            aside = abs(float(A["centre"][0] - B["centre"][0])) > 0.375 * (wa + wb)
            apart = F.overlap(q, g[0])[0] < TWIN_SHARED * min(q.mask.sum(), g[0].mask.sum())
            if not (level and aside and apart):
                g.append(q)
                twin = False
                break
        if twin:
            groups.append([q])
    if len(groups) < 2:
        return []
    # a second character has limbs of its own: a wing or a cape stands beside a torso too
    others = {q.id for g in groups for q in g}
    for g in groups:
        own = 0
        for p in F.pieces:
            if p.id in ids and p.id not in others and any(touches(F, p, q) for q in g) and not any(touches(F, p, q) for h in groups if h is not g for q in h):
                own += 1
        if own < 2:
            return []
    return groups


def hanging(F, piece):
    """the ids of the pieces that hang together with this one, by overlap or a small gap"""
    seen, todo = {piece.id}, [piece]
    while todo:
        a = todo.pop()
        for b in F.pieces:
            if b.id in seen or b.id in backdrops(F):          # BFA #7394 - two characters in front of one picture are two characters
                continue
            if touches(F, a, b):
                seen.add(b.id)
                todo.append(b)
    return [p.id for p in F.pieces if p.id in seen]


def component(F, piece):
    """the ids of the pieces of the character this one belongs to: what hangs together with it, split between the torsos when two characters touch"""
    ids = set(hanging(F, piece))
    groups = torsos(F, ids)
    if groups:
        owner = {q.id: k for k, g in enumerate(groups) for q in g}
        front = [q for g in groups for q in g]
        while front:          # outwards from the torsos, one layer at a time; a piece two characters reach at once goes to the one it lies more on
            reached = {}
            for a in front:
                for b in F.pieces:
                    if b.id in ids and b.id not in owner and touches(F, a, b):
                        n = F.overlap(a, b)[0]
                        if b.id not in reached or n > reached[b.id][0]:
                            reached[b.id] = (n, owner[a.id])
            owner.update({i: k for i, (_n, k) in reached.items()})
            front = [F.by_id[i] for i in reached]
        mine = owner.get(piece.id)
        ids = {i for i in ids if owner.get(i, mine) == mine}
    return [p.id for p in F.pieces if p.id in ids]


def torso_of(F, ids):
    """the torso among the pieces `ids`: the largest body piece, else a piece far larger than every other one; None without either"""
    body = [q for q in bodies(F) if q.id in ids]
    if body:
        return max(body, key=lambda q: F.shape(q)["area"])
    big = sorted((F.by_id[i] for i in ids), key=lambda q: -F.shape(q)["area"])
    return big[0] if len(big) > 1 and F.shape(big[0])["area"] >= 1.8 * F.shape(big[1])["area"] else None


def facing(F, torso):
    """a body on all fours (the torso lies across): +1 when the head end is towards +u, -1 towards -u. 0 for an upright body."""
    if torso is None:
        return 0
    wide, high = span(F, torso)
    if wide < HORIZONTAL * high:
        return 0
    cu, cv = F.shape(torso)["centre"]
    top = float(F.cells(torso)[:, 1].max())
    # BFA #7394 - a broad upright body (monster, robot) has its head over the middle: read as four-legged it lost the head, and its legs were named Front and Hind and left the hip sockets
    if any(q is not torso and q.id not in backdrops(F) and F.shape(q)["centre"][1] > top and abs(F.shape(q)["centre"][0] - cu) < 0.25 * wide and touches(F, torso, q) for q in F.pieces):
        return 0
    heads = [q for q in F.pieces if q is not torso and q.id not in backdrops(F) and F.shape(q)["centre"][1] > cv and abs(F.shape(q)["centre"][0] - cu) > 0.3 * wide and F.overlap(torso, q)[0]]
    if not heads:
        return 1
    return 1 if F.shape(max(heads, key=lambda q: F.shape(q)["area"]))["centre"][0] > cu else -1


def head_of(F, torso, ids, front, taken):
    """the pieces that sit on the head (neck, head, face, hair, hat, ears): what reaches past the torso's neck end, and what lies on that"""
    axis = np.array((float(front), 0.0) if front else (0.0, 1.0))
    T = F.cells(torso)
    lo, hi = float((T @ axis).min()), float((T @ axis).max())
    cu, cv = F.shape(torso)["centre"]
    wide, _high = span(F, torso)

    def along(q):
        return float(F.shape(q)["centre"] @ axis)
    free = [F.by_id[i] for i in ids if i != torso.id and i not in taken and i not in backdrops(F)]
    head = []
    for q in free:
        c = F.shape(q)["centre"]
        if along(q) > hi - 0.1 * (hi - lo) and touches(F, torso, q) and (c[1] > cv if front else abs(c[0] - cu) < 0.3 * wide):
            head.append(q)
    grown = True
    while grown:
        grown = False
        for q in free:
            if q in head:
                continue
            for h in head:
                n = F.overlap(q, h)[0]
                if (n >= 0.3 * min(q.mask.sum(), h.mask.sum())) or (along(q) > hi and touches(F, q, h)):
                    head.append(q)
                    grown = True
                    break
    return [q.id for q in F.pieces if q in head]


def side_of(model):
    """BFA #7394 - L or R of the character: its left is +X (or the viewer's right where the plane has no X). None without a body, or when the root is on its middle."""
    F = model["F"]
    torso = torso_of(F, model["comp"])
    front = facing(F, torso)
    if front and model["leg"] and model["joints"]:
        # BFA #7394 - on all fours the four legs are told apart: front or hind by their place along the body, left or right by their depth (near or far)
        end = "Front" if float(model["joints"][0][0] - F.shape(torso)["centre"][0]) * front > 0 else "Hind"
        ahead = F.u * front
        left_is_near = float(np.cross((0.0, 0.0, 1.0), ahead) @ F.n) > 0
        near = max(F.by_id[i].depth for i in model["chosen"]) > torso.depth
        return end + (".L" if near == left_is_near else ".R")
    body = [q for q in bodies(F) if q.id in model["comp"]]
    if not body or not model["joints"]:
        return None
    q = max(body, key=lambda q: F.shape(q)["area"])
    off = float(model["joints"][0][0] - F.shape(q)["centre"][0]) * (-1.0 if F.u[0] < -0.1 else 1.0)
    return None if abs(off) < 0.15 * F.shape(q)["half"] else "L" if off > 0 else "R"


def choose_under_cursor(F, hits, leg):
    """the piece the artist means among those under the cursor, front first. A leg drop where a hand lies over the thigh means the thigh: a short piece in front of a
    much longer one gives way."""
    piece = hits[0][1]
    if leg and not is_body(F, piece):
        for _t, q, _x in hits[1:]:
            if not is_body(F, q) and q.id not in backdrops(F) and F.shape(q)["length"] > 1.6 * F.shape(piece)["length"]:
                return q
    return piece


def find(F, hits, variant, names, leg, flip=False, excluded=(), allowed=None):
    """-> dict(ok=True, model) or dict(ok=False, reason, piece). hits: Flat.pick_all of the drop ray (not empty)."""
    piece = choose_under_cursor(F, hits, leg)

    def no(reason):
        return dict(ok=False, reason=reason, piece=piece)
    if piece.id in backdrops(F):          # BFA #7394
        return dict(ok=False, reason="this is the background: drop on a piece of the character", piece=None)
    if piece.id in excluded:
        return no("this piece already follows an armature asset: drop on another piece")
    if is_body(F, piece):
        return no("this is the body: drop on %s piece" % ("a leg" if leg else "an arm"))
    cand = [p for p in F.pieces if p.id not in excluded and p.id not in backdrops(F) and not is_body(F, p) and (allowed is None or p.obj in allowed)]
    if piece not in cand:
        cand.append(piece)
    comp = component(F, piece)
    nodes = [Node(F, g) for g in groups(F, [p for p in cand if p.id in comp])]
    start = next(nd for nd in nodes if piece.id in nd.ids)
    chain = window(F, walk(F, nodes, start), start, len(names) - 1, leg)
    S = F.shape(start.all)
    if len(chain) == 1:
        if branched(F, start.all):
            return no("one picture holds more than one limb here: cut the %s into pieces of its own" % ("leg" if leg else "arm"))
        if S["length"] < 1.5 * 2 * S["half"]:
            return no("only a short piece here, with nothing joined to it: drop on the %s" % ("thigh or shin" if leg else "upper arm or forearm"))
    model = dict(F=F, variant=variant, names=list(names), leg=leg, chosen=[i for nd in chain for i in nd.ids], override={}, clicked={}, flip=bool(flip),
                 comp=comp, picked=piece.id, excluded=set(excluded))
    recompute(model)
    return dict(ok=True, model=model)


# --------------------------------------------------------------------------------------------- the artist's corrections
def toggle(model, pid):
    """a piece in or out of the limb"""
    if pid in model["chosen"]:
        model["chosen"] = [i for i in model["chosen"] if i != pid]
        model["override"].pop(pid, None)
    else:
        model["chosen"] = model["chosen"] + [pid]
    model["clicked"] = {}
    recompute(model)


def shift(model, pid):
    """a piece one segment further (after the last comes the first)"""
    n_seg = len(model["names"]) - 1
    if pid not in model["chosen"]:
        model["chosen"] = model["chosen"] + [pid]
        recompute(model)
    cur = next((k for k, ids in enumerate(model["slots"]) if pid in ids), 0)
    # the others stay where they are now
    for k, ids in enumerate(model["slots"]):
        for i in ids:
            if sum(i in s for s in model["slots"]) == 1:
                model["override"].setdefault(i, k)
    model["override"][pid] = (cur + 1) % n_seg
    model["clicked"] = {}
    recompute(model)


def click_joint(model, k, q):
    """the artist says where joint k is (inside a drawing that does not show it)"""
    model["clicked"][k] = (float(q[0]), float(q[1]))
    recompute(model)


def copy_of(model):
    return dict(chosen=list(model["chosen"]), override=dict(model["override"]), clicked=dict(model["clicked"]), flip=model["flip"])


def set_from(model, state):
    model.update(chosen=list(state["chosen"]), override=dict(state["override"]), clicked=dict(state["clicked"]), flip=state["flip"])
    recompute(model)


# --------------------------------------------------------------------------------------------- the torso (Spine)
def spine(F, hits):
    """a flat torso: hips to neck along its height, sockets where the limbs' pieces join it -> dict(ok, joints2d, sockets, piece) or dict(ok=False, reason, piece)"""
    hits = [h for h in hits if h[1].id not in backdrops(F)]          # BFA #7394 - the largest thing under the cursor was the background
    if not hits:
        return dict(ok=False, reason="this is the background: drop on the torso", piece=None)
    piece = max((h[1] for h in hits), key=lambda p: F.shape(p)["area"])
    S = F.shape(piece)
    if S["half"] < 1.5 * median_half(F) and len(F.pieces) > 1:
        return dict(ok=False, reason="drop the spine on the torso piece", piece=piece)
    if len(F.pieces) == 1:
        return dict(ok=False, reason="one picture of a whole figure: the torso has to be a piece of its own", piece=piece)
    front = facing(F, piece)
    if front:
        return lying_spine(F, piece, front)
    P = F.cells(piece)
    lo, hi = float(P[:, 1].min()), float(P[:, 1].max())
    H = hi - lo

    def row(v):
        sel = np.abs(P[:, 1] - v) <= max(F.cell, 0.03 * H)
        return (float(P[sel, 0].min()), float(P[sel, 0].max())) if sel.any() else (S["centre"][0], S["centre"][0])
    bottom, top = lo + 0.12 * H, hi - 0.08 * H
    cx = lambda v: sum(row(v)) / 2
    pts = [np.array((cx(bottom + (top - bottom) * f), bottom + (top - bottom) * f)) for f in (0.0, 0.22, 0.47, 0.75, 1.0)]
    w0, w1 = row(hi - 0.2 * H), row(lo + 0.15 * H)
    sock = dict(shoulder_L=np.array((w0[1] - 0.12 * (w0[1] - w0[0]), hi - 0.18 * H)), shoulder_R=np.array((w0[0] + 0.12 * (w0[1] - w0[0]), hi - 0.18 * H)),
                hip_L=np.array((w1[1] - 0.2 * (w1[1] - w1[0]), lo + 0.08 * H)), hip_R=np.array((w1[0] + 0.2 * (w1[1] - w1[0]), lo + 0.08 * H)), neck=np.array((cx(top), top)))
    # better places: the root ends of the pieces that join the torso
    found = {}
    for q in F.pieces:
        if q is piece or is_body(F, q) or not F.overlap(piece, q)[0]:
            continue
        Q = F.shape(q)
        if Q["length"] < 2.2 * Q["half"]:
            continue
        e = min(Q["ends"], key=lambda e: _d(e["c"], S["centre"]) if F.at(piece, e["c"]) else 1e9)
        if not F.at(piece, e["c"]):
            continue
        key = "shoulder" if e["c"][1] > (lo + hi) / 2 else "hip"
        key += "_L" if e["c"][0] >= S["centre"][0] else "_R"
        if key not in found or Q["area"] > found[key][0]:
            found[key] = (Q["area"], e["c"])
    for key, (_a, c) in found.items():
        sock[key] = c
    return dict(ok=True, joints=pts, sockets=sock, piece=piece, half=S["half"])


def lying_spine(F, piece, front):
    """the torso of a body on all fours: hips to neck along its length, a socket pair at the front and one at the hind end"""
    P = F.cells(piece)
    S = F.shape(piece)
    t = P[:, 0] * front          # towards the head
    lo, hi = float(t.min()), float(t.max())
    L = hi - lo

    def column(v):
        sel = np.abs(t - v) <= max(F.cell, 0.03 * L)
        return (float(P[sel, 1].min()), float(P[sel, 1].max())) if sel.any() else (S["centre"][1], S["centre"][1])

    def at(v, share):
        a, b = column(v)
        return np.array((v * front, a + (b - a) * share))
    start, end = lo + 0.1 * L, hi - 0.08 * L
    pts = [at(start + (end - start) * f, 0.5) for f in (0.0, 0.22, 0.47, 0.75, 1.0)]
    sock = dict(neck=at(end, 0.5))
    for key, v in (("shoulder", hi - 0.15 * L), ("hip", lo + 0.15 * L)):
        sock[key + "_L"] = sock[key + "_R"] = at(v, 0.3)
    return dict(ok=True, joints=pts, sockets=sock, piece=piece, half=S["half"], front=front)
