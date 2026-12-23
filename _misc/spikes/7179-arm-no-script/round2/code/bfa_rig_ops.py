"""Generic rig operators that read only the rig description (note anim-rig-08, version 1) and rest matrices.

7179-keys: keep-pose switching that is correct in time. The rule, at the switch frame F:
  * frame F-1 and everything before it evaluates exactly as before (hold keys, curves split without changing shape)
  * the switch / parent property has a constant key at F-1 (old value) and at F (new value)
  * only the controls being switched TO get keys; the ones switched from are never touched
  * nothing from the next key of the property onwards changes
7179-guess: the same buttons work on a description guessed for a rig made elsewhere (rig_guess.py).
7179-merge: the two rounds joined; decisions taken while joining are marked `# 7179-merge:`.
It must never: write anywhere but the armature object's assigned action slot, leave a half written state when it
refuses, change a pose silently when it could not keep it, leave the switch moved by a plain snap, or write a
rig description.

Research prototype for #7179. Lives outside the .blend file: the file holds no script. It would later move into the
`bfa_rigging` add-on. It is not installed anywhere; a launcher loads it.

  bfa_rig.snap_ik_to_fk    the FK controls take the pose the limb shows now (button: "Snap FK to IK")
  bfa_rig.snap_fk_to_ik    the IK hand and the pole take the pose of the FK controls (button: "Snap IK to FK")
  bfa_rig.switch_ikfk      snap, then move the switch ("Switch to FK / IK (keep pose)")
  bfa_rig.switch_parent    change the follow property of a control and keep its visual pose ("Parent: ...")
  VIEW3D_PT_bfa_rig        sidebar panel, tab "Rig"

What it knows about a rig: which controls belong to a part (bfa_rig_part), their joint, deform bone, index, mode, role,
the switch bone + path of the part, the follow bone + path of a control. No bone names. Every write uses the "measured"
method (REVIEW F6): A = M_evaluated @ M_basis^-1, basis = A^-1 @ M_wanted, so a control that is itself constrained
(the hand with the parent switch) lands where it was asked. Where that misses (Local Location off) the location is
solved numerically.
"""
import bisect
import re
import math
import bpy
from bpy.props import BoolProperty, EnumProperty   # 7179-keys: BoolProperty for the new operator options
from bpy_extras import anim_utils                  # 7179-keys: access to the assigned slot's curves
from mathutils import Euler, Matrix, Vector   # 7179-keys: Euler for rotation compatibility

LAST = {}          # numbers of the last operator run (residuals), read by the tests
_ITEMS = []        # keeps the enum item strings alive (Blender needs the Python strings to stay referenced)


# ----------------------------------------------------------------------------------------------
# reading the description
# ----------------------------------------------------------------------------------------------
class Desc:
    """the description of one armature, with ids resolved to names"""

    def __init__(self, rig):
        self.rig, self.arm = rig, rig.data
        self.bone_by_id, self.part_by_id = {}, {}
        self.duplicates = set()     # REVIEW: ids held by more than one bone (Duplicate / Symmetrize copy the custom properties)
        for b in self.arm.bones:
            if "bfa_rig_id" in b:
                i = int(b["bfa_rig_id"])
                if i in self.bone_by_id:
                    self.duplicates.add(i)
                self.bone_by_id.setdefault(i, b.name)
        for c in self.arm.collections_all:
            if "bfa_rig_kind" in c and "bfa_rig_id" in c:
                self.part_by_id[int(c["bfa_rig_id"])] = c

    def bone(self, i):
        return self.rig.pose.bones[self.bone_by_id[int(i)]]

    def controls(self, part):
        pid = int(part["bfa_rig_id"])
        out = [b for b in self.arm.bones if "bfa_rig_part" in b and int(b["bfa_rig_part"]) == pid]
        return sorted(out, key=lambda b: int(b["bfa_rig_index"]))

    def part_of(self, bone):
        return self.part_by_id.get(int(bone["bfa_rig_part"])) if "bfa_rig_part" in bone else None


def active_rig(context):
    ob = context.object
    return ob if ob and ob.type == 'ARMATURE' and "bfa_rig_version" in ob.data else None


def active_part(context):
    """the part of the active bone; else the only part that has a switch"""
    rig = active_rig(context)
    if not rig:
        return None, None
    d = Desc(rig)
    if d.duplicates:                # REVIEW: a copied description would mix two limbs; refuse instead of guessing
        return d, None
    b = context.active_pose_bone.bone if context.active_pose_bone else None
    part = d.part_of(b) if b else None
    if part is None or "bfa_rig_switch_bone" not in part:
        # REVIEW: also when the active bone belongs to a part without a switch (the spine): posing the torso must not hide the arm's buttons
        sw = [c for c in d.part_by_id.values() if "bfa_rig_switch_bone" in c]
        part = sw[0] if len(sw) == 1 else part
    return d, part


# ----------------------------------------------------------------------------------------------
# matrices and writing
# ----------------------------------------------------------------------------------------------
def upd(rig, tag=True):
    if tag:
        rig.update_tag()            # a custom property written from Python does not tag the object
    bpy.context.view_layer.update()


def visual(pb):
    """armature-space matrix as it is drawn (constraints included)"""
    return pb.matrix.copy()


def rest(rig, name):
    return rig.data.bones[name].matrix_local.copy()


def set_matrix(rig, pb, wanted):
    """measured method: no knowledge of the constraint stack on pb is needed"""
    upd(rig, False)
    basis = pb.matrix_basis.copy()
    A = pb.matrix @ basis.inverted_safe()
    pb.matrix_basis = A.inverted_safe() @ wanted
    upd(rig, False)
    if err(wanted, pb.matrix)[0] > 0.01:
        place(rig, pb, wanted.translation)
    return err(wanted, pb.matrix)


def place(rig, pb, goal):
    """7179-guess: controls with Local Location off (Rigify's IK hand) do not obey basis = A^-1 @ wanted. So try each
    location channel, see where the control goes, and solve for the three numbers"""
    for _ in range(2):
        start, at = pb.location.copy(), pb.matrix.translation.copy()
        cols = []
        for i in range(3):
            pb.location[i] = start[i] + 0.1
            upd(rig, False)
            cols.append((pb.matrix.translation - at) / 0.1)
            pb.location = start
        J = Matrix(cols).transposed()
        if abs(J.determinant()) < 1e-9:
            break
        pb.location = start + J.inverted() @ (goal - at)
        upd(rig, False)


def err(a, b):
    mm = (a.translation - b.translation).length * 1000.0
    q = a.to_quaternion().rotation_difference(b.to_quaternion()).angle
    return mm, math.degrees(min(q, 2 * math.pi - q))


_KEY = re.compile(r'^\["(.*)"\]$')
_IDX = re.compile(r'^(\w+)\[(\d+)\]$')


def read_path(pb, path):
    m = _KEY.match(path)
    # path_resolve would give the identifier ("WORLD") for an enum property: read the stored number
    return pb[m.group(1)] if m else pb.path_resolve(path)


def write_path(pb, path, value):
    m = _KEY.match(path)
    if m:
        pb[m.group(1)] = value
        return
    m = _IDX.match(path)
    if m:
        getattr(pb, m.group(1))[int(m.group(2))] = value
    else:
        setattr(pb, path, value)


def control_takes(pb, takes):
    """7179-merge: on a rig made elsewhere the snap can also write location and scale on a "rot" control (Rigify's squashed
    IK bones). Unkeyed they leak into every other keyed frame (REVIEW 7179, 27 mm measured), so "all" is keyed there.
    One rule for the plain snaps and for the keyed switch"""
    return "all" if "bfa_rig_result" in pb.bone and takes in ("loc", "rot", "both") else takes


def all_props(pb):
    """7179-merge: the properties of an "all" control: what the description says it takes, plus the other two of
    location, rotation and scale unless a driver owns them. Auto-Rig Pro drives the scale of its FK controls: keying it is
    meaningless, and the refusal of driven channels then blocked every switch back to FK"""
    rot = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode, "rotation_euler")
    takes = pb.bone.get("bfa_rig_takes", "rot")
    own = {"loc": ["location"], "rot": [rot], "both": ["location", rot]}.get(takes, [])
    ad = pb.id_data.animation_data
    driven = {d.data_path for d in ad.drivers} if ad else set()
    return own + [p for p in ("location", rot, "scale") if p not in own and "%s.%s" % (pb.path_from_id(), p) not in driven]


def key_channels(context, rig, pb, takes):
    """auto-key: the channels that were written, on the object's action (never on the data or the mesh)"""
    if not context.scene.tool_settings.use_keyframe_insert_auto:
        return []
    keyed = []
    takes = control_takes(pb, takes)
    chans = all_props(pb) if takes == "all" else {"rot": ["rot"], "loc": ["location"], "both": ["location", "rot"]}.get(takes, [])
    for c in chans:
        if c == "rot":
            c = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode, "rotation_euler")
        if pb.keyframe_insert(c, group=pb.name):
            keyed.append('pose.bones["%s"].%s' % (pb.name, c))
    return keyed


def key_property(context, rig, pb, path):
    if context.scene.tool_settings.use_keyframe_insert_auto and rig.keyframe_insert('pose.bones["%s"]%s' % (pb.name, path), group=pb.name):
        return ['pose.bones["%s"]%s' % (pb.name, path)]
    return []


# ----------------------------------------------------------------------------------------------
# 7179-keys: writing keys so that only the intended frames change
# ----------------------------------------------------------------------------------------------
EPS = 1e-4
NEAR = 0.0101                           # 7179-keys-review: Blender merges keys closer than 0.01 frame
FIT_TOL = 1e-5                          # 7179-keys-review: largest curve error (radians / metres) when a segment is refitted
BLEND_TOL = (1.0, 0.5)                  # mm, degrees: largest jump a switch out of a half blend may make unasked
HOLD = 'GENERATED'                      # key type of the hold keys, so animator and operator can tell them apart
_ROT = {"QUATERNION": ("rotation_quaternion", 4), "AXIS_ANGLE": ("rotation_axis_angle", 4)}


class Refuse(Exception):
    """the keys cannot be written correctly: say why, change nothing"""


def rot_prop(pb):
    return _ROT.get(pb.rotation_mode, ("rotation_euler", 3))


def channels(pb, takes):
    """(data_path, index) of every channel a control gets keys on"""
    base = pb.path_from_id()
    if takes == "all":                                     # 7179-merge: rigs made elsewhere, see control_takes
        return [("%s.%s" % (base, p), i) for p in all_props(pb) for i in range(len(getattr(pb, p)))]
    out = []
    if takes in ("loc", "both"):
        out += [(base + ".location", i) for i in range(3)]
    if takes in ("rot", "both"):
        name, n = rot_prop(pb)
        out += [("%s.%s" % (base, name), i) for i in range(n)]
    return out


def channel_values(pb, takes):
    out = {}
    base = pb.path_from_id()
    for path, i in channels(pb, takes):
        out[path, i] = float(getattr(pb, path[len(base) + 1:])[i])
    return out


def prop_key(pb, path):
    return pb.path_from_id() + path, 0


def find_curve(rig, key):
    ad = rig.animation_data
    if not (ad and ad.action and ad.action_slot):
        return None
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return cb.fcurves.find(key[0], index=key[1]) if cb else None


def make_curve(rig, key, group):
    """the curve of one channel in the object's own action and slot; creates action, slot and curve when missing"""
    ad = rig.animation_data or rig.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(rig.name + "Action")
    if ad.action_slot is None:
        ad.action_slot = ad.action.slots.new(id_type='OBJECT', name=rig.name)
    cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
    return cb.fcurves.find(key[0], index=key[1]) or cb.fcurves.new(key[0], index=key[1], group_name=group)


def check_frames(rig, keys, frames):
    """7179-keys-review: keyframe_points.insert() swallows a key less than 0.01 frame away (seen as a crash half way through
    the writing), and a key a hair after F would show the old value on F. Such keys come from scaled timing."""
    xs = sorted(frames)                 # 7179-final: only the neighbours; every key against every frame took 18 s on 5000 keys
    for k in keys:
        fc = find_curve(rig, k)
        for p in fc.keyframe_points if fc else ():
            i = bisect.bisect_left(xs, p.co.x - NEAR)
            near = next((x for x in xs[i:i + 4] if EPS <= abs(p.co.x - x) < NEAR), None)
            if near is not None:
                raise Refuse("a key of %s sits at %.4f, a hair off frame %g: snap the keys to whole frames first" % (k[0], p.co.x, near))


def check_keyable(rig, keys):
    """raise Refuse for every setup in which a key would not mean what it says"""
    ad = rig.animation_data
    if not ad:
        return
    # 7179-keys-review: a linked duplicate that plays the same slot would get the switch too (651 mm measured)
    users = [u for u in ad.action_slot.users() if u != rig] if ad.action and ad.action_slot else []
    if users:
        raise Refuse("'%s' plays the same animation and would change too: give this rig its own action first" % users[0].name)
    paths = {k[0] for k in keys}
    for d in ad.drivers:
        if d.data_path in paths:
            raise Refuse("a driver controls %s" % d.data_path)
    if ad.use_tweak_mode:
        raise Refuse("NLA tweak mode is on")
    if ad.action and ad.action.library:
        raise Refuse("the action is linked from another file")
    # 7179-keys-review: with a stack the action's blend mode applies to every channel, also those no strip animates: in Add,
    # Subtract and Multiply a new curve changes the frames before the switch (322 mm measured)
    stacked = ad.use_nla and any(not t.mute and any(not x.mute for x in t.strips) for t in ad.nla_tracks)
    if stacked and ad.action and ad.action_influence < 1.0:
        raise Refuse("the action's influence is below 1 on top of NLA strips, a key would not give the pose it stores")
    if stacked and ad.action and ad.action_blend_type not in {'REPLACE', 'COMBINE'}:
        raise Refuse("the action is mixed with NLA strips in %s mode, a key would not give the pose it stores" % ad.action_blend_type.title())
    if ad.use_nla:
        for track in ad.nla_tracks:
            for strip in track.strips:
                if track.mute or strip.mute or not strip.action or not strip.action_slot:
                    continue
                cb = anim_utils.action_get_channelbag_for_slot(strip.action, strip.action_slot)
                if cb and any(f.data_path in paths for f in cb.fcurves):
                    raise Refuse("NLA strip '%s' animates the same channels" % strip.name)
    for k in keys:
        f = find_curve(rig, k)
        if f and (f.lock or f.mute or len(f.modifiers) or (f.group and (f.group.lock or f.group.mute))):
            raise Refuse("curve %s[%d] is locked, muted or has modifiers" % k)
        if f and f.extrapolation != 'CONSTANT':   # the extrapolated slope depends on the keys next to the end
            raise Refuse("curve %s[%d] uses linear extrapolation" % k)


def key_index(fc, x):
    for i, k in enumerate(fc.keyframe_points):
        if abs(k.co.x - x) < EPS:
            return i
    return None


# Blender recalculates automatic handles whenever anything on the curve changes (the default smoothing solves a whole run
# of keys together), so "leave this key alone" cannot be assumed. Every edit states the handles each key must end up with;
# settle() enforces that and turns only the keys that would have moved into FREE ones.
def handles(fc):
    return {round(k.co.x, 4): (k.handle_left.copy(), k.handle_right.copy()) for k in fc.keyframe_points}


def settle(fc, want):
    for _ in range(len(fc.keyframe_points) + 3):
        fc.update()
        bad = []
        for i, k in enumerate(fc.keyframe_points):
            l, r = want[round(k.co.x, 4)]
            if (k.handle_left - l).length > 1e-5 or (k.handle_right - r).length > 1e-5:
                bad.append(i)
        if not bad:
            return
        for i in bad:
            fc.keyframe_points[i].handle_left_type = 'FREE'
            fc.keyframe_points[i].handle_right_type = 'FREE'
        for k in fc.keyframe_points:
            if k.handle_left_type == 'FREE' and k.handle_right_type == 'FREE':
                k.handle_left, k.handle_right = want[round(k.co.x, 4)]


def _new_key(fc, x, y, interp, want, left=None, right=None):
    want[round(x, 4)] = (Vector(left or (x - 1 / 3, y)), Vector(right or (x + 1 / 3, y)))
    fc.keyframe_points.insert(x, y, options={'FAST'})
    fc.keyframe_points.sort()
    k = fc.keyframe_points[key_index(fc, x)]
    k.interpolation, k.type = interp, HOLD


def _split_bezier(p0, p1, p2, p3, x):
    """de Casteljau split at frame x (same handle shortening Blender applies when it evaluates)"""
    # measured on this build: each handle is shortened on its own, and only when it is longer than the whole segment
    h1, h2, span = p0 - p1, p3 - p2, p3.x - p0.x
    if abs(h1.x) > span:
        p1 = p0 - h1 * (span / abs(h1.x))
    if abs(h2.x) > span:
        p2 = p3 - h2 * (span / abs(h2.x))
    lo, hi = 0.0, 1.0
    for _ in range(60):
        t = (lo + hi) / 2
        bx = (1 - t) ** 3 * p0.x + 3 * (1 - t) ** 2 * t * p1.x + 3 * (1 - t) * t * t * p2.x + t ** 3 * p3.x
        lo, hi = (t, hi) if bx < x else (lo, t)
    q0, q1, q2 = p0.lerp(p1, t), p1.lerp(p2, t), p2.lerp(p3, t)
    r0, r1 = q0.lerp(q1, t), q1.lerp(q2, t)
    return q0, r0, r0.lerp(r1, t), r1, q2


def _fit(fc, a, b):
    """7179-keys-review: Bezier pieces (a, b, slope at a, slope at b) that follow the curve between a and b within FIT_TOL,
    cut at whole frames only. With handles of a third of the piece the curve is the plain Hermite cubic."""
    span, d = b - a, (b - a) / 50
    f = fc.evaluate
    ya, yb = f(a), f(b)
    sa = (-3 * ya + 4 * f(a + d) - f(a + 2 * d)) / (2 * d)
    sb = (3 * yb - 4 * f(b - d) + f(b - 2 * d)) / (2 * d)
    worst = 0.0
    for i in range(1, 16):
        t = i / 16
        y = ((1 + 2 * t) * ya + t * span * sa) * (1 - t) ** 2 + ((3 - 2 * t) * yb - (1 - t) * span * sb) * t * t
        worst = max(worst, abs(y - f(a + t * span)))
    m = float(round((a + b) / 2))
    if worst <= FIT_TOL:
        return [(a, b, sa, sb)]
    if not (a + NEAR < m < b - NEAR):       # one frame left and still off (a kink or a near vertical curve): take the
        line = (yb - ya) / span             # straight line when it is closer, a cubic with those slopes would overshoot
        flat = max(abs(ya + i / 16 * (yb - ya) - f(a + i / 16 * span)) for i in range(1, 16))
        return [(a, b, line, line) if flat < worst else (a, b, sa, sb)]
    return _fit(fc, a, m) + _fit(fc, m, b)


def _refit(fc, k0, k1, x, want):
    """replace the segment k0..k1 by fitted pieces with a key at x; returns the number of keys added"""
    f0, f1 = round(k0.co.x, 4), round(k1.co.x, 4)
    pieces = _fit(fc, k0.co.x, x) + _fit(fc, x, k1.co.x)
    values = [fc.evaluate(p[0]) for p in pieces]
    right = [Vector((a + (b - a) / 3, y + sa * (b - a) / 3)) for (a, b, sa, sb), y in zip(pieces, values)]
    ends = values[1:] + [k1.co.y]
    left = [Vector((b - (b - a) / 3, y - sb * (b - a) / 3)) for (a, b, sa, sb), y in zip(pieces, ends)]
    k0.interpolation = 'BEZIER'
    want[f0] = (want[f0][0], right[0])
    want[f1] = (left[-1], want[f1][1])
    for i in range(1, len(pieces)):
        _new_key(fc, pieces[i][0], values[i], 'BEZIER', want, left[i - 1], right[i])
    return len(pieces) - 1


def pin(fc, x):
    """make a key at frame x without changing what the curve evaluates to anywhere. Returns the number of keys added"""
    if key_index(fc, x) is not None:
        return 0
    added = 1
    pts = fc.keyframe_points
    y = fc.evaluate(x)
    want = handles(fc)
    after = next((i for i, k in enumerate(pts) if k.co.x > x), len(pts))
    k0 = pts[after - 1] if after > 0 else None
    k1 = pts[after] if after < len(pts) else None
    if k0 is None:                      # before the first key: flat up to it
        _new_key(fc, x, y, 'LINEAR', want)
    elif k1 is None:                    # after the last key
        interp = k0.interpolation
        if interp != 'CONSTANT':
            k0.interpolation = 'LINEAR'
        _new_key(fc, x, y, interp, want)
    elif k0.interpolation in ('CONSTANT', 'LINEAR'):
        _new_key(fc, x, y, k0.interpolation, want)
    elif k0.interpolation == 'BEZIER':
        f0, f1 = round(k0.co.x, 4), round(k1.co.x, 4)
        a, b, s, c, d = _split_bezier(k0.co.copy(), want[f0][1], want[f1][0], k1.co.copy(), x)
        # 7179-keys-review: with long crossing handles a half gets a handle longer than itself; Blender would shorten it and
        # change the curve (up to 0.43 of the value range), so that segment is refitted
        if a.x > x + EPS or b.x < k0.co.x - EPS or c.x > k1.co.x + EPS or d.x < x - EPS:
            added = _refit(fc, k0, k1, x, want)
        else:
            want[f0] = (want[f0][0], a)
            want[f1] = (d, want[f1][1])
            _new_key(fc, x, s.y, 'BEZIER', want, b, c)
    else:                               # easing curves cannot be split: follow that one segment with Bezier pieces
        added = _refit(fc, k0, k1, x, want)
    settle(fc, want)
    return added


def set_key(fc, x, value):
    """move the key at x to a new value, its handles move with it; no other key is reshaped"""
    want = handles(fc)
    i = key_index(fc, x)
    k = fc.keyframe_points[i]
    d = value - k.co.y
    f = round(k.co.x, 4)
    l, r = want[f]
    want[f] = (Vector((l.x, l.y + d)), Vector((r.x, r.y + d)))
    k.co.y = value
    settle(fc, want)


def remove_key(fc, x):
    want = handles(fc)
    fc.keyframe_points.remove(fc.keyframe_points[key_index(fc, x)])
    settle(fc, want)


def compatible(pb, values, ref):
    """rotation values that interpolate from `ref` the short way (euler wrap, quaternion sign)"""
    name, n = rot_prop(pb)
    keys = [("%s.%s" % (pb.path_from_id(), name), i) for i in range(n)]
    if keys[0] not in values:
        return values
    new = [values[k] for k in keys]
    old = [ref.get(k, v) for k, v in zip(keys, new)]
    if name == "rotation_euler":
        e = Euler(new, pb.rotation_mode)
        e.make_compatible(Euler(old, pb.rotation_mode))
        new = list(e)
    elif name == "rotation_quaternion" and sum(a * b for a, b in zip(new, old)) < 0:
        new = [-v for v in new]
    values.update(zip(keys, new))
    return values


def carried(pb, old_values, old_ref, new_ref):
    """7179-keys-review: where a converted key is expected, from the converted key before it plus the turn the animator had
    between the two. Without it a turn over 180 degrees between two keys was lost or taken the other way."""
    name, n = rot_prop(pb)
    keys = [("%s.%s" % (pb.path_from_id(), name), i) for i in range(n)]
    ref = dict(new_ref)
    if keys[0] not in old_values:
        return ref
    if name == "rotation_euler":
        ref.update({k: new_ref[k] + old_values[k] - old_ref[k] for k in keys})
    elif name == "rotation_quaternion" and sum(old_values[k] * old_ref[k] for k in keys) < 0:
        ref.update({k: -new_ref[k] for k in keys})
    return ref


def apply_values(pb, values):
    base = pb.path_from_id()
    for (path, i), v in values.items():
        if path.startswith(base + "."):
            getattr(pb, path[len(base) + 1:])[i] = v


def pose_state(pbs):
    return [(p, p.location.copy(), p.rotation_euler.copy(), p.rotation_quaternion.copy(), tuple(p.rotation_axis_angle), p.scale.copy()) for p in pbs]


def restore_pose(state):
    for p, loc, eul, quat, aa, sca in state:
        p.location, p.rotation_euler, p.rotation_quaternion, p.rotation_axis_angle, p.scale = loc, eul, quat, aa, sca


def frame_at(scene, x):
    scene.frame_set(int(math.floor(x)), subframe=x - math.floor(x))


def next_switch(rig, holder_key, frame, target):
    """(end, hold): first frame from which the old animation stays; hold = frame of an earlier switch's now useless hold key"""
    fc = find_curve(rig, holder_key)
    later = [k for k in fc.keyframe_points if k.co.x > frame + EPS] if fc else []
    if not later:
        return None, None
    a = later[0]
    # 7179-keys-review: also when the key was the animator's own; otherwise the arm falls back to the old mode for that one frame
    # (a hold key repeats the value the switch has on F; a real one-frame switch of the animator does not and stays)
    held = a.type == HOLD or abs(a.co.y - fc.evaluate(frame)) < EPS
    if (held and len(later) > 1 and abs(a.co.y - target) > EPS and abs(later[1].co.y - target) < EPS
            and abs(later[1].co.x - a.co.x - 1) < EPS):
        return later[1].co.x, a.co.x            # the later switch to the same value: merge with it
    return a.co.x, None


def later_key_frames(rig, keys, frame, end):
    out = set()
    for key in keys:
        fc = find_curve(rig, key)
        if fc:
            out |= {k.co.x for k in fc.keyframe_points if k.co.x > frame + EPS and (end is None or k.co.x < end - EPS)}
    return out


def write_switch(rig, frame, holder_key, holder_group, old, new, controls, end, hold, later):
    """controls: [(pose bone, takes, values before, values at F)]; later: {frame: {key: value}} re-expressed keys.
    Returns (number of keys added or changed, sorted frames, extra keys that only keep the shape of eased curves)"""
    touched = set()
    extra = [0]

    def pinned(fc, x):                      # 7179-keys-review: count the refit keys too, the message has to be honest
        n = pin(fc, x)
        extra[0] += max(n - 1, 0)
        return n

    def done(key, x):
        touched.add((key, x))

    def tidy(fc, key, authored):
        """7179-keys-review: a cut eased segment gets helper keys on both sides of F. Before F they keep the old motion; after F
        they would drag the control back to the old curve one frame after the switch (and stay in the old parent space), so
        only the animator's keys and the converted ones may remain there, with the easing the animator chose"""
        def ours(x):
            return frame + EPS < x and (end is None or x < end - EPS)

        # 7179-final: only the frames converted on this very channel; another control's would keep a helper key here
        known = {round(a[0], 4) for a in authored} | {round(x, 4) for x in later if key in later[x]}
        for x in [k.co.x for k in fc.keyframe_points if ours(k.co.x) and round(k.co.x, 4) not in known]:
            remove_key(fc, x)
            extra[0] -= 1
        xs = [a[0] for a in authored]       # 7179-merge: sorted like the keys; rescanning all of them per key took 24 s on 5000
        for k in fc.keyframe_points:
            if ours(k.co.x) or abs(k.co.x - frame) < EPS:
                i = bisect.bisect_left(xs, k.co.x + EPS) - 1        # the last authored key at or before this one
                if i >= 0 and authored[i][1] not in {'CONSTANT', 'LINEAR', 'BEZIER'}:
                    k.interpolation, k.easing = authored[i][1:]

    def one(key, group, before, at_frame, is_switch):
        fc = make_curve(rig, key, group)
        authored = [(k.co.x, k.interpolation, k.easing) for k in fc.keyframe_points]
        if not len(fc.keyframe_points):
            _new_key(fc, frame, before, 'BEZIER', {})
            fc.keyframe_points[0].type = 'KEYFRAME'
        had_later = any(k.co.x > frame + EPS for k in fc.keyframe_points)
        if end is not None:
            if pinned(fc, end):                    # from `end` on the curve stays as it was
                done(key, end)
            if not is_switch and hold is None and end - 1 > frame + EPS and key in later.get(end - 1, ()):
                if pinned(fc, end - 1):
                    done(key, end - 1)
        for x in later:
            if key in later[x]:
                pinned(fc, x)
        if pinned(fc, frame - 1):
            done(key, frame - 1)
        fresh = key_index(fc, frame) is None
        pinned(fc, frame)
        tidy(fc, key, authored)
        # merge: drop the hold key of the later switch. Only now: F-1 and F had to be read from the curve as it was
        if hold is not None:
            i = key_index(fc, hold)
            if i is not None and hold > frame + EPS and (is_switch or (hold not in later and fc.keyframe_points[i].type == HOLD)):
                remove_key(fc, hold)
                done(key, hold)
        fc.keyframe_points[key_index(fc, frame - 1)].interpolation = 'CONSTANT'
        k = fc.keyframe_points[key_index(fc, frame)]
        if fresh:
            k.type = 'KEYFRAME'
        set_key(fc, frame, at_frame)
        done(key, frame)
        for x in sorted(later):
            if key in later[x]:
                set_key(fc, x, later[x][key])
                done(key, x)
        k = fc.keyframe_points[key_index(fc, frame)]
        if is_switch:
            k.interpolation = 'CONSTANT'
        elif end is not None and not had_later:
            k.interpolation = 'CONSTANT'        # nothing was authored after F: hold the pose up to the next switch
        fc.update()

    one(holder_key, holder_group, old, new, True)
    for pb, takes, before, after in controls:
        for key in channels(pb, takes):
            one(key, pb.name, before[key], after[key], False)
    return len(touched), sorted({x for _, x in touched}), extra[0]


def wants_keys(context, keying):
    return keying == 'ALWAYS' or (keying == 'AUTO' and context.scene.tool_settings.use_keyframe_insert_auto)


def animated(rig, keys):
    return any(find_curve(rig, k) for k in keys)


def hand_back(rig, frame, end, hold, after):
    """7179-merge: {frame: {channel: value}}. An extra channel of a rig made elsewhere (location or scale of a rotation
    control) that the animator never keyed would hold the snapped value for ever: Rigify's squash stayed on the FK arm
    from the next pose key on (12 to 26 mm). Give it its old value back on the control's next pose key, where the other
    channels return to the animator's pose as well.
    7179-final: also when an earlier switch already made the curve but left no key in the stretch this switch rewrites;
    without that the second trip into IK and back kept the squash (8.6 mm). `hold`, the key a merge removes, is no pose key"""
    later = {}
    for p, takes, before, new in after:
        if takes != "all":
            continue
        declared = channels(p, p.bone.get("bfa_rig_takes", "rot"))
        xs = later_key_frames(rig, declared, frame, end) - {hold}
        for key in channels(p, takes):
            if not xs or key in declared or later_key_frames(rig, [key], frame, end) - {hold}:
                continue
            fc = find_curve(rig, key)
            old = fc.evaluate(min(xs)) if fc else before[key]
            if abs(new[key] - old) > 1e-6:
                later.setdefault(min(xs), {})[key] = old
    return later


def deform_state(rig):          # 7179-keys-review: with the tail, a bone that only changes its length was reported as kept
    return {p.name: (visual(p), p.tail.copy()) for p in rig.pose.bones if p.bone.use_deform}


def deform_error(rig, before):
    worst = [0.0, 0.0]
    for name, (m, tail) in before.items():
        e = err(m, rig.pose.bones[name].matrix)
        worst = [max(worst[0], e[0], (tail - rig.pose.bones[name].tail).length * 1000.0), max(worst[1], e[1])]
    return worst


KEYING = [('AUTO', "Follow Auto Key", "Key only when Auto Key is on"), ('ALWAYS', "Key", "Always key the switch"),
          ('NEVER', "Pose only", "Change the pose, write no keys")]


def describe_keys(count, frames, extra=0):
    text = ", ".join("%g" % f for f in frames)
    more = ", plus %d keys to keep the shape of eased curves" % extra if extra else ""
    return (", %d keys on frames %s" % (count, text) if count else "") + more


# ----------------------------------------------------------------------------------------------
# the snaps
# ----------------------------------------------------------------------------------------------
# 7179-guess: everything from here to switch_info is new or changed for rigs Bforartists did not build.
class _Mode:
    """7179-guess: put the switch where the pose has to be read or written, and put it back afterwards"""

    def __init__(self, d, part, mode):
        pb, path, fk, ik = switch_info(d, part)
        self.rig, self.pb, self.path, self.value = d.rig, pb, path, fk if mode == 'FK' else ik

    def __enter__(self):
        self.old = read_path(self.pb, self.path)
        write_path(self.pb, self.path, type(self.old)(self.value))
        upd(self.rig)

    def __exit__(self, *_):
        write_path(self.pb, self.path, self.old)
        upd(self.rig)


def source_bone(d, b):
    """7179-guess: the bone the switch blends (the skin follows it); our own kit has none and uses the deform bone"""
    return d.bone(b["bfa_rig_result"] if "bfa_rig_result" in b else b["bfa_rig_deform"])


def source_poses(d, part, mode):
    """7179-guess: read the shown pose with the switch in `mode`. The old code read the FK controls themselves, which is
    wrong when an FK control does not sit like the skin bone (offset parents, different roll, follow options)"""
    with _Mode(d, part, mode):
        return {int(b["bfa_rig_index"]): visual(source_bone(d, b)) for b in d.controls(part)}


def even_object(rig):
    """7179-merge: False when the armature object is sheared or scaled unevenly. Constraints that copy through world space
    then distort the bones, and a measured rotation says nothing about which way to correct"""
    m = rig.matrix_world.to_3x3()
    g = m.transposed() @ m
    k = (g[0][0] + g[1][1] + g[2][2]) / 3
    return all(abs(g[i][j] - (k if i == j else 0.0)) <= 1e-4 * k for i in range(3) for j in range(3))


def follow(rig, ctl, src, target):
    """7179-guess: move ctl until the bone src shows `target`. First from rest matrices, then corrected by what is
    still missing (rigs where the control and the bone do not share their rest relation)"""
    set_matrix(rig, ctl, target @ rest(rig, src.name).inverted_safe() @ rest(rig, ctl.name))
    if not even_object(rig):        # 7179-merge: correcting ran away there (IK hand 4 mm off before, 40 mm after)
        return
    for _ in range(3):
        upd(rig, False)
        cur = src.matrix.copy()
        if err(target, cur)[0] < 0.01 and err(target, cur)[1] < 0.01:
            break
        fix = target.to_quaternion() @ cur.to_quaternion().inverted()
        M = ctl.matrix.copy()
        turn = fix.to_matrix().to_4x4()
        pivot = cur.translation
        set_matrix(rig, ctl, Matrix.Translation(target.translation) @ turn @ Matrix.Translation(-pivot) @ M)


def unsolved_frame(rig, pb):
    """7179-guess: A in matrix = A @ channels, read with IK muted; None when pb is not part of any IK chain"""
    cons = []
    for owner in rig.pose.bones:
        for c in owner.constraints:
            if c.type == 'IK' and not c.mute:
                n = c.chain_count or len(owner.parent_recursive) + 1
                if pb.name in ([owner.name] + [p.name for p in owner.parent_recursive])[:n]:
                    cons.append(c)
    if not cons:
        return None
    for c in cons:
        c.mute = True
    try:                            # REVIEW 7179: never leave a solver of the artist's rig muted
        upd(rig)
        A = pb.matrix @ pb.matrix_basis.inverted_safe()
    finally:
        for c in cons:
            c.mute = False
    upd(rig)
    return A


def aim(rig, ctl, mid_src, goal, axis, pivot, moves_position):
    """7179-guess: turn the pole (or the swivel control) round the root-to-end line until the middle joint is where it
    should be. Covers every pole-angle convention and rigs that switch their pole off, with one number to solve"""
    # 7179-guess: a swivel control can itself be a bone of the IK chain (Rigify). Its shown matrix is then the solver's
    # answer, not what its channels say, so turn its channels in the frame it has with the solver off
    frame = unsolved_frame(rig, ctl)
    basis = ctl.matrix_basis.copy()
    start = ctl.matrix.copy()

    def put(a):
        R = Matrix.Translation(pivot) @ Matrix.Rotation(a, 4, axis) @ Matrix.Translation(-pivot)
        M = R @ start
        if moves_position:          # a pole only has a position: keep its own orientation
            M = start.copy()
            M.translation = R @ start.translation
        if frame is None:
            set_matrix(rig, ctl, M)
        else:
            ctl.matrix_basis = frame.inverted_safe() @ R @ frame @ basis
            upd(rig, False)
        return (mid_src.head - goal).length

    best = min((put(math.radians(a)), math.radians(a)) for a in range(-180, 180, 20))
    step = math.radians(10)
    for _ in range(14):
        for a in (best[1] - step, best[1] + step):
            e = put(a)
            if e < best[0]:
                best = (e, a)
        step *= 0.5
    put(best[1])
    return best[0]


def pose_miss(d, part, want):
    """REVIEW 7179: how far the shown limb is from the wanted pose, over every joint. The old number covered only the
    controls that were moved, so a knee 29 mm off was reported as 0.00 mm"""
    e = [err(want[int(b["bfa_rig_index"])], source_bone(d, b).matrix) for b in d.controls(part)]
    return [max(x[0] for x in e), max(x[1] for x in e)]


def read_shown(d, part, mode):
    """7179-merge: (pose per joint, every deform bone) with the switch in `mode`; mode None reads what is on screen, which
    is what a switch out of a half blend has to keep (7179-keys)"""
    if mode is None:
        upd(d.rig)
        return ({int(b["bfa_rig_index"]): visual(source_bone(d, b)) for b in d.controls(part)}, deform_state(d.rig))
    with _Mode(d, part, mode):
        return ({int(b["bfa_rig_index"]): visual(source_bone(d, b)) for b in d.controls(part)}, deform_state(d.rig))


def snap_miss(d, part, want, shown):
    """7179-merge: the larger of the two rounds' measures: every joint (guess round) and every deform bone with its tail
    (keys round, which also sees a changed length and bones beside the joints)"""
    a, b = pose_miss(d, part, want), deform_error(d.rig, shown)
    return [max(a[0], b[0]), max(a[1], b[1])]


def do_snap_ik_to_fk(context, d, part, key=True, visible=False):     # 7179-keys: key=False when the caller writes keys
    """FK controls take the pose the limb shows in IK (or on screen: visible), parent first (bfa_rig_index order)"""
    rig = d.rig
    upd(rig)
    want, shown = read_shown(d, part, None if visible else 'IK')
    jobs = [b for b in d.controls(part) if b.get("bfa_rig_mode") == "fk"]
    worst, keyed = [0.0, 0.0], []
    with _Mode(d, part, 'FK'):
        for b in jobs:
            follow(rig, rig.pose.bones[b.name], source_bone(d, b), want[int(b["bfa_rig_index"])])
        worst = snap_miss(d, part, want, shown)
    for b in jobs:
        keyed += key_channels(context, rig, rig.pose.bones[b.name], b["bfa_rig_takes"]) if key else []
    upd(rig)
    return worst, keyed


def do_snap_fk_to_ik(context, d, part, key=True, visible=False):
    """IK controls take the pose that reproduces the FK pose (or the one on screen: visible): end control, then pole or
    swivel, then toes"""
    rig = d.rig
    upd(rig)
    want, shown = read_shown(d, part, None if visible else 'FK')
    ctl = d.controls(part)
    by_role = lambda r: [b for b in ctl if b.get("bfa_rig_mode") == "ik" and b.get("bfa_rig_role", "joint") == r]
    ends, aims, extras = by_role("joint"), by_role("pole") + by_role("swivel"), by_role("extra")
    worst, keyed = [0.0, 0.0], []
    with _Mode(d, part, 'IK'):
        for b in ends:
            follow(rig, rig.pose.bones[b.name], source_bone(d, b), want[int(b["bfa_rig_index"])])
        for p in aims:
            pole = rig.pose.bones[p.name]
            i = int(p["bfa_rig_index"])
            mid = source_bone(d, p)
            root_i, end_i = i - 1, i + 1
            if root_i in want and end_i in want:
                hip, knee, ank = want[root_i].translation, want[i].translation, want[end_i].translation
                axis = (ank - hip).normalized()
                if p.get("bfa_rig_role") == "pole":
                    k = (knee - hip) - axis * (knee - hip).dot(axis)
                    rest_vec = rig.data.bones[p.name].head_local - mid.bone.head_local
                    if k.length < 1e-6:
                        k = (want[i] @ rest(rig, mid.name).inverted_safe()).to_3x3() @ rest_vec
                    Mp = visual(pole)
                    Mp.translation = knee + k.normalized() * rest_vec.length
                    set_matrix(rig, pole, Mp)
                aim(rig, pole, mid, knee, axis, hip, p.get("bfa_rig_role") == "pole")
        for b in ends + extras:         # again: turning a swivel control may have turned the end with it
            follow(rig, rig.pose.bones[b.name], source_bone(d, b), want[int(b["bfa_rig_index"])])
        worst = snap_miss(d, part, want, shown)
    for b in ends + aims + extras:
        keyed += key_channels(context, rig, rig.pose.bones[b.name], b["bfa_rig_takes"]) if key else []
    upd(rig)
    return worst, keyed


def switch_info(d, part):
    """(switch bone, path, value that means FK, value that means IK)"""
    pb = d.bone(part["bfa_rig_switch_bone"])
    fk = float(part["bfa_rig_switch_fk"])
    if "bfa_rig_switch_ik" in part:        # 7179-merge: the IK value has its own field, "reset" is only the reset state
        ik = float(part["bfa_rig_switch_ik"])
    else:                                  # 7179-merge: earlier kit rigs: the reset value, or the opposite of FK
        reset = float(part.get("bfa_rig_switch_reset", 1.0))
        ik = reset if reset != fk else (1.0 if fk == 0.0 else 0.0)
    return pb, part["bfa_rig_switch_path"], fk, ik


# ----------------------------------------------------------------------------------------------
# operators
# ----------------------------------------------------------------------------------------------
class _Base:
    @classmethod
    def poll(cls, context):
        d, part = active_part(context)
        return part is not None and context.mode == 'POSE'

    def finish(self, context, name, worst, keyed, extra=None):
        LAST.clear()
        LAST.update({"op": name, "residual_mm": worst[0], "residual_deg": worst[1], "keyed": keyed, **(extra or {})})
        # REVIEW 7179: a pose the other mode cannot hold (twisted forearm, elbow bent backwards) must not pass silently
        if worst[0] > BLEND_TOL[0] or worst[1] > BLEND_TOL[1]:     # 7179-merge: same limit as the keyed switch
            self.report({'WARNING'}, "The pose could not be matched exactly: it is off by up to %.1f mm and %.0f degrees" % tuple(worst))
        else:
            self.report({'INFO'}, "%s: residual %.4f mm, %.4f deg%s" % (name, worst[0], worst[1], ", keyed %d" % len(keyed) if keyed else ""))
        return {'FINISHED'}


class _Snap(_Base):
    """7179-merge: a snap makes one set of controls take the limb's pose. Pressed while the limb already is in that mode it
    does nothing at all: the pose on screen is that set's own, and reading the hidden set would make the limb jump"""

    @classmethod
    def poll(cls, context):         # a part without a switch (spine) has no modes to read the pose from
        d, part = active_part(context)
        return part is not None and "bfa_rig_switch_bone" in part and context.mode == 'POSE'

    def snap(self, context, target, run, name, **kw):
        d, part = active_part(context)
        pb, path, fk_val, ik_val = switch_info(d, part)
        if abs(float(read_path(pb, path)) - (fk_val if target == 'FK' else ik_val)) < EPS:
            LAST.clear()
            LAST.update({"op": name + "_already", "residual_mm": 0.0, "residual_deg": 0.0, "keyed": []})
            self.report({'INFO'}, "The limb is already in %s, so there is nothing to snap. Nothing was changed" % target)
            return {'FINISHED'}
        worst, keyed = run(context, d, part, **kw)
        return self.finish(context, name, worst, keyed)


class BFA_RIG_OT_snap_ik_to_fk(_Snap, bpy.types.Operator):
    bl_idname = "bfa_rig.snap_ik_to_fk"
    bl_label = "Snap FK to IK"
    bl_description = "Move the FK controls to the pose the limb shows now. Does nothing while the limb is already in FK"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):     # 7179-merge: reads what is on screen, also out of a half blend (as before the guess round)
        return self.snap(context, 'FK', do_snap_ik_to_fk, "snap_ik_to_fk", visible=True)


class BFA_RIG_OT_snap_fk_to_ik(_Snap, bpy.types.Operator):
    bl_idname = "bfa_rig.snap_fk_to_ik"
    bl_label = "Snap IK to FK"
    bl_description = "Move the IK controls to the pose of the FK controls. Does nothing while the limb is already in IK"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        return self.snap(context, 'IK', do_snap_fk_to_ik, "snap_fk_to_ik")


class BFA_RIG_OT_switch_ikfk(_Base, bpy.types.Operator):
    bl_idname = "bfa_rig.switch_ikfk"
    bl_label = "Switch IK/FK (keep pose)"
    bl_description = "Snap the controls of the mode you switch to, then switch. The pose does not jump"
    bl_options = {'REGISTER', 'UNDO'}
    mode: EnumProperty(name="Mode", items=[('IK', "IK", "Switch to IK"), ('FK', "FK", "Switch to FK")], default='FK')
    # 7179-keys: explicit choice instead of only the Auto Key state, and consent for a jump out of a half blend
    keying: EnumProperty(name="Keys", items=KEYING, default='AUTO')
    # 7179-final: SKIP_SAVE, or the consent given once is remembered and the ordinary buttons jump unasked too
    allow_jump: BoolProperty(name="Allow jump", description="Switch out of a half blend even if the pose cannot be kept",
                             options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):         # REVIEW: a part without a switch (spine, the no-driver file) raised a KeyError
        d, part = active_part(context)
        return part is not None and "bfa_rig_switch_bone" in part and context.mode == 'POSE'

    def execute(self, context):     # 7179-keys: rewritten: snap, verify, then write keys that only change what they must
        d, part = active_part(context)
        rig, scene = d.rig, context.scene
        pb, path, fk_val, ik_val = switch_info(d, part)
        target = fk_val if self.mode == 'FK' else ik_val
        raw = read_path(pb, path)
        old, kind = float(raw), type(raw)          # 7179-merge: an integer or true/false switch of another rig keeps its type
        name = "switch_ikfk_" + self.mode
        if old == target:
            # REVIEW: already in that mode: a snap from the hidden mode would move the arm (437 mm measured)
            return self.finish(context, name + "_already", [0.0, 0.0], [])
        blended = abs(old - fk_val) > EPS and abs(old - ik_val) > EPS
        controls = [(rig.pose.bones[b.name], control_takes(rig.pose.bones[b.name], b["bfa_rig_takes"]))
                    for b in d.controls(part) if b.get("bfa_rig_mode") == self.mode.lower()]
        holder_key = prop_key(pb, path)
        keys = [holder_key] + [k for p, takes in controls for k in channels(p, takes)]
        write = wants_keys(context, self.keying)
        frame = scene.frame_current
        end = hold = None
        try:
            if write:
                if scene.frame_subframe:
                    raise Refuse("the current frame is between two frames")
                # 7179-keys-review: with time stretching the curves are read at another frame than the one shown
                if scene.render.frame_map_old != scene.render.frame_map_new:
                    raise Refuse("the scene uses Time Stretching, keys would land on other frames than the ones you see")
                check_keyable(rig, keys)
                end, hold = next_switch(rig, holder_key, frame, target)
                check_frames(rig, keys, {frame - 1, frame} | ({end} if end is not None else set()))
        except Refuse as why:
            self.report({'ERROR'}, "Nothing changed: %s" % why)
            return {'CANCELLED'}
        upd(rig)
        seen = deform_state(rig)
        before = [(p, takes, channel_values(p, takes)) for p, takes in controls]
        state = pose_state([p for p, _ in controls])
        if self.mode == 'FK':
            do_snap_ik_to_fk(context, d, part, key=False, visible=blended)     # 7179-merge: as the FK to IK side
        else:
            do_snap_fk_to_ik(context, d, part, key=False, visible=blended)
        # what gets no key is put back to what it was, so the check below is honest (rigs made elsewhere key everything)
        for (p, takes), st in zip(controls, state):
            if takes != "all":
                p.scale = st[5]
            if takes == "rot":
                p.location = st[1]
        write_path(pb, path, kind(target))
        upd(rig)
        worst = deform_error(rig, seen)
        if blended and not self.allow_jump and (worst[0] > BLEND_TOL[0] or worst[1] > BLEND_TOL[1]):
            restore_pose(state)
            write_path(pb, path, raw)
            upd(rig)
            LAST.clear()
            LAST.update({"op": name + "_refused_blend", "residual_mm": worst[0], "residual_deg": worst[1], "keys": 0, "frames": []})
            self.report({'WARNING'}, "Nothing changed: the limb is half IK, half FK (%g). No %s pose matches it: the closest is "
                        "%.1f mm, %.1f deg off. Set the slider to 0 or 1 first, or press Switch to %s anyway" % (old, self.mode, worst[0], worst[1], self.mode))
            return {'CANCELLED'}
        count, frames, more = 0, [], 0
        if write:
            after = [(p, takes, vals, compatible(p, channel_values(p, takes), vals)) for p, takes, vals in before]
            count, frames, more = write_switch(rig, frame, holder_key, pb.name, old, target, after, end, hold,
                                               hand_back(rig, frame, end, hold, after))
            rig.animation_data.action.update_tag()      # 7179-keys-review: read the rig back from its keys, but leave the
            upd(rig)                                    # unkeyed changes of other objects alone (frame_set dropped them)
            worst = deform_error(rig, seen)
        return self.report_switch(context, name, worst, keys, write, count, frames, end, more)

    def report_switch(self, context, name, worst, keys, write, count, frames, end, more=0):     # 7179-keys
        return report_switch(self, name, context.object, worst, keys, write, count, frames, end, {"shape_keys": more})


def report_switch(op, name, rig, worst, keys, write, count, frames, end, extra=None):
    """7179-keys: status bar text of both switches: what was keyed, what could not be kept, what will be lost"""
    LAST.clear()
    LAST.update({"op": name, "residual_mm": worst[0], "residual_deg": worst[1], "keys": count, "frames": frames, "end": end, **(extra or {})})
    # 7179-keys-review: "kept within 172 deg" is not kept
    off = worst[0] > BLEND_TOL[0] or worst[1] > BLEND_TOL[1]
    text = "%s: pose %s %.4f mm, %.4f deg%s" % (name, "NOT kept, it moved by" if off else "kept within", worst[0], worst[1],
                                                describe_keys(count, frames, (extra or {}).get("shape_keys", 0)))
    level = 'INFO'
    if end is not None:
        fc, now = find_curve(rig, keys[0]), bpy.context.scene.frame_current
        back = abs(fc.evaluate(end) - fc.evaluate(now)) > EPS
        text += ". The next switch key at frame %g stays%s" % (end, " and changes the mode again there" if back else "")
    if not write and animated(rig, keys):
        level, text = 'WARNING', text + ". No keys (Auto Key off) but these channels are animated: the change is lost on the next frame change"
    if off:
        level = 'WARNING'
    op.report({level}, text)
    return {'FINISHED'}


def _space_items(self, context):
    """the spaces of the follow property of the active control: the enum choices, else the integers 0..max"""
    _ITEMS.clear()
    rig = active_rig(context)
    d, part, b = follow_control(context) if rig else (None, None, None)     # REVIEW: was the active bone only
    if b is not None:
        pb, path = d.bone(b["bfa_rig_follow_bone"]), b["bfa_rig_follow_path"]
        m = _KEY.match(path)
        ui = pb.id_properties_ui(m.group(1)).as_dict() if m else {}
        if ui.get("items"):
            _ITEMS.extend((it[0], it[1], it[2], "", int(it[4])) for it in ui["items"])
        else:
            _ITEMS.extend((str(i), "Space %d" % i, "", "", i) for i in range(int(ui.get("min", 0)), int(ui.get("max", 1)) + 1))
    return _ITEMS or [("0", "0", "", "", 0)]


def follow_control(context):
    """the active control that has a follow property, else the first such control of the active part"""
    d, part = active_part(context)
    if part is None:
        return None, None, None
    b = context.active_pose_bone.bone if context.active_pose_bone else None
    if b is None or "bfa_rig_follow_path" not in b:
        cand = [x for x in d.controls(part) if "bfa_rig_follow_path" in x]
        b = cand[0] if cand else None
    return d, part, b


class BFA_RIG_OT_switch_parent(bpy.types.Operator):
    bl_idname = "bfa_rig.switch_parent"
    bl_label = "Switch Parent (keep pose)"
    bl_description = "Change the space the control follows. The control keeps its place in the world"
    bl_options = {'REGISTER', 'UNDO'}
    space: EnumProperty(name="Space", items=_space_items)
    # 7179-keys: same keying choice as the IK/FK switch, plus what to do with the control's later keys
    keying: EnumProperty(name="Keys", items=KEYING, default='AUTO')
    convert_later: BoolProperty(name="Convert later keys", default=True,
                                description="Rewrite the control's later keys into the new space so they stay where they were")

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and follow_control(context)[2] is not None

    def execute(self, context):     # 7179-keys: rewritten to key the switch inside an animation
        d, part, b = follow_control(context)
        rig, scene = d.rig, context.scene
        ctrl = rig.pose.bones[b.name]
        holder, path = d.bone(b["bfa_rig_follow_bone"]), b["bfa_rig_follow_path"]
        value = next((it[4] for it in _space_items(self, context) if it[0] == self.space), 0)
        old = read_path(holder, path)
        name = "switch_parent"
        if old == value:
            return report_switch(self, name + "_already", rig, [0.0, 0.0], [], False, 0, [], None, {"space": self.space})
        takes = control_takes(ctrl, b.get("bfa_rig_takes", "none"))
        holder_key = prop_key(holder, path)
        keys = [holder_key] + channels(ctrl, takes)
        write = wants_keys(context, self.keying)
        frame = scene.frame_current
        end = hold = None
        try:
            if write:
                if scene.frame_subframe:
                    raise Refuse("the current frame is between two frames")
                # 7179-keys-review: with time stretching the curves are read at another frame than the one shown
                if scene.render.frame_map_old != scene.render.frame_map_new:
                    raise Refuse("the scene uses Time Stretching, keys would land on other frames than the ones you see")
                check_keyable(rig, keys)
                end, hold = next_switch(rig, holder_key, frame, value)
                check_frames(rig, keys, {frame - 1, frame} | ({end, end - 1} if end is not None else set())
                             | later_key_frames(rig, keys[1:], frame, end))
        except Refuse as why:
            self.report({'ERROR'}, "Nothing changed: %s" % why)
            return {'CANCELLED'}
        upd(rig)
        wanted = visual(ctrl)
        seen = deform_state(rig)
        before = channel_values(ctrl, takes)
        state = pose_state([ctrl])
        later = {}
        if write and self.convert_later:
            xs = later_key_frames(rig, channels(ctrl, takes), frame, end)
            if hold is not None:
                # 7179-keys-review: only the operator's own hold keys go away; a hand key of the animator there is in the old
                # space and has to be converted like the others
                if not any(fc and key_index(fc, hold) is not None and fc.keyframe_points[key_index(fc, hold)].type != HOLD
                           for fc in (find_curve(rig, k) for k in channels(ctrl, takes))):
                    xs.discard(hold)
            elif end is not None and end - 1 > frame + EPS and later_key_frames(rig, channels(ctrl, takes), frame, None):
                xs.add(end - 1)
            # 7179-keys-review: the chain of converted keys starts from the value that F will get, not from the old one
            write_path(holder, path, value)
            upd(rig)
            set_matrix(rig, ctrl, wanted)
            old_ref, ref, world, authored = before, compatible(ctrl, channel_values(ctrl, takes), before), {}, {}
            write_path(holder, path, old)
            restore_pose(state)
            upd(rig)
            for x in sorted(xs):                    # where the control is now on each later key
                frame_at(scene, x)
                world[x], authored[x] = visual(ctrl), channel_values(ctrl, takes)
            for x in sorted(xs):                    # the same places written in the new space
                frame_at(scene, x)
                write_path(holder, path, value)
                upd(rig)
                set_matrix(rig, ctrl, world[x])
                expected = carried(ctrl, authored[x], old_ref, ref)
                ref = later[x] = compatible(ctrl, channel_values(ctrl, takes), expected)
                old_ref = authored[x]
            if xs:
                scene.frame_set(frame)
                restore_pose(state)
        write_path(holder, path, value)
        upd(rig)
        set_matrix(rig, ctrl, wanted)
        if takes != "all":                  # 7179-merge
            ctrl.scale = state[0][5]
        upd(rig)
        worst = deform_error(rig, seen)
        control_error = err(wanted, ctrl.matrix)
        count, frames, more = 0, [], 0
        if write:
            after = compatible(ctrl, channel_values(ctrl, takes), before)
            count, frames, more = write_switch(rig, frame, holder_key, holder.name, old, value, [(ctrl, takes, before, after)], end, hold, later)
            scene.frame_set(frame)
            worst = deform_error(rig, seen)
            control_error = err(wanted, ctrl.matrix)
        worst = [max(worst[0], control_error[0]), max(worst[1], control_error[1])]
        return report_switch(self, name, rig, worst, keys, write, count, frames, end,
                             {"space": self.space, "converted_frames": sorted(later), "shape_keys": more})


# ----------------------------------------------------------------------------------------------
# panel
# ----------------------------------------------------------------------------------------------
class VIEW3D_PT_bfa_rig(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Rig"

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and active_rig(context) is not None

    def draw(self, context):
        lay = self.layout
        d, part = active_part(context)
        if part is None:
            # REVIEW: say why when the description holds copied ids
            lay.label(text="Bones share description ids (copied bones?)" if d and d.duplicates else "Select a bone of a rig part")
            return
        if "bfa_rig_switch_bone" in part:
            pb, path, fk_val, ik_val = switch_info(d, part)
            lay.prop(pb, path, text="IK/FK (%g is IK)" % ik_val, slider=True)    # 7179-guess: polarity differs per rig
            col = lay.column(align=True)            # one button per line: the sidebar is narrow
            col.operator("bfa_rig.snap_ik_to_fk", icon='BONE_DATA')
            col.operator("bfa_rig.snap_fk_to_ik", icon='CON_KINEMATIC')
            col = lay.column(align=True)
            col.operator("bfa_rig.switch_ikfk", text="Switch to FK (keep pose)", icon='SNAP_ON').mode = 'FK'
            col.operator("bfa_rig.switch_ikfk", text="Switch to IK (keep pose)", icon='SNAP_ON').mode = 'IK'
            # 7179-keys: a refused switch has no redo panel, so the consent for a jump out of a half blend needs buttons
            if EPS < float(read_path(pb, path)) - min(fk_val, ik_val) < abs(ik_val - fk_val) - EPS:
                col = lay.column(align=True)
                col.label(text="Half IK, half FK: the pose may jump")
                for mode in ('FK', 'IK'):
                    op = col.operator("bfa_rig.switch_ikfk", text="Switch to %s anyway" % mode, icon='SNAP_ON')
                    op.mode, op.allow_jump = mode, True
        d2, part2, fb = follow_control(context)
        if fb is not None:
            current = [it for it in _space_items(None, context) if it[4] == int(read_path(d.bone(fb["bfa_rig_follow_bone"]), fb["bfa_rig_follow_path"]))]
            lay.operator_menu_enum("bfa_rig.switch_parent", "space", text="Parent: " + (current[0][1] if current else "?"), icon='CON_ARMATURE')


CLASSES = (BFA_RIG_OT_snap_ik_to_fk, BFA_RIG_OT_snap_fk_to_ik, BFA_RIG_OT_switch_ikfk, BFA_RIG_OT_switch_parent, VIEW3D_PT_bfa_rig)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
