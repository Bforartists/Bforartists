# SPDX-License-Identifier: GPL-2.0-or-later
"""The handle session of Build Rig from Assets (#7288, reworked #7405): the assets of one armature that have handles, the edits not applied yet, and Build / Apply.
The handles are moved by editor.py, drawn by overlay.py and switched on and off with the tool by tool.py. Nothing in the scene changes until Build / Apply.

BFA #7405: one session for all three situations (straight after a drop, adjusting a built asset, several of both at once). Before this round a drop and a re-adjust were two
kinds of session, each with one gizmo per handle. Now every part says for itself whether it is "new" (not built yet) or "built" (read from the armature), and no handle is a
gizmo object: the editor picks from the data as it is at the moment of the press, so a part added a moment ago can be dragged at once.

Session (ADJ, a dict; empty = none):
  rig       name of the armature being edited
  parts     one dict per asset: uid, label, variant, kind ("new" / "built"), joint_names, sock_names, pos (name -> world position), pos0 (as guessed or stored), moved,
            twin (uid of the mirrored asset), and for a new one: state, defn, model (flat), objs {object: taken}, skin, parent, skin_info
  sel       uid of the active asset (its handles are lit) or None
  selected  set of (uid, anchor name): the handles picked for moving together
  undo/redo the session's own history (the file's undo is not touched while there is something in it)
"""
import itertools
import json
import math
import time
import numpy as np
import bpy
from mathutils import Vector, Matrix

from . import drop
from . import build as build_part
from . import attach
from . import limb

ADJ = {}              # the session
GROUP_SKIN_MAX = 4      # a group of at most this many meshes (the alien arm: two) may be skinned; more is a pile of pieces: parenting only
MOVED_EPS = 0.0005    # an anchor that differs from the stored one by more than this (m) counts as changed
LINK_DISTANCE = 0.002 # anchors of two parts closer than this (m) at the start are one point (a shared socket)
_uid = itertools.count(1)

FRIENDLY = {"hand_tip": "Hand tip", "toe_tip": "Toe tip", "neck_base": "Neck base", "pelvis": "Hips", "spine_1": "Spine 1", "spine_2": "Spine 2"}


def friendly(name):
    if name in FRIENDLY:
        return FRIENDLY[name]
    if name.startswith("sock_"):
        parts = name[5:].split("_")
        return (" ".join(parts[:-1]) + " socket " + parts[-1]).capitalize() if len(parts) > 1 else name[5:].capitalize() + " socket"
    return name.replace("_", " ").capitalize()


# --------------------------------------------------------------------------------------------- parts
def part_label(variant, side):
    from . import contract          # BFA #7324: the label comes from the part's contract (the shipped three keep their old words)
    return contract.label_of(variant, side)


def _view_state_from(part):
    """the state dict drop.preview_geometry draws, from the anchors of a part (joints in order, the sockets of a spine as planned sockets)"""
    pos = part["pos"]
    joints = [(n, Vector(pos[n]), 0.0) for n in part["joint_names"]]
    pts = [j[1] for j in joints]
    arc = [0.0]
    for a, b in zip(pts, pts[1:]):
        arc.append(arc[-1] + (b - a).length)
    joints = [(n, p, arc[i]) for i, (n, p, _s) in enumerate(joints)]
    r = part.get("radius", 0.03)
    t = dict(ok=True, reason="", part=part["variant"], points=pts, radii=[r] * len(pts), arc=arc, length=arc[-1], bends=[], joints=joints, hinted=False, obj=None, c0=pts[0], r0=r,
             root_end="", tip_end="-", finder="adjust", casts=0, ms=0.0,
             socket_points=[(n[5:], Vector(pos[n]), part["socket_kinds"].get(n, ""), "", False) for n in part["sock_names"]])
    return dict(kind="ok", tube=t, sockets=[], socket_index=None, reason="", variant=part["variant"], ray=None, target=None, targets=None, attach=None)


def part_from_state(state, defn, label=None):
    t = state["tube"]
    variant = state["variant"]
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    body = t.get("obj")
    side = drop.side_of(state, body if body is not None else (bpy.data.objects.get((state.get("targets") or [None])[0]) if state.get("targets") else None), fs)
    pos = {n: Vector(p) for n, p, _s in t["joints"]}
    sock = {}
    for name, p, kind, _side, _est in t.get("socket_points", []):
        pos["sock_" + name] = Vector(p)
        sock["sock_" + name] = kind
    part = dict(label=part_label(variant, side), variant=variant, side=side, defn=defn, state=state, kind="new", joint_names=[n for n, _p, _s in t["joints"]],
                sock_names=["sock_" + sp[0] for sp in t.get("socket_points", [])], socket_kinds=sock, pos=pos, pos0={k: v.copy() for k, v in pos.items()}, moved=set(),
                rig=None, coll=None, radius=float(t.get("r0", 0.03)), flip_bend=False, flip0=False)
    cv = _contract_variant(variant)
    if cv is not None and cv.get("rest") and len(cv["rest"]) == len(part["joint_names"]):
        part["rest"], part["hint"], part["armature_builder"] = cv["rest"], cv.get("hint"), defn.get("builder") == "armature"          # the part's own shape: the bend arrow and Flip bend use it
    part["view_state"] = _view_state_from(part)
    return part


def _contract_variant(variant):
    from . import contract
    r = contract.REG.get(variant)
    return r["variant"] if r else None


def anchors_from_bones(rig, coll, rec, stored):
    """BFA #7288: free bone edits are not lost. The landmark of a recipe is the head (or tail) of the bones whose recipe expression is that landmark (fk_forearm
    starts at `elbow`, fk_hand ends at `hand_tip`, a spine socket bone starts at `sock_shoulder_L`). Where such a bone no longer sits on the stored anchor (more than 1 mm: an
    edit in Edit Mode) the anchor is read from the bone, the one that moved most when several bones share the landmark. -> {landmark: rig-space Vector}"""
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
    part = dict(label=coll.name, variant=variant, side=side, defn=None, state=None, kind="built", joint_names=jn, sock_names=sn, socket_kinds=kinds, pos=pos,
                pos0=pos0, moved=(set(json.loads(coll["bfa_rigging_moved"])) if "bfa_rigging_moved" in coll else set()) | set(edited), edited=sorted(edited),
                rig=rig.name, coll=coll.name, radius=float(coll.get("bfa_rigging_envelope_radius", 0.03)),
                options=dict(skin=bool(coll.get("bfa_rigging_skin", 0)), parent=bool(coll.get("bfa_rigging_parent", 0))), mesh=coll.get("bfa_rigging_mesh", ""),
                guess_text=coll.get("bfa_rigging_guess_text", ""), flip_bend=bool(coll.get("bfa_rigging_flip", 0)), flip0=bool(coll.get("bfa_rigging_flip", 0)))
    if coll.get("bfa_rigging_builder") == "armature" and "bfa_rigging_fit" in coll:
        fit = json.loads(coll["bfa_rigging_fit"])
        part["rest"], part["hint"], part["armature_builder"] = fit["rest"], fit["hint"], True
    if "bfa_rigging_flat_plane" in coll:          # BFA #7394 - built flat: handles keep moving on that plane
        part["flat_plane"] = list(coll["bfa_rigging_flat_plane"])
    part["view_state"] = _view_state_from(part)
    part["moved0"] = set(part["moved"])          # BFA #7405: what Cancel puts back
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
        t["socket_points"] = [(sp[0], Vector(part["pos"].get("sock_" + sp[0], sp[1])), sp[2], sp[3], False if "sock_" + sp[0] in part["moved"] else sp[4]) for sp in t.get("socket_points", [])]


def snap_to_middle(context, region, rv3d, mouse, names, depth_limit=None):
    """The middle of the target along the view ray through the mouse: from the first entry to the last exit across ALL the target objects that lie within `depth_limit` of the
    first entry (a limb of many pieces: the middle of the whole limb, not of the front piece; the limit keeps a torso behind an arm out). With a single surface inside the limit
    the next surface of the same object is the exit (round 4's rule). None when the ray misses every target."""
    o, d = drop.RegionView(region, rv3d).ray_at(mouse)
    dg = context.evaluated_depsgraph_get()
    hits = placement_hits(dg, o, d, names)
    if not hits:
        return None
    if depth_limit is None:
        depth_limit = 2.0 * context.window_manager.bfa_rig_max_radius
    return middle_of_hits(hits, depth_limit)


def middle_of_hits(hits, depth_limit):
    """the rule of snap_to_middle on a list of ray hits (near to far; dict with location, normal, obj, t): first entry to last exit within depth_limit of the first entry"""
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
    except Exception:
        return 1.0


def px_world(region, rv3d, pos, px):
    """world length of `px` pixels at the depth of `pos`"""
    v = rv3d.perspective_matrix @ Vector((pos.x, pos.y, pos.z, 1.0))
    w = abs(v.w) if rv3d.is_perspective else 1.0
    return px * 2.0 * w / max(region.width * rv3d.window_matrix[0][0], 1e-9)


def bend_arrow(part):
    """polylines of the arrow at the elbow / knee: where the joint bends to (the pole direction of the IK). For a part made in Asset Edit Mode it is the bend direction of the refit's frames
    (the part's own bend side, or the placed one, or the flipped one)"""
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
    """automatic weights again for the deform bones of a rebuilt part, on the mesh it was skinned to: the new weights are blended in around the part over the old ones (the
    same code a part added to a rig uses: old weights scaled down by what the new bones take), and every vertex is made to sum to 1 again. Weights beyond the part's reach
    are not touched."""
    r = float(coll.get("bfa_rigging_envelope_radius", 0.04))
    bind = build_part.bind_mesh(mesh, rig, deform_bones, False, 1.5 * r, None, held=held)
    fin = build_part.finalize_weights(mesh, rig, deform_bones, False, limb.preset_of(part["variant"]) == "spine", None, reach=1.6 * 1.5 * r)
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
    return bpy.data.objects.get(ADJ.get("rig") or "")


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
    if ADJ.get("rig") == (rig.name if rig is not None else None) and "parts" in ADJ:
        return
    ADJ.clear()
    ADJ.update(rig=rig.name if rig is not None else None, rig_uid=rig.session_uid if rig is not None else None, parts=[], sel=None, selected=set(), undo=[], redo=[], snap=[], hot=None, hover=None, started=time.perf_counter())


def end_session(context=None, quiet=False):
    if not ADJ:
        return
    had = len(pending())
    ADJ.clear()
    _redraw()
    if not quiet:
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
    """anchors of different assets on the same point are one: moving the shared shoulder socket moves the arm's shoulder too. BFA #7405 (review): the points where they are now,
    not where each asset started: a limb dropped on a socket that had been moved first was not linked to it"""
    flat = [(p["uid"], n, p["pos"][n]) for p in parts() for n in p["joint_names"] + p["sock_names"]]
    links = []
    for i, (ua, na, pa) in enumerate(flat):
        for ub, nb, pb in flat[i + 1:]:
            if ua != ub and (pa - pb).length < LINK_DISTANCE and not _flat_uid(ua):          # BFA #7405: flat limbs share no handle, two that start near each other stay two
                links.append(((ua, na), (ub, nb)))
    ADJ["links"] = links


def _flat_uid(uid):
    p = part(uid)
    return p is not None and p.get("model") is not None


def move_anchor(uid, name, pos, mirrored=True):
    """set an anchor (and the anchors linked to it, and with X-Axis Mirror on their counterparts on the other side) to a world position; mark them moved"""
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


# --------------------------------------------------------------------------------------------- history (the file's undo is not used: nothing in the file changes)
def snapshot():
    from . import flat_ui          # BFA #7394 - and the pieces of a flat limb
    return dict(parts=list(parts()), sel=ADJ.get("sel"), selected=set(ADJ.get("selected", ())), flat_model=flat_ui.snapshot(),
                data=[({k: v.copy() for k, v in p["pos"].items()}, set(p["moved"]), bool(p.get("flip_bend")), dict(p.get("objs", {})), p.get("skin"), p.get("parent"), p.get("twin")) for p in parts()])


def restore(snap):
    from . import flat_ui          # BFA #7394
    ADJ["parts"] = list(snap["parts"])
    flat_ui.restore(snap.get("flat_model"))
    for p, (pos, moved, flip, objs, skin, parent, twin) in zip(ADJ["parts"], snap["data"]):
        p["pos"] = {k: v.copy() for k, v in pos.items()}
        p["moved"], p["flip_bend"], p["twin"] = set(moved), flip, twin
        if p["kind"] == "new":
            p["objs"], p["skin"], p["parent"] = dict(objs), skin, parent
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
        return "Nothing to undo in the handles"
    ADJ.setdefault("redo", []).append(snapshot())
    restore(st.pop())
    return "Undone (%d left)" % len(st)


def history_redo():
    rd = ADJ.get("redo", [])
    if not rd:
        return "Nothing to redo in the handles"
    ADJ.setdefault("undo", []).append(snapshot())
    restore(rd.pop())
    return "Redone"


# --------------------------------------------------------------------------------------------- the built assets of the armature
def asset_colls(rig):
    return [c for c in rig.data.collections_all if "bfa_rigging_anchors" in c and "bfa_rigging_recipe" in c]


def has_assets(rig):
    return rig is not None and bool(asset_colls(rig))


def _signature(rig, coll):
    """what the armature holds of one asset: the stored anchors and where its bones are now (a bone moved by hand in Edit Mode changes it)"""
    names = json.loads(coll.get("bfa_rigging_bones", "[]"))
    bones = tuple((n, tuple(round(x, 4) for x in rig.data.bones[n].head_local), tuple(round(x, 4) for x in rig.data.bones[n].tail_local)) for n in names if n in rig.data.bones)
    return (coll["bfa_rigging_anchors"], bones, tuple(round(x, 5) for row in rig.matrix_world for x in row))


def sync_built(context, rig):
    """the session's "built" parts = the assets the armature holds now. A part whose asset did not change keeps its unapplied handle edits."""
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
            except Exception as ex:
                print("BFA_RIG: the asset %s cannot be read: %s" % (c.name, ex))
                continue
            p["uid"], p["sig"], p["twin"], p["kind"] = next(_uid), sig, None, "built"
            p["pos0"] = {k: v.copy() for k, v in p["pos"].items()}          # BFA #7405: bones moved by hand are where the handles start, not a change that waits for Apply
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
    """True when the object, or one of its ancestors, hangs from a bone of a rig of the kit (a piece an earlier part already took)"""
    o = obj
    while o is not None:
        if o.parent is not None and o.parent_type == 'BONE' and o.parent.type == 'ARMATURE' and o.parent.data.get("bfa_rigging_kit"):
            return True
        o = o.parent
    return False


def lies_along(obj, chain):
    """BFA #7405: the middle of the object is near the chain of joints (a quarter of its length) and the object is no bigger than the limb"""
    length = sum((b - a).length for a, b in zip(chain, chain[1:]))
    c = attach.piece_point(obj)
    near = min((c - _closest_on(a, b, c)).length for a, b in zip(chain, chain[1:]))
    corners = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
    size = max((a - b).length for a in corners for b in corners)
    return near <= 0.25 * length and size <= 1.3 * length


def _closest_on(a, b, p):
    d = b - a
    return a + d * max(0.0, min(1.0, (p - a).dot(d) / max(d.length_squared, 1e-12)))


def _new_record(context, state, defn):
    if state.get("flat") is not None:          # BFA #7394 (recheck fix): two limbs of one kind that read as the same side are a pair, one L and one R
        from . import flat_ui
        flat_ui.settle_pair(state["flat"])
        return _record(context, state, defn)
    p = _record(context, state, defn)
    _settle_mesh_pair(p)
    return p


def _settle_mesh_pair(p):
    """BFA #7405 (review): the side is read from the mesh object's own origin, so on a model away from it a left and a right arm dropped one by one were Arm.L and Arm.L.001. When an
    asset of the same kind and side is there on the same mesh and the middle of the mesh lies between the two, the outer one keeps its true side: L is +X, as everywhere"""
    ob = bpy.data.objects.get(p.get("obj_name") or "")
    if ob is None or p["side"] not in ("L", "R"):
        return
    inv = ob.matrix_world.inverted()
    mid = sum(c[0] for c in ob.bound_box) / 8.0
    x = lambda q: (inv @ q["pos"][q["joint_names"][0]]).x - mid
    for q in parts():
        same = (q.get("obj_name") or q.get("mesh")) == ob.name
        if same and q["variant"] == p["variant"] and q["side"] == p["side"] and x(p) * x(q) < 0.0:
            for r in (p, q):
                side = "L" if x(r) > 0.0 else "R"
                if side != r["side"] and r["kind"] == "new":          # a built one keeps its name
                    r["side"], r["side_set"], r["label"] = side, True, part_label(r["variant"], side)
            return


def _record(context, state, defn):
    """the part of a drop state with its own choices (which objects follow, skin or not): several assets wait for one Build, so nothing of them can live in the session"""
    p = part_from_state(state, defn)
    p["uid"], p["twin"], p["kind"] = next(_uid), None, "new"
    model = state.get("flat")
    g = state.get("guess") or {}
    p["guess_kind"], p["guess_text"], p["rigged"] = g.get("kind"), g.get("text", ""), 0
    b = state.get("bias") or {}
    p["bias_note"] = "turned over: %s" % b["why"] if b.get("turned") else ""
    i = state.get("socket_index")
    p["socket_ref"] = state["sockets"][i]["bone"] if i is not None else None
    t = state["tube"]
    p["obj_name"] = t["obj"].name if t.get("obj") is not None else None
    if model is not None:          # BFA #7394 - a flat limb names its pieces in the model
        p["model"] = model
        p["objs"], p["skin"], p["parent"] = {}, False, True
        p["skin_info"] = dict(offered=False, default=False, warning=None, reasons=["flat target"])
        return p
    objs = [bpy.data.objects[n] for n in (state.get("targets") or []) if n in bpy.data.objects and bpy.data.objects[n].type == 'MESH']
    skin = None
    found = g.get("kind") != "default"          # BFA #7405: only the asset's own shape, placed by hand, says nothing about the mesh
    if len(objs) == 1:
        skin = attach.skin_info(objs[0], context.evaluated_depsgraph_get(), found, own=context.edit_object if context.mode == 'EDIT_ARMATURE' else None)
    elif 1 < len(objs) <= GROUP_SKIN_MAX:
        # BFA #7405 (review): off by default where binding would touch somebody else's work, the same rule as for one mesh
        each = [attach.skin_info(o, context.evaluated_depsgraph_get(), found, own=context.edit_object if context.mode == 'EDIT_ARMATURE' else None) for o in objs]
        why = next((i["warning"] for i in each if not i["default"] and i["warning"]), None) if found else None
        skin = dict(offered=all(i["offered"] for i in each), default=found and why is None, reasons=["several objects"],
                    warning=why or "several objects: each is skinned on its own, weights are not shared across them")
    elif len(objs) > 1:
        skin = dict(offered=False, default=False, warning="skinning is not offered for a pile of pieces: they are parented rigidly instead", reasons=["several objects"])
    p["skin_info"] = skin or {}
    p["objs"] = {o.name: len(objs) >= 2 and not is_rigged(o) for o in objs}
    if len(objs) < 2:
        p["objs"] = {o.name: False for o in objs}
    if len(objs) > GROUP_SKIN_MAX:
        # BFA #7405: a limb takes only the pieces that lie along it. It took every piece of the character, and the next limb took them all again: head, pack and body hung
        # from a leg bone and the character came apart when posed. A click on an object still takes it in or leaves it out
        chain = [p["pos"][n] for n in p["joint_names"]]
        p["objs"] = {o.name: bool(p["objs"][o.name]) and lies_along(o, chain) for o in objs}
    p["rigged"] = sum(1 for o in objs if is_rigged(o))
    p["parent"] = len(objs) >= 2 and any(p["objs"].values())
    p["skin"] = bool(p["skin_info"].get("default", False))
    return p


def unique_label(p):
    """BFA #7405: the same limb dropped twice is two assets with two names, numbered as the program numbers data: Leg.L, Leg.L.001"""
    used = {q["label"] for q in parts() if q is not p}
    base, k = p["label"], 1
    while p["label"] in used:
        p["label"], k = "%s.%03d" % (base, k), k + 1


def add_new(context, state, defn):
    """One more asset from a drop: it gets handles, nothing is built. With the armature's X-Axis Mirror on, the other side comes with it. -> (part, message or "")"""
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
    ADJ["snap"] = sorted(set(ADJ.get("snap", [])) | set(p["objs"]) | ({o.name for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)} if rig else set()))
    compute_links()
    ADJ["selected"] = set()
    select(p["uid"])
    ADJ["ask_parent"] = False
    drop.ensure_highlights(context.evaluated_depsgraph_get(), list(p["objs"]))
    print("BFA_RIG asset added: %s (%d waiting%s)" % (p["label"], len(pending_new()), ", " + note if note else ""))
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
    """give up what is not applied: unbuilt assets go, moved handles of built ones go back. The step is kept: Ctrl+Z brings it all back"""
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
    rigs = [m.object for m in obj.modifiers if m.type == 'ARMATURE'] + ([obj.parent] if obj.parent_type == 'OBJECT' else [])
    return any(r is not None and r.type == 'ARMATURE' and r.data.get("bfa_rigging_kit") for r in rigs)


def taken_objects(p):
    return [bpy.data.objects[n] for n, t in p.get("objs", {}).items() if t and n in bpy.data.objects and bpy.data.objects[n].type == 'MESH']


def root_bone_socket(rig):
    """BFA #7405 (initializer): an armature with no asset yet has no socket; its root bone is offered as the first one -> bone name or None.
    The untouched starter bone of Add > Armature > Rig from Assets is not offered: it is removed by the first build."""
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
    """BFA #7405: the sockets of the assets that wait for Build on `rig`, in the form drop.find_sockets gives for built ones, under the bone name they will be built as: a limb
    can be dropped on a spine that is not built yet and follows it (the links and _replug do the rest)"""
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
            aim = Vector((0.0, 0.0, -1.0)) if p["socket_kinds"][n] == "leg_root" or side == "C" else Vector((1.0 if x >= 0 else -1.0, 0.0, 0.0))
            out.append(dict(label="%s: %s %s" % (p["label"], base.replace("_", " "), side if side != "C" else ""), pos=pos, armature=rig.name, bone=bone, side=side, kind=p["socket_kinds"][n],
                            dir=rig.matrix_world.to_3x3() @ aim, waiting=p["uid"]))
    return out


def plug_of(p, socks):
    """BFA #7405: the index in `socks` of the socket a new limb will be parented to at Build, else None (the armature's root bone): the one it was dropped on, else the nearest
    on its own side within reach"""
    pos = [p["pos"][n] for n in p["joint_names"]]
    length = sum((b - a).length for a, b in zip(pos, pos[1:]))
    k = next((i for i, s in enumerate(socks) if s["bone"] == p.get("socket_ref")), None)
    if k is None:
        near = [i for i in range(len(socks)) if drop.same_side(socks, i, pos[1] if len(pos) > 1 else pos[0])]
        if near:
            i = min(near, key=lambda i: (Vector(socks[i]["pos"]) - pos[0]).length)
            if (Vector(socks[i]["pos"]) - pos[0]).length <= max(drop.REACH, 0.3 * length):
                k = i
    return k


def attached_words(p):
    """BFA #7405: where a waiting limb will plug in, in the guide's words; "" for a spine and for anything built"""
    if p is None or p["kind"] != "new" or p["state"] is None:
        return ""
    fs = limb.finder_spec(p["variant"], (p["defn"].get("finders") or {}).get(p["variant"]))
    rig = rig_of()
    if fs["kind"] == "trunk" or rig is None:
        return ""
    plug = p["defn"]["plug"]
    socks = [s for s in drop.find_sockets(bpy.context.scene, plug) if s["armature"] == rig.name] + waiting_sockets(rig, plug)
    k = plug_of(p, socks)
    if k is None:
        return "%s: no socket, on the root bone" % p["label"]          # BFA #7405 (review): short, it stands in the guide's one row
    s = socks[k]
    return "%s attached to %s" % (p["label"], s["label"] if "waiting" in s else "socket %s" % s["bone"].replace("SOCK-", ""))


def _replug(context, rig, p, root_bone):
    """BFA #7405: where an asset plugs in is read again just before it is built (the drop was made before the assets built ahead of it existed). The joints do not move."""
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
        st["attach"] = dict(kind="bone", rig=rig.name, bone=root_bone, point=None, dist=None, why="the armature's root bone")


def _build_new(context, rig):
    """builds every waiting asset, the spine first so that limbs find its sockets. All or nothing. -> (words, reports)"""
    from . import flat_ui, restore
    why = flat_ui.blocked()
    if why:
        raise RuntimeError(why)
    loose = flat_ui.loose_words()
    order = sorted(pending_new(), key=lambda p: limb.finder_spec(p["variant"], (p["defn"].get("finders") or {}).get(p["variant"]))["kind"] != "trunk")
    root_bone = root_bone_socket(rig) if rig is not None else None
    built, reps, made = [], [], []
    try:
        for p in order:
            sync_part(p)
            st, defn, m = p["state"], p["defn"], p.get("model")
            if p.get("twin") is not None or p.get("side_set"):          # BFA #7405: a mirrored pair is built under the two names it was shown with
                st["force_side"] = p["side"]
            if m is not None:          # BFA #7394 - flat: the pieces follow the bones
                st["tube"]["obj"], st["tube"]["objs"] = None, []
                comp = set(m["comp"])
                forced = next((r for pieces, r in made if pieces & comp), None)
                if built or rig is not None:
                    flat_ui.replug(context, st, m, defn["plug"], forced)
                if st.get("socket_index") is None and st.get("attach") is None and root_bone is not None:
                    st["attach"] = dict(kind="bone", rig=rig.name, bone=root_bone, point=None, dist=None, why="the armature's root bone")
                opts = dict(skin=False, parent_objects=[], moved=sorted(p["moved"]), flip_bend=bool(p.get("flip_bend")),
                            flat=dict(model=m, replace=ADJ.get("replace_parents", True)) if p.get("parent") else None)
            else:
                # an undo or a reload invalidates the object references held in the state: read them again by name
                st["tube"]["obj"] = bpy.data.objects.get(p["obj_name"]) if p.get("obj_name") else None
                st["tube"]["objs"] = [bpy.data.objects[n] for n in (st.get("targets") or []) if n in bpy.data.objects]
                if rig is not None:
                    _replug(context, rig, p, root_bone)
                info = p.get("skin_info") or {}
                skin = bool(p.get("skin") and info.get("offered", False))
                # BFA #7405: a mesh an earlier asset of this Build skinned to the armature already follows it: parenting it too made the armature its own parent
                taken = [o for o in taken_objects(p) if not _skinned_to_a_kit_rig(o) and not is_rigged(o)] if p.get("parent") and not skin else []          # nor one an earlier asset took; a skinned object is not parented to a bone as well (it would move twice)
                opts = dict(skin=skin, skin_foreign_ok=bool(skin and info.get("foreign")), parent_objects=taken,
                            moved=sorted(p["moved"]), flip_bend=bool(p.get("flip_bend")), joints_were=[p["pos0"][n].copy() for n in p["joint_names"]])
            had = {o.name: restore.rig_weights(rig, o) for o in restore.skinned_to(rig)} if rig is not None else {}          # BFA #7405 (review): what Remove gives back
            rep = drop.build_from_state(context, st, defn, opts=opts)
            if m is None and p["kind"] == "new" and len(p.get("objs", {})) > GROUP_SKIN_MAX:          # BFA #7405: a pile of pieces: pieces inside bigger objects follow too
                left = [bpy.data.objects[n] for n in p["objs"] if n in bpy.data.objects and n not in p.get("out", ())]
                rep["pieces"] = attach.follow_pieces(bpy.data.objects[rep["armature"]], rep["deform_bones"], left)
            built.append(dict(drop.LAST_BUILT))
            reps.append(rep)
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
        drop.BUILT_EARLIER[:] = []
        raise
    drop.BUILT_EARLIER[:] = built[:-1]          # Remove Last Armature Asset takes them out one by one, last first
    names = ", ".join(r["part_collection"] for r in reps)
    fa = [r["flat_attach"] for r in reps if r.get("flat_attach") is not None]
    words = "Built %s: %d bones" % (names, sum(len(r["bones"]) for r in reps))
    if fa:
        kept = sum(len(f["kept"]) for f in fa)
        words += ", %d pieces attached%s" % (sum(len(f["pieces"]) for f in fa), (", %d kept their parent and do not follow" % kept) if kept else "")
        if loose:          # BFA #7405 (review): every piece that does not follow is named, not only after a single limb
            words += ". " + loose
    elif any(r.get("bind") or r.get("bind_extra") for r in reps):
        words += ", skinned"
    else:
        parented = sum(len(r["parented"]["assigned"]) for r in reps if r.get("parented"))
        pieces = sum(r.get("pieces", (0, 0))[0] for r in reps)
        said = (["%d objects parented" % parented] if parented else []) + (["%d loose pieces weighted" % pieces] if pieces else [])
        words += ", " + (", ".join(said) or "bones only")
    return words, reps


def _apply_built(context, rig, todo, fresh):
    """rebuilds the built assets whose handles changed, in place. `fresh` gets the bones whose old pose is dropped (restore.at_rest)"""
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
            kids = attach.release_children(rig, bones)
            worlds = {o.name: o.matrix_world.copy() for o, _b in kids}
            skin = bpy.data.objects.get(p.get("mesh") or "") if p["options"]["skin"] else None
            held = build_part.held_by(skin, rig, [b for b in bones if b in rig.data.bones and rig.data.bones[b].use_deform]) if skin is not None and build_part._is_bound(skin, rig) else None          # BFA #7405 (review)
            rep = build_part.rebuild_part(rig, coll, p["pos"])
            attach.reseat_children(rig, kids, worlds)
            if p["options"]["parent"]:
                # only objects that hang from nothing yet are parented here; pieces already bone-parented to the rig were reseated above on their own bones
                meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent is None and o.name in ADJ.get("snap", [])]
                if meshes:
                    attach.parent_objects(rig, rep["deform_bones"], meshes)
            if p["options"]["skin"] and p.get("mesh") and p["mesh"] in bpy.data.objects:
                from . import restore
                had = {p["mesh"]: restore.rig_weights(rig, bpy.data.objects[p["mesh"]])}
                rep["reskin"] = reskin(rig, coll, bpy.data.objects[p["mesh"]], rep["deform_bones"], p, held)
                restore.note_taken(rig, coll, had)          # BFA #7405 (review)
            W2L = rig.matrix_world.inverted()
            coll["bfa_rigging_anchors"] = json.dumps({k: list(W2L @ v) for k, v in p["pos"].items()})
            coll["bfa_rigging_moved"] = json.dumps(sorted(p["moved"]))
            reps.append(rep)
            words.append("%s: %d bones moved" % (p["label"], len(rep.get("really_moved", rep["moved"]))))
            # BFA #7405 (review): an old pose means nothing on bones that stand and turn differently now: the asset starts from its rest pose, and that is said. The root bone, which
            # the first asset made for all of them, keeps its pose
            shared = {b["name"] for b in json.loads(coll["bfa_rigging_recipe"]).get("bones", ()) if b.get("shared")} if "bfa_rigging_recipe" in coll else set()
            own = set(bones) - shared
            fresh |= own
            if own & fresh.posed:
                words[-1] += ", its pose was cleared"
    finally:
        if edit:
            from . import entry
            entry.back_to_edit(context, rig, [], others=others)
    return "Applied " + "; ".join(words), reps


def apply(context):
    """Build the waiting assets and apply the changed ones, all or nothing (restore.py). -> a short report. The session is read again from the armature."""
    from . import keep, restore
    rig = rig_of()
    pieces = [p for p in pending() if p["kind"] == "new"]
    names = {n for p in pieces for n in p.get("objs", {})} | {p.get("mesh") for p in parts() if p.get("mesh")}
    if rig is not None:
        names |= {o.name for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)}
    snap = restore.Snapshot(context, dict(attach=dict(rig=rig.name) if rig is not None else None, tube=dict(objs=[bpy.data.objects[n] for n in names if n in bpy.data.objects])), {})
    was = [(p, p.get("flip0"), {k: v.copy() for k, v in p["pos0"].items()}) for p in parts()]
    try:
        with restore.holding():
            if rig is not None:
                restore.absorb(rig)          # BFA #7405 (review)
                restore.baseline(context, rig)          # before the first asset: what Remove of the last one gives back (after the snapshot: a failure takes it away again)
            with restore.at_rest(rig) as fresh:          # BFA #7405 (review)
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
    todo = [p for p in parts() if changed(p)]
    words = []
    if pending_new():
        text, reps = _build_new(context, rig)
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
        restore.note_made(rig, before)          # BFA #7405: which groups this Build added, for Remove
    keep_ = {k: ADJ[k] for k in ("last_report", "last_reports", "snap") if k in ADJ}
    ADJ.clear()
    if rig is not None:
        open_session(rig)
        ADJ.update(keep_)
        sync_built(context, rig)
        keep.write(rig)          # nothing waits any more
    _redraw()
    return "; ".join(words) if words else "nothing changed"


def check_alive():
    """after an undo or a file load: forget what is gone"""
    if not ADJ:
        return
    if ADJ.get("rig") and rig_of() is None:
        print("BFA_RIG session ended: its armature is gone")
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
        entry._say("%d waiting armature asset%s dropped: the objects are gone" % (len(gone), "" if len(gone) == 1 else "s"))
        ADJ["parts"] = [p for p in parts() if p["uid"] not in gone]
        ADJ["undo"], ADJ["redo"] = [], []
        compute_links()
        if current() is None:
            select(None)
