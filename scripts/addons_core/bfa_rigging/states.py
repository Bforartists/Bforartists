# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: which bones of an armature are an armature asset, and in which state: saved, with unsaved changes, being edited now. Bones of none stay untinted.

An asset made from selected bones is a copy in an armature of its own, so the armature it came from kept no trace of it. It now carries a record of its assets on its data
(KEY, a JSON list): the bone names (empty: all bones), the asset's contract with the names of this armature, and what was saved (the contract's essence and the bones'
places, rolls and parents). "Unsaved changes" is a difference from that, or a saved asset that is no longer there; changed constraints and drivers are not noticed. Assets built into a rig from the shelf are read from their bone collections.
Make Armature Asset tints the bones by it (draw_tints), lists the assets in its sidebar (draw_list) and offers Edit Asset for a selection that is one (selected_entry).
"""
import json
import math
import uuid

import bpy
import numpy as np
from bpy.props import IntProperty
from mathutils import Vector

from . import contract as C
from . import adjust as A
from . import partedit as P
from . import wizard as W

KEY = "bfa_rig_made"
COPY = "bfa_rig_copy"          # on the saved armature object: the uid of the record it was saved from. Its name alone could be another armature's by now
NEAR = 1e-4          # metres and radians: leaving and entering Edit Mode moves a bone by less
_PARSED = dict(raw=None, recs=[], essence=[])          # the record as last read: every redraw asks for it several times
_KEPT = dict(key=None, same=[])          # per asset on record: are its bones as they were saved, for the bones as they were when last asked
WORDS = dict(saved="saved", changed="unsaved changes", editing="being edited")
ICONS = dict(saved='CHECKMARK', changed='GREASEPENCIL', editing='RECORD_ON')
RANK = dict(saved=1, changed=2, editing=3)
# (fill, edge) opacity: the asset being edited stands out most
ALPHA = dict(saved=(0.20, 0.55), changed=(0.30, 0.80), editing=(0.48, 1.0))


def colour(state):
    """theme colours: the property states' green (saved) and yellow (unsaved), the active object's colour (being edited)"""
    theme = bpy.context.preferences.themes[0]
    wcol = theme.user_interface.wcol_state
    return tuple({'saved': wcol.inner_anim, 'changed': wcol.inner_key, 'editing': theme.view_3d.object_active}[state])[:3]


# --------------------------------------------------------------------------------------------- the record
def records(rig):
    """the assets on record. Shared between calls: a caller that changes one works on a copy"""
    raw = rig.data.get(KEY, "[]")
    if raw != _PARSED["raw"]:
        try:
            recs = json.loads(raw)
        except ValueError:
            recs = []
        _PARSED.update(raw=raw, recs=recs, essence=[_essence(r["contract"]) for r in recs])
    return _PARSED["recs"]


def _write(rig, recs):
    if recs:
        rig.data[KEY] = json.dumps(recs, separators=(",", ":"))
    elif KEY in rig.data:
        del rig.data[KEY]


def _signature(rig, bones):
    """[[bone, its parent within the asset, head and tail in armature space, roll]] by name, from the edit data while the armature is edited"""
    edit = rig.mode == 'EDIT'
    of = rig.data.edit_bones if edit else rig.data.bones
    names = sorted(bones or (b.name for b in of))
    inside = set(names)
    out = []
    for n in names:
        b = of.get(n)
        if b is None:
            continue
        head, tail, roll = (b.head, b.tail, b.roll) if edit else (b.head_local, b.tail_local, bpy.types.Bone.AxisRollFromMatrix(b.matrix_local.to_3x3())[1])
        out.append([n, b.parent.name if b.parent is not None and b.parent.name in inside else "", [round(x, 6) for x in (*head, *tail)], round(roll, 6)])
    return out


def _same(a, b):
    """two signatures, but for rounding"""
    return len(a) == len(b) and all(p[:2] == q[:2] and all(abs(x - y) <= NEAR for x, y in zip(p[2], q[2]))
                                    and abs(math.remainder(p[3] - q[3], math.tau)) <= NEAR for p, q in zip(a, b))


def _essence(c):
    """what of a contract an artist sets; the finder hints are derived"""
    v = C.variant_of(c)
    return json.dumps([c.get("name"), c.get("kind"), c.get("plug"), v.get("joints"), v.get("sockets", [])], sort_keys=True)


def _bones_kept(rig, recs, names):
    """[bool] for `recs`. Comparing every bone at every call cost milliseconds with many assets, so it is done again only when a bone or the record is different"""
    if rig.mode != 'EDIT':
        return [_same(_signature(rig, r["bones"]), r["sig"]) for r in recs]
    ebs = rig.data.edit_bones
    at = np.empty(len(names) * 7, np.float32)
    ebs.foreach_get("head", at[:len(names) * 3])
    ebs.foreach_get("tail", at[len(names) * 3:len(names) * 6])
    ebs.foreach_get("roll", at[len(names) * 6:])
    key = (_PARSED["raw"], names, [b.parent.name if b.parent is not None else "" for b in ebs], at.tobytes())
    if key != _KEPT["key"]:
        _KEPT.update(key=key, same=[_same(_signature(rig, r["bones"]), r["sig"]) for r in recs])
    return _KEPT["same"]


def record_of(rig, bones):
    """the record of exactly these bones (None or empty: the whole armature), else None"""
    key = sorted(bones or ())
    return next((r for r in records(rig) if r["bones"] == key), None)


def _put(rig, rec):
    _write(rig, [r for r in records(rig) if r["bones"] != rec["bones"]] + [rec])


def note_saved(rig, bones, c, target):
    """the asset of these bones was saved as the armature object `target`"""
    key = sorted(bones or ())
    uid = uuid.uuid4().hex if key else ""
    if key:
        bpy.data.objects[target][COPY] = uid
    _put(rig, dict(name=c["name"], bones=key, target=target, uid=uid, contract=c, saved=_essence(c), sig=_signature(rig, key)))


def saved_copy(rec):
    """the armature object an asset of selected bones was saved as, also when it was renamed since; None when it is gone"""
    if not rec["uid"]:
        return None
    ob = bpy.data.objects.get(rec["target"])
    if ob is not None and ob.get(COPY) == rec["uid"]:
        return ob
    return next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.get(COPY) == rec["uid"]), None)


def _is_there(rig, rec):
    """the saved asset still exists and is still an asset"""
    ob = saved_copy(rec) if rec["bones"] else rig
    return ob is not None and ob.asset_data is not None


def note_draft(rig, bones, c):
    """details of an asset were kept without saving (Done, Test Drop)"""
    rec = record_of(rig, bones) or dict(bones=sorted(bones or ()), target="", uid="", saved="", sig=[])
    _put(rig, dict(rec, name=c["name"], contract=c))


# --------------------------------------------------------------------------------------------- the assets of an armature
def entries(rig):
    """[dict(name, bones (set), whole, state, rec)] of every asset on the armature; `rec` is None for one built into it from the shelf"""
    if rig is None or rig.type != 'ARMATURE':
        return []
    names = [b.name for b in (rig.data.edit_bones if rig.mode == 'EDIT' else rig.data.bones)]
    every = set(names)
    out = []
    recs = records(rig)
    for r, now, kept in zip(recs, _PARSED["essence"], _bones_kept(rig, recs, names)):
        bones = every.intersection(r["bones"]) if r["bones"] else every
        if not bones:
            continue
        if not r["bones"] and C.has(rig):
            now = _essence(C.read(rig))
        state = "saved" if r["saved"] and now == r["saved"] and kept and _is_there(rig, r) else "changed"
        out.append(dict(name=r["name"], bones=bones, whole=not r["bones"], state=state, rec=r))
    if not recs:          # an asset, or the draft of one, made before the armature kept a record
        marked = rig.asset_data is not None and any(t.name == "bfa_rig_part" for t in rig.asset_data.tags)
        if marked or C.has(rig):
            out.append(dict(name=rig.name, bones=every, whole=True, state="saved" if marked else "changed", rec=None))
    for coll in rig.data.collections_all:
        if "bfa_rigging_anchors" not in coll:
            continue
        bones = every.intersection(json.loads(coll.get("bfa_rigging_bones", "[]")))
        if bones and not any(e["bones"] == bones for e in out):
            out.append(dict(name=coll.name, bones=bones, whole=False, state="saved", rec=None))
    _mark_edited(rig, every, out)
    return out


def _mark_edited(rig, every, out):
    """the asset that is being edited now (details or guided steps of this armature)"""
    for data, name in ((P.PE if P.active() else None, "c"), (W.WZ if W.active() else None, "name")):
        if data is None or data.get("rig") != rig.name:
            continue
        bones = set(data["subset"]) & every if data.get("subset") else every
        e = next((e for e in out if e["bones"] == bones), None)
        if e is None:
            label = data["c"]["name"] if name == "c" else (data.get("name") or "").strip() or "New asset"
            e = dict(name=label, bones=bones, whole=bones == every, state="changed", rec=None)
            out.append(e)
        e["state"] = "editing"


def selected_entry(context):
    """the asset that holds all selected bones (the smallest one), else None"""
    rig = context.edit_object
    if context.mode != 'EDIT_ARMATURE' or rig is None:
        return None
    chosen = {b.name for b in rig.data.edit_bones if b.select}
    if not chosen:
        return None
    holding = [e for e in entries(rig) if chosen <= e["bones"]]
    return min(holding, key=lambda e: len(e["bones"])) if holding else None


# --------------------------------------------------------------------------------------------- in the view and the sidebar
def draw_tints(context, region, rv3d, rig):
    """each bone of an asset as a capsule in its state's colour (areas, never wireframe); where assets share a bone the stronger state shows"""
    from . import entry, overlay
    if not entry.disp("states") or rig is None or rig.mode != 'EDIT':
        return
    state = {}
    for e in entries(rig):
        for n in e["bones"]:
            if RANK[e["state"]] > RANK.get(state.get(n), 0):
                state[n] = e["state"]
    s = A.ui_scale()
    M = rig.matrix_world
    shapes = []
    for n in sorted(state, key=lambda n: RANK[state[n]]):
        b = rig.data.edit_bones.get(n)
        if b is None or b.hide:
            continue
        a, c = overlay.project(region, rv3d, M @ b.head), overlay.project(region, rv3d, M @ b.tail)
        if a is None or c is None:
            continue
        r = max(5.0 * s, min(18.0 * s, 0.14 * ((Vector(c) - Vector(a)).length)))
        shapes.append((a, c, r, state[n]))
    colours = {k: colour(k) for k in set(state.values())}

    def draw():
        for a, c, r, k in shapes:
            fill, edge = ALPHA[k]
            overlay.capsule(a, c, r, (*colours[k], fill), (*colours[k], edge), (2.2 if k == 'editing' else 1.3) * s)
    overlay.kept(region.as_pointer(), (shapes, colours, s, overlay.smooth()), draw)


def draw_list(layout, context):
    """the assets of this armature with their state: icon, name and word (the legend of the tints)"""
    found = entries(context.edit_object)
    col = layout.column(align=True)
    col.label(text="Assets of this armature (%d)" % len(found))
    for i, e in enumerate(found):
        col.operator("bfa_rig.asset_bones", text="%s · %s" % (e["name"], WORDS[e["state"]]), icon=ICONS[e["state"]]).index = i
    if not found:
        col.label(text="None yet")


class BFA_RIG_OT_asset_bones(bpy.types.Operator):
    """Select the bones of this asset"""
    bl_idname = "bfa_rig.asset_bones"
    bl_label = "Select Asset Bones"
    bl_options = {'REGISTER'}
    index: IntProperty(options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_ARMATURE'

    def execute(self, context):
        rig = context.edit_object
        found = entries(rig)
        if not 0 <= self.index < len(found):
            return {'CANCELLED'}
        bones = found[self.index]["bones"]
        first = None
        for b in rig.data.edit_bones:
            s = b.name in bones
            b.select = b.select_head = b.select_tail = s
            first = first or (b if s else None)
        rig.data.edit_bones.active = first
        context.area.tag_redraw() if context.area else None
        return {'FINISHED'}


def register():
    bpy.utils.register_class(BFA_RIG_OT_asset_bones)


def unregister():
    bpy.utils.unregister_class(BFA_RIG_OT_asset_bones)
