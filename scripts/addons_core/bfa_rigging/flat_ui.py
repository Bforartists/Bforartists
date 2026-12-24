# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7394 - flat rigs: what the drop and the adjust mode do on a flat character. The drop state (or one line that says why not), the correction by clicks, the
area fills and the words in the tool settings bar. The kit's own files call in here at a few marked places.

Invariants:
  * on a flat character there is no fall-back to the 3D guesses: the answer is a flat state or a refusal with a reason;
  * a drop on a 3D mesh never comes through here (state() returns None before anything is read, unless the nearest mesh on the ray is a flat cutout);
  * highlights are area fills of what is visible, never a picture's rectangle, never a wire;
  * after a drop the adjust mode always opens: nothing is built before the artist has seen the pieces.
"""
import copy
import itertools
import numpy as np
import bpy
from mathutils import Vector

from . import flat, flat_chain, flat_attach

SEG_COLOURS = [(0.95, 0.45, 0.15, 0.50), (0.20, 0.85, 0.35, 0.50), (0.25, 0.50, 1.00, 0.50), (0.90, 0.30, 0.85, 0.50), (0.95, 0.85, 0.20, 0.50)]
DIM = (0.02, 0.02, 0.02, 0.45)
REFUSED = (1.0, 0.55, 0.1, 0.40)
SEG_NAMES = dict(arm=("upper", "forearm", "hand"), leg=("thigh", "shin", "foot"), spine=("hips", "belly", "ribs", "chest"))
GP_REASON = "Grease Pencil drawings come in a later round: use picture or mesh pieces"
NOTHING = "nothing readable under the cursor: drop on a piece of the character"
_batches = {}
_serial = itertools.count(1)          # a number per state of a model: the fills are rebuilt when it changes
DRAW_LOG = []          # (kind of fill, triangles) of the last drawing: the live tests read it


# --------------------------------------------------------------------------------------------- what the character already has
def kit_rigs(obj):
    """the kit armatures a piece's object already follows"""
    out = []
    if obj.parent is not None and obj.parent.type == 'ARMATURE' and obj.parent.data.get("bfa_rigging_kit"):
        out.append(obj.parent)
    for m in obj.modifiers:
        if m.type == 'ARMATURE' and m.object is not None and m.object.data.get("bfa_rigging_kit") and m.object not in out:
            out.append(m.object)
    return out


def rigged(F):
    """(ids of the pieces that already follow a kit armature, {armature name: pieces})"""
    ids, rigs = set(), {}
    cache = {}
    for p in F.pieces:
        ob = bpy.data.objects.get(p.obj)
        if ob is None:
            continue
        for rig in kit_rigs(ob):
            if ob.parent == rig and ob.parent_type == 'BONE':
                hit = True
            else:          # weights: does this loose part carry a group of one of the rig's bones
                if p.obj not in cache:
                    cache[p.obj] = {g.index for g in ob.vertex_groups if g.name in rig.data.bones}
                vi = flat_attach.part_vertices(ob.data, p.part)
                hit = any(g.group in cache[p.obj] and g.weight > 0.01 for i in vi[::max(1, len(vi) // 40)] for g in ob.data.vertices[int(i)].groups)
            if hit:
                ids.add(p.id)
                rigs[rig.name] = rigs.get(rig.name, 0) + 1
    return ids, rigs


def character_rig(F, comp):
    """the kit armature the character's pieces already belong to (the one with the most of them), else None"""
    ids = set(comp)
    count = {}
    for p in F.pieces:
        if p.id in ids:
            ob = bpy.data.objects.get(p.obj)
            for r in (kit_rigs(ob) if ob else ()):
                count[r.name] = count.get(r.name, 0) + 1
    return max(count, key=count.get) if count else None


# --------------------------------------------------------------------------------------------- the drop
def _refusal(variant, sockets, origin, direction, reason, F=None, piece=None):
    t = dict(ok=False, reason=reason, c0=None, points=[], radii=[], joints=[], obj=None, finder="flat")
    tris = F.triangles(piece) if piece is not None else None
    return dict(kind="doubtful", tube=t, sockets=sockets, socket_index=None, reason=reason, variant=variant, ray=(Vector(origin), Vector(direction)),
                target=piece.obj if piece is not None else None, targets=[], attach=None, needs_adjust=False, flat_refused=reason,
                flat_fills=[(tris, REFUSED)] if tris is not None else [])


def _gp_under(dg, scene, origin, direction):
    """does the ray cross a visible Grease Pencil drawing (its box)"""
    o, d = np.array(origin), np.array(direction)
    for ob in scene.objects:
        if ob.type != 'GREASEPENCIL' or not ob.visible_get():
            continue
        box = np.array([tuple(ob.matrix_world @ Vector(c)) for c in ob.evaluated_get(dg).bound_box])
        lo, hi = box.min(axis=0) - 0.02, box.max(axis=0) + 0.02
        inv = 1.0 / np.where(np.abs(d) < 1e-12, 1e-12, d)
        t0, t1 = (lo - o) * inv, (hi - o) * inv
        if np.minimum(t0, t1).max() <= np.maximum(t0, t1).min():
            return True
    return False


def _flat_only(dg, scene):
    """True when the visible meshes of the scene are all flat cutouts (and there is one)"""
    meshes = [o for o in scene.objects if o.type == 'MESH' and o.visible_get() and len(o.data.polygons)]
    return bool(meshes) and all(flat.flat_parts(dg, o) is not None for o in meshes)


def state(depsgraph, scene, defn, variant, origin, direction, hits, sockets, allowed=None, flip=False):
    """None when this is no flat target (the 3D finders go on as before), else a drop state: ok (with the model) or a refusal"""
    from . import limb, tube
    o, d = Vector(origin), Vector(direction).normalized()
    mesh_hits = [h for h in hits if h["obj"] is not None and h["obj"].type == 'MESH']

    def no(reason, F=None, piece=None):
        return _refusal(variant, sockets, o, d, reason, F, piece)
    if not mesh_hits:
        if _gp_under(depsgraph, scene, o, d):
            return no(GP_REASON)
        return no(NOTHING) if _flat_only(depsgraph, scene) else None
    n = flat.normal_for(depsgraph, mesh_hits, d)
    if n is None:
        # BFA #7394 - a cutout seen from the edge: no 3D guess either. Four flat pieces or more, a floor and a wall behind a 3D character are not a cutout character
        if flat.flat_parts(depsgraph, mesh_hits[0]["obj"]) and sum(1 for ob in scene.objects if ob.type == 'MESH' and ob.visible_get() and flat.flat_parts(depsgraph, ob)) >= 4:
            return no("seen too much from the side: turn the view to the front of the character")
        return None
    F = flat.scene_of(depsgraph, scene, n)
    picks = F.pick_all(o, d)
    solid = next(((h["location"] - o).dot(d) for h in mesh_hits if flat.flat_parts(depsgraph, h["obj"]) is None), None)
    if solid is not None and (not picks or solid < picks[0][0] - 0.01):
        return None                     # a 3D mesh in front of (or without) anything drawn
    if not picks:
        if _gp_under(depsgraph, scene, o, d):
            return no(GP_REASON)
        return no(NOTHING)
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    if variant not in tube.SPECS and fs["kind"] != "trunk":
        return no("this asset cannot be placed on a flat character yet")
    plug = [s for s in sockets]
    if fs["kind"] == "trunk":
        return _spine_state(F, picks, variant, plug, o, d)
    names = tube.SPECS[variant]["landmarks"]
    taken, _rigs = rigged(F)
    res = flat_chain.find(F, picks, variant, names, limb.is_leg(variant), flip=flip, excluded=taken, allowed=allowed or None)
    if not res["ok"]:
        return no(res["reason"], F, res["piece"])
    model = res["model"]
    why = flat_attach.unusable(model)          # BFA #7394
    if why:
        return no(why, F, res["model"]["F"].by_id[res["model"]["picked"]])
    model["rev"] = next(_serial)
    pts = world_joints(model)
    st = _state(variant, sockets, o, d, names, pts, model, [], "%d piece%s: please check" % (len(model["chosen"]), "" if len(model["chosen"]) == 1 else "s"))
    _plug(st, model, pts)
    return st


def _state(variant, sockets, origin, direction, names, pts, model, socket_points, text):
    from . import drop, tube
    arc = tube._arc(pts)
    F = model["F"]
    radii = [max(F.shape(model["F"].by_id[i])["half"] for i in model["chosen"])] * len(pts) if model["chosen"] else [0.02] * len(pts)
    g = dict(kind="flat", points=pts, radii=radii, joints=[(n, p, s) for n, p, s in zip(names, pts, arc)], hinted=model.get("straight", False), root_end="flat")
    t = drop.tube_from_guess(g, variant, [])
    t["socket_points"] = socket_points
    objs = []
    for i in model["chosen"]:
        if F.by_id[i].obj not in objs:
            objs.append(F.by_id[i].obj)
    return dict(kind="ok", tube=t, sockets=sockets, socket_index=None, reason="", variant=variant, ray=(Vector(origin), Vector(direction)), target=objs[0] if objs else None,
                targets=objs, attach=None, guess=dict(kind="flat", text=text, confidence=0.6, notes=dict(tree_root="Character"), confident=False), needs_adjust=True,
                flat=model)


def world_joints(model):
    """the joints on one plane just in front of the limb's front-most piece"""
    F = model["F"]
    J = model["joints"]
    if not J:
        return []
    length = sum(float(np.linalg.norm(b - a)) for a, b in zip(J, J[1:]))
    front = max((F.by_id[i].depth for i in model["chosen"]), default=0.0) + 0.004 * length
    return [F.world(q, front) for q in J]


def _rig_of(model):
    """one armature per character: the armature being edited, else the one the character's pieces belong to. BFA #7394 - an edited armature that only other pieces
    follow, on a character with a torso of its own, is another character's: model["own_rig"] tells the build not to go into it."""
    F = model["F"]
    edit = bpy.context.edit_object
    edit = edit if edit is not None and edit.type == 'ARMATURE' else None
    mine = character_rig(F, model["comp"])
    if edit is None:
        return mine
    comp = set(model["comp"])
    held = [p.id for p in F.pieces if (ob := bpy.data.objects.get(p.obj)) is not None and edit in kit_rigs(ob)]
    if held and not comp.intersection(held) and flat_chain.torso_of(F, comp) is not None:
        model["own_rig"] = True
        return mine
    return edit.name


def _plug(st, model, pts):
    """one armature per character: the armature being edited, else the one the character's pieces belong to; a socket of it near the limb's root takes the limb"""
    edit = bpy.context.edit_object
    edit = edit if edit is not None and edit.type == 'ARMATURE' else None
    name = _rig_of(model)
    model["rig"] = name
    if name is None:
        return
    length = sum((b - a).length for a, b in zip(pts, pts[1:]))
    kind = "leg_root" if model["leg"] else "limb_root"
    near = [(k, (Vector(s["pos"]) - pts[0]).length) for k, s in enumerate(st["sockets"]) if s["armature"] == name and s["kind"] == kind]
    near = [x for x in near if x[1] <= 0.3 * length]
    F = model["F"]
    letter = (flat_chain.side_of(model) or "")[-1:]
    near = [x for x in near if st["sockets"][x[0]].get("side") == letter] or near          # BFA #7394 - two sockets at one place: the one of the limb's side
    if not near and model["leg"] and flat_chain.facing(F, flat_chain.torso_of(F, model["comp"])):
        # BFA #7394 - a leg of a body on all fours that starts away from every socket still hangs from the spine, not from the root
        from . import drop
        rig = bpy.data.objects[name]
        nb = drop._nearest_bone(rig, pts[0])
        if nb is not None:
            st["attach"] = dict(kind="bone", rig=name, bone=nb[0], point=None, dist=None, why="nearest bone of the spine")
            return
    if near:
        k = min(near, key=lambda x: x[1])[0]
        st["socket_index"] = k
        st["attach"] = dict(kind="socket", rig=name, bone=st["sockets"][k]["bone"], point=None, dist=None)
    elif edit is None or model.get("own_rig"):          # BFA #7394 - also from another character's Edit Mode
        rig = bpy.data.objects[name]
        st["attach"] = dict(kind="bone", rig=name, bone="root" if "root" in rig.data.bones else None, point=None, dist=None, why="the character's armature")


def _spine_state(F, picks, variant, sockets, origin, direction):
    res = flat_chain.spine(F, picks)
    if not res["ok"]:
        return _refusal(variant, sockets, origin, direction, res["reason"], F, res["piece"])
    torso = res["piece"]
    taken, _r = rigged(F)
    if torso.id in taken:
        return _refusal(variant, sockets, origin, direction, "this torso already follows an armature asset", F, torso)
    names = ["pelvis", "spine_1", "spine_2", "chest", "neck_base"]
    comp = flat_chain.component(F, torso)
    # BFA #7394 - the head and everything on it goes with the spine (it stayed behind on most characters); shown like any piece, a click takes one out
    chosen = [torso.id] + flat_chain.head_of(F, torso, comp, res.get("front", 0), taken)
    model = dict(F=F, variant=variant, names=names, leg=False, spine=True, chosen=chosen, override={}, clicked={}, flip=False, comp=comp,
                 joints=res["joints"], ask=[], torso=torso.id, front=res.get("front", 0), rev=next(_serial))
    _spine_slots(model)
    pts = world_joints(model)
    front = pts[0] @ Vector(F.n)
    # BFA #7394 - on all fours the front pair of sockets takes legs as the hind pair does
    kinds = dict(shoulder="leg_root" if res.get("front") else "limb_root", hip="leg_root", neck="head_root")
    socks = [(k, F.world(q, front), kinds[k.split("_")[0]], (k.split("_") + ["C"])[1], False) for k, q in res["sockets"].items()]
    st = _state(variant, sockets, origin, direction, names, pts, model, socks, "torso: please check")
    name = _rig_of(model)
    # BFA #7394 - an armature that has a spine already belongs to another character (this torso does not follow it): the new spine gets an armature of its own
    if name is not None and any(c.get("bfa_rig_kind") == "spine" for c in bpy.data.objects[name].data.collections_all):
        name, model["own_rig"] = None, True
    model["rig"] = name
    edit = bpy.context.edit_object
    if (edit is None or model.get("own_rig")) and model["rig"]:
        rig = bpy.data.objects[model["rig"]]
        st["attach"] = dict(kind="bone", rig=rig.name, bone="root" if "root" in rig.data.bones else None, point=None, dist=None, why="the character's armature")
    return st


def lying_recipe(rec):
    """BFA #7394 - the spine recipe for a body on all fours: the front sockets are leg sockets"""
    rec = copy.deepcopy(rec)
    for so in rec.get("sockets_out", []):
        if so["bone"].startswith("SOCK-shoulder"):
            so["kind"] = "leg_root"
    return rec


def _spine_slots(model):
    model["slots"] = [[] for _ in range(4)]
    for i in model["chosen"]:
        if i == model["torso"]:
            for s in model["slots"]:
                s.append(i)
        else:
            model["slots"][3].append(i)


def status_text(st, label):
    n = len(st["flat"]["chosen"])
    return "%s: %d piece%s under the cursor's limb, release to check %s" % (label, n, "" if n == 1 else "s", "it" if n == 1 else "them")


# --------------------------------------------------------------------------------------------- the adjust mode
def begin(context, st, defn):
    from . import adjust as A
    model = st["flat"]
    part = A.part_from_state(st, defn)
    A._start(context, "drop", [part], "Adjust: %s" % part["label"], st["guess"]["text"], [], False,
             dict(offered=False, default=False, warning=None, reasons=["flat target"]))
    A.ADJ["flat_model"] = model
    A.ADJ["guess_kind"] = "flat"
    context.window_manager.bfa_rig_adj_parent = True
    A.ADJ["ask_parent"] = False
    A.ADJ["obj_name"] = None
    model["rev"] = next(_serial)
    A._redraw()
    return part


def model():
    from . import adjust as A
    return A.ADJ.get("flat_model") if A.ADJ.get("active") else None


def pending():
    """the joints the artist is still asked for (a dragged handle is an answer)"""
    from . import adjust as A
    m = model()
    if m is None:
        return []
    moved = A.ADJ["parts"][0]["moved"]
    return [k for k in m["ask"] if m["names"][k] not in moved]


def update_part():
    """the handles follow the model (a handle the artist dragged stays)"""
    from . import adjust as A
    m = model()
    part = A.ADJ["parts"][0]
    for name, p in zip(m["names"], world_joints(m)):
        if name not in part["moved"]:
            part["pos"][name] = p
            part["pos0"][name] = p.copy()
    A.sync_part(part)
    m["rev"] = next(_serial)
    A.ADJ["ask_parent"] = False
    A._redraw()


def click(context, origin, direction, shift=False):
    """a click in the viewport while adjusting. -> a short message, or None when nothing drawn was hit (the click is not ours)"""
    from . import adjust as A
    m = model()
    F = m["F"]
    picks = F.pick_all(origin, direction)
    if not picks:
        return None
    _t, piece, hit = picks[0]
    want = pending()
    A.push_history()
    if want and piece.id in m["chosen"] and not shift:
        flat_chain.click_joint(m, want[0], F.q_of(hit))
        msg = "joint placed on %s" % piece.id
    elif m.get("spine"):
        if piece.id == m["torso"]:
            msg = "the torso stays"
        else:
            m["chosen"] = [i for i in m["chosen"] if i != piece.id] if piece.id in m["chosen"] else m["chosen"] + [piece.id]
            _spine_slots(m)
            msg = "%s %s" % (piece.id, "in" if piece.id in m["chosen"] else "out")
    elif shift:
        flat_chain.shift(m, piece.id)
        msg = "%s is now in segment %d" % (piece.id, 1 + next((k for k, s in enumerate(m["slots"]) if piece.id in s), 0))
    else:
        flat_chain.toggle(m, piece.id)
        msg = "%s %s" % (piece.id, "in" if piece.id in m["chosen"] else "out")
    update_part()
    print("BFA_RIG flat click: %s" % msg)
    return msg


def flip():
    from . import adjust as A
    m = model()
    if m.get("spine"):
        return
    A.push_history()
    m["flip"] = not m["flip"]
    m["clicked"] = {}
    flat_chain.recompute(m)
    A.ADJ["parts"][0]["moved"] = set()
    update_part()


def snapshot():
    m = model()
    return None if m is None else flat_chain.copy_of(m)


def restore(snap):
    m = model()
    if m is None or snap is None:
        return
    if m.get("spine"):
        m["chosen"] = list(snap["chosen"])
        _spine_slots(m)
    else:
        flat_chain.set_from(m, snap)
    m["rev"] = next(_serial)


def parent_questions():
    from . import adjust as A
    m = model()
    if m is None or not bpy.context.window_manager.bfa_rig_adj_parent:
        return []
    st = A.ADJ["parts"][0]["state"]
    rig = (st.get("attach") or {}).get("rig") or m.get("rig")
    return flat_attach.questions(m, rig)


def blocked():
    """why Build has to wait, or None"""
    m = model()
    if m is None:
        return None
    if not m["chosen"]:
        return "no piece in the limb: click one"
    want = pending()
    if want:
        q = flat_chain.question(m, want[0])
        return ("Only one piece here: " + q) if len(m["chosen"]) == 1 else q[0].upper() + q[1:]
    return None


def legend():
    m = model()
    names = SEG_NAMES.get(m["variant"]) or SEG_NAMES["leg" if m["leg"] else "arm"]
    if len(names) != len(m["slots"]):
        names = [str(i + 1) for i in range(len(m["slots"]))]
    return "  ".join("%s %d" % (n, len(s)) for n, s in zip(names, m["slots"]))


# --------------------------------------------------------------------------------------------- the area fills
def fills(m):
    """[(triangles, colour)] front to back: the limb's pieces in the colour of their segment, the rest of the character dim"""
    key = m.get("rev", 0)
    if _batches.get("fills_key") == key:
        return _batches["fills"]
    F = m["F"]
    J = m.get("joints") or []
    out = []
    comp = set(m.get("comp") or ()) | set(m["chosen"])
    lift = max(2e-5, 0.25 * F.cell)
    for p in sorted((F.by_id[i] for i in comp if i in F.by_id), key=lambda p: -p.depth):
        segs = [k for k, ids in enumerate(m["slots"]) if p.id in ids] if p.id in m["chosen"] else []
        if not segs:
            out.append((F.triangles(p, lift), DIM))
        elif len(segs) == 1 or len(J) < 2:
            out.append((F.triangles(p, lift), SEG_COLOURS[segs[0] % len(SEG_COLOURS)]))
        else:          # one drawing over several segments: coloured by the segment each place will follow
            Q = F.cells(p)
            P3 = np.column_stack([Q, np.zeros(len(Q))])
            W = flat_attach.chain_weights(P3, [(q[0], q[1], 0.0) for q in J], [1e-6] * (len(J) - 2))
            W[:, [k for k in range(W.shape[1]) if k not in segs]] = 0.0
            best = np.where(W.max(axis=1) > 0, W.argmax(axis=1), segs[0])
            jj, ii = np.nonzero(p.mask)
            for k in segs:
                sub = flat.Piece(p.obj, p.part, p.depth)
                sub.i0, sub.j0, sub.mask = p.i0, p.j0, np.zeros_like(p.mask)
                sub.mask[jj[best == k], ii[best == k]] = True
                if sub.mask.any():
                    out.append((F.triangles(sub, lift), SEG_COLOURS[k % len(SEG_COLOURS)]))
    _batches["fills_key"], _batches["fills"] = key, out
    _batches.pop("gpu", None)
    return out


def draw_fills(items):
    """items: [(triangles, colour)] front first; each place is painted once (the front-most fill)"""
    import gpu
    from gpu_extras.batch import batch_for_shader
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    cache = _batches.get("gpu")
    if cache is None or cache[0] is not items:
        cache = (items, [(batch_for_shader(shader, 'TRIS', {"pos": t}), c) for t, c in items if len(t)])
        _batches["gpu"] = cache
    DRAW_LOG[:] = [(tuple(c), len(t)) for t, c in items]
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.depth_mask_set(True)
    gpu.state.face_culling_set('NONE')
    shader.bind()
    for batch, colour in cache[1]:          # front first: what is behind a fill already drawn is rejected by depth
        shader.uniform_float("color", colour)
        batch.draw(shader)
    gpu.state.depth_mask_set(False)
    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('NONE')


def draw_state(st):
    """the fills of a drop preview state"""
    if st.get("flat") is not None:
        draw_fills(fills(st["flat"]))
    elif st.get("flat_fills"):
        draw_fills(st["flat_fills"])


def draw_adjust():
    from . import entry
    m = model()
    if m is not None and entry.disp("highlight"):
        draw_fills(fills(m))


def clear():
    _batches.clear()
    flat.clear()
