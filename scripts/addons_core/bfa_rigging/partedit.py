# SPDX-License-Identifier: GPL-2.0-or-later
"""Asset Edit Mode (research prototype, #7324): an ordinary armature becomes a drag-and-drop armature asset, in the viewport, with no code and no nodes.

The artist sees the armature with a small dot at every bone end. A click on a dot makes it a JOINT of the part (named from a short list by kind, or free text); the joints in
order are the chain the drop places. One joint is the PLUG (where the part attaches), sockets sit on bone ends (rings, like the drop sockets), and a first guess (the longest deform
chain, named by kind and position) is offered when the mode opens. Save Armature Asset checks the contract, writes it on the armature, marks the armature as an asset with a tile picture
and the shelf shows it at once. Test leaves the mode and starts the drop of the part. Done keeps the draft on the armature; Cancel leaves it as it was.

The session (PE, a dict; empty = not editing) holds a working copy of the contract (contract.py). Nothing on the armature changes before Done / Save Armature Asset / Test, so Cancel
and Ctrl+Z (a small history of its own, as in the adjust mode) never touch the file's undo. The handles are a gizmo group (the view stays free: orbit, pan, zoom, numpad), drawn like
the adjust mode's. Same look: yellow handles, blue when changed, white when hot, names next to the handles.
"""
import copy
import json
import math
import os
import tempfile
import time
import bpy
from mathutils import Vector
from bpy_extras import view3d_utils

from . import prefs_aa          # BFA #7405
from . import contract as C
from . import adjust as A
from . import drop
from . import tile as T

PE = {}                       # the session
HANDLE_PX = 9
PICK_PX = 16
SNAP_PX = 22                  # a dragged handle snaps to the nearest bone end within this many pixels
DOT_PX = 4
OWN_SOCKET_MAX = 0.10         # a socket on a bone shorter than this share of the part's length is "own": the bone itself is the socket carrier
COL_PLUG = (1.0, 0.55, 0.1, 1.0)
COL_ACTIVE = (1.0, 1.0, 1.0, 1.0)
COL_SOCKET = (0.45, 0.85, 1.0, 1.0)
COL_DOT = (0.75, 0.8, 0.9, 0.8)
COL_RO = (0.7, 0.7, 0.75, 1.0)
LABEL_GAP_PX = 34            # joint labels closer than this (px) to one already drawn are left out unless selected or hot
LAST = {}                     # numbers of the last Save Armature Asset / save, read by the tests


def active():
    return bool(PE.get("active"))


def ui_scale():
    return A.ui_scale()


def _redraw():
    A._redraw()


# --------------------------------------------------------------------------------------------- the session
def rig_of():
    return bpy.data.objects.get(PE.get("rig", ""))


def view():
    return C.variant_of(PE["c"])


def bone_names():
    """the bones the session works on: every bone of the armature, or the bones of one part of a built rig (Edit Armature Asset on a dropped copy)"""
    rig = rig_of()
    sub = PE.get("subset")
    if rig is None:
        return []
    return [b.name for b in rig.data.bones if sub is None or b.name in sub]


def world_pos(bone, end):
    rig = rig_of()
    b = rig.data.bones.get(bone)
    if b is None:
        return None
    return rig.matrix_world @ Vector(b.head_local if end == "head" else b.tail_local)


def joint_pos(j):
    if PE.get("readonly"):
        return PE["ro_pos"].get(j["id"])
    return world_pos(j.get("bone", ""), j.get("end", "head"))


def socket_pos(s):
    if PE.get("readonly"):
        return PE["ro_pos"].get("sock:" + s["id"])
    bone = s.get("bone") or next((j["bone"] for j in view()["joints"] if j["id"] == s.get("joint")), "")
    end = s.get("end") or next((j.get("end", "head") for j in view()["joints"] if j["id"] == s.get("joint")), "head")
    return world_pos(bone, end)


def candidates():
    """every bone end that is not a joint or socket yet: (bone name, end, world position). Two ends at the same place (a connected chain) are one candidate."""
    if PE.get("readonly"):
        return []
    rig = rig_of()
    used = [joint_pos(j) for j in view()["joints"]] + [socket_pos(s) for s in view().get("sockets", [])]
    used = [p for p in used if p is not None]
    out = []
    rigd = rig.data
    for n in sorted(bone_names(), key=lambda b: not rigd.bones[b].use_deform):          # where several bones end at the same place the deform bone is the one the joint binds to
        for end in ("head", "tail"):
            p = world_pos(n, end)
            if any((p - u).length < 1e-5 for u in used) or any((p - o[2]).length < 1e-5 for o in out):
                continue
            out.append((n, end, p))
    return out


def snapshot():
    return copy.deepcopy(PE["c"])


def push_history():
    PE.setdefault("undo", []).append((snapshot(), PE.get("sel")))
    PE["redo"] = []
    PE["dirty"] = True


def history_undo():
    st = PE.get("undo", [])
    if not st:
        return "Asset Edit Mode: nothing to undo (no edit left)"
    PE.setdefault("redo", []).append((snapshot(), PE.get("sel")))
    PE["c"], PE["sel"] = st.pop()
    sync_props()
    _redraw()
    return "Asset Edit Mode: edit undone (%d left)" % len(st)


def history_redo():
    rd = PE.get("redo", [])
    if not rd:
        return "Asset Edit Mode: nothing to redo"
    PE.setdefault("undo", []).append((snapshot(), PE.get("sel")))
    PE["c"], PE["sel"] = rd.pop()
    sync_props()
    _redraw()
    return "Asset Edit Mode: edit redone"


def check_alive():
    if PE.get("active") and not PE.get("readonly") and rig_of() is None:
        print("BFA_RIG part edit ended: its armature is gone (undo or load)")
        end_session(quiet=True)


# --------------------------------------------------------------------------------------------- editing the working contract
def unique_id(base, taken):
    base = C.slug(base, "joint")
    if base.startswith("sock_"):
        base = "j_" + base
    i, cand = 1, base
    while cand in taken:
        i += 1
        cand = "%s_%d" % (base, i)
    return cand


def next_name(c):
    """the next free name from the kind's short list, else joint_N"""
    taken = {j["id"] for j in C.variant_of(c)["joints"]}
    lst = C.NAMES_BY_KIND.get(c["kind"], C.NAMES_BY_KIND["chain"])
    k = len(C.variant_of(c)["joints"])
    if k < len(lst) and lst[k] not in taken:
        return lst[k]                    # the name of this position in the chain (the fourth joint of an arm is the hand tip)
    for n in lst:
        if n not in taken:
            return n
    return unique_id("joint_%d" % (len(taken) + 1), taken)


def _chain_key(bone, end):
    """the place of a bone end along a hierarchy: twice the number of ancestors, plus one for a tail (a tail comes right before the head of its child)"""
    b = rig_of().data.bones.get(bone)
    depth = 0
    while b is not None and b.parent is not None:
        depth += 1
        b = b.parent
    return depth * 2 + (1 if end == "tail" else 0)


def insert_index(v, bone, end):
    """where a joint added by a click on a bone end goes: before the first joint that lies farther along the chain, else at the end"""
    try:
        k = _chain_key(bone, end)
        for i, j in enumerate(v["joints"]):
            if j.get("bone") and _chain_key(j["bone"], j.get("end", "head")) > k:
                return i
    except Exception:
        pass
    return len(v["joints"])


def add_joint(bone, end, name=None, at=None):
    c, v = PE["c"], view()
    push_history()
    taken = {j["id"] for j in v["joints"]} | {s["id"] for s in v.get("sockets", [])}
    jid = unique_id(name, taken) if name else unique_id(next_name(c), taken)
    j = dict(id=jid, label=C.label_from_id(jid) if not name else name, bone=bone, end=end)
    if at is None:
        at = insert_index(v, bone, end)          # in chain order, not at the end
    v["joints"].insert(at, j)
    if not c["plug"].get("joint") and c["kind"] != "spine":
        c["plug"]["joint"] = jid
    PE["sel"] = ("joint", at)
    sync_props()
    _redraw()
    return j


def remove_joint(i):
    c, v = PE["c"], view()
    if not (0 <= i < len(v["joints"])):
        return False
    push_history()
    j = v["joints"].pop(i)
    if c["plug"].get("joint") == j["id"]:
        c["plug"]["joint"] = ""
    for s in v.get("sockets", []):
        if s.get("joint") == j["id"]:
            s["joint"] = ""
    PE["sel"] = ("joint", min(i, len(v["joints"]) - 1)) if v["joints"] else None
    sync_props()
    _redraw()
    return True


def move_joint(i, delta):
    v = view()
    k = i + delta
    if not (0 <= i < len(v["joints"]) and 0 <= k < len(v["joints"])):
        return False
    push_history()
    v["joints"][i], v["joints"][k] = v["joints"][k], v["joints"][i]
    PE["sel"] = ("joint", k)
    _redraw()
    return True


def rebind_joint(i, bone, end):
    v = view()
    j = v["joints"][i]
    if j.get("bone") == bone and j.get("end") == end:
        return False
    j["bone"], j["end"] = bone, end
    PE["dirty"] = True
    return True


def rename_joint(i, text):
    """free text or a name from the list: the id is the slug, the label the text as typed"""
    c, v = PE["c"], view()
    j = v["joints"][i]
    text = str(text).strip()
    if not text or text == j["label"] or text == j["id"]:
        return False
    push_history()
    old = j["id"]
    others = {x["id"] for k, x in enumerate(v["joints"]) if k != i}
    new = unique_id(text, others)
    j["id"], j["label"] = new, text
    if c["plug"].get("joint") == old:
        c["plug"]["joint"] = new
    for s in v.get("sockets", []):
        if s.get("joint") == old:
            s["joint"] = new
    _redraw()
    return True


def set_plug(i):
    c, v = PE["c"], view()
    if not (0 <= i < len(v["joints"])):
        return False
    push_history()
    c["plug"]["joint"] = v["joints"][i]["id"]
    if not c["plug"].get("accepts"):
        c["plug"]["accepts"] = ["limb_root"]
    _redraw()
    return True


def add_socket(bone, end, kind="limb_root", side="", direction=None):
    c, v = PE["c"], view()
    push_history()
    rig = rig_of()
    L = sum((joint_pos(b) - joint_pos(a)).length for a, b in zip(v["joints"], v["joints"][1:]) if joint_pos(a) is not None and joint_pos(b) is not None) or 1.0
    bb = rig.data.bones.get(bone)
    own = bool(bb is not None and bb.length < OWN_SOCKET_MAX * L and end == "head")
    taken = {s["id"] for s in v.get("sockets", [])} | {j["id"] for j in v["joints"]}
    sid = unique_id("%s_%s" % (kind.split("_")[0], side.lower()) if side else kind.split("_")[0], taken)
    jn = next((j["id"] for j in v["joints"] if j.get("bone") == bone and j.get("end") == end), "")
    s = dict(id=sid, bone=bone, end=end, kind=kind, side=side, dir=list(direction) if direction else None, joint=jn, own=own)
    v.setdefault("sockets", []).append(s)          # the selection stays where it was: the panel below does not change under the mouse
    _redraw()
    return s


def remove_socket(k):
    v = view()
    if not (0 <= k < len(v.get("sockets", []))):
        return False
    push_history()
    v["sockets"].pop(k)
    PE["sel"] = None
    _redraw()
    return True


def selected():
    s = PE.get("sel")
    return s if s else None


def set_kind(kind):
    c = PE["c"]
    if c["kind"] == kind:
        return
    c["kind"] = kind
    v = view()
    use = "trunk" if kind == "spine" else ("limb" if kind in ("arm", "leg") else "chain")
    v["finder"] = dict(C.FINDER_DEFAULTS["leg" if kind == "leg" else use], **{k: v["finder"][k] for k in ("length", "proportions") if k in v["finder"]})
    if kind == "spine":
        c["sides"]["mode"] = "C"
    PE["dirty"] = True


def update_finder(c, rig=None):
    """the finder hints from the joints as they are: the part's length, and the proportions of its joints along it (a chain), or the elbow and hand fractions (a four-joint limb)"""
    v = C.variant_of(c)
    P = [joint_pos(j) for j in v["joints"]]
    if len(P) < 2 or any(p is None for p in P):
        return v["finder"]
    arc = [0.0]
    for a, b in zip(P, P[1:]):
        arc.append(arc[-1] + (b - a).length)
    f = v["finder"]
    f["length"] = round(arc[-1], 4)
    rig = rig or rig_of()
    if rig is not None and not PE.get("readonly") and all(j.get("bone") for j in v["joints"]):
        try:
            from . import refit
            rj = refit.joint_rest_positions(rig, v)
            v["rest"] = [[round(x, 6) for x in rj[j["id"]]] for j in v["joints"]]          # the part's own shape: the drop's default shape and the adjust mode's bend arrow use it
            h = refit.rest_hint(rig, v, rj)
            v["hint"] = [round(x, 6) for x in h] if h is not None else None
        except Exception:
            pass
    if f.get("use") == "chain":
        f["proportions"] = [round(x / max(arc[-1], 1e-9), 5) for x in arc]
    else:
        f.pop("proportions", None)
        if f.get("use") == "limb" and len(P) == 4 and arc[2] > 1e-9:
            f["hand_frac"] = round(1.0 - arc[2] / arc[3], 4)
            f["elbow_frac"] = round(arc[1] / arc[2], 4)
    return f


# --------------------------------------------------------------------------------------------- properties the panels edit
def _upd(attr):
    def f(self, context):
        if not PE.get("active") or PE.get("syncing"):
            return
        push_history()
        getattr(sys_set, attr)(self)
        _redraw()
    return f


class sys_set:
    @staticmethod
    def name(wm):
        PE["c"]["name"] = wm.bfa_rig_pe_name

    @staticmethod
    def label(wm):
        PE["c"]["label"] = wm.bfa_rig_pe_label
        view()["label"] = wm.bfa_rig_pe_label

    @staticmethod
    def kind(wm):
        set_kind(wm.bfa_rig_pe_kind)
        sync_props(skip="kind")

    @staticmethod
    def sides(wm):
        PE["c"]["sides"]["mode"] = wm.bfa_rig_pe_sides

    @staticmethod
    def accepts(wm):
        PE["c"]["plug"]["accepts"] = [wm.bfa_rig_pe_accepts] if wm.bfa_rig_pe_accepts != "NONE" else []

    @staticmethod
    def use(wm):
        view()["finder"] = dict(C.FINDER_DEFAULTS[wm.bfa_rig_pe_use], **{k: view()["finder"][k] for k in ("length", "proportions") if k in view()["finder"]})

    @staticmethod
    def joint_name(wm):
        s = PE.get("sel")
        if s and s[0] == "joint":
            rename_joint(s[1], wm.bfa_rig_pe_joint_name)


def sync_props(skip=None):
    """session -> the window manager properties the panels show (with the update callbacks muted)"""
    wm = bpy.context.window_manager
    if not PE.get("c"):
        return
    c = PE["c"]
    PE["syncing"] = True
    try:
        wm.bfa_rig_pe_name = c["name"]
        wm.bfa_rig_pe_label = c.get("label", c["name"])
        if skip != "kind":
            wm.bfa_rig_pe_kind = c["kind"]
        wm.bfa_rig_pe_sides = c["sides"]["mode"]
        wm.bfa_rig_pe_accepts = (c["plug"].get("accepts") or ["NONE"])[0]
        wm.bfa_rig_pe_use = view()["finder"].get("use", "chain")
        s = PE.get("sel")
        wm.bfa_rig_pe_joint_name = view()["joints"][s[1]]["label"] if s and s[0] == "joint" and s[1] < len(view()["joints"]) else ""
    finally:
        PE["syncing"] = False



# --------------------------------------------------------------------------------------------- opening and closing
def readonly_layout(c):
    """positions for a part that has no armature (a shipped part): the joints of the first variant laid out along its length, kind by kind; sockets named sock_* are placed at the sides"""
    v = C.variant_of(c, c.get("default"))
    ids = [j["id"] for j in v["joints"]]
    L = float((v.get("finder") or {}).get("length", 0.7))
    out = {}
    n = len(ids)
    if c["kind"] == "spine":
        for i, k in enumerate(ids):
            out[k] = Vector((0, 0, L * i / max(n - 1, 1)))
    else:
        for i, k in enumerate(ids):
            t = i / max(n - 1, 1)
            out[k] = Vector((L * t, 0.0, 0.16 * math.sin(math.pi * t) * L))
    for p in v.get("points", []):
        out[p] = Vector({"sock_shoulder_L": (0.3 * L, 0, L * 0.85), "sock_shoulder_R": (-0.3 * L, 0, L * 0.85), "sock_hip_L": (0.1 * L, 0, 0), "sock_hip_R": (-0.1 * L, 0, 0),
                         "sock_neck": (0, 0, L * 1.05)}.get(p, (0, 0, 0)))
    for s in v.get("sockets", []):
        out["sock:" + s["id"]] = out.get(s.get("joint")) or Vector((0, 0, 0))
    return v, out


def begin(context, rig, c=None, *, readonly=False, notice="", subset=None, coll=None, ro_pos=None, as_view=None):
    """Opens Asset Edit Mode on an armature object. The contract is the armature's own (an earlier Done or Save Armature Asset), else the first guess from its deform chain. `readonly`: a shipped
    part (no armature of its own to edit): the joints are shown, nothing can be changed, and Duplicate to edit makes an armature part from it."""
    from . import wizard
    wizard.end(context)
    end_session(context, quiet=True)
    A.end_session(context, quiet=True)
    from . import tool          # BFA #7405: the asset details are edited in Armature Edit Mode with Make Armature Asset, no mode of their own
    tool.ensure(context, rig, tool.MAKE_ID)
    if rig is not None:
        rig.update_from_editmode()
    guessed = False
    if c is None:
        c = C.read(rig) if rig is not None else None
        if c is None:
            c = C.guess_from_armature(rig)
            guessed = True
        elif c["builder"]["kind"] != "armature":
            readonly = True
            notice = notice or "This asset is built from recipes: it opens read-only."
    c = copy.deepcopy(c)
    wm = context.window_manager
    PE.clear()
    PE.update(active=True, rig=rig.name if rig is not None else "", c=c, readonly=bool(readonly), notice=notice, subset=set(subset) if subset else None, coll=coll, sel=None, undo=[], redo=[],
              hot=None, dirty=False, guessed=guessed, started=time.perf_counter(), area_height=0, syncing=False)
    if readonly:
        v, pos = readonly_layout(c)
        focus = Vector((0.0, 0.0, 0.0))
        try:
            rv = next(a for w in wm.windows for a in w.screen.areas if a.type == 'VIEW_3D').spaces.active.region_3d
            focus = Vector(rv.view_location)
        except Exception:
            pass
        mid = sum(pos.values(), Vector()) / max(len(pos), 1)
        pos = {k: p - mid + focus for k, p in pos.items()}          # the shipped part is shown where the view is looking
        PE["ro_pos"] = pos if ro_pos is None else ro_pos
        PE["view_variant"] = v["id"]
    if C.variant_of(c)["joints"]:
        PE["sel"] = ("joint", 0)
    sync_props()
    PE["draw_view"] = bpy.types.SpaceView3D.draw_handler_add(_draw_view, (), 'WINDOW', 'POST_VIEW')
    PE["draw_px"] = bpy.types.SpaceView3D.draw_handler_add(_draw_pixels, (), 'WINDOW', 'POST_PIXEL')
    try:
        wm.gizmo_group_type_ensure("BFA_RIG_GGT_part")
    except Exception as ex:
        print("BFA_RIG: part gizmo group not ensured:", ex)
    _redraw()
    print("BFA_RIG part edit started: %s, %d joints%s%s" % (c["name"], len(C.variant_of(c)["joints"]), ", first guess" if guessed else "", ", read-only" if readonly else ""))
    return PE


def end_session(context=None, quiet=False, restore=False):          # restore: BFA #7405, no mode to go back to any more
    if not PE:
        return
    for k in ("draw_view", "draw_px"):
        h = PE.get(k)
        if h is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
            except Exception:
                pass
    try:
        bpy.context.window_manager.gizmo_group_type_unlink_delayed("BFA_RIG_GGT_part")
    except Exception:
        pass
    PE.clear()
    _redraw()
    if not quiet:
        print("BFA_RIG part edit ended")


def write_draft():
    """the working contract onto the armature (custom property); the finder hints are made from the joints first"""
    rig = rig_of()
    c = PE["c"]
    update_finder(c, rig)
    if PE.get("coll"):
        rig.data.collections_all[PE["coll"]]["bfa_rigging_contract"] = json.dumps(c, separators=(",", ":"))
    elif PE.get("subset"):          # BFA #7405: an asset of some of the bones: a record of which and how (states.py). Not the contract of the whole armature
        from . import states
        states.note_draft(rig, PE["subset"], copy.deepcopy(c))
    else:
        C.write(rig, c)
    return c


def source_description(rig, c):
    """the rig description the armature carries (the #7179 tags of its bones), stored with the part so a drop writes it again; kept when none"""
    from . import refit
    D = refit.describe_source(rig)
    c["builder"].setdefault("payload", {})["description"] = D
    return D


def outside_info():
    """-> (plain sentences, refs): what in the armature points outside the part (a part cut from a rig); empty for a clean armature"""
    rig = rig_of()
    if rig is None or PE.get("readonly"):
        return [], None
    from . import refit
    refs = refit.outside_refs(rig, set(bone_names()))
    return refit.outside_sentences(refs), refs


def validate():
    rig = rig_of()
    err, warn = C.validate(PE["c"], rig.data if rig is not None and not PE.get("readonly") else None)
    sentences, refs = outside_info()
    if sentences:
        policy = ((PE["c"].get("builder") or {}).get("payload") or {}).get("outside", "warn")
        warn = list(warn) + sentences + ["Outside references stay empty and disabled in the built rig (they are never looked up by name in the target rig)." if policy != "remove" else "Outside references are removed from the built rig."]
    return err, warn


def limb_warning():
    """The sentence about bones that are neither on the asset's chain nor its controls (contract.outside_limb), "" when there are none. Read while drawing, so it is kept for
    the joints it was made for. A cut-out copy of a built rig and an asset of selected bones are left alone: only their own bones are saved."""
    rig = rig_of() if PE.get("active") else None
    if rig is None or PE.get("coll") or PE.get("subset"):          # BFA #7405: an asset of selected bones: only those are saved
        return ""
    js = view()["joints"]
    key = (rig.name, len(rig.data.bones), tuple((j.get("bone"), j.get("end")) for j in js))
    if PE.get("limb_key") != key:
        PE["limb_key"], PE["limb_text"] = key, C.outside_limb_sentence(len(C.outside_limb(rig, js)))
    return PE["limb_text"]


def mark_as_part(context):
    """Checks the contract, writes it, marks the armature as an asset (tag bfa_rig_part) with a tile picture; the shelf shows it at once. -> (ok, [messages])"""
    rig = rig_of()
    if PE.get("readonly"):
        return False, ["This asset is read-only. Use Duplicate to edit first."]
    c = PE["c"]
    update_finder(c, rig)
    err, warn = validate()
    extra = limb_warning()          # one limb per asset: said at save, never a reason to refuse
    if extra:
        warn = warn + [extra]
    if err:
        return False, err + warn
    source_description(rig, c)
    if c["name"] != rig.name and not (PE.get("coll") or PE.get("subset")):          # BFA #7405: an asset of some of the bones names its copy, never the armature it comes from
        rig.name = c["name"]
        c["name"] = rig.name
        PE["rig"] = rig.name
    c["id"] = C.unique_part_id(C.slug(c["name"]), c["name"])          # a part called "Arm" must not take the shipped Arm's variant id (the finder and joint list are keyed by it)
    v = C.variant_of(c)
    v["id"] = c["id"]
    v["label"] = c.get("label") or c["name"]
    c["tile"] = c["id"] + ".png"
    from . import states          # BFA #7405: the armature keeps a record of which bones are which asset
    if PE.get("coll") or PE.get("subset"):          # BFA #7405: also "Start New Asset from Selected Bones"
        source, bones = rig.name, json.loads(rig.data.collections_all[PE["coll"]]["bfa_rigging_bones"]) if PE.get("coll") else sorted(PE["subset"])
        coll, subset = PE.get("coll"), PE.get("subset")
        kept = copy.deepcopy(c)          # with the names of the armature it comes from
        old, was = _step_aside(rig, bones)
        ok, msgs = _mark_dropped_copy(context, rig, c)
        if old is not None:
            if ok:
                _discard(old)
            else:
                old.name = was
        if ok:
            kept["name"] = LAST["name"]
            states.note_saved(bpy.data.objects[source], bones, kept, LAST["name"])
            # BFA #7405: the details stay open on the source, as for a whole armature: the caller reads them, and Test Drop is there
            begin(context, bpy.data.objects[source], kept, subset=subset, coll=coll)
        return ok, msgs
    C.write(rig, c)
    pts = [joint_pos(j) for j in v["joints"]]
    sps = [socket_pos(s) for s in v.get("sockets", [])]
    p2, s2 = T.project([tuple(p) for p in pts], [tuple(p) for p in sps if p is not None])
    plug_i = next((i for i, j in enumerate(v["joints"]) if j["id"] == c["plug"].get("joint")), 0)
    png = os.path.join(tempfile.gettempdir(), "bfa_rig_tile_%s.png" % c["id"])
    T.write_png(png, p2, plug_i, s2)
    from . import picture          # BFA #7405: a picture captured or loaded beside the name takes the place of the diagram
    shot = picture.PICKED["path"] if picture.PICKED["path"] and os.path.isfile(picture.PICKED["path"]) else ""
    if rig.asset_data is None:
        rig.asset_mark()
    if not any(t.name == "bfa_rig_part" for t in rig.asset_data.tags):
        rig.asset_data.tags.new("bfa_rig_part")
    rig.asset_data.description = c.get("description") or "Armature asset made in Asset Edit Mode: %d joints, %s." % (len(v["joints"]), c["kind"])
    with bpy.context.temp_override(id=rig):
        bpy.ops.ed.lib_id_load_custom_preview(filepath=shot or png)
    try:
        os.remove(png)          # the picture is in the asset's preview now: no file is left in the temp folder
    except OSError:
        pass
    drop._defs.clear()
    C.activate(c, rig.name)
    picture.clear()
    states.note_saved(rig, None, C.read(rig), rig.name)          # BFA #7405
    LAST.update(tile=shot or png, picture=bool(shot), name=rig.name, joints=[j["id"] for j in v["joints"]], warnings=warn)
    PE["dirty"] = False
    return True, warn


def _step_aside(rig, bones):
    """BFA #7405: saving an asset of the same bones again replaces the copy made last time, so the shelf keeps one asset of that name and not .001, .002. The old copy gives up
    its name first and is removed once the new one is saved. -> (the old copy, its name) or (None, "")"""
    from . import states
    rec = states.record_of(rig, bones)
    old = states.saved_copy(rec) if rec else None
    if old is None or old == rig or old.asset_data is None or old.mode != 'OBJECT':
        return None, ""
    was = old.name
    old.name = was + " (replaced)"
    return old, was


def _discard(old):
    data = old.data
    bpy.data.objects.remove(old)
    if data.users == 0:
        bpy.data.armatures.remove(data)


def _mark_dropped_copy(context, rig, c):
    """a part cut out of a built rig (Edit Armature Asset on a dropped copy): its bones are copied into a new armature object, which becomes the asset"""
    from . import refit, tool
    cname = PE.get("coll")
    coll = rig.data.collections_all[cname] if cname else None
    bones = json.loads(coll["bfa_rigging_bones"]) if coll else sorted(PE["subset"])
    side = coll.get("bfa_rig_side", "") if coll else ""
    edited = context.edit_object
    if edited is not None:          # BFA #7405: the copy is made in Object Mode, Edit Mode on the same armature again afterwards
        edited.update_from_editmode()
        bpy.ops.object.mode_set(mode='OBJECT')
    name = c["name"] if c["name"] != rig.name else rig.name + " Asset"
    new, stats = refit.extract_armature(rig, bones, name)
    new.name = name
    c["name"] = new.name
    c["builder"].setdefault("payload", {})["description"] = refit.describe_source(new)
    if side in ("L", "R"):
        c["sides"]["author"] = side          # the cut-out bones are named for the side the part was dropped on: that is the side it was made on now
    context.view_layer.objects.active = new
    end_session(context, quiet=True)
    begin(context, new, c)
    ok, msgs = mark_as_part(context)
    end_session(context, quiet=True)
    if edited is not None:
        tool.ensure(context, edited)
    begin(context, new, c) if not ok else None
    LAST["extracted"] = stats
    return ok, msgs


def done(context):
    if not PE.get("readonly"):
        write_draft()
    end_session(context, restore=True)
    return "Asset Edit Mode: done"


def cancel(context):
    temp = PE.get("temp_object")          # a copy that Asset Edit Mode itself made (Duplicate to edit, Edit Armature Asset on a library part) goes away again on Cancel
    end_session(context, restore=True)
    ob = bpy.data.objects.get(temp) if temp else None
    if ob is not None and ob.type == 'ARMATURE':
        arm = ob.data
        bpy.data.objects.remove(ob)
        if arm is not None and arm.users == 0:
            bpy.data.armatures.remove(arm)
    return "Asset Edit Mode: cancelled, nothing changed"


# --------------------------------------------------------------------------------------------- the handles (a gizmo group)
def _items():
    """what has a handle: the joints, then the sockets; [(kind, index, position)]"""
    out = []
    v = view()
    for i, j in enumerate(v["joints"]):
        p = joint_pos(j)
        if p is not None:
            out.append(("joint", i, p))
    for k, s in enumerate(v.get("sockets", [])):
        p = socket_pos(s)
        if p is not None:
            out.append(("socket", k, p))
    return out


def nearest_end(region, rv3d, mouse, px):
    best = None
    for n, e, p in candidates() + [(j.get("bone"), j.get("end"), joint_pos(j)) for j in view()["joints"] if joint_pos(j) is not None]:
        q = view3d_utils.location_3d_to_region_2d(region, rv3d, p)
        if q is None:
            continue
        d = (q - Vector(mouse)).length
        if d <= px * ui_scale() and (best is None or d < best[0]):
            best = (d, n, e)
    return best


class BFA_RIG_GT_part_handle(bpy.types.Gizmo):
    """One handle: a joint or a socket. A click selects it; a drag moves it onto another bone end (it snaps to the nearest end and takes it when released)."""
    bl_idname = "BFA_RIG_GT_part_handle"

    def _item(self):
        it = _items()
        return it[self.idx] if self.idx < len(it) else None

    def test_select(self, context, location):
        from . import overlay
        if not PE.get("active") or overlay.button_under(context.region, location) is not None:          # BFA #7405: a button of the guide over a joint is the button's
            return -1
        it = self._item()
        if it is None:
            return -1
        p = view3d_utils.location_3d_to_region_2d(context.region, context.region_data, it[2])
        return 0 if p is not None and (p - Vector(location)).length <= PICK_PX * ui_scale() else -1

    def draw(self, context):
        it = self._item() if PE.get("active") else None
        if it is None:
            return
        if self.is_highlight or self.is_modal:
            PE["hot"] = (it[0], it[1])
        elif PE.get("hot") == (it[0], it[1]):
            PE["hot"] = None

    def invoke(self, context, event):
        it = self._item()
        if it is None:
            return {'CANCELLED'}
        PE["sel"] = (it[0], it[1])
        PE.setdefault("invokes", []).append(dict(kind=it[0], index=it[1]))
        sync_props()
        PE["drag"] = dict(kind=it[0], index=it[1], moved=False, snap=None)
        if PE.get("readonly"):
            PE.pop("drag", None)
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}

    def modal(self, context, event, tweak):
        d = PE.get("drag")
        if not PE.get("active") or d is None:
            return {'CANCELLED'}
        hit = nearest_end(context.region, context.region_data, (event.mouse_region_x, event.mouse_region_y), SNAP_PX)
        d["snap"] = hit[1:] if hit else None
        d["moved"] = d["moved"] or event.mouse_region_x != getattr(self, "_x0", event.mouse_region_x)
        if not hasattr(self, "_x0"):
            self._x0 = event.mouse_region_x
        context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def exit(self, context, cancel):
        d = PE.pop("drag", None)
        if d is not None and not cancel and d.get("snap") and not PE.get("readonly"):
            bone, end = d["snap"]
            v = view()
            if d["kind"] == "joint":
                j = v["joints"][d["index"]]
                if (j.get("bone"), j.get("end")) != (bone, end):
                    push_history()
                    rebind_joint(d["index"], bone, end)
            else:
                s = v["sockets"][d["index"]]
                if (s.get("bone"), s.get("end")) != (bone, end):
                    push_history()
                    s["bone"], s["end"] = bone, end
                    s["joint"] = next((j["id"] for j in v["joints"] if j.get("bone") == bone and j.get("end") == end), "")
        if hasattr(self, "_x0"):
            del self._x0
        if context.area:
            context.area.tag_redraw()


class BFA_RIG_GGT_part(bpy.types.GizmoGroup):
    bl_idname = "BFA_RIG_GGT_part"
    bl_label = "Rig kit asset handles"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = set()

    @classmethod
    def poll(cls, context):
        from . import tool
        return bool(PE.get("active")) and tool.make_on(context)

    def _rebuild(self):
        self.gizmos.clear()
        n = len(_items()) if PE.get("active") else 0
        for i in range(n):
            gz = self.gizmos.new(BFA_RIG_GT_part_handle.bl_idname)
            gz.idx = i
        self._sig = n

    def setup(self, context):
        self._rebuild()

    def draw_prepare(self, context):          # BFA #7405: refresh() is not called when a joint is added, the new handle had no gizmo until a click
        n = len(_items()) if PE.get("active") else 0
        if getattr(self, "_sig", None) != n:
            self._rebuild()


# --------------------------------------------------------------------------------------------- drawing
def _circle(c, right, up, r, n=20):
    return [c + (right * math.cos(2 * math.pi * i / n) + up * math.sin(2 * math.pi * i / n)) * r for i in range(n + 1)]


def _shown():
    from . import tool          # BFA #7405
    return PE.get("active") and tool.make_on(bpy.context)


def _draw_view():
    if not _shown():
        return
    region, rv3d = bpy.context.region, bpy.context.region_data
    if rv3d is None:
        return
    import gpu
    from gpu_extras.batch import batch_for_shader
    m = rv3d.view_matrix.inverted().to_3x3()
    right, up = m @ Vector((1, 0, 0)), m @ Vector((0, 1, 0))
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    sh_l = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    vp = gpu.state.viewport_get()
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')
    ro = PE.get("readonly")

    def disc(c, px, col):
        r = A.px_world(region, rv3d, c, px * ui_scale())
        b = batch_for_shader(shader, 'TRI_FAN', {"pos": [tuple(v) for v in [c] + _circle(c, right, up, r, 16)]})
        shader.bind()
        shader.uniform_float("color", col)
        b.draw(shader)

    def ring(c, px, col, w=2.0):
        r = A.px_world(region, rv3d, c, px * ui_scale())
        b = batch_for_shader(sh_l, 'LINE_STRIP', {"pos": [tuple(v) for v in _circle(c, right, up, r, 24)]})
        sh_l.bind()
        sh_l.uniform_bool("lineSmooth", (prefs_aa.smooth(),))
        sh_l.uniform_float("viewportSize", (vp[2], vp[3]))
        sh_l.uniform_float("lineWidth", w)
        sh_l.uniform_float("color", col)
        b.draw(sh_l)

    def line(pts, col, w=2.0):
        b = batch_for_shader(sh_l, 'LINE_STRIP', {"pos": [tuple(v) for v in pts]})
        sh_l.bind()
        sh_l.uniform_bool("lineSmooth", (prefs_aa.smooth(),))
        sh_l.uniform_float("viewportSize", (vp[2], vp[3]))
        sh_l.uniform_float("lineWidth", w)
        sh_l.uniform_float("color", col)
        b.draw(sh_l)
    from . import entry          # BFA #7382: the Display popover can hide the dots and the labels
    if not ro and entry.disp("dots"):
        for n, e, p in candidates():                        # the dots: every bone end that could become a joint
            disc(p, DOT_PX, COL_DOT)
    from . import overlay
    mine = (*overlay.make_colour(), 1.0)          # BFA #7405: the make tool's own colour
    v = view()
    pts = [joint_pos(j) for j in v["joints"]]
    live = [p for p in pts if p is not None]
    if len(live) > 1:
        line(live, COL_RO if ro else mine, 2.0)
    sel, hot = PE.get("sel"), PE.get("hot")
    plug = PE["c"]["plug"].get("joint")
    drag = PE.get("drag")
    for kind, i, p in _items():
        is_sel, is_hot = sel == (kind, i), hot == (kind, i)
        if kind == "joint":
            j = v["joints"][i]
            col = COL_RO if ro else (COL_PLUG if j["id"] == plug else mine)
            disc(p, HANDLE_PX * (1.25 if j["id"] == plug else 1.0), (col[0], col[1], col[2], 0.55))
            ring(p, HANDLE_PX * (1.5 if is_hot else 1.0), COL_ACTIVE if (is_hot or is_sel) else col, 3.0 if (is_hot or is_sel) else 2.0)
            if j["id"] == plug:
                ring(p, HANDLE_PX * 1.9, COL_PLUG, 2.0)
        else:
            ring(p, HANDLE_PX * 1.7, COL_ACTIVE if (is_hot or is_sel) else COL_SOCKET, 3.0)
            ring(p, HANDLE_PX * 1.0, COL_SOCKET, 2.0)
    if drag and drag.get("snap") and not ro:
        q = world_pos(*drag["snap"])
        if q is not None:
            ring(q, HANDLE_PX * 2.2, COL_ACTIVE, 3.0)
    gpu.state.blend_set('NONE')


def _draw_pixels():
    from . import overlay
    if _shown() and not overlay.in_gizmos(bpy.context):          # BFA #7405: else the guide's canvas draws them, under the guide
        _draw_labels()


def _draw_labels():
    from . import entry
    if not entry.disp("labels"):          # BFA #7382: Display popover
        return
    import blf
    region, rv3d = bpy.context.region, bpy.context.region_data
    if rv3d is None:
        return
    ui = ui_scale()
    font = 0
    blf.size(font, int(round(14 * ui)))
    v = view()
    plug = PE["c"]["plug"].get("joint")
    sel = PE.get("sel")
    drawn = []                                    # label positions already used: a label too close to one drawn (the thinning rule of the adjust mode) is left out
    order = sorted(_items(), key=lambda it: 0 if (sel == (it[0], it[1]) or PE.get("hot") == (it[0], it[1])) else 1)
    for kind, i, pos in order:
        p = view3d_utils.location_3d_to_region_2d(region, rv3d, pos)
        if p is None:
            continue
        important = sel == (kind, i) or PE.get("hot") == (kind, i)
        if not important and any((p - q).length < LABEL_GAP_PX * ui for q in drawn):
            continue
        drawn.append(p)
        if kind == "joint":
            j = v["joints"][i]
            txt = "%d %s%s" % (i + 1, j["label"], " (plug)" if j["id"] == plug else "")
            dy = (22 if i % 2 == 0 else -26) * ui
            col = COL_ACTIVE if sel == ("joint", i) else (COL_PLUG if j["id"] == plug else (1.0, 1.0, 1.0, 1.0))
        else:
            s = v["sockets"][i]
            txt = "socket: %s%s" % (dict((k, l) for k, l, _d in C.SOCKET_KINDS).get(s["kind"], s["kind"]), (" " + s["side"]) if s.get("side") else "")
            dy = (-50 if i % 2 == 0 else 34) * ui
            col = COL_ACTIVE if sel == ("socket", i) else COL_SOCKET
        blf.color(font, 0.0, 0.0, 0.0, 0.8)
        blf.position(font, p.x - 14 * ui + 1, p.y + dy - 1, 0)
        blf.draw(font, txt)
        blf.color(font, col[0], col[1], col[2], 1.0)
        blf.position(font, p.x - 14 * ui, p.y + dy, 0)
        blf.draw(font, txt)
    lines = ([PE["notice"]] if PE.get("readonly") and PE.get("notice") else []) + list(PE.get("messages", []))
    extra = "" if PE.get("readonly") else limb_warning()          # in sight before Save is pressed
    if extra and extra not in lines:
        lines.insert(0, extra)
    blf.size(font, int(round(15 * ui)))
    # the header, the tool settings bar, the tool shelf and the sidebar lie OVER the viewport: the lines start below and between them and wrap (they ran under them)
    left, right, top = 0, region.width, region.height
    for r in bpy.context.area.regions:
        if r.height <= 1 or r.width <= 1:
            continue
        if r.type in ('HEADER', 'TOOL_HEADER') and r.y + r.height / 2 > region.y + region.height / 2:
            top = min(top, r.y - region.y)
        elif r.type in ('TOOLS', 'UI'):
            if r.x + r.width / 2 < region.x + region.width / 2:
                left = max(left, r.x + r.width - region.x)
            else:
                right = min(right, r.x - region.x)
    width = max(right - left - 40 * ui, 200 * ui)
    rows = []
    for ln in lines:
        row = ""
        for word in ln.split(" "):
            longer = row + " " + word if row else word
            if row and blf.dimensions(font, longer)[0] > width:
                rows.append(row)
                row = word
            else:
                row = longer
        rows.append(row)
    blf.enable(font, blf.SHADOW)
    blf.shadow(font, 5, 0.0, 0.0, 0.0, 0.9)
    for k, text in enumerate(rows[:8]):
        blf.color(font, 1.0, 0.85, 0.3, 1.0)
        blf.position(font, left + 20 * ui, top - (24 + 20 * k) * ui, 0)
        blf.draw(font, text)
    blf.disable(font, blf.SHADOW)


def library_folder(context):
    """the user's parts library folder: the add-on preference, else the window manager property (a script run without the add-on enabled has no preferences entry)"""
    try:
        p = context.preferences.addons[__package__].preferences.library_folder
        if p:
            return bpy.path.abspath(p)
    except Exception:
        pass
    return bpy.path.abspath(getattr(context.window_manager, "bfa_rig_library_folder", ""))


def save_to_library(context, overwrite=False):
    """writes the armature part (the object and what it uses: its armature data, the custom shapes, the tile picture) to <folder>/<name>.blend with bpy.data.libraries.write. Never
    overwrites without `overwrite`. -> (ok, message)"""
    rig = bpy.data.objects.get(PE["rig"]) if PE.get("active") else context.object
    folder = library_folder(context)
    if not folder:
        return False, "No asset library folder is set. Choose one in the add-on preferences (or the Rig tab)."
    if rig is None or rig.type != 'ARMATURE' or not C.has(rig) or rig.asset_data is None:
        return False, "Save the armature as an armature asset first."
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, C.slug(rig.name, "part") + ".blend")
    if os.path.exists(path) and not overwrite:
        return False, "%s already exists. Nothing was written." % os.path.basename(path)
    ids = {rig}
    ids.update(p.custom_shape for p in rig.pose.bones if p.custom_shape is not None)
    bpy.data.libraries.write(path, ids, fake_user=True, compress=True)
    LAST.update(saved=path)
    register_library(context, folder)
    return True, path


def register_library(context, folder):
    libs = context.preferences.filepaths.asset_libraries
    name = "Rig Kit User Assets"
    for l in libs:
        if l.name == "Rig Kit User Parts":          # BFA #7382: renamed in place
            l.name = name
        if l.name == name:
            if os.path.normcase(os.path.abspath(l.path)) != os.path.normcase(os.path.abspath(folder)):
                l.path = folder
            return
    libs.new(name=name, directory=folder)


def _handlers():
    return []          # BFA #7405: nothing of the armature is changed for the session any more


def register():
    for lst, fn in _handlers():
        lst.append(fn)
    for c in (BFA_RIG_GT_part_handle, BFA_RIG_GGT_part):
        bpy.utils.register_class(c)
    wm = bpy.types.WindowManager
    P = bpy.props
    wm.bfa_rig_pe_name = P.StringProperty(name="Name", description="The asset's name in the shelf", default="", update=_upd("name"), options={'SKIP_SAVE'})
    wm.bfa_rig_pe_label = P.StringProperty(name="Label", description="The label the asset gets in a rig (Arm.L, Tail)", default="", update=_upd("label"), options={'SKIP_SAVE'})
    wm.bfa_rig_pe_kind = P.EnumProperty(name="Kind", items=C.KINDS, default="chain", update=_upd("kind"), options={'SKIP_SAVE'}, description="What the asset is: the names offered for its joints and the finder it uses follow the kind")
    wm.bfa_rig_pe_sides = P.EnumProperty(name="Sides", items=C.SIDE_MODES, default="LR", update=_upd("sides"), options={'SKIP_SAVE'}, description="Left and right (names flip with the side) or built once on the middle")
    wm.bfa_rig_pe_accepts = P.EnumProperty(name="Plugs into", items=[("NONE", "Nothing (root)", "The asset is the root of a character")] + [(k, l, d) for k, l, d in C.SOCKET_KINDS], default="limb_root",
                                           update=_upd("accepts"), options={'SKIP_SAVE'}, description="The kind of socket the asset's plug goes into")
    wm.bfa_rig_pe_use = P.EnumProperty(name="Finder", items=[("limb", "Limb", "Find a limb on a mesh by its thickness"), ("trunk", "Trunk", "Find a trunk on a mesh"),
                                                              ("chain", "Chain", "Place the joints along any chain at the proportions they were made with"), ("none", "None", "No search: sockets and the default shape only")],
                                       default="chain", update=_upd("use"), options={'SKIP_SAVE'}, description="Which search the drop uses to place the asset on a mesh")
    wm.bfa_rig_pe_joint_name = P.StringProperty(name="Joint name", description="Name of the selected joint: type any text, or pick one from the list", default="", update=_upd("joint_name"), options={'SKIP_SAVE'})
    wm.bfa_rig_pe_click = P.EnumProperty(name="A click on a bone end adds", items=[("JOINT", "Joint", "A click on a bone end makes it a joint"), ("SOCKET", "Socket", "A click on a bone end makes it a socket")],
                                         default="JOINT", options={'SKIP_SAVE'})
    wm.bfa_rig_pe_sock_kind = P.EnumProperty(name="Socket kind", items=C.SOCKET_KINDS, default="limb_root", options={'SKIP_SAVE'})
    wm.bfa_rig_pe_sock_side = P.EnumProperty(name="Socket side", items=[("NONE", "None", ""), ("L", "Left", ""), ("R", "Right", ""), ("C", "Centre", "")], default="NONE", options={'SKIP_SAVE'})
    wm.bfa_rig_library_folder = P.StringProperty(name="Asset library folder", subtype='DIR_PATH', default="", options={'SKIP_SAVE'},
                                                 description="A folder for your own armature assets: Save to Library writes one .blend per asset here (the add-on preferences hold the same setting)")


def register_saved_library():
    """at start-up: the folder of the add-on preference is an asset library, so the parts saved there are in the shelf of every file (no preferences entry: nothing to do)"""
    try:
        folder = bpy.context.preferences.addons[__package__].preferences.library_folder
        if folder:
            register_library(bpy.context, bpy.path.abspath(folder))
    except Exception:
        pass


def unregister():
    end_session(quiet=True)
    for lst, fn in _handlers():
        if fn in lst:
            lst.remove(fn)
    for c in (BFA_RIG_GGT_part, BFA_RIG_GT_part_handle):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    wm = bpy.types.WindowManager
    for p in ("bfa_rig_pe_name", "bfa_rig_pe_label", "bfa_rig_pe_kind", "bfa_rig_pe_sides", "bfa_rig_pe_accepts", "bfa_rig_pe_use", "bfa_rig_pe_joint_name", "bfa_rig_pe_click",
              "bfa_rig_pe_sock_kind", "bfa_rig_pe_sock_side", "bfa_rig_library_folder"):
        if hasattr(wm, p):
            delattr(wm, p)
