# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
World bias for the root end of a guess.

A guess taken from the shape alone roots the limb at the end nearest to where it was dropped, so a drop near a hand
would make the hand the shoulder. Every guess passes through decide(). The root is the end nearer to, in this order:

  1. a socket the asset plugs into,
  2. the rest of the armature being edited (Armature Edit Mode),
  3. the body: the bulk of the target's objects, or of a big mesh nearby when the target is only the limb,
     (for an arm, or any chain that is no leg or spine, the order is socket, body, the mesh's own evidence, armature:
     see decide(). A hanging arm's lower end is never taken for the shoulder by the body rule, see by_body())
  and with none of these, by the way limbs usually sit in the world: an arm (or any chain) roots at its higher end, or
  else at the end nearer the middle of the world (the tip points out or down); a leg roots at its upper end; a spine at
  its lower end.

drop.make_state does the turning by running the guess again, so the joint proportions stay measured from the new root.
The artist's own flip switch still turns the result over.
"""
import numpy as np
import bpy
from bpy.app.translations import pgettext_rpt as rpt_
from mathutils import Vector

CLEAR = 0.15          # an end is "nearer" only when it is nearer by more than this share of the limb's length
SOCKET_REACH = 0.5    # a socket counts when an end lies within this share of the limb's length of it
RIG_REACH = 0.75      # ... and the armature being edited when an end is within this share of it
# a target whose bounding box is not longer than this many limb lengths is only the limb, not a body
LIMB_ONLY = 1.8


def _nearer(a, b, dist, L):
    da, db = dist(a), dist(b)
    if abs(da - db) <= CLEAR * L:
        return None, min(da, db)
    return (0 if da < db else 1), min(da, db)


def _points(depsgraph, objs, step_to=4000):
    out = []
    for o in objs:
        if o is None or o.type != 'MESH':
            continue
        M = np.array(o.matrix_world)
        me = o.data
        n = len(me.vertices)
        if not n:
            continue
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(n, 3)[::max(1, n // step_to)]
        out.append(co @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(out) if out else None


def body_centre(depsgraph, targets, root, tip, L, memo=None, points=None):
    """the middle of the bulk the limb hangs on: the target itself when it is much bigger than the limb, else a mesh
    near one end that is much bigger. None when there is none. `points`: those of the one body the limb is on, where the
    target holds several: the middle of them all lies between the bodies, by the hands that face each other"""
    if points is not None and float(np.linalg.norm(points.max(0) - points.min(0))) > LIMB_ONLY * L:
        return Vector(points.mean(0))
    objs = [bpy.data.objects[n] for n in (targets or ()) if n in bpy.data.objects]
    # memo: the drop session's own cache; this runs on every cursor move and a dense mesh should be read once
    key = ("centre",) + tuple(o.name for o in objs)
    P_ = None if memo is None else memo.get(key)
    if P_ is None:
        P_ = _points(depsgraph, objs)
        if memo is not None and P_ is not None:
            memo[key] = P_
    if P_ is not None and float(np.linalg.norm(P_.max(0) - P_.min(0))) > LIMB_ONLY * L:
        return Vector(P_.mean(0))
    best = None
    names = {o.name for o in objs}
    for o in bpy.context.view_layer.objects:
        if o.type != 'MESH' or o.name in names or not o.visible_get():
            continue
        box = np.array([o.matrix_world @ Vector(c) for c in o.bound_box])
        lo, hi = box.min(0), box.max(0)
        diag = float(np.linalg.norm(hi - lo))
        if diag <= LIMB_ONLY * L:
            continue
        near = min(float(np.linalg.norm(np.maximum(np.maximum(lo - np.array(p), np.array(p) - hi), 0.0)))
                   for p in (root, tip))
        if near <= 0.5 * L and (best is None or diag > best[0]):
            best = (diag, o)
    if best is None:
        return None
    P2 = _points(depsgraph, [best[1]])
    return Vector(P2.mean(0)) if P2 is not None else None


def rig_points(rig):
    if rig is None:
        return []
    from . import entry
    skip = None
    raw = rig.data.get(entry.STARTER_KEY)
    if raw:          # the starter bone says nothing about where the body is
        import json
        skip = json.loads(raw).get("name")
    # only the bones that deform say where the rig's body is. An arm asset brings a root bone on the floor and a hold
    # bone at the origin, both by the foot: with them a Leg dropped after an Arm comes in upside down, hip at the foot.
    # A rig without any deform bone counts whole.
    from . import build
    bones = [b for b in rig.data.bones if b.use_deform and not build.is_hold(b.name)] or rig.data.bones
    M = rig.matrix_world
    return [M @ p for b in bones if b.name != skip for p in (b.head_local, b.tail_local)]


def decide(depsgraph, root, tip, kind, sockets, targets, rig=None, memo=None, mesh_says=False, points=None):
    """root and tip = the two ends of the guess as it stands (root first); mesh_says: the mesh or the names speak for
    that root (thicker end, joins the body there). -> (flip: True when the other end should be the root, the rule that
    decided, a sentence). points: see body_centre"""
    ends = (Vector(root), Vector(tip))
    L = max((ends[1] - ends[0]).length, 1e-6)
    if sockets:
        which, d = _nearer(*ends, lambda p: min((p - s["pos"]).length for s in sockets), L)
        if which is not None and d <= SOCKET_REACH * L:
            return which == 1, "socket", rpt_("root at the end by the socket")

    def by_rig():
        pts = rig_points(rig)
        if pts:
            which, d = _nearer(*ends, lambda p: min((p - q).length for q in pts), L)
            if which is not None and d <= RIG_REACH * L:
                return which == 1, "armature", rpt_("root at the end by the rest of the armature")
        return None

    def by_body():
        if kind == "spine":          # a spine lies inside the body: both ends are "by the body"
            return None
        c = body_centre(depsgraph, targets, ends[0], ends[1], L, memo, points)
        if c is None:
            return None
        which, _d = _nearer(*ends, lambda p: (p - c).length, L)
        # an arm hanging down has its hand nearer the middle of the body than its shoulder: an end that is clearly the
        # lower one and not above the body's centre is no shoulder, so the body gives no answer here and the next
        # evidence decides (else arms hanging at 80 to 90 degrees are rooted at the hand)
        if (which is not None and kind == "arm" and ends[which].z < ends[1 - which].z - CLEAR * L
                and ends[which].z <= c.z):
            return None
        return None if which is None else (which == 1, "body", rpt_("root at the end by the body"))

    if kind == "arm":
        # A hand hangs by the hip: once a leg is in the armature being edited, "nearer to the rest of the armature" is
        # the hand, and the arm comes in reversed. So for an arm the body and the mesh outrank the armature. A leg or
        # spine keeps the order: its root end does lie by the rest of the rig.
        found = by_body() or (None if mesh_says else by_rig())
    else:
        found = by_rig() or by_body()
    if found:
        return found
    if kind == "arm" and mesh_says and rig_points(rig):
        # the mesh's answer stands; without an armature being edited the world rules below may still ask for a look
        return False, "mesh", ""
    a, b = ends
    if kind == "spine":
        if abs(a.z - b.z) > CLEAR * L:
            return b.z < a.z, "world", rpt_("a spine roots at its lower end")
        return False, "none", ""
    if kind == "leg":
        if abs(a.z - b.z) > CLEAR * L:
            return b.z > a.z, "world", rpt_("a leg roots at its upper end")
        return False, "none", ""
    if abs(a.z - b.z) > CLEAR * L:
        return b.z > a.z, "world", rpt_("root at the higher end (the tip points down)")
    if abs(abs(a.x) - abs(b.x)) > CLEAR * L:
        return abs(b.x) < abs(a.x), "world", rpt_("root at the end nearer the middle (the tip points out)")
    return False, "none", ""
