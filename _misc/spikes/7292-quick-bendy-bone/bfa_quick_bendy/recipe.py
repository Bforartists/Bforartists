# SPDX-License-Identifier: GPL-2.0-or-later
"""Quick Bendy Bone (#7292), the recipe: pure planning, no data is written here.

Purpose
    Everything the tool DECIDES lives in this file, so a C++ port can follow it line by line:
    which selected bones form a chain, where the unit borders lie, how long and in which direction
    the controls are, how many segments a unit gets, how old vertex-group weights are shared between
    the new units, and how the new bones are named.

How it connects
    rig.py reads the armature into `BoneSnap` objects, calls the functions here to get a plan
    (`ChainPlan`), then writes the plan as edit bones, constraints and vertex groups.
    ops.py only holds the operator properties and calls rig.py. This file never touches bpy data,
    it needs only `mathutils`, so it can be run and tested on plain vectors.

The recipe (from the Smart Bendy Bone prototype, extended to convert whole chains)
    One unit = a head control, a bendy bone and a tail control. Neighbouring units SHARE the control
    on their common border, so N units have N+1 controls and the chain stays continuous.
    The bendy bone runs from the head control's head to the tail control's head, uses the two
    controls as TANGENT handles and a Stretch To on the tail control (no volume, plane X).
    Controls are parented as a chain (control j+1 is a child of control j) and every bendy bone is a
    child of its head control. A bendy bone must NOT be the parent of its tail control, else Stretch
    To would depend on itself.

Rest curve (added in round 2)
    A bendy bone between two controls with TANGENT handles is a cubic curve whose end directions are the controls'
    Y axes and whose handle lengths are chord x ease x handle_factor(t0, t1) (review patch: Blender's own rule, see
    handle_factor; the first version used 0.390464 for every unit, which is right only for a 90 degree turn). On a curved old chain, ease 1.0 gives a curve that
    cuts the bend (S-shaped test chain, 2 units: drawn curve up to 113 mm off a tube of 100 mm radius). `fit_ease()`
    searches the two ease values per unit that put the curve closest to the old chain (ease stays inside Blender's
    0 to 2); the user's Ease In / Out then scale that value. A straight chain keeps ease 1.0 (a tie-break pulls to 1).

Keys
    `ChainPlan.key_map` says which old bone maps one to one onto which new bound, so rig.py can move the F-curves.
    It is empty when any unit merges several old bones (their keys cannot be moved without changing the pose).

Limits
    Chains are found through `use_connect`, OR a head that sits within 0.2 % of the parent's length from the parent's
    tail (rig.snap_armature decides, Mixamo style rigs parent without the Connected flag); bones that are only
    parented with a larger gap are not chained.
    A chain is a path: at a branch the straightest child continues the chain, the other children
    start chains of their own.
"""
import math
import re
from mathutils import Vector

EPS = 1e-9
MIN_SEGMENTS = 2
MAX_SEGMENTS = 32
DEFAULT_SEGMENTS = 8          # the old prototype's value, used when no thickness is known


class Params:
    """Plain data holder for every option the recipe reads (operator properties are copied here)."""
    def __init__(self, **kw):
        self.units = 'ALL'                # 'ALL' | 'PER_BONE' | 'COUNT'
        self.unit_count = 3               # used with 'COUNT'
        self.segments_mode = 'AUTO'       # 'AUTO' | 'FIXED'
        self.segments = 8                 # used with 'FIXED'
        self.segment_length = 0.0         # AUTO: wanted segment length in metres, 0 = take the thickness
        self.ease_in = 1.0
        self.ease_out = 1.0
        self.handle_type = 'TANGENT'      # 'TANGENT' | 'ABSOLUTE' | 'AUTOMATIC'
        self.controls = True
        self.control_length = 0.15        # fraction of the (shorter neighbouring) unit
        self.stretch = True
        self.keep_volume = False
        self.keep_weights = True
        self.fit_curve = True             # set ease per unit so the rest curve follows the old chain
        for k, v in kw.items():
            if not hasattr(self, k):
                raise AttributeError(k)
            setattr(self, k, v)


class BoneSnap:
    """What the recipe needs to know about one existing bone (armature space)."""
    def __init__(self, name, head, tail, zaxis, parent, connected):
        self.name = name
        self.head = Vector(head)
        self.tail = Vector(tail)
        self.zaxis = Vector(zaxis)
        self.parent = parent              # name or None
        self.connected = connected

    @property
    def direction(self):
        d = self.tail - self.head
        return d.normalized() if d.length > EPS else Vector((0, 0, 1))


# ---------------------------------------------------------------- names

_SIDE = re.compile(r'^(.*?)([._-](?:[LlRr]|left|right|Left|Right))$')
_NUM = re.compile(r'^(.*?)(\.\d{3,})$')


def split_side(name):
    """'arm.001.L' -> ('arm', '.L'); 'Tail.003' -> ('Tail', ''). The side suffix is kept at the END of
    every new name so X-mirror and 'Symmetrize' still pair the bones."""
    side = ''
    m = _NUM.match(name)
    if m:
        name = m.group(1)
    m = _SIDE.match(name)
    if m:
        name, side = m.group(1), m.group(2)
    m = _NUM.match(name)
    if m:
        name = m.group(1)
    return name, side


def alloc_name(prefix, side, taken, first_bare=False, start=1):
    """Return a free name `<prefix>[.NNN]<side>` and add it to `taken`.
    first_bare: try the plain `<prefix><side>` first (single unit: `Tail.bendy`)."""
    if first_bare:
        n = prefix + side
        if n not in taken:
            taken.add(n)
            return n
    i = start
    while True:
        n = "%s.%03d%s" % (prefix, i, side)
        if n not in taken:
            taken.add(n)
            return n
        i += 1


# ---------------------------------------------------------------- chains

def find_chains(snaps, selected):
    """Split the selected bones into chains (lists of bone names, root first).
    Returns a list of dicts: {'names': [...], 'attach': parent bone name or None (parent of the first bone)}.
    The list is ordered so a chain always comes after the chain it hangs from."""
    sel = set(selected)
    kids = {}
    for n in sel:
        p = snaps[n].parent
        if p in sel and snaps[n].connected:
            kids.setdefault(p, []).append(n)

    starts = [n for n in sorted(sel) if not (snaps[n].parent in sel and snaps[n].connected)]
    # deterministic order: top to bottom along the parent hierarchy, then by name
    chains, queue = [], list(starts)
    seen = set()
    while queue:
        b = queue.pop(0)
        if b in seen:
            continue
        names = [b]
        seen.add(b)
        cur = b
        while kids.get(cur):
            cands = kids[cur]
            d = snaps[cur].direction
            nxt = max(cands, key=lambda c: (snaps[c].direction.dot(d), c))   # straightest continues
            for c in cands:
                if c != nxt:
                    queue.append(c)       # side branches become chains of their own
            names.append(nxt)
            seen.add(nxt)
            cur = nxt
        chains.append({'names': names, 'attach': snaps[b].parent, 'connected': snaps[b].connected})
    # order: a chain comes after the chain its first bone hangs from (the writer needs the parent's new bones first)
    owner = {n: i for i, c in enumerate(chains) for n in c['names']}
    ordered, done = [], set()
    pending = list(range(len(chains)))
    while pending:
        progressed = False
        for i in list(pending):
            a = chains[i]['attach']
            if a not in owner or owner[a] == i or owner[a] in done:
                ordered.append(chains[i])
                done.add(i)
                pending.remove(i)
                progressed = True
        if not progressed:        # cannot happen for a tree of bones; keep the rest in the found order rather than loop
            ordered += [chains[i] for i in pending]
            break
    return ordered


# ---------------------------------------------------------------- geometry along a chain

class Boundary:
    def __init__(self, s, pos, tangent, zref, name=None):
        self.s = s
        self.pos = pos
        self.tangent = tangent
        self.zref = zref
        self.name = name
        self.ctrl_len = 0.0


class Unit:
    def __init__(self, index, b0, b1, segments):
        self.index = index
        self.b0 = b0                  # index of head boundary
        self.b1 = b1                  # index of tail boundary
        self.segments = segments
        self.name = None
        self.length = 0.0
        self.ease_in = 1.0            # written to the bone; fitted to the old chain when Params.fit_curve is on
        self.ease_out = 1.0


class ChainPlan:
    def __init__(self):
        self.old_names = []
        self.attach = None
        self.attach_connected = False
        self.bounds = []              # list[Boundary]
        self.units = []               # list[Unit]
        self.weight_fractions = {}    # old bone name -> [(unit index, fraction)]
        self.key_map = []             # [(old bone name, bound index)] when every unit is exactly one old bone, else []
        self.length = 0.0
        self.base = ''
        self.side = ''


def _perp(z, t):
    z = z - t * z.dot(t)
    if z.length < 1e-6:
        z = t.cross(Vector((1, 0, 0)))
        if z.length < 1e-6:
            z = t.cross(Vector((0, 1, 0)))
    return z.normalized()


def auto_segments(unit_len, radius=0.0, seg_len=0.0):
    """Auto segment rule: one segment per `radius` of length (a segment about as long as the
    chain is thick is short enough that the section turn between segments stays small, and long
    enough to stay cheap); clamped 2..32. A given segment length wins over the thickness; with
    neither known the old prototype's 8 is used."""
    if seg_len and seg_len > 0:
        n = int(round(unit_len / seg_len))
    elif radius and radius > 0:
        n = int(round(unit_len / radius))
    else:
        n = DEFAULT_SEGMENTS
    return max(MIN_SEGMENTS, min(MAX_SEGMENTS, n))


BBONE_HANDLE_FACTOR = 0.390464    # handle_factor() of a 90 degree turn; kept for reference only (review patch: no longer used by the fit)


def handle_factor(t0, t1):
    """Handle length of a TANGENT-handle bendy bone as a fraction of its chord at ease 1.0, as Blender computes it
    (armature.cc, BKE_pchan_bbone_handles_compute: length x cubic_tangent_factor_circle_v3(h1, h2) / 0.75, h1 and h2 the
    forward directions of the two handles). It depends on the angle between the two end tangents: 1/3 when they are parallel,
    0.390464 at 90 degrees, 2/3 when they are opposite (a half circle).
    Review patch: the fit used 0.390464 for every unit; measured on a half circle (157 degrees between the tangents) the drawn
    curve was 197 mm from that model and the fit made the curve and every bent pose worse (ease 1.75 picked)."""
    d = max(-1.0, min(1.0, float(t0[0] * t1[0] + t0[1] * t1[1] + t0[2] * t1[2])))
    if d > 1.0 - 1e-5:
        return 0.25 / 0.75
    if d < -1.0 + 1e-5:
        return 0.5 / 0.75
    a = math.acos(d) / 2.0
    return ((1.0 - math.cos(a)) / (math.sin(a) * 2.0)) / math.sin(a) / 0.75
FIT_MIN_ERROR = 0.05              # fit only when ease 1.0 misses the old chain by more than this (sum of both mean distances, in chords)
FIT_MIN_GAIN = 0.6                # ... and only when the best ease pair brings the error under this fraction of that


def _bezier_points(p0, h0, h1, p1, n):
    import numpy as np
    t = np.linspace(0.0, 1.0, n)[:, None]
    return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * h0 + 3 * (1 - t) * (t ** 2) * h1 + (t ** 3) * p1


def _dist_to_polylines(pts, A, B):
    """Distance of each point of `pts` [n,3] to the nearest of the segments A[..., k, 3] -> B[..., k, 3]; shape [..., n]."""
    import numpy as np
    AB = B - A
    L2 = np.maximum((AB * AB).sum(-1), 1e-18)                               # [..., k]
    d = pts[..., :, None, :] - A[..., None, :, :]                           # [..., n, k, 3]
    t = np.clip((d * AB[..., None, :, :]).sum(-1) / L2[..., None, :], 0.0, 1.0)
    q = d - t[..., None] * AB[..., None, :, :]
    return np.sqrt((q * q).sum(-1)).min(-1)


def fit_ease(samples, p0, t0, p1, t1):
    """Ease In / Ease Out (each 0..2) that put the unit's TANGENT-handle curve closest to `samples` (points of the old
    chain between the unit's two borders, in order). Error = mean distance old chain to curve + curve to old chain, both
    measured to the lines between points (not to the points: that made a straight chain pick random eases), in units of
    the chord. A small pull towards 1.0 decides ties (a straight chain: every ease gives the same line, ease 1.0 stays).
    Ease 1.0 is kept unless it misses the chain by more than FIT_MIN_ERROR and the best pair clearly beats it (FIT_MIN_GAIN):
    measured, a unit of three or four old bones whose curve already sits within a few millimetres of a smooth tube got WORSE
    with a fit to the old bones' polyline (the polyline has corners, the tube does not), and a coil cannot be fitted at all.
    Brute force on a 0.05 grid (41 x 41 curves), numpy; a C++ port can scan the same grid or use a 2D search."""
    import numpy as np
    P0, P1 = np.array(list(p0)), np.array(list(p1))
    T0, T1 = np.array(list(t0)), np.array(list(t1))
    S = np.array([list(s) for s in samples])
    chord = float(np.linalg.norm(P1 - P0))
    if chord < EPS or len(S) < 3:
        return 1.0, 1.0
    grid = np.linspace(0.0, 2.0, 41)
    hf = handle_factor(T0 / max(np.linalg.norm(T0), EPS), T1 / max(np.linalg.norm(T1), EPS))    # review patch: Blender's handle length
    H1 = P1 - T1 * (hf * chord * grid)[:, None]            # [41, 3]
    m = 48
    t = np.linspace(0.0, 1.0, m)[None, :, None]
    best, bv, bv_plain, e_default = (1.0, 1.0), 1e30, 1e30, None
    for i, g0 in enumerate(grid):
        h0 = P0 + T0 * (hf * chord * g0)
        C = ((1 - t) ** 3) * P0 + 3 * ((1 - t) ** 2) * t * h0 + 3 * (1 - t) * (t ** 2) * H1[:, None, :] + (t ** 3) * P1   # [41, m, 3]
        e = _dist_to_polylines(S, C[:, :-1], C[:, 1:]).mean(-1)                                  # old chain -> curve  [41]
        e = e + _dist_to_polylines(C, np.broadcast_to(S[:-1], (len(grid),) + S[:-1].shape), np.broadcast_to(S[1:], (len(grid),) + S[1:].shape)).mean(-1)
        e = e / chord
        if abs(g0 - 1.0) < 1e-9:
            e_default = float(e[20])                                   # grid[20] == 1.0
        ep = e + 1e-3 * ((g0 - 1.0) ** 2 + (grid - 1.0) ** 2)
        j = int(np.argmin(ep))
        if ep[j] < bv:
            bv, bv_plain, best = float(ep[j]), float(e[j]), (float(g0), float(grid[j]))
    if e_default is None or e_default < FIT_MIN_ERROR or bv_plain > FIT_MIN_GAIN * e_default:
        return 1.0, 1.0
    if min(best) < 0.05 or max(best) > 1.95:      # an ease at the end of its range: a cubic cannot follow this chain (a coil), keep ease 1.0
        return 1.0, 1.0
    return best


def plan_chain(snaps, chain, p, radius, taken):
    """Build the plan for one chain. `radius` is the measured thickness (0 = unknown).
    `taken` is the set of names already used; new names are added to it."""
    names = chain['names']
    pl = ChainPlan()
    pl.old_names = list(names)
    pl.attach = chain['attach']
    pl.attach_connected = chain['connected']
    pl.base, pl.side = split_side(names[0])

    bones = [snaps[n] for n in names]
    lens = [max((b.tail - b.head).length, EPS) for b in bones]
    cum = [0.0]
    for l in lens:
        cum.append(cum[-1] + l)
    total = cum[-1]
    pl.length = total

    # unit borders as arclengths along the old chain
    if p.units == 'PER_BONE':
        cuts = list(cum)
    else:
        n_units = 1 if p.units == 'ALL' else max(1, int(p.unit_count))
        cuts = [total * i / n_units for i in range(n_units + 1)]
    cuts[0], cuts[-1] = 0.0, total
    # a border that lands within 5 % of a bone next to an old joint is moved onto the joint: no sliver of a few
    # per mille of one bone's weight goes to the neighbouring unit, and the control sits exactly on the joint
    for i in range(1, len(cuts) - 1):
        for k in range(1, len(bones)):
            if abs(cuts[i] - cum[k]) < 0.05 * min(lens[k - 1], lens[k]):
                cuts[i] = cum[k]
                break

    def locate(s):
        """position, tangent and z reference at arclength s (joints get the average of both bones)"""
        tol = 1e-7 * total
        for k in range(len(bones)):
            if abs(s - cum[k]) <= tol and k > 0:
                t = (bones[k - 1].direction + bones[k].direction)
                t = t.normalized() if t.length > 1e-6 else bones[k].direction
                z = bones[k - 1].zaxis + bones[k].zaxis
                return bones[k].head.copy(), t, _perp(z, t)
        if s <= tol:
            return bones[0].head.copy(), bones[0].direction, _perp(bones[0].zaxis, bones[0].direction)
        if s >= total - tol:
            return bones[-1].tail.copy(), bones[-1].direction, _perp(bones[-1].zaxis, bones[-1].direction)
        k = max(i for i in range(len(bones)) if cum[i] <= s)
        f = (s - cum[k]) / lens[k]
        pos = bones[k].head.lerp(bones[k].tail, f)
        return pos, bones[k].direction, _perp(bones[k].zaxis, bones[k].direction)

    for s in cuts:
        pos, t, z = locate(s)
        pl.bounds.append(Boundary(s, pos, t, z))

    n_units = len(cuts) - 1
    for i in range(n_units):
        b0, b1 = pl.bounds[i], pl.bounds[i + 1]
        u = Unit(i, i, i + 1, 0)
        u.length = (b1.pos - b0.pos).length
        if p.segments_mode == 'FIXED':
            u.segments = max(MIN_SEGMENTS, min(MAX_SEGMENTS, int(p.segments)))
        else:
            u.segments = auto_segments(u.length, radius, p.segment_length)
        pl.units.append(u)

    # control length: a fraction of the shorter neighbouring unit (shared controls)
    for j, b in enumerate(pl.bounds):
        nb = []
        if j > 0:
            nb.append(pl.units[j - 1].length)
        if j < n_units:
            nb.append(pl.units[j].length)
        b.ctrl_len = p.control_length * min(nb)

    # names: bendy bones and controls. A single unit is `<base>.bendy`.
    base, side = pl.base, pl.side
    if p.units == 'PER_BONE':
        for i, u in enumerate(pl.units):
            ob, os_ = split_side(names[i])
            u.name = alloc_name(ob + ".bendy", os_, taken, first_bare=True)
    else:
        for i, u in enumerate(pl.units):
            u.name = alloc_name(base + ".bendy", side, taken, first_bare=(n_units == 1))
    if p.controls:
        for b in pl.bounds:
            b.name = alloc_name(base + ".ctrl", side, taken)

    # weight fractions: share every old bone between the units its length overlaps
    for k, n in enumerate(names):
        a0, a1 = cum[k], cum[k + 1]
        lst = []
        for i in range(n_units):
            o = min(a1, cuts[i + 1]) - max(a0, cuts[i])
            if o > 1e-9 * total:
                lst.append((i, o / lens[k]))
        tot = sum(f for _, f in lst)
        pl.weight_fractions[n] = [(i, f / tot) for i, f in lst]
    # ease per unit: the user's value, or (Follow Chain Curve) the value that puts the rest curve on the old chain, scaled by the
    # user's value. Only for TANGENT handles on controls (Absolute and Automatic handles do not use the control's direction), and only
    # for a unit that covers two or more old bones: a unit that is one straight old bone has no inner curve to follow, and a fit to
    # it would only pull the curve straight between its tilted control tangents (kinks in a rig that was smooth).
    for i, u in enumerate(pl.units):
        u.ease_in, u.ease_out = p.ease_in, p.ease_out
        covered = sum(1 for n in names if any(ui == i for ui, _f in pl.weight_fractions[n]))
        if p.fit_curve and p.controls and p.handle_type == 'TANGENT' and covered >= 2:
            b0, b1 = pl.bounds[i], pl.bounds[i + 1]
            ns = 48
            samples = [locate(cuts[i] + (cuts[i + 1] - cuts[i]) * k / (ns - 1))[0] for k in range(ns)]
            fi, fo = fit_ease(samples, b0.pos, b0.tangent, b1.pos, b1.tangent)
            u.ease_in = max(0.0, min(2.0, fi * p.ease_in))
            u.ease_out = max(0.0, min(2.0, fo * p.ease_out))

    # keys can follow only when unit i IS old bone i: same two ends (the unit's borders sit on the old joints), nothing merged
    if n_units == len(names) and all(abs(cuts[i] - cum[i]) < 1e-6 * total for i in range(n_units + 1)):
        pl.key_map = [(names[i], i) for i in range(n_units)]
    return pl


def plan_grow(origin, direction, zref, length, p, base, side, taken, reuse_ctrl=None, segments=None):
    """Plan ONE unit growing from `origin` along `direction`.
    reuse_ctrl: name of an existing control to be the head control (then only the bendy bone and a
    new tail control are made). Returns a ChainPlan with 2 boundaries and 1 unit."""
    pl = ChainPlan()
    pl.base, pl.side = base, side
    t = direction.normalized()
    z = _perp(zref, t)
    b0 = Boundary(0.0, Vector(origin), t, z)
    b1 = Boundary(length, Vector(origin) + t * length, t, z)
    pl.bounds = [b0, b1]
    pl.length = length
    for b in pl.bounds:
        b.ctrl_len = p.control_length * length
    seg = segments if segments else (max(MIN_SEGMENTS, min(MAX_SEGMENTS, int(p.segments))) if p.segments_mode == 'FIXED'
                                     else auto_segments(length, 0.0, p.segment_length))
    u = Unit(0, 0, 1, seg)
    u.length = length
    u.ease_in, u.ease_out = p.ease_in, p.ease_out        # a grown unit has no old chain to follow
    u.name = alloc_name(base + ".bendy", side, taken, first_bare=True)
    pl.units = [u]
    if p.controls:
        b0.name = reuse_ctrl if reuse_ctrl else alloc_name(base + ".ctrl", side, taken)
        b1.name = alloc_name(base + ".ctrl", side, taken)
    return pl
