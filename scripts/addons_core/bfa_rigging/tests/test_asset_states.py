# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Make Armature Asset: the details and the saved states (#7201). Guards: the asset states say the truth after saving,
editing, undoing a change and reloading; saving twice gives one asset; a save that fails, or a name taken by somebody
else, loses nothing; saving never renames or changes the artist's own armature.

    bforartists -b --factory-startup --python-exit-code 1 --python test_asset_states.py
"""

import os
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_test
import kit_tool as kit
from kit_tool import A, bpy, check, section
from asset_kit import OTHER, P, W, details, entries, fresh, own, save, select_bones, states

from bfa_rigging import testdrop


def only_states(rig=None):
    return [s for _n, s, _b in entries(rig)]


def assets():
    return [o for o in bpy.data.objects if o.asset_data]


@section
def start_and_armature_gone():
    fresh()
    ob = own()
    r = bpy.ops.bfa_rig.make_asset()
    check("make asset opens the details or the steps", (W.active() or P.active())
          and bpy.context.mode == 'EDIT_ARMATURE' and kit.tool().tool_on(bpy.context), ret=list(r))
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.objects.remove(ob)
    bpy.context.view_layer.objects.active = None
    other = kit.new_armature()
    check("armature gone: nothing of it goes on", not W.active() and not P.active()
          and A.ADJ.get("rig") == other.name, adj=A.ADJ.get("rig"))


@section
def whole_states():
    fresh()
    own()
    check("nothing yet", entries() == [], got=entries())
    details()
    check("open: editing", only_states() == ["editing"], got=entries())
    save()
    check("whole armature saved", only_states() == ["saved"], got=entries())
    b = bpy.context.edit_object.data.edit_bones["c"]
    b.tail.x += 0.05
    check("moved: changed", only_states() == ["changed"], got=entries())
    b.tail.x -= 0.05
    check("moved back: saved", only_states() == ["saved"], got=entries())
    b.roll = 0.7
    check("only the roll changed: changed", only_states() == ["changed"], got=entries())
    b.roll = 0.0


@section
def subset_states():
    fresh()
    own(extra=OTHER)
    details()
    r = save("Limb")
    rig = bpy.context.edit_object
    check("some bones saved, on the source again", rig is not None and rig.name ==
          "Own" and only_states() == ["saved"], ret=r, got=entries(), rig=rig and rig.name)
    asset = assets()[0]
    select_bones(["a"])
    e = states.selected_entry(bpy.context)
    check("a bone of it: Edit Asset", e is not None and not e["whole"], e=e and e["name"])
    select_bones(["a", "other"])
    check("a bone beside it too: no Edit Asset", states.selected_entry(bpy.context) is None)
    select_bones(["other"])
    check("a bone of none: Edit Asset cannot run on another asset", not bpy.ops.bfa_rig.asset_edit.poll()
          or states.selected_entry(bpy.context) is not None, poll=bpy.ops.bfa_rig.asset_edit.poll())
    check("the armature keeps its name, the asset gets the one typed", rig.name ==
          "Own" and asset.name == "Limb", rig=rig.name, asset=asset.name)
    path = os.path.join(kit.TMP, "states.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    check("after reload: saved", only_states(bpy.data.objects["Own"]) == [
          "saved"], got=entries(bpy.data.objects["Own"]))
    rig = bpy.data.objects["Own"]
    bpy.context.view_layer.objects.active = rig
    if rig.mode != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')
    kit.tool().activate(bpy.context, kit.tool().MAKE_ID)
    asset = assets()[0]
    asset.asset_clear()
    check("asset mark cleared by hand: not 'saved'", only_states() != ["saved"], got=entries())
    asset.asset_mark()
    asset.asset_data.tags.new("bfa_rig_part")
    bpy.data.objects.remove(asset)
    check("asset deleted by hand: not 'saved'", only_states() != ["saved"], got=entries())


def source_of(name="Own"):
    """the artist's armature: bones with parents, ends and roll"""
    ob = bpy.data.objects[name]
    if ob.mode == 'EDIT':
        ob.update_from_editmode()
    return [(b.name, b.parent.name if b.parent else None, b.use_connect, b.use_deform,
             tuple(round(x, 6) for row in b.matrix_local for x in row), round(b.length, 6)) for b in ob.data.bones]


@section
def source_stays():
    """save, edit the details, save again: the armature the asset was made from is as it was"""
    fresh()
    own(extra=OTHER)
    bpy.context.edit_object.update_from_editmode()
    was = source_of()
    details()
    save("Limb")
    check("first save: the source armature is as it was", source_of() == was and bpy.context.edit_object.name == "Own")
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    check("the details open again", P.active())
    save("Limb")
    check("second save: the source armature is as it was", source_of() == was and bpy.context.edit_object.name == "Own")
    check("second save: one asset", [o.name for o in assets()] == ["Limb"], assets=[o.name for o in assets()])


@section
def rename_and_resave():
    fresh()
    own(extra=OTHER)
    details()
    save("Limb")
    old = assets()[0]
    old.name = "Kept by me"
    arm = bpy.data.armatures.new("X")          # an unrelated armature asset takes the old name
    was = states.records(bpy.context.edit_object)[0]["target"]
    mine = bpy.data.objects.new(was, arm)
    bpy.context.scene.collection.objects.link(mine)
    mine.asset_mark()
    mine["precious"] = 1
    check("another asset has the name now", mine.name == was, got=mine.name)
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save("Limb")
    check("saving again does not delete an armature that is not its copy", any(
        "precious" in o for o in bpy.data.objects), objects=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])


@section
def resave_twice():
    fresh()
    own(extra=OTHER)
    details()
    save("Limb")
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save("Limb")
    arms = [o.name for o in assets()]
    check("saved twice: one asset", arms == ["Limb"], arms=arms, got=entries())
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    save("Limb two")
    check("renamed and saved: state", only_states() == ["saved"], got=entries(), arms=[o.name for o in assets()])


@section
def failed_resave():
    """the copy cannot be saved: the asset saved before must still be there"""
    fresh()
    own(extra=OTHER)
    details()
    save("Limb")
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    real = P._mark_dropped_copy
    P._mark_dropped_copy = lambda *a: (False, ["test: refused"])
    try:
        P.mark_as_part(bpy.context)
    finally:
        P._mark_dropped_copy = real
    check("a save that fails keeps the asset saved before", bool(assets()),
          arms=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])


@section
def reparent_and_modes():
    fresh()
    own(extra=OTHER)
    details()
    save("Limb")
    rig = bpy.context.edit_object
    for _ in range(5):
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.mode_set(mode='EDIT')
    check("in and out of Edit Mode: still saved", only_states() == ["saved"], got=entries())
    bpy.ops.object.mode_set(mode='OBJECT')
    check("read in Object Mode: saved", only_states(rig) == ["saved"], got=entries(rig))
    bpy.ops.object.mode_set(mode='EDIT')
    b = rig.data.edit_bones["c"]
    b.use_connect = False
    b.parent = None
    check("parent taken away: changed", only_states() == ["changed"], got=entries())


@section
def draft_only():
    """a draft of some bones is not the contract of the whole armature"""
    fresh()
    own(extra=OTHER)
    details()
    bpy.ops.bfa_rig.asset_done()
    select_bones(["other"])
    check("draft kept, a bone of none: Edit Asset off", only_states() == [
          "changed"] and not bpy.ops.bfa_rig.asset_edit.poll(), got=entries(), poll=bpy.ops.bfa_rig.asset_edit.poll())
    select_bones(["a"])
    bpy.ops.bfa_rig.asset_edit()
    check("a bone of it opens the draft on its bones", P.active()
          and P.PE["subset"] == {"a", "b", "c"}, subset=P.active() and P.PE["subset"])


@section
def renamed_bone():
    fresh()
    own(extra=OTHER)
    details()
    save("Limb")
    bpy.context.edit_object.data.edit_bones["b"].name = "elbow"
    select_bones(["a"])
    e = states.selected_entry(bpy.context)
    bpy.ops.bfa_rig.asset_edit()
    lost = [j for j in P.PE["c"]["variants"][0]["joints"] if j["bone"]
            not in bpy.context.edit_object.data.bones] if P.active() else None
    check("a renamed bone: said, no error", e is not None and e["state"]
          == "changed", lost=lost, err=P.validate()[0] if P.active() else None)


@section
def many_assets():
    fresh()
    own()
    rig = bpy.context.edit_object
    for n in (1, 10, 40):
        rig.data.pop(states.KEY, None)
        for i in range(n):
            names = []
            for k in range(6):
                nm = "x%d_%d" % (i, k)
                e = rig.data.edit_bones.get(nm) or rig.data.edit_bones.new(nm)
                e.head, e.tail = (i * 0.1, 0, k * 0.1), (i * 0.1, 0, k * 0.1 + 0.1)
                names.append(nm)
            c = states.C.new_contract("A%d" % i)
            c["variants"][0]["joints"] = [dict(id="j%d" % k, label="J", bone=names[k], end="head") for k in range(6)]
            o = bpy.data.objects.new("A%d_%d" % (n, i), bpy.data.armatures.new("A"))
            o.asset_mark()
            states.note_saved(rig, names, c, o.name)
        check("%d assets on record, all saved" % n, only_states(rig) == ["saved"] * n)


@section
def tints():
    """the colour of each state, and the stronger one where assets share a bone"""
    from bfa_rigging import overlay
    theme = bpy.context.preferences.themes[0]
    of = theme.user_interface.wcol_state
    check("theme colours: saved, changed, editing", [states.colour(k) for k in ("saved", "changed", "editing")] == [
        tuple(of.inner_anim)[:3], tuple(of.inner_key)[:3], tuple(theme.view_3d.object_active)[:3]])
    fresh()
    ob = own(extra=OTHER)
    details()
    save("Limb")
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()
    P.PE["subset"] = {"b", "other"}          # being edited now: shares the bone b with the saved asset
    drawn = []
    real = overlay.project, overlay.kept
    overlay.project, overlay.kept = lambda _r, _v, p: (p.x * 100, p.z * 100), lambda _k, what, _d: drawn.append(what[0])
    try:
        states.draw_tints(bpy.context, ob, None, ob)
    finally:
        overlay.project, overlay.kept = real
    at = {round(a[0]): k for a, _c, _r, k in drawn[0]} if drawn else {}
    want = {round(ob.data.edit_bones[n].head.x * 100): k for n, k in
            (("a", "saved"), ("b", "editing"), ("c", "saved"), ("other", "editing"))}
    check("each bone once, in its strongest state", at == want and len(drawn[0]) == 4, got=at, want=want)
    P.end_session(bpy.context, quiet=True)


@section
def buttons_only_in_the_tool_header():
    from types import SimpleNamespace
    from bfa_rigging import tool_ui
    fresh()
    own()
    asked = []
    layout = SimpleNamespace(row=lambda **_k: asked.append("row"))
    for place in ('UI', 'WINDOW'):          # the sidebar's Tool tab, the Properties editor
        tool_ui.draw_make_settings(layout, SimpleNamespace(
            region=SimpleNamespace(type=place, width=300), preferences=bpy.context.preferences))
    check("the Make tool's settings draw nothing outside the tool header", not asked)


@section
def details_and_guide():
    """the guide and the operators say what the selected bones are, and what the open details offer"""
    from bfa_rigging import tool_ui, hint
    fresh()
    own(extra=OTHER)
    h = hint.content(bpy.context)
    check(
        "guide, bones selected: Start",
        h["next"] == "Start" and [
            b["text"] for b in h["buttons"]] == [
            "Start",
            "Edit Asset"],
        got=(
            h["title"],
            h["next"]))
    select_bones([])
    h = hint.content(bpy.context)
    check("guide, nothing selected: said, Start off", h["next"].startswith(
        "Select the bones") and not h["buttons"][0]["enabled"])
    check("nothing selected: Start refused", not bpy.ops.bfa_rig.make_asset.poll())
    select_bones(["a", "b", "c"])
    details()
    h = hint.content(bpy.context)
    names = [b["op"] for b in h["buttons"]]
    check(
        "guide of the details: Save Asset, Test Drop, Done, Cancel",
        names == [
            "bfa_rig.asset_mark",
            "bfa_rig.asset_test",
            "bfa_rig.asset_done",
            "bfa_rig.asset_cancel"],
        got=names)
    shown = [e[0] for e in tool_ui.entries(bpy.context) if e]
    check("details: the joint's own operators are offered",
          {"bfa_rig.asset_plug", "bfa_rig.asset_socket_here", "bfa_rig.asset_remove_joint"} <= set(shown), got=shown)
    P.PE["sel"] = None
    shown = [e[0] for e in tool_ui.entries(bpy.context) if e]
    check("nothing picked: they collapse",
          not {"bfa_rig.asset_plug", "bfa_rig.asset_remove_joint"} & set(shown), got=shown)
    missing = [op for op, *_ in [(e[0],) for e in tool_ui.entries(bpy.context) if e]
               if not hasattr(bpy.types, _cls(op))]
    check("every offered operator exists", not missing, missing=missing)


def _cls(idname):
    module, name = idname.split(".")
    return "%s_OT_%s" % (module.upper(), name)


@section
def left_by_another_tool():
    """a test left by another tool, then another file with an armature of the same name"""
    testdrop.drop_again = lambda context: None          # the drop itself needs a window
    fresh()
    own()
    details()
    path = os.path.join(tempfile.mkdtemp(dir=bpy.app.tempdir), "other.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    if not P.active():
        details()
    P.PE["c"]["name"] = "Asset of file one"
    bpy.ops.bfa_rig.asset_test()
    testdrop.end(bpy.context, reopen=False)
    check("left by another tool: kept for later", bool(testdrop.LATER))
    bpy.ops.wm.open_mainfile(filepath=path)
    check("another file: nothing of the last file is reopened", not testdrop.LATER, later=testdrop.LATER.get("name"))


kit.main("test_asset_states")
