# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The words the tool says about itself: the guide at the bottom of the viewport (what is being made, where one is, what
comes next, its buttons, and the lines that open above it), what Ctrl does, counted nouns and the caption of the Build
button. overlay.py lays them out and draws them.

One row says what is being made, where one is and what comes next; a second small line holds a question or a warning.
Buttons carry the icons their operators have in the tool settings.
"""
from bpy.app.translations import pgettext_iface as iface_, pgettext_n as n_

from . import session as A
from . import contract as C
from . import mirror
from . import asset_details as P
from . import guided_steps as W
from . import testdrop


def ctrl_words(context):
    """what holding Ctrl does during a drag: the opposite of the Snap toggle"""
    return iface_("Ctrl: snap off") if context.scene.bfa_rig_snap else iface_("Ctrl: snap")


def keys_drag(context):
    return iface_("Drag a handle to move a joint (Shift: fine, %s, G: move the selected)") % ctrl_words(context)


def button(text, op, icon, primary=False, enabled=True, wide="", down=False, **kwargs):
    """`wide`: the longest caption this button gets, its room is kept (overlay.button_widths). `down`: drawn pressed
    in, the default of the moment"""
    return dict(text=text, op=op, icon=icon, primary=primary, enabled=enabled, wide=wide, down=down, kwargs=kwargs)


def build_text():
    n, changed = len(A.pending_new()), [p for p in A.parts() if A.changed(p)]
    if not n:
        return iface_("Apply")
    total = n + len(changed)
    return iface_("Build %d") % total if total > 1 else A.kit_(n_("Build"), iface_)


def cancel_text():
    return iface_("Cancel All") if len(A.pending()) > 1 else iface_("Cancel")


def held_buttons():
    """the buttons the guide keeps room for in every state of a rig with assets on it, so that Remove stands where it
    stood when Build and Cancel leave the row"""
    return [button(iface_("Build %d") % 2, "bfa_rig.build_apply", 'RIG_ASSET_BUILD'),
            button(iface_("Cancel All"), "bfa_rig.build_cancel", 'X'),
            button(iface_("Remove"), "bfa_rig.asset_remove", 'RIG_ASSET_REMOVE')]


def confirm_buttons():
    wide_cancel = iface_("Cancel All")
    if A.ADJ.get("ask_parent"):
        # here Cancel gives nothing up, so it is never "Cancel All"
        return [button(iface_("Replace"), "bfa_rig.build_apply", 'RIG_ASSET_BUILD', True, parents='REPLACE'),
                button(iface_("Keep"), "bfa_rig.build_apply", 'PINNED', parents='KEEP'),
                button(iface_("Cancel"), "bfa_rig.build_cancel", 'X', wide=wide_cancel)]
    out = []
    if A.pending():
        from . import flat_ui
        out.append(button(build_text(), "bfa_rig.build_apply", 'RIG_ASSET_BUILD', True, flat_ui.blocked() is None,
                          wide=iface_("Build %d") % 2, parents='ASK'))
        out.append(button(cancel_text(), "bfa_rig.build_cancel", 'X', wide=wide_cancel))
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
    """the guide's words in their parts, so that a narrow view can give them up in a fixed order (overlay.compose):
    what is being made, where one is, what a waiting limb is attached to, what comes next (`short`: the same in fewer
    words) and, on a line of its own, a question or a warning (`alert`)"""
    title = (("%s: %s" % (name, state)) if state else name) + (" - %s" % attach if attach else "")
    return dict(dict(title=title, name=name, state=state, attach=attach, next=next, short=short, alert=alert, lines=[],
                     buttons=[], legend=[]), **more)


def back_button():
    return button(iface_("Back to Make Asset"), "bfa_rig.test_back", 'LOOP_BACK', True)


def _no_assets(name, buttons=(), legend_=()):
    return said(name, iface_("no assets on it yet"), iface_("Drag an asset from the shelf onto your model"),
                short=iface_("Drag one from the shelf onto your model"), buttons=list(buttons), legend=list(legend_))


def _waiting(n):
    return iface_("1 asset waiting") if n == 1 else iface_("%d assets waiting") % n


def _built(n):
    return iface_("1 asset built") if n == 1 else iface_("%d assets built") % n


def _session(context):
    from . import editor, flat_ui
    parts = A.parts()
    p = A.current()
    new = A.pending_new()
    test = testdrop.info(context.edit_object)          # a Test Drop of Make Armature Asset is said as that, always
    what = iface_("Testing asset '%s'") % test["name"] if test else iface_("Rig '%s'") % context.edit_object.name
    if test and not parts:
        return said(what, iface_("drop it, adjust, Build to see it"),
                    buttons=[back_button(), button(iface_("Test Drop"), "bfa_rig.test_again", 'PLAY')],
                    legend=legend(), room=14,
                    lines=[(None, iface_("Esc: Back to Make Asset"))])
    if not parts:
        return _no_assets(what, confirm_buttons(), legend())
    if A.ADJ.get("ask_parent"):
        from .tool_ui import parent_line
        return said(what, iface_("before it is built"), parent_line(), question=True, buttons=confirm_buttons(),
                    hold=held_buttons())
    why = flat_ui.blocked()
    if new:
        state = _waiting(len(new))
    elif A.pending():
        state = iface_("adjusting %s") % (", ".join(x["label"] for x in parts if A.changed(x)) or p["label"])
    else:
        state = _built(len(parts))
    out = said(what, state, buttons=confirm_buttons(), legend=legend(), hold=held_buttons())
    if why:
        out.update(next=why, question=True)
    elif new:
        out.update(next=iface_("Drag another asset, adjust handles, or Build"),
                   short=iface_("Drag more, adjust, or Build"))
        m = p.get("model") if p is not None else None
        if m is not None and m.get("apart") and not set(m["apart"]) & set(m["chosen"]):          # not left out silently
            apart = iface_(flat_ui.APART)
            out["alert"] = apart[0].upper() + apart[1:]
        elif p is not None and p.get("bias_note"):
            out["alert"] = iface_("Check the joints of %s, then Build (%s)") % (p["label"], p["bias_note"])
        else:
            # a flat body's pieces no asset holds do not follow the rig; and what Mirror did where the model stands
            # beside the armature's middle
            out["alert"] = flat_ui.loose_words() or (p.get("mirror_note", "") if p is not None else "")
    elif A.pending():
        out.update(next=iface_("Drag more handles, then Apply"))
    elif p is not None:
        out.update(next=iface_("Drag another asset, or a handle of %s to adjust it") % p["label"],
                   short=iface_("Drag another asset, or a handle"))
    else:
        out.update(next=iface_("Drag another asset, or click one to work on it"),
                   short=iface_("Drag another asset, or click one"))
    held = A.held_back()
    lines = out["lines"]
    where = A.attached_words(p)          # the link to a socket is said, not only drawn
    if where and not why:
        out["attach"] = where
        out["title"] += " - %s" % where
    if not why and p is not None and p["kind"] == "new" and p.get("guess_kind") == "default":
        # never silently the asset's own shape
        out.update(alert=iface_("No limb found here: place the joints. Build binds the mesh") if p.get("skin")
                   else iface_("No limb found here: place the joints. Build makes bones only"))
    if held and not why:          # what Build would leave out, in the words Build reports, before anything else
        out["alert"] = A.together_words(next((q for q in held if q is p), held[0]))          # the active one first
    lines.append(('handle', keys_drag(context)))
    if p is not None and p.get("model") is not None:
        m = p["model"]
        words = iface_("Click a piece to take it out or in.")
        if not m.get("spine"):
            words += " " + iface_("Shift+click: next segment.")
        lines.append(('piece', words))
        if not why:
            lines.append((None, flat_ui.legend()))
    elif p is not None and p["kind"] == "new" and len(p.get("objs", {})) >= 2:
        lines.append(('object', iface_("Click an object to leave it out of the parenting, or take it in")))
    if new and p is not None and p.get("model") is not None:
        if p.get("parent"):
            lines.append((None, iface_("Build attaches the pieces to the bones, one over several bones with weights. "
                                       "Change it under Options, at the right of the tool settings")))
    elif new and p is not None:
        lines.append((None, iface_("Build binds the mesh with weights. Change it under Options, at the right of the "
                                   "tool settings") if p.get("skin")
                      else iface_("Build parents the pieces, no weights. Change it under Options, at the right of the "
                                  "tool settings")))
    if (p is not None and p["kind"] == "new" and p.get("side") in ("L", "R") and mirror.on()
            and mirror.twin_of(p) is None):
        # only what was made as a pair follows as one
        lines.append((None, iface_("%s has no other side: Mirror to Other Side adds one") % p["label"]))
    if len(parts) > 1:
        over = editor.STATE.get("hover") or (None, None)          # a single click never switches
        to = A.part(over[1]) if over[0] == 'other' and over[1] != A.ADJ.get("sel") else None
        lines.append(('other', iface_("Double-click to switch to %s") % to["label"] if to is not None
                      else iface_("Double-click another asset to switch to it")))
    keys = []
    if p is not None:
        keys.append(iface_("X: remove %s") % p["label"])
    if A.can_flip(p) and len(p["joint_names"]) > 1:
        keys.append(iface_("F: flip root end"))
    if A.pending():
        keys.append(iface_("Enter: %s") % (A.kit_(n_("Build"), iface_) if new else iface_("Apply")))
    lines.append((None, "   ".join(keys)))
    if p is not None:
        out["buttons"].append(button(iface_("Remove"), "bfa_rig.asset_remove", 'RIG_ASSET_REMOVE'))
    if test:
        out["lines"] = [*out["lines"], (None, iface_("Esc: Back to Make Asset"))]
        out["buttons"].insert(0, back_button())
        if not why:
            out.update(next=iface_("Adjust, Build to see it"), short=iface_("Build to see it"))
    return out


def _guided(context):
    _number, line = W.title()
    st = W.step()
    name = (W.WZ.get("name") or "").strip()
    what = iface_("New asset '%s'") % name if name else iface_("New asset from %s") % W.WZ["rig"]
    short = iface_({"what": n_("What is it?"), "bend": n_("Click where it bends"),
                    "attach": n_("Click the joint it attaches at"), "name": n_("Name it, then Save (Enter)")}[st])
    kept = iface_(" (your steps were kept)") if W.WZ.get("kept") else ""
    # what to do matters more here than the name
    out = said(what, W.step_number_inside() + kept, line, short=short, steps=True, room=14)
    b = out["buttons"]
    if st == "what":
        out.update(next=iface_("%s Click a picture above, or Esc to leave") % line,
                   short=iface_("What is it? Click a picture, or Esc"))
    else:
        if st == "bend":          # before Back, so that Back, Next and Skip stand where the next step has them
            b.append(button(iface_("Less Bends"), "bfa_rig.guided_bends", 'REMOVE', delta=-1))
            b.append(button(iface_("More Bends"), "bfa_rig.guided_bends", 'ADD', delta=1))
        b.append(button(A.kit_(n_("Back"), iface_), "bfa_rig.guided_step", 'TRIA_LEFT', action='BACK'))
        if st == "name":
            b.append(button(iface_("Save Asset"), "bfa_rig.guided_save", 'RIG_ASSET_SAVE', True))
            b.append(button(iface_("Capture Picture"), "bfa_rig.picture_capture", 'MAKE_SCREENSHOT'))
            b.append(button(iface_("Load Picture"), "bfa_rig.picture_load", 'FILE_FOLDER'))
        else:
            b.append(button(iface_("Next"), "bfa_rig.guided_step", 'TRIA_RIGHT', True, action='NEXT'))
            b.append(button(iface_("Skip"), "bfa_rig.guided_step", 'FORWARD', action='SKIP'))
        if st == "bend":
            out["lines"] = [('asset', iface_("Click a bone end. Enter: Next   Backspace: Back   Esc: leave"))]
        elif st == "attach":
            out["lines"] = [('handle', iface_("Click a joint: the asset attaches there. Shift+click: something plugs "
                                              "in there"))]
            out["legend"] = ['plug', 'socket']
        else:
            out["lines"] = [(None, iface_("The name and the picture are in the sidebar too. Enter: Save Asset"))]
    b.append(button(iface_("Leave"), "bfa_rig.guided_leave", 'X'))
    out["alert"] = W.again_words() or W.limb_warning()
    return out


def _asset_details(context):
    """the guide of the asset details"""
    ro = P.PE.get("readonly")
    state = iface_("details (kept)") if P.PE.get("kept") else iface_("details")
    out = said(iface_("Asset '%s'") % P.PE["c"]["name"], state,
               iface_("Click a bone end to add a joint, then Save Asset"), room=14,
               short=iface_("Click a bone end, then Save"),
               lines=[(None, iface_("The list of joints and sockets is in the sidebar, tab Rig")),
                      (None, iface_("Enter: Done   Esc: Cancel   X: remove the selected joint"))])
    if ro:
        out.update(next=iface_("A shipped asset: Duplicate it to change it"), short="")
        out["buttons"] = [button(iface_("Duplicate to Edit"), "bfa_rig.asset_duplicate", 'DUPLICATE', True),
                          button(A.kit_(n_("Close"), iface_), "bfa_rig.asset_cancel", 'X')]
    else:
        out["buttons"] = [button(iface_("Save Asset"), "bfa_rig.asset_mark", 'RIG_ASSET_SAVE', True),
                          button(iface_("Test Drop"), "bfa_rig.asset_test", 'PLAY'),
                          button(iface_("Done"), "bfa_rig.asset_done", 'CHECKMARK'),
                          button(iface_("Cancel"), "bfa_rig.asset_cancel", 'X')]
    return out


def state_legend(context):
    """the tints of the assets' bones, shown under the guide's words while it is pointed at"""
    from . import entry, states
    if not entry.disp("states"):          # no legend of tints that are switched off
        return []
    seen = {e["state"] for e in states.entries(context.edit_object)}
    return ["st_" + k for k in ("saved", "changed", "editing") if k in seen]


def _make_idle(context):
    """the guide of Make Armature Asset while no asset is open: what the selected bones are"""
    from . import states
    rig = context.edit_object
    n = sum(1 for b in rig.data.edit_bones if b.select)
    e = states.selected_entry(context)
    start = button(A.kit_(n_("Start"), iface_), "bfa_rig.make_asset", 'RIG_ASSET_START', e is None, n > 0)
    edit = button(iface_("Edit Asset"), "bfa_rig.asset_edit", 'RIG_ASSET_EDIT', e is not None,
                  e is not None or C.has(rig), down=e is not None)
    lines = [(None, iface_("Edit Asset opens the asset the selected bones belong to. Save to Library shares a saved "
                           "one"))]
    if e is not None:
        out = said(iface_("'%s' is an asset (%s)") % (e["name"], iface_(states.WORDS[e["state"]])), "",
                   iface_("Edit Asset"), lines=lines)
    elif not n:
        out = said(iface_("New asset"), "", iface_("Select the bones you want to make an asset of"),
                   short=iface_("Select the bones of the asset"), lines=lines, room=14)
    else:
        chosen = iface_("1 bone selected") if n == 1 else iface_("%d bones selected") % n
        out = said(iface_("New asset"), chosen, A.kit_(n_("Start"), iface_), lines=lines)
    out.update(buttons=[start, edit], legend=state_legend(context))
    return out


def content(context):
    """the guide's words and buttons for this view, None where there is no guide"""
    from . import tool
    if tool.make_on(context):
        if tool.session_here(context) and (tool.guided_on(context) or tool.details_on(context)):
            out = _guided(context) if tool.guided_on(context) else _asset_details(context)
            # which colour is which tool's: no colour named, it is the theme's
            out["lines"] = [*out.get("lines", ()),
                            (None, iface_("These handles and bones are the asset you are making (Build's handles are "
                                          "yellow)"))]
            if tool.guided_on(context) and W.step() == "what":
                # the pictures to click stand right above the guide: nothing opens over them
                out["closed"] = True
            out["legend"] = [*out.get("legend", ()), *state_legend(context)]
            return out
        return _make_idle(context)
    if not tool.build_on(context):
        return None
    if not tool.session_here(context):
        other = A.ADJ.get("rig")
        if other and A.pending():
            n = len(A.pending())
            return said(iface_("Rig '%s'") % other,
                        iface_("1 asset waiting for Build") if n == 1 else iface_("%d assets waiting for Build") % n,
                        iface_("Go there, or Cancel it") if n == 1 else iface_("Go there, or Cancel them"),
                        buttons=[button(iface_("Go to %s") % other, "bfa_rig.asset_goto", 'FORWARD', True),
                                 button(cancel_text(), "bfa_rig.asset_goto", 'X', cancel=True)])
        return _no_assets(iface_("Rig '%s'") % context.edit_object.name)
    return _session(context)
