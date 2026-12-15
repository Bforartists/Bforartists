# SPDX-License-Identifier: GPL-2.0-or-later
"""Review (module of H4 and H10): a trial fix of the cut leg's rest offset, by monkeypatching refit.find_aligned / refit.align_pass (the builder's files are not changed). The aligned-bone pass
is extended from "Copy Transforms with coincident heads" to the rest relations world/pose-space constraints rely on:
  orient  Copy Rotation / Copy Transforms (target space World or Pose) whose owner and target had the same orientation at rest: the owner takes the target's orientation
  aim     Damped Track / Stretch To / IK whose owner's Y pointed at the target point at rest: the owner is turned to point at it again (Stretch To: its tail goes onto the point
          when it was on it at rest)
Module: install() puts the two functions in place. Same side only (names are not flipped in this trial)."""
import sys, os, math, runpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rc
from mathutils import Vector
from bfa_rigging import refit

TOL_DEG = 0.5
REL = {}
SPACES = ('WORLD', 'POSE')


def _ang(a, b):
    return Vector(a).angle(Vector(b), 0.0)


def find_rel(src, bones, names):
    REL.clear()
    first = {}
    for b in bones:
        sp = src.pose.bones.get(b.name)
        if sp is None:
            continue
        rels = []
        for con in sp.constraints:
            st = getattr(con, "subtarget", "")
            if con.mute or con.influence < 1e-3 or getattr(con, "target", None) not in (src, None) or st not in names or st == b.name:
                continue
            t = src.data.bones[st]
            mo, mt = b.matrix_local.to_3x3(), t.matrix_local.to_3x3()
            same_rot = _ang(mo.col[1], mt.col[1]) < math.radians(TOL_DEG) and _ang(mo.col[2], mt.col[2]) < math.radians(TOL_DEG)
            L = max(b.length, 1e-9)
            if con.type in ('COPY_TRANSFORMS', 'COPY_ROTATION') and con.target_space in SPACES and con.owner_space in SPACES and same_rot:
                if con.type == 'COPY_TRANSFORMS' and (Vector(b.head_local) - Vector(t.head_local)).length < 1e-4 * max(L, 1.0) and con.influence > 0.999:
                    rels.append(("align", st))
                else:
                    rels.append(("orient", st))
            elif con.type in ('DAMPED_TRACK', 'STRETCH_TO', 'IK'):
                ht = getattr(con, "head_tail", 0.0) if con.type != 'IK' else 0.0
                tp = Vector(t.head_local).lerp(Vector(t.tail_local), ht)
                d = tp - Vector(b.head_local)
                if d.length > 1e-6 and _ang(mo.col[1], d) < math.radians(TOL_DEG):
                    rels.append(("aim", st, ht, (Vector(b.tail_local) - tp).length < 1e-4 * max(L, 1.0)))
        if rels:
            REL[b.name] = rels
            first[b.name] = rels[0][1]
    return first


def rel_pass(place, aligned, lens_src):
    done, n = set(), [0]

    def resolve(o, seen=()):
        if o in done or o in seen or o not in place:
            return
        for r in REL.get(o, ()):
            resolve(r[1], seen + (o,))
        for r in REL.get(o, ()):
            t = r[1]
            if t not in place:
                continue
            ho, to, zo = place[o]
            ht_, tt, zt = place[t]
            Lo = (to - ho).length
            dt = tt - ht_
            if r[0] == "align" and dt.length > 1e-9:
                place[o] = [ht_.copy(), ht_ + dt.normalized() * Lo, zt.copy() if zt is not None else zo]
            elif r[0] == "orient" and dt.length > 1e-9:
                place[o] = [ho, ho + dt.normalized() * Lo, zt.copy() if zt is not None else zo]
            elif r[0] == "aim":
                tp = ht_.lerp(tt, r[2])
                d = tp - ho
                if d.length < 1e-9:
                    continue
                tail = tp.copy() if r[3] else ho + d.normalized() * Lo
                y = (tail - ho).normalized()
                z = zo
                if z is not None:
                    z = z - y * z.dot(y)
                    z = z.normalized() if z.length > 1e-9 else zo
                place[o] = [ho, tail, z]
            n[0] += 1
        done.add(o)
    for o in list(REL):
        resolve(o)
    return n[0]




def install():
    refit.find_aligned = find_rel
    refit.align_pass = rel_pass
