"""Guess the rig description (note anim-rig-08) of an armature that was not made by Bforartists. #7179.

A guess is a proposal: per limb the FK controls, the IK control, the pole (or swivel) control, the switch property and
the value that means IK, a confidence and the evidence in plain words. write_description() stores a confirmed guess.

How it knows: structure first (IK constraints, drivers on constraints, deform bones), then it tries things (move a
control, see which skin bones follow, at both switch values). Bone names are never used to find a bone; they only
break an exact tie, and left/right comes from the rest position.

It must never: leave the pose or a switch changed after probing, save the file, run a script stored in the file, or
write a description by itself (only write_description does, when asked).
"""
import math
import random
import re

import bpy
import bfa_rig_ops
from mathutils import Matrix, Vector

from bfa_rig_ops import set_matrix          # one way to put a control somewhere, shared with the snap operators

RAW = ("location", "scale", "rotation_quaternion", "rotation_euler", "rotation_axis_angle")
PROBE_ANGLE = math.radians(20)
_PROP = re.compile(r'^pose\.bones\["(.+?)"\]\["(.+?)"\]$')
_CON = re.compile(r'^pose\.bones\["(.+?)"\]\.constraints\["(.+?)"\]\.(.*)$')


def qangle(a, b):
    ang = a.rotation_difference(b).angle
    return math.degrees(min(ang, 2 * math.pi - ang))


def upd(rig):
    rig.update_tag()                # a custom property written from Python does not tag the object
    bpy.context.view_layer.update()


class Probe:
    """reads one armature and moves its controls; snapshot/restore keeps the artist's pose"""

    def __init__(self, rig):
        self.rig, self.arm = rig, rig.data
        self.pb = rig.pose.bones
        meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
        groups = {g.name for o in meshes for g in o.vertex_groups}
        self.deforms = [b.name for b in self.arm.bones if b.use_deform and (not groups or b.name in groups)]
        self.rest = {b.name: b.matrix_local.copy() for b in self.arm.bones}
        self.head = {b.name: b.head_local.copy() for b in self.arm.bones}
        self.tail = {b.name: b.tail_local.copy() for b in self.arm.bones}
        self.depth = {b.name: len(b.parent_recursive) for b in self.arm.bones}
        self.controls = [b.name for b in self.arm.bones if self._is_control(b)]
        self._read_drivers()

    def _is_control(self, b):
        if b.use_deform or b.hide:
            return False
        if self.pb[b.name].custom_shape:
            return True
        return any(c.is_visible_effectively for c in b.collections) if b.collections else True

    def _read_drivers(self):
        """constraint drivers: which custom property drives which constraint, and which drivers are dead"""
        self.prop_drives = {}       # (bone, prop) -> set of (owner bone, constraint name, driven field)
        self.dead = {}              # owner bone -> list of unreadable variable paths
        self.elsewhere = {}         # REVIEW 7179: owner bone -> switch paths not on a bone (object, armature data, other rig)
        ad = self.rig.animation_data
        for f in (ad.drivers if ad else []):
            m = _CON.match(f.data_path)
            if not m:
                continue
            owner, con, field = m.groups()
            if owner not in self.pb or con not in self.pb[owner].constraints:
                continue
            for var in f.driver.variables:
                for t in var.targets:
                    pm = _PROP.match(t.data_path or "")
                    if pm and t.id == self.rig:
                        self.prop_drives.setdefault(pm.groups(), set()).add((owner, con, field))
                    elif t.id and (t.data_path or "").endswith(']') and field in {"influence", "mute", "enabled"}:
                        self.elsewhere.setdefault(owner, []).append(t.data_path)
            if not f.driver.is_valid:
                self.dead.setdefault(owner, []).extend(t.data_path for v in f.driver.variables for t in v.targets)

    # -- state ------------------------------------------------------------------------------
    def snapshot(self):
        self.saved_basis = {p.name: p.matrix_basis.copy() for p in self.pb}
        self.saved_props = {k: self.pb[k[0]][k[1]] for k in self.prop_drives
                            if k[0] in self.pb and isinstance(self.pb[k[0]].get(k[1]), (int, float))}

    def store_raw(self):
        """REVIEW 7179: the channels as typed. matrix_basis alone turns an Euler of 400 degrees into 40"""
        self.raw = {(p.name, c): getattr(p, c).copy() if hasattr(getattr(p, c), "copy") else tuple(getattr(p, c)) for p in self.pb for c in RAW}

    def put_raw(self):
        for (n, c), v in self.raw.items():
            setattr(self.pb[n], c, v)
        upd(self.rig)

    def restore(self):
        for n, m in self.saved_basis.items():
            self.pb[n].matrix_basis = m
        for (b, p), v in self.saved_props.items():
            self.pb[b][p] = v
        upd(self.rig)

    def set_prop(self, key, value):
        cur = self.pb[key[0]][key[1]]
        self.pb[key[0]][key[1]] = type(cur)(value)
        upd(self.rig)

    def state(self, names):
        out = {}
        for n in names:
            p = self.pb[n]
            out[n] = (p.head.copy(), p.tail.copy(), p.matrix.to_quaternion())
        return out

    def nudge(self, ctl, watch, move=None, turn=None):
        """move or turn one control (armature space), read how far each watched bone went, put it back.
        returns {bone: (head distance, head vector, degrees)}"""
        p = self.pb[ctl]
        upd(self.rig)
        keep = p.matrix_basis.copy()
        before = self.state(watch)
        M = p.matrix.copy()
        if move is not None:
            wanted = Matrix.Translation(move) @ M
        else:
            h = M.translation
            wanted = Matrix.Translation(h) @ Matrix.Rotation(PROBE_ANGLE, 4, turn) @ Matrix.Translation(-h) @ M
        set_matrix(self.rig, p, wanted)
        upd(self.rig)
        after = self.state(watch)
        p.matrix_basis = keep
        upd(self.rig)
        return {n: ((after[n][0] - before[n][0]).length, after[n][0] - before[n][0], qangle(before[n][2], after[n][2])) for n in watch}


# ----------------------------------------------------------------------------------------------
# step 1: the IK solvers
# ----------------------------------------------------------------------------------------------
def ik_groups(P):
    """IK constraints merged by where their chain joints sit at rest (several rigs stack two solvers on one limb)"""
    groups = {}
    for p in P.pb:
        for c in p.constraints:
            if c.type != 'IK' or c.target != P.rig or not c.subtarget:
                continue
            chain = [p.name]
            b = p.bone
            while b.parent and (c.chain_count == 0 or len(chain) < c.chain_count):
                b = b.parent
                chain.insert(0, b.name)
            if len(chain) < 2:
                continue
            joints = [P.head[n] for n in chain] + [P.tail[chain[-1]]]
            key = tuple(tuple(round(x, 2) for x in j) for j in joints)
            g = groups.setdefault(key, {"chain": chain, "joints": joints, "cons": []})
            g["cons"].append((p.name, c.name, c.subtarget, c.pole_subtarget if c.pole_target == P.rig else ""))
    # longest first, so that limbs are listed before fingers
    out = list(groups.values())
    for g in out:
        g["length"] = sum((g["joints"][i + 1] - g["joints"][i]).length for i in range(len(g["joints"]) - 1))
    return sorted(out, key=lambda g: -g["length"])


_SIDE = re.compile(r'(?:^|[._\- ])(l|r|left|right)(?=$|[._\- ])|(left|right)', re.I)


def side_from_name(name):
    """the one place a name is read: left/right. A rig piece standing off centre makes position alone lie"""
    m = _SIDE.findall(name)
    if not m:
        return None
    word = (m[-1][0] or m[-1][1]).lower()
    return "left" if word.startswith("l") else "right"


def label(g, longest, rig_height, ground):
    """plain words from rest positions; left/right from the name when it says so"""
    root, tip = g["joints"][0], g["joints"][-1]
    d = tip - root
    side = side_from_name(g["chain"][0]) or ("left" if root.x > 0.02 * rig_height else "right" if root.x < -0.02 * rig_height else "middle")
    if g["length"] < 0.35 * longest:
        kind = "small chain (finger, tongue...)"
    elif side == "middle":
        kind = "chain (tail, spine, neck)"      # REVIEW 7179: a tail with IK was called "leg", a spine "arm"
    elif root.z > tip.z and tip.z - ground < 0.3 * rig_height and abs(d.z) > abs(d.x):     # a leg ends near the floor
        kind = "leg"
    else:
        kind = "arm"
    return kind, side


def nearest(P, names, point, limit):
    c = [n for n in names if (P.head[n] - point).length <= limit]
    return sorted(c, key=lambda n: ((P.head[n] - point).length, P.depth[n], n))


def limb_frame(g):
    """bend normal and root->tip axis of the chain at rest"""
    j = g["joints"]
    u, v = j[1] - j[0], j[2] - j[1]
    n = u.cross(v)
    if n.length < 1e-6:
        n = u.cross(Vector((0, 1, 0)))
        if n.length < 1e-6:
            n = u.cross(Vector((1, 0, 0)))
    return n.normalized(), (j[-1] - j[0]).normalized()


# ----------------------------------------------------------------------------------------------
# step 2: trying things
# ----------------------------------------------------------------------------------------------
def find_ik_control(P, g, end, values, states):
    """controls whose translation carries the end of the limb. values: {state key: setter}. Returns (ctl, {state: moved ratio})"""
    L = g["length"]
    tip = g["joints"][-1]
    delta = 0.08 * L
    move = -(tip - g["joints"][0]).normalized() * delta
    cand = [c for c in P.controls if (P.head[c] - tip).length < 0.45 * L or (P.head[c] - g["joints"][-1]).length < 0.6 * L and P.head[c].z <= tip.z]
    res = {c: {} for c in cand}
    for st in states:
        values(st)
        for c in cand:
            res[c][st] = P.nudge(c, [end], move=move)[end][0] / delta
    return res


def find_switch(P, g, end):
    """a property that turns the effect of some control on the end of the limb on and off"""
    L = g["length"]
    near = set()
    for key, driven in P.prop_drives.items():
        if not isinstance(P.pb[key[0]].get(key[1]), (int, float)):
            continue
        for owner, _con, _field in driven:
            if any((P.head[owner] - j).length < 0.2 * L for j in g["joints"]) and P.pb[owner].bone.length > 0.15 * L:
                near.add(key)
    hits = []
    for key in sorted(near):
        res = find_ik_control(P, g, end, lambda v: P.set_prop(key, v), (0.0, 1.0))
        P.restore()
        for c, r in res.items():
            for ik in (0.0, 1.0):
                if 0.7 < r[ik] < 1.3 and r[1.0 - ik] < 0.1:
                    hits.append((key, ik, c, abs(r[ik] - 1.0)))
    return near, hits


def rank_ik(P, g, end, hits):
    """among controls that carry the end: it should also turn the end, and sit close to it"""
    tip = g["joints"][-1]
    normal, _axis = limb_frame(g)
    scored = []
    for key, ik, c, off in hits:
        P.set_prop(key, ik)
        turned = P.nudge(c, [end], turn=normal)[end][2]
        turns = abs(turned - 20) < 5
        scored.append(((not turns, round(off, 1), round((P.head[c] - tip).length, 3), not P.pb[c].custom_shape, P.depth[c], c), key, ik, c, turns))
        P.restore()
    scored.sort(key=lambda s: s[0])
    if not scored:
        return None
    best = scored[0]
    for above in P.arm.bones[best[3]].parent_recursive:     # heel and spin controls sit under the control the artist grabs
        for s in scored:
            if s[3] == above.name and s[1:3] == best[1:3] and s[4] == best[4] and (P.pb[s[3]].custom_shape or not P.pb[best[3]].custom_shape):
                best = s
    return best


def find_fk_controls(P, g, D, key, ik, only=None, skip=()):
    """per joint: a control that turns this joint in FK, leaves the joint above alone, and does nothing in IK"""
    normal, _axis = limb_frame(g)
    L = g["length"]
    out = {}
    for k, d in enumerate(D):
        if only is not None and k != only:
            continue
        joint = P.head[d]
        cand = [c for c in P.controls if c not in skip and (P.head[c] - joint).length < 0.2 * L]
        watch = [d] + ([D[k - 1]] if k else [])
        good = []
        for c in cand:
            P.set_prop(key, 1.0 - ik)
            r = P.nudge(c, watch, turn=normal)
            if not (14 < r[d][2] < 26 and r[d][0] < 0.01 * L):
                continue
            if k and (r[D[k - 1]][2] > 1.0 or r[D[k - 1]][0] > 0.005 * L):
                continue
            P.set_prop(key, ik)
            if P.nudge(c, [d], turn=normal)[d][2] > 2.0:
                continue
            good.append(((round(abs(r[d][2] - 20)), round((P.head[c] - joint).length, 3), not P.pb[c].custom_shape, -P.depth[c], c), c))
        P.restore()
        if good:
            out[k] = sorted(good)[0][1]
    return out


def find_ik_extra(P, g, D, key, ik, first, skip):
    """joints past the IK end (toe): the control that turns them while IK is on and does nothing in FK"""
    out = {}
    for k in range(first, len(D)):
        got = find_fk_controls(P, g, D[:k + 1], key, 1.0 - ik, only=k, skip=skip)
        if k in got:
            out[k] = got[k]
    return out


def find_pole(P, g, D, key, ik, ikctl):
    """('pole', control) when moving it bends the middle joint in IK, else ('swivel', control), else (None, None)"""
    L = g["length"]
    P.set_prop(key, ik)
    # bend the limb first: neither a pole nor a swivel can show much on a nearly straight limb
    keep = P.pb[ikctl].matrix_basis.copy()
    set_matrix(P.rig, P.pb[ikctl], Matrix.Translation(-(g["joints"][-1] - g["joints"][0]).normalized() * 0.15 * L) @ P.pb[ikctl].matrix)
    upd(P.rig)
    try:
        return _find_pole(P, g, D, key, ik, ikctl)
    finally:
        P.pb[ikctl].matrix_basis = keep
        P.restore()


def _find_pole(P, g, D, key, ik, ikctl):
    normal, axis = limb_frame(g)
    L = g["length"]
    mid, end = D[1], D[-1] if len(D) < 4 else D[-2]
    for _o, _c, _t, pole in g["cons"]:
        if not pole:
            continue
        order = [pole] + sorted((c for c in P.controls if c != pole and (P.head[c] - P.head[pole]).length < 0.05 * L), key=lambda c: (P.depth[c], c))
        for c in order:
            if c not in P.controls:
                continue
            if P.nudge(c, [mid], move=normal * 0.3 * L)[mid][0] > 0.01 * L:
                return "pole", c
    good = []
    for c in P.controls:
        if c == ikctl or min((P.head[c] - j).length for j in g["joints"]) > 0.3 * L:
            continue
        P.set_prop(key, ik)
        # a slight bend first: a swivel cannot show on a straight limb
        r = P.nudge(c, [mid, end], turn=axis)
        if r[mid][0] > 0.005 * L and r[end][0] < 0.004 * L:
            P.set_prop(key, 1.0 - ik)
            if P.nudge(c, [mid], turn=axis)[mid][0] < 0.002 * L:
                good.append(((round((P.head[c] - g["joints"][0]).length, 3), not P.pb[c].custom_shape, -P.depth[c], c), c))
    P.set_prop(key, ik)
    return ("swivel", sorted(good)[0][1]) if good else (None, None)


def result_bones(P, g, D, key):
    """the bones the switch blends (the skin follows them): the best source to copy a pose from"""
    L = g["length"]
    # REVIEW 7179: a bone whose IK the switch turns on and off is part of a solver, not the blended bone. Auto-Rig Pro's
    # animal legs have such a helper at the knee; reading the knee from it broke all four legs
    owners = {o for o, c, _f in P.prop_drives[key] if P.pb[o].constraints[c].type != 'IK'}
    out = {}
    for k, d in enumerate(D):
        along = (P.tail[d] - P.head[d]).normalized()
        c = [o for o in owners if (P.head[o] - P.head[d]).length < 0.03 * L and (P.tail[o] - P.head[o]).normalized().dot(along) > 0.9]
        seg = (P.head[D[k + 1]] - P.head[d]).length if k + 1 < len(D) else (P.tail[d] - P.head[d]).length
        out[k] = sorted(c, key=lambda o: (round(abs((P.tail[o] - P.head[o]).length - seg) / L, 2), P.depth[o], o))[0] if c else d
    return out


def dead_switch(P, g):
    L = g["length"]
    paths = [p for o, ps in P.dead.items() if any((P.head[o] - j).length < 0.1 * L for j in g["joints"]) and P.pb[o].bone.length > 0.15 * L for p in ps]
    return sorted(set(paths))


# ----------------------------------------------------------------------------------------------
# one limb
# ----------------------------------------------------------------------------------------------
def guess_limb(P, g, kind, side):
    L = g["length"]
    limb = {"kind": kind, "side": side, "length_m": round(L, 3), "solver_chain": g["chain"], "evidence": [], "status": "", "message": "", "confidence": 0.0}
    ev = limb["evidence"]
    ev.append("an IK solver with %d bones sits here (%d solver constraint(s))" % (len(g["chain"]), len(g["cons"])))
    name = "%s %s" % (side, kind) if side != "middle" else kind

    def refuse(status, message):
        limb["status"], limb["message"] = status, message
        return limb

    D = []
    for j in g["joints"]:
        n = nearest(P, P.deforms, j, 0.12 * L)
        D.append(n[0] if n else None)
    if D[-1] is None or D[0] is None or D[1] is None:
        return refuse("no skin", "The IK chain on the %s moves no skin bone of its own, so it was left out." % name)
    D = [d for i, d in enumerate(D) if d is not None and d not in D[:i]]
    limb["deform"] = D
    end = D[-1]

    near, hits = find_switch(P, g, end)
    best = rank_ik(P, g, end, hits)
    if best is None:
        dead = dead_switch(P, g)
        if dead:
            limb["dead_paths"] = dead[:4]
            return refuse("switch needs add-on", "The switch of the %s lives in settings of an add-on that is not running, so this rig has nothing to switch here." % name)
        if any((P.head[o] - j).length < 0.1 * L for o in P.elsewhere for j in g["joints"]) and not near:
            return refuse("switch elsewhere", "The %s has a switch, but it is not stored on a bone of this rig. The buttons cannot use it yet." % name)
        res = find_ik_control(P, g, end, lambda v: None, (0,))
        P.restore()
        carry = [c for c, r in res.items() if 0.7 < r[0] < 1.3]
        if carry and not near:
            return refuse("IK only", "The %s has IK, but no switch between IK and FK was found, so there is nothing to switch." % name)
        if carry:
            return refuse("no switch found", "The %s has IK, but no property turns it on and off with the values 0 and 1." % name)
        return refuse("IK not usable", "The %s has IK, but no control that moves it was found, so nothing is offered." % name)

    _score, key, ik, ikctl, turns = best
    limb.update({"switch_bone": key[0], "switch_prop": key[1], "ik_value": ik, "fk_value": 1.0 - ik, "ik_control": ikctl})
    ev.append('setting the property "%s" on "%s" to %g lets "%s" carry the end of the limb; at %g it does nothing' % (key[1], key[0], ik, ikctl, 1.0 - ik))
    if turns:
        ev.append("turning that control also turns the end skin bone by the same amount")

    # a joint beyond the solver chain (paw of an animal leg): the next skin bones down the line with their own FK control
    extra = [n for n in P.deforms if n not in D and (P.head[n] - P.tail[end]).length < 0.04 * L and (P.tail[n] - P.head[n]).length > 0.1 * L]
    D_all = D + sorted(extra, key=lambda n: (P.depth[n], n))[:1]
    fk = find_fk_controls(P, g, D_all, key, ik)
    if any(k not in fk for k in range(len(D))):     # a skin bone that only partly follows: test the blended bone instead
        blended = result_bones(P, g, D_all, key)
        for k, c in find_fk_controls(P, g, [blended[i] for i in range(len(D_all))], key, ik).items():
            fk.setdefault(k, c)
    if len(D_all) > len(D) and len(D_all) - 1 not in fk:
        D_all = D
    limb["deform"] = D_all
    limb["fk_controls"] = [fk.get(k) for k in range(len(D_all))]
    missing = [k for k in range(len(D)) if k not in fk]
    if missing:
        return refuse("FK incomplete", "The %s has IK and a switch, but no FK control was found for joint %s, so nothing is offered." % (name, ", ".join(str(k + 1) for k in missing)))
    ev.append("FK: turning %s turns its own joint only, and does nothing while IK is on" % ", ".join('"%s"' % fk[k] for k in sorted(fk)))
    role, pole = find_pole(P, g, D_all, key, ik, ikctl)
    limb["pole_role"], limb["pole_control"] = role, pole
    if role == "pole":
        ev.append('moving "%s" (the solver\'s pole) bends the middle joint' % pole)
    elif role == "swivel":
        ev.append('the solver\'s pole is off; turning "%s" swings the middle joint round without moving the end' % pole)
    else:
        ev.append("no control was found that aims the elbow or knee")
    extra_ik = find_ik_extra(P, g, D_all, key, ik, 3, set(fk.values()) | {ikctl, pole})
    limb["ik_extra"] = {str(k): v for k, v in extra_ik.items()}
    res_b = result_bones(P, g, D_all, key)
    limb["result"] = [res_b[k] for k in range(len(D_all))]

    stretch = max(P.pb[n].ik_stretch for n in g["chain"])
    limb["solver_stretch"] = round(stretch, 3)
    if stretch > 0:
        ev.append("warning: the solver bones may stretch or squash (IK stretch %g), so IK may not reach an FK pose exactly" % stretch)
    conf = 0.55 + (0.2 if turns else 0) + (0.2 if role == "pole" else 0.15 if role else 0) - (0.1 if len(g["joints"]) > 3 else 0)
    if len(D) < 3:
        conf -= 0.2
        ev.append("only %d skin joints on this chain" % len(D))
    if len(g["chain"]) > 2:         # REVIEW 7179: many bends reach one spot, so IK may bend a tail unlike FK (65 mm measured)
        conf = min(conf, 0.45)
    limb["confidence"] = round(conf, 2)
    limb["status"] = "guessed"
    limb["message"] = "Found a switchable %s." % name
    return limb


# ----------------------------------------------------------------------------------------------
# the whole rig
# ----------------------------------------------------------------------------------------------
def quiet_meshes(rig):
    """only bones are read while probing: switch the skin deformation off, or a dense mesh makes every try slow.
    Returns a function that switches it back on"""
    mods = [m for o in bpy.data.objects if o.type == 'MESH' for m in o.modifiers if m.show_viewport]
    for m in mods:
        m.show_viewport = False

    def back():
        for m in mods:
            m.show_viewport = True
    return back


def one_per_limb(limbs):
    """several solvers on one limb (helpers, stretch copies) give several rows: keep the one that works best"""
    order = sorted(range(len(limbs)), key=lambda i: (limbs[i]["status"] != "guessed", -limbs[i]["confidence"], -limbs[i]["length_m"], i))
    kept, taken = [], []
    for i in order:
        l = limbs[i]
        bones = set(l.get("deform") or []) or set(l["solver_chain"])
        dead = l["status"] == "no skin" and any(abs(l["root"][k] - o["root"][k]) < 0.05 for o in kept for k in (0,)) and \
            any(sum((a - b) ** 2 for a, b in zip(l["root"], o["root"])) < (0.1 * o["length_m"]) ** 2 for o in kept)
        if dead or any(len(bones & t) >= 2 for t in taken):
            continue
        kept.append(l)
        taken.append(bones)
    return [l for l in limbs if l in kept]


def remove_description(arm):
    for c in [c for c in arm.collections_all if c.get("bfa_rig_made")]:
        arm.collections.remove(c)
    for owner in [arm] + list(arm.bones):
        for k in [k for k in owner.keys() if k.startswith("bfa_rig_")]:
            del owner[k]


def self_check(P, out, n):
    """try the snap with the guess before offering it: one bent FK pose into IK, one pulled IK pose into FK.
    Returns the worst skin miss as a percentage of the limb length"""
    rig, limb = P.rig, out["limbs"][n]
    if "bfa_rig_version" in rig.data:
        return None                 # never touch a description that is already there
    parts = write_description(rig, out, {n})
    try:
        d = bfa_rig_ops.Desc(rig)
        part = next(c for c in rig.data.collections_all if c.name == parts[0])
        D, L = limb["deform"], limb["length_m"]
        root, tip = P.head[limb["solver_chain"][0]], P.tail[limb["solver_chain"][-1]]
        normal = limb_frame({"joints": [P.head[b] for b in limb["solver_chain"]] + [tip]})[0]
        key = (limb["switch_bone"], limb["switch_prop"])

        def turn(name, deg, axis=normal):
            upd(rig)
            M = P.pb[name].matrix.copy()
            h = M.translation
            set_matrix(rig, P.pb[name], Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ M)

        def miss(value_from, value_to, snap):
            # REVIEW 7179: a switch that does nothing to this limb scores a perfect 0, so make sure the two sides differ first
            P.set_prop(key, value_to)
            other = P.state(limb["deform"])
            P.set_prop(key, value_from)
            here = P.state(limb["deform"])
            if max((here[b][1] - other[b][1]).length for b in here) < 0.05 * L:
                return 100.0
            want = P.state(P.deforms)       # every skin bone: a paw past the solver's end must not slip through
            snap(bpy.context, d, part, key=False)      # 7179-merge: a guess never writes keys
            P.set_prop(key, value_to)
            got = P.state(P.deforms)
            return max(max((want[b][0] - got[b][0]).length, (want[b][1] - got[b][1]).length) for b in P.deforms) / L * 100

        P.set_prop(key, limb["fk_value"])
        turn(limb["fk_controls"][0], 25)
        turn(limb["fk_controls"][1], 35)
        if len(limb["fk_controls"]) > 2 and limb["fk_controls"][2]:
            turn(limb["fk_controls"][2], 20)        # the end too: an extra leg segment only shows its trouble then
        # REVIEW 7179: also swing the bent limb out of its plane, or a missing or wrong pole is never noticed
        turn(limb["fk_controls"][0], 60, (tip - root).normalized())
        worst = miss(limb["fk_value"], limb["ik_value"], bfa_rig_ops.do_snap_fk_to_ik)
        P.restore()
        P.set_prop(key, limb["ik_value"])
        upd(rig)
        set_matrix(rig, P.pb[limb["ik_control"]], Matrix.Translation(-(tip - root).normalized() * 0.2 * L) @ P.pb[limb["ik_control"]].matrix)
        return round(max(worst, miss(limb["ik_value"], limb["fk_value"], bfa_rig_ops.do_snap_ik_to_fk)), 2)
    finally:
        remove_description(rig.data)
        P.restore()


def guess(rig):
    """REVIEW 7179: everything the guess must put back, in one place. With auto-key on, the test snap wrote 72 to 104
    animation curves into the rig; a posed torso made it refuse good arms, so it now looks at the rest pose"""
    ts = bpy.context.scene.tool_settings
    auto, position = ts.use_keyframe_insert_auto, rig.data.pose_position
    ts.use_keyframe_insert_auto, rig.data.pose_position = False, 'POSE'
    wake = quiet_meshes(rig)
    P = Probe(rig)
    P.store_raw()
    try:
        for p in P.pb:
            p.matrix_basis = Matrix()
        upd(rig)
        P.snapshot()
        return _guess(rig, P)
    finally:
        P.put_raw()
        wake()
        ts.use_keyframe_insert_auto, rig.data.pose_position = auto, position
        upd(rig)


def aims_outside(rig):
    """REVIEW 7179: IK whose target is another object (an empty): it exists, but these buttons cannot use it"""
    return any(c.type == 'IK' and c.target and c.target != rig for p in rig.pose.bones for c in p.constraints)


def say_place(limbs):
    """REVIEW 7179: two legs on one side: tell front from back (a character faces -Y)"""
    for side in ("left", "right"):
        legs = sorted((l for l in limbs if l["side"] == side and l["kind"] == "leg"), key=lambda l: l["root"][1])
        for l, place in zip(legs, ("front", "back")) if len(legs) == 2 else ():
            l["place"] = place
            l["message"] = l["message"].replace("%s leg" % side, "%s %s leg" % (side, place))


def limb_name(l):
    return " ".join(w for w in (l["side"].replace("middle", ""), l.get("place", ""), l["kind"].split(" (")[0]) if w)


def _guess(rig, P):
    """returns {"limbs": [...], "messages": [...]}"""
    random.seed(7179)
    groups = ik_groups(P)
    out = {"rig": rig.name, "limbs": [], "messages": []}
    try:
        if groups:
            zs = [v.z for n in (P.deforms or P.head) for v in (P.head[n], P.tail[n])]   # controls may stick out below
            height = max(zs) - min(zs)
            longest = groups[0]["length"]
            for g in groups:
                kind, side = label(g, longest, height, min(zs))
                limb = guess_limb(P, g, kind, side)
                limb["root"] = list(g["joints"][0])
                out["limbs"].append(limb)
                P.restore()
    finally:
        P.restore()
    out["limbs"] = one_per_limb(out["limbs"])
    for n, limb in enumerate(out["limbs"]):
        if limb["status"] != "guessed":
            continue
        miss = self_check(P, out, n)
        limb["self_check_pct"] = miss
        if miss is None:
            continue
        name = ("%s %s" % (limb["side"], limb["kind"])).replace("middle ", "")
        if miss > 10:
            limb["status"], limb["confidence"] = "snap unreliable", 0.2
            limb["message"] = "The controls of the %s were found, but a test snap misses by %d%% of its length. It is not offered." % (name, round(miss))
            if bone_above_swings(P, limb):
                limb["message"] = "On the %s, IK also swings the bone above it and FK does not, so a snap would miss by %d%% of its length. It is not offered." % (name, round(miss))
        elif miss > 0.5:
            limb["message"] = "Found a switchable %s. A test snap is off by %.1f%% of its length." % (name, miss)
            limb["confidence"] = min(limb["confidence"], 0.8)      # REVIEW 7179: not "sure" when the test was off
    say_place(out["limbs"])
    for limb in out["limbs"]:       # REVIEW 7179: one switch for two limbs: the other limb jumps (206 mm), so do not tick it
        twins = [o for o in out["limbs"] if o is not limb and o["status"] == limb["status"] == "guessed" and
                 (o["switch_bone"], o["switch_prop"]) == (limb["switch_bone"], limb["switch_prop"])]
        if twins:
            limb["shares_switch"], limb["confidence"] = " and the ".join(limb_name(o) for o in twins), 0.4
    big = [l for l in out["limbs"] if not l["kind"].startswith("small")]
    usable = [l for l in out["limbs"] if l["status"] == "guessed"]
    if not groups and aims_outside(rig):
        out["messages"].append("The IK of this rig aims at objects outside the armature. The buttons cannot use that yet.")
        return out
    if not groups:
        out["messages"].append("This rig has no IK at all, only direct (FK) controls, so there is nothing to switch.")
    elif not usable:
        if big and all(l["status"] == "IK only" for l in big):
            out["messages"].append("No switch between IK and FK was found on the %ss of this rig, so there is nothing to switch." % "/".join(sorted({l["kind"].split(" (")[0] for l in big})))
        elif big and all(l["status"] == "switch needs add-on" for l in big):
            out["messages"].append("The IK/FK switches of this rig belong to an add-on that is not running. Nothing can be switched here.")
        else:
            out["messages"].append("No arm or leg with a working IK/FK switch was found. The rows below say why.")
    else:
        out["messages"].append("%d limb(s) can be switched. Please check them and confirm." % len(usable))
    if not big:
        out["messages"].append("No arm or leg was found, only small chains such as fingers.")
    return out


# ----------------------------------------------------------------------------------------------
# writing the confirmed guess, in the description format
# ----------------------------------------------------------------------------------------------
JOINTS = {"arm": ["shoulder", "elbow", "wrist", "joint4"], "leg": ["thigh", "knee", "ankle", "toe"]}


def bone_above_swings(P, limb):
    """REVIEW 7179: does the IK also turn a bone above the limb (the third bone of an animal leg)? FK has no control for it"""
    key = (limb["switch_bone"], limb["switch_prop"])
    above = [b.name for b in P.arm.bones[limb["result"][0]].parent_recursive]
    P.set_prop(key, limb["ik_value"])
    moved = P.nudge(limb["ik_control"], above, move=Vector((0, 0, 0.2 * limb["length_m"]))) if above else {}
    P.restore()
    return any(m[2] > 2.0 for m in moved.values())


def names_missing(rig, proposal, use):
    """REVIEW 7179: bones of the ticked limbs that are gone or renamed since the guess"""
    names = set()
    for n in use:
        l = proposal["limbs"][n]
        names |= {l["switch_bone"], l["ik_control"], l["pole_control"], *l["fk_controls"], *l["deform"], *l["result"], *l["ik_extra"].values()}
    return sorted(n for n in names if n and n not in rig.data.bones)


def write_description(rig, proposal, use=None):
    """store the limbs the artist ticked. use: indices into proposal["limbs"], default all guessed ones"""
    arm = rig.data
    used_ids = {int(b["bfa_rig_id"]) for b in arm.bones if "bfa_rig_id" in b}

    def new_id():
        while True:
            i = random.randint(1, 2147483647)
            if i not in used_ids:
                used_ids.add(i)
                return i

    def bid(name):
        b = arm.bones[name]
        if "bfa_rig_id" not in b:
            b["bfa_rig_id"], b["bfa_rig_id_name"] = new_id(), name
        return int(b["bfa_rig_id"])

    parts = []
    for n, limb in enumerate(proposal["limbs"]):
        if limb["status"] != "guessed" or (use is not None and n not in use):
            continue
        kind = limb["kind"] if limb["kind"] in JOINTS else "tentacle"
        joints = JOINTS.get(kind, ["joint1", "joint2", "joint3", "joint4"])
        col = arm.collections.new("Rig %s %s %d" % (limb["side"], kind, n))
        col.is_visible = False
        col["bfa_rig_id"], col["bfa_rig_id_name"], col["bfa_rig_kind"] = new_id(), col.name, kind
        col["bfa_rig_side"] = {"left": "L", "right": "R"}.get(limb["side"], "C")
        col["bfa_rig_switch_bone"] = bid(limb["switch_bone"])
        col["bfa_rig_switch_path"] = '["%s"]' % limb["switch_prop"]
        # 7179-merge: the IK value in its own field. "reset" is left out: the guess does not know the rig's reset state
        col["bfa_rig_switch_fk"], col["bfa_rig_switch_ik"] = float(limb["fk_value"]), float(limb["ik_value"])
        col["bfa_rig_prov"], col["bfa_rig_conf"], col["bfa_rig_made"] = "guess", float(limb["confidence"]), 1

        def control(name, k, mode, takes, role="joint"):
            b = arm.bones[name]
            bid(name)
            b["bfa_rig_part"], b["bfa_rig_index"], b["bfa_rig_joint"] = col["bfa_rig_id"], k, joints[k]
            b["bfa_rig_mode"], b["bfa_rig_takes"], b["bfa_rig_role"] = mode, takes, role
            b["bfa_rig_deform"] = bid(limb["deform"][k])
            # 7179-guess: optional field, not in the note yet: the bone the switch blends, to copy the pose from
            b["bfa_rig_result"] = bid(limb["result"][k])
            b["bfa_rig_prov"] = "guess"

        for k, name in enumerate(limb["fk_controls"]):
            if name:
                control(name, k, "fk", "rot")
        end = 2 if len(limb["deform"]) > 2 else len(limb["deform"]) - 1
        control(limb["ik_control"], end, "ik", "both")
        for k, name in limb.get("ik_extra", {}).items():
            control(name, int(k), "ik", "rot", "extra")
        if limb["pole_control"]:
            control(limb["pole_control"], 1, "ik", "loc" if limb["pole_role"] == "pole" else "rot", limb["pole_role"])
        parts.append(col.name)
    if parts:
        arm["bfa_rig_version"], arm["bfa_rig_prov"], arm["bfa_rig_source"] = 1, "guess", "other"
    return parts
