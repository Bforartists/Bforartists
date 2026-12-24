# SPDX-License-Identifier: GPL-2.0-or-later
"""The adjust mode of the rig kit (research prototype, #7288): after a drop, or on a built rig, the artist corrects or places the joints of a part with handles
while the view stays free, then confirms. This file holds the session, the handles (a gizmo group), the snapping, the drawing and the build/apply logic. The
header block, the operators, the panels and the menus are in adjust_ui.py.

Why a state with a gizmo group and not one modal operator: a modal operator owns the events; the artist must be able to orbit, pan, zoom and use the numpad
while the handles are on screen. A gizmo group receives the events that land on one of its gizmos and leaves everything else to the view's own navigation.
The handle gizmo is a Python gizmo (BFA_RIG_GT_anchor) because the built-in move gizmo moves in the view plane only; ours snaps to the middle of whatever lies
under the mouse (the centre of the thickness along the view ray, across the target objects), moves freely with Ctrl held (Alt+click never reaches a gizmo in the Bforartists keymap) and along the limb with Shift.

Session (ADJ, a dict; empty = not adjusting):
  kind     "drop" (a part that is not built yet: Build makes it), "part" / "rig" (parts of a built kit rig: Apply rebuilds the ones whose anchors changed)
  parts    one dict per part: label, variant, names (anchor names in order), pos (name -> world position), pos0 (as the guess / the stored data had them), moved (names the
           artist dragged: kept, never overwritten by a new guess), state (the drop state of a new part) or rig/coll (a built part), view_state (what the preview draws)
  flat     [(part index, anchor name)] the order of the gizmos
  objs     {object name: taken} the target objects the parenting option takes (white = taken; a click toggles)
Nothing in the scene changes until Build / Apply.
"""
import json
import math
import time
import numpy as np
import bpy
from mathutils import Vector, Matrix
from bpy_extras import view3d_utils

from . import drop
from . import build as build_part
from . import attach
from . import limb

ADJ = {}              # the session
OFFER = {}            # the short-lived "Arm.L built - Adjust" offer after a confident drop
OFFER_SECONDS = 6.0
LINK_DISTANCE = 0.002 # anchors of two parts closer than this (m) at the start are one point (a shared socket)
HANDLE_PX = 9         # handle radius on screen
PICK_PX = 16          # a mouse this close (px) to a handle picks it
TAP_PX = 3            # BFA #7394 - a press and release within this distance is a click, not a drag
GROUP_SKIN_MAX = 4      # a group of at most this many meshes (the alien arm: two) may be skinned; more is a pile of pieces: parenting only
MOVED_EPS = 0.0005    # an anchor that differs from the stored one by more than this (m) counts as changed

COL_ANCHOR = (1.0, 0.8, 0.15, 1.0)        # a guessed anchor
COL_MOVED = (0.3, 0.85, 1.0, 1.0)         # an anchor the artist moved
COL_HOT = (1.0, 1.0, 1.0, 1.0)            # under the mouse / being dragged
COL_BEND = (1.0, 0.45, 0.9, 1.0)          # the bend arrow of the elbow / knee
COL_TEXT = (1.0, 1.0, 1.0, 1.0)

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


def flat_anchors():
    return [(pi, n) for pi, p in enumerate(ADJ["parts"]) for n in p["joint_names"] + p["sock_names"]]


def compute_links():
    """anchors of different parts that start on the same point are one: moving the shared shoulder socket moves the arm's shoulder too"""
    flat = flat_anchors()
    links = []
    for i, (pa, na) in enumerate(flat):
        for (pb, nb) in flat[i + 1:]:
            if pa != pb and (ADJ["parts"][pa]["pos0"][na] - ADJ["parts"][pb]["pos0"][nb]).length < LINK_DISTANCE:
                links.append(((pa, na), (pb, nb)))
    return links


def move_anchor(pi, name, pos):
    """set an anchor (and the anchors linked to it) to a world position; mark them moved; refresh the previews"""
    group = {(pi, name)}
    for a, b in ADJ.get("links", []):
        if a in group or b in group:
            group |= {a, b}
    for (qi, qn) in group:
        p = ADJ["parts"][qi]
        p["pos"][qn] = Vector(pos)
        p["moved"].add(qn)
        sync_part(p)
    ADJ["dirty"] = True


def reset_anchor(pi, name):
    p = ADJ["parts"][pi]
    p["pos"][name] = p["pos0"][name].copy()
    p["moved"].discard(name)
    sync_part(p)


def moved_anchors(part):
    """names whose position differs from where the part started"""
    return [n for n in part["joint_names"] + part["sock_names"] if (part["pos"][n] - part["pos0"][n]).length > MOVED_EPS]


# --------------------------------------------------------------------------------------------- session
def _redraw():
    wm = bpy.context.window_manager
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()
                for r in a.regions:
                    r.tag_redraw()


def active():
    return bool(ADJ.get("active"))


MENU_COLLAPSE_BELOW = 820     # a 3D View header narrower than this (in UI-scale-free units) cannot hold its menus and the block: the menus are collapsed while adjusting
EDITOR_MENU_HIDE_BELOW = 560  # ... and below this the editor type button goes too
_menu_saved = {}              # area pointer -> (show_menus, show_editortypemenu) as the artist had them


def _menus_apply(area, collapse, hide_editor):
    key = area.as_pointer()
    if (collapse or hide_editor) and key not in _menu_saved:
        _menu_saved[key] = (area.show_menus, area.show_editortypemenu)
    if key in _menu_saved:
        was_menus, was_editor = _menu_saved[key]
        want_menus = False if collapse else was_menus
        want_editor = False if hide_editor else was_editor
        if area.show_menus != want_menus or area.show_editortypemenu != want_editor:
            area.show_menus, area.show_editortypemenu = want_menus, want_editor
            area.tag_redraw()
        if not collapse and not hide_editor:
            del _menu_saved[key]


def _menus_restore_all():
    wm = bpy.context.window_manager
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D' and a.as_pointer() in _menu_saved:
                _menus_apply(a, False, False)
    _menu_saved.clear()


def _menus_tick():
    """BFA #7288: on a split 3D View (538 px) the header's menus pushed Build and Cancel out of sight. While the mode is on, a narrow header gets its menus collapsed
    (the area's own "Show Menus" switch) and, narrower still, loses the editor type button; both are put back when the header is wide again and when the session ends."""
    if not ADJ.get("active"):
        _menus_restore_all()
        return None
    ui = ui_scale()
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type != 'VIEW_3D':
                continue
            hdr = next((r for r in a.regions if r.type == 'HEADER'), None)
            if hdr is None:
                continue
            units = hdr.width / ui
            _menus_apply(a, units < MENU_COLLAPSE_BELOW, units < EDITOR_MENU_HIDE_BELOW)
    return 0.3


def snapshot():
    """the state a handle move or a flip or a piece toggle changes: every anchor, the moved sets, the taken objects"""
    from . import flat_ui          # BFA #7394 - and the pieces of a flat limb
    return dict(flat_model=flat_ui.snapshot(), pos=[{k: v.copy() for k, v in p["pos"].items()} for p in ADJ["parts"]], moved=[set(p["moved"]) for p in ADJ["parts"]], objs=dict(ADJ.get("objs", {})),
                flip=[bool(p.get("flip_bend")) for p in ADJ["parts"]])


def restore(snap):
    from . import flat_ui          # BFA #7394
    flat_ui.restore(snap.get("flat_model"))
    for p, pos, mv in zip(ADJ["parts"], snap["pos"], snap["moved"]):
        p["pos"] = {k: v.copy() for k, v in pos.items()}
        p["moved"] = set(mv)
        sync_part(p)
    ADJ["objs"] = dict(snap["objs"])
    for p, f in zip(ADJ["parts"], snap.get("flip", [])):
        p["flip_bend"] = f
    _redraw()


def push_history():
    """a step the artist can take back with Ctrl+Z while the mode is on (own small history: handle moves are not undo steps of the file)"""
    ADJ.setdefault("undo", []).append(snapshot())
    ADJ["redo"] = []


def history_undo():
    """-> a sentence for the status bar. Never touches the file's undo stack: the build underneath stays"""
    st = ADJ.get("undo", [])
    if not st:
        return "Adjust: nothing to undo (no handle move left)"
    ADJ.setdefault("redo", []).append(snapshot())
    restore(st.pop())
    return "Adjust: handle move undone (%d left)" % len(st)


def history_redo():
    rd = ADJ.get("redo", [])
    if not rd:
        return "Adjust: nothing to redo"
    ADJ.setdefault("undo", []).append(snapshot())
    restore(rd.pop())
    return "Adjust: handle move redone"


def check_alive():
    """after an undo or a file load: end the session when what it adjusts is gone (the objects it targets, or the rig it rebuilds)"""
    if OFFER and (OFFER.get("rig") not in bpy.data.objects or OFFER.get("coll") not in bpy.data.objects[OFFER["rig"]].data.collections_all):
        clear_offer()          # a new file or an undo: the rig the offer talks about is not there
    if not ADJ.get("active"):
        return
    gone = [n for n in list(ADJ.get("objs", {})) + list(ADJ.get("snap", [])) if n not in bpy.data.objects]
    rig = bpy.data.objects.get(ADJ["rig"]) if ADJ.get("rig") else None
    # a Ctrl+Z inside Adjust Armature Asset right after a drop undoes the build of the part; the rig stays (other parts) but the part's collection is gone
    if rig is not None and any(p.get("coll") and p["coll"] not in rig.data.collections_all for p in ADJ.get("parts", [])):
        gone.append("bone collection of the asset")
    if ADJ.get("flat_model") is not None:          # BFA #7394 - a flat limb names its pieces in the model, not in objs: a new file left the old character's areas on screen
        gone += [n for n in {q.obj for p in ADJ["parts"] for q in p["model"]["F"].pieces} if n not in bpy.data.objects]
    if (ADJ.get("rig") and rig is None) or gone:
        print("BFA_RIG adjust ended: its objects are gone (undo or load)")
        end_session(quiet=True)


def _start(context, kind, parts, title, guess_text, objs, targets_taken_default, skin_info=None, rig=None):
    from . import wizard
    wizard.end(context)
    end_session(context, quiet=True)
    clear_offer()
    wm = context.window_manager
    ADJ.clear()
    snap = [o.name for o in objs]
    if rig is not None:         # a re-adjust: the meshes the rig deforms are what the handles snap to, besides the pieces parented to it
        for o in bpy.data.objects:
            if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers) and o.name not in snap:
                snap.append(o.name)
    ADJ.update(active=True, kind=kind, parts=parts, title=title, guess_text=guess_text, objs={o.name: bool(targets_taken_default) for o in objs}, snap=snap, skin_info=skin_info or {},
               hot=None, dirty=True, rig=rig.name if rig is not None else None, started=time.perf_counter(), area_height=0, mode0=context.mode)
    ADJ["links"] = compute_links()
    ADJ["flat"] = flat_anchors()
    ADJ["guess_kind"] = "built" if kind != "drop" else None
    wm.bfa_rig_adj_parent = bool(targets_taken_default) and len(objs) >= 2
    wm.bfa_rig_adj_skin = bool((skin_info or {}).get("default", False))
    dg = context.evaluated_depsgraph_get()
    drop.ensure_highlights(dg, list(ADJ["objs"]))
    ADJ["draw_view"] = bpy.types.SpaceView3D.draw_handler_add(_draw_view, (), 'WINDOW', 'POST_VIEW')
    ADJ["draw_px"] = bpy.types.SpaceView3D.draw_handler_add(_draw_pixels, (), 'WINDOW', 'POST_PIXEL')
    try:
        wm.gizmo_group_type_ensure("BFA_RIG_GGT_adjust")
    except Exception as ex:
        print("BFA_RIG: gizmo group not ensured:", ex)
    _redraw()
    from . import entry
    entry.set_status(context, "Adjust")          # BFA #7382: Enter and Esc are named, and where the buttons are when the tool settings bar is hidden
    print("BFA_RIG adjust started: %s, %s, %d anchors, guess: %s" % (kind, title, len(ADJ["flat"]), guess_text))


def is_rigged(obj):
    """True when the object, or one of its ancestors, hangs from a bone of a rig of the kit (a piece an earlier part already took)"""
    o = obj
    while o is not None:
        if o.parent is not None and o.parent_type == 'BONE' and o.parent.type == 'ARMATURE' and o.parent.data.get("bfa_rigging_kit"):
            return True
        o = o.parent
    return False


def begin_drop(context, state, defn):
    """The release found something that needs the artist's eye (not confident, several objects, or nothing found): nothing is built yet, the anchors appear."""
    if state.get("flat") is not None:          # BFA #7394 - a flat character: the adjust mode shows the pieces (flat_ui.py)
        from . import flat_ui
        return flat_ui.begin(context, state, defn)
    part = part_from_state(state, defn)
    t = state["tube"]
    objs = [bpy.data.objects[n] for n in (state.get("targets") or []) if n in bpy.data.objects and bpy.data.objects[n].type == 'MESH']
    g = state.get("guess") or {}
    skin = None
    if len(objs) == 1:
        skin = attach.skin_info(objs[0], context.evaluated_depsgraph_get(), g.get("kind") == "mesh")
        # a guess that is not the mesh finder's is not a measured limb: no skin by default (the maintainer: do not bog the artist down with messy weights)
        if g.get("kind") in ("shape", "group", "default", "tree"):
            skin = dict(skin, default=False, reasons=skin["reasons"] + ["the joints were %s" % g.get("text", "guessed")])
    elif 1 < len(objs) <= GROUP_SKIN_MAX and g.get("kind") == "group":
        skin = dict(offered=True, default=False, warning="several objects: each is skinned on its own, weights are not shared across them", reasons=["several objects"])
    elif len(objs) > 1:
        skin = dict(offered=False, default=False, warning="skinning is not offered for a pile of pieces: they are parented rigidly instead", reasons=["several objects"])
    title = "Adjust: %s" % part["label"]
    _start(context, "drop", [part], title, g.get("text", ""), objs, len(objs) >= 2, skin)
    rigged = [o.name for o in objs if is_rigged(o)]
    for n in rigged:
        ADJ["objs"][n] = False          # pieces an earlier part already took are left out unless the artist clicks them in
    ADJ["rigged"] = len(rigged)
    if rigged:
        context.window_manager.bfa_rig_adj_parent = any(ADJ["objs"].values()) and len(objs) >= 2
    ADJ["obj_name"] = t["obj"].name if t.get("obj") is not None else None
    ADJ["notes"] = g.get("notes", {})
    ADJ["guess_kind"] = g.get("kind")
    b = state.get("bias") or {}
    ADJ["bias_note"] = "turned over: %s" % b["why"] if b.get("turned") else ""          # BFA #7382: the header says why the ends are this way round
    return part


def begin_rig(context, rig, only_coll=None):
    """Adjust a built kit rig: every part (Adjust Rig), or one (Adjust Armature Asset)"""
    parts = []
    for c in rig.data.collections_all:
        if "bfa_rigging_anchors" in c and "bfa_rigging_recipe" in c and (only_coll is None or c.name == only_coll):
            parts.append(part_from_rig(rig, c))
    if not parts:
        raise RuntimeError("this armature holds no armature asset of the kit that can be adjusted")
    objs = [o for o in bpy.data.objects if o.parent == rig and o.parent_type == 'BONE' and o.type in ('MESH', 'EMPTY')]
    meshes = []
    for o in objs:
        meshes += [m for m in ([o] + list(o.children_recursive)) if m.type == 'MESH']
    meshes = list({m.name: m for m in meshes}.values())
    title = "Adjust: %s" % (parts[0]["label"] if len(parts) == 1 else "%d assets" % len(parts))
    skin = dict(offered=any(p["options"]["skin"] for p in parts), default=any(p["options"]["skin"] for p in parts), warning=None, reasons=[])
    _start(context, "part" if len(parts) == 1 else "rig", parts, title, "the asset as it was built", meshes, bool(meshes), skin, rig=rig)
    context.window_manager.bfa_rig_adj_parent = any(p["options"]["parent"] for p in parts)
    return parts


def end_session(context=None, quiet=False):
    if not ADJ:
        return
    for k in ("draw_view", "draw_px"):
        h = ADJ.get(k)
        if h is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
            except Exception:
                pass
    wm = bpy.context.window_manager
    try:
        wm.gizmo_group_type_unlink_delayed("BFA_RIG_GGT_adjust")
    except Exception:
        pass
    ADJ.clear()
    from . import entry
    entry.clear_status()
    _menus_restore_all()
    _redraw()
    if not quiet:
        print("BFA_RIG adjust ended")


# --------------------------------------------------------------------------------------------- snapping and the drag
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


def closest_on_line(o, d, a, u):
    """the point on the line a + s*u nearest to the ray o + t*d"""
    w = a - o
    uu, dd, ud = u.dot(u), d.dot(d), u.dot(d)
    den = uu * dd - ud * ud
    if abs(den) < 1e-9:
        return a.copy()
    s = (ud * d.dot(w) - dd * u.dot(w)) / den
    return a + u * s


def _flat_plane(part):
    """BFA #7394 - the normal of a flat part's plane (new or built), else None"""
    if part.get("model") is not None:
        return Vector(part["model"]["F"].n)
    return Vector(part["flat_plane"]) if part.get("flat_plane") else None


def drag_position(context, region, rv3d, mouse, pi, name, alt=False, shift=False, start=None):
    part = ADJ["parts"][pi]
    cur = part["pos"][name]
    free = view3d_utils.region_2d_to_location_3d(region, rv3d, mouse, cur)
    plane = _flat_plane(part)          # BFA #7394 - a flat part is placed on its plane: no depth to guess, nothing to snap to
    if plane is not None:
        o, d = drop.RegionView(region, rv3d).ray_at(mouse)
        if abs(d.dot(plane)) > 1e-3:
            free = o + d * ((cur - o).dot(plane) / d.dot(plane))
            return free
    if shift:
        names = part["joint_names"]
        k = names.index(name) if name in names else -1
        if 0 < k < len(names) - 1:
            u = (part["pos"][names[k + 1]] - part["pos"][names[k - 1]]).normalized()
        elif name in names:
            u = (part["pos"][names[1]] - part["pos"][names[0]]).normalized() if k == 0 else (part["pos"][names[-1]] - part["pos"][names[-2]]).normalized()
        else:
            u = Vector((0, 0, 1))
        o, d = drop.RegionView(region, rv3d).ray_at(mouse)
        return closest_on_line(o, d, start if start is not None else cur, u)
    if context.window_manager.bfa_rig_adj_snap and not alt and ADJ.get("snap"):
        length = sum((part["pos"][a] - part["pos"][b]).length for a, b in zip(part["joint_names"], part["joint_names"][1:]))
        limit = max(2.0 * context.window_manager.bfa_rig_max_radius, 0.5 * length)
        c = snap_to_middle(context, region, rv3d, mouse, ADJ["snap"], limit)
        if c is not None:
            return c
    return free


class BFA_RIG_GT_anchor(bpy.types.Gizmo):
    """One handle: a joint or socket of a part. Picks within PICK_PX of its screen position; drags in the view plane, snapped to the middle of what is under it."""
    bl_idname = "BFA_RIG_GT_anchor"

    def _pos(self):
        pi, n = ADJ["flat"][self.idx]
        return ADJ["parts"][pi]["pos"][n]

    def test_select(self, context, location):
        if not ADJ.get("active") or self.idx >= len(ADJ["flat"]):
            return -1
        p = view3d_utils.location_3d_to_region_2d(context.region, context.region_data, self._pos())
        if p is None:
            return -1
        return 0 if (p - Vector(location)).length <= PICK_PX * ui_scale() else -1

    def draw(self, context):
        if not ADJ.get("active") or self.idx >= len(ADJ["flat"]):
            return
        if self.is_highlight or self.is_modal:
            ADJ["hot"] = self.idx
        elif ADJ.get("hot") == self.idx:
            ADJ["hot"] = None

    def invoke(self, context, event):
        pi, n = ADJ["flat"][self.idx]
        switched = ADJ.get("flat_model") is not None and pi != ADJ.get("sel")
        if switched:          # BFA #7394 - a handle of another limb makes that limb the active one
            from . import flat_ui
            flat_ui.select(pi)
        ADJ.setdefault("invokes", []).append(dict(idx=self.idx, alt=event.alt, shift=event.shift, ctrl=event.ctrl))
        push_history()
        ADJ["drag"] = dict(idx=self.idx, history_len=len(ADJ["undo"]), start=ADJ["parts"][pi]["pos"][n].copy(), before={(q, m): ADJ["parts"][q]["pos"][m].copy() for (q, m) in ADJ["flat"]},
                           moved_before={i: set(p["moved"]) for i, p in enumerate(ADJ["parts"])})
        ADJ["hot"] = self.idx
        ADJ["drag"].update(mouse=(event.mouse_region_x, event.mouse_region_y), shift=event.shift, tap=True, switched=switched)          # BFA #7394
        return {'RUNNING_MODAL'}

    def modal(self, context, event, tweak):
        if not ADJ.get("active") or "drag" not in ADJ:
            return {'CANCELLED'}
        pi, n = ADJ["flat"][self.idx]
        region, rv3d = context.region, context.region_data
        mouse = (event.mouse_region_x, event.mouse_region_y)
        if ADJ.get("flat_model") is not None and ADJ["drag"]["tap"]:          # BFA #7394 - flat: nothing moves until the mouse does (a click moved the joint to the mouse)
            if (Vector(mouse) - Vector(ADJ["drag"]["mouse"])).length <= TAP_PX * ui_scale():
                return {'RUNNING_MODAL'}
            ADJ["drag"]["tap"] = False
        free = event.alt or event.ctrl            # Ctrl (or Alt, where the system lets it through) moves freely; Shift moves along the limb
        pos = drag_position(context, region, rv3d, mouse, pi, n, alt=free, shift=event.shift, start=ADJ["drag"]["start"])
        move_anchor(pi, n, pos)
        ADJ["last_drag"] = dict(anchor=n, pos=list(pos), snapped=bool(context.window_manager.bfa_rig_adj_snap and not free and not event.shift), alt=event.alt, ctrl=event.ctrl, shift=event.shift)
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def exit(self, context, cancel):
        d = ADJ.pop("drag", None)
        if d is not None:
            same = all((ADJ["parts"][q]["pos"][m] - v).length < 1e-9 for (q, m), v in d["before"].items())
            if (cancel or same) and len(ADJ.get("undo", [])) >= d["history_len"]:
                ADJ["undo"] = ADJ["undo"][:d["history_len"] - 1]              # a click without a move, or a cancelled drag, is no step
        if cancel and d is not None:
            for (q, m), v in d["before"].items():
                ADJ["parts"][q]["pos"][m] = v
            for i, s in d["moved_before"].items():
                ADJ["parts"][i]["moved"] = s
            for p in ADJ["parts"]:
                sync_part(p)
        if d is not None and d["tap"] and not cancel and ADJ.get("flat_model") is not None and not d["switched"]:
            # BFA #7394 - a click on a handle is a click on the piece under it (a hand can be covered by its two handles). Not when the click has just made the limb the
            # active one: it went on to the piece and took it out of the limb the artist only wanted to select
            from . import flat_ui
            flat_ui.click(context, *drop.RegionView(context.region, context.region_data).ray_at(d["mouse"]), shift=d["shift"])
        ADJ["hot"] = None
        if context.area:
            context.area.tag_redraw()


class BFA_RIG_GGT_adjust(bpy.types.GizmoGroup):
    bl_idname = "BFA_RIG_GGT_adjust"
    bl_label = "Rig kit adjust handles"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = set()

    @classmethod
    def poll(cls, context):
        return bool(ADJ.get("active"))

    def _rebuild(self):
        self.gizmos.clear()
        for i in range(len(ADJ.get("flat", []))):
            gz = self.gizmos.new(BFA_RIG_GT_anchor.bl_idname)
            gz.idx = i
        self._sig = len(ADJ.get("flat", []))

    def setup(self, context):
        self._rebuild()

    def refresh(self, context):
        if getattr(self, "_sig", None) != len(ADJ.get("flat", [])):
            self._rebuild()


# --------------------------------------------------------------------------------------------- drawing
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


def _circle_pts(c, right, up, r, n=20):
    return [c + (right * math.cos(2 * math.pi * i / n) + up * math.sin(2 * math.pi * i / n)) * r for i in range(n + 1)]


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


def _draw_view():
    if not ADJ.get("active"):
        return
    region, rv3d = bpy.context.region, bpy.context.region_data
    if rv3d is None:
        return
    import gpu
    from gpu_extras.batch import batch_for_shader
    m = rv3d.view_matrix.inverted().to_3x3()
    right, up = m @ Vector((1, 0, 0)), m @ Vector((0, 1, 0))
    for n, taken in ADJ["objs"].items():
        if taken:
            drop._draw_target(n)
    if ADJ.get("flat_model") is not None:          # BFA #7394 - the limb's pieces as area fills, the rest of the character dim
        from . import flat_ui
        flat_ui.draw_adjust()
    flat_sel = ADJ.get("sel") if ADJ.get("flat_model") is not None else None          # BFA #7394 - with several flat limbs the active one stands out
    # BFA #7394 - with several flat limbs the active one is drawn last, thicker and on a dark edge; the others faint and thin (still clickable)
    several = flat_sel is not None and len(ADJ["parts"]) > 1
    for pi_, part in sorted(enumerate(ADJ["parts"]), key=lambda x: x[0] == flat_sel):
        g = drop.preview_geometry(part["view_state"], (right, up))
        lines = g["polylines"]
        if several and pi_ == flat_sel:
            drop._draw_polylines([dict(p, colour=(0.02, 0.02, 0.02, 0.9), width=p["width"] + 5.0) for p in lines])
            drop._draw_polylines([dict(p, width=p["width"] + 1.5) for p in lines])
        elif several:
            drop._draw_polylines([dict(p, colour=(0.75, 0.75, 0.75, 0.35), width=max(1.0, p["width"] - 1.5)) for p in lines])
        else:
            drop._draw_polylines(lines)
        arrows = bend_arrow(part) if flat_sel is None or pi_ == flat_sel else None
        if arrows:
            drop._draw_polylines([dict(points=pts, colour=COL_BEND, width=3.0) for pts in arrows])
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    sh_l = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    vp = gpu.state.viewport_get()
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')
    hot = ADJ.get("hot")
    asked = _asked()
    for i, (pi, n) in sorted(enumerate(ADJ["flat"]), key=lambda x: x[1][0] == flat_sel):          # BFA #7394 - the active limb's handles on top
        part = ADJ["parts"][pi]
        c = part["pos"][n]
        mine = several and pi == flat_sel
        faint = several and not mine and (pi, n) not in asked
        r = px_world(region, rv3d, c, HANDLE_PX * ui_scale() * (1.25 if mine else 0.6 if faint else 1.0))
        col = COL_MOVED if n in part["moved"] else COL_ANCHOR
        if faint:
            col = (0.75, 0.75, 0.75, 0.45)
        if mine:          # a dark ring round the handle
            edge = batch_for_shader(sh_l, 'LINE_STRIP', {"pos": [tuple(v) for v in _circle_pts(c, right, up, r * (1.5 if hot == i else 1.0), 24)]})
            sh_l.bind()
            sh_l.uniform_float("viewportSize", (vp[2], vp[3]))
            sh_l.uniform_float("lineWidth", 6.0)
            sh_l.uniform_float("color", (0.02, 0.02, 0.02, 0.9))
            edge.draw(sh_l)
        fan = [c] + _circle_pts(c, right, up, r, 20)
        b = batch_for_shader(shader, 'TRI_FAN', {"pos": [tuple(v) for v in fan]})
        shader.bind()
        shader.uniform_float("color", (col[0], col[1], col[2], 0.0 if (pi, n) in asked else 0.95 if mine else 0.15 if faint else 0.55))          # BFA #7394 - a joint still asked for is an empty ring
        b.draw(shader)
        ring = _circle_pts(c, right, up, r * (1.5 if hot == i else 1.0), 24)
        b2 = batch_for_shader(sh_l, 'LINE_STRIP', {"pos": [tuple(v) for v in ring]})
        sh_l.bind()
        sh_l.uniform_float("viewportSize", (vp[2], vp[3]))
        sh_l.uniform_float("lineWidth", 3.0 if hot == i else 2.0)
        sh_l.uniform_float("color", COL_HOT if hot == i else col)
        b2.draw(sh_l)
    gpu.state.blend_set('NONE')


def _asked():
    """BFA #7394 - (limb, joint name) of the joints of the flat limbs the artist is still asked for: they must not look like a proposal"""
    if ADJ.get("flat_model") is None:
        return ()
    from . import flat_ui
    return {(pi, p["model"]["names"][k]) for pi, p in enumerate(ADJ["parts"]) for k in flat_ui.pending(p)}


def _side_labels(region, rv3d):
    """BFA #7394 - a flat limb that runs up and down: the names stand beside the handles, away from the bend arrow (above and below they ran into each other and the limb).
    -> 1 right, -1 left, None (a limb that runs across: above and below as before)"""
    if ADJ.get("flat_model") is None:
        return None
    part = ADJ["parts"][ADJ["sel"]]
    P = [view3d_utils.location_3d_to_region_2d(region, rv3d, part["pos"][n]) for n in part["joint_names"]]
    if None in P or abs(P[0].x - P[-1].x) > 1.5 * abs(P[0].y - P[-1].y):
        return None
    arrow = bend_arrow(part)
    tip = view3d_utils.location_3d_to_region_2d(region, rv3d, arrow[0][1]) if arrow else None
    return -1 if tip is not None and tip.x > P[1].x else 1


def _draw_pixels():
    if not ADJ.get("active"):
        return
    from . import entry
    if not entry.disp("labels"):          # BFA #7382: Display popover
        return
    import blf
    region, rv3d = bpy.context.region, bpy.context.region_data
    if rv3d is None:
        return
    font = 0
    ui = ui_scale()
    blf.size(font, int(round(14 * ui)))
    flat = ADJ["flat"]
    hot = ADJ.get("hot")
    hot_part = flat[hot][0] if hot is not None and hot < len(flat) else None
    asked, side = _asked(), _side_labels(region, rv3d)          # BFA #7394
    for i, (pi, n) in enumerate(flat):
        part = ADJ["parts"][pi]
        # BFA #7288: up to 8 handles every name is drawn; with more, only the names of the hovered handle's part and of the handles the artist moved (26 names overlapped)
        if ADJ.get("flat_model") is not None:          # BFA #7394 - flat: the names of the active limb (and of an asked joint of another)
            if pi != ADJ["sel"] and pi != hot_part and (pi, n) not in asked:
                continue
            if len(part["joint_names"]) + len(part["sock_names"]) > 8 and not (pi == hot_part or n in part["moved"]):          # a spine: its names on hover, as before
                continue
        elif len(flat) > 8 and not (pi == hot_part or n in part["moved"]):
            continue
        p = view3d_utils.location_3d_to_region_2d(region, rv3d, part["pos"][n])
        if p is None:
            continue
        txt = friendly(n) + (" *" if n in part["moved"] else "") + (" ?" if (pi, n) in asked else "")
        dy = (22 if i % 2 == 0 else -26) * ui          # the names of neighbouring handles alternate above and below so they do not run into each other
        if side is not None:          # BFA #7394
            p.x += 14 * ui + (HANDLE_PX + 7) * ui if side > 0 else 14 * ui - (HANDLE_PX + 7) * ui - blf.dimensions(font, txt)[0]
            dy = -5 * ui
        blf.color(font, 0.0, 0.0, 0.0, 0.8)
        blf.position(font, p.x - 14 * ui + 1, p.y + dy - 1, 0)
        blf.draw(font, txt)
        c = COL_MOVED if n in part["moved"] else COL_TEXT
        blf.color(font, c[0], c[1], c[2], 1.0)
        blf.position(font, p.x - 14 * ui, p.y + dy, 0)
        blf.draw(font, txt)
    for pi_, part in enumerate(ADJ["parts"]):
        if ADJ.get("flat_model") is not None:
            if pi_ != ADJ["sel"]:
                continue
        elif len(flat) > 8 and not (pi_ == hot_part or any(n in part["moved"] for n in part["joint_names"])):
            continue          # the same rule as the handle names: with many handles the "bends here" words come for the hovered part and for parts with a moved handle only
        arrows = bend_arrow(part)
        if arrows:
            p = view3d_utils.location_3d_to_region_2d(region, rv3d, arrows[0][1])
            if p is not None:
                blf.color(font, COL_BEND[0], COL_BEND[1], COL_BEND[2], 1.0)
                blf.position(font, p.x + 6, p.y + 6, 0)
                blf.draw(font, "bends here")


# --------------------------------------------------------------------------------------------- the offer after a confident drop
def show_offer(rig_name, coll_name, label):
    OFFER.clear()
    OFFER.update(rig=rig_name, coll=coll_name, label=label, until=time.perf_counter() + OFFER_SECONDS, armed=time.perf_counter() + 0.6, sig=None)
    if not bpy.app.timers.is_registered(_offer_tick):
        bpy.app.timers.register(_offer_tick, first_interval=0.25)
    _redraw()
    print("BFA_RIG offer shown: %s built - Adjust (for %.0f s)" % (label, OFFER_SECONDS))


def clear_offer():
    if OFFER:
        OFFER.clear()
        _redraw()


def offer_active():
    return bool(OFFER) and time.perf_counter() < OFFER.get("until", 0.0)


def _signature(context):
    ob = context.view_layer.objects.active
    return (ob.name if ob else None, context.mode, tuple(sorted(o.name for o in context.view_layer.objects if o.select_get())))


def _offer_tick():
    if not OFFER:
        return None
    ctx = bpy.context
    now = time.perf_counter()
    if now > OFFER["until"]:
        OFFER.clear()
        _redraw()
        print("BFA_RIG offer expired")
        return None
    try:
        sig = _signature(ctx)
    except Exception:
        sig = None
    if now >= OFFER["armed"]:
        if OFFER["sig"] is None:
            OFFER["sig"] = sig
        elif sig != OFFER["sig"]:
            OFFER.clear()
            _redraw()
            print("BFA_RIG offer dropped: the next action")
            return None
    return 0.25


# --------------------------------------------------------------------------------------------- Build / Apply
def taken_objects():
    return [bpy.data.objects[n] for n, t in ADJ.get("objs", {}).items() if t and n in bpy.data.objects and bpy.data.objects[n].type == 'MESH']


def apply_session(context):
    """Build (a new part) or Apply (rebuild the parts whose anchors changed). -> a short report string. The caller ends the session."""
    wm = context.window_manager
    if ADJ["kind"] == "drop" and ADJ.get("flat_model") is not None and len(ADJ["parts"]) > 1:          # BFA #7394 - several flat limbs, one Build
        return apply_limbs(context)
    if ADJ["kind"] == "drop":
        part = ADJ["parts"][0]
        sync_part(part)
        st = part["state"]
        defn = part["defn"]
        # an undo or a reload while adjusting invalidates the object references held in the state: read them again by name
        st["tube"]["obj"] = bpy.data.objects.get(ADJ["obj_name"]) if ADJ.get("obj_name") else None
        st["tube"]["objs"] = [bpy.data.objects[n] for n in (st.get("targets") or []) if n in bpy.data.objects]
        objs = taken_objects() if wm.bfa_rig_adj_parent else []
        skin_info = ADJ.get("skin_info") or {}
        skin = bool(wm.bfa_rig_adj_skin and skin_info.get("offered", False))
        opts = dict(skin=skin, skin_foreign_ok=bool(skin and skin_info.get("warning")), parent_objects=objs, moved=sorted(part["moved"]), flip_bend=bool(part.get("flip_bend")))
        flat_m = ADJ.get("flat_model")          # BFA #7394
        if flat_m is not None:
            from . import flat_ui
            if flat_ui.blocked():
                raise RuntimeError(flat_ui.blocked())
            st["tube"]["obj"], st["tube"]["objs"] = None, []
            opts.update(skin=False, parent_objects=[], flat=dict(model=flat_m, replace=ADJ.get("replace_parents", True)) if wm.bfa_rig_adj_parent else None)
        rep = drop.build_from_state(context, st, defn, opts=opts)
        if flat_m is not None:
            rig_ = bpy.data.objects[rep["armature"]]
            coll_ = rig_.data.collections_all.get(rep["part_collection"])
            if coll_ is not None:
                coll_["bfa_rigging_flat_plane"] = [float(x) for x in flat_m["F"].n]
        text = "Built %s: %d bones%s%s" % (rep["part_collection"], len(rep["bones"]), ", skinned" if (rep.get("bind") or rep.get("bind_extra")) else ", bones only",
                                         (", %d objects parented in %d sub-trees" % (len(rep["parented"]["assigned"]), len(rep["parented"]["units"]))) if rep.get("parented") else "")
        if rep.get("flat_attach") is not None:          # BFA #7394 - "bones only" alone would hide that the pieces were attached
            fa = rep["flat_attach"]
            text = "Built %s: %d bones, %d pieces attached%s" % (rep["part_collection"], len(rep["bones"]), len(fa["pieces"]),
                                                                (", %d kept their parent and do not follow" % len(fa["kept"])) if fa["kept"] else "")
            # BFA #7394 - without a spine nothing ties the limbs to one another: said once, after the first limb
            kinds = [c.get("bfa_rig_kind") for c in rig_.data.collections_all if "bfa_rig_kind" in c]
            if len(kinds) == 1 and kinds[0] != "spine":
                text += ". Drop a Spine to tie the limbs to the body"
        ADJ["last_report"] = rep
        return text
    rig = bpy.data.objects[ADJ["rig"]]
    changed = [p for p in ADJ["parts"] if moved_anchors(p) or bool(p.get("flip_bend")) != bool(p.get("flip0"))]
    texts = []
    reps = []
    mode0 = context.mode
    for part in changed:
        coll = rig.data.collections_all[part["coll"]]
        coll["bfa_rigging_flip"] = int(bool(part.get("flip_bend")))          # Flip bend: read by refit.rebuild
        part["flip0"] = bool(part.get("flip_bend"))
        bones = json.loads(coll["bfa_rigging_bones"])
        kids = attach.release_children(rig, bones)
        worlds = {o.name: o.matrix_world.copy() for o, _b in kids}
        rep = build_part.rebuild_part(rig, coll, part["pos"])
        attach.reseat_children(rig, kids, worlds)
        if wm.bfa_rig_adj_parent and taken_objects():
            # only objects that hang from nothing yet are parented here. Pieces already bone-parented to the rig were reseated above on their own bones;
            # re-planning them by nearest bone moved other parts' pieces to this part and overrode bones the artist chose.
            attach.parent_objects(rig, rep["deform_bones"], [o for o in taken_objects() if o.parent is None])
        if wm.bfa_rig_adj_skin and part.get("mesh") and part["mesh"] in bpy.data.objects:
            rep["reskin"] = reskin(rig, coll, bpy.data.objects[part["mesh"]], rep["deform_bones"], part)
        W2L = rig.matrix_world.inverted()
        coll["bfa_rigging_anchors"] = json.dumps({k: list(W2L @ v) for k, v in part["pos"].items()})
        coll["bfa_rigging_moved"] = json.dumps(sorted(part["moved"]))
        for k in part["pos0"]:
            part["pos0"][k] = part["pos"][k].copy()
        reps.append(rep)
        texts.append("%s: %d bones moved" % (part["label"], len(rep.get("really_moved", rep["moved"]))))
    ADJ["last_reports"] = reps
    if mode0 == 'EDIT_ARMATURE':
        context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
    return "Applied: " + ("; ".join(texts) if texts else "nothing changed")


def apply_limbs(context):
    """BFA #7394 - builds every flat limb of the session in one operator (one undo step for the lot). The spine goes first, so the limbs find its sockets; limbs of one
    character go into one armature. When one limb fails, the ones built before it are taken out again: all or nothing."""
    from . import flat_ui
    why = flat_ui.blocked()
    if why:
        raise RuntimeError(why)
    attach_pieces = context.window_manager.bfa_rig_adj_parent
    order = sorted(ADJ["parts"], key=lambda p: not p["model"].get("spine"))          # stable: the others in drop order
    built, reps, made = [], [], []          # made: [(pieces of a character, its armature)]
    try:
        for n, part in enumerate(order):
            sync_part(part)
            st, defn, m = part["state"], part["defn"], part["model"]
            st["tube"]["obj"], st["tube"]["objs"] = None, []
            comp = set(m["comp"])
            if n:
                forced = next((rig for pieces, rig in made if pieces & comp), None)
                flat_ui.replug(context, st, m, defn["plug"], forced)
            opts = dict(skin=False, parent_objects=[], moved=sorted(part["moved"]), flip_bend=bool(part.get("flip_bend")),
                        flat=dict(model=m, replace=ADJ.get("replace_parents", True)) if attach_pieces else None)
            rep = drop.build_from_state(context, st, defn, opts=opts)
            built.append(dict(drop.LAST_BUILT))
            reps.append(rep)
            made.append((comp, rep["armature"]))
            coll_ = bpy.data.objects[rep["armature"]].data.collections_all.get(rep["part_collection"])
            if coll_ is not None:
                coll_["bfa_rigging_flat_plane"] = [float(x) for x in m["F"].n]
    except Exception:
        for rec in reversed(built):
            drop.LAST_BUILT.clear()
            drop.LAST_BUILT.update(rec)
            drop.remove_last_built()
        drop.BUILT_EARLIER[:] = []
        raise
    drop.BUILT_EARLIER[:] = built[:-1]          # Remove Last Armature Asset takes them out one by one, last first
    ADJ["last_report"] = reps[-1]
    ADJ["last_reports"] = reps
    rigs = sorted({r["armature"] for r in reps})
    fa = [r["flat_attach"] for r in reps if r.get("flat_attach") is not None]
    text = "Built %s on %s" % (", ".join(r["part_collection"] for r in reps), ", ".join(rigs))
    if fa:
        kept = sum(len(f["kept"]) for f in fa)
        text += ": %d pieces attached%s" % (sum(len(f["pieces"]) for f in fa), (", %d kept their parent and do not follow" % kept) if kept else "")
    return text


def reskin(rig, coll, mesh, deform_bones, part):
    """automatic weights again for the deform bones of a rebuilt part, on the mesh it was skinned to: the new weights are blended in around the part over the old ones (the
    same code a part added to a rig uses: old weights scaled down by what the new bones take), and every vertex is made to sum to 1 again. Weights beyond the part's reach
    are not touched."""
    r = float(coll.get("bfa_rigging_envelope_radius", 0.04))
    bind = build_part.bind_mesh(mesh, rig, deform_bones, False, 1.5 * r, None)
    fin = build_part.finalize_weights(mesh, rig, deform_bones, False, limb.preset_of(part["variant"]) == "spine", None, reach=1.6 * 1.5 * r)
    return dict(bind=bind.get("mode"), sum_min=fin.get("sum_min"), sum_max=fin.get("sum_max"))


def _parent_changed(s, c):
    """an RNA update callback must return None (the lambdas returned a tuple: "ValueError: the return value must be None" on every session start)"""
    if s.bfa_rig_adj_parent and s.bfa_rig_adj_skin:
        s.bfa_rig_adj_skin = False
    _redraw()


def _skin_changed(s, c):
    if s.bfa_rig_adj_skin and s.bfa_rig_adj_parent:
        s.bfa_rig_adj_parent = False
    _redraw()


def register():
    for c in (BFA_RIG_GT_anchor, BFA_RIG_GGT_adjust):
        bpy.utils.register_class(c)
    wm = bpy.types.WindowManager
    wm.bfa_rig_adj_parent = bpy.props.BoolProperty(name="Parent objects to bones", default=False, options={'SKIP_SAVE'},
                                                   description="Parent each object of the target to the nearest deform bone, keeping its place: the pieces follow the bones rigidly", update=_parent_changed)
    wm.bfa_rig_adj_skin = bpy.props.BoolProperty(name="Skin the mesh", default=False, options={'SKIP_SAVE'},
                                                 description="Automatic weights from the new bones, on the single target mesh. Existing weights are never touched, only the new bones' groups are added",
                                                 update=_skin_changed)
    wm.bfa_rig_adj_snap = bpy.props.BoolProperty(name="Snap to middle", default=True, options={'SKIP_SAVE'},
                                                 description="A handle snaps to the middle of the thickness of the object under it (Ctrl: move freely, Shift: move along the limb)")


def unregister():
    end_session(quiet=True)
    OFFER.clear()
    if bpy.app.timers.is_registered(_offer_tick):
        bpy.app.timers.unregister(_offer_tick)
    if bpy.app.timers.is_registered(_menus_tick):
        bpy.app.timers.unregister(_menus_tick)
    _menus_restore_all()
    for c in (BFA_RIG_GGT_adjust, BFA_RIG_GT_anchor):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    wm = bpy.types.WindowManager
    for p in ("bfa_rig_adj_parent", "bfa_rig_adj_skin", "bfa_rig_adj_snap"):
        if hasattr(wm, p):
            delattr(wm, p)
