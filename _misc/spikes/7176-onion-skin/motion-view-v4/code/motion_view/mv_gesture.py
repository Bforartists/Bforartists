"""Motion View v2: one mouse gesture on a path, independent of how the events arrive.

What: PathGesture is press -> start -> move... -> release | cancel. It decides the gesture kind from the hit and the modifiers, creates the
EditSession, applies the drag threshold (nothing is written before a real drag), maps clicks to selection, and ends cleanly.
Why: the gizmo and the tool operator both create a PathGesture and pass plain numbers, so both routes write the same f-curves (tested
for every gesture kind). Events are only read through mouse_region_x / _y, shift, ctrl and alt, so the tests use stand-in objects.

Native mapping: the transform system's operator (invoke / modal / cancel), with the drag threshold and the click-vs-drag decision done by
the gizmo tweak handler (WM_gesture / gizmo_tweak); undo is the operator's undo flag.
"""
import time
import bpy
from . import mv_edit as E
from . import mv_manip as M
from . import mv_log as LOG


def drag_threshold():
    try:
        return max(1, int(bpy.context.preferences.inputs.drag_threshold_mouse))
    except Exception:   # no preferences (stand-in context in tests): Blender's default drag threshold
        return 3


def update_hover(rt, region, rv3d, mxy):
    """set rt.hover from the mouse (the runtime starts the fades: nothing pops). Returns the Hit or None."""
    hit = E.pick(rt, region, rv3d, mxy)
    rt.set_hover(hit)
    return hit


class PathGesture:
    """press -> (start) -> move... -> release | cancel.
    Plain drag of a key: move it. Shift: slip it in time. Ctrl: slide it along the path. Alt: 2-bone aim. A handle dot: edit the tangent.
    A frame dot: slip spacing; a Ctrl-click on it inserts a key. A click (no drag) on a key or a handle selects the key."""

    def __init__(self, rt, region, rv3d, hit, mxy, shift=False, ctrl=False, alt=False):
        """Remember the press (position, modifiers, the selection before it) and the drag threshold; nothing is written."""
        self.rt, self.region, self.rv3d, self.hit = rt, region, rv3d, hit
        self.press = (float(mxy[0]), float(mxy[1]))
        self.shift, self.ctrl, self.alt = bool(shift), bool(ctrl), bool(alt)
        self.threshold = drag_threshold()
        self.session = None
        self.moved = False
        self.ok = True
        self.message = ""
        self.kind = None
        self.done = False
        self.sel_before = {k: set(v) for k, v in rt.sel.items()}

    # ---- begin
    def start(self):
        """see _start; the outcome of a refusal is logged (v3 event log) with its reason"""
        ok = self._start()
        if not ok and self.message:
            LOG.log("refusal", reason=self.message, **LOG.hit_info(self.hit))
        return ok

    def _start(self):
        """Decide the gesture from the hit and the modifiers (key: plain move, Shift slip, Ctrl slide; handle: move; frame dot: spacing), create
        the EditSession and refuse early with a message (connected head, locked channels, ...). A refused Ctrl-click on a frame dot still
        works as 'insert a key'. The dragged element's fades are set fully on (no fade-in under the cursor)."""
        rt, hit = self.rt, self.hit
        if not E.path_editable(rt, hit.spec):                    # REVIEW2: the head of a connected bone: slip / slide / spacing wrote the CHILD's
            self.ok = False                                      # channels (measured on the tentacle), which never moves the path shown
            self.message = "This is the head of a connected bone: it follows its parent. Drag the tip path, or the parent's."
            return False
        if hit.kind == E.KEY:
            self.kind = E.KEY_SLIP_TIME if self.shift else (E.KEY_SLIDE_PATH if self.ctrl else E.KEY_MOVE)
            if not self.shift and (hit.spec.key, hit.frame) not in [(k, f) for k, v in rt.sel.items() for f in v]:
                E.set_selection(rt, {hit.spec.key: {hit.frame}})            # dragging a key that is not selected selects it first
        elif hit.kind in (E.HANDLE_L, E.HANDLE_R):
            self.kind = E.HANDLE_MOVE
        else:
            self.kind = E.SPACING_SLIP
        tb_want = self.alt or bool(getattr(rt.cfg, "two_bone", False))     # REVIEW2: the tool header checkbox did nothing in v2
        try:
            others = ()
            if self.kind == E.KEY_MOVE:
                others = [f for f in rt.sel.get(hit.spec.key, ()) if f != hit.frame]
            self.session = E.EditSession(rt.cache, hit.spec, hit.frame, self.kind, rt.cfg, side=hit.side,
                                         two_bone=tb_want and self.kind == E.KEY_MOVE, others=others, rt=rt)   # REVIEW2
        except Exception as e:   # any failure to build the session refuses the gesture with a message before anything is written
            self.ok = False
            self.message = "Cannot start: %r" % (e,)
            return False
        if self.kind == E.KEY_MOVE and not self.session.movable():
            self.ok = False
            self.message = "This is the head of a connected bone: it follows its parent. Drag the tip path, or the parent's."
            return False
        why = self.session.refusal()
        if self.kind == E.KEY_MOVE and tb_want and why:          # REVIEW2: tb_want (Alt or the checkbox)
            self.session.two_bone = False                        # 2-bone refused: fall back to a plain aim
            why = self.session.refusal()
        # REVIEW2: decided once: may the 2-bone chain be written at all? Alt held during the drag (the gizmo's modal gets it too) wrote the
        # REFUSED parents (Rigify: MCH-upper_arm_parent.L with locked rotation and upper_arm_fk.L): the v1 review fix #3 was lost in v2.
        self.tb_ok = bool(not why and self.kind == E.KEY_MOVE and self.session.choose_mode(True) == 'TWO'
                          and self.session.refusal(True) is None)
        if why:
            self.session = None
            if hit.kind == E.FRAME and self.ctrl:
                return True                                      # Ctrl-click inserts a key: no spacing slip needed
            self.ok = False
            self.message = "Motion View: cannot edit this point: " + why
            return False
        rt.edit = self.session
        rt.edit_kind = self.kind
        LOG.log("gesture_start", gesture=self.kind, frame=int(hit.frame), path=hit.spec.label, shift=self.shift, ctrl=self.ctrl, alt=self.alt)
        rt.fades.set_target(('handles', hit.spec.key, int(hit.frame)), True, instant=True)      # the dragged key's handles are fully on, no fade-in
        rt.eg.begin_drag(hit.spec.key)                           # v3: the edit ghost is ONE entity bound to this gesture (no per-frame fades)
        rt.targets_flag = True
        return True

    def status_text(self):
        k = self.kind
        base = {E.KEY_MOVE: "drag to move the key (frame %d)", E.KEY_SLIP_TIME: "slip the key in time (frame %d)",
                E.KEY_SLIDE_PATH: "slide the key along the path (frame %d)", E.HANDLE_MOVE: "drag the tangent handle (frame %d)",
                E.SPACING_SLIP: "slip the spacing at frame %d"}.get(k, "frame %d") % self.hit.frame
        return "Motion View: %s. Esc cancels. Keys are written even with Auto Key off" % base

    # ---- move
    def move(self, mxy, alt=None):
        """Apply a mouse move. Below the drag threshold nothing is written, so a click with a little jitter inserts or changes nothing (v1's
        review found accidental keys without this)."""
        if not self.ok or self.session is None or self.done:
            return False
        if not self.moved:
            dx, dy = mxy[0] - self.press[0], mxy[1] - self.press[1]
            if (dx * dx + dy * dy) ** 0.5 <= self.threshold:
                return False                                     # nothing is written before a real drag
        t0 = time.perf_counter()
        tb = (bool(alt) or bool(getattr(self.rt.cfg, "two_bone", False))) and getattr(self, "tb_ok", False)    # REVIEW2: never a refused chain
        self.session.update_mouse(self.region, self.rv3d, (float(mxy[0]), float(mxy[1])), tb)
        self.moved = True
        self.rt.drag_ms.append((time.perf_counter() - t0) * 1e3)
        self.rt.edit_text = self.session.status if self.kind in (E.KEY_SLIP_TIME, E.KEY_SLIDE_PATH, E.SPACING_SLIP) else ""
        self.rt.edit_text_pos = (float(mxy[0]), float(mxy[1]))
        if self.rt.drawer is not None:
            self.rt.drawer.paths.items.pop(self.hit.spec.key, None)      # rebuilt at the next redraw from the refilled cache
        self.rt.hmemo.clear()
        self.rt.redraw()
        return True

    # ---- end
    def release(self):
        """-> 'CLICK' (nothing moved), 'DONE' (an edit was made) or 'NONE'"""
        rt = self.rt
        self.done = True
        res = 'NONE'
        LOG.log("gesture_end", gesture=self.kind, moved=self.moved, frame=int(self.hit.frame), path=self.hit.spec.label)
        if not self.moved:
            res = self._click()
            if self.session is not None:
                self.session.cancel() if self.session.moved else None
        else:
            res = 'DONE'
            self.session.finish()
            if self.kind == E.KEY_SLIP_TIME and self.session.cur_frame != self.session.frame:
                s = rt.sel.get(self.hit.spec.key)
                if s and self.session.frame in s:
                    s.discard(self.session.frame)
                    s.add(int(self.session.cur_frame))
            elif self.kind == E.KEY_SLIDE_PATH:
                pass
            E.mirror_selection(rt)
        self._end()
        return res

    def _click(self):
        """A press without a drag: select (Shift toggles; a click on one of several selected keys keeps just that one), or Ctrl-click on a frame dot = insert a key."""
        rt, hit = self.rt, self.hit
        if hit.kind in (E.KEY, E.HANDLE_L, E.HANDLE_R):
            if self.shift:
                E.click_select(rt, hit, extend=True)
            elif hit.kind == E.KEY and (hit.spec.key, hit.frame) in [(k, f) for k, v in self.sel_before.items() for f in v]:
                E.set_selection(rt, {hit.spec.key: {hit.frame}})        # a click on one of several selected keys keeps just that one
            else:
                E.click_select(rt, hit, extend=False)
            return 'CLICK'
        if hit.kind == E.FRAME and self.ctrl:
            self._end(clear=False)
            s = E.insert_key(rt, hit.spec, hit.frame)
            if s is None:
                self.message = "Cannot insert a key here"
                return 'NONE'
            E.set_selection(rt, {hit.spec.key: {hit.frame}})
            self.inserted = s
            return 'INSERT'
        return 'CLICK'

    def cancel(self):
        rt = self.rt
        LOG.log("gesture_cancel", gesture=self.kind, frame=int(self.hit.frame), path=self.hit.spec.label)
        if self.session is not None and not self.done:
            self.session.cancel()
        self.done = True
        rt.sel = {k: set(v) for k, v in self.sel_before.items()}
        E.mirror_selection(rt)
        self._end()

    def _end(self, clear=True):
        """Common ending: no edit, the hidden scene is released (it was kept for the gesture), memos cleared, targets refreshed."""
        rt = self.rt
        if rt.edit is not None:                                   # hand the ghost back as a normal one at the gesture's last frame
            rt.eg.end_drag((rt.edit.spec.key, int(rt.edit.edit_frame)), hovered=rt.hover is not None and rt.hover.spec.key == rt.edit.spec.key)
            # REVIEW6: the keys this gesture wrote are the new baseline of the key-edit rule (mv_runtime.on_depsgraph): the gesture kept its own
            # frames current, so the Action update that arrives after the release must not hide them (measured: every onion skin hidden
            # 0.13 s after each path drag release without this, review s6_drag)
            try:
                from . import mv_cache as C_
                so = bpy.data.objects.get(rt.edit.spec.owner)
                if so is not None and hasattr(rt, "_kscan"):
                    rt._kscan[so.name] = C_.scan_object(so)[0]
            except Exception:   # the baseline is a courtesy: at worst the in-between onion skins wait for the scan
                pass
        rt.edit = None
        rt.edit_kind = None
        rt.edit_text = ""
        try:
            rt.cache.finish()                                    # the hidden scene was kept alive for the gesture: remove it now
        except Exception:   # the hidden scene may already be gone
            pass
        rt.hmemo.clear()
        rt.targets_flag = True
        rt.redraw()
