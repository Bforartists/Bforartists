"""Motion View v3: the edit ghost as ONE entity, and the "Onion Skin Follows Edit" centre.

Why: in v2 every hovered dot started its own ghost (a fade keyed by the frame). Sweeping the mouse over a dense path left a tonne of yellow
ghosts, each asking the cache for a mesh frame, and a Shift-drag (slip in time) started a new fade at every frame step against the old
one, which flickered. The animator asked for graceful display: one yellow ghost at a time, shown when the mouse settles.

Rules this class keeps (tested with a fake clock):
  1. At most ONE ghost at full strength plus at most ONE fading out (a crossfade). Never more: a third request drops the oldest.
  2. Settle: the ghost of a hovered point appears only after the mouse rested on the SAME point for HOVER_DWELL. Sweeping across dots
     creates nothing and wants no mesh frame from the cache (wanted_frames() only lists settled / dragged frames).
  3. The ghost that is up stays while the mouse is on its point or within the grace, then fades out (mv_fade does the alpha).
  4. During a drag the ghost is ONE entity bound to the gesture: it is the gesture's frame (a slip in time follows the key), fully on,
     never re-faded and never duplicated. When the drag ends it is handed over as a normal settled ghost.
  5. follow(): the frame the onion skins are centred on while a point is settled-hovered or dragged ("Follows Edit"). The change is
     crossfaded through the 'onion' fade key; the playhead takes over again when the hover ends.

Depends on: mv_fade.Fades (alpha), mv_theme (constants). Draws nothing and never touches bpy: pure state, driven by the runtime.

Native mapping: a C++ overlay keeps this as per-region overlay state (one "active ghost point" and its animation timer), driven by the
gizmo's highlight / tweak events; the settle delay is a region timer started when the highlight changes.
"""
from . import mv_theme as TH


class EditGhost:
    def __init__(self, fades):
        self.f = fades
        self.slots = {}            # slot id -> (spec key, frame); at most two: the current one and one fading out
        self.cur = None            # slot id of the current (newest) slot
        self.next = 1
        self.dwell = None          # (point, start time): a hovered point waiting to settle
        self.drag = None           # spec key of a running gesture (the frame comes from the session)
        self.follow_frame = None   # the frame the onion skins follow (kept until the crossfade back is done)

    def _now(self, now):
        return self.f.clock() if now is None else now

    # ---- hover ----------------------------------------------------------------------------------------------------
    def hover(self, point, now=None):
        """the mouse is on `point` = (spec key, frame), or on nothing (None). Starts the dwell or lets the ghost fade out."""
        now = self._now(now)
        if self.drag is not None:
            return
        if point is None:
            self.dwell = None
            self._leave(now)
            return
        cur = self.slots.get(self.cur)
        if cur == point:                                   # back on the point whose ghost is still up (within the grace): keep it
            self.f.set_target(('ghost', self.cur), True, now=now)
            self.dwell = None
            return
        if self.dwell is None or self.dwell[0] != point:
            self.dwell = (point, now)                      # a new point: the dwell starts again (a sweep never reaches DWELL)
        if cur is not None:
            self._leave(now)                               # the old ghost waits its grace, then fades; the new one comes after the dwell

    def _leave(self, now):
        if self.cur is not None:
            self.f.set_target(('ghost', self.cur), False, grace=TH.HOVER_GRACE, now=now)

    def pending(self):
        """a dwell is running (the timer must tick to see it end)"""
        return self.dwell is not None

    def poll(self, now=None):
        """call from the timer: settles a dwell that has lasted long enough. True when a ghost was created (the runtime then asks the cache
        for that mesh frame and redraws)."""
        now = self._now(now)
        if self.dwell is not None and now - self.dwell[1] >= TH.HOVER_DWELL:
            point = self.dwell[0]
            self.dwell = None
            self._new_slot(point, now, instant=False)
            return True
        return False

    def _new_slot(self, point, now, instant):
        if self.cur is not None:                           # the crossfade: the current slot becomes the one fading out, any older one is dropped
            for sid in [s for s in self.slots if s != self.cur]:
                self._drop(sid)
            k = ('ghost', self.cur)
            st = self.f.s.get(k)
            if st is not None and st["target"] == 0:
                # REVIEW6: the old ghost is usually waiting out its leave grace (HOVER_GRACE 0.25 s, set by hover()), and set_target() leaves a
                # running fade-out alone, so "grace=0.0" did nothing: with v4's dwell 0.04 s and fade-in 0.05 s the new ghost was full while the
                # old one still was, two full yellow ghosts for ~0.16 s at every step of a sweep (review d2_sweep; v3.1's 0.15 s dwell hid it).
                self.f.s[k] = dict(target=0, v0=self.f.alpha(k, now), start=now)
            else:
                self.f.set_target(k, False, grace=0.0, now=now)
        sid = self.next
        self.next += 1
        self.slots[sid] = point
        self.cur = sid
        self.f.set_target(('ghost', sid), True, instant=instant, now=now)

    def _drop(self, sid):
        self.slots.pop(sid, None)
        self.f.s.pop(('ghost', sid), None)
        if self.cur == sid:
            self.cur = None

    # ---- a gesture ------------------------------------------------------------------------------------------------
    def begin_drag(self, spec_key, now=None):
        """the gesture owns the ghost: every hover slot goes at once (no fade against it), the dragged one is fully on"""
        for sid in list(self.slots):
            self._drop(sid)
        self.dwell = None
        self.drag = spec_key

    def end_drag(self, point, hovered, now=None):
        """hand the ghost back as a normal settled one at the gesture's last frame; it fades out after the grace unless the mouse is still on it"""
        now = self._now(now)
        self.drag = None
        if point is not None:
            self._new_slot(point, now, instant=True)
            if not hovered:
                self._leave(now)

    # ---- what to draw / request -----------------------------------------------------------------------------------
    def items(self, now=None, drag_point=None):
        """[(spec key, frame, alpha)]: the dragged ghost (alpha 1) or the slots still visible (at most two)"""
        now = self._now(now)
        if self.drag is not None and drag_point is not None:
            return [(drag_point[0], int(drag_point[1]), 1.0)]
        out = []
        for sid, (sk, fr) in self.slots.items():
            a = self.f.alpha(('ghost', sid), now)
            if a > 0.01:
                out.append((sk, int(fr), a))
        return out

    def wanted_frames(self, drag_point=None, now=None):
        """mesh frames the cache must have: only settled / dragged ghosts (never a point the mouse is just passing over)"""
        now = self._now(now)
        out = set()
        if drag_point is not None:
            out.add(int(drag_point[1]))
        for sid, (sk, fr) in self.slots.items():
            if self.f.alive(('ghost', sid), now):
                out.add(int(fr))
        return out

    def settle_cleanup(self, now=None):
        """forget slots whose fade-out is over (mv_fade drops the fade state; the slot must go too)"""
        now = self._now(now)
        for sid in list(self.slots):
            if ('ghost', sid) not in self.f.s:
                self._drop(sid)

    # ---- Onion Skin Follows Edit ----------------------------------------------------------------------------------
    def follow(self, enabled, drag_point=None, now=None):
        """-> (frame or None, weight 0..1): the frame the onion skins are centred on and how strongly (crossfaded). None / 0: the playhead."""
        now = self._now(now)
        key = ('onion', 'edit')
        want = None
        if enabled:
            if drag_point is not None:
                want = int(drag_point[1])
            else:
                st = self.slots.get(self.cur)
                if st is not None and self.f.alpha(('ghost', self.cur), now) > 0.0 and self.f.s.get(('ghost', self.cur), {}).get("target") == 1:
                    want = int(st[1])
        if want is not None:
            self.follow_frame = want
            self.f.set_target(key, True, now=now)
        else:
            self.f.set_target(key, False, grace=0.0, now=now)
        w = self.f.alpha(key, now)
        if w <= 0.001 and want is None:
            self.follow_frame = None
            return None, 0.0
        return self.follow_frame, w
