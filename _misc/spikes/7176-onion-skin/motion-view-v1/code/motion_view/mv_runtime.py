"""Motion View: the runtime. Owns the cache, the drawer, the handlers and the timer.
Nothing here is registered while the overlay is off: enable() adds the handlers, disable() removes every one of them."""
import time
import numpy as np
import bpy
from bpy.app.handlers import persistent
from . import mv_cache as C
from . import mv_paths as P
from . import mv_draw as D


class CfgView:
    """reads the property group, hands the drawing and cache code plain values (colours as tuples, pins as tuples)"""

    def __init__(self, pg, rt):
        object.__setattr__(self, "_pg", pg)
        object.__setattr__(self, "_rt", rt)

    def __setattr__(self, n, v):
        setattr(self._pg, n, v)

    def __getattr__(self, n):
        if n == "ghost_pins":
            s = self._pg.ghost_pins_str
            return tuple(int(x) for x in s.split(",") if x.strip().lstrip("-").isdigit())
        if n == "path_pins":
            return tuple(self._rt.pins)
        v = getattr(self._pg, n)
        if hasattr(v, "__len__") and not isinstance(v, str):
            return tuple(v)
        return v


class Runtime:
    def __init__(self):
        self.cfg = None
        self.cache = None
        self.drawer = None
        self.active = False
        self.pins = []              # [(armature name, bone name)]
        self.sel_bones = {}         # arm name -> [bone names]
        self.specs = []
        self.dirty_flag = False
        self.targets_flag = True
        self.last_update = 0.0
        self.last_targets = 0.0
        self.handles = []
        self.stash = None
        self._mask_memo = {}
        self.log = []
        self.counters = dict(handler_calls=0, handler_work=0, timer_calls=0, timer_work=0, scans=0)
        self.drag_ms = []
        self.last_status = ""

    # ---- lifecycle ----------------------------------------------------------------------------------------------
    def setup(self, cfg, scene):
        self.cfg = cfg
        self.cache = C.PoseCache(scene)
        self.drawer = D.Drawer(self)

    def enable(self, context=None):
        if self.active:
            return
        context = context or bpy.context
        try:
            same = self.cache is not None and self.cache.scene == context.scene
        except ReferenceError:                                # REVIEW: the stored scene can be freed by undo or file load
            same = False
        if not same:
            self.cache = C.PoseCache(context.scene)
            self.drawer.clear()
        self.cache.ev.sweep()
        self.active = True
        D.ERR["text"], D.ERR["count"] = None, 0
        D.reset_shaders()
        self.handles = [
            bpy.types.SpaceView3D.draw_handler_add(self.drawer.view_cb, (), 'WINDOW', 'POST_VIEW'),
            bpy.types.SpaceView3D.draw_handler_add(self.drawer.pixel_cb, (), 'WINDOW', 'POST_PIXEL'),
        ]
        for lst, fn in self._handler_list():
            if fn not in lst:
                lst.append(fn)
        if not bpy.app.timers.is_registered(timer_tick):
            bpy.app.timers.register(timer_tick, first_interval=0.05, persistent=True)
        self.targets_flag = True
        self.refresh_targets(context)
        self.redraw()

    def disable(self):
        if not self.active and not self.handles:
            return
        self.active = False
        for h in self.handles:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
            except Exception:
                pass
        self.handles = []
        for lst, fn in self._handler_list():
            while fn in lst:
                lst.remove(fn)
        if bpy.app.timers.is_registered(timer_tick):
            bpy.app.timers.unregister(timer_tick)
        if self.cache:
            self.cache.drop_all()
        if self.drawer:
            self.drawer.clear()
        P.TakeOver.release()
        self.redraw()

    def _handler_list(self):
        H = bpy.app.handlers
        return [(H.depsgraph_update_post, on_depsgraph), (H.frame_change_post, on_frame), (H.undo_post, on_undo), (H.redo_post, on_undo)]

    def redraw(self):
        try:
            for win in bpy.context.window_manager.windows:
                for a in win.screen.areas:
                    if a.type == 'VIEW_3D':
                        a.tag_redraw()
        except Exception:
            pass

    # ---- what to track -------------------------------------------------------------------------------------------
    def refresh_targets(self, context):
        cfg, cache = self.cfg, self.cache
        sc = context.scene
        cache.budget = float(cfg.budget_mb)
        cache.ev.method = cfg.eval_method
        arm = C.character_of(context)
        if arm is not None:
            cache.track_arm(arm)
            cache.track_meshes(arm)
        for n, a in list(cache.arms.items()):
            ob = bpy.data.objects.get(n)
            if ob is None:
                del cache.arms[n]
                continue
            if cache.check_topology(ob):
                cache.mesh_arms.pop(n, None)
                cache.track_meshes(ob)
        # selected bones
        self.sel_bones = {}
        for n in cache.arms:
            ob = bpy.data.objects.get(n)
            if ob and ob.pose:
                self.sel_bones[n] = [pb.name for pb in ob.pose.bones if pb.select and not pb.bone.hide]
        # objects that carry a path
        if cfg.paths_on:
            keep = set()
            for ob in P.wanted_objects(context, cfg):
                cache.track_obj(ob)
                keep.add(ob.name)
            for n in [n for n in cache.objs if n not in keep]:
                del cache.objs[n]
        else:
            cache.objs.clear()
        self.specs = P.collect_specs(context, cfg, cache, self.pins) if cfg.paths_on else []
        # needs
        cache.need_bones = {}
        for n, a in cache.arms.items():
            need = set()
            for sp in self.specs:
                if sp.kind == 'BONE' and sp.owner == n:
                    need.add(a.bidx[sp.bone])
            if cfg.ghost_on and cfg.ghost_style == 'BONES':
                need = set(range(len(a.bnames)))
            cache.need_bones[n] = need
        cache.want_mesh = set()
        if cfg.ghost_on and cfg.ghost_style != 'BONES':
            for n in cache.arms:
                for f, side, rank, cnt in D.ghost_frames(cfg, cache, sc, n, self.sel_bones.get(n, ())):
                    cache.want_mesh.add(f)
        else:
            for mc in cache.meshes.values():
                mc.pos.clear(); mc.valid.clear(); mc.ver.clear()
        # window
        f0, f1 = self._base_window(sc)
        for sp in self.specs:
            ob = bpy.data.objects.get(sp.owner)
            if ob is not None:
                a0, a1, _ = P.path_range(cfg, sc, ob, sp.kind == 'BONE')
                f0, f1 = min(f0, a0), max(f1, a1)
        for f in cache.want_mesh:
            f0, f1 = min(f0, f), max(f1, f)
        cache.trim_wanted()
        cache.set_window(f0, f1)
        self.targets_flag = False
        self.last_targets = time.time()

    def _base_window(self, sc):
        cfg = self.cfg
        if cfg.range_mode == 'SCENE':
            if sc.use_preview_range:
                return sc.frame_preview_start, sc.frame_preview_end
            return sc.frame_start, sc.frame_end
        return sc.frame_current - int(cfg.around), sc.frame_current + int(cfg.around)

    def part_mask(self, mc, ob, a, bones):
        key = (mc.name, tuple(bones), mc.nverts)
        m = self._mask_memo.get(key)
        if m is None:
            m, _ = C.selected_part_mask(mc, ob, a, bones)
            self._mask_memo = {key: m}
        return m

    # ---- events --------------------------------------------------------------------------------------------------
    def playing(self):
        try:
            return bool(bpy.context.screen and bpy.context.screen.is_animation_playing)
        except Exception:
            return False

    def tick(self, context=None):
        """one timer slice: scan edits after a quiet moment, retarget, fill for up to ~25 ms. Returns the next interval."""
        context = context or bpy.context
        self.counters["timer_calls"] += 1
        if not self.active:
            return None
        if self.playing():
            return 0.25
        now = time.time()
        worked = False
        if self.dirty_flag and now - self.last_update < 0.12:
            return 0.05                                       # REVIEW: updates are still arriving (a modal transform): do not fill now
        if self.dirty_flag and now - self.last_update >= 0.12:
            self.dirty_flag = False
            ev = self.cache.scan_changes()
            self.counters["scans"] += 1
            worked = True
            self.log.append(("scan", len(ev)))
        if self.targets_flag or now - self.last_targets > 0.25:
            self.refresh_targets(context)
        n = self.cache.fill_slice(0.025)
        if n:
            worked = True
        if worked:
            self.counters["timer_work"] += 1
            self.redraw()
        return 0.02 if self.cache.pending() or self.dirty_flag else 0.25


RT = Runtime()


def timer_tick():
    try:
        return RT.tick()
    except Exception:
        import traceback
        D.ERR["text"] = D.ERR["text"] or traceback.format_exc()
        print("Motion View timer error:\n" + traceback.format_exc())
        return 1.0


def on_depsgraph(scene, depsgraph):
    RT.counters["handler_calls"] += 1
    if not RT.active or RT.cache.filling or depsgraph.scene.name.startswith(C.HID) or depsgraph.scene != RT.cache.scene:
        return
    if RT.playing():
        return
    tracked = RT.cache
    for i, u in enumerate(depsgraph.updates):
        if i > 80:
            break
        idb = u.id
        nm = getattr(idb, "name", "")
        if idb.__class__.__name__ in ("Action", "Armature", "Mesh", "Camera") or nm in tracked.arms or nm in tracked.objs or nm in tracked.meshes:
            RT.dirty_flag = True
            RT.last_update = time.time()
            RT.counters["handler_work"] += 1
            break


def on_frame(scene, depsgraph=None):
    RT.counters["handler_calls"] += 1
    if RT.active:
        RT.targets_flag = True


def on_undo(*a):
    RT.counters["handler_calls"] += 1
    if RT.active:
        # REVIEW: memfile undo frees and re-reads a changed Scene: the stored reference dies (ReferenceError in every later fill,
        # measured: scrub, key, Ctrl+Z -> "Motion View error" and a stale cache for good). Point the cache at the current scene again.
        sc = bpy.context.scene
        RT.cache.scene = sc
        RT.cache.ev.scene = sc
        RT.cache.ev.sweep()
        RT.dirty_flag = True
        RT.last_update = 0.0
        RT.targets_flag = True


@persistent
def on_save_pre(*a):
    """leave nothing of ours in the saved file: the hidden scene (if a fill is in flight) and the overlay flag we changed.
    (Tested: window-manager properties are not written to .blend files, so there is nothing else to remove.)"""
    if RT.cache:
        RT.cache.ev.sweep()
    P.TakeOver.release()


@persistent
def on_save_post(*a):
    if RT.active and RT.cfg is not None and RT.cfg.take_over:
        P.TakeOver.apply()


@persistent
def on_load_pre(*a):
    if RT.active:
        RT.disable()


@persistent
def on_load_post(*a):
    wm = bpy.context.window_manager
    RT.cache = None
    if hasattr(wm, "motion_view"):
        pg = wm.motion_view
        RT.setup(CfgView(pg, RT), bpy.context.scene)
        RT.pins = []
        if pg.enabled:                                        # REVIEW: on_load_pre switched the runtime off but the toggle stayed on
            try:
                RT.enable(bpy.context)
                if pg.take_over:
                    P.TakeOver.apply()
            except Exception as e:
                print("Motion View: could not switch back on after loading:", repr(e))
                pg.enabled = False


def install_file_handlers():
    H = bpy.app.handlers
    for lst, fn in ((H.save_pre, on_save_pre), (H.save_post, on_save_post), (H.load_pre, on_load_pre), (H.load_post, on_load_post)):
        if fn not in lst:
            lst.append(fn)


def remove_file_handlers():
    H = bpy.app.handlers
    for lst, fn in ((H.save_pre, on_save_pre), (H.save_post, on_save_post), (H.load_pre, on_load_pre), (H.load_post, on_load_post)):
        while fn in lst:
            lst.remove(fn)


def handler_inventory():
    """names of our handlers / timer / draw handles currently installed (the 'everything off = nothing runs' test)"""
    H = bpy.app.handlers
    out = []
    for name in ("depsgraph_update_post", "frame_change_post", "undo_post", "redo_post", "save_pre", "save_post", "load_pre", "load_post"):
        for f in getattr(H, name):
            if getattr(f, "__module__", "").startswith(__package__ or "motion_view"):
                out.append((name, f.__name__))
    if bpy.app.timers.is_registered(timer_tick):
        out.append(("timer", "timer_tick"))
    for h in RT.handles:
        out.append(("draw", "handle"))
    return out
