# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the Armature Asset tool, a real tool of the Armature Edit Mode tool shelf (like the puppet tool). It is the one way in: no mode of its own, no mirrored mode keys.

While it is the active tool in Armature Edit Mode:
  * the armature's bones stay Blender's to draw (the Overlays switch is the artist's own); overlay.py lays a light veil over them so the handles stand out;
  * a session (adjust.py) holds the handles of the armature's assets; it is read again when the bones change.
When another tool is picked or Edit Mode is left, what waits for Build is KEPT and comes back with the tool: leaving a tool must never lose work, and building behind the artist's
back would change the armature without being asked. A session with nothing waiting is simply closed. What waits is part of the file (keep.py): saved with it, asked about on quit,
read again after undo, redo and load.
"""
import os

import bpy
from bpy.app.handlers import persistent

from . import adjust as A
from . import partedit as P
from . import wizard as W

TOOL_ID = "bfa_rig.asset_tool"
ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "asset_tool")
STATE = dict(on=False, sig=None, kept=None)
_handles = []


# --------------------------------------------------------------------------------------------- is it on
def _tool_idname(workspace):
    try:
        t = workspace.tools.from_space_view3d_mode('EDIT_ARMATURE', create=False)
    except Exception:
        return ""
    return t.idname if t is not None else ""


def tool_on(context):
    return context.mode == 'EDIT_ARMATURE' and context.workspace is not None and _tool_idname(context.workspace) == TOOL_ID


def session_here(context):
    """True when the armature being edited is the one the session (or the wizard, or the asset details) is about"""
    ob = context.edit_object
    if ob is None:
        return False
    if W.active():
        return W.WZ.get("rig") == ob.name
    if P.active():
        return P.PE.get("rig") in (ob.name, "")
    return A.ADJ.get("rig") == ob.name


def activate(context):
    """pick the tool (from a button, a menu or after a drop) and show what it works with. The artist is in Armature Edit Mode."""
    areas = [context.area] if context.area is not None and context.area.type == 'VIEW_3D' else []
    areas += [a for w in context.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D']
    for a in areas:
        region = next((r for r in a.regions if r.type == 'WINDOW'), None)
        window = next((w for w in context.window_manager.windows if a in w.screen.areas[:]), None)
        if region is None or window is None:
            continue
        with context.temp_override(window=window, area=a, region=region):
            bpy.ops.wm.tool_set_by_id(name=TOOL_ID)
        sync(force=True)
        return True
    return False


# --------------------------------------------------------------------------------------------- the life of the session
def _status_hints(header, context):
    """the status bar while the tool is on: the tool's keys, not the armature's stock ones"""
    lay = header.layout
    if W.active() or P.active():          # BFA #7405: the guided steps and the asset details have other keys
        done = "Next" if W.active() else "Done"
        for icon, text in (('MOUSE_LMB', "Pick a joint"), ('EVENT_RETURN', done), ('EVENT_BACKSPACE', "Back"), ('EVENT_ESC', "Leave"), ('MOUSE_MMB', "Rotate view")):
            if text != "Back" or W.active():
                lay.label(text=text, icon=icon)
        return
    p = A.current()
    keys = [('MOUSE_LMB_DRAG', "Move handle / box select"), ('MOUSE_LMB', "Pick (twice: other asset)"), ('EVENT_SHIFT', "Fine"), ('EVENT_CTRL', "Snap"), ('EVENT_G', "Move selected")]
    if p is not None:          # BFA #7405: a key is named only while it does something
        keys.append(('EVENT_X', "Remove asset"))
        if p["kind"] == "new" and len(p["joint_names"]) > 1:
            keys.append(('EVENT_F', "Flip root end"))
    if waiting():
        keys.append(('EVENT_RETURN', "Build" if A.pending_new() else "Apply"))
    for icon, text in keys + [('EVENT_ESC', "Cancel drag"), ('MOUSE_MMB', "Rotate view")]:
        lay.label(text=text, icon=icon)


def _status_words():
    """what the words of the status bar depend on"""
    p = A.current()
    return (W.active(), P.active(), p is not None and (p["kind"], len(p["joint_names"]) > 1), bool(A.ADJ and A.pending()), bool(A.ADJ and A.pending_new()))


def status(workspace, on=None):
    """our hints while the tool is on, else Blender's own"""
    if workspace is None:
        return
    workspace.status_text_set(_status_hints if (STATE["on"] if on is None else on) else None)


def _open_sidebar():
    """the first time the tool is switched on in a session: the sidebar opens on its Rig tab"""
    if STATE.get("tab_done"):
        return
    for w in bpy.context.window_manager.windows:
        if _tool_idname(w.workspace) != TOOL_ID:
            continue
        for a in w.screen.areas:
            if a.type != 'VIEW_3D':
                continue
            sp = a.spaces.active
            if not sp.show_region_ui:
                sp.show_region_ui = True
                return          # the region gets its tabs with the next draw
            region = next((r for r in a.regions if r.type == 'UI'), None)
            try:
                region.active_panel_category = "Rig"
                STATE["tab_done"] = True
            except (AttributeError, TypeError):
                STATE["tab_done"] = STATE.get("tab_tries", 0) > 20
                STATE["tab_tries"] = STATE.get("tab_tries", 0) + 1
            a.tag_redraw()
            return


def _edited_rig():
    """the armature in Edit Mode of the first window whose tool is ours, else None"""
    for w in bpy.context.window_manager.windows:
        ob = w.view_layer.objects.active
        if ob is not None and ob.type == 'ARMATURE' and ob.mode == 'EDIT' and _tool_idname(w.workspace) == TOOL_ID:
            return ob
    return None


def _signature(rig):
    bones = tuple((b.name, tuple(round(x, 4) for x in b.head), tuple(round(x, 4) for x in b.tail)) for b in rig.data.edit_bones)
    colls = tuple((c.name, c.get("bfa_rigging_anchors", "")) for c in rig.data.collections_all)
    return (rig.name, bones, colls, tuple(round(x, 5) for row in rig.matrix_world for x in row), rig.data.use_mirror_x)


def waiting():
    """how many things wait for Build or Apply"""
    return len(A.pending()) if A.ADJ else 0


def _say(text):
    from . import entry
    entry._say(text)


def sync(force=False):
    """called by a timer while the add-on is on: keep the views and the session in step with the tool"""
    from . import editor
    if editor.busy():
        return
    rig = _edited_rig()
    if rig is None:
        if STATE["on"]:
            flush()
            STATE["on"], STATE["words"] = False, None
            for w in bpy.context.window_manager.windows:
                with bpy.context.temp_override(window=w):
                    status(w.workspace, False)
            n = waiting()
            if n:
                _say("%d armature asset%s kept, not built: pick the Armature Asset tool to go on" % (n, "" if n == 1 else "s"))
            elif A.ADJ:
                A.end_session(quiet=True)
            STATE["sig"] = None
            A._redraw()
        return
    fresh = not STATE["on"]
    STATE["on"] = True
    if not bpy.app.background:
        from . import drop
        if not drop._session_handles:          # a drag from the shelf writes its own words there
            from bl_ui.space_statusbar import STATUSBAR_HT_header
            words = _status_words()
            if words != STATE.get("words") or STATUSBAR_HT_header.draw is not _status_hints:          # BFA #7405: only then: setting it on every tick redrew the bar 7 times a second
                for w in bpy.context.window_manager.windows:
                    if _tool_idname(w.workspace) == TOOL_ID:
                        with bpy.context.temp_override(window=w):          # a timer has no window of its own: given one, so that the bar is redrawn
                            status(w.workspace, True)
                STATE["words"] = words
        _open_sidebar()
    for editor_, data in ((W, W.WZ), (P, P.PE)):          # BFA #7394 (recheck fix): the armature of the wizard or the asset details is gone: nothing to come back to
        if editor_.active() and data.get("rig") and data["rig"] not in bpy.data.objects:
            (W.end if editor_ is W else P.end_session)()
            print("BFA_RIG: closed, the armature is gone")
    if W.active() or P.active():
        return
    if A.ADJ.get("rig") != rig.name and A.ADJ.get("rig", "") not in bpy.data.objects:          # BFA #7405: renamed: the same armature under a new name; deleted: nothing to wait for
        if A.ADJ.get("rig_uid") == rig.session_uid:
            A.ADJ["rig"] = rig.name
        elif not any(o.session_uid == A.ADJ.get("rig_uid") for o in bpy.data.objects):
            if waiting():
                _say("%d armature assets were not built, their armature is gone" % waiting())
            A.ADJ.clear()
    if A.ADJ.get("rig") != rig.name:
        if waiting():
            return          # another armature's assets wait: they are not thrown away, the hint says where they are
        A.ADJ.clear()
        STATE["sig"] = None
    sig = _signature(rig)
    if force or fresh or sig != STATE["sig"] or not A.ADJ:
        STATE["sig"] = sig
        A.open_session(rig)
        A.sync_built(bpy.context, rig)
        A._redraw()
    _keep(rig)


def _keep(rig):
    """the record of what waits, on the armature (keep.py): read when the session is new, written when it changed; a change marks the file as changed"""
    from . import keep
    if A.ADJ.get("rig") != rig.name:
        return
    if not A.ADJ.get("read"):
        A.ADJ["read"] = True
        n, lost = keep.load(bpy.context, rig)
        STATE["kept"] = _kept_signature()
        if lost:
            _say("Waiting armature assets: %s" % lost)
        if n:
            print("BFA_RIG %d waiting asset%s read from the armature" % (n, "" if n == 1 else "s"))
            A._redraw()
        return
    now = _kept_signature()
    if now != STATE["kept"]:
        STATE["kept"] = now
        keep.write(rig)
        if A.pending() and not bpy.data.is_dirty:          # quitting or opening another file then asks, as for any change
            wm = bpy.context.window_manager
            if wm.windows:
                with bpy.context.temp_override(window=wm.windows[0]):
                    bpy.ops.ed.undo_push(message="Armature Asset")


def _kept_signature():
    from . import keep
    return keep.signature()[2:]          # without the armature's name and the active asset: picking another one is no change to the file


def flush():
    """write the record now (before a save or an undo step)"""
    from . import keep
    rig = A.rig_of()
    if rig is not None and A.ADJ.get("read"):
        keep.write(rig)


def _tick():
    try:
        sync()
    except Exception:
        import traceback
        traceback.print_exc()
    return 0.15


# --------------------------------------------------------------------------------------------- one Ctrl+Z for a change made from Edit Mode
RESUME = "bfa_rig_resume_edit"          # on the armature, inside the two undo steps only: after an undo or redo that lands on one of them, Edit Mode is entered again


def _global_step(context, rig, message):
    """a whole-file undo step taken in Object Mode, then back into Edit Mode"""
    bpy.ops.object.mode_set(mode='OBJECT')
    rig[RESUME] = True
    bpy.ops.ed.undo_push(message=message)
    del rig[RESUME]
    bpy.ops.object.mode_set(mode='EDIT')


def file_step(context, message, work):
    """runs `work`, a change of the armature's bones AND of what Edit Mode's own undo does not keep (bone collections, drivers, weights, parents), so that ONE Ctrl+Z takes it
    back. Edit Mode's undo holds the edit bones only: stepping back over a Build with it left the collections and weights behind and crashed (found in the live test), so a
    whole-file step is taken before and after. The step before holds the waiting assets (keep.py), so Ctrl+Z brings them back. The operator calling this has no 'UNDO' of its own.
    `work` is all or nothing (restore.py) and takes no steps: when it fails, a step is taken here all the same, because an undo step must know the armature data that the
    restore swapped in. -> what `work` returns"""
    from . import keep, restore
    rig = context.edit_object if context.mode == 'EDIT_ARMATURE' else None
    if rig is not None:
        flush()
        keep.remember_steps(rig)          # BFA #7405
        _global_step(context, rig, "Before " + message)
    done = message
    try:
        with restore.holding():
            return work()
    except Exception:
        done = message + " (not done)"
        raise
    finally:
        STATE["sig"] = None
        rig = context.edit_object if context.mode == 'EDIT_ARMATURE' else None
        if rig is not None:
            _global_step(context, rig, done)
        else:
            bpy.ops.ed.undo_push(message=done)


def _resume():
    for w in bpy.context.window_manager.windows:
        ob = w.view_layer.objects.active
        if ob is not None and ob.type == 'ARMATURE' and ob.get(RESUME):
            del ob[RESUME]
            if ob.mode == 'OBJECT':
                with bpy.context.temp_override(window=w):
                    bpy.ops.object.mode_set(mode='EDIT')
            STATE["sig"] = None
    return None


# --------------------------------------------------------------------------------------------- handlers
@persistent
def _save_pre(*_a):
    flush()


@persistent
def _load_pre(*_a):
    if STATE["on"]:          # BFA #7405: else the tool's keys stay in the status bar of the next file, whatever its mode
        for w in bpy.context.window_manager.windows:
            status(w.workspace, False)
    STATE["on"], STATE["sig"], STATE["words"] = False, None, None
    W.end()
    P.end_session(quiet=True)
    A.end_session(quiet=True)


@persistent
def _load_post(*_a):
    from . import keep
    waits = [(o.name, keep.count(o)) for o in bpy.data.objects if o.type == 'ARMATURE' and keep.KEY in o]
    if waits and not bpy.app.background:
        _say("%d armature asset%s for Build on %s: edit it with the Armature Asset tool" % (waits[0][1], " waits" if waits[0][1] == 1 else "s wait", waits[0][0]))


@persistent
def _after_undo(*_a):
    """the file is as it was at another moment: what waits is read again from the armature"""
    STATE["sig"] = None
    A.ADJ.clear()
    if not bpy.app.background and not bpy.app.timers.is_registered(_resume):
        bpy.app.timers.register(_resume, first_interval=0.0)


def _handlers():
    h = bpy.app.handlers
    return [(h.save_pre, _save_pre), (h.load_pre, _load_pre), (h.load_post, _load_post),
            (h.undo_post, _after_undo), (h.redo_post, _after_undo)]


# --------------------------------------------------------------------------------------------- the tool
def _key(type_, value='PRESS', **mods):
    return dict(type=type_, value=value, **mods)


def _draw_settings(context, layout, tool):
    from . import adjust_ui
    adjust_ui.draw_settings(layout, context)


class BFA_RIG_WT_asset(bpy.types.WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'EDIT_ARMATURE'
    bl_idname = TOOL_ID
    bl_label = "Armature Asset"
    bl_description = ("Drag armature assets from the shelf onto your model, then drag their handles and Build.\n"
                      "Double-click another asset to switch to it; G moves the selected handles")
    bl_icon = ICON
    bl_widget = None
    bl_keymap = (
        ("bfa_rig.tool_press", _key('LEFTMOUSE', any=True), None),
        ("bfa_rig.tool_press", _key('LEFTMOUSE', 'DOUBLE_CLICK', any=True), None),          # or the mode's own double click would take it
        ("bfa_rig.tool_hover", _key('MOUSEMOVE', 'ANY', any=True), None),
        ("bfa_rig.tool_grab", _key('G'), None),
        ("bfa_rig.tool_key", _key('RET'), dict(properties=[("action", 'ENTER')])),
        ("bfa_rig.tool_key", _key('NUMPAD_ENTER'), dict(properties=[("action", 'ENTER')])),
        ("bfa_rig.tool_key", _key('ESC'), dict(properties=[("action", 'ESC')])),
        ("bfa_rig.tool_key", _key('BACK_SPACE'), dict(properties=[("action", 'BACK')])),
        ("bfa_rig.tool_key", _key('X'), dict(properties=[("action", 'REMOVE')])),
        ("bfa_rig.tool_key", _key('DEL'), dict(properties=[("action", 'REMOVE')])),
        ("bfa_rig.tool_key", _key('F'), dict(properties=[("action", 'FLIP')])),
        ("bfa_rig.tool_key", _key('Z', ctrl=True), dict(properties=[("action", 'UNDO')])),
        ("bfa_rig.tool_key", _key('Z', ctrl=True, shift=True), dict(properties=[("action", 'REDO')])),
    )
    draw_settings = _draw_settings


_screen_keys = []


def register():
    bpy.utils.register_tool(BFA_RIG_WT_asset, separator=True, group=False)
    for lst, fn in _handlers():
        if fn not in lst:
            lst.append(fn)
    if not bpy.app.background:
        from . import overlay
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(overlay.draw_view, (), 'WINDOW', 'POST_VIEW'))
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(overlay.draw_pixel, (), 'WINDOW', 'POST_PIXEL'))
        bpy.app.timers.register(_tick, first_interval=0.2, persistent=True)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is not None:          # Ctrl+Z over the sidebar or the tool shelf must not undo the file while handles wait; the operator passes through otherwise
        km = kc.keymaps.new(name="Screen", space_type='EMPTY')
        for shift, action in ((False, 'UNDO'), (True, 'REDO')):
            kmi = km.keymap_items.new("bfa_rig.tool_key", 'Z', 'PRESS', ctrl=True, shift=shift)
            kmi.properties.action = action
            _screen_keys.append((km, kmi))


def unregister():
    for fn in (_tick, _resume):
        if bpy.app.timers.is_registered(fn):
            bpy.app.timers.unregister(fn)
    for w in bpy.context.window_manager.windows:
        status(w.workspace, False)
    STATE["on"], STATE["sig"], STATE["tab_done"], STATE["words"] = False, None, False, None
    for h in _handles:
        bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
    _handles.clear()
    for km, kmi in _screen_keys:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    _screen_keys.clear()
    for lst, fn in _handlers():
        if fn in lst:
            lst.remove(fn)
    A.end_session(quiet=True)
    bpy.utils.unregister_tool(BFA_RIG_WT_asset)


def ensure(context, rig=None):
    """Armature Edit Mode on `rig` (the armature being edited when None) with the tool active: where the wizard and the asset details run"""
    if rig is not None and context.edit_object != rig:
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for o in context.view_layer.objects:
            o.select_set(o == rig)
        context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
    if context.mode == 'EDIT_ARMATURE' and not tool_on(context):
        activate(context)
