# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Reading flat cutout characters (#7201): from pieces to a limb. A limb is a row of SEGMENTS (upper, lower, end; more
for longer chains); a segment is a set of pieces. The model below is what find() makes and what the corrections change
(a piece in or out, a piece moved to the next segment, a click where an unclear joint is).

A model is a dict:
  F          the Flat reading (flat.py)          variant, names (joint names), leg
  chosen     ids of the limb's pieces            override  {id: segment} set by the artist
  clicked    {joint index: (u, v)}               flip      root end turned round
  slots      [[ids], ...] one list per segment, root first (from recompute); a piece that covers two segments is in both
  joints     [(u, v)] one per joint name         ask       [joints the drawing does not show: the artist is asked]

Invariants:
  * a joint inside a piece is never a silent guess: it comes from the piece's own bend or narrowing, or from a click (or
    a dragged handle);
  * two pieces with a body piece between them in depth are never joined (near and far limb);
  * a chain never folds back on itself (more than FOLD degrees at a joint), so a hand lying on a thigh does not start a
    leg;
  * the end segment holds the hand or foot;
  * a "character" is what hangs from one torso: two torsos side by side are two characters, even if their pieces touch;
  * head, face, hair, beard and scarf pieces are no part of an arm or a leg unless the drop is on one of them;
  * round joint pieces, separate fingers and a garment's skin ride with the piece they sit on: they are no segment of
    their own;
  * strips, rings and outlines are no segment at all;
  * "higher", "lower" and "side" are the body's own: find() and spine() lay the pieces of a leaning or lying character
    on a grid turned with it (body_up), and the model's F and (u, v) are those of that grid.
"""
import itertools
import math
import numpy as np
from bpy.app.translations import pgettext_n as n_, pgettext_rpt as rpt_

BODY_WIDTH = 1.7           # a piece this many times wider than the middle-sized piece is the body
BODY_AREA = 0.15           # ... and at least this share of the largest piece's area
BODY_LONG = 3.0            # a piece this many times longer than wide ...
# ... and thinner than this share of the widest piece is a limb, however many small details the character has
BODY_THIN = 0.5
BALL_ROUND = 1.4           # a round piece: no longer than this x its width
# ... drawn over a joint when its centre is within this x its half width of a long piece's end
BALL_OFF = 0.6
FINGER_HALF = 0.4          # a finger: this much thinner than the hand it sits on, shorter than it, and far smaller
FINGER_AREA = 0.35
# a piece this many long pieces join, itself the longest of them, is the torso however thin it is drawn
HUB = 4
# skin under a garment: two pieces of about one length lying this much on each other, end by end, are one segment
LAYER_SHARE = 0.4
CAP_LONG = 0.85            # a shoulder cap: shorter than the piece it sits on by this factor, on the body as well
STRIP = 3.0                # a piece whose end is this many times wider than the piece on average is not a segment
# on all fours, what rides this far back from the head end (and above the middle) belongs to the head: muzzle, ears,
# mane
LYING_HEAD = 0.3
HEAD_GAP = 0.15            # a head drawn floating: the gap above the torso, as a share of the torso's height
TWIN_AREA = 0.4            # a second torso is at least this share of the first one's area ...
TWIN_SHARED = 0.12         # ... overlaps it by less than this share (chest and hips of one body lie on each other) ...
# ... and stands level with it: centres apart in height by less than this share of the taller one
TWIN_LEVEL = 0.35
HORIZONTAL = 1.45          # a torso this many times longer across than up is a body on all fours
# pieces under this share of the largest one's area (eyes, fingers, buttons) do not count for the middle size
SMALL = 0.015
# an overlap is at a piece's end when it reaches within this x the end radius of the outermost point
REACH = 1.2
END_RATIO = 2.0            # the two ends of a joint have about the same radius (a glove is wider than the wrist)
# ... a short piece drawn over the end of a longer, thinner one may be wider still (a big shoe on a thin leg)
END_RATIO_TIP = 3.5
GAP = 1.0                  # pieces drawn a little short of each other still join: a gap up to this x the end radius
FOLD = 140.0               # degrees: the most a chain may turn at a joint
# an accessory (sleeve, cuff, glove, shoe) lies with this share of its area on the piece it covers
COVER = 0.6
BEND = 25.0                # degrees: a clear bend of a one-piece drawing
# degrees: below this the limb counts as straight and the joint is nudged in the plane so the IK has a side
BEND_STRAIGHT = 10.0
REACH_OUT = 0.5
HAND_SHORT = 0.7           # a hand: an end piece shorter than this share of the piece at the other end of the arm
BEND_NUDGE = 0.02          # ... by this share of the limb length
# degrees: a foot read out of a drawing that goes on the way the shin goes shows no ankle: asked
TOE_ASK = 30.0
HIDDEN = 0.5               # a limb with less than this share of its pieces in sight: its covered joints are asked
# a further piece of the trunk (hips, belly, belt): at least this share of the torso's width ...
TRUNK_WIDE = 0.45
TRUNK_ASIDE = 0.25         # ... its centre within this share of the width from the torso's middle ...
# ... and reaching no more than this share of the torso's height below it (a pelvis under a chest piece reaches 0.6;
# trousers with legs further)
TRUNK_LOW = 0.75
TRUNK_THIN = 0.35          # hips, belly and belt are thick pieces next to a hand hanging over them
# a limb root this close to the torso's middle (share of its half width) does not say left or right by itself
SIDE_DEAD = 0.1
# degrees: a body that leans less than this is read on the upright grid (a torso drawn a little askew is not a lean)
LEAN = 3.0
# a torso no longer than this x its width has no long axis to go by
TORSO_AXIS = 1.15
# the limbs past one end of a torso are its legs only when they are at least this share of all limbs (a tail is not)
LEG_SHARE = 0.25
# a leg of a body on all fours leaves the torso at least this much across its long axis (the sine of 30 degrees), from
# the last thirds of it
LEG_ACROSS = 0.5
LEG_AT_END = 0.17
# a body with its up this far below the horizon (the sine) stands on its head
ON_HEAD = -0.2


def _d(a, b):
    return float(np.linalg.norm(a - b))


def _angle(a, b):
    n = float(np.linalg.norm(a) * np.linalg.norm(b))
    return 0.0 if n < 1e-12 else math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / n))))


# --------------------------------------------------------------------------------------------- body, accessories
def backdrops(F):
    """ids of the pieces that fill most of the picture (a background behind the character): never the body, never a link
    between pieces"""
    if "back" not in F.cache:
        box = F.union(F.pieces).mask.size * F.cell ** 2 if len(F.pieces) > 1 else 0.0
        F.cache["back"] = {p.id for p in F.pieces if F.shape(p)["area"] > 0.5 * box} if len(F.pieces) >= 4 else set()
    return F.cache["back"]


def largest_area(F):
    if "big" not in F.cache:
        F.cache["big"] = max((F.shape(p)["area"] for p in F.pieces if p.id not in backdrops(F)), default=0.0)
    return F.cache["big"]


def widest_half(F):
    if "wide" not in F.cache:
        F.cache["wide"] = max((F.shape(p)["half"] for p in F.pieces if p.id not in backdrops(F)), default=0.0)
    return F.cache["wide"]


def median_half(F):
    if "med" not in F.cache:
        # without the small details: a face with eyes and brows would make the middle-sized piece so small that a thigh
        # counts as the body
        least = SMALL * largest_area(F)
        F.cache["med"] = float(np.median([F.shape(p)["half"] for p in F.pieces if F.shape(p)["area"] >= least]))
    return F.cache["med"]


def is_body(F, p):
    """a wide body piece, or the hub the limbs hang from"""
    if _wide_body(F, p):
        return True
    return any(q is p for q in bodies(F))


def _wide_body(F, p):
    """the torso (or a head as wide): much wider than the middle-sized piece, and one of the large pieces (a big glove
    on a thin arm is wide too)"""
    if len(F.pieces) < 4 or p.id in backdrops(F) or F.shape(p)["half"] <= BODY_WIDTH * median_half(F):
        return False
    S = F.shape(p)
    if S["area"] < BODY_AREA * largest_area(F):
        return False
    if S["length"] > BODY_LONG * 2 * S["half"] and S["half"] < BODY_THIN * widest_half(F):
        return False          # a long thin piece is a thigh, not the body, however many small details the character has
    return True


def bodies(F):
    if "bodies" not in F.cache:
        wide = [p for p in F.pieces if _wide_body(F, p)]
        # a torso drawn as thin as the limbs (a stick figure) must not go into an arm: what the limbs hang from is the
        # body
        F.cache["bodies"] = wide + [p for p in F.pieces if p not in wide and is_hub(F, p)]
    return F.cache["bodies"]


def is_hub(F, p):
    if len(F.pieces) < 5 or p.id in backdrops(F):
        return False
    mine = F.shape(p)["length"]
    S = F.shape(p)
    at = []          # where along the piece each long neighbour lies on it, 0 to 1
    head = False
    for q in F.pieces:
        if q is p or q.id in backdrops(F) or F.shape(q)["length"] < 0.3 * mine:
            continue
        n, pts = F.overlap(p, q)
        if n:
            if F.shape(q)["length"] >= mine:
                return False
            at.append((float(((pts - S["centre"]) @ S["axis"]).mean()) - S["t0"]) / max(mine, 1e-9))
            head = head or (_wide_body(F, q) and F.shape(q)["length"] <
                            1.6 * 2 * F.shape(q)["half"] and not 0.2 <= at[-1] <= 0.8)
    # two at each end: a torso has arms at one and legs at the other, a long thigh has them at its top only
    low, high = sum(a < 0.35 for a in at), sum(a > 0.65 for a in at)
    # ... or a head on one end of it
    return len(at) >= HUB and (low >= 2 and high >= 2 or head and low >= 1 and high >= 1)


def between(F, a, b):
    """a body piece lies between a and b in depth and under both: near limb and far limb"""
    lo, hi = sorted((a.depth, b.depth))
    # on all fours the torso lies between the far foot and the near one in depth only, not under them
    for q in bodies(F):
        if q is not a and q is not b and lo + 1e-5 < q.depth < hi - 1e-5 and lying(F, q):
            return True
    for q in bodies(F):
        if q is not a and q is not b and lo + 1e-5 < q.depth < hi - 1e-5 and F.overlap(q, a)[0] and F.overlap(q, b)[0]:
            return True
    return False


def lying(F, torso):
    """a large torso that lies across, with a head end (cached: asked for every pair)"""
    kept = F.cache.setdefault("lying", {})
    if torso.id not in kept:
        kept[torso.id] = F.shape(torso)["area"] >= 0.6 * largest_area(F) and bool(facing(F, torso))
    return kept[torso.id]


def covers(F, a, b):
    """one of the two is an accessory of the other (sleeve on the arm, cuff on the wrist, glove over the hand, shoe over
    the foot)"""
    big, small = (a, b) if F.shape(a)["length"] >= F.shape(b)["length"] else (
        b, a)          # the longer one is the segment: a sleeve can be the wider
    if is_body(F, big) or is_body(F, small):
        return False
    n, _pts = F.overlap(big, small)
    if n < COVER * small.mask.sum():
        return False
    B, S = F.shape(big), F.shape(small)
    if B["half"] > 1.75 * max(S["half"], S["length"] / 2):
        return False
    # an accessory sits on an END of the piece (a hand lying on the middle of a thigh does not)
    if not any(F.at(small, e["c"], grow=2) for e in B["ends"]):
        return False
    t = (F.cells(small) - B["centre"]) @ B["axis"] - B["t0"]
    outside = max(0.0, -float(t.min())) + max(0.0, float(t.max()) - B["length"])
    if outside > 0.2 * B["length"] or between(F, a, b):
        return False
    # a garment stays within the piece it dresses (a cuff), or sits well inside it (a sleeve, which may run a little
    # past the shoulder); a hand or a foot sits AT the end and sticks out past it: a segment of its own
    mid = float(t.mean())
    return outside <= 0.05 * S["length"] or (min(mid, B["length"] - mid) >=
                                             0.15 * B["length"] and outside <= 0.3 * S["length"])


def ball_of(F, a, pieces):
    """a round piece drawn over a joint (elbow, knee, shoulder ball): the long piece it goes with, else None. It has to
    sit on the ends of two pieces, or on one end and on the body; a round hand or foot sits beyond the end."""
    A = F.shape(a)
    if is_body(F, a) or A["length"] > BALL_ROUND * 2 * A["half"]:
        return None
    ends = []
    for b in pieces:
        if b is a or is_body(F, b):
            continue
        B = F.shape(b)
        if A["length"] > 0.6 * B["length"]:
            continue
        n = F.overlap(a, b)[0]
        if n and any(_d(e["c"], A["centre"]) <= BALL_OFF * A["half"] and A["half"] <= 2.0 * e["r"] for e in B["ends"]):
            ends.append((n, b.id, b))
    if not ends or (len(ends) < 2 and not any(F.overlap(a, q)[0] for q in bodies(F))):
        return None
    return max(ends, key=lambda x: x[:2])[2]


def finger_of(F, a, pieces):
    """a small thin piece on a hand or a paw (a finger, a thumb, a claw): the piece it sits on, else None"""
    A = F.shape(a)
    if is_body(F, a) or any(F.overlap(a, q)[0] for q in bodies(F)):
        return None
    on = []
    for b in pieces:
        if b is a or is_body(F, b):
            continue
        B = F.shape(b)
        if A["half"] <= FINGER_HALF * B["half"] and A["area"] <= FINGER_AREA * \
                B["area"] and A["length"] <= 0.85 * B["length"]:
            n = F.overlap(a, b)[0]
            if n:
                on.append((n, b.id, b))
    return max(on, key=lambda x: x[:2])[2] if on else None


def layer_of(F, a, pieces):
    """skin under a garment (a thigh under a trouser leg drawn a little aside): the other piece, else None"""
    A = F.shape(a)
    if is_body(F, a):
        return None
    for b in pieces:
        if b is a or is_body(F, b):
            continue
        B = F.shape(b)
        if min(A["length"], B["length"]) < 0.75 * max(A["length"], B["length"]):
            continue
        # a garment is wider than what it dresses; two pieces of one width are the near and the far limb of a side view
        if max(A["half"], B["half"]) < 1.2 * min(A["half"], B["half"]):
            continue
        if F.overlap(a, b)[0] < LAYER_SHARE * min(a.mask.sum(), b.mask.sum()):
            continue
        near = 0.35 * min(A["length"], B["length"])
        ends = [(_d(A["ends"][0]["c"], B["ends"][i]["c"]), _d(A["ends"][1]["c"], B["ends"][1 - i]["c"]))
                for i in (0, 1)]
        if any(x <= near and y <= near for x, y in ends):
            return b
    return None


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
    # round joint pieces and separate fingers are no segment of their own, and are not left behind
    for a in pieces:
        b = ball_of(F, a, pieces) or finger_of(F, a, pieces) or layer_of(F, a, pieces)
        if b is not None and root(a.id) != root(b.id):
            up[root(a.id)] = root(b.id)
    out = {}
    for p in pieces:
        out.setdefault(root(p.id), []).append(p)
    return list(out.values())


class Node:
    """a group of pieces as one segment candidate: main = the longest piece (joints are read from it: a sleeve can cover
    more area than the arm under it), all = the union mask"""

    def __init__(self, F, pieces):
        self.pieces = sorted(pieces, key=lambda p: -F.shape(p)["length"])
        # of pieces of about one length the thinnest is the limb itself, the others are its clothes
        longest = F.shape(self.pieces[0])["length"]
        self.main = min((p for p in self.pieces if F.shape(
            p)["length"] >= 0.85 * longest), key=lambda p: F.shape(p)["half"])
        self.cap = False
        self.all = F.union(self.pieces)
        self.depth = max(p.depth for p in self.pieces)
        self.ids = [p.id for p in self.pieces]


# --------------------------------------------------------------------------------------------- joining two nodes end to
def _at_end(F, S, pts, end):
    """does the overlap (points) reach the end `end` of a shape, and lie mostly in that half"""
    t = (pts - S["centre"]) @ S["axis"] - S["t0"]
    if end == 1:
        t = S["length"] - t
    # (a piece may run a good way past the joint under its neighbour: the reach also counts as a share of the length)
    return float(t.min()) <= max(REACH * S["ends"][end]["r"], 0.15 *
                                 S["length"]) and float(t.mean()) <= 0.55 * S["length"]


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
    tip = n and s_len < 0.75 * l_len and s_r > l_r          # a hand or a foot, wider than its limb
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
    """b is a round piece, much shorter than both its neighbours, that lies on the end of each of them (they nearly meet
    under it)"""
    S = F.shape(b.main)
    if S["length"] > 1.4 * 2 * S["half"] or S["length"] > 0.6 * \
            min(F.shape(a.main)["length"], F.shape(c.main)["length"]):
        return False
    ends = [min(F.shape(x.main)["ends"], key=lambda e: _d(e["tip"], S["centre"])) for x in (a, c)]
    return all(_d(e["tip"], S["centre"]) <= S["length"] / 2 for e in ends)


def is_cap(F, a, b):
    """a shorter piece on the root of b that lies on the body too"""
    return F.shape(a.main)["length"] <= CAP_LONG * \
        F.shape(b.main)["length"] and any(F.overlap(a.main, q)[0] for q in bodies(F))


def window(F, chain, start, n_seg, leg):
    """a chain longer than the limb (the near arm lying over the thigh, say) is cut to n_seg nodes around the one under
    the cursor: the lowest such run for a leg, the highest for an arm"""
    # a round plate over an elbow or a knee is no segment: it does not count for the length of the row (merge_to puts it
    # with a neighbour)
    plates = [nd for k, nd in enumerate(chain) if 0 < k < len(
        chain) - 1 and is_plate(F, chain[k - 1], nd, chain[k + 1])]
    # a shoulder cap is no segment either: counted as one, it pushes the hand out of the arm
    if len(chain) - len(plates) > n_seg:
        caps = [chain[k] for k, other in ((0, 1), (len(chain) - 1, len(chain) - 2))
                if chain[k] is not start and is_cap(F, chain[k], chain[other])]
        # the upper one: a hand resting on the hips is no cap
        plates += sorted(caps, key=lambda nd: -F.shape(nd.all)["centre"][1])[:1]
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


# --------------------------------------------------------------------------------------------- ordering the chosen piec
def _order(F, nodes):
    """the row of nodes with the shortest jumps between their ends -> [(node, entry end)] (either way round)"""
    E = [[e["c"] for e in F.shape(n.main)["ends"]] for n in nodes]
    k = len(nodes)
    if k == 1:
        return [(nodes[0], 0)]
    if k > 6:          # a long pick: keep it cheap, in order of height
        nodes = sorted(nodes, key=lambda n: -F.shape(n.main)["centre"][1])
        return [(n, 0 if F.shape(n.main)["ends"][0]["c"][1] >= F.shape(n.main)["ends"][1]["c"][1] else 1)
                for n in nodes]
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
                c, prev = min((cost[pe] + _d(E[a][1 - pe], E[b][entry]) +
                              touch[a][b] * 10.0 * F.cell, pe) for pe in (0, 1))
                new.append(c)
                pick.append(prev)
            cost = new
            back.append(pick)
        for last in (0, 1):
            ends = [last]
            for pick in back[::-1]:
                ends.append(pick[ends[-1]])
            ends = ends[::-1]
            # a limb reaches out: of two rows with near the same jumps the one that ends further from where it starts
            # wins (a hand lying far up the forearm is not between)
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
    # a hand resting on the hip lies on the body too and is wider than the shoulder, which would turn the arm round,
    # its root in the hand. A much shorter end piece that is also the lower end is the hand. (Only downwards: a shoulder
    # cap is a short end piece too, and it is the upper end.)
    la, lb = F.shape(node.main)["length"], F.shape(other_node.main)["length"]
    if node is not other_node:
        if la < HAND_SHORT * lb and higher < 0:
            near -= 4.0
        elif lb < HAND_SHORT * la and higher > 0:
            near += 4.0
    # an arm that hangs beside the body without touching it: the root is the end nearer the body, whatever the radii say
    if not at and not other and bodies(F):
        d = [min(_d(e["c"], F.shape(q)["centre"]) for q in bodies(F)) for e in (a, b)]
        near += 2.0 if d[0] < d[1] else -2.0
    return near + 2.0 * (at - other) + (1.0 if a["r"] > 1.1 * b["r"]
                                        else (-1.0 if b["r"] > 1.1 * a["r"] else 0.0)) + 0.5 * higher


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
    """more nodes than segments: the two neighbours that lie most on each other become one (fingers into the hand, a
    loose sleeve into the arm)"""
    row = list(row)
    while len(row) > n_seg:
        share = [F.overlap(row[i][0].all, row[i + 1][0].all)[0]
                 / max(1.0, min(row[i][0].all.mask.sum(), row[i + 1][0].all.mask.sum()))
                 for i in range(len(row) - 1)]
        i = int(np.argmax(share))
        a, b = row[i], row[i + 1]
        m = Node(F, a[0].pieces + b[0].pieces)
        S = F.shape(m.main)
        entry_point = F.shape(a[0].main)["ends"][a[1]]["c"]
        row[i:i + 2] = [(m, 0 if _d(S["ends"][0]["c"], entry_point) <= _d(S["ends"][1]["c"], entry_point) else 1)]
    return row


# --------------------------------------------------------------------------------------------- the centre line of one d
def centre_line(F, piece, root_end):
    """walks the mask from one end -> (points (2D), half widths, arc lengths, distance field)"""
    # kept per drawing: on a character of many pieces the walk costs about 100 ms per mouse move when made again
    key = (piece.id, root_end)
    kept = F.cache.setdefault("centre", {})
    if key not in kept:
        kept[key] = _centre_line(F, piece, root_end)
    return kept[key]


def _centre_line(F, piece, root_end):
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
    outside = ~m[1:-1, 1:-1]
    for _ in range(3000):
        new = d.copy()
        mid = new[1:-1, 1:-1]          # views of the padded field: several times faster than np.roll
        for dy, dx, w in shifts:
            np.minimum(mid, d[1 - dy:d.shape[0] - 1 - dy, 1 - dx:d.shape[1] - 1 - dx] + w, out=mid)
        mid[outside] = np.inf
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
    # a leg drawn as one piece with its foot: the walk ends at the toe, while the far end of the long axis is at the
    # heel. A line to the heel would run to the toe and back, and the knee would be read at the ankle: such a drawing
    # ends where the walk ends
    end = P[ok][int(np.argmax(dv[ok]))]
    tip, r = far["tip"], far["r"]
    if half and _d(end, far["tip"]) > 2.0 * float(np.median(half)):
        tip, r = end, float(half[-1])
    keep = [(p, h) for p, h in keep if _d(p, tip) > 0.6 * r]
    pts = [E["c"]] + [p for p, _h in keep] + [tip]
    half = [E["r"]] + [h for _p, h in keep] + [r]
    arc = [0.0]
    for p, q in zip(pts, pts[1:]):
        arc.append(arc[-1] + _d(p, q))
    return pts, half, arc, (d[1:-1, 1:-1], mask)


def branched(F, piece):
    """True when the drawing forks (a whole figure, a torso with limbs): at equal walking distance from one end it falls
    into separate parts, in the first three quarters"""
    from . import flat
    _pts, _half, _arc, (d, mask) = centre_line(F, piece, 0 if F.shape(
        piece)["ends"][0]["tip"][1] >= F.shape(piece)["ends"][1]["tip"][1] else 1)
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
    """the joints inside one drawing that covers several segments. want: list of kinds from 'bend' (elbow, knee) and
    'end' (wrist, ankle). -> [(u, v) or None]"""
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
    pts, half, _arc, _f = centre_line(F, node.all, entry)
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
    """the joint of two neighbouring segments: the middle of their overlap, kept between the two round ends of each
    piece along its axis"""
    for x, y in ((a.main, b.main), (a.all, b.all)):
        n, pts = F.overlap(x, y)
        if n:
            c = pts.mean(axis=0)
            for p in (x, y):
                S = F.shape(p)
                t = float((c - S["centre"]) @ S["axis"]) - S["t0"]
                along = (pts - S["centre"]) @ S["axis"]
                if float(along.max() - along.min()) <= S["ends"][0 if t < S["length"] / 2 else 1]["r"]:
                    # pieces that barely overlap: the middle of the overlap is the joint, a round end's centre would lie
                    # well inside the piece
                    continue
                lo, hi = min(S["ends"][0]["r"], S["length"] / 2), max(S["length"] - S["ends"][1]["r"], S["length"] / 2)
                c = c + S["axis"] * (min(max(t, lo), hi) - t)
            return c
    A, B = F.shape(a.main)["ends"][ea_exit], F.shape(b.main)["ends"][eb_entry]
    return (A["tip"] + B["tip"]) / 2


def question(model, k):
    n = len(model["names"]) - 1
    if k == n - 1:
        return rpt_("click where the foot starts") if model["leg"] else rpt_("click where the hand starts")
    if model["leg"] and k == 1:
        return rpt_("click where the knee is")
    if k == 0:
        return rpt_("click where the leg starts") if model["leg"] else rpt_("click where the arm starts")
    return rpt_("click where it bends")


def visible_share(F, chosen):
    """the share of the limb's pieces that nothing outside the limb lies over (a far limb is mostly behind the body)"""
    seen = total = 0
    for p in chosen:
        cover = np.zeros_like(p.mask)
        for q in F.pieces:
            if q in chosen or q.id in backdrops(F) or q.depth <= p.depth:
                continue
            x0, x1 = max(p.i0, q.i0), min(p.i0 + p.mask.shape[1], q.i0 + q.mask.shape[1])
            y0, y1 = max(p.j0, q.j0), min(p.j0 + p.mask.shape[0], q.j0 + q.mask.shape[0])
            if x1 > x0 and y1 > y0:
                cover[y0 - p.j0:y1 - p.j0, x0 - p.i0:x1 - p.i0] |= q.mask[y0 - q.j0:y1 - q.j0, x0 - q.i0:x1 - q.i0]
        seen += int((p.mask & ~cover).sum())
        total += int(p.mask.sum())
    return seen / max(total, 1)


def covered(F, q, chosen):
    """a piece outside the limb lies over this place"""
    front = max(p.depth for p in chosen)
    return any(p.depth > front and p not in chosen and p.id not in backdrops(F) and F.at(p, q) for p in F.pieces)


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
                anchor = (F.shape(ref[0].main)["ends"][1 - ref[1]]["c"] if ref else
                          F.shape(row[0][0].main)["ends"][row[0][1]]["c"])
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
    bends, placed, ankle = set(), set(), False
    for k, (node, e) in enumerate(row):
        if spans[k] > 1:
            kinds = []
            for i in range(1, spans[k]):
                kinds.append("end" if s + i == n_seg - 1 else "bend")
            found = split_joints(F, node, e, kinds) if (n_seg == 3 and len(kinds) <= 2) else [None] * len(kinds)
            for i, q in enumerate(found):
                jk = s + i + 1
                placed.add(jk)
                if jk in model["clicked"]:
                    q = on_centre_line(F, node, e, np.array(model["clicked"][jk]))
                elif q is None:
                    unknown[jk] = (node, e, (i + 1.0) / spans[k])
                elif kinds[i] == "bend":
                    # an elbow or knee inside one drawing is never placed without asking: the handle stands where it was
                    # read
                    bends.add(jk)
                else:
                    ankle = model["leg"] and jk == n_seg - 1
                J.append(q)
        s += spans[k]
        if k + 1 < m:
            nxt, e2 = row[k + 1]
            J.append(_between_joint(F, node, nxt, 1 - e, e2))
    # the tip: the outermost point of the last segment, hand, glove or shoe included
    last, e = row[-1]
    S = F.shape(last.all)
    # the end of the last node that lies further from where the row enters it: the joint with the piece before when
    # there is one (two pieces that overlap a lot have it well inside the last piece), the node's own entry end when the
    # last joint was split out of this node
    ref = J[-1] if len(row) > 1 and spans[-1] == 1 else F.shape(last.main)["ends"][e]["c"]
    end = max((0, 1), key=lambda i: _d(S["ends"][i]["c"], ref))
    J.append(S["ends"][end]["tip"])
    if spans[-1] == 1 and not model["leg"] and len(row) > 1 and len(J) > 2 and J[-2] is not None and J[-3] is not None:
        # a hand spread sideways (mitten, fingers, thumb) would end at its thumb: the tip is the furthest the hand
        # reaches the way the forearm points
        d = J[-2] - J[-3]
        if np.linalg.norm(d) > 1e-9:
            d = d / np.linalg.norm(d)
            Q = np.concatenate([F.cells(p) for p in last.pieces])
            t = (Q - J[-2]) @ d
            if t.max() > 0:
                tip = Q[t >= t.max() - 0.25 * S["ends"][end]["r"]].mean(axis=0)
                if _angle(tip - J[-2], J[-1] - J[-2]) > 25.0:
                    J[-1] = tip
    if spans[-1] > 1:          # the last joint was split out of one drawing: it ends where its centre line ends
        J[-1] = centre_line(F, last.all, e)[0][-1]
    asked = set(unknown) | bends
    # doubtful by the reading's own measures, so asked instead of placed: an ankle with no foot that turns away from the
    # shin (it lands at the toes), and the covered joints of a limb that is mostly out of sight
    if ankle and len(J) == 4 and J[1] is not None and J[2] is not None and _angle(J[2] - J[1], J[3] - J[2]) < TOE_ASK:
        asked.add(2)
    if visible_share(F, chosen) < HIDDEN:
        asked |= {jk for jk in range(1, len(J) - 1) if J[jk] is not None and covered(F, J[jk], chosen)}
    # the joints between two pieces (the ones inside a drawing are on its centre line already)
    for jk, q in model["clicked"].items():
        if jk not in placed and jk < len(J):
            J[jk] = np.array(q)
    model["ask"] = sorted(asked - set(model["clicked"]))
    # a place to show the handle until the artist says: not a proposal, Build waits
    for jk, (node, e, share) in unknown.items():
        pts, _h, arc, _f = centre_line(F, node.all, e)
        J[jk] = _at_arc(pts, arc, share * arc[-1])
    model["straight"] = False
    if len(J) == 4 and not model["ask"]:
        a, b, c = J[0], J[1], J[2]
        # straight: nudged in the plane, away from the body, so the IK knows its side
        if _angle(b - a, c - b) < BEND_STRAIGHT:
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
    kept = F.cache.setdefault("touch", {})          # asked for every pair at every mouse move
    hit = kept.get((a.id, b.id))
    if hit is None:
        A, B = F.shape(a), F.shape(b)
        hit = bool(F.overlap(a, b)[0]) or any(_d(x["tip"], y["tip"]) <= GAP *
                                              min(x["r"], y["r"]) for x in A["ends"] for y in B["ends"])
        kept[(a.id, b.id)] = kept[(b.id, a.id)] = hit
    return hit


def span(F, p):
    """(width, height) of a piece in the character's plane"""
    Q = F.cells(p)
    return float(np.ptp(Q[:, 0])), float(np.ptp(Q[:, 1]))


def torsos(F, ids):
    """the torsos among the pieces `ids`, one group per character: [[piece]]. Fewer than two groups means one
    character."""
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
            if p.id in ids and p.id not in others and any(
                touches(
                    F,
                    p,
                    q) for q in g) and not any(
                touches(
                    F,
                    p,
                    q) for h in groups if h is not g for q in h):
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
            # two characters in front of one picture are two characters
            if b.id in seen or b.id in backdrops(F):
                continue
            if touches(F, a, b):
                seen.add(b.id)
                todo.append(b)
    return [p.id for p in F.pieces if p.id in seen]


def component(F, piece):
    """the ids of the pieces of the character this one belongs to: what hangs together with it, split between the torsos
    when two characters touch"""
    ids = set(hanging(F, piece))
    groups = torsos(F, ids)
    if groups:
        owner = {q.id: k for k, g in enumerate(groups) for q in g}
        front = [q for g in groups for q in g]
        # outwards from the torsos, one layer at a time; a piece two characters reach at once goes to the one it lies
        # more on
        while front:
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
    """the torso among the pieces `ids`: the largest body piece, else a piece far larger than every other one; None
    without either"""
    body = [q for q in bodies(F) if q.id in ids]
    if body:
        return max(body, key=lambda q: F.shape(q)["area"])
    big = sorted((F.by_id[i] for i in ids), key=lambda q: -F.shape(q)["area"])
    return big[0] if len(big) > 1 and F.shape(big[0])["area"] >= 1.8 * F.shape(big[1])["area"] else None


def facing(F, torso):
    """a body on all fours (the torso lies across): +1 when the head end is towards +u, -1 towards -u. 0 for an upright
    body."""
    if torso is None:
        return 0
    wide, high = span(F, torso)
    if wide < HORIZONTAL * high:
        return 0
    cu, cv = F.shape(torso)["centre"]
    top = float(F.cells(torso)[:, 1].max())
    # a broad upright body (monster, robot) has its head over the middle: read as four-legged it would lose the head,
    # and its legs would be named Front and Hind and leave the hip sockets
    if any(q is not torso and q.id not in backdrops(F) and F.shape(q)["centre"][1] > top and abs(
            F.shape(q)["centre"][0] - cu) < 0.25 * wide and touches(F, torso, q) for q in F.pieces):
        return 0
    heads = [q for q in F.pieces if q is not torso and q.id not in backdrops(F) and F.shape(
        q)["centre"][1] > cv and abs(F.shape(q)["centre"][0] - cu) > 0.3 * wide and F.overlap(torso, q)[0]]
    if not heads:          # a head drawn apart still says which way the animal looks
        heads = [q for q in F.pieces if q is not torso and q.id not in backdrops(F) and F.shape(
            q)["centre"][1] > cv and 0.3 * wide < abs(F.shape(q)["centre"][0] - cu) < 0.85 * wide]
    if not heads:
        return 1
    return 1 if F.shape(max(heads, key=lambda q: F.shape(q)["area"]))["centre"][0] > cu else -1


def layers_of(F, torso, ids, taken):
    """a torso drawn in two layers (skin under a shirt): the other layers, large pieces lying almost wholly on the torso
    or it on them"""
    out = []
    A = F.shape(torso)["area"]
    for i in ids:
        q = F.by_id[i]
        if q is torso or i in taken or i in backdrops(F) or F.shape(q)["area"] < 0.35 * A:
            continue
        if F.overlap(torso, q)[0] >= 0.7 * min(torso.mask.sum(), q.mask.sum()):
            out.append(i)
    return out


def trunk_of(F, torso, ids, chosen, taken):
    """the further pieces of an upright trunk (hips or pelvis under a chest piece, a belly, a belt): pieces in the
    middle of the body that lie on what the spine has already, down to the hips. Without this they stay behind. A
    limb is off the middle, thin, or reaches far below."""
    T = F.cells(torso)
    lo, hi = float(T[:, 1].min()), float(T[:, 1].max())
    cu = F.shape(torso)["centre"][0]
    wide, _high = span(F, torso)
    have, out = list(chosen), []
    grown = True
    while grown:
        grown = False
        for i in ids:
            q = F.by_id[i]
            if i in have or i in taken or i in backdrops(F):
                continue
            S, Q = F.shape(q), F.cells(q)
            w, h = span(F, q)
            if abs(S["centre"][0] - cu) > TRUNK_ASIDE * wide or w < TRUNK_WIDE * wide:
                continue
            if float(Q[:, 1].min()) < lo - TRUNK_LOW * (hi - lo) or float(Q[:, 1].max()) > hi + 0.1 * (hi - lo):
                continue
            if w < 1.6 * h and S["length"] > 2.6 * 2 * S["half"]:
                continue
            # a thin small piece lying over the hips is a hand hanging there
            if S["half"] < TRUNK_THIN * F.shape(torso)["half"]:
                continue
            if not any(F.overlap(q, F.by_id[c])[0] for c in have):
                continue
            have.append(i)
            out.append(i)
            grown = True
    return out


def apart_head(F, torso, ids, front, taken):
    """on all fours: a head drawn apart from the body, ahead of its front end and above its middle, with what hangs on
    it. It is offered, never taken: the spine does not know whether it belongs to this body."""
    T = F.cells(torso)
    t = T[:, 0] * front
    lo, hi = float(t.min()), float(t.max())
    cv = F.shape(torso)["centre"][1]
    near = []
    for q in F.pieces:
        if q.id in ids or q.id in taken or q.id in backdrops(F) or F.shape(q)["area"] < 0.05 * F.shape(torso)["area"]:
            continue
        a = F.cells(q)[:, 0] * front
        if hi - 0.25 * (hi - lo) <= float(a.min()) <= hi + 0.35 * (hi - lo) and F.shape(q)["centre"][1] > cv:
            near.append(q)
    if not near:
        return []
    group = [i for i in hanging(F, max(near, key=lambda q: F.shape(q)["area"])) if i not in ids and i not in taken]
    if any(F.shape(F.by_id[i])["area"] >= 0.6 * F.shape(torso)["area"] for i in group):
        return []          # that is another character
    return group


def head_of(F, torso, ids, front, taken):
    """the pieces that sit on the head (neck, head, face, hair, hat, ears): what reaches past the torso's neck end, and
    what lies on that"""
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
        if (along(q) > hi - (LYING_HEAD if front else 0.1) * (hi - lo) and touches(F, torso, q)
                and (c[1] > cv if front else abs(c[0] - cu) < 0.3 * wide)):
            head.append(q)
    if not head and not front:          # a head drawn floating above the torso must not stay behind
        gap = HEAD_GAP * (hi - lo)
        for q in F.pieces:
            if q.id == torso.id or q.id in taken or q.id in backdrops(F):
                continue
            Q = F.cells(q)
            if hi - 0.1 * (hi - lo) < float(Q[:, 1].min()) <= hi + \
                    gap and abs(F.shape(q)["centre"][0] - cu) < 0.3 * wide:
                head.append(q)
                if q not in free:
                    free += [p for p in F.pieces if p.id in hanging(F, q)
                             and p not in free and p.id != torso.id and p.id not in taken]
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


def head_pieces(F, comp, taken):
    """_head_pieces, kept per character: asked at every mouse move"""
    key = (tuple(comp), tuple(sorted(taken)))
    kept = F.cache.setdefault("head", {})
    if key not in kept:
        kept[key] = _head_pieces(F, comp, taken)
    return kept[key]


def _head_pieces(F, comp, taken):
    """ids of the pieces of the head of this character, for keeping them out of arms and legs. A long piece off to one
    side is a raised arm, not hair."""
    torso = torso_of(F, comp)
    body = [q for q in bodies(F) if q.id in comp]
    # the chest, not a skirt that is larger still: the head sits on the higher of the large body pieces
    if body:
        most = max(F.shape(q)["area"] for q in body)
        torso = max((q for q in body if F.shape(q)["area"] >= 0.6 * most), key=lambda q: F.shape(q)["centre"][1])
    if torso is None or facing(F, torso):
        return set()
    cu = F.shape(torso)["centre"][0]
    wide, high = span(F, torso)
    top = float(F.cells(torso)[:, 1].max())
    out = set()
    for i in head_of(F, torso, comp, 0, taken):
        S = F.shape(F.by_id[i])
        # only what sits up at the neck: head_of also follows what overlaps a hair lock down into an upper arm
        if S["centre"][1] > top - 0.25 * \
                high and not (S["length"] > 2.5 * 2 * S["half"] and abs(S["centre"][0] - cu) > 0.5 * wide):
            out.add(i)
    for i in comp:          # a hair lock beside the face: up at the neck and lying on the head
        q = F.by_id[i]
        c = F.shape(q)["centre"]
        if i not in out and i != torso.id and c[1] > top - 0.1 * \
                high and abs(c[0] - cu) <= 0.5 * wide and any(F.overlap(q, F.by_id[h])[0] for h in out):
            out.add(i)
    return out


def four_legs(F, torso, rest, centre, major, minor, headed):
    """the up of a body on all fours: long pieces leave the torso near both of its ends towards the same side, more of
    them than towards the other side (a neck and a tail may both point up). None when they do not. headed: a head in
    line with the torso; then two are not enough, an upright figure has an arm and a leg on one side too."""
    count = {-1.0: [0, 0], 1.0: [0, 0]}
    for q in rest:
        Q = F.shape(q)
        if is_body(F, q) or Q["length"] <= 1.6 * 2 * Q["half"]:
            continue
        n, pts = F.overlap(torso, q)
        if not n:
            continue
        at = pts.mean(axis=0)
        far = max((e["tip"] for e in Q["ends"]), key=lambda c: _d(c, at)) - at
        t, across = float((at - centre) @ major) / F.shape(torso)["length"], float(far @ minor)
        if abs(t) >= LEG_AT_END and abs(across) >= LEG_ACROSS * float(np.linalg.norm(far)):
            count[1.0 if across > 0 else -1.0][int(t > 0)] += 1
    for side in (-1.0, 1.0):
        if min(count[side]) and sum(count[side]) > max(sum(count[-side]), 2 if headed else 0):
            return -side * minor
    return None


def body_up(F, piece):
    """the up of the character this piece belongs to, a unit vector in F's (u, v), when it leans or lies; None when it
    stands upright or nothing says how it lies (no body piece, no limb): then F's own up counts.

    The torso gives the axes, the long pieces (limbs) say which of the four directions is up. Limbs that reach past one
    end of the torso are the legs of a body that lies along its long axis, however far it is turned; a head on one end
    says the same more surely. Limbs that hang across the long axis are a body on all fours, or arms only: that turns
    the grid no further than 45 degrees, so that a dog stays a dog and a lone arm does not lay a torso on its side.
    Legs at both ends of the torso on one side of it are asked first: a long tail or a thick neck of an animal with
    short legs outweighs the legs, and would stand it on its tail."""
    if piece.id in backdrops(F):
        return None
    comp = component(F, piece)
    body = [q for q in bodies(F) if q.id in comp]
    if not body:
        return None
    torso = max(body, key=lambda q: F.shape(q)["area"])
    centre, cov = F.axis_of(torso)
    value, vector = np.linalg.eigh(cov)
    if value[1] < TORSO_AXIS ** 2 * value[0]:
        return None
    major, minor = vector[:, 1], vector[:, 0]
    S = F.shape(torso)
    rest = [F.by_id[i] for i in comp if i != torso.id and i not in backdrops(F)]
    limbs = [(F.shape(q)["area"], F.shape(q)["centre"] - centre) for q in rest
             if not is_body(F, q) and F.shape(q)["length"] > 1.6 * 2 * F.shape(q)["half"]]
    if not limbs:
        return None
    heads = set()
    for q in rest:
        Q = F.shape(q)
        d = Q["centre"] - centre
        # an oval head, or one on a neck, counts as well: only a long piece is a limb. Not as far off as the feet are
        if (Q["length"] <= 1.6 * 2 * Q["half"] and Q["area"] >= 0.1 * S["area"]
                and 0.4 * S["length"] < abs(float(d @ major)) < 1.1 * S["length"]
                and abs(float(d @ minor)) < 0.5 * S["half"]):
            heads.add(1.0 if d @ major > 0 else -1.0)
    headed = len(heads) == 1
    four = four_legs(F, torso, rest, centre, major, minor, headed)
    if four is not None and four[1] >= math.cos(math.radians(45.0)):
        # flat enough to be read as on all fours without a turn: turned, a tail can come to lie higher than the head
        return None if facing(F, torso) or four[1] > math.cos(math.radians(LEAN)) else four
    lean = sum(a * d for a, d in limbs) / sum(a for a, _d in limbs)
    along, across = float(lean @ major), float(lean @ minor)
    if abs(along) >= abs(across):
        # the area of the limbs that lie past the end of the torso on each side
        past = {s: sum(a for a, d in limbs if s * float(d @ major) > max(0.5 * S["length"], abs(float(d @ minor))))
                for s in (-1.0, 1.0)}
        down = -heads.pop() if headed else max(past, key=past.get)
        if past[down] < LEG_SHARE * sum(a for a, _d in limbs):
            return None
        up = -down * major
        # raised arms on a figure without legs look like legs on a figure standing on its head: only a head tells the
        # two apart, without one the world's up decides
        if up[1] < ON_HEAD and not headed:
            up = -up
    else:
        up = minor * (-1.0 if across > 0 else 1.0)
        if up[1] < math.cos(math.radians(45.0)):
            return None
    return None if up[1] > math.cos(math.radians(LEAN)) else up


def own_reading(F, piece):
    """F, or the reading on the grid turned with the leaning character this piece belongs to"""
    if F.turn is not None:
        return F
    # kept in the reading: asked at every mouse move, and the torso's axis is worked out from all its triangles
    kept = F.cache.setdefault("up", {})
    if piece.id not in kept:
        kept[piece.id] = body_up(F, piece)
    up = kept[piece.id]
    if up is None:
        return F
    T = F.turned(up)
    return T if piece.id in T.by_id else F


def side_of(model, sure=False):
    """L or R of the character: its left is +X (or the viewer's right where the plane has no X) when it stands, and
    turns with it when it leans or lies (F.sign, F.u). The root is compared with the torso's middle; dead on it (a side
    view) the draw order decides; without a torso, the middle of all the
    character's pieces (else a left leg near the middle is called right until a spine exists). sure: None instead of
    a side that only the draw order says. `side` in the model is what a pair of limbs settled (flat_ui.settle_pair)."""
    if model.get("side"):
        return model["side"]
    F = model["F"]
    torso = torso_of(F, model["comp"])
    front = facing(F, torso)
    if front and model["leg"] and model["joints"]:
        # on all fours the four legs are told apart: front or hind by their place along the body, left or right by their
        # depth (near or far)
        end = "Front" if float(model["joints"][0][0] - F.shape(torso)["centre"][0]) * front > 0 else "Hind"
        ahead = F.u * front
        # the up of the animal: the world's, except on a grid turned with a leaning one
        up = F.v if F.turn is not None else (0.0, 0.0, 1.0)
        left_is_near = float(np.cross(up, ahead) @ F.n) > 0
        near = max(F.by_id[i].depth for i in model["chosen"]) > torso.depth
        return end + (".L" if near == left_is_near else ".R")
    body = [q for q in bodies(F) if q.id in model["comp"]]
    if not model["joints"]:
        return None
    sign = F.sign
    root = float(model["joints"][0][0])
    if body:
        q = max(body, key=lambda q: F.shape(q)["area"])
        off = (root - float(F.shape(q)["centre"][0])) * sign
        # a hip or shoulder clearly off the torso's middle says which side it is, with or without a spine asset
        if abs(off) >= SIDE_DEAD * F.shape(q)["half"]:
            return "L" if off > 0 else "R"
        if sure:
            return None
        # dead on the middle: a side view. The limb drawn over the body is the near one and called L, the one behind it
        # R
        depths = [F.by_id[i].depth for i in model["chosen"] if i in F.by_id and i != q.id]
        if depths and max(depths) != q.depth:
            return "L" if max(depths) > q.depth else "R"
    cells = [F.cells(F.by_id[i])[:, 0] for i in model["comp"] if i in F.by_id and i not in backdrops(F)]
    if not cells:
        return None
    mid = (min(float(c.min()) for c in cells) + max(float(c.max()) for c in cells)) / 2
    return "L" if (root - mid) * sign >= 0 else "R"


def solid(F, p):
    S = F.shape(p)
    return STRIP * S["half"] >= max(e["r"] for e in S["ends"])


def choose_under_cursor(F, hits, leg):
    """the piece the artist means among those under the cursor, front first. A leg drop where a hand lies over the thigh
    means the thigh: a short piece in front of a much longer one gives way."""
    piece = hits[0][1]
    if leg and not is_body(F, piece):
        for _t, q, _x in hits[1:]:
            if not is_body(F, q) and q.id not in backdrops(F) and solid(
                    F, q) and F.shape(q)["length"] > 1.6 * F.shape(piece)["length"]:
                return q
    return piece


LEGS_ONE = n_("both legs are one piece: cut them apart into two pieces, then drop a Leg on each")


def _runs(row, least):
    """lengths of the unbroken stretches of a mask row that are at least `least` cells long"""
    d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    return [int(n) for n in np.nonzero(d == -1)[0] - np.nonzero(d == 1)[0] if n >= least]


def two_legs(F, piece, point):
    """the drop is low on a piece that is joined at the top and forks into two prongs of like width below: trousers or a
    skirt drawn with both legs. Such a piece must not be refused as "this is the body": the artist dropped on a leg."""
    m = piece.mask
    h, w = m.shape
    if h < 10 or F.q_of(point)[1] > (piece.j0 + 0.85 * h) * F.cell:
        return False
    least = max(2, int(0.08 * w))
    low = [_runs(r, least) for r in m[:int(0.35 * h)]]
    top = [_runs(r, least) for r in m[int(0.9 * h):]]
    forked = sum(len(r) == 2 and min(r) >= 0.4 * max(r) for r in low)
    return forked >= 0.6 * len(low) and sum(len(r) == 1 for r in top) >= 0.5 * len(top)


def find(F, hits, variant, names, leg, flip=False, excluded=(), allowed=None):
    """-> dict(ok=True, model) or dict(ok=False, reason, piece, F). F of the model or the refusal is the reading the
    answer is in (own_reading), not always the one asked with. hits: Flat.pick_all of the drop ray (not empty).

    Asked at every mouse move and milliseconds to work out, so it is kept in the reading (which is made again when the
    scene changes). The model handed out is a copy: corrections change it."""
    T = own_reading(F, choose_under_cursor(F, hits, leg))
    if T is not F:
        F, hits = T, [(t, T.by_id[p.id], x) for t, p, x in hits if p.id in T.by_id]
    piece = choose_under_cursor(F, hits, leg)
    point = next(x for _t, q, x in hits if q is piece)
    one = bool(leg and len(F.pieces) > 1 and two_legs(F, piece, point))
    key = (piece.id, one, variant, tuple(names), leg, bool(flip), frozenset(excluded),
           None if allowed is None else frozenset(allowed))
    kept = F.cache.setdefault("find", {})
    if key not in kept:
        kept[key] = _find(F, piece, one, variant, names, leg, flip, excluded, allowed)
    res = kept[key]
    if not res["ok"]:
        return dict(res, F=F)
    m = res["model"]
    return dict(ok=True, model=dict(m, chosen=list(m["chosen"]), override=dict(m["override"]),
                                    clicked=dict(m["clicked"]), slots=[list(s) for s in m["slots"]],
                                    joints=[np.array(q) for q in m["joints"]], ask=list(m["ask"]),
                                    comp=list(m["comp"]), excluded=set(m["excluded"])))


def _find(F, piece, legs_one, variant, names, leg, flip, excluded, allowed):
    def no(reason):
        return dict(ok=False, reason=reason, piece=piece)
    if piece.id in backdrops(F):
        return dict(ok=False, reason=rpt_("this is the background: drop on a piece of the character"), piece=None)
    if piece.id in excluded:
        return no(rpt_("this piece already follows an armature asset: drop on another piece"))
    if legs_one:          # say what is the matter
        return no(rpt_(LEGS_ONE))
    if is_body(F, piece):
        return no(rpt_("this is the body: drop on a leg piece")
                  if leg else rpt_("this is the body: drop on an arm piece"))
    cand = [p for p in F.pieces if p.id not in excluded and p.id not in backdrops(
        F) and not is_body(F, p) and (allowed is None or p.obj in allowed)]
    # a strip, a ring or an outline drawn as one piece is no segment of a limb (else a belly patch goes into a leg)
    cand = [p for p in cand if solid(F, p)]
    if piece not in cand:
        cand.append(piece)
    comp = component(F, piece)
    head = head_pieces(F, comp, excluded)
    if piece.id not in head:          # a beard, a scarf or a hair lock would bridge one arm to the other
        cand = [p for p in cand if p.id not in head]
    nodes = [Node(F, g) for g in groups(F, [p for p in cand if p.id in comp])]
    start = next(nd for nd in nodes if piece.id in nd.ids)
    chain = window(F, walk(F, nodes, start), start, len(names) - 1, leg)
    S = F.shape(start.all)
    if len(chain) == 1:
        if branched(F, start.all):
            return no(rpt_("one picture holds more than one limb here: cut the leg into pieces of its own") if leg else
                      rpt_("one picture holds more than one limb here: cut the arm into pieces of its own"))
        if S["length"] < 1.5 * 2 * S["half"]:
            return no(rpt_("only a short piece here, with nothing joined to it: drop on the thigh or shin") if leg else
                      rpt_("only a short piece here, with nothing joined to it: drop on the upper arm or forearm"))
    model = dict(
        F=F,
        variant=variant,
        names=list(names),
        leg=leg,
        chosen=[
            i for nd in chain for i in nd.ids],
        override={},
        clicked={},
        flip=bool(flip),
        comp=comp,
        picked=piece.id,
        excluded=set(excluded))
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
    return dict(
        chosen=list(
            model["chosen"]), override=dict(
            model["override"]), clicked=dict(
                model["clicked"]), flip=model["flip"])


def set_from(model, state):
    model.update(chosen=list(state["chosen"]), override=dict(state["override"]),
                 clicked=dict(state["clicked"]), flip=state["flip"])
    recompute(model)


# --------------------------------------------------------------------------------------------- the torso (Spine)
def spine(F, hits):
    """a flat torso: hips to neck along its height, sockets where the limbs' pieces join it -> dict(ok, joints2d,
    sockets, piece, F) or dict(ok=False, reason, piece, F); F is the reading the answer is in (own_reading)"""
    hits = [h for h in hits if h[1].id not in backdrops(
        F)]          # the background is the largest thing under the cursor
    if not hits:
        return dict(ok=False, reason=rpt_("this is the background: drop on the torso"), piece=None, F=F)
    piece = max((h[1] for h in hits), key=lambda p: F.shape(p)["area"])
    F = own_reading(F, piece)          # a leaning or lying torso: its own up and side
    piece = F.by_id[piece.id]
    S = F.shape(piece)
    if S["half"] < 1.5 * median_half(F) and len(F.pieces) > 1 and not is_hub(F, piece):
        return dict(ok=False, reason=rpt_("drop the spine on the torso piece"), piece=piece, F=F)
    if len(F.pieces) == 1:
        return dict(
            ok=False,
            reason=rpt_("one picture of a whole figure: the torso has to be a piece of its own"),
            piece=piece, F=F)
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
    def cx(v): return sum(row(v)) / 2
    pts = [np.array((cx(bottom + (top - bottom) * f), bottom + (top - bottom) * f))
           for f in (0.0, 0.22, 0.47, 0.75, 1.0)]
    w0, w1 = row(hi - 0.2 * H), row(lo + 0.15 * H)
    in_w0, in_w1 = w0[1] - w0[0], w1[1] - w1[0]
    sock = dict(shoulder_L=np.array((w0[1] - 0.12 * in_w0, hi - 0.18 * H)),
                shoulder_R=np.array((w0[0] + 0.12 * in_w0, hi - 0.18 * H)),
                hip_L=np.array((w1[1] - 0.2 * in_w1, lo + 0.08 * H)),
                hip_R=np.array((w1[0] + 0.2 * in_w1, lo + 0.08 * H)), neck=np.array((cx(top), top)))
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
    return dict(ok=True, joints=pts, sockets=sock, piece=piece, half=S["half"], F=F)


def lying_spine(F, piece, front):
    """the torso of a body on all fours: hips to neck along its length, a socket pair at the front and one at the hind
    end"""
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
    return dict(ok=True, joints=pts, sockets=sock, piece=piece, half=S["half"], front=front, F=F)
