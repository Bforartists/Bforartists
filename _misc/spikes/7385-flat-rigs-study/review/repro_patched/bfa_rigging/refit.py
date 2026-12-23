# SPDX-License-Identifier: GPL-2.0-or-later
"""Builder (a) of the part contract (#7324): the part's own armature, copied into the target rig and refitted to the joints the drop (or the adjust mode) placed.

THE REFIT RULE (written down in PART_CONTRACT.md, section "Refit"):
  * The part's joints, in order, give a chain of segments. One bend plane per chain: the plane of the first three joints that bend by more than 1 degree (an arm: shoulder, elbow, wrist), else a straight chain uses a stored hint (the direction of the IK pole, else the first bone's roll axis) carried along by the smallest rotation that takes the
    rest axis onto the placed axis. A bent rest chain dropped on a straight placement is carried the same way.
  * Segment k has a frame: origin at its first joint, Y along the segment, X = the plane normal made square to Y, Z = X x Y (so Z points to the side the chain bends to).
  * A point of the part (a bone head, a bone tail, a socket) is stored as coordinates (a, b, c) in the frame of each segment, divided by the segment's length, with a weight per
    segment: a smooth share 1 / (distance to the segment + 2 % of the chain)^4. A point near a joint is shared by both segments, so a bone that spans or sits between two
    segments follows both and nothing jumps when a handle is dragged; a point far from the chain is shared by all of them. At rest the frames are the same, so the part comes
    out exactly as it was made.
  * Placed again, a point is the weighted sum over the segments of origin + length * (a X + b Y + c Z) in the placed frames: bones off the chain (poles, controls, twist bones)
    keep their offset, scaled with the segments next to them.
  * Roll: the bone's Z axis is stored as a unit vector in the same frames (rotation only, no scale) and the roll is made to match it again.
  * The other side of the body: when the part was made on one side and is dropped on the other, the coordinate across the bend plane (a) is negated and names flip L/R.
After the bones: constraints, drivers, custom properties, bone collections, custom shapes (scaled), colours, IK limits survive the copy; distances in constraints (Stretch To rest
length, Limit Distance) are rescaled by the change of the bone's length; every IK constraint with a pole target gets its pole angle fitted again.
"""
import bpy
import re
import json
import math
import time
import random
import copy as _copy
from mathutils import Vector, Matrix, Quaternion

from . import build as build_part
from . import contract as C

BEND_MIN = math.radians(1.0)    # three joints whose two segments turn by less than this are a straight line: no bend plane to read
WEIGHT_EPS = 0.02               # share of the chain length added to each distance before the weights are made
WEIGHT_POWER = 4.0
WEIGHT_MIN = 0.02               # a segment with less than this share is left out
SOCKET_BONE_LENGTH = 0.03       # a socket bone is this share of the part's length long
MIN_BONE = 1e-5                 # no bone is made shorter than this (m): Blender deletes zero length bones
SIDE_TOKEN = re.compile(r"(?P<sep>[._\- ])(?P<c>[LRlr])(?=$|[._\- ]|\d)")
BONE_PROPS = ("use_deform", "inherit_scale", "use_inherit_rotation", "use_local_location", "use_relative_parent", "envelope_distance", "envelope_weight", "use_envelope_multiply",
              "head_radius", "tail_radius", "bbone_segments", "bbone_x", "bbone_z", "bbone_curveinx", "bbone_curveiny", "bbone_curveoutx", "bbone_curveouty", "bbone_rollin",
              "bbone_rollout", "bbone_scalein", "bbone_scaleout", "bbone_easein", "bbone_easeout", "bbone_handle_type_start", "bbone_handle_type_end",
              "bbone_handle_use_scale_start", "bbone_handle_use_scale_end", "bbone_handle_use_ease_start", "bbone_handle_use_ease_end", "use_endroll_as_inroll",
              "bbone_mapping_mode", "hide_select", "hide", "show_wire")
POSE_PROPS = ("rotation_mode", "lock_location", "lock_rotation", "lock_scale", "lock_rotation_w", "lock_rotations_4d", "lock_ik_x", "lock_ik_y", "lock_ik_z", "ik_stretch",
              "use_ik_limit_x", "use_ik_limit_y", "use_ik_limit_z", "ik_min_x", "ik_max_x", "ik_min_y", "ik_max_y", "ik_min_z", "ik_max_z", "use_ik_rotation_control",
              "ik_rotation_weight", "use_custom_shape_bone_size", "custom_shape_wire_width", "custom_shape_translation", "custom_shape_rotation_euler", "custom_shape_scale_xyz",
              "use_transform_at_custom_shape", "custom_shape_transform_name")
SKIP_CON = {"rna_type", "type", "is_override_data", "error_location", "error_rotation", "is_valid", "active", "targets", "pose_bone"}
DRIVER_ERRORS = []              # why a driver could not be copied (the tests and the report read it)
DISTANCE_CONS = {"STRETCH_TO": "rest_length", "LIMIT_DISTANCE": "distance"}


# --------------------------------------------------------------------------------------------- the refit geometry
def _perp(v, ref):
    """v made square to ref (a unit vector); None when v lies along ref"""
    w = v - ref * v.dot(ref)
    return w.normalized() if w.length > 1e-9 else None


PLACED_BEND_REL = 0.05          # a placed bend smaller than this share of the chain's length (the middle joint's distance from the line between its neighbours) that points to the other side than the part's own is not trusted: the part keeps its own bend side


def _bend_dev(P, i):
    """how far joint i is from the line through its two neighbours, as a share of the whole chain's length"""
    L = sum((b - a).length for a, b in zip(P, P[1:]))
    d = P[i + 1] - P[i - 1]
    if L < 1e-9 or d.length < 1e-9:
        return 0.0
    q = P[i] - P[i - 1]
    return (q - d * (q.dot(d) / d.dot(d))).length / L


def chain_normal(P, hint=None, rest_axis=None, rest_normal=None, min_rel=0.0):
    """The bend plane normal of a chain of joint positions P: the plane of the first three joints that bend by more than BEND_MIN (an arm: shoulder, elbow, wrist; a leg: hip,
    knee, ankle), normal = cross(next segment, previous segment). It is the plane the #7179 operators and the IK pole already use for a limb. With `min_rel` (the placed chain)
    a bend under `min_rel` of the chain's length that points to the other side than the carried rest normal is not trusted (the carried normal is used), so a joint put nearly in line does not choose the bend side by a
    few millimetres; a small bend to the part's own side, or a big one either way, is the placed plane. A chain with no bend: with `rest_normal` and `rest_axis` (the same chain at rest) the rest normal is carried over to this axis by the smallest rotation,
    which keeps the part's own bend side; else the hint (a direction the chain bends to) gives cross(axis, hint). -> (normal, bent)"""
    axis = P[-1] - P[0]
    carried = (rest_axis.rotation_difference(axis) @ rest_normal).normalized() if (rest_normal is not None and rest_axis is not None and rest_axis.length > 1e-9 and axis.length > 1e-9) else None
    for i in range(1, len(P) - 1):
        a, b = P[i] - P[i - 1], P[i + 1] - P[i]
        if a.length > 1e-9 and b.length > 1e-9 and a.angle(b, 0.0) > BEND_MIN:
            n = b.cross(a)
            if n.length > 1e-12:
                n = n.normalized()
                if min_rel > 0.0 and carried is not None and _bend_dev(P, i) < min_rel and n.dot(carried) < 0.0:
                    return carried, False          # a small bend that points to the other side than the part's own: not trusted, the part keeps its side
                return n, True
    L = axis.length
    if carried is not None:
        return carried, False
    if hint is not None and L > 1e-9:
        n = axis.cross(hint)
        if n.length > 1e-9:
            return n.normalized(), False
    a = axis.normalized() if L > 1e-9 else Vector((0, 0, 1))
    fb = Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))
    return a.cross(fb).normalized(), False


def seg_frames(P, N):
    """one frame per segment: (origin, X, Y, Z, length). X is N made square to Y; a segment along N takes the previous X."""
    out = []
    prev = None
    for i in range(len(P) - 1):
        d = P[i + 1] - P[i]
        L = max(d.length, 1e-9)
        Y = d / L
        X = _perp(N, Y)
        if X is None:
            X = prev if prev is not None else (_perp(Vector((1, 0, 0)), Y) or _perp(Vector((0, 1, 0)), Y))
        prev = X
        out.append((P[i].copy(), X, Y, X.cross(Y), L))
    return out


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.dot(ab), 1e-12)))
    return (p - (a + ab * t)).length


def fit_point(P, frames, p, chain_len, mask=None):
    """the stored form of a point: [[segment, a, b, c, weight], ...] (coordinates in each segment's frame, over the segment's length). `mask`: the segments the point may
    belong to (the pole of an IK chain belongs to the chain's own segments only: a hand segment that bends out of the arm's plane must not pull it off the plane)"""
    eps = WEIGHT_EPS * chain_len
    ws = [(1.0 / (_seg_dist(p, P[i], P[i + 1]) + eps) ** WEIGHT_POWER) if (mask is None or i in mask) else 0.0 for i in range(len(P) - 1)]
    tot = sum(ws)
    ws = [w / tot for w in ws]
    keep = [(i, w) for i, w in enumerate(ws) if w >= WEIGHT_MIN]
    tot = sum(w for _i, w in keep)
    out = []
    for i, w in keep:
        o, X, Y, Z, L = frames[i]
        v = p - o
        out.append([i, v.dot(X) / L, v.dot(Y) / L, v.dot(Z) / L, w / tot])
    return out


FAR_REL = 0.25            # a bone whose head is farther from the chain than this share of its length follows its nearest segment
SINGLE_MIN = 0.55          # a point belongs to one segment when its share of that segment is at least this


def dominant(fit):
    """-> (segment, weight) of the segment a stored point belongs to most"""
    k = max(fit, key=lambda e: e[4])
    return k[0], k[4]


def fit_in_segment(P, frames, p, k):
    """a point stored in ONE segment's frame, weight 1"""
    o, X, Y, Z, L = frames[k]
    v = p - o
    return [[k, v.dot(X) / L, v.dot(Y) / L, v.dot(Z) / L, 1.0]]


def hanging_segments(bones, rest, Fr, chain_len, bound):
    """Which segment each bone hangs off, or None. A bone that hangs off ONE segment (a feather, a fold control, a twist bone, a pole near one limb bone, a look target) follows that
    segment rigidly: rotation, roll and offset scaled by the segment's length only. Only a bone that spans two segments, or goes on along the chain, blends.
      * a bone bound to a joint (a chain bone) blends;
      * a bone whose head belongs to one segment (share >= SINGLE_MIN) hangs off it, unless its tail is near the chain and belongs to another segment (it spans);
      * a bone whose parent hangs off, or covers, one segment, whose head lies on that segment (share >= 0.4) and that does not start where its parent ends and end near the chain
        (that is a continuation of the chain) hangs off the parent's segment;
      * the segment a chain bone covers (for its children) is the segment its head belongs to, or, when its head is at a joint, the one its tail belongs to.
    -> ({name: segment or None}, {name: segment covered})"""
    seg, cover = {}, {}
    for b in bones:
        h0, t0_ = Vector(b.head_local), Vector(b.tail_local)
        fh, ft = fit_point(rest, Fr, h0, chain_len), fit_point(rest, Fr, t0_, chain_len)
        kh, wh = dominant(fh)
        kt, wt = dominant(ft)
        near_t = min(_seg_dist(t0_, rest[i], rest[i + 1]) for i in range(len(rest) - 1)) < 0.35 * max(b.length, 1e-9)
        spans = near_t and wt >= SINGLE_MIN and wh >= SINGLE_MIN and kt != kh
        cov = kh if wh >= SINGLE_MIN else (kt if wt >= SINGLE_MIN else None)
        if cov is not None and wh >= SINGLE_MIN and wt >= SINGLE_MIN and kt != kh:
            cov = None
        cover[b.name] = cov
        k = None
        if b.name in bound:
            k = None
        elif wh >= SINGLE_MIN and not spans:
            k = kh
        elif min(_seg_dist(h0, rest[i], rest[i + 1]) for i in range(len(rest) - 1)) > FAR_REL * chain_len and not near_t:
            k = kh          # far from the chain (a look target, a far control): the blend of every segment means nothing, it follows the nearest segment
        elif b.parent is not None and b.parent.name in cover and cover[b.parent.name] is not None:
            kp = cover[b.parent.name]
            on_p = any(e[0] == kp and e[4] >= 0.4 for e in fh)
            d_child, d_par = t0_ - h0, Vector(b.parent.tail_local) - Vector(b.parent.head_local)
            continues = (Vector(b.head_local) - Vector(b.parent.tail_local)).length < 0.05 * max(b.length, 1e-9) and near_t          # starts where the parent ends and ends near the chain: the chain goes on (a bent copy of it too)
            if on_p and not continues and not spans:
                k = kp
        seg[b.name] = k
    return seg, cover


def fit_vector(P, frames, v, p_fit):
    """a direction (the bone's Z axis) in the frames, with the weights of the point it belongs to: [[segment, x, y, z, weight], ...] (unit vector, no scale)"""
    out = []
    for i, _a, _b, _c, w in p_fit:
        o, X, Y, Z, L = frames[i]
        out.append([i, v.dot(X), v.dot(Y), v.dot(Z), w])
    return out


def eval_point(frames, fit, mirror=False):
    p = Vector()
    for i, a, b, c, w in fit:
        o, X, Y, Z, L = frames[i]
        p += w * (o + L * ((-a if mirror else a) * X + b * Y + c * Z))
    return p


def eval_vector(frames, fit, mirror=False):
    v = Vector()
    for i, x, y, z, w in fit:
        o, X, Y, Z, L = frames[i]
        v += w * ((-x if mirror else x) * X + y * Y + z * Z)
    return v.normalized() if v.length > 1e-9 else None


def placed_frames(rest, hint, placed, flip=False):
    """-> (frames of the rest chain, frames of the placed chain). `rest`, `placed`: lists of joint positions in order; hint: the rest bend direction (or None). `flip` turns the
    bend to the other side (a half turn about the chain: the plane normal and the bend direction change sign)."""
    Nr, _br = chain_normal(rest, hint)
    Np, _bp = chain_normal(placed, None, rest[-1] - rest[0], Nr, min_rel=PLACED_BEND_REL)
    if flip:
        Np = -Np
    return seg_frames(rest, Nr), seg_frames(placed, Np)


def bend_direction(rest, hint, placed, flip=False):
    """the direction the chain bends to in the placement (the Z axis of the first segment's frame), for the adjust mode's arrow, and whether the placed joints decide it"""
    Fr, Fp = placed_frames(rest, hint, placed, flip)
    Nr, _ = chain_normal(rest, hint)
    return Fp[0][3], chain_normal(placed, None, rest[-1] - rest[0], Nr, min_rel=PLACED_BEND_REL)[1]


# --------------------------------------------------------------------------------------------- names
def flip_side(name, to_side, author):
    """the bone name for the side it is built on: the L/R tokens of the name (.L _R -l ...) follow the side; C removes them; a name without a token on a left/right part gets .L / .R"""
    toks = list(SIDE_TOKEN.finditer(name))
    if to_side == "C":
        return SIDE_TOKEN.sub("", name) if toks else name

    def sub(m):
        ch = to_side.lower() if m.group("c").islower() else to_side
        return m.group("sep") + ch
    if toks:
        return name if to_side == author else SIDE_TOKEN.sub(sub, name)
    return name + "." + to_side if author != "C" or to_side != "C" else name


def part_side_char(side):
    return side if side in ("L", "R", "C") else "L"


# --------------------------------------------------------------------------------------------- reading the part's armature
def joint_rest_positions(src, v):
    """the joints of a variant at rest, in the source armature's own space: the head or the tail of the bone each joint is bound to. -> {joint id: Vector}"""
    out = {}
    for j in v["joints"]:
        b = src.data.bones.get(j["bone"])
        if b is None:
            raise RuntimeError("joint %r: the bone %r is not in the part's armature" % (j["id"], j["bone"]))
        out[j["id"]] = Vector(b.head_local if j.get("end", "head") == "head" else b.tail_local)
    return out


def rest_hint(src, v, joints):
    """the direction a straight rest chain bends to: toward the IK pole target (the pole's offset from the chain axis) when a pole is set, else the roll axis (bone Z) of the bone
    that starts at the root joint, else any square direction. In the source armature's space."""
    ids = [j["id"] for j in v["joints"]]
    P = [joints[i] for i in ids]
    axis = (P[-1] - P[0]).normalized()
    for pb in src.pose.bones:
        for con in pb.constraints:
            if con.type == 'IK' and getattr(con, "pole_subtarget", "") and con.pole_target in (src, None) and con.pole_subtarget in src.data.bones:
                pole = src.data.bones[con.pole_subtarget].head_local
                h = _perp(pole - P[0], axis)
                if h is not None:
                    return h
    b0 = src.data.bones.get(v["joints"][0]["bone"]) if v["joints"] else None
    if b0 is not None:
        h = _perp(Vector(b0.matrix_local.to_3x3().col[2]), axis)
        if h is not None:
            return h
    return _perp(Vector((0, 0, 1)), axis) or _perp(Vector((1, 0, 0)), axis)


def ordered_bones(src, names=None):
    """the bones of the source armature, parents before children"""
    out, seen = [], set()
    allowed = set(names) if names is not None else None

    def visit(b):
        if b.name in seen:
            return
        if b.parent is not None and (allowed is None or b.parent.name in allowed):
            visit(b.parent)
        seen.add(b.name)
        if allowed is None or b.name in allowed:
            out.append(b)
    for b in src.data.bones:
        visit(b)
    return out


def describe_source(src, namemap=None):
    """The rig description (#7179) the source armature carries, as a recipe-shaped dict with bone NAMES (as Mark as Part stores it): the collection with bfa_rig_kind and the
    bones tagged with it. None when the armature carries no description. The ids of the tags are turned back into names so the builder can make new ids."""
    arm = src.data
    ids = {int(b["bfa_rig_id"]): b.name for b in arm.bones if "bfa_rig_id" in b}
    for c in arm.collections_all:
        if "bfa_rig_kind" in c and "bfa_rig_id" in c:
            pid = int(c["bfa_rig_id"])
            controls = []
            for b in arm.bones:
                if "bfa_rig_part" in b and int(b["bfa_rig_part"]) == pid:
                    ctl = dict(bone=b.name, joint=b.get("bfa_rig_joint", ""), deform=ids.get(int(b["bfa_rig_deform"]), b.name) if "bfa_rig_deform" in b else b.name,
                               index=int(b.get("bfa_rig_index", 0)), takes=b.get("bfa_rig_takes", "rot"))
                    for k in ("mode", "role"):
                        if "bfa_rig_" + k in b:
                            ctl[k] = b["bfa_rig_" + k]
                    if "bfa_rig_ik_target" in b:
                        ctl["ik_target"] = ids.get(int(b["bfa_rig_ik_target"]), "")
                    if "bfa_rig_follow_path" in b:
                        ctl["follow_path"] = b["bfa_rig_follow_path"]
                    controls.append(ctl)
            D = dict(kind=c["bfa_rig_kind"], side=c.get("bfa_rig_side", "C"), collection=c.name, controls=sorted(controls, key=lambda x: (x["index"], x["bone"])))
            if "bfa_rig_plug" in c:
                D["plug"] = c["bfa_rig_plug"]
            if "bfa_rig_pin" in c:
                D["pin"] = ids.get(int(c["bfa_rig_pin"]), "")
            if "bfa_rig_switch_bone" in c:
                D["switch"] = dict(bone=ids.get(int(c["bfa_rig_switch_bone"]), ""), path=c.get("bfa_rig_switch_path", ""), fk=float(c.get("bfa_rig_switch_fk", 0.0)),
                                   reset=float(c.get("bfa_rig_switch_reset", 1.0)))
            return D
    return None


# --------------------------------------------------------------------------------------------- the copy
def _copy_props(src, dst, names):
    for k in names:
        try:
            val = getattr(src, k)
        except AttributeError:
            continue
        try:
            setattr(dst, k, val)
        except (AttributeError, TypeError, ValueError):
            pass


def _copy_color(src, dst):
    try:
        dst.color.palette = src.color.palette
        if src.color.palette == 'CUSTOM':
            for k in ("normal", "select", "active"):
                setattr(dst.color.custom, k, getattr(src.color.custom, k))
    except Exception:
        pass


def _remap_path(path, namemap):
    """a data path that names bones (pose.bones["x"]) with the new names"""
    return re.sub(r'(pose\.bones|bones)\["([^"]+)"\]', lambda m: '%s["%s"]' % (m.group(1), namemap.get(m.group(2), m.group(2))), path)


def copy_idprops(src, dst, skip_prefix=("bfa_rig_",)):
    """custom properties with their limits and descriptions (the UI data), without the kit's own tags (those are written again from the description)"""
    for k in list(src.keys()):
        if k.startswith("_") or any(k.startswith(p) for p in skip_prefix):
            continue
        try:
            val = src[k]
            dst[k] = val.to_dict() if hasattr(val, "to_dict") else (val.to_list() if hasattr(val, "to_list") else val)
        except Exception:
            continue
        try:
            ui = src.id_properties_ui(k).as_dict()
            ui.pop("subtype", None) if ui.get("subtype") in (None, "") else None
            dst.id_properties_ui(k).update(**ui)
        except Exception:
            pass


def outside_refs(src, names=None):
    """Everything in the part's armature that points OUTSIDE the part (a part cut from a rig): constraint targets and pole targets that are bones the part does not have, Armature
    constraint targets, driver variables that read such bones, bones whose parent is outside, drivers that read a bone's length (that value goes stale when the part is refitted).
    -> dict(constraints=[(bone, constraint, outside bone)], drivers=[(driver path, outside bone)], parents=[(bone, outside parent)], lengths=[driver path]) """
    bones = src.data.bones
    names = set(names) if names is not None else set(bones.keys())
    out = dict(constraints=[], drivers=[], parents=[], lengths=[])
    for b in bones:
        if b.name not in names:
            continue
        if b.parent is not None and b.parent.name not in names:
            out["parents"].append((b.name, b.parent.name))
        sp = src.pose.bones.get(b.name)
        for con in (sp.constraints if sp is not None else ()):
            for k in ("subtarget", "pole_subtarget"):
                st = getattr(con, k, "")
                if st and getattr(con, k.replace("subtarget", "target"), None) in (src, None) and st not in names:
                    out["constraints"].append((b.name, con.name, st))
            if con.type == 'ARMATURE':
                for t in con.targets:
                    if t.subtarget and t.target in (src, None) and t.subtarget not in names:
                        out["constraints"].append((b.name, con.name, t.subtarget))
    if src.animation_data is not None:
        for fc in src.animation_data.drivers:
            m = re.match(r'pose\.bones\["([^"]+)"\]', fc.data_path)
            if m is None or m.group(1) not in names:
                continue
            for var in fc.driver.variables:
                for t in var.targets:
                    if t.id != src:
                        continue
                    refs = [x for x in (re.search(r'pose\.bones\["([^"]+)"\]', t.data_path or ""), ) if x]
                    outside = [r.group(1) for r in refs if r.group(1) not in names]
                    if t.bone_target and t.bone_target not in names:
                        outside.append(t.bone_target)
                    for o in outside:
                        out["drivers"].append((fc.data_path, o))
                    if (t.data_path or "").endswith(".length") or var.type in ('LOC_DIFF',):
                        out["lengths"].append(fc.data_path)
    return out


def outside_sentences(refs):
    """the plain-word lines for Mark as Part: what points outside the part, with counts per outside bone"""
    out = []

    def count(items, key):
        d = {}
        for it in items:
            d[key(it)] = d.get(key(it), 0) + 1
        return ", ".join("%s (%d)" % (k, n) for k, n in sorted(d.items(), key=lambda x: -x[1])[:6])
    if refs["constraints"]:
        n = len({(a, b) for a, b, _c in refs["constraints"]})
        out.append("%d constraint%s point at bones outside this part: %s." % (n, "s" if n != 1 else "", count(refs["constraints"], lambda x: x[2])))
    if refs["drivers"]:
        out.append("%d driver variable%s read bones outside this part: %s." % (len(refs["drivers"]), "s" if len(refs["drivers"]) != 1 else "", count(refs["drivers"], lambda x: x[1])))
    if refs["parents"]:
        out.append("%d bone%s have a parent outside this part: %s." % (len(refs["parents"]), "s" if len(refs["parents"]) != 1 else "", count(refs["parents"], lambda x: x[1])))
    if refs["lengths"]:
        out.append("%d driver%s read a bone's length: the value it was made with does not follow when the part is refitted (%s)." % (len(refs["lengths"]), "s" if len(refs["lengths"]) != 1 else "", ", ".join(sorted(set(refs["lengths"]))[:2])))
    return out


def copy_constraint(sc, pb, src_obj, rig, namemap, stats, policy="warn", keep=False):
    """A constraint of the source onto the pose bone. Targets are resolved INSIDE the part only: a target bone that is not one of the part's bones is never looked up in the target
    rig (a bone called `root` there must not be picked up by accident). Such a constraint is kept disabled (muted, target empty) with policy "warn", or left out with policy "remove".
    A pole target outside is cleared and the constraint stays. -> the constraint or None"""
    outside = False
    for k in (() if keep else ("subtarget",)):
        st = getattr(sc, k, "")
        if st and getattr(sc, "target", None) in (src_obj, None) and st not in namemap:
            outside = True
            stats["external_refs"].append("%s.%s -> %s" % (pb.name, sc.name, st))
    if sc.type == 'ARMATURE':
        outside = bool(sc.targets) and not keep and all(t.subtarget and t.subtarget not in namemap for t in sc.targets)
    if outside and policy == "remove":
        return None
    con = pb.constraints.new(sc.type)
    for p in sc.bl_rna.properties:
        k = p.identifier
        if k in SKIP_CON or p.is_readonly:
            continue
        try:
            val = getattr(sc, k)
        except Exception:
            continue
        if p.type == 'POINTER':
            if val == src_obj:
                val = rig
            elif val is not None and not isinstance(val, bpy.types.ID):
                continue
        elif p.type == 'STRING' and k in ("subtarget", "pole_subtarget"):
            if val in namemap:
                val = namemap[val]
            elif val and not keep:
                val = ""          # outside the part: never resolved in the target rig
                if k == "pole_subtarget":
                    stats["external_refs"].append("%s.%s -> pole" % (pb.name, sc.name))
        try:
            setattr(con, k, val)
        except Exception:
            pass
    if not keep and getattr(sc, "pole_subtarget", "") and sc.pole_subtarget not in namemap:
        try:
            con.pole_target, con.pole_subtarget = None, ""
        except Exception:
            pass
    if outside:
        try:
            con.target = None
        except Exception:
            pass
        con.mute = True
    if sc.type == 'ARMATURE':
        kept = 0
        for t in sc.targets:
            if t.subtarget and t.subtarget not in namemap and not keep:
                stats["external_refs"].append("%s.%s -> %s" % (pb.name, sc.name, t.subtarget))
                continue
            nt = con.targets.new()
            nt.target = rig if t.target == src_obj else t.target
            nt.subtarget = namemap.get(t.subtarget, t.subtarget)
            nt.weight = t.weight
            kept += 1
        if kept == 0 and sc.targets:
            con.mute = True
    return con


def copy_driver(sfc, rig, src_obj, namemap, bone_names, policy="warn", keep=False):
    """one driver F-curve of the source armature onto the rig, with the bone names in its path and its variables replaced"""
    dp = sfc.data_path
    m = re.match(r'pose\.bones\["([^"]+)"\]', dp)
    if m is None or m.group(1) not in bone_names:
        return None
    new_path = _remap_path(dp, namemap)
    try:
        if rig.animation_data is None:
            rig.animation_data_create()
        fc = rig.animation_data.drivers.find(new_path, index=sfc.array_index)
        if fc is None:
            try:
                fc = rig.driver_add(new_path, sfc.array_index)
            except TypeError:
                fc = rig.driver_add(new_path)          # a property that is not an array takes no index
            if isinstance(fc, list):
                fc = fc[sfc.array_index]
    except Exception as ex:
        DRIVER_ERRORS.append("%s: %s" % (new_path, str(ex)[:120]))
        return None
    d, sd = fc.driver, sfc.driver
    dangling = False
    for sv in sd.variables:
        for st in sv.targets:
            if st.id == src_obj:
                m_ = re.search(r'pose\.bones\["([^"]+)"\]', st.data_path or "")
                if (m_ and m_.group(1) not in namemap) or (st.bone_target and st.bone_target not in namemap):
                    dangling = True
    if keep:
        dangling = False
    if dangling and policy == "remove":
        try:
            rig.animation_data.drivers.remove(fc)
        except Exception:
            pass
        return None
    d.type = sd.type
    d.expression = sd.expression
    d.use_self = sd.use_self
    for var in list(d.variables):
        d.variables.remove(var)
    for sv in sd.variables:
        nv = d.variables.new()
        nv.name, nv.type = sv.name, sv.type
        for i, st in enumerate(sv.targets):
            if i >= len(nv.targets):
                break
            nt = nv.targets[i]
            try:
                nt.id_type = st.id_type
                m_ = re.search(r'pose\.bones\["([^"]+)"\]', st.data_path or "")
                out_ = (not keep) and st.id == src_obj and ((m_ is not None and m_.group(1) not in namemap) or (st.bone_target and st.bone_target not in namemap))
                nt.id = None if out_ else (rig if st.id == src_obj else st.id)          # a variable that reads a bone outside the part reads nothing (never a bone of the same name in the target rig)
                nt.data_path = st.data_path if out_ else _remap_path(st.data_path, namemap)
                nt.bone_target = "" if out_ else namemap.get(st.bone_target, st.bone_target)
                nt.transform_type, nt.transform_space, nt.rotation_mode = st.transform_type, st.transform_space, st.rotation_mode
                nt.context_property = st.context_property if hasattr(st, "context_property") else nt.context_property
            except Exception:
                pass
    fc.extrapolation = sfc.extrapolation
    if dangling:
        fc.mute = True          # a variable that reads a bone outside the part has nothing to read: the driver stays, off
    for mod in list(fc.modifiers):
        fc.modifiers.remove(mod)
    for sm in sfc.modifiers:
        nm = fc.modifiers.new(sm.type)
        for p in sm.bl_rna.properties:
            if p.identifier in ("rna_type", "type") or p.is_readonly:
                continue
            try:
                setattr(nm, p.identifier, getattr(sm, p.identifier))
            except Exception:
                pass
        if sm.type == 'GENERATOR':
            try:
                nm.coefficients = tuple(sm.coefficients)
            except Exception:
                pass
    return fc


def _unique_token(rig_arm, names, avoid):
    """'' when none of `names` is taken in the rig, else '.001', '.002' ... (the same suffix for every bone of the part, as build_part does)"""
    k = 0
    while True:
        tok = "" if k == 0 else ".%03d" % k
        if not any((n + tok) in rig_arm.bones or (n + tok) in avoid for n in names):
            return tok
        k += 1


def con_distance(bones, owner, con, src_name=None):
    """the rest distance a distance constraint measures: from the head of the owner bone to the point of its bone target (head to tail by `head_tail`), in the armature space of `bones`.
    None when the target is not a bone of this armature."""
    sub = src_name if src_name is not None else getattr(con, "subtarget", "")
    ob, tb = bones.get(owner), bones.get(sub)
    if ob is None or tb is None:
        return None
    ht = getattr(con, "head_tail", 0.0)
    tp = Vector(tb.head_local).lerp(Vector(tb.tail_local), ht)
    return (tp - Vector(ob.head_local)).length


def rescale_distance_constraints(pb, owner_names, before, after, ratios):
    """Stretch To and Limit Distance keep the proportion they were made with: the value is multiplied by (the rest distance now) / (the rest distance before), where the distance is the one
    the constraint measures (owner head to its bone target). A target that is not a bone of this armature falls back to the change of the owner bone's own length. before / after:
    {(owner, constraint name): distance or None}. -> list of (owner, constraint, factor)"""
    out = []
    for n in owner_names:
        for con in pb[n].constraints:
            k = DISTANCE_CONS.get(con.type)
            if not k or getattr(con, k, 0.0) == 0.0:
                continue
            d0, d1 = before.get((n, con.name)), after.get((n, con.name))
            f = (d1 / d0) if (d0 and d1 and d0 > 1e-9) else ratios.get(n, 1.0)
            if abs(f - 1.0) > 1e-6:
                setattr(con, k, getattr(con, k) * f)
                out.append((n, con.name, round(f, 4)))
    return out


ALIGN_TOL_POS = 1e-4          # bones whose heads are this close (as a share of the bone's length, at least 0.1 mm) at rest count as lying on each other
ALIGN_TOL_ANG = math.radians(0.5)
REL_SPACES = ('WORLD', 'POSE')


def _ang(a, b):
    return Vector(a).angle(Vector(b), 0.0)


def find_relations(src, bones, names):
    """The rest relations that world-space and pose-space constraints of the part rely on, read from the part's own armature at rest. The refit moves each point by its own blend of
    frames, which keeps points that lay on each other but not equal orientations between separate bones, nor aim lines; a cut Rigify leg came out with its deform bones 12 mm off
    at rest because of that. Per owner bone (source names) a list of
      ("align", target)         Copy Transforms (world or pose space, full influence): heads coincide and the orientation is the same: the owner lies on the target
      ("orient", target)        Copy Rotation or Copy Transforms (world or pose space) between bones with the same orientation at rest: the owner takes the target's orientation
      ("aim", target, head_tail, on_point)   Damped Track, Stretch To or IK whose owner pointed at the target point at rest: the owner is turned at it again (Stretch To:
                                its tail goes on the point when it was on it at rest)
    Local-space constraints and constraints between bones that were not related at rest need nothing: they are consistent by themselves. -> {owner: [relation, ...]}"""
    out = {}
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
            same_rot = _ang(mo.col[1], mt.col[1]) < ALIGN_TOL_ANG and _ang(mo.col[2], mt.col[2]) < ALIGN_TOL_ANG
            L = max(b.length, 1e-9)
            if con.type in ('COPY_TRANSFORMS', 'COPY_ROTATION') and con.target_space in REL_SPACES and con.owner_space in REL_SPACES and same_rot and getattr(con, "mix_mode", 'REPLACE') in ('REPLACE', 'BEFORE', 'AFTER', 'OFFSET', 'ADD') :
                if con.type == 'COPY_TRANSFORMS' and (Vector(b.head_local) - Vector(t.head_local)).length < ALIGN_TOL_POS * max(L, 1.0) and con.influence > 0.999:
                    rels.append(["align", st])
                else:
                    rels.append(["orient", st])
            elif con.type in ('DAMPED_TRACK', 'STRETCH_TO', 'IK'):
                ht = getattr(con, "head_tail", 0.0) if con.type != 'IK' else 0.0
                tp = Vector(t.head_local).lerp(Vector(t.tail_local), ht)
                d = tp - Vector(b.head_local)
                if d.length > 1e-6 and _ang(mo.col[1], d) < ALIGN_TOL_ANG:
                    rels.append(["aim", st, ht, (Vector(b.tail_local) - tp).length < ALIGN_TOL_POS * max(L, 1.0)])
        if rels:
            out[b.name] = rels
    return out


def relation_pass(place, rels):
    """place: {name: [head, tail, z]} (the evaluated rest of every bone, new names); rels: {owner: [relation, ...]} (new names, see find_relations). Targets first, so a chain of
    related bones follows. The owner keeps its own length. -> the number of relations applied"""
    done, n = set(), 0

    def resolve(o, seen=()):
        nonlocal n
        if o in done or o in seen or o not in place:
            return
        for r in rels.get(o, ()):
            resolve(r[1], seen + (o,))
        for r in rels.get(o, ()):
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
            n += 1
        done.add(o)
    for o in list(rels):
        resolve(o)
    return n


def rest_lengths(rig, names):
    return {n: rig.data.bones[n].length for n in names if n in rig.data.bones}


# --------------------------------------------------------------------------------------------- build
def _description_from_contract(c, v, D, namemap, side, label_name):
    """the description of the built part in the final bone names (the form build.write_description reads)"""
    if D is None:
        D = dict(kind=c["kind"], side=side, collection=label_name, controls=[])
    else:
        D = _copy.deepcopy(D)

    def mp(n):
        return namemap.get(n, n) if n else n
    D["side"] = side
    D["collection"] = label_name
    D.setdefault("kind", c["kind"])
    for ctl in D.get("controls", []):
        ctl["bone"] = mp(ctl["bone"])
        ctl["deform"] = mp(ctl.get("deform"))
        if ctl.get("ik_target"):
            ctl["ik_target"] = mp(ctl["ik_target"])
    if D.get("pin"):
        D["pin"] = mp(D["pin"])
    if D.get("switch") and D["switch"].get("bone"):
        D["switch"]["bone"] = mp(D["switch"]["bone"])
    if (c.get("plug") or {}).get("accepts"):
        D["plug"] = c["plug"]["accepts"][0]
    return D


def build_armature_part(c, variant_id, src, landmarks, *, armature=None, socket_bone=None, side="L", mesh=None, seed=None, mask_radius=None, name=None, region=None,
                        bind_mode="auto", proxy=None, frame=None, meta=None, avoid_names=(), only=None, flip_bend=False):
    """Builds a part from its own armature `src` (an armature object: the asset, a local object or one loaded from a library file) into `armature` (an existing rig) or a new
    armature at the mesh's frame, refitted to `landmarks` ({joint id: world position}). The same report as build.build_part, and the same data on the part collection, so the adjust
    mode, Adjust Rig and the #7179 operators work on the result. `only`: the names of the source bones to copy (a part cut from a rig); None = every bone."""
    t0 = time.perf_counter()
    ctx = bpy.context
    v = C.variant_of(c, variant_id)
    new_armature = armature is None
    target_m = armature.matrix_world if armature is not None else (mesh.matrix_world if mesh is not None else (Matrix(frame) if frame is not None else Matrix.Identity(4)))
    sc3 = target_m.to_scale()
    if max(sc3) > 1e-9 and (max(sc3) / max(min(sc3), 1e-9) > 1.001 or min(sc3) <= 0):
        raise RuntimeError("the target has a non-uniform scale (%.3f, %.3f, %.3f): the part's constraints work in world space and would stretch. Apply the scale of the target first (Ctrl+A, Scale)." % tuple(sc3))
    if new_armature:
        arm = bpy.data.armatures.new(name or "Rig")
        rig = bpy.data.objects.new(name or "Rig", arm)
        coll = (mesh.users_collection[0] if mesh is not None and mesh.users_collection else ctx.scene.collection)
        coll.objects.link(rig)
        if mesh is not None:
            rig.matrix_world = mesh.matrix_world.copy()
        elif frame is not None:
            rig.matrix_world = Matrix(frame)
    else:
        rig = armature
        arm = rig.data
    for o in ctx.view_layer.objects:
        o.select_set(False)
    ctx.view_layer.objects.active = rig
    rig.select_set(True)
    if rig.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    W2L = rig.matrix_world.inverted()
    side = part_side_char(side) if (c.get("sides") or {}).get("mode") != "C" else "C"
    author = (c.get("sides") or {}).get("author", "L")
    mirror = bool((c.get("sides") or {}).get("mirror", True)) and side in ("L", "R") and author in ("L", "R") and side != author
    # --- the rest chain and the placed chain
    ids = [j["id"] for j in v["joints"]]
    rest_j = joint_rest_positions(src, v)
    rest = [rest_j[i] for i in ids]
    hint = rest_hint(src, v, rest_j)
    placed = [W2L @ Vector(landmarks[i]) for i in ids]
    Fr, Fp = placed_frames(rest, hint, placed, flip_bend)
    chain_len = sum((b - a).length for a, b in zip(rest, rest[1:]))
    policy = ((c.get("builder") or {}).get("payload") or {}).get("outside", "warn")
    seg_ratio = [fp[4] / max(fr[4], 1e-9) for fr, fp in zip(Fr, Fp)]
    # --- names
    bones = ordered_bones(src, only)
    src_names = [b.name for b in bones]
    if (c.get("sides") or {}).get("mode") == "C":
        new_names = {n: n for n in src_names}          # a part of the middle keeps its names: a torso has bones of its own that end in .L and .R
    else:
        new_names = {n: flip_side(n, side, author) for n in src_names}
    socks = list(v.get("sockets", []))
    sock_names = {s["id"]: "SOCK-" + (s["id"] if (c.get("sides") or {}).get("mode") == "C" else flip_side(s["id"], side, author)) for s in socks}          # an id that ends in _l / .R follows the side like a bone name
    tok = _unique_token(arm, list(new_names.values()) + list(sock_names.values()), set(avoid_names))
    if tok:
        new_names = {k: n + tok for k, n in new_names.items()}
        sock_names = {k: n + tok for k, n in sock_names.items()}
    stats = dict(external_refs=[], constraints=0, drivers=0, props=0, shapes=0, skipped_constraints=0)
    # --- the rest of every bone in the placed frames, then the bones that lay on each other are put back on each other
    before = set(b.name for b in arm.bones)
    ratios = {}
    made = []
    fit_store = {}
    place, src_len = {}, {}
    poles = ik_pole_masks(src, bones, rest, Fr, chain_len)
    bound = {j.get("bone") for j in v["joints"]}
    hang, _cover = hanging_segments(bones, rest, Fr, chain_len, bound | set(poles))          # an IK pole blends the chain's own segments (its plane), it does not follow one
    for b in bones:
        nn = new_names[b.name]
        h0, t0_ = Vector(b.head_local), Vector(b.tail_local)
        zv = Vector(b.matrix_local.to_3x3().col[2])
        mk = poles.get(b.name)
        fh = fit_point(rest, Fr, h0, chain_len, mk)
        ft = fit_point(rest, Fr, t0_, chain_len, mk)
        seg = hang.get(b.name)
        if seg is not None:
            fh, ft = fit_in_segment(rest, Fr, h0, seg), fit_in_segment(rest, Fr, t0_, seg)
        fm = fit_in_segment(rest, Fr, (h0 + t0_) / 2, seg) if seg is not None else fit_point(rest, Fr, (h0 + t0_) / 2, chain_len, mk)
        fz = fit_vector(rest, Fr, zv, fm)          # the roll belongs to the segment the MIDDLE of the bone lies in (a bone that starts at a joint would blend its roll with the other segment's)
        head, tail = eval_point(Fp, fh, mirror), eval_point(Fp, ft, mirror)
        place[nn] = [head, tail, eval_vector(Fp, fz, mirror)]
        src_len[nn] = max((t0_ - h0).length, 1e-9)
        fit_store[nn] = dict(head=fh, tail=ft, z=fz, parent_src=b.parent.name if b.parent is not None else "", seg=seg,
                             sr=sum(e[4] * Fp[e[0]][4] / max(Fr[e[0]][4], 1e-9) for e in fh))          # the length ratio of the segment(s) the bone follows: custom shapes scale by it
    rels = {new_names[o]: [[r[0], new_names[r[1]]] + list(r[2:]) for r in rl] for o, rl in find_relations(src, bones, set(src_names)).items()}
    n_aligned = relation_pass(place, rels)
    # --- bones in Edit Mode
    bpy.ops.object.mode_set(mode='EDIT')
    bones = [src.data.bones[n] for n in src_names]          # review patch: fetched again after the mode switch; the Bone objects held from before were read freed (source in the scene)
    eb = arm.edit_bones
    for b in bones:
        nn = new_names[b.name]
        head, tail, zw = place[nn]
        if (tail - head).length < MIN_BONE:
            tail = head + Vector((0, 0, MIN_BONE * 10))
        e = eb.new(nn)
        e.head, e.tail = head, tail
        if zw is not None and abs(zw.dot((tail - head).normalized())) < 0.999:
            e.align_roll(zw)
        _copy_props(b, e, BONE_PROPS)
        ratios[nn] = (tail - head).length / src_len[nn]
        if e.envelope_distance:
            e.envelope_distance *= ratios[nn]
            e.head_radius *= ratios[nn]
            e.tail_radius *= ratios[nn]
        _copy_color(b, e)
        made.append(nn)
        fit_store[nn]["len0"] = float((tail - head).length)
    # sockets of the contract: a small bone at the bone end the socket sits on, parented to that bone; a socket on a bone of its own (a short bone made for it: `own`) tags that bone
    sock_made = []
    for s in socks:
        sb = src.data.bones.get(s.get("bone") or "")
        if sb is None and s.get("joint"):
            jj = next((j for j in v["joints"] if j["id"] == s["joint"]), None)
            sb = src.data.bones.get(jj["bone"]) if jj else None
            s = dict(s, bone=jj["bone"] if jj else "", end=jj.get("end", "head") if jj else "head")
        if sb is None or s["bone"] not in new_names:
            continue
        if s.get("own"):
            sock_made.append((new_names[s["bone"]], s))
            continue
        p0 = Vector(sb.head_local if s.get("end", "head") == "head" else sb.tail_local)
        dr = Vector(s["dir"]) if s.get("dir") else (Vector(sb.tail_local) - Vector(sb.head_local))
        dr = dr.normalized() if dr.length > 1e-9 else Vector((1, 0, 0))
        p1 = p0 + dr * (SOCKET_BONE_LENGTH * chain_len)
        fh, ft = fit_point(rest, Fr, p0, chain_len), fit_point(rest, Fr, p1, chain_len)
        head, tail = eval_point(Fp, fh, mirror), eval_point(Fp, ft, mirror)
        sn = sock_names[s["id"]]
        e = eb.new(sn)
        e.head, e.tail = head, tail
        e.use_deform = False
        e.parent = eb[new_names[s["bone"]]]
        sock_made.append((sn, s))
        fit_store[sn] = dict(head=fh, tail=ft, z=[], len0=float((tail - head).length), parent_src=s["bone"], socket=s["id"])
    # parents
    attach_roots = []
    for b in bones:
        nn = new_names[b.name]
        if b.parent is not None and b.parent.name in new_names and (only is None or b.parent.name in only):
            eb[nn].parent = eb[new_names[b.parent.name]]
            eb[nn].use_connect = bool(b.use_connect)
        else:
            if socket_bone and socket_bone in eb:
                eb[nn].parent = eb[socket_bone]
            attach_roots.append(nn)
    for b in bones:                                       # bendy bone handles name bones
        for k in ("bbone_custom_handle_start", "bbone_custom_handle_end"):
            h = getattr(b, k, None)
            if h is not None and h.name in new_names:
                try:
                    setattr(eb[new_names[b.name]], k, eb[new_names[h.name]])
                except Exception:
                    pass
    bpy.ops.object.mode_set(mode='OBJECT')
    bones = [src.data.bones[n] for n in src_names]          # review patch: fetched again after the mode switch (see above)
    # --- collections, custom properties of the bones
    cols = {cc.name: cc for cc in arm.collections_all}
    in_part = set(new_names.values())
    for sc in src.data.collections_all:
        members = [new_names[b.name] for b in sc.bones if b.name in new_names]
        if not members or "bfa_rig_kind" in sc:
            continue
        if sc.name not in cols:
            cols[sc.name] = arm.collections.new(sc.name)
            cols[sc.name].is_visible = sc.is_visible
            copy_idprops(sc, cols[sc.name])
        for m in members:
            cols[sc.name].assign(arm.bones[m])
    if sock_made:
        if "Sockets" not in cols:
            cols["Sockets"] = arm.collections.new("Sockets")
            cols["Sockets"].is_visible = False
        for sn, _s in sock_made:
            cols["Sockets"].assign(arm.bones[sn])
    for b in bones:
        nn = new_names[b.name]
        copy_idprops(b, arm.bones[nn])
        stats["props"] += len(list(b.keys()))
    # --- pose bones: settings, constraints, custom shapes, colours
    pb = rig.pose.bones
    for b in bones:
        sp = src.pose.bones.get(b.name)
        if sp is None:
            continue
        dp = pb[new_names[b.name]]
        _copy_props(sp, dp, POSE_PROPS)
        # BFA - flat rigs study: bendy curve offsets and widths are metres in the bone, so they follow the length of the segment the bone follows (first build only)
        if arm.bones[new_names[b.name]].bbone_segments > 1:
            f_ = fit_store[new_names[b.name]]["sr"]
            for k_ in ("bbone_curveinx", "bbone_curveinz", "bbone_curveoutx", "bbone_curveoutz", "bbone_x", "bbone_z"):
                setattr(arm.bones[new_names[b.name]], k_, getattr(b, k_) * f_)
        if sp.custom_shape is not None:
            dp.custom_shape = sp.custom_shape
            stats["shapes"] += 1
            if not sp.use_custom_shape_bone_size:
                f = fit_store[new_names[b.name]]["sr"]          # the length ratio of the segment the bone follows, not the bone's own (distorted) length
                dp.custom_shape_scale_xyz = tuple(x * f for x in sp.custom_shape_scale_xyz)
        if sp.custom_shape_transform is not None and sp.custom_shape_transform.name in new_names:
            dp.custom_shape_transform = pb[new_names[sp.custom_shape_transform.name]]
        _copy_color(sp, dp)
        copy_idprops(sp, dp)
        stats["props"] += len(list(sp.keys()))
        for sc_ in sp.constraints:
            if copy_constraint(sc_, dp, src, rig, new_names, stats, policy) is not None:
                stats["constraints"] += 1
    if src.animation_data is not None:
        for sfc in src.animation_data.drivers:
            if copy_driver(sfc, rig, src, new_names, set(src_names), policy) is not None:
                stats["drivers"] += 1
    ctx.view_layer.update()
    # distances in constraints keep their proportion: the rest distance they measure changed by the refit (the source distance is read from the source armature's own bones)
    before, after = {}, {}
    for b in bones:
        sp = src.pose.bones.get(b.name)
        for sc_ in (sp.constraints if sp is not None else ()):
            if sc_.type in DISTANCE_CONS:
                before[(new_names[b.name], sc_.name)] = con_distance(src.data.bones, b.name, sc_)
                after[(new_names[b.name], sc_.name)] = con_distance(arm.bones, new_names[b.name], pb[new_names[b.name]].constraints.get(sc_.name), new_names.get(sc_.subtarget)) if pb[new_names[b.name]].constraints.get(sc_.name) else None
    resc = rescale_distance_constraints(pb, list(ratios), before, after, ratios)
    # --- the rig description and the sockets
    S = side
    label = c.get("label") or c["name"]
    cname = label + ("" if S == "C" else "." + S) + tok
    D = _description_from_contract(c, v, (c["builder"].get("payload") or {}).get("description"), new_names, S, cname)
    def sock_side(s):
        ss = s.get("side") or S
        if (c.get("sides") or {}).get("mode") != "C" and ss in ("L", "R") and author in ("L", "R"):
            ss = S if ss == author else ("R" if S == "L" else "L")          # a socket the part made on its own side lands on the side it is dropped on
        return ss
    sockets_out = [dict(bone=sn, kind=s["kind"], offset=[0, 0, 0], side=sock_side(s), dir=([(-x if (mirror and k == 0) else x) for k, x in enumerate(s["dir"])] if s.get("dir") else [1, 0, 0])) for sn, s in sock_made]
    rec = dict(description=D, sockets_out=sockets_out)
    part_collection, sockets_out_names = build_part.write_description(arm, rec, "driver", seed)
    for n in attach_roots:
        arm.bones[n]["bfa_rig_attach"] = (c.get("plug") or {}).get("accepts", [""])[0] if (c.get("plug") or {}).get("accepts") else ""
        arm.bones[n]["bfa_rig_attach_side"] = S
    # --- what Adjust Part needs
    stub = dict(part=c["id"], format=2, builder="armature", landmarks=ids, sockets_out=sockets_out,
                bones=[dict(name=new_names[j["bone"]], head=(j["id"] if j.get("end", "head") == "head" else ""), tail=(j["id"] if j.get("end") == "tail" else "")) for j in v["joints"]
                       if j.get("bone") in new_names])
    part_collection["bfa_rigging_recipe"] = json.dumps(stub)
    part_collection["bfa_rigging_suffix"], part_collection["bfa_rigging_suffix_cap"] = tok, S
    part_collection["bfa_rigging_variant"] = variant_id
    part_collection["bfa_rigging_bones"] = json.dumps(made + [sn for sn, _s in sock_made if sn not in made])
    part_collection["bfa_rigging_builder"] = "armature"
    part_collection["bfa_rigging_fit"] = json.dumps(dict(joints=ids, rest=[list(p) for p in rest], hint=list(hint), mirror=mirror, bones=fit_store, ratios=ratios, rels=rels, srclen=src_len, flip=bool(flip_bend)))
    part_collection["bfa_rigging_contract"] = json.dumps(c, separators=(",", ":"))
    part_collection["bfa_rigging_namemap"] = json.dumps(new_names)          # the part's own bone names -> the names in this rig: Edit Part on a dropped copy needs them
    meta = dict(meta or {})
    aw = meta.pop("anchors_world", None)
    if aw is not None:
        meta["anchors"] = {k_: list(W2L @ Vector(v_)) for k_, v_ in aw.items()}
    for k_, v_ in meta.items():
        part_collection["bfa_rigging_" + k_] = v_ if isinstance(v_, (int, float, str)) else json.dumps(v_)
    arm["bfa_rigging_kit"] = 1
    # --- the pole angles
    report = dict(part=c["id"], variant=variant_id, suffix=tok, suffix_cap=S, new_armature=new_armature, fits=[], builder="armature", mirror=mirror, stats=stats, rescaled=resc, aligned=n_aligned, flip_bend=bool(flip_bend), outside_policy=policy)
    report["fits"] = fit_poles(rig, made)
    report["bones"] = made + [sn for sn, _s in sock_made if sn not in made]
    report["deform_bones"] = [n for n in made if arm.bones[n].use_deform]
    report["sockets_out"] = sockets_out_names
    report["part_collection"] = part_collection.name
    report["name_map"] = new_names
    report["frames"] = dict(rest_bent=chain_normal(rest, hint)[1], placed_bent=chain_normal(placed, None, rest[-1] - rest[0], chain_normal(rest, hint)[0], min_rel=PLACED_BEND_REL)[1],
                            seg_ratio=[round(x, 4) for x in seg_ratio])
    if mesh is not None and report["deform_bones"]:
        if bind_mode == "proxy" and proxy is not None:
            report["bind"] = build_part.bind_via_proxy(mesh, rig, report["deform_bones"], new_armature, mask_radius if mask_radius else 0.05, region, proxy)
        else:
            report["bind"] = build_part.bind_mesh(mesh, rig, report["deform_bones"], new_armature, mask_radius if mask_radius else 0.05, region)
        report["weights"] = build_part.finalize_weights(mesh, rig, report["deform_bones"], new_armature, c["kind"] == "spine", (report["bind"] or {}).pop("dense", None),
                                                        reach=1.6 * (mask_radius if mask_radius else 0.05))
    report["ms"] = (time.perf_counter() - t0) * 1000.0
    report["armature"] = rig.name
    return report


# --------------------------------------------------------------------------------------------- pole angles
def ik_pole_masks(src, bones, rest, Fr, chain_len):
    """{pole bone name: set of segments}: for every IK constraint with a pole target in the part, the segments its chain bones (the owner and its parents, chain count or at most four)
    belong to. The pole is placed from those segments only: a hand or foot segment that bends out of the limb's plane must not pull the pole off it."""
    out = {}
    names = {b.name for b in bones}
    for b in bones:
        sp = src.pose.bones.get(b.name)
        for con in (sp.constraints if sp is not None else ()):
            if con.type != 'IK' or not con.pole_subtarget or con.pole_subtarget not in names:
                continue
            segs, cur = set(), b
            for _ in range(con.chain_count if con.chain_count > 0 else 4):
                if cur is None or cur.name not in names:
                    break
                mid = (Vector(cur.head_local) + Vector(cur.tail_local)) / 2          # the middle of the bone: its ends may lie on a joint, which belongs to two segments
                segs.add(dominant(fit_point(rest, Fr, mid, chain_len))[0])
                cur = cur.parent
            if segs:
                out.setdefault(con.pole_subtarget, set()).update(segs)
    return out


def fit_poles(rig, names):
    """The pole angle of each IK constraint with a pole target among the bones `names`: the angle at which the IK chain comes out where its bones were built (rest error in mm).
    The bones' rest positions are the truth; the chain is the owner bone and its parents (chain count, at most 4). Coarse scan of 4 degrees, then three finer passes."""
    ctx = bpy.context
    pb = rig.pose.bones
    out = []
    for n in names:
        if n not in pb:
            continue
        for con in pb[n].constraints:
            if con.type != 'IK' or con.pole_target is None or not con.pole_subtarget or con.mute:
                continue
            chain, b = [], pb[n]
            for _ in range(con.chain_count if con.chain_count > 0 else 4):
                if b is None:
                    break
                chain.append(b)
                b = b.parent
            # review patch: the bones' X axes count too (weighted by the bone's length): on a straight chain the tails do not change with the pole angle, so a fit by
            # tails alone picked any angle and the chain came out turned about itself at rest (14 to 106 degrees measured)
            rest = [(p, rig.data.bones[p.name].tail_local.copy(), Vector(rig.data.bones[p.name].matrix_local.col[0][:3]), rig.data.bones[p.name].length) for p in chain]

            def err():
                ctx.view_layer.update()
                return sum((p.tail - t).length + L * (Vector(p.matrix.col[0][:3]) - x).length for p, t, x, L in rest)
            best = (1e9, 0.0)
            for deg in range(-180, 180, 4):
                con.pole_angle = math.radians(deg)
                e = err()
                if e < best[0]:
                    best = (e, deg)
            for step in (1.0, 0.2, 0.04):
                base = best[1]
                for k in range(-12, 13):
                    deg = base + k * step
                    con.pole_angle = math.radians(deg)
                    e = err()
                    if e < best[0]:
                        best = (e, deg)
            con.pole_angle = math.radians(best[1])
            out.append({"bone": n, "pole_angle_deg": round(best[1], 3), "rest_error_mm": round(err() * 1000, 5)})
    return out


# --------------------------------------------------------------------------------------------- rebuild in place
def rebuild(rig, coll, landmarks):
    """Moves the bones of a part built by build_armature_part to new joint positions, in place: same bones, names, ids, constraints, drivers and properties. The stored frames are
    evaluated again, constraint distances follow the bones' lengths, the pole angles are fitted again. `landmarks` = {joint id: world position}. -> report like build.rebuild_part."""
    ctx = bpy.context
    arm = rig.data
    fit = json.loads(coll["bfa_rigging_fit"])
    made = json.loads(coll["bfa_rigging_bones"])
    ids = fit["joints"]
    W2L = rig.matrix_world.inverted()
    rest = [Vector(p) for p in fit["rest"]]
    placed = [W2L @ Vector(landmarks[i]) for i in ids]
    flip = bool(coll.get("bfa_rigging_flip", fit.get("flip", 0)))          # the adjust mode's Flip bend writes the collection's flag
    Fr, Fp = placed_frames(rest, Vector(fit["hint"]), placed, flip)
    mirror = bool(fit["mirror"])
    mode0 = rig.mode
    ctx.view_layer.objects.active = rig
    if mode0 != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    before = {(n, con.name): con_distance(arm.bones, n, con) for n in made if n in rig.pose.bones for con in rig.pose.bones[n].constraints if con.type in DISTANCE_CONS}
    place = {}
    for n in made:
        if n in fit["bones"]:
            rec = fit["bones"][n]
            place[n] = [eval_point(Fp, rec["head"], mirror), eval_point(Fp, rec["tail"], mirror), eval_vector(Fp, rec["z"], mirror) if rec.get("z") else None]
    relation_pass(place, fit.get("rels", {}))          # the bones that lay on each other, or were parallel or aimed at each other, stay so
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    moved, really, lens = [], [], {}
    for n in made:
        if n not in eb or n not in place:
            continue
        e = eb[n]
        h0, t0_ = e.head.copy(), e.tail.copy()
        lens[n] = e.length
        head, tail, zw = place[n]
        if (tail - head).length < MIN_BONE:
            tail = head + Vector((0, 0, MIN_BONE * 10))
        e.head, e.tail = head, tail
        if zw is not None and abs(zw.dot((tail - head).normalized())) < 0.999:
            e.align_roll(zw)
        if (head - h0).length > 1e-6 or (tail - t0_).length > 1e-6:
            really.append(n)
        moved.append(n)
    bpy.ops.object.mode_set(mode='OBJECT')
    ctx.view_layer.update()
    pb = rig.pose.bones
    after = {(n, con.name): con_distance(arm.bones, n, con) for n in moved if n in pb for con in pb[n].constraints if con.type in DISTANCE_CONS}
    ratios = {n: (arm.bones[n].length / lens[n]) if lens.get(n, 0.0) > 1e-9 else 1.0 for n in moved}
    rescale_distance_constraints(pb, moved, before, after, ratios)
    for n in moved:
        old = lens.get(n, 0.0)
        if old > 1e-9 and arm.bones[n].envelope_distance and abs(arm.bones[n].length / old - 1.0) > 1e-6:
            arm.bones[n].envelope_distance *= arm.bones[n].length / old
    fits = fit_poles(rig, moved)
    if mode0 != 'OBJECT':
        try:
            bpy.ops.object.mode_set(mode=mode0)
        except RuntimeError:
            pass
    return dict(moved=moved, really_moved=really, fits=fits, deform_bones=[n for n in moved if arm.bones[n].use_deform])


# --------------------------------------------------------------------------------------------- a part cut from a rig
def bone_closure(src, seeds, pattern=None):
    """The bones to cut out with `seeds`: their parents up the chain and the bones their constraints and drivers point at, as long as the name matches `pattern` (a compiled regex;
    None = no limit). -> (names in the cut, names left out that something in the cut refers to)"""
    keep = set(seeds)
    left_out = set()
    todo = list(seeds)
    drivers = {}
    if src.animation_data is not None:
        for fc in src.animation_data.drivers:
            m = re.match(r'pose\.bones\["([^"]+)"\]', fc.data_path)
            if m:
                drivers.setdefault(m.group(1), []).append(fc)

    def refs(name):
        out = []
        b = src.data.bones[name]
        if b.parent is not None:
            out.append(b.parent.name)
        pbn = src.pose.bones[name]
        for con in pbn.constraints:
            for k in ("subtarget", "pole_subtarget"):
                if getattr(con, k, "") in src.data.bones:
                    out.append(getattr(con, k))
            if con.type == 'ARMATURE':
                out += [t.subtarget for t in con.targets if t.subtarget in src.data.bones]
        for fc in drivers.get(name, []):
            for var in fc.driver.variables:
                for t in var.targets:
                    if t.id == src:
                        m = re.search(r'pose\.bones\["([^"]+)"\]', t.data_path or "")
                        if m and m.group(1) in src.data.bones:
                            out.append(m.group(1))
                        if t.bone_target in src.data.bones:
                            out.append(t.bone_target)
        return out
    while todo:
        n = todo.pop()
        for r in refs(n):
            if r in keep:
                continue
            if pattern is None or pattern.search(r):
                keep.add(r)
                todo.append(r)
            else:
                left_out.add(r)
    return keep, left_out - keep


def extract_armature(src, names, new_name, author_side="L"):
    """A new armature object holding only `names` of `src`, bones, collections, constraints, drivers and custom shapes copied as they are (no refit: positions as they were in the
    source). Parents outside the cut and references to bones outside it are dropped and counted. -> (object, stats)"""
    ctx = bpy.context
    arm = bpy.data.armatures.new(new_name)
    rig = bpy.data.objects.new(new_name, arm)
    ctx.scene.collection.objects.link(rig)
    stats = dict(external_refs=[], constraints=0, drivers=0, props=0, shapes=0)
    for o in ctx.view_layer.objects:
        o.select_set(False)
    ctx.view_layer.objects.active = rig
    rig.select_set(True)
    rig.matrix_world = src.matrix_world.copy()
    bones = ordered_bones(src, names)
    nm = {b.name: b.name for b in bones}
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    for b in bones:
        e = eb.new(b.name)
        e.head, e.tail = Vector(b.head_local), Vector(b.tail_local)
        zv = Vector(b.matrix_local.to_3x3().col[2])
        if abs(zv.dot((e.tail - e.head).normalized())) < 0.999:
            e.align_roll(zv)
        _copy_props(b, e, BONE_PROPS)
        _copy_color(b, e)
    for b in bones:
        if b.parent is not None and b.parent.name in nm:
            eb[b.name].parent = eb[b.parent.name]
            eb[b.name].use_connect = bool(b.use_connect)
    bpy.ops.object.mode_set(mode='OBJECT')
    cols = {}
    for sc in src.data.collections_all:
        members = [b.name for b in sc.bones if b.name in nm]
        if members:
            cols[sc.name] = arm.collections.new(sc.name)
            cols[sc.name].is_visible = sc.is_visible
            copy_idprops(sc, cols[sc.name], skip_prefix=())
            for m in members:
                cols[sc.name].assign(arm.bones[m])
    pb = rig.pose.bones
    for b in bones:
        sp = src.pose.bones[b.name]
        dp = pb[b.name]
        copy_idprops(b, arm.bones[b.name], skip_prefix=())
        _copy_props(sp, dp, POSE_PROPS)
        if sp.custom_shape is not None:
            dp.custom_shape = sp.custom_shape
            stats["shapes"] += 1
        _copy_color(sp, dp)
        copy_idprops(sp, dp, skip_prefix=())
        for sc_ in sp.constraints:
            copy_constraint(sc_, dp, src, rig, nm, stats, keep=True)          # a cut keeps the outside names: Mark as Part lists them and the builder decides what to do with them
            stats["constraints"] += 1
    if src.animation_data is not None:
        for sfc in src.animation_data.drivers:
            if copy_driver(sfc, rig, src, nm, set(nm), keep=True) is not None:
                stats["drivers"] += 1
    for k in src.data.keys():
        if k.startswith("rigify") or k.startswith("bfa_"):
            continue
    ctx.view_layer.update()
    return rig, stats
