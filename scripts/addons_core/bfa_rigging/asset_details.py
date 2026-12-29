# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The asset details of Make Armature Asset: the session, the handles and the drawing, and saving.

The artist sees a small dot at every bone end. A click on a dot makes it a JOINT of the asset (named from a short list
by kind, or free text); the joints in order are the chain a drop places. One joint is the PLUG (where the asset
attaches), sockets sit on bone ends, and a first guess (the longest deform chain) is offered when the details open.

The session (PE, a dict; empty = not editing) holds a working copy of the contract (contract.py). Nothing on the
armature changes before Done or Save Armature Asset, so Cancel and Ctrl+Z (a small history of its own) never touch the
file's undo.

Saving is all or nothing. Save Armature Asset changes only the file in memory (states.py keeps the record of it);
Save to Library writes one .blend into the artist's library folder, through a temporary file beside it.
"""
import copy
import json
import math
import os
import re
import tempfile
import time
import bpy
from bpy.app.translations import pgettext_iface as iface_, pgettext_n as n_, pgettext_rpt as rpt_
from mathutils import Vector
from bpy_extras import view3d_utils

from . import prefs_aa
from . import contract as C
from . import session as A
from . import drop
from . import restore as R
from . import tile as T

PE = {}                       # the session
HANDLE_PX = 9
PICK_PX = 16
SNAP_PX = 22                  # a dragged handle snaps to the nearest bone end within this many pixels
DOT_PX = 4
# a socket on a bone shorter than this share of the part's length is "own": the bone itself carries the socket
OWN_SOCKET_MAX = 0.10
COL_PLUG = (1.0, 0.55, 0.1, 1.0)
COL_ACTIVE = (1.0, 1.0, 1.0, 1.0)
COL_SOCKET = (0.45, 0.85, 1.0, 1.0)
COL_DOT = (0.75, 0.8, 0.9, 0.8)
COL_RO = (0.7, 0.7, 0.75, 1.0)
# joint labels closer than this (px) to one already drawn are left out unless selected or hot
LABEL_GAP_PX = 34
TEXT = "bfa_rig_asset_text"          # on an asset: the description Save wrote, so that the artist's own words are known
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
    """the bones the session works on: every bone of the armature, or the bones of one part of a built rig (Edit
    Armature Asset on a dropped copy)"""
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
    """every bone end that is not a joint or socket yet: (bone name, end, world position). Two ends at the same place
    (a connected chain) are one candidate."""
    if PE.get("readonly"):
        return []
    rig = rig_of()
    used = [joint_pos(j) for j in view()["joints"]] + [socket_pos(s) for s in view().get("sockets", [])]
    used = [p for p in used if p is not None]
    out = []
    rigd = rig.data
    # where several bones end at the same place the deform bone is the one the joint binds to
    for n in sorted(bone_names(), key=lambda b: not rigd.bones[b].use_deform):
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
        return rpt_("Asset details: nothing to undo (no edit left)")
    PE.setdefault("redo", []).append((snapshot(), PE.get("sel")))
    PE["c"], PE["sel"] = st.pop()
    sync_props()
    _redraw()
    return rpt_("Asset details: edit undone (%d left)") % len(st)


def history_redo():
    rd = PE.get("redo", [])
    if not rd:
        return rpt_("Asset details: nothing to redo")
    PE.setdefault("undo", []).append((snapshot(), PE.get("sel")))
    PE["c"], PE["sel"] = rd.pop()
    sync_props()
    _redraw()
    return rpt_("Asset details: edit redone")


def check_alive():
    if PE.get("active") and not PE.get("readonly") and rig_of() is None:
        end_session(quiet=True)


# --------------------------------------------------------------------------------------------- editing the contract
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
        # the name of this position in the chain (the fourth joint of an arm is the hand tip)
        return lst[k]
    for n in lst:
        if n not in taken:
            return n
    return unique_id("joint_%d" % (len(taken) + 1), taken)


def _chain_key(bone, end):
    """the place of a bone end along a hierarchy: twice the number of ancestors, plus one for a tail (a tail comes
    right before the head of its child)"""
    b = rig_of().data.bones.get(bone)
    depth = 0
    while b is not None and b.parent is not None:
        depth += 1
        b = b.parent
    return depth * 2 + (1 if end == "tail" else 0)


def insert_index(v, bone, end):
    """where a joint added by a click on a bone end goes: before the first joint that lies farther along the chain,
    else at the end"""
    try:
        k = _chain_key(bone, end)
        for i, j in enumerate(v["joints"]):
            if j.get("bone") and _chain_key(j["bone"], j.get("end", "head")) > k:
                return i
    except (AttributeError, KeyError):          # a joint on a bone that is gone: the new one goes at the end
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
    v = view()
    push_history()
    rig = rig_of()
    L = sum((joint_pos(b) - joint_pos(a)).length for a,
            b in zip(v["joints"], v["joints"][1:]) if joint_pos(a) is not None and joint_pos(b) is not None) or 1.0
    bb = rig.data.bones.get(bone)
    own = bool(bb is not None and bb.length < OWN_SOCKET_MAX * L and end == "head")
    taken = {s["id"] for s in v.get("sockets", [])} | {j["id"] for j in v["joints"]}
    sid = unique_id("%s_%s" % (kind.split("_")[0], side.lower()) if side else kind.split("_")[0], taken)
    jn = next((j["id"] for j in v["joints"] if j.get("bone") == bone and j.get("end") == end), "")
    s = dict(id=sid, bone=bone, end=end, kind=kind, side=side, dir=list(
        direction) if direction else None, joint=jn, own=own)
    # the selection stays where it was: the panel below does not change under the mouse
    v.setdefault("sockets", []).append(s)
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
    v["finder"] = dict(C.FINDER_DEFAULTS["leg" if kind == "leg" else use], **
                       {k: v["finder"][k] for k in ("length", "proportions") if k in v["finder"]})
    if kind == "spine":
        c["sides"]["mode"] = "C"
    PE["dirty"] = True


def update_finder(c, rig=None):
    """the finder hints from the joints as they are: the part's length, and the proportions of its joints along it (a
    chain), or the elbow and hand fractions (a four-joint limb)"""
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
            # the part's own shape: the drop's default shape and the Build tool's bend arrow use it
            v["rest"] = [[round(x, 6) for x in rj[j["id"]]] for j in v["joints"]]
            h = refit.rest_hint(rig, v, rj)
            v["hint"] = [round(x, 6) for x in h] if h is not None else None
        except (RuntimeError, ValueError, ZeroDivisionError):          # a half set up chain: no shape hints yet
            pass
    if f.get("use") == "chain":
        f["proportions"] = [round(x / max(arc[-1], 1e-9), 5) for x in arc]
    else:
        f.pop("proportions", None)
        if f.get("use") == "limb" and len(P) == 4 and arc[2] > 1e-9:
            f["hand_frac"] = round(1.0 - arc[2] / arc[3], 4)
            f["elbow_frac"] = round(arc[1] / arc[2], 4)
    return f


# --------------------------------------------------------------------------------------------- the panels' properties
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
        view()["finder"] = dict(C.FINDER_DEFAULTS[wm.bfa_rig_pe_use], **
                                {k: view()["finder"][k] for k in ("length", "proportions") if k in view()["finder"]})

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
        wm.bfa_rig_pe_joint_name = view()["joints"][s[1]]["label"] if s and s[0] == "joint" and s[1] < len(
            view()["joints"]) else ""
    finally:
        PE["syncing"] = False


# --------------------------------------------------------------------------------------------- opening and closing
def readonly_layout(c):
    """positions for an asset that has no armature (a shipped one): the joints of the first variant laid out along its
    length, kind by kind; sockets named sock_* are placed at the sides"""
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
        side = {"sock_shoulder_L": (0.3 * L, 0, L * 0.85), "sock_shoulder_R": (-0.3 * L, 0, L * 0.85),
                "sock_hip_L": (0.1 * L, 0, 0), "sock_hip_R": (-0.1 * L, 0, 0), "sock_neck": (0, 0, L * 1.05)}
        out[p] = Vector(side.get(p, (0, 0, 0)))
    for s in v.get("sockets", []):
        out["sock:" + s["id"]] = out.get(s.get("joint")) or Vector((0, 0, 0))
    return v, out


def begin(context, rig, c=None, *, readonly=False, notice="", subset=None, coll=None, ro_pos=None, as_view=None):
    """Opens the asset details on an armature object. The contract is `c`, else the armature's own (an earlier Done or
    Save Armature Asset), else the first guess from its deform chain. `readonly`: a shipped asset (no armature of its
    own to edit): the joints are shown, nothing can be changed, and Duplicate to Edit makes an armature from it."""
    from . import guided_steps
    guided_steps.end(context)
    end_session(context, quiet=True)
    A.end_session(context, quiet=True)
    from . import tool          # the details are part of Armature Edit Mode, with Make Armature Asset as its tool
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
            notice = notice or rpt_("This asset is built from recipes: it opens read-only.")
    c = copy.deepcopy(c)
    wm = context.window_manager
    PE.clear()
    PE.update(active=True, rig=rig.name if rig is not None else "", c=c, readonly=bool(readonly), notice=notice,
              subset=set(subset) if subset else None, coll=coll, sel=None, undo=[], redo=[], hot=None, dirty=False,
              guessed=guessed, started=time.perf_counter(), area_height=0, syncing=False)
    if readonly:
        v, pos = readonly_layout(c)
        focus = Vector((0.0, 0.0, 0.0))
        try:
            rv = next(a for w in wm.windows for a in w.screen.areas if a.type == 'VIEW_3D').spaces.active.region_3d
            focus = Vector(rv.view_location)
        except StopIteration:          # no 3D View: shown around the origin
            pass
        mid = sum(pos.values(), Vector()) / max(len(pos), 1)
        # the shipped part is shown where the view is looking
        pos = {k: p - mid + focus for k, p in pos.items()}
        PE["ro_pos"] = pos if ro_pos is None else ro_pos
        PE["view_variant"] = v["id"]
    if C.variant_of(c)["joints"]:
        PE["sel"] = ("joint", 0)
    sync_props()
    PE["draw_view"] = bpy.types.SpaceView3D.draw_handler_add(_draw_view, (), 'WINDOW', 'POST_VIEW')
    PE["draw_px"] = bpy.types.SpaceView3D.draw_handler_add(_draw_pixels, (), 'WINDOW', 'POST_PIXEL')
    try:
        wm.gizmo_group_type_ensure("BFA_RIG_GGT_asset")
    except (KeyError, RuntimeError):          # no window (a script in the background): there are no handles to show
        if bpy.app.debug_python:
            print("BFA_RIG: the handles of the asset details are not shown")
    _redraw()
    return PE


def end_session(context=None, quiet=False, restore=False):          # restore: accepted from callers, nothing to do
    if not PE:
        return
    for k in ("draw_view", "draw_px"):
        h = PE.get(k)
        if h is not None:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
            except (ValueError, RuntimeError):          # the area type is already gone at quit
                pass
    try:
        bpy.context.window_manager.gizmo_group_type_unlink_delayed("BFA_RIG_GGT_asset")
    except (KeyError, RuntimeError):          # no window, the group was never linked
        pass
    PE.clear()
    _redraw()


def write_draft():
    """the working contract onto the armature (custom property); the finder hints are made from the joints first"""
    rig = rig_of()
    c = PE["c"]
    update_finder(c, rig)
    if PE.get("coll"):
        rig.data.collections_all[PE["coll"]]["bfa_rigging_contract"] = json.dumps(c, separators=(",", ":"))
    elif PE.get("subset"):          # some of the bones: a record (states.py), not the contract of the whole armature
        from . import states
        states.note_draft(rig, PE["subset"], copy.deepcopy(c))
    else:
        C.write(rig, c)
    return c


def source_description(rig, c):
    """the rig description the armature carries (the tags of its bones), stored with the asset so that a drop writes
    it again; kept when there is none"""
    from . import refit
    D = refit.describe_source(rig)
    c["builder"].setdefault("payload", {})["description"] = D
    return D


def outside_info():
    """-> (plain sentences, refs): what in the armature points outside the asset (one cut from a rig); empty for a
    clean armature"""
    rig = rig_of()
    if rig is None or PE.get("readonly"):
        return [], None
    from . import refit
    refs = refit.outside_refs(rig, set(bone_names()))
    return refit.outside_sentences(refs), refs


def validate():
    rig = rig_of()
    err, warn = C.validate(PE["c"], rig.data if rig is not None and not PE.get("readonly") else None)
    sentences, _refs = outside_info()
    if sentences:
        policy = ((PE["c"].get("builder") or {}).get("payload") or {}).get("outside", "warn")
        warn = list(warn) + sentences + [
            rpt_("Outside references stay empty and disabled in the built rig (they are never looked up by name in the "
                 "target rig).") if policy != "remove" else rpt_("Outside references are removed from the built rig.")]
    return err, warn


def limb_warning():
    """The sentence about bones that are neither on the asset's chain nor its controls (contract.outside_limb), "" when
    there are none. Read while drawing, so it is kept for the joints it was made for. A cut out copy of a built rig and
    an asset of selected bones are left alone: only their own bones are saved."""
    rig = rig_of() if PE.get("active") else None
    if rig is None or PE.get("coll") or PE.get("subset"):
        return ""
    js = view()["joints"]
    key = (rig.name, len(rig.data.bones), tuple((j.get("bone"), j.get("end")) for j in js))
    if PE.get("limb_key") != key:
        PE["limb_key"], PE["limb_text"] = key, C.outside_limb_sentence(len(C.outside_limb(rig, js)))
    return PE["limb_text"]


def mark_as_part(context, picture_choice=None):
    """Checks the contract, writes it, marks the armature as an asset (tag bfa_rig_part) with a tile picture; the shelf
    shows it at once. -> (ok, [messages]). A save that fails leaves the file as it was. `picture_choice`: what was
    captured or cleared for the asset (picture.choice), passed on to the copy of an asset of some of the bones"""
    from . import picture
    rig = rig_of()
    if PE.get("readonly"):
        return False, [rpt_("This asset is read-only. Use Duplicate to Edit first.")]
    c = PE["c"]
    update_finder(c, rig)
    err, warn = validate()
    extra = limb_warning()          # one limb per asset: said at save, never a reason to refuse
    if extra:
        warn = warn + [extra]
    if err:
        return False, err + warn
    source_description(rig, c)
    outer = picture_choice is None
    if outer:          # read before anything closes the details: it belongs to this armature and these bones
        picture_choice = picture.choice()
    if PE.get("coll") or PE.get("subset"):          # an asset of some of the bones is a copy, the source stays
        ok, msgs = _save_selected(context, rig, c, picture_choice)
        if ok:
            picture.clear()
        return ok, msgs + warn if not ok else msgs
    before = _asset_state(rig)
    png = ""
    try:
        # the picture first: a full or read-only temporary folder then fails before anything is changed
        png = _tile_picture(c)
        _write_asset(context, rig, c, png, warn, picture_choice)
    except Exception as ex:          # whatever failed, the armature must not stay half an asset
        _put_asset_state(rig, before)
        if "temp_object" in PE:
            PE["temp_object"] = rig.name
        PE["rig"] = rig.name
        return False, [rpt_("Nothing was saved: %s") % R.plain_error(ex)]
    finally:
        if png and os.path.exists(png):
            os.remove(png)          # the picture is in the asset's preview now: no file is left in the temp folder
    if outer:
        picture.clear()
    return True, warn


def _tile_picture(c):
    """the diagram of the joints as a PNG in the temporary folder -> its path"""
    v = C.variant_of(c)
    pts = [joint_pos(j) for j in v["joints"]]
    sps = [socket_pos(s) for s in v.get("sockets", [])]
    p2, s2 = T.project([tuple(p) for p in pts], [tuple(p) for p in sps if p is not None])
    plug_i = next((i for i, j in enumerate(v["joints"]) if j["id"] == c["plug"].get("joint")), 0)
    png = os.path.join(tempfile.gettempdir(), "bfa_rig_tile_%d.png" % os.getpid())
    T.write_png(png, p2, plug_i, s2)
    return png


def _write_asset(context, rig, c, png, warn, picture_choice):
    """the armature becomes the asset: it gets the contract, the asset mark, tag, text and picture. It keeps its own
    name: drivers, exporters and scripts may go by it, so the name typed for the asset is only in the contract, and the
    library file gets it (save_to_library)"""
    from . import picture, states
    c["name"] = _free_name(c["name"], rig)
    if PE.get("temp_object") == rig.name:          # a copy the details brought in themselves is the asset's own
        rig.name = PE["rig"] = PE["temp_object"] = c["name"]
    # an asset called "Arm" must not take the shipped Arm's variant id (finder and joint list are keyed by it)
    c["id"] = C.unique_part_id(C.slug(c["name"]), c["name"])
    v = C.variant_of(c)
    v["id"] = c["id"]
    v["label"] = c.get("label") or c["name"]
    c["tile"] = c["id"] + ".png"
    C.write(rig, c)
    # a picture captured or loaded beside the name takes the place of the diagram; one the artist put on the asset
    # before stays until Clear asks for the diagram again
    shot = picture_choice["path"]
    keep = not shot and not picture_choice["clear"] and picture.own(rig)
    if rig.asset_data is None:
        rig.asset_mark()
    if not any(t.name == "bfa_rig_part" for t in rig.asset_data.tags):
        rig.asset_data.tags.new("bfa_rig_part")
    meta = rig.asset_data
    if c.get("description"):
        meta.description = c["description"]
    elif not meta.description or meta.description == rig.get(TEXT):          # words of the artist's own stay
        meta.description = rig[TEXT] = iface_("Armature asset: %d joints, %s.") % (len(v["joints"]), c["kind"])
    if keep:
        rig[picture.TILE] = picture.OWN
    else:
        with bpy.context.temp_override(id=rig):
            bpy.ops.ed.lib_id_load_custom_preview(filepath=shot or png)
        rig[picture.TILE] = picture.OWN if shot else picture.print_of(rig.preview)
    drop._defs.clear()
    C.activate(c, rig.name)
    states.note_saved(rig, None, C.read(rig), rig.name)
    LAST.update(tile=shot or png, picture=bool(shot) or keep, name=c["name"], joints=[j["id"] for j in v["joints"]],
                warnings=warn)
    PE["dirty"] = False


def _free_name(name, rig):
    """`name`, numbered as Blender does when something else in this file has it: an object, or an asset whose
    armature kept a name of its own"""
    taken = {o.name for o in bpy.data.objects if o != rig}
    for o in bpy.data.objects:
        if o != rig and C.has(o):
            try:
                taken.add(asset_name(o))
            except (KeyError, ValueError):          # damaged, or made by a newer version
                pass
    base, i, free = re.sub(r"\.\d{3}$", "", name), 0, name
    while free in taken:
        i += 1
        free = "%s.%03d" % (base, i)
    return free


def asset_name(rig):
    """the name of the asset an armature is as a whole: the one typed for it, or the object's when that was renamed
    since (the Asset Browser and the Outliner rename the object)"""
    from . import states
    rec = states.record_of(rig, None)
    if rec is None or rec["target"] != rig.name or not C.has(rig):
        return rig.name
    return C.read(rig)["name"]


def _asset_state(rig):
    """what _write_asset() changes on an armature, to put it back when it fails"""
    from . import picture, states
    meta = rig.asset_data
    return dict(name=rig.name, props={k: rig.get(k) for k in (C.PROP, C.PROP_VERSION, TEXT, picture.TILE)},
                record=rig.data.get(states.KEY),
                asset=meta is not None, description=meta.description if meta else "",
                tags=[t.name for t in meta.tags] if meta else [])


def _put_asset_state(rig, state):
    from . import states
    for owner, values in ((rig, state["props"]), (rig.data, {states.KEY: state["record"]})):
        for key, value in values.items():
            if value is not None:
                owner[key] = value
            elif key in owner:
                del owner[key]
    if not state["asset"]:
        if rig.asset_data is not None:
            rig.asset_clear()
    else:
        rig.asset_data.description = state["description"]
        for tag in [t for t in rig.asset_data.tags if t.name not in state["tags"]]:
            rig.asset_data.tags.remove(tag)
    rig.name = state["name"]


def _step_aside(rig, bones):
    """Saving an asset of the same bones again replaces the copy made last time, so the shelf keeps one asset of that
    name and not .001, .002. The old copy gives up its name first and is removed once the new one is saved. A copy the
    artist has changed, renamed or uses is theirs: it stays. -> (the old copy or None, its name, a sentence or "")"""
    from . import states
    rec = states.record_of(rig, bones)
    old = states.saved_copy(rec) if rec else None
    if old is None or old == rig or old.asset_data is None or old.mode != 'OBJECT':
        return None, "", ""
    if not states.untouched(rec, old):
        return None, "", rpt_("The copy saved before (%s) was changed or is in use: it is kept") % old.name
    was = old.name
    old.name = was + " (replaced)"
    return old, was, ""


def _hand_over(old, new, picture_choice):
    """what the artist gave the copy made last time in the Asset Browser and the Outliner goes to the new one: author,
    catalog, tags, a text of their own, a picture of their own, its collections"""
    from . import picture
    if not picture_choice["path"] and not picture_choice["clear"] and picture.own(old):
        picture.hand_over(old, new)
    a, b = old.asset_data, new.asset_data
    for key in ("author", "copyright", "license", "catalog_id"):
        setattr(b, key, getattr(a, key))
    if a.description != old.get(TEXT):
        b.description = a.description
    have = {t.name for t in b.tags}
    for tag in a.tags:
        if tag.name not in have:
            b.tags.new(tag.name)
    if old.users_collection:
        for coll in set(new.users_collection) - set(old.users_collection):
            coll.objects.unlink(new)
        for coll in set(old.users_collection) - set(new.users_collection):
            coll.objects.link(new)


def _discard(old):
    data = old.data
    bpy.data.objects.remove(old)
    if data.users == 0:
        bpy.data.armatures.remove(data)


def _save_selected(context, source, c, picture_choice):
    """the asset of selected bones (or of one built asset) is a copy of those bones: the source armature is only given
    the record of it. All or nothing. -> (ok, [messages])"""
    from . import states, tool
    coll, subset = PE.get("coll"), PE.get("subset")
    bones = json.loads(source.data.collections_all[coll]["bfa_rigging_bones"]) if coll else sorted(subset)
    kept = copy.deepcopy(c)          # with the names of the armature it comes from
    source_name = source.name
    selected = [o.name for o in context.view_layer.objects if o.select_get()]
    ids = (bpy.data.objects, bpy.data.armatures, bpy.data.actions)
    before = [set(i) for i in ids]
    old, was, note = _step_aside(source, bones)
    try:
        ok, msgs = _mark_dropped_copy(context, source, bones, c, picture_choice)
    except Exception as ex:          # whatever failed, no half made copy stays behind
        ok, msgs = False, [rpt_("Nothing was saved: %s") % R.plain_error(ex)]
    end_session(context, quiet=True)
    if context.object is not None and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    source = bpy.data.objects[source_name]
    if not ok:
        for block, had in zip(ids, before):
            for new in [x for x in block if x not in had]:
                block.remove(new)
        if old is not None:
            old.name = was
    else:
        if old is not None:
            _hand_over(old, bpy.data.objects[LAST["name"]], picture_choice)
            _discard(old)
        kept["name"] = LAST["name"]
        states.note_saved(source, bones, kept, LAST["name"])
        msgs = msgs + ([note] if note else [])
    context.view_layer.objects.active = source
    tool.ensure(context, source)
    for o in context.view_layer.objects:          # ensure() leaves only the armature selected
        o.select_set(o.name in selected)
    # the details stay open on the source, as for a whole armature: the caller reads them
    begin(context, source, kept, subset=subset, coll=coll)
    return ok, msgs


def _mark_dropped_copy(context, rig, bones, c, picture_choice):
    """the bones are copied into a new armature object, which becomes the asset"""
    from . import refit
    coll = PE.get("coll")
    side = rig.data.collections_all[coll].get("bfa_rig_side", "") if coll else ""
    if context.edit_object is not None:          # the copy is made in Object Mode
        context.edit_object.update_from_editmode()
        bpy.ops.object.mode_set(mode='OBJECT')
    name = c["name"] if c["name"] != rig.name else rig.name + " Asset"
    new, stats = refit.extract_armature(rig, bones, name)
    new.name = name
    c["name"] = new.name
    c["builder"].setdefault("payload", {})["description"] = refit.describe_source(new)
    if side in ("L", "R"):
        c["sides"]["author"] = side          # the cut out bones are named for the side the asset was dropped on
    context.view_layer.objects.active = new
    end_session(context, quiet=True)
    begin(context, new, c)
    ok, msgs = mark_as_part(context, picture_choice)
    LAST["extracted"] = stats
    return ok, msgs


def done(context):
    if not PE.get("readonly"):
        write_draft()
    end_session(context)
    return rpt_("Asset details: done")


def cancel(context):
    """closes the details and writes nothing. A copy that the details made themselves (Duplicate to Edit, Edit Armature
    Asset on a library asset) goes away again, and the scene is as it was before it"""
    temp = PE.get("temp_object")
    back = PE.get("back")
    came = PE.get("came", ())
    end_session(context)
    from . import picture
    picture.clear()          # what was picked for this asset goes with its answers
    ob = bpy.data.objects.get(temp) if temp else None
    if ob is not None and ob.type == 'ARMATURE':
        if ob.mode != 'OBJECT':
            context.view_layer.objects.active = ob
            bpy.ops.object.mode_set(mode='OBJECT')
        arm = ob.data
        bpy.data.objects.remove(ob)
        if arm is not None and arm.users == 0:
            bpy.data.armatures.remove(arm)
    _take_out(came)
    if back:
        restore_scene(context, back)
    return rpt_("Asset details: cancelled, nothing changed")


def _take_out(uids):
    """what a library copy brought along (custom shapes, targets, materials, actions) goes with it, but for what
    something else uses by now"""
    if not uids:
        return
    users = bpy.data.user_map()
    out = {i for i in users if i.session_uid in uids}
    while True:
        kept = {i for i in out if any(u not in out for u in users[i])}
        if not kept:
            break
        out -= kept
    bpy.data.batch_remove(out)


def scene_before(context):
    """the active object, its mode and the selection, before the details bring something of their own into the scene"""
    ob = context.view_layer.objects.active
    return dict(active=ob.name if ob else "", mode=ob.mode if ob else 'OBJECT',
                selected=[o.name for o in context.view_layer.objects if o.select_get()], unlink="")


def restore_scene(context, back):
    ob = bpy.data.objects.get(back["unlink"]) if back["unlink"] else None
    active = context.view_layer.objects.active
    if active is not None and active.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    if ob is not None and ob.name in context.scene.collection.objects:
        context.scene.collection.objects.unlink(ob)          # it was not in the scene
    for o in context.view_layer.objects:
        o.select_set(o.name in back["selected"])
    active = context.view_layer.objects.get(back["active"])
    context.view_layer.objects.active = active
    if active is not None and back["mode"] != 'OBJECT':
        mode = {'EDIT': 'EDIT', 'POSE': 'POSE'}.get(back["mode"])
        if mode:
            bpy.ops.object.mode_set(mode=mode)


# --------------------------------------------------------------------------------------------- the handles (gizmos)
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
    joints = [(j.get("bone"), j.get("end"), joint_pos(j)) for j in view()["joints"] if joint_pos(j) is not None]
    for n, e, p in candidates() + joints:
        q = view3d_utils.location_3d_to_region_2d(region, rv3d, p)
        if q is None:
            continue
        d = (q - Vector(mouse)).length
        if d <= px * ui_scale() and (best is None or d < best[0]):
            best = (d, n, e)
    return best


class BFA_RIG_GT_asset_handle(bpy.types.Gizmo):
    """One handle: a joint or a socket. A click selects it; a drag moves it onto another bone end (it snaps to the
    nearest end and takes it when released)."""
    bl_idname = "BFA_RIG_GT_asset_handle"

    def _item(self):
        it = _items()
        return it[self.idx] if self.idx < len(it) else None

    def test_select(self, context, location):
        from . import overlay
        # a button of the guide over a joint is the button's
        if not PE.get("active") or overlay.button_under(context.region, location) is not None:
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
                    s["joint"] = next((j["id"] for j in v["joints"] if j.get(
                        "bone") == bone and j.get("end") == end), "")
        if hasattr(self, "_x0"):
            del self._x0
        if context.area:
            context.area.tag_redraw()


class BFA_RIG_GGT_asset(bpy.types.GizmoGroup):
    bl_idname = "BFA_RIG_GGT_asset"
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
            gz = self.gizmos.new(BFA_RIG_GT_asset_handle.bl_idname)
            gz.idx = i
        self._sig = n

    def setup(self, context):
        self._rebuild()

    def draw_prepare(self, context):          # refresh() is not called when a joint is added
        n = len(_items()) if PE.get("active") else 0
        if getattr(self, "_sig", None) != n:
            self._rebuild()


# --------------------------------------------------------------------------------------------- drawing
def _circle(c, right, up, r, n=20):
    return [c + (right * math.cos(2 * math.pi * i / n) + up * math.sin(2 * math.pi * i / n)) * r for i in range(n + 1)]


def _shown():
    from . import picture, tool
    return PE.get("active") and tool.make_on(bpy.context) and not picture.taking()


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
    from . import entry          # Overlays can hide the dots and the labels
    if not ro and entry.disp("dots"):
        for _n, _e, p in candidates():                        # the dots: every bone end that could become a joint
            disc(p, DOT_PX, COL_DOT)
    from . import overlay
    mine = (*overlay.make_colour(), 1.0)          # the Make tool's own colour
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
            ring(p, HANDLE_PX * (1.5 if is_hot else 1.0), COL_ACTIVE if (is_hot or is_sel)
                 else col, 3.0 if (is_hot or is_sel) else 2.0)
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
    if _shown() and not overlay.in_gizmos(bpy.context):          # else the guide's canvas draws them, under it
        _draw_labels()


def _draw_labels():
    from . import entry
    if not entry.disp("labels"):          # Overlays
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
    # label positions already used: a label too close to one drawn is left out, as for the Build tool's handles
    drawn = []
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
            txt = "%d %s%s" % (i + 1, A.shown(j["label"], iface_), iface_(" (plug)") if j["id"] == plug else "")
            dy = (22 if i % 2 == 0 else -26) * ui
            col = COL_ACTIVE if sel == ("joint", i) else (COL_PLUG if j["id"] == plug else (1.0, 1.0, 1.0, 1.0))
        else:
            s = v["sockets"][i]
            sock_kind = dict((k, l) for k, l, _d in C.SOCKET_KINDS).get(s["kind"], s["kind"])
            txt = iface_("socket: %s%s") % (iface_(sock_kind), (" " + s["side"]) if s.get("side") else "")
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
    # the header, the tool settings bar, the tool shelf and the sidebar lie OVER the viewport: the lines start below
    # and between them and wrap (they ran under them)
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
    """the user's asset library folder: the add-on preference, else the window manager property (a script run without
    the add-on enabled has no preferences entry). "" when none is set"""
    try:
        p = context.preferences.addons[__package__].preferences.library_folder
    except (KeyError, AttributeError):
        p = ""
    p = p or getattr(context.window_manager, "bfa_rig_library_folder", "")
    # "//" means beside the .blend: an unsaved file has no beside, and the folder of the program must not stand in
    if not p or (p.startswith("//") and not bpy.data.filepath):
        return ""
    return bpy.path.abspath(p)


# names Windows cannot give a file
_RESERVED = {"con", "prn", "aux", "nul"} | {"%s%d" % (n, i) for n in ("com", "lpt") for i in range(10)}


def library_path(folder, name):
    """the file of an asset: its name with the letters of any language, so that two assets do not share one file"""
    stem = re.sub(r"[\W_]+", "_", name).strip("_").lower()[:100] or "asset"
    return os.path.join(folder, (stem + "_asset" if stem in _RESERVED else stem) + ".blend")


def library_file_problem(path, name):
    """why the file must not be replaced by the asset `name`, "" when it may be (there is none, or it is this asset's).
    Only a file this function can tell to be an armature asset of the same name is ever written over"""
    if not os.path.exists(path):
        return ""
    base = os.path.basename(path)
    # samefile: the folder may be written with "..", through a link or with another drive letter
    if bpy.data.filepath and os.path.exists(bpy.data.filepath) and os.path.samefile(bpy.data.filepath, path):
        return rpt_("%s is the file that is open: save it with Save. Nothing was written.") % base
    if not os.path.isfile(path):
        return rpt_("%s is a folder. Nothing was written.") % base
    found = None
    before = set(bpy.data.user_map())
    try:
        with bpy.data.libraries.load(path, assets_only=True) as (src, dst):
            assets = list(src.objects)
            dst.objects = assets[:1]
        came = set(bpy.data.user_map()) - before
        with bpy.data.libraries.load(path) as (src, _unused):
            # an asset's file holds the asset and what it depends on (shapes, targets, materials, actions), all of which
            # came in with it; anything of any kind beside that is somebody's work
            more = [kind for kind in dir(src) if kind not in {"version", "libraries"}
                    and len(getattr(src, kind)) != sum(i in came for i in getattr(bpy.data, kind, ()))]
        ob = dst.objects[0] if dst.objects else None
        if (len(assets) == 1 and not more and ob is not None and ob.type == 'ARMATURE'
                and ob.asset_data is not None and any(t.name == "bfa_rig_part" for t in ob.asset_data.tags)):
            # the name in the file: the artist's file may hold one of that name, which numbers the one read here
            found = assets[0]
    except (OSError, RuntimeError, ValueError):
        return rpt_("%s cannot be read as a Blender file. Nothing was written.") % base
    finally:
        # everything the look into the file brought goes again. Not bpy.data.temp_data(): an armature read into data of
        # its own trips an assert in the armature reader (armature_blend_read_data) and ends the program
        bpy.data.batch_remove(set(bpy.data.user_map()) - before)
    if found is None:
        return rpt_("%s is not an armature asset file, it is left as it is. Rename the asset.") % base
    if found != name:
        return rpt_("%s holds the asset '%s', it is left as it is. Rename the asset.") % (base, found)
    return ""


def _reason(ex):
    """what the system or Blender said, as one line"""
    text = getattr(ex, "strerror", None) or str(ex).strip()
    return (text.splitlines() or [type(ex).__name__])[0].removeprefix("Error: ").rstrip(".")


def _write_blend(path, ids):
    bpy.data.libraries.write(path, ids, fake_user=True, compress=True)


def _write_named(path, ids, rig, name):
    """writes with the armature under the asset's name, which is what a shelf shows; the artist's armature has its own
    name back in every case"""
    own = rig.name
    try:
        if own != name:
            rig.name = name
            if rig.name != name:          # never write a numbered name into the library
                raise RuntimeError(rpt_("something else in this file is called %s") % name)
        _write_beside(path, ids, name)
    finally:
        if rig.name != own:
            rig.name = own


def _write_beside(path, ids, name):
    """writes to a temporary file in the same folder, reads it back and only then puts it in place: a failure anywhere
    keeps the file that was there"""
    # not ".blend": the asset library must not list it
    temp = "%s.%d.tmp" % (path, os.getpid())
    try:
        _write_blend(temp, ids)
        with bpy.data.temp_data() as data:
            with data.libraries.load(temp) as (src, _dst):
                if name not in src.objects:
                    raise RuntimeError(rpt_("the written file does not hold the asset"))
        os.replace(temp, path)
    finally:
        for left in (temp, temp + "@"):
            if os.path.exists(left):
                os.remove(left)


def library_source(context):
    """the armature asset Save to Library is about: the one whose details are open; the saved copy of the selected bones
    when they are an asset of their own; else the active armature. None when that is no saved asset of this file"""
    from . import states
    ob = bpy.data.objects.get(PE["rig"]) if PE.get("active") else context.object
    if ob is None or ob.type != 'ARMATURE' or not ob.is_editable:
        return None
    if not PE.get("active") and records_of_parts(ob):
        e = states.selected_entry(context)
        if e is not None and not e["whole"] and e["rec"] is not None:
            return states.saved_copy(e["rec"])
    return ob if C.has(ob) and ob.asset_data is not None else None


def records_of_parts(ob):
    from . import states
    return any(r["bones"] for r in states.records(ob))


def library_unsaved(context, rig):
    """the asset was changed since Save Armature Asset: the file would hold bones that no longer fit its joints"""
    from . import states
    if not PE.get("active") and context.object != rig:          # the copy of selected bones: ask the bones
        e = states.selected_entry(context)
        return e is not None and e["state"] == "changed"
    return states.unsaved(rig)


def save_to_library(context, overwrite=False):
    """writes the armature asset (the object and what it uses: its armature data, the custom shapes, the picture) to
    <folder>/<name>.blend. Never overwrites without `overwrite`, never a file that is not this asset's. -> (ok, path or
    message)"""
    rig = library_source(context)
    folder = library_folder(context)
    if not folder:
        return False, rpt_("No asset library folder is set (a folder beside the .blend needs the file saved). "
                           "Choose one in the sidebar, tab Rig. Nothing was written.")
    if rig is None:
        return False, rpt_("Save the armature as an armature asset first.")
    name = asset_name(rig)
    if library_unsaved(context, rig):          # never publish a half edited asset over a good one
        return False, rpt_("'%s' has unsaved changes: Edit Asset and Save Asset first. Nothing was written.") % name
    rig.update_from_editmode()          # the file is written from the bones, not from their edit data
    path = library_path(folder, name)
    ids = {rig}
    ids.update(p.custom_shape for p in rig.pose.bones if p.custom_shape is not None)
    try:
        os.makedirs(folder, exist_ok=True)
        problem = library_file_problem(path, name)
        if problem:
            return False, problem
        if os.path.exists(path) and not overwrite:
            return False, rpt_("%s already exists. Nothing was written.") % os.path.basename(path)
        _write_named(path, ids, rig, name)
    except (OSError, RuntimeError) as ex:          # no drive, no right to write, disk full, file in use
        return False, rpt_("Could not write %s: %s. Nothing was changed.") % (path, _reason(ex))
    drop._defs.clear()          # a drop must read the new file, not what was read before
    LAST.update(saved=path)
    register_library(context, folder)
    return True, path


def register_library(context, folder):
    libs = context.preferences.filepaths.asset_libraries
    name = "Rig Kit User Assets"

    def norm(p):
        return os.path.normcase(os.path.abspath(p))

    # the folder is already a library, under whatever name: a second entry would show every asset twice
    if any(norm(lib.path) == norm(folder) for lib in libs):
        return
    for lib in libs:
        # the name an earlier test build gave the library: testers' preferences may still have it
        if lib.name in (name, "Rig Kit User Parts"):
            lib.name, lib.path = name, folder
            return
    libs.new(name=name, directory=folder)


def register():
    for c in (BFA_RIG_GT_asset_handle, BFA_RIG_GGT_asset):
        bpy.utils.register_class(c)
    wm = bpy.types.WindowManager
    P = bpy.props

    def text(name, description, attr):
        return P.StringProperty(name=name, description=description, default="", update=_upd(attr),
                                options={'SKIP_SAVE'})

    def choice(name, description, items, default, attr, **kw):
        return P.EnumProperty(name=name, description=description, items=items, default=default, update=_upd(attr),
                              options={'SKIP_SAVE'}, **kw)

    kit = dict(translation_context=A.KIT_CTX)          # for the lists whose names mean something else in the program

    wm.bfa_rig_pe_name = text(n_("Name"), n_("The asset's name in the shelf"), "name")
    wm.bfa_rig_pe_label = text(n_("Label"), n_("The label the asset gets in a rig (Arm.L, Tail)"), "label")
    wm.bfa_rig_pe_kind = choice(n_("Kind"), n_("What the asset is: the names offered for its joints and the finder it "
                                               "uses follow the kind"), C.KINDS, "chain", "kind", **kit)
    wm.bfa_rig_pe_sides = choice(n_("Sides"),
                                 n_("Left and right (names flip with the side) or built once on the middle"),
                                 C.SIDE_MODES, "LR", "sides", **kit)
    plugs = [("NONE", n_("Nothing (root)"), n_("The asset is the root of a character"))]
    plugs += [(k, label, d) for k, label, d in C.SOCKET_KINDS]
    wm.bfa_rig_pe_accepts = choice(n_("Plugs into"), n_("The kind of socket the asset's plug goes into"), plugs,
                                   "limb_root", "accepts")
    finders = [("limb", n_("Limb"), n_("Find a limb on a mesh by its thickness")),
               ("trunk", n_("Trunk"), n_("Find a trunk on a mesh")),
               ("chain", n_("Chain"), n_("Place the joints along any chain at the proportions they were made with")),
               ("none", n_("None"), n_("No search: sockets and the default shape only"))]
    wm.bfa_rig_pe_use = choice(n_("Finder"), n_("Which search the drop uses to place the asset on a mesh"), finders,
                               "chain", "use", **kit)
    wm.bfa_rig_pe_joint_name = text(
        n_("Joint name"), n_("Name of the selected joint: type any text, or pick one from the list"), "joint_name")
    wm.bfa_rig_pe_click = P.EnumProperty(
        name="A click on a bone end adds", default="JOINT", options={'SKIP_SAVE'},
        items=[("JOINT", "Joint", "A click on a bone end makes it a joint"),
               ("SOCKET", "Socket", "A click on a bone end makes it a socket")])
    wm.bfa_rig_pe_sock_kind = P.EnumProperty(name="Socket kind", items=C.SOCKET_KINDS, default="limb_root",
                                             options={'SKIP_SAVE'})
    wm.bfa_rig_pe_sock_side = P.EnumProperty(
        name="Socket side", default="NONE", options={'SKIP_SAVE'},
        items=[("NONE", "None", ""), ("L", "Left", ""), ("R", "Right", ""), ("C", "Centre", "")])
    wm.bfa_rig_library_folder = P.StringProperty(
        name="Asset library folder", subtype='DIR_PATH', default="", options={'SKIP_SAVE'},
        description="A folder for your own armature assets: Save to Library writes one .blend per asset here (the "
                    "add-on preferences hold the same setting)")


def register_saved_library():
    """at start-up: the folder of the add-on preference is an asset library, so the assets saved there are in the shelf
    of every file"""
    addon = bpy.context.preferences.addons.get(__package__)          # none in a script run without the add-on enabled
    folder = getattr(addon.preferences, "library_folder", "") if addon else ""
    if folder and not folder.startswith("//"):
        register_library(bpy.context, bpy.path.abspath(folder))


def unregister():
    end_session(quiet=True)
    for c in (BFA_RIG_GGT_asset, BFA_RIG_GT_asset_handle):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
    wm = bpy.types.WindowManager
    for p in ("bfa_rig_pe_name", "bfa_rig_pe_label", "bfa_rig_pe_kind", "bfa_rig_pe_sides", "bfa_rig_pe_accepts",
              "bfa_rig_pe_use", "bfa_rig_pe_joint_name", "bfa_rig_pe_click", "bfa_rig_pe_sock_kind",
              "bfa_rig_pe_sock_side", "bfa_rig_library_folder"):
        if hasattr(wm, p):
            delattr(wm, p)
