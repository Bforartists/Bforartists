"""Motion View: the runtime. Owns the cache, the drawer, the handlers and the timer.

What: Runtime (one global instance, RT) switches everything on and off (enable / disable add and remove EVERY handler, the timer and the draw
handles: off means nothing runs), decides what to track (refresh_targets: the character, the selected / pinned bones and objects, the window
of frames, which mesh frames the ghosts and the edit ghost need), runs the timer slice (scan edits after a quiet moment, fill the cache within
a time budget, drive the hover fades), and keeps the editing state (selection, hover, running gesture).
Why a quiet moment before scanning: it stands in for "not during a modal transform"; filling while the user transforms would link the hidden
scene mid-transform.
Handlers: depsgraph_update_post marks a scan (only for tracked ids), frame_change_post retargets, undo / redo re-point the cache at the current
scene (memfile undo frees the old one), file handlers leave nothing of ours in a saved file.

Native mapping: no runtime object. The overlay engine redraws from its own draw manager cache; change notifications come from the
animation system, undo from the global undo (no scene to re-point); the timer slice becomes the depsgraph evaluation itself.
"""
import time
import numpy as np
import bpy
from bpy.app.handlers import persistent
from . import mv_cache as C
from . import mv_paths as P
from . import mv_draw as D
from .mv_fade import Fades
from .mv_editghost import EditGhost
from . import mv_log as LOG
from . import mv_theme as TH


class CfgView:
    """reads the property group, hands the drawing and cache code plain values (colours as tuples, pins as tuples)"""

    def __init__(self, pg, rt):
        object.__setattr__(self, "_pg", pg)
        object.__setattr__(self, "_rt", rt)

    def __setattr__(self, n, v):
        setattr(self._pg, n, v)

    def __getattr__(self, n):
        """Read a setting as a plain value (colours and pins as tuples) so the drawing and cache code never touch RNA types."""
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
    """The single global state of the add-on (see the module docstring). RT is the only instance; tests and the UI read it directly."""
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
        # v2: editing state
        self.sel = {}               # path key -> {frames}: the selected keys of the paths (mirrored to the f-curve keys)
        self.hover = None           # mv_edit.Hit under the mouse (set by the gizmo's test_select or the tool's hover operator)
        self.fades = Fades()        # hover fades (mv_fade): ('hl', path key, kind, frame, side), ('handles', path key, frame), ('ghost', slot id), ('onion', 'edit')   # REVIEW4: v3 keys
        self.eg = EditGhost(self.fades)   # v3: the edit ghost as one entity (settle delay, crossfade, gesture-bound) and the Follows Edit centre
        self.moving = {}            # v3.1: subject name -> time of its last non-frame update (a transform in progress): its ghosts are hidden until the scan
        self._last_frame_seen = None
        self._static_memo = {}
        self._msig = {}             # REVIEW5: subject name -> its pose / world matrix at the last update (see moved())
        self._kscan = {}            # REVIEW6: subject name -> its f-curve snapshot (mv_cache.scan_object) at the last look, see on_depsgraph
        self.stale_spans = {}       # REVIEW6: subject name -> [(lo, hi)]: frames a key edit made stale; their onion skins wait for the scan
        self.ghost_arms = []        # v3.1: names of the armatures (characters) that get onion skins (see mv_paths.ghost_subjects)
        self.ghost_leaving = []     # subjects fading out
        self.subject_names = set()
        self.ghost_objs = []        # v3: names of the animated objects that get onion skins (selected / pinned meshes)
        self.last_selected = None   # v3: (spec key, frame) of the most recently selected key: the one ghost of "On Selected Keys"
        self.prefetch_center = None  # v4: the frame the hover prefetch is centred on (fill nearest-first from here)
        self.pickcache = None       # projected candidate points for pick() (mv_edit._pick_cache)
        self.pick_stats = dict(hits=0, builds=0)
        self.redraw_requests = 0    # counted so a test can prove that nothing asks for a redraw while idle
        self._was_fading = False
        self.edit = None            # the running mv_edit.EditSession (a gesture) or None
        self.edit_kind = None
        self.edit_text = ""         # text drawn near the cursor ("frame 12 -> 15")
        self.edit_text_pos = (0, 0)
        self.gizmo_failed = False   # set when the Python gizmo raised once: it stops polling, the tool route still works
        self.hmemo = {}             # (path key, frame) -> (cache revision, handle points)
        self.refmemo = {}           # path key -> (refusal text or None,)
        self.thin_note = {}         # armature name -> N when the Keyframes ghosts show every Nth key
        self.edit_ghost_frames = set()

    # ---- lifecycle ----------------------------------------------------------------------------------------------
    def setup(self, cfg, scene):
        self.cfg = cfg
        self.cache = C.PoseCache(scene)
        self.drawer = D.Drawer(self)

    def enable(self, context=None):
        """Install the draw handles, the handlers and the timer. Guards against a freed scene (undo / file load free it)."""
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
        """Remove every handler, the timer and the draw handles, drop the cache and the hidden scene, give back Take Over: off means nothing runs."""
        if not self.active and not self.handles:
            return
        self.active = False
        for h in self.handles:
            try:
                bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
            except Exception:   # the handle may be invalid after a file load: removing is best effort
                pass
        self.handles = []
        self.hover = self.edit = None
        self.pickcache = None
        self.fades.clear()
        self.eg = EditGhost(self.fades)
        self.edit_text = ""
        self.edit_ghost_frames = set()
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

    def cur_frame(self):
        try:
            return bpy.context.scene.frame_current
        except Exception:   # no context scene (file load): the cache's scene
            return self.cache.scene.frame_current if self.cache else 0

    def set_hover(self, hit):
        """the one place that sets a new hover (disable() and the gizmo's failure path only reset it): starts the fade-in of what the hit shows
        (highlight, handles of the key) and the fade-out of what it replaced. Handles wait HOVER_GRACE before fading out so the mouse can travel
        from a key to its handle dot. REVIEW4: the edit ghost is not started here since v3, only its dwell (EditGhost.hover)."""
        prev = self.hover
        self.hover = hit
        if hit is not None and getattr(self.cfg, "edit_ghost", 'OFF') != 'OFF' and (
                prev is None or prev.spec.key != hit.spec.key or self.prefetch_center is None or abs(int(hit.frame) - self.prefetch_center) >= 3):
            self.targets_flag = True                  # v4: the prefetch window around the hovered frame moves: refresh what the cache is asked for now
        want = set()
        if hit is not None:
            sk, f = hit.spec.key, int(hit.frame)
            want.add(('hl', sk, hit.kind, f, hit.side))
            if hit.kind in ('KEY', 'HANDLE_L', 'HANDLE_R'):
                want.add(('handles', sk, f))
        for k in want:
            self.fades.set_target(k, True)
        for fam in ('hl', 'handles'):
            for k in self.fades.keys(fam):
                if k not in want:
                    self.fades.set_target(k, False, grace=TH.HOVER_GRACE if fam != 'hl' else 0.0)
        # v3: the edit ghost is NOT started here: the point must rest for HOVER_DWELL first (EditGhost.poll, from the timer)
        self.eg.hover((hit.spec.key, int(hit.frame)) if hit is not None else None)
        changed = (hit is None) != (prev is None) or (hit is not None and not hit.same(prev))
        if changed:
            self.wake()
            self.redraw()
            if LOG.enabled():                                  # REVIEW4: what the hit test saw (a click logs nothing when nothing was hit)
                LOG.log("hover", **(LOG.hit_info(hit) or dict(hit_kind=None)))

    def wake(self):
        """PROTOTYPE ONLY: a Python timer cannot change its interval from outside, so restart it to get ~60 Hz ticks while a fade runs.
        The native version animates with a region timer / the overlay engine and has no polling at all."""
        try:
            if self.active and bpy.app.timers.is_registered(timer_tick):
                bpy.app.timers.unregister(timer_tick)
                bpy.app.timers.register(timer_tick, first_interval=0.016, persistent=True)
        except Exception:   # PROTOTYPE ONLY: restarting the timer to change its interval; native code animates with a region timer
            pass

    def redraw(self):
        """Tag every 3D view for redraw. Counted (redraw_requests) so a test can prove that an idle runtime asks for none."""
        self.redraw_requests += 1
        try:
            for win in bpy.context.window_manager.windows:
                for a in win.screen.areas:
                    if a.type == 'VIEW_3D':
                        a.tag_redraw()
        except Exception:   # no window manager (background, closing): nothing to redraw
            pass

    # ---- what to track -------------------------------------------------------------------------------------------
    def refresh_targets(self, context):
        """Work out what to track from the context: the character, the shown paths (selection, pins, camera), what each needs from the cache (bones,
        mesh frames for ghosts and for the edit ghost), and the frame window. Cheap enough for every 0.25 s; the cache ignores an unchanged window."""
        cfg, cache = self.cfg, self.cache
        sc = context.scene
        cache.budget = float(cfg.budget_mb)
        cache.ev.method = cfg.eval_method
        arm = C.character_of(context)
        sub_arms, sub_objs = P.ghost_subjects(context, cfg, self.pins) if cfg.ghost_on else ([], [])
        pinned_arms = [bpy.data.objects[p[0]] for p in self.pins if len(p) > 1 and p[1] is not None and p[0] in bpy.data.objects]
        for a_ in [arm] + sub_arms + pinned_arms:               # v3.1: the character of the path context, every onion skin subject, every pinned bone's armature
            if a_ is not None:
                cache.track_arm(a_)
                cache.track_meshes(a_)
        keep_arms = {a_.name for a_ in [arm] + sub_arms + pinned_arms if a_ is not None}
        keep_arms |= {k[1] for k in self.fades.keys("subj") if self.fades.alive(k)}      # a subject still fading out is drawn from its cached frames
        for n in [n for n in cache.arms if n not in keep_arms]:  # an armature nobody needs any more costs no bone fills
            del cache.arms[n]
            cache.mesh_arms.pop(n, None)
        for n, a in list(cache.arms.items()):
            ob = bpy.data.objects.get(n)
            if ob is None:
                del cache.arms[n]
                continue
            if cache.check_topology(ob):
                cache.mesh_arms.pop(n, None)
                cache.track_meshes(ob)
        # REVIEW5: the character MeshCaches of an armature dropped above stayed in cache.meshes with their frames marked valid. Nothing scans an
        # armature that is not tracked, so a key edit made meanwhile (Dope Sheet / Graph Editor with the Ball active) left them stale: measured
        # 0.415 m (walk) / 0.400 m (Rigify) between the drawn ghost and the real pose after the armature became active again. They also stayed
        # linked into the hidden scene and were filled at other subjects' frames, and a renamed / deleted mesh whose frames were dirtied could
        # never be refilled (pending forever: 6 frames evaluated on every timer tick). Keep only the meshes a tracked armature lists now.
        listed = {mn for k, v in cache.mesh_arms.items() if not k.startswith("__obj__") for mn in v}
        for mn in [mn for mn, mc in cache.meshes.items() if mc.arm and (mn not in listed or bpy.data.objects.get(mn) is None)]:
            del cache.meshes[mn]
        for k in [k for k in cache.mesh_arms if not k.startswith("__obj__")]:   # a deleted mesh of a fading-out armature: no KeyError in the draw
            cache.mesh_arms[k] = [mn for mn in cache.mesh_arms[k] if mn in cache.meshes]
        # selected bones
        self.sel_bones = {}
        for n in cache.arms:
            ob = bpy.data.objects.get(n)
            if ob and ob.pose:
                self.sel_bones[n] = [pb.name for pb in ob.pose.bones if pb.select and not pb.bone.hide]
        # objects that carry a path (paths_on) or an onion skin (ghost_on, v3): selected / pinned animated objects
        keep = set()
        if cfg.paths_on:
            for ob in P.wanted_objects(context, cfg, self.pins):
                cache.track_obj(ob)
                keep.add(ob.name)
        gobs = sub_objs
        for ob in gobs:
            cache.track_obj(ob)
            keep.add(ob.name)
        keep |= {k[1] for k in self.fades.keys("subj") if self.fades.alive(k)}
        for n in [n for n in cache.objs if n not in keep]:
            del cache.objs[n]
        self.ghost_objs = [ob.name for ob in gobs]
        # v3.1: the subjects fade in and out (no pop when the active object or the selection changes); a subject that left is still drawn, from
        # the frames already cached, until its fade-out ends, but it asks for no mesh frames any more
        now_subj = {("subj", n) for n in self.ghost_objs if not self.is_static(n)} | {("subj", a_.name) for a_ in sub_arms if not self.is_static(a_.name)}
        for k in now_subj:
            self.fades.set_target(k, True)
        for k in self.fades.keys("subj"):
            if k not in now_subj:
                self.fades.set_target(k, False)
        self.subject_names = {k[1] for k in now_subj}
        for n in self.subject_names:                             # REVIEW5: the pose / matrix the next update is compared with (see moved())
            self._msig[n] = motion_sig(n)
            self.seed_dependencies(n, refresh=False)               # REVIEW6: and the baseline of what it depends on (see seed_dependencies)
            if n not in self._kscan:                               # REVIEW6: the keys the next Action update is compared with (see on_depsgraph)
                ob_ = bpy.data.objects.get(n)
                if ob_ is not None:
                    self._kscan[n] = C.scan_object(ob_)[0]
        self.ghost_arms = [a_.name for a_ in sub_arms]
        self.ghost_leaving = [k[1] for k in self.fades.keys("subj") if k not in now_subj and self.fades.alive(k)]
        # an object whose mesh deforms over time needs per-frame vertices (a MeshCache); a rigid one only needs its matrices
        for ob in gobs:
            if D.obj_deforms(ob):
                cache.track_obj_mesh(ob)
        cache.untrack_obj_meshes({ob.name for ob in gobs if D.obj_deforms(ob)})
        before = {sp.key for sp in self.specs}
        self.specs = P.collect_specs(context, cfg, cache, self.pins) if cfg.paths_on else []
        if LOG.enabled():
            after = {sp.key for sp in self.specs}
            if after != before:                                    # a mode / selection / pin change added or removed paths
                LOG.log("paths_changed", added=sorted(str(k[1:]) for k in after - before), removed=sorted(str(k[1:]) for k in before - after),
                        mode=getattr(context, "mode", None))
        # needs
        cache.need_bones = {}
        for n, a in cache.arms.items():
            need = set()
            for sp in self.specs:
                if sp.kind == 'BONE' and sp.owner == n:
                    need.add(a.bidx[sp.bone])
            if cfg.ghost_on and cfg.ghost_style == 'BONES' and n in self.subject_names:
                need = set(range(len(a.bnames)))
            cache.need_bones[n] = need
        cache.want_mesh = set()
        self.refmemo.clear()
        if self.edit is None:                                  # REVIEW2: the path selection follows the Graph Editor / Dope Sheet / undo
            try:
                from . import mv_edit as E
                E.sync_selection_from_fcurves(self)
            except Exception:   # not imported yet at the very first tick
                pass
        self.edit_ghost_frames = self.edit_ghost_wanted()
        obj_want, char_want = {}, set()                                # REVIEW4: who wants which mesh frame (see PoseCache.mesh_wants)
        if cfg.ghost_on and cfg.ghost_style != 'BONES':
            centres = [c for c, w in self.follow_centre(sc)]            # v3: both centres while Follows Edit crossfades
            for n in self.ghost_arms + [n for n in self.ghost_objs if n not in self.ghost_arms]:
                if n not in cache.arms and not D.obj_deforms(bpy.data.objects[n]):
                    continue                                          # a rigid object needs no mesh frames
                fs = set()
                for c in centres:
                    for f, side, rank, cnt in D.ghost_frames(cfg, cache, sc, n, self.sel_bones.get(n, ()), self, c):
                        cache.want_mesh.add(f)
                        fs.add(f)
                if n in cache.arms:
                    char_want |= fs
                else:
                    for mn in cache.mesh_arms.get("__obj__" + n, []):
                        obj_want.setdefault(mn, set()).update(fs)
        elif not getattr(cfg, "ghost_on", False) or cfg.ghost_style == 'BONES':
            for mc in cache.meshes.values():
                if not self._edit_ghost_needs_mesh():
                    mc.pos.clear(); mc.valid.clear(); mc.ver.clear()
        # v2: the edit ghost needs the character's mesh at the handle's frame (nothing extra when it is off)
        for f in self.edit_ghost_frames:
            cache.want_mesh.add(f)
        self.prefetch_center = None
        h = self.hover
        if h is not None and self.edit is None and getattr(cfg, "edit_ghost", 'OFF') != 'OFF' and cfg.paths_on and cfg.path_edit:
            # v4: scrubbing along a path: prefetch the mesh frames around the hovered point (nearest first by the fill order), so the next dots
            # already have their ghost ready; dropped as soon as the hover leaves the path
            self.prefetch_center = int(h.frame)
            for d in range(1, PREFETCH + 1):
                for f in (int(h.frame) - d, int(h.frame) + d):
                    if cache.window[0] <= f <= cache.window[1]:
                        cache.want_mesh.add(f)
            cache.want_mesh.add(int(h.frame))
        cache.want_mesh_of = obj_want
        cache.obj_only_frames = (set().union(*obj_want.values()) - char_want - self.edit_ghost_frames) if obj_want else set()
        # window
        f0, f1 = self._base_window(sc)
        for sp in self.specs:
            ob = bpy.data.objects.get(sp.owner)
            if ob is not None:
                a0, a1, _ = P.path_range_for(cache, cfg, sc, sp, ob)
                f0, f1 = min(f0, a0), max(f1, a1)
        for f in cache.want_mesh:
            f0, f1 = min(f0, f), max(f1, f)
        self.edit_ghost_frames = {f for f in self.edit_ghost_frames if f0 <= f <= f1}
        cache.trim_wanted()
        cache.set_window(f0, f1)
        self.targets_flag = False
        self.last_targets = time.time()

    def edit_ghost_wanted(self):
        """frames at which the edit ghost may be drawn (REVIEW4, v3 rules): the settled-hovered or dragged point, and with 'On Selected Keys'
        the most recently selected key (one frame, not every selected key)"""
        cfg = self.cfg
        mode = getattr(cfg, "edit_ghost", 'OFF')
        if mode == 'OFF' or not getattr(cfg, "paths_on", False) or not getattr(cfg, "path_edit", False):
            return set()
        out = self.eg.wanted_frames(self.drag_point())        # v3: only settled / dragged ghosts: a sweep over dots wants no mesh frame
        if mode == 'SELECTED' and self.last_selected is not None and self.edit is None:
            out.add(int(self.last_selected[1]))
        return out

    def _log_settings(self):
        """PROTOTYPE ONLY: log changes of the Motion View settings by comparing a snapshot (the property update callbacks do not know which
        property changed)"""
        try:
            pg = bpy.context.window_manager.motion_view
            snap = {}
            for p in pg.bl_rna.properties:
                if p.identifier == "rna_type":
                    continue
                v = getattr(pg, p.identifier)
                snap[p.identifier] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
            old = getattr(self, "_settings_snap", None)
            if old is not None:
                for k, v in snap.items():
                    if old.get(k) != v:
                        LOG.log("setting", name=k, old=old.get(k), new=v)
            self._settings_snap = snap
        except Exception as e:   # best effort: the log must not break the tick
            LOG.log("exception", where="log_settings", text=repr(e))

    def is_static(self, name):
        """v3.1: do ALL cached frames of this subject look the same (world matrices equal within 1e-6)? Then nothing about it varies over the
        range and it gets no onion skin: the ghosts would sit exactly under it and, worse, stay behind when it is moved by hand. Decided from the
        bone matrices of a character / the object matrices of an object once the window is filled (unknown while it is not: not static).
        Memoised per cache revision. The cheap pre-test is mv_paths.animated_hint."""
        c = self.cache
        w = c.window
        if name in c.arms:
            a = c.arms[name]
            key = (a.rev, w)
            ent = self._static_memo.get(name)
            if ent is not None and ent[0] == key:
                return ent[1]
            frames = [f for f in range(w[0], w[1] + 1) if f in a.mats and a.bvalid.get(f) is not None and a.bvalid[f].all()]
            res = False
            if len(frames) >= 2 and len(frames) == w[1] - w[0] + 1:
                m0 = a.mats[frames[0]]
                res = all(float(np.abs(a.mats[f] - m0).max()) < 1e-6 for f in frames[1:])
                ob = bpy.data.objects.get(name)
                if res and ob is not None:                              # a character with animated shape keys is not static whatever its bones do
                    res = not any((m.data.shape_keys is not None and m.data.shape_keys.animation_data is not None) for m in C.find_character_meshes(ob))
            self._static_memo[name] = (key, res)
            return res
        o = c.objs.get(name)
        if o is None:
            return False
        key = (o.rev, w)
        ent = self._static_memo.get(name)
        if ent is not None and ent[0] == key:
            return ent[1]
        frames = [f for f in range(w[0], w[1] + 1) if o.valid.get(f, False) and f in o.mats]
        res = False
        if len(frames) >= 2 and len(frames) == w[1] - w[0] + 1:
            m0 = o.mats[frames[0]]
            res = all(float(np.abs(o.mats[f] - m0).max()) < 1e-6 for f in frames[1:])
        ob = bpy.data.objects.get(name)
        if res and ob is not None and D.obj_deforms(ob):
            # REVIEW5: equal matrices say nothing about a mesh that deforms (keyed shape keys, a keyed Simple Deform): those objects lost
            # their onion skins (v3 had them). Static only if the vertices of the ghost frames are equal too; unknown (not filled) = not static.
            mc = c.meshes.get(name)
            wf = sorted(f for f in c.want_mesh_of.get(name, ()) if mc is None or f not in mc.skip)
            key = key + (tuple((f, mc.ver.get(f)) for f in wf) if mc is not None else None,)
            ent = self._static_memo.get(name)
            if ent is not None and ent[0] == key:
                return ent[1]
            if mc is None or len(wf) < 2 or not all(mc.valid.get(f, False) and f in mc.pos for f in wf):
                res = False
            else:
                p0 = mc.pos[wf[0]]
                res = all(mc.pos[f].shape == p0.shape and float(np.abs(mc.pos[f] - p0).max()) < 1e-6 for f in wf[1:])
        self._static_memo[name] = (key, res)
        return res

    def is_moving(self, name):
        """v3.1: a transform of this subject is in progress (updates arrive, the scan has not run): its ghosts are stale and are hidden, not
        drawn at the old place. Not during one of our own gestures (the ghosts then follow the edit)."""
        t = self.moving.get(name)
        return t is not None and self.edit is None and self.dirty_flag and time.time() - t < 1.0

    def moved(self, name, update):
        """v4: did something that makes this subject's cached ghosts STALE change? Not "did it move": posing a keyed bone or object without a new
        key leaves the ghosts at the other frames exactly right, and that is when the animator poses against them (the fifth review). They are
        stale only when an UNKEYED channel of the subject (the static snapshot of mv_cache: the values of channels without an f-curve) or of
        something it depends on (a parent, a constraint or driver target, its armature: its pose / world matrix is compared with the one seen at
        the last update) changed. A deforming mesh object keeps the geometry flag rule (a modifier value set by hand moves no matrix)."""
        ob = bpy.data.objects.get(name)
        c = self.cache.arms.get(name) or self.cache.objs.get(name)
        if ob is None or c is None:
            return True
        stale = False
        st = C.static_snapshot(ob, c.scan, name in self.cache.arms)
        if st != c.static:
            stale = True                                           # an unkeyed channel of the subject itself changed
        for dep in C.dependency_objects(ob):                      # something it depends on moved (keyed or not: it cannot be told apart here)
            sig = motion_sig(dep.name)
            prev = self._msig.get(dep.name)
            self._msig[dep.name] = sig
            if sig is not None and prev is not None and (prev.shape != sig.shape or float(np.abs(prev - sig).max()) > 1e-6):
                stale = True
            elif sig is not None and prev is None:
                pass
        if ob.type == 'MESH' and D.obj_deforms(ob) and bool(getattr(update, "is_updated_geometry", False)):
            stale = True
        return stale

    def seed_dependencies(self, name, refresh=True):
        """REVIEW6: store the pose / matrix of every object `name` depends on as the baseline of moved(). v4 stored a dependency's signature only
        inside moved(), so the FIRST update after it was tracked compared with nothing and counted as "not moved": an unkeyed IK target Empty,
        a parent Empty or a constraint target moved showed the subject's stale onion skins for one update (measured: 2-3 cm off, review
        e_cases). And a frame change refreshed only the subject's own baseline, so after it an animated dependency counted as moved on the
        next bone click: the skins blinked (the REVIEW5 blink, back for characters with an animated parent or target). refresh=False only
        fills the missing ones (refresh_targets runs every 0.25 s)."""
        ob = bpy.data.objects.get(name)
        if ob is None:
            return
        for dep in C.dependency_objects(ob):
            if refresh or dep.name not in self._msig:
                self._msig[dep.name] = motion_sig(dep.name)

    def in_stale_span(self, name, f):
        """REVIEW6: frame f of this subject's onion skins was made stale by a key edit the scan has not seen yet (see on_depsgraph)"""
        sp = self.stale_spans.get(name)
        # the span ends are the unchanged neighbouring keys (a curve passes through its keys): their skins stay (review s6_drag); a key that
        # changed itself lies inside the span of its own neighbours
        return bool(sp) and self.dirty_flag and any((lo < f < hi) if lo < hi else (f == lo) for lo, hi in sp)

    def spin_focus(self, spec, scene):
        """the frame Spin Trails (Around Edit) and their fade are centred on: the dragged key, else the hovered point of this path, else its
        selected key, else the current frame"""
        e = self.edit
        if e is not None and e.spec.key == spec.key:
            return int(e.edit_frame)
        h = self.hover
        if h is not None and h.spec.key == spec.key:
            return int(h.frame)
        sel = self.sel.get(spec.key)
        if sel:
            ls = self.last_selected                       # REVIEW6: the most recently selected key, as the tooltip says (v4 took the first in time)
            if ls is not None and ls[0] == spec.key and int(ls[1]) in sel:
                return int(ls[1])
            return int(sorted(sel)[0])
        return int(scene.frame_current)

    def drag_point(self):
        """(spec key, frame) of the running gesture, or None; the frame follows the session (a slip in time moves it)"""
        e = self.edit
        return (e.spec.key, int(e.edit_frame)) if e is not None else None

    def follow_centre(self, scene):
        """[(centre frame, weight)] for the onion skins: the playhead and, while Follows Edit is on and a point is settled-hovered or
        dragged, the edited frame; the two are crossfaded (weights add up to 1)."""
        on = bool(getattr(self.cfg, "ghost_follow_edit", False)) and bool(getattr(self.cfg, "paths_on", False))
        cur = scene.frame_current
        if self.edit is None and self.playing():                # REVIEW4: playback always shows the onion skins around the playhead
            self.eg.follow(False, None)                          # (and lets the follow fade go, so nothing jumps when playback stops)
            return [(cur, 1.0)]
        fr, w = self.eg.follow(on, self.drag_point())
        if fr is None or w <= 0.001:
            return [(cur, 1.0)]
        if w >= 0.999:
            return [(fr, 1.0)]
        return [(cur, 1.0 - w), (fr, w)]

    def _edit_ghost_needs_mesh(self):
        return bool(self.edit_ghost_frames)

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
        except Exception:   # no screen (background): not playing
            return False

    def tick(self, context=None):
        """one timer slice: scan edits after a quiet moment, retarget, fill for up to ~25 ms. Returns the next interval."""
        context = context or bpy.context
        self.counters["timer_calls"] += 1
        if not self.active:
            return None
        if self.playing():
            # REVIEW4: during playback Blender neither draws nor hit-tests 3D gizmos (WM_gizmo_context_check_drawstep), so nothing else
            # ends a hover the mouse left resting on a dot when Play was pressed: its edit ghost stayed up and Follows Edit kept the onion
            # skins on the hovered frame for the whole playback (measured on the walk: centred on 13 at frame 33)
            if self.hover is not None and self.edit is None:
                self.set_hover(None)
            return 0.25
        now = time.time()
        worked = False
        fading = self.fades.active()                           # v2: hover fades: redraw ONLY while one is in progress, idle costs nothing
        if self.eg.poll():                                     # v3: a dwell ended: the ghost of the settled point appears, its mesh frame is wanted now
            self.targets_flag = True
            fading = True
        self.eg.settle_cleanup()
        if LOG.enabled():
            self._log_settings()
        waiting = self.eg.pending()                            # a dwell is running: keep ticking fast so it is seen when it ends (no redraw)
        if fading:
            self.redraw()
            self.counters["fade_redraws"] = self.counters.get("fade_redraws", 0) + 1
        elif self._was_fading and getattr(self.cfg, "edit_ghost", 'OFF') != 'OFF':
            self.targets_flag = True                           # the last fade ended: the edit ghost's mesh frame can go
        self._was_fading = fading
        if self.dirty_flag and now - self.last_update < 0.12:
            return 0.05                                       # REVIEW: updates are still arriving (a modal transform): do not fill now
        if self.dirty_flag and now - self.last_update >= 0.12:
            self.dirty_flag = False
            ev = self.cache.scan_changes()
            self.stale_spans.clear()                           # REVIEW6: the scan has dirtied exactly these spans itself
            self.moving.clear()                                # REVIEW5: the scan has seen these moves (a later update that moves nothing,
            #                                                    e.g. a bone click 0.6 s after a key edit, re-hid the ghosts for the rest of 1 s)
            self.counters["scans"] += 1
            worked = True
            self.log.append(("scan", len(ev)))
        if self.targets_flag or now - self.last_targets > 0.25:
            self.refresh_targets(context)
        n = self.cache.fill_slice(0.025, playhead=self.prefetch_center)         # v4: nearest the hovered frame first while scrubbing
        if n:
            worked = True
        if worked:
            self.counters["timer_work"] += 1
            self.redraw()
        return 0.016 if (fading or waiting) else (0.02 if self.cache.pending() or self.dirty_flag else 0.25)


def motion_sig(name):
    """REVIEW5: what can move a subject, as one array: the world matrix and, for an armature, every pose bone matrix (foreach_get, measured
    0.015 ms for Rigify's 222 bones). None when the object is gone."""
    ob = bpy.data.objects.get(name)
    if ob is None:
        return None
    w = np.array(ob.matrix_world, np.float32).ravel()
    if ob.type == 'ARMATURE' and ob.pose is not None:
        buf = np.empty(len(ob.pose.bones) * 16, np.float32)
        ob.pose.bones.foreach_get("matrix", buf)
        return np.concatenate([w, buf])
    return w


PREFETCH = 8                # v4: frames each side of the hovered frame whose mesh is prefetched along the path
RT = Runtime()


def timer_tick():
    try:
        return RT.tick()
    except Exception:   # the timer must never raise: Blender would drop it; keep the traceback and retry in a second
        import traceback
        D.ERR["text"] = D.ERR["text"] or traceback.format_exc()
        LOG.log("exception", where="timer", text=traceback.format_exc())
        print("Motion View timer error:\n" + traceback.format_exc())
        return 1.0


def on_depsgraph(scene, depsgraph):
    """Flag a scan when a tracked id changed. Ignores our own hidden scene (it fires a depsgraph update per filled frame) and playback."""
    RT.counters["handler_calls"] += 1
    if not RT.active or RT.cache.filling or depsgraph.scene.name.startswith(C.HID) or depsgraph.scene != RT.cache.scene:
        return
    if RT.playing():
        return
    tracked = RT.cache
    # REVIEW5: a frame change does not call this handler at all (BKE_scene_graph_update_for_newframe_ex runs only frame_change_post; measured:
    # 0 calls for frame_set). The guard only keeps the first update after a frame change (whose matrices the baseline below does not know yet)
    # from counting as a transform. The old comment said "a frame change updates every animated id".
    same_frame = RT._last_frame_seen == scene.frame_current
    RT._last_frame_seen = scene.frame_current
    hit = False
    for i, u in enumerate(depsgraph.updates):
        if i > 80:
            break
        idb = u.id
        nm = getattr(idb, "name", "")
        if idb.__class__.__name__ in ("Action", "Armature", "Mesh", "Camera") or nm in tracked.arms or nm in tracked.objs or nm in tracked.meshes:
            hit = True
            owner = tracked.meshes[nm].arm if nm in tracked.meshes and tracked.meshes[nm].arm else nm
            if same_frame and (getattr(u, "is_updated_transform", True) or getattr(u, "is_updated_geometry", True)):
                # note WHO moved: that subject's ghosts hide until the scan has run. REVIEW5: only if its pose / matrix really changed (a bone
                # selection sets is_updated_geometry on the armature object too)
                # (data ids are not owners: the armature data of a pose select_all reports is_updated_transform; the object follows anyway)
                if idb.__class__.__name__ == 'Object' and (owner not in RT.subject_names or RT.moved(owner, u)):
                    RT.moving[owner] = time.time()
            elif idb.__class__.__name__ == 'Object' and owner in RT.subject_names:
                RT._msig[owner] = motion_sig(owner)                      # REVIEW5: the new frame's pose is the baseline
            if idb.__class__.__name__ == 'Action':
                # REVIEW6: a key edit (Auto Key inserting at the release of a transform, a key moved in the Graph Editor) changes what the cache
                # holds between the neighbouring keys, but moved() never sees it: the update names only the Action (measured: s3_updates,
                # e_cases). v4 then drew those onion skins from the old cache until the scan, 0.12-0.17 s (Frames mode, 11 cm off on the walk).
                # The frames between the neighbours of each changed key (the spans the scan will dirty, mv_cache.diff_scans) are left out until
                # the scan has run; every other onion skin stays. A key SELECTION also reports the Action and changes no span (no blink), and
                # our own gesture keeps its frames current itself (it only moves the baseline on).
                for sn in RT.subject_names:
                    so = bpy.data.objects.get(sn)
                    if so is None or not any(getattr(getattr(getattr(idd, "animation_data", None), "action", None), "name", None) == nm
                                             for idd in (so, getattr(so, "data", None))):   # by name: the update's id is not the same Python object
                        continue
                    new = C.scan_object(so)[0]
                    old = RT._kscan.get(sn)
                    RT._kscan[sn] = new
                    if old is None or RT.edit is not None:
                        continue
                    spans = [(lo, hi) for _t, _p, _i, lo, hi in C.diff_scans(old, new)]
                    if spans:
                        RT.stale_spans.setdefault(sn, []).extend(spans)
    if hit:
        RT.dirty_flag = True
        RT.last_update = time.time()
        RT.counters["handler_work"] += 1


def on_frame(scene, depsgraph=None):
    RT.counters["handler_calls"] += 1
    if RT.active:
        RT.targets_flag = True
        # REVIEW6: the new frame's pose of what the subjects depend on is the baseline of moved() (see seed_dependencies). Done here, where
        # only the frame changed, not on the first depsgraph update after it: that update can already be a transform of an unkeyed
        # dependency, which a refresh there would swallow (the builder's T31 "constraint target moved" case).
        for n in list(RT.subject_names):
            RT.seed_dependencies(n)


def on_undo(*a):
    """Memfile undo frees and re-reads changed ids, including the scene the cache points at: re-point the cache and rescan."""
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
    """After a file load the runtime is set up again for the new scene and switched back on if the toggle was on."""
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
            except Exception as e:   # if the runtime cannot come back after a load, switch the toggle off instead of lying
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
