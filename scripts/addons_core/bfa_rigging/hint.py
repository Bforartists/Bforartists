# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: what the hint strip at the top of the viewport says: the step or the question, what a click, a drag and the keys do, and the buttons. The first item of a line
is what it is about ('handle', 'piece', 'other', 'object'): overlay.py lights the line of what is under the cursor."""
from . import adjust as A
from . import partedit as P
from . import wizard as W

KEYS_DRAG = "Drag a handle to move a joint (Shift: fine, Ctrl: snap, G: move the selected)"


def button(text, op, primary=False, enabled=True, **kwargs):
    return dict(text=text, op=op, primary=primary, enabled=enabled, kwargs=kwargs)


def build_text():
    n, changed = len(A.pending_new()), [p for p in A.parts() if A.changed(p)]
    if not n:
        return "Apply"
    total = n + len(changed)
    return "Build %d" % total if total > 1 else "Build"


def confirm_buttons():
    if A.ADJ.get("ask_parent"):
        return [button("Replace", "bfa_rig.adjust_apply", True, parents='REPLACE'), button("Keep", "bfa_rig.adjust_apply", parents='KEEP'), button("Cancel", "bfa_rig.adjust_cancel")]          # BFA #7405: here nothing is given up
    out = []
    if A.pending():
        from . import flat_ui
        out.append(button(build_text(), "bfa_rig.adjust_apply", True, flat_ui.blocked() is None, parents='ASK'))
        out.append(button("Cancel All" if len(A.pending()) > 1 else "Cancel", "bfa_rig.adjust_cancel"))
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


def _session(context):
    from . import editor, flat_ui
    parts = A.parts()
    p = A.current()
    new = A.pending_new()
    out = dict(lines=[], buttons=confirm_buttons(), legend=legend())
    if not parts:
        out["title"] = "Drag an armature asset from the shelf onto your model"
        out["lines"] = [(None, "Make your own: select its bones, then Make Asset from Selected Bones")]
        out["buttons"] = [button("Make Asset", "bfa_rig.make_asset")]
        return out
    if A.ADJ.get("ask_parent"):
        from .adjust_ui import parent_line
        out.update(title=parent_line(), question=True, lines=[])
        return out
    why = flat_ui.blocked()
    if why:
        out.update(title=why, question=True)
    elif new:
        m = p.get("model") if p is not None else None
        if m is not None and m.get("apart") and not set(m["apart"]) & set(m["chosen"]):          # BFA #7394 - said, not left out silently
            out["title"] = flat_ui.APART[0].upper() + flat_ui.APART[1:]
        elif p is not None and p.get("bias_note"):
            out["title"] = "Check the joints, then Build (%s)" % p["bias_note"]
        else:
            out["title"] = "Check the joints, then Build" + (" (%s)" % p["label"] if p is not None and len(parts) > 1 else "")
    else:
        out["title"] = ("Adjusting %s: Apply when done" % p["label"] if A.pending() else
                        "%s: drag a handle to adjust it" % p["label"]) if p is not None else "Click an asset to work on it"
    lines = out["lines"]
    if not why and p is not None and p["kind"] == "new" and p.get("guess_kind") == "default":          # BFA #7405: never silently the asset's own shape
        out.update(title="No limb found here: place the joints. " + ("Build binds the mesh" if p.get("skin") else "Build makes bones only"), question=True)
    lines.append(('handle', KEYS_DRAG))
    if p is not None and p.get("model") is not None:
        m = p["model"]
        shift = "" if m.get("spine") else " Shift+click: next segment."
        lines.append(('piece', "Click a piece to take it out or in." + shift))
        if not why:
            lines.append((None, flat_ui.legend()))
    elif p is not None and p["kind"] == "new" and len(p.get("objs", {})) >= 2:
        lines.append(('object', "Click an object to leave it out of the parenting, or take it in"))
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
    else:
        keys.append("Drag an asset from the shelf to add one")
    lines.append((None, "   ".join(keys)))
    if p is not None:
        out["buttons"].append(button("Remove", "bfa_rig.asset_remove"))
    return out


def _wizard(context):
    number, line = W.title()
    st = W.step()
    out = dict(title="%s:  %s" % (number, line), lines=[], buttons=[], legend=[])
    b = out["buttons"]
    if st == "what":
        out["lines"] = [(None, "Click a picture below. Esc: leave the wizard")]
        out["buttons"] = [button("Leave", "bfa_rig.wizard_leave")]
    else:
        b.append(button("Back", "bfa_rig.wizard_step", action='BACK'))
        if st == "name":
            b.append(button("Save Asset", "bfa_rig.wizard_save", True))
            b.append(button("Capture Picture", "bfa_rig.picture_capture"))
            b.append(button("Load Picture", "bfa_rig.picture_load"))
        else:
            b.append(button("Next", "bfa_rig.wizard_step", True, action='NEXT'))
            b.append(button("Skip", "bfa_rig.wizard_step", action='SKIP'))
        if st == "bend":
            b.append(button("- Bend", "bfa_rig.wizard_bends", delta=-1))
            b.append(button("+ Bend", "bfa_rig.wizard_bends", delta=1))
            out["lines"] = [('asset', "Click a bone end. Enter: Next   Backspace: Back   Esc: leave")]
        elif st == "try":
            out["lines"] = [('handle', "Drag a joint (Shift: fine, Ctrl: snap): release puts it back"), (None, "Enter: Next   Backspace: Back")]
            out["legend"] = ['joint']
        elif st == "attach":
            out["lines"] = [('handle', "Click a joint: the asset attaches there. Shift+click: something plugs in there")]
            out["legend"] = ['plug', 'socket']
        else:
            out["lines"] = [(None, "The name and the picture are in the sidebar too. Enter: Save Asset")]
        b.append(button("Leave", "bfa_rig.wizard_leave"))
    warn = W.limb_warning()
    if warn:
        out["lines"].append((None, warn))
        out["question"] = True
    return out


def _partedit(context):
    ro = P.PE.get("readonly")
    out = dict(title="Asset details: %s" % P.PE["c"]["name"], legend=[], lines=[(None, "Click a bone end to add a joint. The list of joints and sockets is in the sidebar, tab Rig"),
                                                                             (None, "Enter: Done   Esc: Cancel   X: remove the selected joint")])
    if ro:
        out["buttons"] = [button("Duplicate to Edit", "bfa_rig.part_duplicate", True), button("Close", "bfa_rig.part_cancel")]
    else:
        out["buttons"] = [button("Save Asset", "bfa_rig.part_mark", True), button("Test", "bfa_rig.part_test"), button("Done", "bfa_rig.part_done"), button("Cancel", "bfa_rig.part_cancel")]
    return out


def content(context):
    from . import tool
    if not tool.tool_on(context):
        return None
    if not tool.session_here(context):
        other = A.ADJ.get("rig")
        if other and A.pending():
            return dict(title="%d asset%s for Build on %s" % (len(A.pending()), " waits" if len(A.pending()) == 1 else "s wait", other), lines=[], legend=[],
                        buttons=[button("Go to %s" % other, "bfa_rig.asset_goto", True), button("Cancel All" if len(A.pending()) > 1 else "Cancel", "bfa_rig.asset_goto", cancel=True)])
        return dict(title="Drag an armature asset from the shelf onto your model", lines=[], buttons=[], legend=[])
    if W.active():
        return _wizard(context)
    if P.active():
        return _partedit(context)
    return _session(context)
