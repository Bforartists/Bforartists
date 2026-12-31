# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The working session of Build Rig from Assets: the assets of one armature that have handles, the edits not applied yet,
and Build / Apply. Nothing in the scene changes until Build / Apply.

One session covers all situations: straight after a drop, adjusting a built asset, several of both at once. Every part
says for itself whether it is "new" (not built yet) or "built" (read from the armature). No handle is a gizmo object:
whoever edits them picks from the data as it is at the moment of the press.

Session (ADJ, a dict; empty = none):
  rig       name of the armature being edited
  parts     one dict per asset: uid, label, variant, kind ("new" / "built"), joint_names, sock_names,
            pos (name -> world position), pos0 (as guessed or stored), moved, twin (uid of the mirrored asset), turned
            (True after an odd number of Flip Root), and for a new one:
            state, defn, model (flat), objs {object: taken}, skin, parent, skin_info
  sel       uid of the active asset (its handles are lit) or None
  selected  set of (uid, anchor name): the handles picked for moving together
  undo/redo the session's own history (the file's undo is not touched while there is something in it)
"""
import itertools
import json
import textwrap
import time
import unicodedata
import bpy
from bpy.app.translations import pgettext_iface as iface_, pgettext_n as n_, pgettext_rpt as rpt_
from mathutils import Vector

from . import drop
from . import build as build_part
from . import attach
from . import limb

ADJ = {}              # the session
GROUP_SKIN_MAX = 4      # a group of at most this many meshes may be skinned; more is a pile of pieces: parenting only
MOVED_EPS = 0.0005    # an anchor that differs from the stored one by more than this (m) counts as changed
LINK_DISTANCE = 0.002  # anchors of two parts closer than this (m) at the start are one point (a shared socket)
# two joints of an asset are on one point, and it is not built, when they are closer than JOINT_GAP of its chain's length
# and were brought together, to less than JOINT_SHRUNK of the distance they were proposed at: the last joints of a long
# tail are that close by nature. Closer than JOINT_NONE of the length they are on one point in any case
JOINT_GAP = 0.02
JOINT_SHRUNK = 0.25
JOINT_NONE = 0.001
_uid = itertools.count(1)

# the translation context of the kit's short words that the program already has in another sense: a limb named "Arm" is
# not an armature, the button "Back" is not the rear side
KIT_CTX = "Rigging Kit"


def kit_(text, translate=iface_):
    """`text` in the kit's context; where that has no other wording for it, what `translate` makes of it"""
    found = iface_(text, KIT_CTX) if text else text
    return found if found != text else translate(text)


def kit_text(text):
    """the arguments that put `text` on a layout: translated here if the kit's context words it, else left to the
    layout, which looks it up in its own context"""
    found = iface_(text, KIT_CTX) if text else text
    return dict(text=found, translate=False) if found != text else dict(text=text)


def wrapped(text, width):
    """`text` in lines of at most `width` Latin letters. Chinese, Japanese and Korean letters are twice as wide, and
    without spaces between their words a line may end after any letter"""
    if text.isascii():
        return textwrap.wrap(text, width)

    def size(words):
        return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in words)
    lines, line = [], ""
    for word in text.split():
        if line and size(line) + 1 + size(word) <= width:
            line += " " + word
            continue
        if line and size(word) <= width:
            lines.append(line)
            line = ""
        elif line:
            line += " "
        for c in word:
            if size(line + c) > width:
                lines.append(line.rstrip())
                line = ""
            line += c
    return lines + [line] if line else lines


# the names the shipped assets show: written out, so that each has a translation entry
FRIENDLY = {"shoulder": n_("Shoulder"), "elbow": n_("Elbow"), "wrist": n_("Wrist"), "hand_tip": n_("Hand tip"),
            "hip": n_("Hip"), "knee": n_("Knee"), "ankle": n_("Ankle"), "toe_tip": n_("Toe tip"),
            "pelvis": n_("Hips"), "chest": n_("Chest"), "neck_base": n_("Neck base"), "spine_1": n_("Spine 1"),
            "spine_2": n_("Spine 2"), "root": n_("Root"), "tip": n_("Tip"),
            "sock_shoulder_L": n_("Shoulder socket l"), "sock_shoulder_R": n_("Shoulder socket r"),
            "sock_hip_L": n_("Hip socket l"), "sock_hip_R": n_("Hip socket r"), "sock_neck": n_("Neck socket")}
# joint names that carry a number: translated as a format, then filled in
NUMBERED = {"Bend": n_("Bend %d"), "Joint": n_("Joint %d"), "Tail": n_("Tail %d")}


def shown(name, translate):
    """a joint's friendly name in the interface language; `translate` is iface_ or rpt_. A name the artist typed has
    no entry and stays as it is"""
    head, _, number = name.rpartition(" ")
    if head in NUMBERED and number.isdigit():
        return translate(NUMBERED[head]) % int(number)
    return translate(name)


def lower_(translated, english):
    """a noun or phrase put into the middle of a sentence: lower case only while no translation is in use. Languages
    such as German write nouns with a capital, so a translated text is left as the translator wrote it"""
    return translated.lower() if translated == english else translated


def friendly(name):
    if name in FRIENDLY:
        return FRIENDLY[name]
    if name.startswith("sock_"):
        parts = name[5:].split("_")
        if len(parts) > 1:
            return (" ".join(parts[:-1]) + " socket " + parts[-1]).capitalize()
        return name[5:].capitalize() + " socket"
    return name.replace("_", " ").capitalize()


# --------------------------------------------------------------------------------------------- parts
def part_label(variant, side):
    """the label an asset is shown and built under, from its contract"""
    from . import contract
    return contract.label_of(variant, side)


def _view_state_from(part):
    """the state dict the preview draws, from the anchors of a part (joints in order, a spine's sockets as planned
    ones)"""
    pos = part["pos"]
    joints = [(n, Vector(pos[n]), 0.0) for n in part["joint_names"]]
    pts = [j[1] for j in joints]
    arc = [0.0]
    for a, b in zip(pts, pts[1:]):
        arc.append(arc[-1] + (b - a).length)
    joints = [(n, p, arc[i]) for i, (n, p, _s) in enumerate(joints)]
    r = part.get("radius", 0.03)
    socks = [(n[5:], Vector(pos[n]), part["socket_kinds"].get(n, ""), "", False) for n in part["sock_names"]]
    t = dict(ok=True, reason="", part=part["variant"], points=pts, radii=[r] * len(pts), arc=arc, length=arc[-1],
             bends=[], joints=joints, hinted=False, obj=None, c0=pts[0], r0=r, root_end="", tip_end="-",
             finder="adjust", casts=0, ms=0.0, socket_points=socks)
    return dict(kind="ok", tube=t, sockets=[], socket_index=None, reason="", variant=part["variant"], ray=None,
                target=None, targets=None, attach=None)


def part_from_state(state, defn, label=None):
    t = state["tube"]
    variant = state["variant"]
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    body = t.get("obj")
    if body is None and state.get("targets"):
        body = bpy.data.objects.get(state["targets"][0])
    side = drop.side_of(state, body, fs)
    pos = {n: Vector(p) for n, p, _s in t["joints"]}
    sock = {}
    for name, p, kind, _side, _est in t.get("socket_points", []):
        pos["sock_" + name] = Vector(p)
        sock["sock_" + name] = kind
    part = dict(label=part_label(variant, side), variant=variant, side=side, defn=defn, state=state, kind="new",
                joint_names=[n for n, _p, _s in t["joints"]],
                sock_names=["sock_" + sp[0] for sp in t.get("socket_points", [])], socket_kinds=sock, pos=pos,
                pos0={k: v.copy() for k, v in pos.items()}, moved=set(), rig=None, coll=None,
                radius=float(t.get("r0", 0.03)), flip_bend=False, flip0=False)
    cv = _contract_variant(variant)
    if cv is not None and cv.get("rest") and len(cv["rest"]) == len(part["joint_names"]):
        # the part's own shape: the bend arrow and Flip bend use it
        part["rest"], part["hint"] = cv["rest"], cv.get("hint")
        part["armature_builder"] = defn.get("builder") == "armature"
    part["view_state"] = _view_state_from(part)
    return part


def _contract_variant(variant):
    from . import contract
    r = contract.REG.get(variant)
    return r["variant"] if r else None


def anchors_from_bones(rig, coll, rec, stored):
    """So that free bone edits are not lost. The landmark of a recipe is the head (or tail) of the bones whose recipe
    expression is that landmark (fk_forearm starts at `elbow`, fk_hand ends at `hand_tip`). Where such a bone no longer
    sits on the stored anchor (more than 1 mm: an edit in Edit Mode) the anchor is read from the bone, the one that
    moved most when several bones share the landmark. -> {landmark: rig-space Vector}"""
    made = json.loads(coll["bfa_rigging_bones"]) if "bfa_rigging_bones" in coll else []
    s_, S_ = coll.get("bfa_rigging_suffix", ""), coll.get("bfa_rigging_suffix_cap", "")
    out = {}
    for lm, st in stored.items():
        best = None
        for b in rec.get("bones", []):
            name = b["name"].replace("{s}", s_).replace("{S}", S_)
            if name not in made or name not in rig.data.bones:
                continue
            bone = rig.data.bones[name]
            if b["head"].strip() == lm:
                q = Vector(bone.head_local)
            elif b["tail"].strip() == lm:
                q = Vector(bone.tail_local)
            else:
                continue
            d = (q - Vector(st)).length
            if best is None or d > best[0]:
                best = (d, q)
        if best is not None and best[0] > 0.001:
            out[lm] = best[1]
    return out


def part_from_rig(rig, coll):
    """a built part of a kit rig, from the anchors stored on its collection (rig space -> world)"""
    anchors = json.loads(coll["bfa_rigging_anchors"])
    rec = json.loads(coll["bfa_rigging_recipe"])
    variant = coll.get("bfa_rigging_variant", rec.get("part", "arm"))
    Mw = rig.matrix_world
    pos = {k: Mw @ Vector(v) for k, v in anchors.items()}
    pos0 = {k: v.copy() for k, v in pos.items()}
    edited = anchors_from_bones(rig, coll, rec, anchors)
    for k, v in edited.items():
        pos[k] = Mw @ v
    names = list(rec.get("landmarks", anchors.keys()))
    jn = [n for n in names if not n.startswith("sock_") and n in pos]
    sn = [n for n in names if n.startswith("sock_") and n in pos]
    side = coll.get("bfa_rig_side", "")
    kinds = {}
    for so in rec.get("sockets_out", []):
        kinds["sock_" + so["bone"].replace("SOCK-", "").replace("{s}", "").replace(".", "_")] = so["kind"]
    moved = set(json.loads(coll["bfa_rigging_moved"])) if "bfa_rigging_moved" in coll else set()
    options = dict(skin=bool(coll.get("bfa_rigging_skin", 0)), parent=bool(coll.get("bfa_rigging_parent", 0)))
    flip = bool(coll.get("bfa_rigging_flip", 0))
    part = dict(label=coll.name, variant=variant, side=side, defn=None, state=None, kind="built", joint_names=jn,
                sock_names=sn, socket_kinds=kinds, pos=pos, pos0=pos0, moved=moved | set(edited),
                edited=sorted(edited), rig=rig.name, coll=coll.name,
                radius=float(coll.get("bfa_rigging_envelope_radius", 0.03)), options=options,
                mesh=coll.get("bfa_rigging_mesh", ""), guess_text=coll.get("bfa_rigging_guess_text", ""),
                flip_bend=flip, flip0=flip)
    if coll.get("bfa_rigging_builder") == "armature" and "bfa_rigging_fit" in coll:
        fit = json.loads(coll["bfa_rigging_fit"])
        part["rest"], part["hint"], part["armature_builder"] = fit["rest"], fit["hint"], True
    if "bfa_rigging_flat_plane" in coll:          # built flat: handles keep moving on that plane
        part["flat_plane"] = list(coll["bfa_rigging_flat_plane"])
    from . import mirror
    if mirror.PLANE in coll:          # the mirror this asset's pair uses (a turned model)
        part["across"] = tuple(coll[mirror.PLANE])
    part["view_state"] = _view_state_from(part)
    part["moved0"] = set(part["moved"])          # what Cancel puts back
    return part


def sync_part(part):
    """write the anchors back into what the preview and the build read"""
    part["view_state"] = _view_state_from(part)
    st = part.get("state")
    if st is not None:
        t = st["tube"]
        arc = [0.0]
        pts = [part["pos"][n] for n in part["joint_names"]]
        for a, b in zip(pts, pts[1:]):
            arc.append(arc[-1] + (b - a).length)
        t["joints"] = [(n, Vector(part["pos"][n]), arc[i]) for i, n in enumerate(part["joint_names"])]
        t["points"] = [Vector(p) for p in pts]
        t["arc"], t["length"] = arc, arc[-1]
        t["socket_points"] = [(sp[0], Vector(part["pos"].get("sock_" + sp[0], sp[1])), sp[2], sp[3],
                               False if "sock_" + sp[0] in part["moved"] else sp[4])
                              for sp in t.get("socket_points", [])]


def snap_to_middle(context, region, rv3d, mouse, names, depth_limit=None):
    """The middle of the target along the view ray through the mouse: from the first entry to the last exit across ALL
    the target objects that lie within `depth_limit` of the first entry (a limb of many pieces: the middle of the whole
    limb, not of the front piece; the limit keeps a torso behind an arm out). With a single surface inside the limit
    the next surface of the same object is the exit. None when the ray misses every target."""
    o, d = drop.RegionView(region, rv3d).ray_at(mouse)
    dg = context.evaluated_depsgraph_get()
    hits = placement_hits(dg, o, d, names)
    if not hits:
        return None
    if depth_limit is None:
        depth_limit = 2.0 * context.window_manager.bfa_rig_max_radius
    return middle_of_hits(hits, depth_limit)


def middle_of_hits(hits, depth_limit):
    """the rule of snap_to_middle on a list of ray hits (near to far; dicts with location, normal, obj, t)"""
    if not hits:
        return None
    t0 = hits[0]["t"]
    within = [h for h in hits if h["t"] - t0 <= depth_limit]
    if len(within) >= 2:
        return (within[0]["location"] + within[-1]["location"]) / 2
    first = hits[0]
    same = [h for h in hits if h["obj"] == first["obj"]]
    if len(same) >= 2:
        return (same[0]["location"] + same[1]["location"]) / 2
    return same[0]["location"] - same[0]["normal"] * 0.005


def placement_hits(dg, o, d, names):
    from . import placement
    hits = placement.all_hits(dg, o, d, 1.0e4)
    return [h for h in hits if h["obj"] is not None and h["obj"].name in names]


def ui_scale():
    try:
        return max(0.5, float(bpy.context.preferences.view.ui_scale))
    except AttributeError:          # no preferences in a restricted context
        return 1.0


def px_world(region, rv3d, pos, px):
    """world length of `px` pixels at the depth of `pos`"""
    v = rv3d.perspective_matrix @ Vector((pos.x, pos.y, pos.z, 1.0))
    w = abs(v.w) if rv3d.is_perspective else 1.0
    return px * 2.0 * w / max(region.width * rv3d.window_matrix[0][0], 1e-9)


def bend_arrow(part):
    """polylines of the arrow at the elbow / knee: where the joint bends to (the pole direction of the IK). For an
    asset with its own rest shape it is the bend direction of the refit's frames (the part's own bend side, the placed
    one or the flipped one)"""
    jn = part["joint_names"]
    if part.get("rest") and len(jn) >= 3:
        from . import refit
        rest = [Vector(p) for p in part["rest"]]
        placed = [Vector(part["pos"][n]) for n in jn]
        hint = Vector(part["hint"]) if part.get("hint") else None
        d, _decided = refit.bend_direction(rest, hint, placed, bool(part.get("flip_bend")))
        L = sum((b - a).length for a, b in zip(placed, placed[1:]))
        e = placed[1]
        ax = (placed[-1] - placed[0]).normalized()
        tip = e + d * 0.28 * L
        side = d.cross(ax).normalized() * 0.035 * L if d.cross(ax).length > 1e-9 else Vector((0, 0, 0))
        back = d * 0.05 * L
        return [[e.copy(), tip], [tip - back + side, tip, tip - back - side]]
    if limb.preset_of(part["variant"]) not in ("arm", "leg") or len(jn) < 3:
        return []
    a, e, w = (part["pos"][n] for n in jn[:3])
    ax = w - a
    if ax.length < 1e-6:
        return []
    ax.normalize()
    bend = (e - a) - ax * (e - a).dot(ax)
    L = (e - a).length + (w - e).length
    if bend.length < 1e-4 * max(L, 1e-6):
        return []
    bend.normalize()
    tip = e + bend * 0.28 * L
    side = bend.cross(ax).normalized() * 0.035 * L
    back = bend * 0.05 * L
    return [[e.copy(), tip], [tip - back + side, tip, tip - back - side]]


def reskin(rig, coll, mesh, deform_bones, part, held=None):
    """automatic weights again for the deform bones of a rebuilt asset, on the mesh it was skinned to: the new weights
    are blended in around the asset over the old ones (the same code an asset added to a rig uses: old weights scaled
    down by what the new bones take), and every vertex is made to sum to 1 again. Weights beyond the asset's reach are
    not touched."""
    r = float(coll.get("bfa_rigging_envelope_radius", 0.04))
    bind = build_part.bind_mesh(mesh, rig, deform_bones, False, 1.5 * r, None, held=held)
    fin = build_part.finalize_weights(mesh, rig, deform_bones, False, limb.preset_of(part["variant"]) == "spine", None,
                                      reach=1.6 * 1.5 * r)
    return dict(bind=bind.get("mode"), sum_min=fin.get("sum_min"), sum_max=fin.get("sum_max"))


# --------------------------------------------------------------------------------------------- the session
def active():
    return bool(ADJ.get("parts"))


def _redraw():
    wm = bpy.context.window_manager
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                for r in a.regions:
                    r.tag_redraw()


def rig_of():
    """the armature of the session or None. A new armature that took the name of a deleted one is another one"""
    ob = bpy.data.objects.get(ADJ.get("rig") or "")
    return ob if ob is not None and ob.session_uid == ADJ.get("rig_uid") else None


def parts():
    return ADJ.get("parts", [])


def part(uid):
    return next((p for p in parts() if p["uid"] == uid), None)


def current():
    """the active asset or None"""
    return part(ADJ.get("sel"))


def changed(p):
    """a built asset whose handles or bend side differ from what the armature holds"""
    return p["kind"] == "built" and (bool(moved_anchors(p)) or bool(p.get("flip_bend")) != bool(p.get("flip0")))


def pending_new():
    return [p for p in parts() if p["kind"] == "new"]


def pending():
    """what Build / Apply would do: the assets not built yet and the built ones that were changed"""
    return pending_new() + [p for p in parts() if changed(p)]


def open_session(rig):
    """an empty session for this armature (an existing one for it is kept)"""
    name, uid = (rig.name, rig.session_uid) if rig is not None else (None, None)
    if "parts" in ADJ and (ADJ.get("rig"), ADJ.get("rig_uid")) == (name, uid):
        return
    ADJ.clear()
    ADJ.update(rig=name, rig_uid=uid,
               parts=[], sel=None, selected=set(), undo=[], redo=[], snap=[], hot=None, hover=None,
               started=time.perf_counter())


def end_session(context=None, quiet=False):
    if not ADJ:
        return
    had = len(pending())
    ADJ.clear()
    from . import flat_ui
    flat_ui._batches.clear()          # the area fills of the limbs that waited
    _redraw()
    if not quiet and bpy.app.debug_python:
        print("BFA_RIG session ended (%d not applied)" % had)


def select(uid, keep_handles=False):
    """make this asset the active one"""
    ADJ["sel"] = uid
    p = part(uid)
    if not keep_handles:
        ADJ["selected"] = {k for k in ADJ["selected"] if k[0] == uid}
    ADJ["flat_model"] = p.get("model") if p is not None else None
    _redraw()


def compute_links():
    """anchors of different assets on the same point are one: moving the shared shoulder socket moves the arm's
    shoulder too. The points count where they are now, not where each asset started, so that a limb dropped on a socket
    that had been moved first is linked to it"""
    flat = [(p["uid"], n, p["pos"][n]) for p in parts() for n in p["joint_names"] + p["sock_names"]]
    links = []
    for i, (ua, na, pa) in enumerate(flat):
        for ub, nb, pb in flat[i + 1:]:
            # flat limbs share no handle: two that start near each other stay two
            if (ua != ub and (pa - pb).length < LINK_DISTANCE and not _flat_uid(ua)
                    and not _left_behind(ua, na, nb) and not _left_behind(ub, nb, na)):
                links.append(((ua, na), (ub, nb)))
    ADJ["links"] = links


def _left_behind(uid, name, other):
    """the far end of a turned limb, lying on the socket its root was plugged into, is not plugged into it: moving
    the socket must not drag the hand along"""
    p = part(uid)
    return bool(p is not None and p.get("turned") and other.startswith("sock_") and name in p["joint_names"][1:])


def _flat_uid(uid):
    p = part(uid)
    return p is not None and p.get("model") is not None


def move_anchor(uid, name, pos, mirrored=True):
    """set an anchor, the anchors linked to it and with X-Axis Mirror their counterparts to a world position"""
    from . import mirror
    group = {(uid, name)}
    for a, b in ADJ.get("links", []):
        if a in group or b in group:
            group |= {a, b}
    for (u, n) in group:
        p = part(u)
        if p is None:
            continue
        p["pos"][n] = Vector(pos)
        p["moved"].add(n)
        sync_part(p)
        if mirrored:
            mirror.follow(p, n)


def moved_anchors(p):
    """names whose position differs from where the asset started"""
    return [n for n in p["joint_names"] + p["sock_names"] if (p["pos"][n] - p["pos0"][n]).length > MOVED_EPS]


def _turn(p):
    """the joints of one waiting asset take each other's places in reverse order. Everything kept by joint name turns
    with the places (the proposed place, the mark of a hand-moved joint, the distance from the mirrored twin, the
    picked handles), so no two joints end on one point and turning twice gives back exactly what was there"""
    names = p["joint_names"]
    back = dict(zip(names, names[::-1]))
    for key in ("pos", "pos0"):
        was = {n: p[key][n] for n in names}
        p[key].update({n: was[back[n]] for n in names})
    p["moved"] = {back.get(n, n) for n in p["moved"]}
    if p.get("apart"):
        p["apart"] = {back.get(n, n): v for n, v in p["apart"].items()}
    ADJ["selected"] = {(u, back.get(n, n) if u == p["uid"] else n) for u, n in ADJ["selected"]}
    p["turned"] = not p.get("turned")
    sync_part(p)


def can_flip(p):
    """has this asset a root to turn round: a waiting one has, but not the spine of a flat character: its torso is read
    from the hips up"""
    return p is not None and p["kind"] == "new" and not (p.get("model") or {}).get("spine")


def flip_root(p):
    """the other end of a waiting limb is its root now; with X-Axis Mirror on, its twin's too"""
    from . import mirror
    push_history()
    q = mirror.twin_of(p)
    _turn(p)
    # a built twin keeps the root it was built with
    if q is not None and mirror.on() and q["kind"] == "new":
        _turn(q)
    compute_links()          # a link is between points: the root may have left a socket, or landed on another one
    _redraw()


# ------------------------------------------------------------------------------------------- what cannot be built
def joints_together(p):
    """the names of the two closest joints of an asset when they are on one point for its size, else None"""
    names = p["joint_names"]
    pts = [p["pos"][n] for n in names]
    if len(pts) < 2:
        return None
    length = sum((b - a).length for a, b in zip(pts, pts[1:]))
    were = [p["pos0"][n] for n in names]
    close = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            d = (pts[i] - pts[j]).length
            if d <= max(JOINT_NONE * length, min(JOINT_GAP * length, JOINT_SHRUNK * (were[i] - were[j]).length)):
                close.append((d, i, j))
    if not close:
        return None
    _d, i, j = min(close)
    return names[i], names[j]


def held_back():
    """what waits for Build / Apply but cannot be built as it stands"""
    return [p for p in pending() if joints_together(p)]


def together_words(p):
    """why an asset is held back and what to do, the one sentence of the report and of the guide"""
    a, b = (lower_(shown(friendly(n), rpt_), shown(friendly(n), str)) for n in joints_together(p))
    if p["kind"] == "new":
        words = rpt_("%s: %s and %s are on the same point. Move one of them, then build.")
    else:
        words = rpt_("%s: %s and %s are on the same point. Move one of them, then apply.")
    return words % (p["label"], a, b)


# --------------------------------------------------------------------------- history (the file is not changed)
def snapshot():
    from . import flat_ui          # and the pieces of a flat limb
    data = [({k: v.copy() for k, v in p["pos"].items()}, set(p["moved"]), bool(p.get("flip_bend")),
             dict(p.get("objs", {})), p.get("skin"), p.get("parent"),
             # what Flip Root turns besides the positions; the twin stays last (keep.py reads it there)
             ({k: v.copy() for k, v in p["pos0"].items()}, dict(p.get("apart") or {}), bool(p.get("turned"))),
             p.get("twin")) for p in parts()]
    return dict(parts=list(parts()), sel=ADJ.get("sel"), selected=set(ADJ.get("selected", ())),
                flat_model=flat_ui.snapshot(), data=data)


def restore(snap):
    from . import flat_ui
    ADJ["parts"] = list(snap["parts"])
    flat_ui.restore(snap.get("flat_model"))
    for p, (pos, moved, flip, objs, skin, parent, turn, twin) in zip(ADJ["parts"], snap["data"]):
        p["pos"] = {k: v.copy() for k, v in pos.items()}
        p["moved"], p["flip_bend"], p["twin"] = set(moved), flip, twin
        if p["kind"] == "new":
            p["objs"], p["skin"], p["parent"] = dict(objs), skin, parent
            pos0, apart, p["turned"] = turn
            p["pos0"] = {k: v.copy() for k, v in pos0.items()}
            if apart or "apart" in p:
                p["apart"] = dict(apart)
        sync_part(p)
    ADJ["selected"] = set(snap["selected"])
    compute_links()
    select(snap["sel"], keep_handles=True)


def push_history():
    ADJ.setdefault("undo", []).append(snapshot())
    ADJ["redo"] = []


def drop_history():
    """the step pushed last turned out to change nothing"""
    if ADJ.get("undo"):
        ADJ["undo"].pop()


def history_undo():
    st = ADJ.get("undo", [])
    if not st:
        return rpt_("Nothing to undo in the handles")
    ADJ.setdefault("redo", []).append(snapshot())
    restore(st.pop())
    return rpt_("Undone (%d left)") % len(st)


def history_redo():
    rd = ADJ.get("redo", [])
    if not rd:
        return rpt_("Nothing to redo in the handles")
    ADJ.setdefault("undo", []).append(snapshot())
    restore(rd.pop())
    return rpt_("Redone")


# --------------------------------------------------------------------------- the built assets of the armature
def asset_colls(rig):
    return [c for c in rig.data.collections_all if "bfa_rigging_anchors" in c and "bfa_rigging_recipe" in c]


def has_assets(rig):
    return rig is not None and bool(asset_colls(rig))


def _signature(rig, coll):
    """what the armature holds of one asset: the stored anchors and where its bones are now (a bone moved by hand in
    Edit Mode changes it)"""
    names = json.loads(coll.get("bfa_rigging_bones", "[]"))

    def at(v):
        return tuple(round(x, 4) for x in v)

    bones = tuple((n, at(rig.data.bones[n].head_local), at(rig.data.bones[n].tail_local))
                  for n in names if n in rig.data.bones)
    return (coll["bfa_rigging_anchors"], bones, tuple(round(x, 5) for row in rig.matrix_world for x in row))


def sync_built(context, rig):
    """the session's "built" parts = the assets the armature holds now. A part whose asset did not change keeps its
    unapplied handle edits."""
    from . import mirror
    open_session(rig)
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    old = {p["coll"]: p for p in parts() if p["kind"] == "built"}
    built, fresh = [], False
    for c in asset_colls(rig):
        sig = _signature(rig, c)
        p = old.get(c.name)
        if p is None or p["sig"] != sig:
            try:
                p = part_from_rig(rig, c)
            except Exception as ex:          # asked at every change of the armature: no report, which would repeat
                if bpy.app.debug_python:
                    print("BFA_RIG: the asset %s cannot be read: %s" % (c.name, ex))
                continue
            p["uid"], p["sig"], p["twin"], p["kind"] = next(_uid), sig, None, "built"
            # bones moved by hand are where the handles start, not a change that waits for Apply
            p["pos0"] = {k: v.copy() for k, v in p["pos"].items()}
            fresh = True
        built.append(p)
    new = pending_new()
    if fresh or len(built) != len(old):
        ADJ["parts"] = built + new
        ADJ["selected"] = {k for k in ADJ["selected"] if part(k[0]) is not None}
        if not new:          # with something waiting the handle history stays
            ADJ["undo"], ADJ["redo"] = [], []
        mirror.pair_built(rig)
        compute_links()
        if current() is None:
            ADJ["sel"], ADJ["flat_model"] = None, None
            guess = _asset_of_active_bone(rig)
            p = next((q for q in built if q["coll"] == guess), None)
            if p is not None:
                select(p["uid"])
        _redraw()


def _asset_of_active_bone(rig):
    """the built asset the active bone belongs to (its collection's name), or None"""
    b = rig.data.edit_bones.active if rig.mode == 'EDIT' else rig.data.bones.active
    if b is None:
        return None
    for c in asset_colls(rig):
        if b.name in json.loads(c.get("bfa_rigging_bones", "[]")):
            return c.name
    if "bfa_rig_part" in b:
        for c in asset_colls(rig):
            if "bfa_rig_id" in c and int(c["bfa_rig_id"]) == int(b["bfa_rig_part"]):
                return c.name
    return None


# --------------------------------------------------------------------------------------------- a drop adds an asset
def is_rigged(obj):
    """True when the object, or one of its ancestors, hangs from a bone of a rig of the kit (a piece an earlier part
    already took)"""
    o = obj
    while o is not None:
        up = o.parent
        if up is not None and o.parent_type == 'BONE' and up.type == 'ARMATURE' and up.data.get("bfa_rigging_kit"):
            return True
        o = o.parent
    return False


def lies_along(obj, chain):
    """the middle of the object is near the chain of joints (a quarter of its length) and it is no bigger than the
    limb"""
    length = sum((b - a).length for a, b in zip(chain, chain[1:]))
    c = attach.piece_point(obj)
    near = min((c - _closest_on(a, b, c)).length for a, b in zip(chain, chain[1:]))
    corners = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
    size = max((a - b).length for a in corners for b in corners)
    return near <= 0.25 * length and size <= 1.3 * length


def _closest_on(a, b, p):
    d = b - a
    return a + d * max(0.0, min(1.0, (p - a).dot(d) / max(d.length_squared, 1e-12)))


def _builds_into(state, rig):
    """the armature a waiting asset goes into: the one of the session, else the one of the socket or bone it was dropped
    on; None for a new armature"""
    if rig is not None:
        return rig
    i = state.get("socket_index")
    name = state["sockets"][i]["armature"] if i is not None else (state.get("attach") or {}).get("rig")
    return bpy.data.objects.get(name or "")


def _new_record(context, state, defn):
    if state.get("flat") is not None:
        # two limbs of one kind that read as the same side are a pair, one L and one R
        from . import flat_ui
        flat_ui.settle_pair(state["flat"])
        return _record(context, state, defn)
    p = _record(context, state, defn)
    _settle_mesh_pair(p)
    return p


def _settle_mesh_pair(p):
    """The side is read from the mesh object's own origin, so on a model away from it a left and a right arm dropped
    one by one would read as the same side. When an asset of the same kind and side is there on the same mesh and the
    middle of the mesh lies between the two, each gets its true side: L is +X, as everywhere"""
    from . import mirror
    ob = bpy.data.objects.get(p.get("obj_name") or "")
    if ob is None or p["side"] not in ("L", "R"):
        return
    inv = ob.matrix_world.inverted()
    mid = sum(c[0] for c in ob.bound_box) / 8.0

    def x(q):
        return (inv @ q["pos"][q["joint_names"][0]]).x - mid

    for q in parts():
        same = (q.get("obj_name") or q.get("mesh")) == ob.name
        if same and q["variant"] == p["variant"] and q["side"] == p["side"] and x(p) * x(q) < 0.0:
            # one of several bodies in the mesh, or one with a prop: named by its own middle, both may be the left one
            if any(mirror.body_middle(rig_of(), ob.matrix_world, [ob], [r["pos"][n] for n in r["joint_names"]])
                   for r in (p, q)):
                return
            for r in (p, q):
                side = "L" if x(r) > 0.0 else "R"
                if side != r["side"] and r["kind"] == "new":          # a built one keeps its name
                    r["side"], r["side_set"], r["label"] = side, True, part_label(r["variant"], side)
            return


def _record(context, state, defn):
    """the part of a drop state with its own choices (which objects follow, skin or not): several assets wait for one
    Build, so none of it can live in the session"""
    p = part_from_state(state, defn)
    p["uid"], p["twin"], p["kind"] = next(_uid), None, "new"
    model = state.get("flat")
    g = state.get("guess") or {}
    p["guess_kind"], p["guess_text"], p["rigged"] = g.get("kind"), g.get("text", ""), 0
    b = state.get("bias") or {}
    p["bias_note"] = rpt_("turned over: %s") % b["why"] if b.get("turned") else ""
    i = state.get("socket_index")
    p["socket_ref"] = state["sockets"][i]["bone"] if i is not None else None
    t = state["tube"]
    p["obj_name"] = t["obj"].name if t.get("obj") is not None else None
    if model is not None:          # a flat limb names its pieces in the model
        p["model"] = model
        p["objs"], p["skin"], p["parent"] = {}, False, True
        p["skin_info"] = dict(offered=False, default=False, warning=None, reasons=["flat target"])
        return p
    named = [bpy.data.objects.get(n) for n in (state.get("targets") or [])]
    objs = [o for o in named if o is not None and o.type == 'MESH']
    skin = None
    found = g.get("kind") != "default"          # the asset's own shape, placed by hand, says nothing about the mesh
    own = context.edit_object if context.mode == 'EDIT_ARMATURE' else None
    into = _builds_into(state, own)
    if len(objs) == 1:
        skin = attach.skin_info(objs[0], context.evaluated_depsgraph_get(), found, own=own, into=into)
    elif 1 < len(objs) <= GROUP_SKIN_MAX:
        # off by default where binding would touch somebody else's work, the same rule as for one mesh
        each = [attach.skin_info(o, context.evaluated_depsgraph_get(), found, own=own, into=into) for o in objs]
        why = next((i["warning"] for i in each if not i["default"] and i["warning"]), None) if found else None
        refused = next((i["refused"] for i in each if i["refused"]), None)
        skin = dict(offered=all(i["offered"] for i in each), default=found and why is None,
                    reasons=[rpt_("several objects")], refused=refused,
                    warning=why or rpt_("several objects: each is skinned on its own, "
                                        "weights are not shared across them"))
    elif len(objs) > 1:
        skin = dict(offered=False, default=False, reasons=[rpt_("several objects")],
                    warning=rpt_("skinning is not offered for a pile of pieces: they are parented rigidly instead"))
    p["skin_info"] = skin or {}
    p["objs"] = {o.name: len(objs) >= 2 and not is_rigged(o) for o in objs}
    if len(objs) < 2:
        p["objs"] = {o.name: False for o in objs}
    if len(objs) > GROUP_SKIN_MAX:
        # a limb takes only the pieces that lie along it: taking every piece of a character would hang head, pack and
        # body from a leg bone, and the character would come apart when posed
        chain = [p["pos"][n] for n in p["joint_names"]]
        p["objs"] = {o.name: bool(p["objs"][o.name]) and lies_along(o, chain) for o in objs}
    p["rigged"] = sum(1 for o in objs if is_rigged(o))
    p["parent"] = len(objs) >= 2 and any(p["objs"].values())
    p["skin"] = bool(p["skin_info"].get("default", False))
    from . import mirror
    across = mirror.model_across(rig_of(), objs)          # read at the drop: the mesh may move while it waits
    if across is not None:
        p["across"] = across
    return p


def unique_label(p):
    """the same limb dropped twice is two assets with two names, numbered as data names are: Leg.L, Leg.L.001"""
    used = {q["label"] for q in parts() if q is not p}
    base, k = p["label"], 1
    while p["label"] in used:
        p["label"], k = "%s.%03d" % (base, k), k + 1


def add_new(context, state, defn):
    """One more asset from a drop: it gets handles, nothing is built. With the armature's X-Axis Mirror on, the other
    side comes with it. -> (part, message or "")"""
    from . import mirror
    rig = context.edit_object if context.mode == 'EDIT_ARMATURE' else None
    open_session(rig)
    push_history()
    p = _new_record(context, state, defn)
    unique_label(p)
    ADJ["parts"].append(p)
    note = ""
    if rig is not None and rig.data.use_mirror_x:
        q, note = mirror.partner_for(context, rig, p)
        if q is not None:
            ADJ["parts"].append(q)
    held = {o.name for o in bpy.data.objects
            if o.type == 'MESH'
            and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)} if rig else set()
    ADJ["snap"] = sorted(set(ADJ.get("snap", [])) | set(p["objs"]) | held)
    compute_links()
    ADJ["selected"] = set()
    select(p["uid"])
    ADJ["ask_parent"] = False
    drop.ensure_highlights(context.evaluated_depsgraph_get(), list(p["objs"]))
    return p, note


def remove_new(uid):
    """take an unbuilt asset (and its mirrored twin when the mirror is on) out of the session. Ctrl+Z brings it back"""
    from . import mirror
    push_history()
    gone = {uid}
    p = part(uid)
    q = mirror.twin_of(p)
    if q is not None and q["kind"] == "new" and mirror.on():
        gone.add(q["uid"])
    ADJ["parts"] = [x for x in parts() if x["uid"] not in gone]
    ADJ["selected"] = {k for k in ADJ["selected"] if k[0] not in gone}
    compute_links()
    ADJ["ask_parent"] = False
    rest = pending_new() or parts()
    select(rest[-1]["uid"] if rest else None)
    return p["label"]


def cancel():
    """give up what is not applied: unbuilt assets go, moved handles of built ones go back. The step is kept in the
    handle history, which brings it all back"""
    if not pending():
        return 0
    n = len(pending())
    push_history()
    ADJ["parts"] = [p for p in parts() if p["kind"] == "built"]
    for p in parts():
        p["pos"] = {k: v.copy() for k, v in p["pos0"].items()}
        p["moved"] = set(p.get("moved0", p["moved"]))
        p["flip_bend"] = p.get("flip0", False)
        sync_part(p)
    ADJ["selected"] = set()
    ADJ["ask_parent"] = False
    compute_links()
    select(None)
    return n


# --------------------------------------------------------------------------------------------- Build / Apply
def _skinned_to_a_kit_rig(obj):
    rigs = [m.object for m in obj.modifiers if m.type == 'ARMATURE']
    if obj.parent_type == 'OBJECT':
        rigs.append(obj.parent)
    return any(r is not None and r.type == 'ARMATURE' and r.data.get("bfa_rigging_kit") for r in rigs)


def taken_objects(p):
    named = [bpy.data.objects.get(n) for n, taken in p.get("objs", {}).items() if taken]
    return [o for o in named if o is not None and o.type == 'MESH']


def root_bone_socket(rig):
    """An armature with no asset yet has no socket; its root bone is offered as the first one -> bone name or None.
    The untouched starter bone of Add > Armature > Rig from Assets is not offered: the first build removes it."""
    from . import entry
    if rig is None or has_assets(rig):
        return None
    bones = rig.data.edit_bones if rig.mode == 'EDIT' else rig.data.bones
    roots = [b for b in bones if b.parent is None]
    if not roots:
        return None
    if entry.STARTER_KEY in rig.data and rig.mode == 'EDIT' and entry.starter_untouched(rig.data):
        return None
    return roots[0].name


def waiting_sockets(rig, kinds):
    """the sockets of the assets that wait for Build on `rig`, in the form drop.find_sockets gives for built ones,
    under the bone name they will be built as: a limb can be dropped on a spine that is not built yet and follows it
    (the links and _replug do the rest)"""
    if ADJ.get("rig") != rig.name:
        return []
    kinds = [k.strip() for k in kinds.split(",")]
    out = []
    for p in pending_new():
        for n in p["sock_names"]:
            if p["socket_kinds"].get(n) not in kinds:
                continue
            base, _, side = n[5:].rpartition("_")
            if side not in ("L", "R", "C"):
                base, side = n[5:], "C"
            bone = "SOCK-%s.%s" % (base, side) if side in ("L", "R") else "SOCK-%s" % base
            pos = Vector(p["pos"][n])
            x = (rig.matrix_world.inverted() @ pos).x
            if p["socket_kinds"][n] == "leg_root" or side == "C":
                aim = Vector((0.0, 0.0, -1.0))
            else:
                aim = Vector((1.0 if x >= 0 else -1.0, 0.0, 0.0))
            label = "%s: %s %s" % (p["label"], base.replace("_", " "), side if side != "C" else "")
            out.append(dict(label=label, pos=pos, armature=rig.name, bone=bone, side=side, kind=p["socket_kinds"][n],
                            dir=rig.matrix_world.to_3x3() @ aim, waiting=p["uid"]))
    return out


def plug_of(p, socks):
    """the index in `socks` of the socket a new limb will be parented to at Build, else None (the armature's root
    bone): the one it was dropped on, unless its root was dragged away from there, else the nearest on its own side
    within reach"""
    pos = [p["pos"][n] for n in p["joint_names"]]
    length = sum((b - a).length for a, b in zip(pos, pos[1:]))
    reach = max(drop.REACH, 0.3 * length)
    k = next((i for i, s in enumerate(socks) if s["bone"] == p.get("socket_ref")), None)
    # a root taken away by hand or by Flip Root leaves the socket it was dropped on
    left = p["joint_names"][0] in p["moved"] or p.get("turned")
    if k is not None and left and (Vector(socks[k]["pos"]) - pos[0]).length > reach:
        k = None
    if k is None:
        near = [i for i in range(len(socks)) if drop.same_side(socks, i, pos[1] if len(pos) > 1 else pos[0])]
        if near:
            i = min(near, key=lambda i: (Vector(socks[i]["pos"]) - pos[0]).length)
            if (Vector(socks[i]["pos"]) - pos[0]).length <= reach:
                k = i
    return k


def attached_words(p):
    """where a waiting limb will plug in, in words; "" for a spine and for anything built"""
    if p is None or p["kind"] != "new" or p["state"] is None:
        return ""
    fs = limb.finder_spec(p["variant"], (p["defn"].get("finders") or {}).get(p["variant"]))
    rig = rig_of()
    if fs["kind"] == "trunk" or rig is None:
        return ""
    plug = p["defn"]["plug"]
    socks = [s for s in drop.find_sockets(bpy.context.scene, plug) if s["armature"] == rig.name]
    socks += waiting_sockets(rig, plug)
    k = plug_of(p, socks)
    if k is None:
        return rpt_("%s: no socket, on the root bone") % p["label"]          # short: it has to fit one row
    s = socks[k]
    where = s["label"] if "waiting" in s else rpt_("socket %s") % s["bone"].replace("SOCK-", "")
    return rpt_("%s attached to %s") % (p["label"], where)


def _replug(context, rig, p, root_bone):
    """where an asset plugs in is read again just before it is built (the drop was made before the assets built ahead
    of it existed). The joints do not move."""
    st, defn = p["state"], p["defn"]
    rig.update_from_editmode()
    socks = [s for s in drop.find_sockets(context.scene, defn["plug"]) if s["armature"] == rig.name]
    st["sockets"], st["socket_index"], st["attach"] = socks, None, None
    fs = limb.finder_spec(p["variant"], (defn.get("finders") or {}).get(p["variant"]))
    if fs["kind"] == "trunk":
        return
    k = plug_of(p, socks)
    if k is not None:
        st["socket_index"] = k
        st["attach"] = dict(kind="socket", rig=rig.name, bone=socks[k]["bone"], point=None, dist=None)
    elif root_bone is not None:
        st["attach"] = dict(kind="bone", rig=rig.name, bone=root_bone, point=None, dist=None,
                            why=rpt_("the armature's root bone"))


def _build_new(context, rig, held, built_as):
    """builds every waiting asset but the `held` ones (uids), the spine first so that limbs find its sockets. All or
    nothing. `built_as` gets uid -> the collection each one became. -> (words, reports)"""
    from . import flat_ui, restore
    why = flat_ui.blocked()
    if why:
        raise RuntimeError(why)
    loose = flat_ui.loose_words()

    def trunk_first(p):
        return limb.finder_spec(p["variant"], (p["defn"].get("finders") or {}).get(p["variant"]))["kind"] != "trunk"

    order = sorted((p for p in pending_new() if p["uid"] not in held), key=trunk_first)
    root_bone = root_bone_socket(rig) if rig is not None else None
    reps, made, refused = [], [], set()
    try:
        for p in order:
            sync_part(p)
            st, defn, m = p["state"], p["defn"], p.get("model")
            # a mirrored pair keeps the names it was shown with
            if p.get("twin") is not None or p.get("side_set"):
                st["force_side"] = p["side"]
            if m is not None:          # flat: the pieces follow the bones
                st["tube"]["obj"], st["tube"]["objs"] = None, []
                comp = set(m["comp"])
                forced = next((r for pieces, r in made if pieces & comp), None)
                if reps or rig is not None:
                    flat_ui.replug(context, st, m, defn["plug"], forced)
                if st.get("socket_index") is None and st.get("attach") is None and root_bone is not None:
                    st["attach"] = dict(kind="bone", rig=rig.name, bone=root_bone, point=None, dist=None,
                                        why=rpt_("the armature's root bone"))
                flat = dict(model=m, replace=ADJ.get("replace_parents", True)) if p.get("parent") else None
                opts = dict(skin=False, parent_objects=[], moved=sorted(p["moved"]),
                            flip_bend=bool(p.get("flip_bend")), flat=flat)
            else:
                # an undo or a reload invalidates the object references held in the state: read them again by name
                st["tube"]["obj"] = bpy.data.objects.get(p["obj_name"]) if p.get("obj_name") else None
                st["tube"]["objs"] = [bpy.data.objects[n] for n in (st.get("targets") or []) if n in bpy.data.objects]
                if rig is not None:
                    _replug(context, rig, p, root_bone)
                info = p.get("skin_info") or {}
                skin = bool(p.get("skin") and info.get("offered", False))
                into = _builds_into(st, rig)
                # read again now: the mesh data may be shared or linked, or have groups in the way, only since the drop
                if p.get("skin") or info.get("refused"):
                    for o in [st["tube"]["obj"]] + st["tube"]["objs"]:
                        why = (attach.bind_refusal(o) or attach.group_in_the_way(o, into)) if o is not None else None
                        if why:
                            refused.add(why)
                # a mesh an earlier asset of this Build skinned to the armature already follows it (parenting it too
                # would move it twice and make the armature its own parent); nor one an earlier asset took
                # nor one refused for its groups: a mesh that is not bound keeps its parent as well
                taken = [o for o in taken_objects(p) if not _skinned_to_a_kit_rig(o)
                         and not is_rigged(o) and not (info.get("refused") and attach.group_in_the_way(o, into))
                         ] if p.get("parent") and not skin else []
                opts = dict(skin=skin, skin_foreign_ok=bool(skin and info.get("foreign")), parent_objects=taken,
                            moved=sorted(p["moved"]), flip_bend=bool(p.get("flip_bend")),
                            joints_were=[p["pos0"][n].copy() for n in p["joint_names"]])
            # what Remove gives back
            had = {o.name: restore.rig_weights(rig, o) for o in restore.skinned_to(rig)} if rig is not None else {}
            rep = drop.build_from_state(context, st, defn, opts=opts)
            # a pile of pieces: pieces inside bigger objects follow too
            if m is None and p["kind"] == "new" and len(p.get("objs", {})) > GROUP_SKIN_MAX:
                left = [bpy.data.objects[n] for n in p["objs"] if n in bpy.data.objects and n not in p.get("out", ())]
                rep["pieces"] = attach.follow_pieces(bpy.data.objects[rep["armature"]], rep["deform_bones"], left)
            reps.append(rep)
            built_as[p["uid"]] = rep["part_collection"]
            out = bpy.data.objects[rep["armature"]]
            coll = out.data.collections_all.get(rep["part_collection"])
            if had and out == rig and coll is not None:
                restore.note_taken(rig, coll, had)
            if m is not None:
                made.append((set(m["comp"]), rep["armature"]))
                if coll is not None:
                    coll["bfa_rigging_flat_plane"] = [float(x) for x in m["F"].n]
    except Exception:
        drop.LAST_BUILT.clear()          # apply() puts the whole Build back (restore.py)
        raise
    names = ", ".join(r["part_collection"] for r in reps)
    fa = [r["flat_attach"] for r in reps if r.get("flat_attach") is not None]
    words = rpt_("Built %s: %d bones") % (names, sum(len(r["bones"]) for r in reps))
    if fa:
        kept = sum(len(f["kept"]) for f in fa)
        words += rpt_(", %d pieces attached") % sum(len(f["pieces"]) for f in fa)
        if kept:
            words += rpt_(", %d kept their parent and do not follow") % kept
        if loose:          # every piece that does not follow is named, not only after a single limb
            words += ". " + loose
    elif any(r.get("bind") or r.get("bind_extra") for r in reps):
        words += rpt_(", skinned")
    else:
        parented = sum(len(r["parented"]["assigned"]) for r in reps if r.get("parented"))
        pieces = sum(r.get("pieces", (0, 0))[0] for r in reps)
        said = [rpt_("%d objects parented") % parented] if parented else []
        if pieces:
            said.append(rpt_("%d loose pieces weighted") % pieces)
        words += ", " + (", ".join(said) or rpt_("bones only"))
    if refused:
        words += rpt_(". Not bound: %s") % "; ".join(sorted(refused))
    return words, reps


def _apply_built(context, rig, todo, fresh):
    """rebuilds the built assets whose handles changed, in place. `fresh` gets the bones whose old pose is dropped
    (restore.at_rest)"""
    words, reps = [], []
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    edit = context.mode == 'EDIT_ARMATURE'
    others = [o.name for o in context.objects_in_mode if o != rig] if edit else []
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    try:
        for p in todo:
            coll = rig.data.collections_all[p["coll"]]
            coll["bfa_rigging_flip"] = int(bool(p.get("flip_bend")))          # Flip bend: read by refit.rebuild
            bones = json.loads(coll["bfa_rigging_bones"])
            skin = bpy.data.objects.get(p.get("mesh") or "") if p["options"]["skin"] else None
            keep_weights = bool(context.scene.bfa_rig_preserve_refit_weights and p["options"]["skin"])
            if keep_weights:
                # This is an in-place refit, not a transfer between different meshes or bone names.
                if skin is None or skin.type != 'MESH' or not build_part._is_bound(skin, rig):
                    raise RuntimeError(rpt_("Cannot preserve weights: the recorded mesh is no longer bound to this rig"))
                mapping = {b.name: b.use_deform for b in rig.data.bones}
                if any(n not in mapping for n in bones):
                    raise RuntimeError(rpt_("Cannot preserve weights: an asset bone is missing or renamed"))
            kids = attach.release_children(rig, bones)
            worlds = {o.name: o.matrix_world.copy() for o, _b in kids}
            refused = None
            if skin is not None and not keep_weights:
                refused = attach.bind_refusal(skin) or attach.group_in_the_way(skin, rig)
            if refused:
                skin = None
            # the share of every vertex the asset holds, read before the bones move
            held = None
            if skin is not None and not keep_weights and build_part._is_bound(skin, rig):
                names = [b for b in bones if b in rig.data.bones and rig.data.bones[b].use_deform]
                held = build_part.held_by(skin, rig, names)
            rep = build_part.rebuild_part(rig, coll, p["pos"])
            if keep_weights and mapping != {b.name: b.use_deform for b in rig.data.bones}:
                raise RuntimeError(rpt_("Cannot preserve weights: refit changed the bone mapping"))
            attach.reseat_children(rig, kids, worlds)
            if p["options"]["parent"]:
                # only objects that hang from nothing yet are parented here; pieces already bone-parented to the rig
                # were reseated above on their own bones
                snap = ADJ.get("snap", [])
                meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent is None and o.name in snap]
                if meshes:
                    attach.parent_objects(rig, rep["deform_bones"], meshes)
            if skin is not None and not keep_weights:
                from . import restore
                had = {skin.name: restore.rig_weights(rig, skin)}
                rep["reskin"] = reskin(rig, coll, skin, rep["deform_bones"], p, held)
                restore.note_taken(rig, coll, had)
            W2L = rig.matrix_world.inverted()
            coll["bfa_rigging_anchors"] = json.dumps({k: list(W2L @ v) for k, v in p["pos"].items()})
            coll["bfa_rigging_moved"] = json.dumps(sorted(p["moved"]))
            reps.append(rep)
            words.append(rpt_("%s: %d bones moved") % (p["label"], len(rep.get("really_moved", rep["moved"]))))
            # an old pose means nothing on bones that stand and turn differently now: the asset starts from its rest
            # pose, and that is said. The root bone, which the first asset made for all of them, keeps its pose
            shared = set()
            if "bfa_rigging_recipe" in coll:
                rec = json.loads(coll["bfa_rigging_recipe"])
                shared = {b["name"] for b in rec.get("bones", ()) if b.get("shared")}
            own = set(bones) - shared
            fresh |= own
            if own & fresh.posed:
                words[-1] += rpt_(", its pose was cleared")
            if keep_weights:
                words[-1] += rpt_(", existing weights kept")
            if refused:
                words[-1] += rpt_(", the mesh was not weighted again: %s") % refused
    finally:
        if edit:
            from . import entry
            entry.back_to_edit(context, rig, [], others=others)
    return rpt_("Applied %s") % "; ".join(words), reps


def apply(context):
    """Build the waiting assets and apply the changed ones, all or nothing (restore.py). -> a short report. The session
    is read again from the armature."""
    from . import restore
    rig = rig_of()
    held = held_back()
    if held and len(held) == len(pending()):          # nothing to do: the session is left as it is
        return " ".join(together_words(p) for p in held)
    pieces = [p for p in pending() if p["kind"] == "new"]
    names = {n for p in pieces for n in p.get("objs", {})} | {p.get("mesh") for p in parts() if p.get("mesh")}
    if rig is not None:
        names |= {o.name for o in bpy.data.objects
                  if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)}
    objs = [bpy.data.objects[n] for n in names if n in bpy.data.objects]
    attached = dict(rig=rig.name) if rig is not None else None
    snap = restore.Snapshot(context, dict(attach=attached, tube=dict(objs=objs)), {})
    was = [(p, p.get("flip0"), {k: v.copy() for k, v in p["pos0"].items()}) for p in parts()]
    try:
        with restore.holding():
            if rig is not None:
                restore.absorb(rig)
                # before the first asset: what Remove of the last one gives back (after the snapshot: a failure takes
                # it away again)
                restore.baseline(context, rig)
            with restore.at_rest(rig) as fresh:
                words = _apply(context, rig, snap.objects, fresh)
    except Exception:
        for p, flip0, pos0 in was:          # the handles still count as moved: Build can be pressed again
            p["flip0"], p["pos0"] = flip0, pos0
        snap.restore(context)
        raise
    snap.discard()
    return words


def _apply(context, rig, before, fresh):
    from . import keep
    waiting = held_back()          # these stay in the session, as they are, for the next Build / Apply
    held = {p["uid"] for p in waiting}
    before_parts = {p["uid"]: p for p in parts()}
    built_as = {}
    todo = [p for p in parts() if changed(p) and p["uid"] not in held]
    words = []
    if any(p["uid"] not in held for p in pending_new()):
        text, reps = _build_new(context, rig, held, built_as)
        words.append(text)
        ADJ["last_reports"], ADJ["last_report"] = reps, reps[-1]
        if rig is None:
            rig = bpy.data.objects.get(reps[-1]["armature"])
    if todo:
        text, reps = _apply_built(context, rig_of(), todo, fresh)
        words.append(text)
        ADJ["last_reports"] = reps
    if rig is not None:
        from . import restore
        restore.note_left(rig)
        restore.note_made(rig, before)          # which groups this Build added, for Remove
    if rig is not None:
        # the mirror of a turned model's pair goes to the file with the assets, also onto the one built before
        from . import mirror
        for p in before_parts.values():
            coll = rig.data.collections_all.get(built_as.get(p["uid"]) or p.get("coll") or "")
            if coll is not None and p.get("across"):
                coll[mirror.PLANE] = list(p["across"])
    keep_ = {k: ADJ[k] for k in ("last_report", "last_reports", "snap") if k in ADJ}
    ADJ.clear()
    if rig is not None:
        open_session(rig)
        ADJ.update(keep_)
        sync_built(context, rig)
        if waiting:
            _wait_on(waiting, before_parts, built_as)
        keep.write(rig)          # empty when nothing waits any more
        if waiting:
            ADJ["read"] = True          # the session holds what was just written: not to be read in a second time
    _redraw()
    return "; ".join(words) if words else rpt_("nothing changed")


def _wait_on(waiting, before, built_as):
    """the assets a Build / Apply held back, into the session read again from the armature: a waiting one as it was, a
    built one with its edits; each finds its twin under the twin's new uid"""
    built = {p["coll"]: p for p in parts() if p["kind"] == "built"}
    back = []
    for p in waiting:
        if p["kind"] == "new":
            q, new = before.get(p.get("twin")), p
            ADJ["parts"].append(new)
        else:
            new = built.get(p["coll"])
            if new is None:
                continue
            q = before.get(p.get("twin"))
            new["pos"], new["moved"], new["flip_bend"] = p["pos"], p["moved"], p["flip_bend"]
            sync_part(new)
        back.append((new, q))
    for new, q in back:
        if q is None:
            continue
        coll = built_as.get(q["uid"]) or q.get("coll")
        twin = built.get(coll) if coll else next((x for x in parts() if x["uid"] == q["uid"]), None)
        if twin is not None:
            new["twin"], twin["twin"] = twin["uid"], new["uid"]
            twin["turned"] = bool(q.get("turned"))          # built with that root: mirror.follow compares the two
            if q.get("apart") is not None:
                twin["apart"] = q["apart"]
            if q.get("across") is not None:          # `apart` is measured from this mirror
                twin["across"] = q["across"]
    compute_links()
    if back:
        select(back[0][0]["uid"])


def check_alive():
    """after an undo or a file load: forget what is gone"""
    if not ADJ:
        return
    if ADJ.get("rig") and rig_of() is None:
        end_session(quiet=True)
        return
    gone = set()
    for p in pending_new():
        names = set(p.get("objs", {}))
        if p.get("model") is not None:
            names |= {q.obj for q in p["model"]["F"].pieces}
        if any(n not in bpy.data.objects for n in names):
            gone.add(p["uid"])
    if gone:
        from . import entry
        if len(gone) == 1:
            entry._say(rpt_("1 waiting armature asset dropped: its objects are gone"))
        else:
            entry._say(rpt_("%d waiting armature assets dropped: the objects are gone") % len(gone))
        ADJ["parts"] = [p for p in parts() if p["uid"] not in gone]
        ADJ["undo"], ADJ["redo"] = [], []
        compute_links()
        if current() is None:
            select(None)
