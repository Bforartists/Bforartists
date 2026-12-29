# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The tools of the Armature Edit Mode tool shelf, one for each task, and the life of the session behind them.

  Build Rig from Assets   assets wait on the armature, their handles can be adjusted, Build builds them.
  Make Armature Asset     the guided steps and the asset details (they edit the ASSET itself). Not registered yet.

The session of waiting assets belongs to the build tool and stays on the armature while another tool is used.

While one of them is the active tool in Armature Edit Mode:
  * the armature's bones stay Blender's to draw (the Overlays switch is the artist's own); the overlay lays a light
    veil over them so the handles stand out;
  * a session (adjust.py) holds the handles of the armature's assets; it is read again when the bones change.
When another tool is picked or Edit Mode is left, what waits for Build is KEPT and comes back with the tool: leaving a
tool must never lose work, and building behind the artist's back would change the armature without being asked. A
session with nothing waiting is simply closed. What waits is part of the file (keep.py): saved with it, asked about on
quit, read again after undo, redo and load.
"""
import os

import bpy
from bpy.app.handlers import persistent
from bpy.app.translations import pgettext_rpt as rpt_

from . import adjust as A
from . import partedit as P
from . import wizard as W

TOOL_ID = "bfa_rig.asset_tool"          # Build Rig from Assets
MAKE_ID = "bfa_rig.make_tool"          # Make Armature Asset
TOOLS = (TOOL_ID, MAKE_ID)
_ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
# the tools' own icons, in the format of the tool shelf's (.dat), loaded by absolute path
ICON = os.path.join(_ICONS, "ops.armature.rig_build_from_assets")
ICON_MAKE = os.path.join(_ICONS, "ops.armature.rig_make_asset")
STATE = dict(on=False, sig=None, kept=None)
_handles = []


# --------------------------------------------------------------------------------------------- is it on
def _tool_idname(workspace):
    t = workspace.tools.from_space_view3d_mode('EDIT_ARMATURE', create=False)
    return t.idname if t is not None else ""


def which(context):
    """the id of the active tool of ours in Armature Edit Mode, else "" """
    if context.mode != 'EDIT_ARMATURE' or context.workspace is None:
        return ""
    t = _tool_idname(context.workspace)
    return t if t in TOOLS else ""


def tool_on(context):
    return bool(which(context))


def build_on(context):
    return which(context) == TOOL_ID


def make_on(context):
    return which(context) == MAKE_ID


def wizard_on(context):
    """the guided steps run and their tool is the active one (with the build tool active they are suspended, not
    ended)"""
    return W.active() and make_on(context)


def details_on(context):
    return P.active() and make_on(context)


def making(context):
    return wizard_on(context) or details_on(context)


def session_here(context):
    """True when the armature being edited is the one the active tool is working on"""
    ob = context.edit_object
    if ob is None:
        return False
    if make_on(context):
        if W.active():
            return W.WZ.get("rig") == ob.name
        if P.active():
            return P.PE.get("rig") in (ob.name, "")
        return False
    return A.ADJ.get("rig") == ob.name


def icon_value(path):
    """a tool icon as a number a button can carry, loaded as the tool shelf loads it"""
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
    return ToolSelectPanelHelper._icon_value_from_icon_handle(path)


def activate(context, idname=TOOL_ID):
    """pick one of the two tools (from a button, a menu or after a drop) and show what it works with. The artist is
    in Armature Edit Mode."""
    areas = [context.area] if context.area is not None and context.area.type == 'VIEW_3D' else []
    areas += [a for w in context.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D']
    for a in areas:
        region = next((r for r in a.regions if r.type == 'WINDOW'), None)
        window = next((w for w in context.window_manager.windows if a in w.screen.areas[:]), None)
        if region is None or window is None:
            continue
        with context.temp_override(window=window, area=a, region=region):
            bpy.ops.wm.tool_set_by_id(name=idname)
        a.tag_redraw()
        sync(force=True)
        return True
    return False


# --------------------------------------------------------------------------------------------- the life of the session
def _view_hint(context):
    """the mouse button that turns the view in the artist's own keymap (Bforartists: right, Blender: middle), none
    when it is no plain button"""
    km = context.window_manager.keyconfigs.user.keymaps.get("3D View")
    icons = dict(RIGHTMOUSE='MOUSE_RMB', MIDDLEMOUSE='MOUSE_MMB')
    for k in km.keymap_items if km is not None else ():
        if k.idname == "view3d.rotate" and k.active and k.type in icons and not (k.shift or k.ctrl or k.alt):
            return [(icons[k.type], "Rotate view")]
    return []


def _status_hints(header, context):
    """the status bar while the tool is on: the tool's keys, not the armature's stock ones. A function set as the status
    text replaces the whole bar, so its messages are drawn here as well: without them no refusal of the tool is
    seen"""
    lay = header.layout
    _status_keys(lay, context)
    lay.separator_spacer()
    lay.template_reports_banner()
    lay.template_running_jobs()


def _status_keys(lay, context):
    if make_on(context) and not (W.active() or P.active()):
        for icon, text in [('MOUSE_LMB', "Select a bone"), ('MOUSE_LMB_DRAG', "Box select")] + _view_hint(context):
            lay.label(text=text, icon=icon)
        return
    if make_on(context):          # the guided steps and the asset details have other keys
        done = "Next" if W.active() else "Done"
        hints = [('MOUSE_LMB', "Pick a joint"), ('EVENT_RETURN', done), ('EVENT_BACKSPACE', "Back"),
                 ('EVENT_ESC', "Leave")]
        for icon, text in hints + _view_hint(context):
            if text != "Back" or W.active():
                lay.label(text=text, icon=icon)
        return
    p = A.current()
    from . import testdrop
    test = testdrop.info(context.edit_object) is not None
    keys = [('EVENT_ESC', "Back to Make Asset")] if test else []
    keys += [('MOUSE_LMB_DRAG', "Move handle / box select"), ('MOUSE_LMB', "Pick (twice: other asset)"),
             ('EVENT_SHIFT', "Fine"), ('EVENT_CTRL', "Snap off" if context.scene.bfa_rig_snap else "Snap"),
             ('EVENT_G', "Move selected")]
    if p is not None:          # a key is named only while it does something
        keys.append(('EVENT_X', "Remove asset"))
        if p["kind"] == "new" and len(p["joint_names"]) > 1:
            keys.append(('EVENT_F', "Flip root end"))
    if waiting():
        keys.append(('EVENT_RETURN', "Build" if A.pending_new() else "Apply"))
    if not test:          # in a test Esc is named once, at the front
        keys.append(('EVENT_ESC', "Cancel drag"))
    for icon, text in keys + _view_hint(context):
        lay.label(text=text, icon=icon)


def _status_words():
    """what the words of the status bar depend on"""
    p = A.current()
    from . import testdrop
    return (which(bpy.context), bpy.context.scene.bfa_rig_snap, W.active(), P.active(), bool(testdrop.RUNNING),
            p is not None and (p["kind"], len(p["joint_names"]) > 1), bool(A.ADJ and A.pending()),
            bool(A.ADJ and A.pending_new()))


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
        if _tool_idname(w.workspace) not in TOOLS:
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
        if ob is not None and ob.type == 'ARMATURE' and ob.mode == 'EDIT' and _tool_idname(w.workspace) in TOOLS:
            return ob
    return None


def _signature(rig):
    def at(v):
        return tuple(round(x, 4) for x in v)

    bones = tuple((b.name, at(b.head), at(b.tail)) for b in rig.data.edit_bones)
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
    from . import editor, testdrop, drop
    if editor.busy():
        return
    if not bpy.app.background and not drop._session_handles:
        testdrop.watch()
    rig = _edited_rig()
    if rig is None:
        if STATE["on"]:
            flush()
            STATE["on"], STATE["words"] = False, None
            for w in bpy.context.window_manager.windows:
                with bpy.context.temp_override(window=w):
                    status(w.workspace, False)
            n = waiting()
            if n == 1:
                _say(rpt_("1 asset still waiting, not built: pick Build Rig from Assets to go on"))
            elif n:
                _say(rpt_("%d assets still waiting, not built: pick Build Rig from Assets to go on") % n)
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
            words = tuple((_tool_idname(w.workspace),) for w in bpy.context.window_manager.windows) + words
            # only then: setting it on every tick would redraw the bar 7 times a second
            if words != STATE.get("words") or STATUSBAR_HT_header.draw is not _status_hints:
                for w in bpy.context.window_manager.windows:
                    if _tool_idname(w.workspace) in TOOLS:
                        # a timer has no window of its own: given one, so that the bar is redrawn
                        with bpy.context.temp_override(window=w):
                            status(w.workspace, True)
                STATE["words"] = words
        _open_sidebar()
    picked = tuple(_tool_idname(w.workspace) for w in bpy.context.window_manager.windows)
    # another tool: every place that shows the operators is drawn again
    if picked != STATE.get("picked"):
        STATE["picked"] = picked
        A._redraw()
    # the armature of the guided steps or the asset details is gone: nothing to come back to
    for editor_, data in ((W, W.WZ), (P, P.PE)):
        if editor_.active() and data.get("rig") and data["rig"] not in bpy.data.objects:
            (W.end if editor_ is W else P.end_session)()
    if W.active() or P.active():
        if any(_tool_idname(w.workspace) == MAKE_ID for w in bpy.context.window_manager.windows):
            # the guided steps change nothing of the build session; with the build tool active they are suspended and
            # the session goes on
            return
    # renamed: the same armature under a new name; deleted: nothing to wait for, also when a new one has its name
    if A.ADJ.get("rig") and A.rig_of() is None:
        owner = next((o for o in bpy.data.objects if o.session_uid == A.ADJ.get("rig_uid")), None)
        if owner is not None:
            A.ADJ["rig"] = owner.name
        else:
            if waiting() == 1:
                _say(rpt_("1 armature asset was not built, its armature is gone"))
            elif waiting():
                _say(rpt_("%d armature assets were not built, their armature is gone") % waiting())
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
    """the record of what waits, on the armature (keep.py): read when the session is new, written when it changed; a
    change marks the file as changed"""
    from . import keep
    if A.ADJ.get("rig") != rig.name:
        return
    if not A.ADJ.get("read"):
        A.ADJ["read"] = True
        n, lost = keep.load(bpy.context, rig)
        STATE["kept"] = _kept_signature()
        if lost:
            _say(rpt_("Waiting armature assets: %s") % lost)
        if n:
            A._redraw()
        return
    now = _kept_signature()
    if now != STATE["kept"]:
        STATE["kept"] = now
        keep.write(rig)
        # quitting or opening another file then asks, as for any change
        if A.pending() and not bpy.data.is_dirty:
            wm = bpy.context.window_manager
            if wm.windows:
                with bpy.context.temp_override(window=wm.windows[0]):
                    bpy.ops.ed.undo_push(message="Armature Asset")


def _kept_signature():
    from . import keep
    # without the armature's name and the active asset: picking another one is no change to the file
    return keep.signature()[2:]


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


# --------------------------------------------------------------------------- one Ctrl+Z for a change from Edit Mode
# on the armature, inside the two undo steps only: after an undo or redo that lands on one of them, Edit Mode is entered
# again
RESUME = "bfa_rig_resume_edit"


def _global_step(context, rig, message, marks=()):
    """a whole-file undo step taken in Object Mode, then back into Edit Mode"""
    bpy.ops.object.mode_set(mode='OBJECT')
    marks = dict(marks)
    marks[RESUME] = True
    for k, v in marks.items():
        rig[k] = v
    bpy.ops.ed.undo_push(message=message)
    for k in marks:
        del rig[k]
    bpy.ops.object.mode_set(mode='EDIT')


# on the step before: an undo that lands there picks this tool again (the tool is no part of undo)
TOOL_BACK = "bfa_rig_resume_tool"
TOOL_AFTER = "bfa_rig_redo_tweak"          # on the step after a Build: redo lands on the Tweak tool again
TWEAK = "builtin.select"          # the stock Tweak tool of Armature Edit Mode


def pick_tool(context, idname):
    """set the Armature Edit Mode tool in every window where one of ours is active"""
    for w in context.window_manager.windows:
        ob = w.view_layer.objects.active
        if ob is None or ob.type != 'ARMATURE' or ob.mode != 'EDIT':
            continue          # the operator sets the tool of the mode the window is in
        for a in w.screen.areas:
            region = next((r for r in a.regions if r.type == 'WINDOW'), None) if a.type == 'VIEW_3D' else None
            if region is not None and _tool_idname(w.workspace) in TOOLS:
                with context.temp_override(window=w, area=a, region=region):
                    bpy.ops.wm.tool_set_by_id(name=idname)


def file_step(context, message, work, tweak=False, back=""):
    """runs `work`, a change of the armature's bones AND of what Edit Mode's own undo does not keep (bone collections,
    drivers, weights, parents), so that ONE Ctrl+Z takes it back. Edit Mode's undo holds the edit bones only: stepping
    back over a Build with it would leave the collections and weights behind and can crash, so a whole-file step is
    taken before and after. The step before holds the waiting assets (keep.py), so Ctrl+Z brings them back. The operator
    calling this has no 'UNDO' of its own.
    `work` is all or nothing (restore.py) and takes no steps: when it fails, a step is taken here all the same, because
    an undo step must know the armature data that the restore swapped in. -> what `work` returns.
    `tweak`: when it worked, the Tweak tool is picked (a Build stays in Edit Mode; Ctrl+Z gives the build tool back);
    `back`: the tool an undo of this step picks again"""
    from . import keep, restore
    rig = context.edit_object if context.mode == 'EDIT_ARMATURE' else None
    if rig is not None:
        flush()
        keep.remember_steps(rig)
        back = back or (TOOL_ID if tweak else "")
        _global_step(context, rig, "Before " + message, {TOOL_BACK: back} if back else {})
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
            after = tweak and done == message
            _global_step(context, rig, done, {TOOL_AFTER: True} if after else {})
            if after:
                pick_tool(context, TWEAK)
        else:
            bpy.ops.ed.undo_push(message=done)


def _resume():
    redone = STATE.pop("redone", False)
    for w in bpy.context.window_manager.windows:
        ob = w.view_layer.objects.active
        if ob is not None and ob.type == 'ARMATURE' and ob.get(RESUME):
            del ob[RESUME]
            if ob.mode == 'OBJECT':
                with bpy.context.temp_override(window=w):
                    bpy.ops.object.mode_set(mode='EDIT')
            STATE["sig"] = None
        if ob is None or ob.type != 'ARMATURE':
            continue
        back, after = ob.get(TOOL_BACK), ob.get(TOOL_AFTER)
        for k in (TOOL_BACK, TOOL_AFTER):
            if k in ob:
                del ob[k]
        # undo lands on the step before (the tool that was at work comes back), redo on the step after (Tweak again)
        idname = TWEAK if redone and after else back if back and not redone else None
        a = next((a for a in w.screen.areas if a.type == 'VIEW_3D'), None)
        region = next((r for r in a.regions if r.type == 'WINDOW'), None) if a is not None else None
        if idname and ob.mode == 'EDIT' and region is not None:
            with bpy.context.temp_override(window=w, area=a, region=region):
                bpy.ops.wm.tool_set_by_id(name=idname)
    return None


# --------------------------------------------------------------------------------------------- handlers
@persistent
def _save_pre(*_a):
    from . import testdrop          # a test is never saved: it ends first, as by Back to Make Asset
    if testdrop.rigs() or testdrop.RUNNING:
        testdrop.in_view(testdrop.end)
    flush()


@persistent
def _load_pre(*_a):
    if STATE["on"]:          # else the tool's keys stay in the status bar of the next file, whatever its mode
        for w in bpy.context.window_manager.windows:
            status(w.workspace, False)
    STATE["on"], STATE["sig"], STATE["words"] = False, None, None
    from . import testdrop
    testdrop.LATER.clear()          # names an armature of the file that is left
    testdrop.RUNNING.clear()
    from . import picture
    picture.stop()
    picture.clear()
    W.end()
    P.end_session(quiet=True)
    A.end_session(quiet=True)


@persistent
def _load_post(*_a):
    from . import keep
    from . import testdrop
    if testdrop.rigs() and not bpy.app.background:          # a file that holds a test (an auto save): it is taken out
        bpy.app.timers.register(_drop_test, first_interval=0.1)
    waits = [(o.name, keep.count(o)) for o in bpy.data.objects
             if o.type == 'ARMATURE' and keep.KEY in o and testdrop.MARK not in o]
    if waits and not bpy.app.background:
        name, n = waits[0]
        if n == 1:
            _say(rpt_("1 asset waits for Build on %s: edit it with Build Rig from Assets") % name)
        else:
            _say(rpt_("%d assets wait for Build on %s: edit it with Build Rig from Assets") % (n, name))


def _drop_test():
    from . import testdrop
    testdrop.in_view(lambda context: testdrop.end(context, reopen=False))
    return None


@persistent
def _after_undo(*_a):
    """the file is as it was at another moment: what waits is read again from the armature"""
    from . import testdrop
    testdrop.undone()
    STATE["sig"] = None
    A.ADJ.clear()
    if not bpy.app.background and not bpy.app.timers.is_registered(_resume):
        bpy.app.timers.register(_resume, first_interval=0.0)


@persistent
def _after_redo(*_a):
    STATE["redone"] = True
    _after_undo()


def _handlers():
    h = bpy.app.handlers
    return [(h.save_pre, _save_pre), (h.load_pre, _load_pre), (h.load_post, _load_post),
            (h.undo_post, _after_undo), (h.redo_post, _after_redo)]


# --------------------------------------------------------------------------------------------- the tool
def _draw_settings(context, layout, tool):
    from . import adjust_ui
    adjust_ui.draw_settings(layout, context)


def _draw_make_settings(context, layout, tool):
    from . import adjust_ui
    adjust_ui.draw_make_settings(layout, context)


def _key(type_, value='PRESS', **mods):
    return dict(type=type_, value=value, **mods)


_HANDLE_KEYS = (
    ("bfa_rig.tool_press", _key('LEFTMOUSE', any=True), None),
    # or the mode's own double click would take it
    ("bfa_rig.tool_press", _key('LEFTMOUSE', 'DOUBLE_CLICK', any=True), None),
    ("bfa_rig.tool_hover", _key('MOUSEMOVE', 'ANY', any=True), None),
)


class BFA_RIG_WT_asset(bpy.types.WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'EDIT_ARMATURE'
    bl_idname = TOOL_ID
    bl_label = "Build Rig from Assets"
    bl_description = ("Drag armature assets from the shelf onto your model, then drag their handles and Build.\n"
                      "Double-click another asset to switch to it; G moves the selected handles")
    bl_icon = ICON
    bl_widget = None
    bl_keymap = _HANDLE_KEYS + (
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


class BFA_RIG_WT_make(bpy.types.WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'EDIT_ARMATURE'
    bl_idname = MAKE_ID
    bl_label = "Make Armature Asset"
    bl_description = ("Turn bones of your own into an armature asset for the shelf.\n"
                      "Select the bones, then Start: what is it, where it bends, what plugs in, name and picture")
    bl_icon = ICON_MAKE
    bl_widget = None
    bl_keymap = _HANDLE_KEYS + (
        ("view3d.select_box", _key('LEFTMOUSE', 'CLICK_DRAG'), dict(properties=[("mode", 'SET')])),
        ("bfa_rig.tool_key", _key('RET'), dict(properties=[("action", 'ENTER')])),
        ("bfa_rig.tool_key", _key('NUMPAD_ENTER'), dict(properties=[("action", 'ENTER')])),
        ("bfa_rig.tool_key", _key('ESC'), dict(properties=[("action", 'ESC')])),
        ("bfa_rig.tool_key", _key('BACK_SPACE'), dict(properties=[("action", 'BACK')])),
        ("bfa_rig.tool_key", _key('X'), dict(properties=[("action", 'REMOVE')])),
        ("bfa_rig.tool_key", _key('Z', ctrl=True), dict(properties=[("action", 'UNDO')])),
        ("bfa_rig.tool_key", _key('Z', ctrl=True, shift=True), dict(properties=[("action", 'REDO')])),
    )
    draw_settings = _draw_make_settings


_screen_keys = []


def register():
    bpy.utils.register_tool(BFA_RIG_WT_asset, separator=True, group=False)
    bpy.utils.register_tool(BFA_RIG_WT_make, after={TOOL_ID}, group=False)
    for lst, fn in _handlers():
        if fn not in lst:
            lst.append(fn)
    if not bpy.app.background:
        from . import overlay
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(overlay.draw_view, (), 'WINDOW', 'POST_VIEW'))
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(overlay.draw_pixel, (), 'WINDOW', 'POST_PIXEL'))
        bpy.app.timers.register(_tick, first_interval=0.2, persistent=True)
    kc = bpy.context.window_manager.keyconfigs.addon
    # Ctrl+Z over the sidebar or the tool shelf must not undo the file while handles wait; the operator passes through
    # otherwise
    if kc is not None:
        km = kc.keymaps.new(name="Screen", space_type='EMPTY')
        for shift, action in ((False, 'UNDO'), (True, 'REDO')):
            kmi = km.keymap_items.new("bfa_rig.tool_key", 'Z', 'PRESS', ctrl=True, shift=shift)
            kmi.properties.action = action
            _screen_keys.append((km, kmi))
        # over every other editor and region: ends the hover the 3D View left behind (editor.py)
        _screen_keys.append((km, km.keymap_items.new("bfa_rig.tool_leave", 'MOUSEMOVE', 'ANY', any=True)))


def unregister():
    for fn in (_tick, _resume, _drop_test):
        if bpy.app.timers.is_registered(fn):
            bpy.app.timers.unregister(fn)
    flush()          # a change of the last moment, which the timer has not stored yet
    # else no tool is active in the tool bar until the artist picks one
    pick_tool(bpy.context, TWEAK)
    for w in bpy.context.window_manager.windows:
        status(w.workspace, False)
    STATE["on"], STATE["sig"], STATE["tab_done"], STATE["words"] = False, None, False, None
    for h in _handles:
        bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
    _handles.clear()
    for km, kmi in _screen_keys:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):          # the key configuration is already gone at quit
            pass
    _screen_keys.clear()
    for lst, fn in _handlers():
        if fn in lst:
            lst.remove(fn)
    A.end_session(quiet=True)
    bpy.utils.unregister_tool(BFA_RIG_WT_make)
    bpy.utils.unregister_tool(BFA_RIG_WT_asset)


def ensure(context, rig=None, idname=TOOL_ID):
    """Armature Edit Mode on `rig` (the armature being edited when None) with the tool `idname` active"""
    if rig is not None and context.edit_object != rig:
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        for o in context.view_layer.objects:
            o.select_set(o == rig)
        context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
    if context.mode == 'EDIT_ARMATURE' and which(context) != idname:
        activate(context, idname)
