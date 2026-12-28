# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the words of the guide at the bottom of the viewport, one guide per tool. One row says what is being made, where one is and what comes next; a second small line
holds a question or a warning; the lines (lit for what is under the cursor) and the legend open above the guide on hover. Buttons carry the icons their operators have in the
tool settings. Build Rig from Assets speaks of the rig, assets, drops, waiting, Build. Make Armature Asset speaks of the new asset, steps, joints, Save. Neither uses the other's
words."""
from . import adjust as A
from . import contract as C
from . import mirror
from . import partedit as P
from . import testdrop
from . import wizard as W



def ctrl_words(context):
    """BFA #7405: what holding Ctrl does during a drag: the opposite of the Snap toggle"""
    return "Ctrl: snap off" if context.scene.bfa_rig_snap else "Ctrl: snap"


def keys_drag(context):
    return "Drag a handle to move a joint (Shift: fine, %s, G: move the selected)" % ctrl_words(context)


def button(text, op, icon, primary=False, enabled=True, wide="", down=False, **kwargs):
    """`wide`: the longest caption this button gets, its room is kept (overlay.button_widths). `down`: drawn pressed in, the default of the moment"""
    return dict(text=text, op=op, icon=icon, primary=primary, enabled=enabled, wide=wide, down=down, kwargs=kwargs)


def plural(n, word="asset"):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def build_text():
    n, changed = len(A.pending_new()), [p for p in A.parts() if A.changed(p)]
    if not n:
        return "Apply"
    total = n + len(changed)
    return "Build %d" % total if total > 1 else "Build"


def cancel_text():
    return "Cancel All" if len(A.pending()) > 1 else "Cancel"


def held_buttons():
    """BFA #7405: the buttons the guide keeps room for in every state of a rig with assets on it, so that Remove stands where it stood when Build and Cancel leave the row"""
    return [button("Build 2", "bfa_rig.adjust_apply", 'CHECKMARK'), button("Cancel All", "bfa_rig.adjust_cancel", 'X'), button("Remove", "bfa_rig.asset_remove", 'TRASH')]


def back_button():
    return button("Back to Make Asset", "bfa_rig.test_back", 'LOOP_BACK', True)


def confirm_buttons():
    if A.ADJ.get("ask_parent"):
        return [button("Replace", "bfa_rig.adjust_apply", 'CHECKMARK', True, parents='REPLACE'), button("Keep", "bfa_rig.adjust_apply", 'PINNED', parents='KEEP'),
                button("Cancel", "bfa_rig.adjust_cancel", 'X', wide="Cancel All")]          # BFA #7405: here nothing is given up
    out = []
    if A.pending():
        from . import flat_ui
        out.append(button(build_text(), "bfa_rig.adjust_apply", 'CHECKMARK', True, flat_ui.blocked() is None, wide="Build 2", parents='ASK'))
        out.append(button(cancel_text(), "bfa_rig.adjust_cancel", 'X', wide="Cancel All"))
    return out


def legend():
    from . import overlay
    seen = []
    for p in A.parts():
        asked = overlay.asked_of(p)
        for n in p["joint_names"] + p["sock_names"]:
            k = overlay.kind_of(p, n, asked)
            if k not in seen:
                seen.append(k)
    return [k for k in overlay.KINDS if k in seen]


def said(name, state, next="", attach="", short="", alert="", **more):
    """BFA #7405: the guide's words in their parts, so that a narrow view can give them up in a fixed order (overlay.compose): what is being made, where one is, what a waiting
    limb is attached to, what comes next (`short`: the same in fewer words) and, on a line of its own, a question or a warning (`alert`)"""
    title = (("%s: %s" % (name, state)) if state else name) + (" - %s" % attach if attach else "")
    return dict(dict(title=title, name=name, state=state, attach=attach, next=next, short=short, alert=alert, lines=[], buttons=[], legend=[]), **more)


def _session(context):
    from . import editor, flat_ui
    parts = A.parts()
    p = A.current()
    new = A.pending_new()
    test = testdrop.info(context.edit_object)          # BFA #7405: a Test Drop of Make Armature Asset is said as that, in every state
    what = "Testing asset '%s'" % test["name"] if test else "Rig '%s'" % context.edit_object.name
    if test and not parts:
        return said(what, "drop it, adjust, Build to see it", buttons=[back_button(), button("Test Drop", "bfa_rig.test_again", 'PLAY')], legend=legend(), room=14)
    if not parts:
        return said(what, "no assets on it yet", "Drag an asset from the shelf onto your model", short="Drag one from the shelf onto your model", buttons=confirm_buttons(),
                    legend=legend())
    if A.ADJ.get("ask_parent"):
        from .adjust_ui import parent_line
        return said(what, "before it is built", parent_line(), question=True, buttons=confirm_buttons(), hold=held_buttons())
    why = flat_ui.blocked()
    if new:
        state = "%s waiting" % plural(len(new))
    elif A.pending():
        state = "adjusting %s" % (", ".join(x["label"] for x in parts if A.changed(x)) or p["label"])
    else:
        state = "%s built" % plural(len(parts))
    out = said(what, state, buttons=confirm_buttons(), legend=legend(), hold=held_buttons())
    if why:
        out.update(next=why, question=True)
    elif new:
        out.update(next="Drag another asset, adjust handles, or Build", short="Drag more, adjust, or Build")
        m = p.get("model") if p is not None else None
        if m is not None and m.get("apart") and not set(m["apart"]) & set(m["chosen"]):          # BFA #7394 - said, not left out silently
            out["alert"] = flat_ui.APART[0].upper() + flat_ui.APART[1:]
        elif p is not None and p.get("bias_note"):
            out["alert"] = "Check the joints of %s, then Build (%s)" % (p["label"], p["bias_note"])
        else:
            # BFA #7405: a flat body's pieces no asset holds do not follow the rig; and what Mirror did where the model stands beside the armature's middle
            out["alert"] = flat_ui.loose_words() or (p.get("mirror_note", "") if p is not None else "")
    elif A.pending():
        out.update(next="Drag more handles, then Apply")
    elif p is not None:
        out.update(next="Drag another asset, or a handle of %s to adjust it" % p["label"], short="Drag another asset, or a handle")
    else:
        out.update(next="Drag another asset, or click one to work on it", short="Drag another asset, or click one")
    lines = out["lines"]
    where = A.attached_words(p)          # BFA #7405: the link to a socket is said, not only drawn
    if where and not why:
        out["attach"] = where
        out["title"] += " - %s" % where
    if not why and p is not None and p["kind"] == "new" and p.get("guess_kind") == "default":          # BFA #7405: never silently the asset's own shape
        out.update(alert="No limb found here: place the joints. " + ("Build binds the mesh" if p.get("skin") else "Build makes bones only"))
    lines.append(('handle', keys_drag(context)))
    if p is not None and p.get("model") is not None:
        m = p["model"]
        shift = "" if m.get("spine") else " Shift+click: next segment."
        lines.append(('piece', "Click a piece to take it out or in." + shift))
        if not why:
            lines.append((None, flat_ui.legend()))
    elif p is not None and p["kind"] == "new" and len(p.get("objs", {})) >= 2:
        lines.append(('object', "Click an object to leave it out of the parenting, or take it in"))
    if new and p is not None:
        lines.append((None, "%s. Change it under Options, at the right of the tool settings" % ("Build binds the mesh with weights" if p.get("skin") else "Build parents the pieces, no weights")))
    if p is not None and p["kind"] == "new" and p.get("side") in ("L", "R") and mirror.on() and mirror.twin_of(p) is None:
        lines.append((None, "%s has no other side: Mirror to Other Side adds one" % p["label"]))          # BFA #7405: only what was made as a pair follows as one
    if len(parts) > 1:
        over = editor.STATE.get("hover") or (None, None)          # BFA #7405: a single click never switches
        to = A.part(over[1]) if over[0] == 'other' and over[1] != A.ADJ.get("sel") else None
        lines.append(('other', "Double-click to switch to %s" % to["label"] if to is not None else "Double-click another asset to switch to it"))
    keys = []
    if p is not None:
        keys.append("X: remove %s" % p["label"])
    if p is not None and p["kind"] == "new" and len(p["joint_names"]) > 1:
        keys.append("F: flip root end")
    if A.pending():
        keys.append("Enter: %s" % build_text().split()[0])
    lines.append((None, "   ".join(keys)))
    if p is not None:
        out["buttons"].append(button("Remove", "bfa_rig.asset_remove", 'TRASH'))
    if test:
        out["buttons"].insert(0, back_button())
        if not why:
            out.update(next="Adjust, Build to see it", short="Build to see it")
    return out


def _wizard(context):
    number, line = W.title()
    st = W.step()
    name = (W.WZ.get("name") or "").strip()
    what = "New asset" + (" '%s'" % name if name else " from %s" % W.WZ["rig"])
    short = dict(what="What is it?", bend="Click where it bends", attach="Click the joint it attaches at", name="Name it, then Save (Enter)")[st]
    kept = " (your steps were kept)" if W.WZ.get("kept") else ""          # BFA #7405: a drag from the shelf had switched to the build tool
    out = said(what, number.lower() + kept, line, short=short, steps=True, room=14)          # BFA #7405 (review): what to do matters more here than the name
    b = out["buttons"]
    if st == "what":
        out.update(next=line + " Click a picture above, or Esc to leave", short="What is it? Click a picture, or Esc")
    else:
        if st == "bend":          # BFA #7405 (review): before Back, so that Back, Next and Skip stand where the next step has them
            b.append(button("Less Bends", "bfa_rig.wizard_bends", 'REMOVE', delta=-1))
            b.append(button("More Bends", "bfa_rig.wizard_bends", 'ADD', delta=1))
        b.append(button("Back", "bfa_rig.wizard_step", 'TRIA_LEFT', action='BACK'))
        if st == "name":
            b.append(button("Save Asset", "bfa_rig.wizard_save", 'ASSET_MANAGER', True))
            b.append(button("Capture Picture", "bfa_rig.picture_capture", 'MAKE_SCREENSHOT'))
            b.append(button("Load Picture", "bfa_rig.picture_load", 'FILE_FOLDER'))
        else:
            b.append(button("Next", "bfa_rig.wizard_step", 'TRIA_RIGHT', True, action='NEXT'))
            b.append(button("Skip", "bfa_rig.wizard_step", 'FORWARD', action='SKIP'))
        if st == "bend":
            out["lines"] = [('asset', "Click a bone end. Enter: Next   Backspace: Back   Esc: leave")]
        elif st == "attach":
            out["lines"] = [('handle', "Click a joint: the asset attaches there. Shift+click: something plugs in there")]
            out["legend"] = ['plug', 'socket']
        else:
            out["lines"] = [(None, "The name and the picture are in the sidebar too. Enter: Save Asset")]
    b.append(button("Leave", "bfa_rig.wizard_leave", 'X'))
    out["alert"] = W.limb_warning()
    return out


def _partedit(context):
    ro = P.PE.get("readonly")
    out = said("Asset '%s'" % P.PE["c"]["name"], "details" + (" (kept)" if P.PE.get("kept") else ""), "Click a bone end to add a joint, then Save Asset", room=14,
               short="Click a bone end, then Save",
               lines=[(None, "The list of joints and sockets is in the sidebar, tab Rig"), (None, "Enter: Done   Esc: Cancel   X: remove the selected joint")])
    if ro:
        out.update(next="A shipped asset: Duplicate it to change it", short="")
        out["buttons"] = [button("Duplicate to Edit", "bfa_rig.part_duplicate", 'DUPLICATE', True), button("Close", "bfa_rig.part_cancel", 'X')]
    else:
        out["buttons"] = [button("Save Asset", "bfa_rig.part_mark", 'ASSET_MANAGER', True), button("Test Drop", "bfa_rig.part_test", 'PLAY'),
                          button("Done", "bfa_rig.part_done", 'CHECKMARK'), button("Cancel", "bfa_rig.part_cancel", 'X')]
    return out


def state_legend(context):
    """BFA #7405: the tints of the assets' bones, shown under the guide's words while it is pointed at"""
    from . import entry, states
    if not entry.disp("states"):          # no legend of tints that are switched off
        return []
    seen = {e["state"] for e in states.entries(context.edit_object)}
    return ["st_" + k for k in ("saved", "changed", "editing") if k in seen]


def _make_idle(context):
    from . import states
    rig = context.edit_object
    n = sum(1 for b in rig.data.edit_bones if b.select)
    e = states.selected_entry(context)
    start = button("Start", "bfa_rig.make_asset", 'BONE_DATA', e is None, n > 0)
    edit = button("Edit Asset", "bfa_rig.part_edit", 'GREASEPENCIL', e is not None, e is not None or C.has(rig), down=e is not None)
    lines = [(None, "Edit Asset opens the asset the selected bones belong to. Save to Library shares a saved one")]
    if e is not None:
        out = said("'%s' is an asset (%s)" % (e["name"], states.WORDS[e["state"]]), "", "Edit Asset", lines=lines)
    elif not n:
        out = said("New asset", "", "Select the bones you want to make an asset of", short="Select the bones of the asset", lines=lines, room=14)
    else:
        out = said("New asset", "%s selected" % plural(n, "bone"), "Start", lines=lines)
    out.update(buttons=[start, edit], legend=state_legend(context))
    return out


MAKE_LOOK = "These handles and bones are the asset you are making (Build's handles are yellow)"          # BFA #7405 (review): no colour named, it is the theme's


def content(context):
    from . import tool
    if tool.make_on(context):
        if tool.session_here(context) and (tool.wizard_on(context) or tool.details_on(context)):
            out = _wizard(context) if tool.wizard_on(context) else _partedit(context)
            out["lines"] = [*out.get("lines", ()), (None, MAKE_LOOK)]          # BFA #7405: the guide says which colour is which tool's
            out["legend"] = [*out.get("legend", ()), *state_legend(context)]
            if tool.wizard_on(context) and W.step() == "what":
                out["closed"] = True          # the pictures to click stand right above the guide: nothing opens over them
            return out
        return _make_idle(context)
    if not tool.build_on(context):
        return None
    if not tool.session_here(context):
        other = A.ADJ.get("rig")
        if other and A.pending():
            return said("Rig '%s'" % other, "%s waiting for Build" % plural(len(A.pending())), "Go there, or Cancel them",
                        buttons=[button("Go to %s" % other, "bfa_rig.asset_goto", 'FORWARD', True), button(cancel_text(), "bfa_rig.asset_goto", 'X', cancel=True)])
        return said("Rig '%s'" % context.edit_object.name, "no assets on it yet", "Drag an asset from the shelf onto your model", short="Drag one from the shelf onto your model")
    return _session(context)
