"""Motion View v2: the gizmo route. ONE custom gizmo in a persistent gizmo group makes the path handles work with ANY active tool, with
hover highlight, like a transform gizmo.

How it hooks in: test_select(context, location) runs the hit test (mv_edit.pick) and returns 0 on a hit, -1 on none (that is what makes
Blender highlight the gizmo and send the press to it); invoke / modal / exit drive a PathGesture (exit(cancel=True) is Esc / right mouse).
Return values: invoke returns {'RUNNING_MODAL'} to keep the gesture, {'CANCELLED'} to refuse it (the message goes to the status bar);
modal returns {'RUNNING_MODAL'} (the tweak handler ends it on release).
Why the gizmo draws nothing itself: the add-on's draw handler already draws everything (keys, handles, ghosts, fades), so drawing does not
depend on the gizmo working; the gizmo is only an input device.
Safety: every callback goes through run(): the first exception prints the traceback once, sets RT.gizmo_failed (the group stops polling, the
tool route still works) and cancels a running gesture exactly, so nothing stays half written.

Native mapping: a C++ gizmo group for the 3D View (WM_gizmogrouptype with a poll on the overlay flags) holding a gizmo with test_select,
invoke, modal and exit; the points drawn by the gizmo itself (select buffer for picking). The run() guard and gizmo_failed disappear.
"""
import functools
import traceback
import bpy
from .mv_runtime import RT
from . import mv_edit as E
from . import mv_gesture as G
from . import mv_log as LOG

# the group options asked for in the design. If a real window shows that test_select is not called for a 3D group without a draw_select,
# try the 2D variant: GROUP_OPTIONS = {'PERSISTENT', 'SHOW_MODAL_ALL'}.
GROUP_OPTIONS = {'3D', 'PERSISTENT', 'SHOW_MODAL_ALL'}
_STATE = {"gesture": None, "printed": False, "hover_region": None, "poll": {}}


def _region_id(context):
    """REVIEW3: the region being polled / drawn / hit-tested (as_pointer), or None for a stand-in context (tests)"""
    r = getattr(context, "region", None) if context is not None else None
    try:
        return r.as_pointer() if r is not None else None
    except Exception:   # a stand-in region without as_pointer: treat as "this region"
        return None


def _hover_region_is(context):
    """REVIEW3: True when `context` is the region whose test_select set the hover (or when either side is unknown). Every 3D view region,
    quad view included, has its own gizmo map and its own instance of this gizmo, and RT.redraw() redraws all of them: the gizmo of a
    region the mouse is NOT in is never highlighted, so without this check its draw cleared the hover the other region had just set."""
    rid, hid = _region_id(context), _STATE["hover_region"]
    return rid is None or hid is None or rid == hid


def _fail(where):
    """First exception: print once, switch the gizmo off, cancel a running gesture so the f-curves are exactly as before, drop the hover.
    PROTOTYPE ONLY: Python callbacks can raise at any time; a C++ gizmo cannot half-fail like this."""
    RT.gizmo_failed = True
    LOG.log("exception", where="gizmo." + where, text=traceback.format_exc())
    if not _STATE["printed"]:
        _STATE["printed"] = True
        print("Motion View gizmo error in %s (the gizmo is switched off; the Motion Path tool still works):\n%s" % (where, traceback.format_exc()))
    g = _STATE["gesture"]
    _STATE["gesture"] = None
    if g is not None:
        try:
            g.cancel()                                    # leaves the f-curves exactly as they were
        except Exception:   # cancelling must not hide the original error: print it too
            traceback.print_exc()
    RT.hover = None
    RT.fades.clear()
    RT.edit = None


def run(default, fn, *a):
    """call fn(*a); the first exception switches the gizmo off (see _fail). Blender reads the argument count of the gizmo methods,
    so the methods below have their real signatures and call this."""
    if RT.gizmo_failed:
        return default
    try:
        return fn(*a)
    except Exception:   # the guard: no exception may reach Blender from a gizmo callback
        _fail(getattr(fn, "__name__", "callback"))
        return default


def _mxy(event):
    return (float(event.mouse_region_x), float(event.mouse_region_y))


def view_allows(context, need_gizmos=True):
    """REVIEW2: the 3D view shows the paths (Overlays on) and, for the gizmo, its header Gizmos toggle is on. Before, a hidden path still
    took every press on its points (measured: test_select hit with Overlays off and with Gizmos off), like a transform gizmo would not."""
    sd = getattr(context, "space_data", None)
    if sd is None or getattr(sd, "type", 'VIEW_3D') != 'VIEW_3D':
        return True
    ov = getattr(sd, "overlay", None)
    if ov is not None and not getattr(ov, "show_overlays", True):
        return False
    if need_gizmos and not getattr(sd, "show_gizmo", True):
        return False
    return True


def active_for(context):
    cfg = RT.cfg
    return bool(RT.active and cfg is not None and cfg.paths_on and cfg.path_edit and not RT.gizmo_failed
                and view_allows(context))                  # REVIEW2


class MV_GT_path(bpy.types.Gizmo):
    """The one gizmo. Its methods have their real signatures (Blender reads the argument count when registering) and call run() with the work."""
    bl_idname = "MV_GT_path"

    def test_select(self, context, location):
        return run(-1, _test_select, context, location)

    def draw(self, context):
        # PROTOTYPE ONLY: Blender tells a Python gizmo nothing when the mouse leaves the region (test_select is simply not called again).
        # The highlight state is readable here, and a redraw follows the change (ED_screen_set_active_region clears the highlight of the
        # region left and tags it for redraw), so the stale hover is cleared (it then fades out). REVIEW3: only in the region that set the
        # hover (see _hover_region_is). A native gizmo keeps no separate hover: it draws from its own highlight state, nothing goes stale.
        if RT.hover is not None and RT.edit is None and not getattr(self, "is_highlight", True) and _hover_region_is(context):
            run(None, RT.set_hover, None)
        pass                                               # the add-on's draw handler draws the handles, keys and highlights

    def invoke(self, context, event):
        return run({'CANCELLED'}, _invoke, context, event)

    def modal(self, context, event, tweak):
        return run({'CANCELLED'}, _modal, context, event)

    def exit(self, context, cancel):
        return run(None, _exit, context, cancel)


def _test_select(context, location):
    """Return 0 on a hit (Blender highlights the gizmo and sends the press to it), -1 otherwise. While a gesture runs it keeps returning 0.
    When the view hides the paths (Overlays or Gizmos off) there is no hit and a stale hover is cleared."""
    if RT.edit is not None:
        return 0
    if not active_for(context):
        if RT.hover is not None:                           # REVIEW2: no stale highlight / edit ghost once the view hides the paths
            RT.set_hover(None)                             # (fades out, see mv_fade)
        return -1
    _STATE["hover_region"] = _region_id(context)           # REVIEW3: the hover belongs to this region (see _hover_region_is)
    hit = G.update_hover(RT, context.region, context.region_data, location)
    return 0 if hit is not None else -1


def _invoke(context, event):
    """Press on a hit: create the PathGesture and start it. {'CANCELLED'} refuses (the reason goes to the status bar), {'RUNNING_MODAL'} keeps the gizmo modal."""
    hit = RT.hover
    if hit is None:
        hit = G.update_hover(RT, context.region, context.region_data, _mxy(event))
    if hit is None:
        LOG.log("press", route="gizmo", hit_kind=None)
        return {'CANCELLED'}
    LOG.log("press", route="gizmo", **LOG.hit_info(hit))
    g = G.PathGesture(RT, context.region, context.region_data, hit, _mxy(event), event.shift, event.ctrl, event.alt)
    ok = g.start()
    _STATE["gesture"] = g
    if not ok:
        try:
            context.workspace.status_text_set(g.message or None)
        except Exception:   # the status bar is a courtesy
            pass
        _STATE["gesture"] = None
        RT.edit = None
        return {'CANCELLED'}
    try:
        context.workspace.status_text_set(g.status_text())
    except Exception:   # the status bar is a courtesy
        pass
    return {'RUNNING_MODAL'}


def _modal(context, event):
    g = _STATE["gesture"]
    if g is None:
        return {'CANCELLED'}
    g.move(_mxy(event), event.alt)
    if context.area:
        context.area.tag_redraw()
    return {'RUNNING_MODAL'}


def _exit(context, cancel):
    """End of the tweak: cancel = Esc / right mouse (restore exactly), else release: a drag is one undo step (pushed here because a gizmo has no
    operator undo flag), a click selects."""
    g = _STATE["gesture"]
    _STATE["gesture"] = None
    if g is None:
        return None
    try:
        context.workspace.status_text_set(None)
    except Exception:   # the status bar is a courtesy
        pass
    if cancel:
        g.cancel()
        return None
    res = g.release()
    if res in ('DONE', 'INSERT'):
        try:
            bpy.ops.ed.undo_push(message="Motion View: %s" % (g.kind or "edit").replace("_", " ").title())   # one undo step per gesture
        except Exception:   # PROTOTYPE ONLY: undo push from a gizmo exit; native gestures push undo themselves
            pass
    return None


def _log_poll(context, ok, cfg):
    """REVIEW4: one log line whenever the group's poll changes in a region, with the reason. A press on a key that does not select it while
    the poll is false never reaches the add-on (Blender sends it to the active tool), so without this line the log showed nothing at all
    for the most likely causes of "I could not select any key": Path Handles unticked, the header Gizmos or Overlays toggle off, Tool mode."""
    try:
        rid = _region_id(context)
        seen = _STATE["poll"]
        if seen.get(rid) == ok:
            return
        n = seen.setdefault("_n", {}).setdefault(rid, len(seen["_n"]) + 1)
        seen[rid] = ok
        if ok:
            why = ""
        elif not RT.active or cfg is None:
            why = "Motion View is off"
        elif not cfg.paths_on:
            why = "Motion Paths off"
        elif not cfg.path_edit:
            why = "Path Handles off"
        elif RT.gizmo_failed:
            why = "the gizmo failed (see the exception line)"
        elif cfg.handles_mode != 'GIZMO':
            why = "handles only with the Motion Path tool"
        else:
            sd = getattr(context, "space_data", None)
            ov = getattr(sd, "overlay", None)
            why = "the view's Overlays are off" if ov is not None and not ov.show_overlays else "the view's Gizmos toggle is off"
        LOG.log("gizmo_poll", ok=bool(ok), why=why, view=n)
    except Exception:   # the log must never break the poll
        pass


class MV_GGT_path(bpy.types.GizmoGroup):
    """Persistent 3D gizmo group holding the one gizmo. poll reads only the runtime, never bpy data (it may clear a stale hover, which requests one redraw) and false whenever handles cannot be
    grabbed (off, tool mode, failed, view hides them): then no key is taken from other tools."""
    bl_idname = "MV_GGT_path"
    bl_label = "Motion View Path Handles"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = GROUP_OPTIONS

    @classmethod
    def poll(cls, context):
        cfg = RT.cfg
        live = bool(RT.active and cfg is not None and cfg.paths_on and cfg.path_edit and not RT.gizmo_failed)
        ok = bool(live and cfg.handles_mode == 'GIZMO' and view_allows(context))   # REVIEW2: Overlays off / header Gizmos off: no handles
        # REVIEW3: clear a stale hover only when it is ours to clear. This poll runs on EVERY redraw of EVERY 3D view region, in Tool mode
        # too: there it is always False, and clearing here wiped the tool route's hover right after each mouse move (highlight gone at
        # once, handles of a hovered key gone 0.45 s later, right-click menu never opening). A view whose Overlays / Gizmos are off clears
        # only the hover it set itself, not the one of the view under the mouse.
        if not ok and RT.hover is not None and RT.edit is None:
            if not live or (cfg.handles_mode == 'GIZMO' and _hover_region_is(context)):
                RT.set_hover(None)                         # the group stops being polled: the hover fades out instead of staying set
        if LOG.enabled():
            _log_poll(context, ok, cfg)
        return ok

    def setup(self, context):
        try:
            gz = self.gizmos.new(MV_GT_path.bl_idname)
            gz.use_draw_modal = True
            self._gz = gz
        except Exception:   # a gizmo that cannot be created switches the gizmo route off; the tool route remains
            _fail("setup")


CLASSES = (MV_GT_path, MV_GGT_path)
