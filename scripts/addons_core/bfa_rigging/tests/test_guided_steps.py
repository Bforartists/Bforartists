# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The guided steps (#7201). Guards: Back shows exactly what the step showed before, no button of a step is dead, Cancel at
any step leaves the scene as before Start, the steps write nothing before Save, and Save is one asset and one Ctrl+Z.
The clicks in the view are made by the steps' functions, because picking needs a window.

    bforartists -b --factory-startup --python-exit-code 1 --python test_guided_steps.py
"""

import builtins
import json
import os
import symtable
import sys
import types

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_test
import kit_tool as kit
from kit_tool import A, bpy, check, section
from asset_kit import P, differ, fresh, own, select_bones, shot

from bfa_rigging import tool_ui, contract as C, hint, guided_steps as W


def shown():
    """what a step shows: the answers, the words, the buttons of the guide and of the tool's menus"""
    h = hint.content(bpy.context)
    wz = W.WZ
    return dict(step=W.step(), number=W.title()[0], line=W.title()[1], template=wz.get("template"),
                joints=[None if j is None else (j["bone"], j["end"]) for j in wz["joints"]], names=list(wz["names"]),
                accepts=wz.get("accepts"), plug=wz.get("plug"), sock=sorted(wz["sock"].items()), name=wz["name"],
                contract=json.dumps(W.contract(), sort_keys=True),
                buttons=[(b["text"], b["op"], sorted(b["kwargs"].items())) for b in h["buttons"]],
                entries=[(e[0], e[1]) for e in tool_ui.step_entries() if e])


def dead():
    """the buttons of this step that cannot be run: in the guide and in the tool's menus and shelf"""
    out = []
    ids = [b["op"] for b in hint.content(bpy.context)["buttons"]] + [e[0] for e in tool_ui.step_entries() if e]
    for idname in ids:
        group, name = idname.split(".")
        if not getattr(getattr(bpy.ops, group), name).poll():
            out.append(idname)
    return sorted(set(out))


def start(template=None, **kw):
    """three own bones, Start -> (the armature, the scene before Start)"""
    fresh()
    ob = own(**kw)
    before = shot()
    bpy.ops.bfa_rig.make_asset()
    if template:
        bpy.ops.bfa_rig.guided_template(template=template)
    return ob, before


def key(action):
    return bpy.ops.bfa_rig.tool_key(action=action)


def step_to(name):
    for _i in range(20):
        if W.step() == name:
            return True
        bpy.ops.bfa_rig.guided_step(action='NEXT')
    return False


@section
def start_opens_the_steps():
    ob, before = start()
    check("Start: the steps are on, at What is it?", W.active() and W.step() == "what")
    check("Start: the guide says so", "What is it?" in hint.content(bpy.context)["title"]
          or "What is it?" in hint.content(bpy.context).get("next", ""), h=hint.content(bpy.context)["title"])
    check("what: no dead button", not dead(), dead=dead())
    check("what: no Back, no Next", not [b for b in hint.content(bpy.context)["buttons"]
                                         if b["op"] == "bfa_rig.guided_step"])
    check("Start writes nothing", differ(before, shot()) == [], diff=differ(before, shot()))


@section
def forward_and_back():
    for template in W.ORDER:
        ob, before = start(template)
        seen = [shown()]
        for _i in range(20):
            check("%s, %s %d: no dead button" % (template, W.step(), W.WZ["step"]), not dead(), dead=dead())
            if W.step() == "name":
                break
            if W.step() == "bend" and W.WZ["joints"][W.bend_index()] is None:
                opts = W.places()
                W.set_joint(W.bend_index(), opts[-1][0], opts[-1][1])
                seen[-1] = shown()
            bpy.ops.bfa_rig.guided_step(action='NEXT')
            seen.append(shown())
        check("%s: reaches the name step" % template, W.step() == "name", step=W.step())
        steps = [s["step"] for s in seen]
        check("%s: one screen per joint, then attach and name" % template,
              steps == ["bend"] * len(W.WZ["joints"]) + ["attach", "name"], steps=steps)
        for k in range(len(seen) - 2, -1, -1):
            bpy.ops.bfa_rig.guided_step(action='BACK')
            now = shown()
            changed = [n for n in now if now[n] != seen[k][n]]
            check("%s: Back to screen %d shows what it showed" % (template, k + 1), not changed, changed=changed,
                  was={n: seen[k][n] for n in changed}, now={n: now[n] for n in changed})
        bpy.ops.bfa_rig.guided_step(action='BACK')
        check("%s: Back from the first bend asks What is it?" % template, W.step() == "what")
        check("%s: nothing was written" % template, differ(before, shot()) == [], diff=differ(before, shot()))


@section
def cancel_at_every_step():
    """Leave, then Cancel in the details: the scene as before Start"""
    for k in range(7):
        ob, before = start()
        if k:
            bpy.ops.bfa_rig.guided_template(template="arm")
        for _i in range(k - 1):
            bpy.ops.bfa_rig.guided_step(action='NEXT')
        at = W.step()
        bpy.ops.bfa_rig.guided_leave()
        check("leave at %s %d: the details, the steps off" % (at, k), P.active() and not W.active())
        bpy.ops.bfa_rig.asset_cancel()
        check("Cancel after %s %d: the scene as before Start" % (at, k), differ(before, shot()) == [],
              diff=differ(before, shot()))


@section
def keys():
    ob, before = start("arm")
    key('ENTER')
    check("Enter: Next", W.WZ["step"] == 2, step=W.WZ["step"])
    key('BACK')
    check("Backspace: Back", W.WZ["step"] == 1)
    key('ENTER')
    key('UNDO')
    check("Ctrl+Z: Back", W.WZ["step"] == 1)
    check("Redo does nothing to the steps", key('REDO') == {'FINISHED'} and W.WZ["step"] == 1)
    key('ESC')
    check("Esc: leaves the steps, the details open", not W.active() and P.active())
    key('ESC')
    check("Esc again: Cancel", not P.active() and differ(before, shot()) == [], diff=differ(before, shot()))


@section
def bends_and_attach():
    ob, _before = start("chain")
    n = len(W.WZ["joints"])
    bpy.ops.bfa_rig.guided_bends(delta=1)
    check("More Bends: one more", len(W.WZ["joints"]) == n + 1)
    bpy.ops.bfa_rig.guided_bends(delta=-1)
    check("Less Bends: as before", len(W.WZ["joints"]) == n)
    check("to the attach step", step_to("attach"))
    at = W.socket_index()
    had = at in W.WZ["sock"]
    bpy.context.window_manager.bfa_rig_wiz_socket = not had
    check("sidebar switch: the socket is toggled", (at in W.WZ["sock"]) != had)
    bpy.ops.bfa_rig.guided_socket(index=at)
    check("the button toggles it back", (at in W.WZ["sock"]) == had)
    bpy.context.window_manager.bfa_rig_wiz_accepts = "tail_root"
    check("plugs into: a tail socket", W.contract()["plug"]["accepts"] == ["tail_root"], plug=W.contract()["plug"])


@section
def skip_goes_to_attach():
    start("arm")
    bpy.ops.bfa_rig.guided_step(action='SKIP')
    check("Skip: the attach step", W.step() == "attach", step=W.step())


@section
def save_from_the_last_step():
    ob, _before = start("chain")
    step_to("name")
    bpy.context.window_manager.bfa_rig_wiz_name = "Tentacle"
    check("Enter on the name step saves", key('ENTER') == {'FINISHED'} and not W.active())
    rig = bpy.context.edit_object
    check("the armature is the asset, under its own name", rig.name == "Own" and rig.asset_data is not None,
          got=rig.name)
    c = C.read(rig)
    check("the contract has the name and the joints", c["name"] == "Tentacle" and len(c["variants"][0]["joints"]) >= 3,
          c=c["name"])
    check("the details stay open", P.active())
    bpy.ops.bfa_rig.asset_done()
    for _i in range(8):          # Done, then the save
        if bpy.data.objects["Own"].asset_data is None:
            break
        kit.step()
    check("Ctrl+Z takes the save back", bpy.data.objects["Own"].asset_data is None)


@section
def saved_without_a_name():
    start("arm")
    step_to("name")
    bpy.ops.bfa_rig.guided_save()
    check("no name typed: armature and template", C.read(bpy.context.edit_object)["name"] == "Own Arm",
          got=C.read(bpy.context.edit_object)["name"])


@section
def some_bones():
    fresh()
    own(extra=(("other", (0, 0, 0), (0, 0, 0.3)), ("other2", (0, 0, 0.3), (0, 0, 0.6))))
    select_bones(["a", "b", "c"])
    before = shot()
    bpy.ops.bfa_rig.make_asset()
    check("selected bones: the steps are about them", W.WZ.get("subset") == {"a", "b", "c"}, subset=W.WZ.get("subset"))
    bpy.ops.bfa_rig.guided_leave()
    used = {j["bone"] for j in P.PE["c"]["variants"][0]["joints"]}
    check("left at once: the first guess is made of the selected bones", used and used <= {"a", "b", "c"}, used=used)
    bpy.ops.bfa_rig.asset_cancel()
    check("Cancel: as before", differ(before, shot()) == [], diff=differ(before, shot()))


@section
def a_saved_asset_again():
    """Edit Asset opens the saved answers; Start asks again and writes nothing until Save"""
    start("chain")
    step_to("name")
    bpy.context.window_manager.bfa_rig_wiz_name = "Tentacle"
    bpy.ops.bfa_rig.guided_save()
    bpy.ops.bfa_rig.asset_done()
    stored = C.read(bpy.context.edit_object)
    bpy.ops.bfa_rig.asset_edit()
    check("Edit Asset: the saved answers", P.active() and P.PE["c"]["name"] == "Tentacle")
    bpy.ops.bfa_rig.asset_cancel()
    bpy.ops.bfa_rig.make_asset()
    check("Start: the steps", W.active() and not P.active())
    bpy.ops.bfa_rig.guided_leave()
    bpy.ops.bfa_rig.asset_cancel()
    check("left and cancelled: the saved answers are kept", C.read(bpy.context.edit_object) == stored)


@section
def an_asset_already_is_said():
    """Save after Start replaces the joints of an asset: the guide says so before the first answer and at the save"""
    start("chain")
    step_to("name")
    check("bones that are no asset: nothing to warn of", not W.again_words(), words=W.again_words())
    bpy.context.window_manager.bfa_rig_wiz_name = "Tentacle"
    bpy.ops.bfa_rig.guided_save()
    bpy.ops.bfa_rig.asset_done()
    bpy.ops.bfa_rig.make_asset()
    check("What is it?: the guide names the asset", "Tentacle" in (hint.content(bpy.context)["alert"] or ""),
          alert=hint.content(bpy.context)["alert"])
    bpy.ops.bfa_rig.guided_template(template="chain")
    check("the bends: not said again", not W.again_words())
    step_to("name")
    check("the save step: said again", "Tentacle" in (hint.content(bpy.context)["alert"] or ""))


@section
def undo_of_a_bone_edit():
    """Ctrl+Z is Back in the steps, but a bone moved or deleted by hand meanwhile comes back first"""
    start("chain")
    bpy.ops.bfa_rig.guided_step(action='NEXT')
    at = W.WZ["step"]
    bone = bpy.context.edit_object.data.edit_bones["c"]
    bone.tail.x += 0.1
    check("a moved bone: Ctrl+Z goes to the program's undo", key('UNDO') == {'PASS_THROUGH'} and W.WZ["step"] == at,
          step=W.WZ["step"])
    check("a moved bone: Backspace is still Back", key('BACK') == {'FINISHED'} and W.WZ["step"] == at - 1)
    bone.tail.x -= 0.1
    bpy.ops.bfa_rig.guided_step(action='NEXT')
    check("the bone back in its place: Ctrl+Z is Back", key('UNDO') == {'FINISHED'} and W.WZ["step"] == at - 1)


@section
def a_bone_deleted_during_the_steps():
    """the joint of a bend whose bone is gone counts as not set: the step can be drawn and asks again"""
    ob, _before = start("chain")
    bones = ob.data.edit_bones
    for b in list(bones):
        bones.remove(b)
    ob.update_from_editmode()
    try:
        words = W.title()[1]
        r = bpy.ops.bfa_rig.guided_step(action='NEXT')
    except Exception as ex:
        words, r = repr(ex), None
    check("a deleted bone: the bend asks for its joint", r == {'CANCELLED'} and W.asked_joint() is None, words=words)


@section
def templates_have_their_own_tooltips():
    """a narrow tool shelf shows the icons alone"""
    tips = [W.BFA_RIG_OT_guided_template.description(bpy.context, types.SimpleNamespace(template=t)) for t in W.ORDER]
    check("each template says which it is", len(set(tips)) == len(W.ORDER), tips=tips)


@section
def the_first_guess():
    """on a chain of three bones there is one place for each joint of an arm"""
    start("arm")
    got = [(j["bone"], j["end"]) for j in W.WZ["joints"]]
    check("arm: shoulder, elbow, wrist and tip on the ends of the three bones",
          got == [("a", "head"), ("a", "tail"), ("b", "tail"), ("c", "tail")], got=got)


@section
def left_at_once_beside_a_longer_chain():
    """the longest chain of the armature is not the one selected"""
    fresh()
    own(extra=(("other", (0, 0, 0), (0, 0, 2.0)), ("other2", (0, 0, 2.0), (0, 0.3, 4.0))))
    bpy.context.edit_object.data.edit_bones["other2"].parent = bpy.context.edit_object.data.edit_bones["other"]
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.make_asset()
    bpy.ops.bfa_rig.guided_leave()
    used = {j["bone"] for j in P.PE["c"]["variants"][0]["joints"]}
    check("left at once: the selected bones, not the longest chain", used and used <= {"a", "b", "c"}, used=used)


@section
def bends_keep_the_plug_and_the_sockets():
    """one bend more or fewer moves the numbers of the joints: plug and sockets stay on their joints"""
    start("chain")

    def on():
        joints = W.WZ["joints"]
        return joints[W.WZ["plug"]], [joints[i] for i in sorted(W.WZ["sock"])]

    W.WZ["plug"], W.WZ["sock"] = 2, {3: "other"}
    was = on()
    W.set_joint(W.bend_index(), "a", "head")
    bpy.ops.bfa_rig.guided_bends(delta=1)
    check("More Bends: plug and socket on their joints", on() == was and W.WZ["plug"] == 3, was=was, now=on())
    bpy.ops.bfa_rig.guided_bends(delta=-1)
    check("Less Bends: plug and socket on their joints", on() == was and W.WZ["plug"] == 2, was=was, now=on())


@section
def unsaved_changes_are_not_published_from_the_steps():
    """Save to Library while the steps are open on a saved asset with a bone moved since"""
    start("chain")
    step_to("name")
    bpy.ops.bfa_rig.guided_save()
    bpy.ops.bfa_rig.asset_done()
    bpy.context.edit_object.data.edit_bones["c"].tail.x += 0.1
    bpy.ops.bfa_rig.make_asset()
    folder = os.path.join(bpy.app.tempdir, "steps_library")
    bpy.context.window_manager.bfa_rig_library_folder = folder
    ok, msg = P.save_to_library(bpy.context)
    check("a changed asset with the steps open: said, nothing written", W.active() and not ok
          and "unsaved changes" in msg and not os.path.exists(folder), msg=msg)


@section
def armature_gone():
    ob, _before = start("arm")
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.objects.remove(ob)
    own(name="Other")          # the tool notices once an armature is edited again
    kit.tool().sync(force=True)
    check("armature removed during the steps: they end", not W.active(), wz=W.WZ.get("rig"))


@section
def no_name_is_missing():
    """the clicks and the hover of the steps run only in a window, where a module left unimported would first show"""
    root = os.path.dirname(os.path.abspath(W.__file__))
    missing = []
    for f in sorted(os.listdir(root)):
        if not f.endswith(".py"):
            continue
        with open(os.path.join(root, f), encoding="utf-8") as fh:
            top = symtable.symtable(fh.read(), f, "exec")
        have = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
        scopes = [top]
        while scopes:
            t = scopes.pop()
            scopes += t.get_children()
            missing += [(f, t.get_name(), s.get_name()) for s in t.get_symbols()
                        if s.is_referenced() and (s.is_global() or t is top) and s.get_name() not in have
                        and not hasattr(builtins, s.get_name()) and not s.get_name().startswith((".", "__"))]
    check("every name the modules use is defined", not missing, missing=missing)


kit_test.main("test_guided_steps")
