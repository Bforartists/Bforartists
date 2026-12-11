"""Motion View v2: fades for everything that appears on hover.

Why: the hover highlight, the tangent handles of a hovered key and the edit ghost used to pop on and off as the mouse moved over the
paths, which flickers. Each of them now has a small fade state: eased alpha, in over HOVER_FADE_IN, out over HOVER_FADE_OUT, and a short
grace (HOVER_GRACE) before a fade-out starts so the mouse can travel from a key to its handle dot without the handles going away.

Invariant: this module only produces an alpha in 0..1 for a key (any hashable) at a given time. It never draws and never requests a
redraw by itself: the runtime asks `active()` and redraws only while a fade is in progress, so nothing costs anything when idle.
The clock is injectable (`clock`) so the tests can drive the state machine with a fake clock.

Native mapping: a C++ version would animate these with a `WM_event_timer_add` timer that steps the alpha and tags the region for redraw,
removing itself when the target is reached, and honour Preferences > Interface > Reduce Motion (USER_REDUCE_MOTION: no fade). This is
exactly what the fork's Tear-Off row does (tear_off_row_fade_sync / tear_off_row_fade_tick in interface_region_popup.cc, same 0.1 s in,
0.2 s out, same smoothstep); ordinary button hover states do not fade. Nothing of this file survives.
REVIEW3: corrected; it said "the same mechanism that fades button hover states", which does not exist.
"""
import time
from . import mv_theme as TH


def ease(p):
    """smoothstep: no jump in speed at the start or at the end of a fade"""
    p = 0.0 if p < 0.0 else (1.0 if p > 1.0 else p)
    return p * p * (3.0 - 2.0 * p)


class Fades:
    """{key: state}. state = target (1 on, 0 off), v0 (alpha when the current ramp began), start (when it begins, later than 'now' for
    a grace). The alpha is v0 + (target - v0) * ease(progress). REVIEW3: there is no t_set field."""

    def __init__(self, clock=time.perf_counter):
        self.clock = clock
        self.s = {}

    def _now(self, now):
        return self.clock() if now is None else now

    @staticmethod
    def _dur(key, target):
        """fade duration of one key: the edit ghost ('ghost' keys) is quicker than the hover highlight so it can be scrubbed along a path"""
        if isinstance(key, tuple) and key and key[0] == 'ghost':
            return TH.ghost_in() if target else TH.ghost_out()
        return TH.fade_in() if target else TH.fade_out()

    def alpha(self, key, now=None):
        st = self.s.get(key)
        if st is None:
            return 0.0
        now = self._now(now)
        if now < st["start"]:
            return st["v0"]
        dur = self._dur(key, st["target"])
        p = (now - st["start"]) / dur if dur > 0 else 1.0
        return st["v0"] + (st["target"] - st["v0"]) * ease(p)

    def set_target(self, key, on, grace=0.0, instant=False, now=None):
        """fade key in (on) or out (off, after `grace` seconds). instant: jump to fully on (a dragged element is always fully on).
        A call that does not change the direction leaves a running fade alone (the mouse moves every frame)."""
        now = self._now(now)
        st = self.s.get(key)
        if instant and on:
            self.s[key] = dict(target=1, v0=1.0, start=now)
            return
        if st is not None and st["target"] == (1 if on else 0):
            if not on:
                return
            return
        if st is None and not on:
            return                                         # nothing to fade out: do not create a state that would keep the runtime ticking
        v = self.alpha(key, now) if st is not None else 0.0
        self.s[key] = dict(target=1 if on else 0, v0=v, start=now + (0.0 if on else grace))

    def alive(self, key, now=None):
        """still wanted or still visible: handles of such a key can be grabbed"""
        st = self.s.get(key)
        return st is not None and (st["target"] == 1 or self.alpha(key, now) > 0.02 or self._now(now) <= st["start"])

    def active(self, now=None):
        """True while at least one fade is in progress (ramping, or waiting out its grace). Settled fade-OUTS are dropped here; settled
        fade-ins stay (they are what the current hover shows) until set_target(off) and its fade-out. REVIEW3: said "settled fades"."""
        now = self._now(now)
        busy = False
        for k in list(self.s):
            st = self.s[k]
            dur = self._dur(k, st["target"])
            if now < st["start"] + dur:
                busy = True
            elif st["target"] == 0:
                del self.s[k]                              # fully off: forget it
        return busy

    def keys(self, family):
        return [k for k in self.s if k[0] == family]

    def clear(self):
        self.s.clear()
