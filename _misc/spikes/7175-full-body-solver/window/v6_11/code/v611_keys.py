"""v611_keys.py - V611 (K1): keying with a hold from the first frame.

Rule (the behaviour spec for the C++ port): when Auto key writes the FIRST key ever on a channel (face control, finger control, bendy curve property, tweak control, or
through Smooth), the value the channel had BEFORE the gesture is ALSO keyed on the hold frame, so a mouth pulled on frame 37 is neutral on frames 1..36 and not
blended from the start of the shot.
  * hold frame = the earlier of the scene's first frame (frame_start) and the earliest key anywhere in the armature's action (a key before the scene range is not
    jumped over). Nothing extra is keyed when the new key is on or before the hold frame.
  * the extra key has key type GENERATED (the tool made it, the animator did not pose it) and CONSTANT interpolation (a hold: neutral until the pulled key, not a slow
    blend into it). The animator's own key keeps the interpolation preference of Blender.
  * "first key ever" is per channel (data path + array index): a channel that has any key already gets only the normal key.
  * only the channels the gesture changed are touched (the callers pass only those), so a drag keys as few channels as before.
Used by face_grab.Drag.key, hand_bend.MultiDrag.key, bend2.ChainDrag.key, c_input (Smooth, Backspace on a face control) and face_bridge / hand_bend (bend resets).
Pure helper: no state kept between gestures (one KeyBatch per gesture end)."""
import bpy


class KeyBatch:
    def __init__(self, rig, scene=None):
        # V611 (S11): only the rig's own slot is looked at (an action shared with another object no longer sets the hold frame), the first key of a curve is its first point (the points are sorted: no walk over every key), and "has keys" is asked per touched channel when the key is written (not built for the whole action)
        self.rig = rig; self.scene = scene or bpy.context.scene; self.have = set(); self.first = None; self.added = []; self.cb = self._channelbag(rig)
        if self.cb is not None:
            for fc in self.cb.fcurves:
                if len(fc.keyframe_points) == 0: continue
                x = fc.keyframe_points[0].co.x; self.first = x if self.first is None else min(self.first, x)

    @staticmethod
    def _channelbag(rig):
        """the channelbag of the rig's own slot in its active action (None when there is none)"""   # V611 (S11)
        ad = rig.animation_data
        if not ad or not ad.action or ad.action_slot is None: return None
        try:
            for layer in ad.action.layers:
                for strip in layer.strips:
                    cb = strip.channelbag(ad.action_slot)
                    if cb is not None: return cb
        except Exception: pass
        return None

    def _has(self, dp, i):
        """True when the channel has a key (asked once per touched channel)"""   # V611 (S11)
        k = (dp, i)
        if k in self.have: return True
        self.cb = self.cb or self._channelbag(self.rig)   # the action may have been made by the first key of this very gesture
        fc = self.cb.fcurves.find(dp, index=i) if self.cb is not None else None
        if fc is not None and len(fc.keyframe_points): self.have.add(k); return True
        return False

    def hold_frame(self):
        f0 = int(self.scene.frame_start)
        return int(min(f0, self.first)) if self.first is not None else f0

    def key(self, pb, path, frame, before=None, index=-1, group=None):
        """Key pb.<path> at `frame` (all array elements when index = -1, else that one). `before` = the value(s) before the gesture (a number for a scalar or a given index, a sequence for a whole path); None = no hold key (unknown)."""
        group = group or pb.name; dp = pb.path_from_id(path); f0 = self.hold_frame()
        cur = getattr(pb, path)
        try: n = len(cur)
        except TypeError: n = 0
        idxs = ([index] if index >= 0 else (list(range(n)) if n else [-1]))
        if before is not None and "S10" not in __import__("v611_release").OFF:   # V611 (S10): a never-keyed channel the gesture did not change gets no key at all (neither the hold key nor the current one): Smooth and the Backspace reset hand over every path of the control, changed or not
            same = [i for i in idxs if not self._has(dp, max(i, 0)) and self._same(cur, before, i, n)]
            if index >= 0 or len(same) == len(idxs): idxs = [i for i in idxs if i not in same]   # one channel asked for: that channel; a whole path: all of it or none (a vector keyed in part would leave its other elements to the interpolation of later keys)
            if not idxs: return
        if before is not None and frame > f0:
            miss = [i for i in idxs if not self._has(dp, max(i, 0))]
            if miss:
                saved = tuple(cur) if n else cur
                try:
                    if n: setattr(pb, path, tuple(before) if hasattr(before, "__len__") else tuple(before for _ in range(n)))
                    else: setattr(pb, path, float(before))
                    for i in miss:
                        pb.keyframe_insert(path, index=i, frame=f0, group=group, keytype='GENERATED'); self.added.append((dp, max(i, 0), f0))
                finally:
                    setattr(pb, path, saved)
        for i in idxs:
            pb.keyframe_insert(path, index=i, frame=frame, group=group); self.have.add((dp, max(i, 0)))

    @staticmethod
    def _same(cur, before, i, n):
        """V611 (S10): element i of the current value equals the value before the gesture (1e-7)"""
        try:
            c = cur[i] if n else cur
            b = (before[i] if hasattr(before, "__len__") else before) if n else (before[0] if hasattr(before, "__len__") else before)
            return abs(float(c) - float(b)) < 1e-7
        except Exception: return False

    def done(self):
        """the hold keys get CONSTANT interpolation (only the channels this gesture wrote the hold key on are looked at)"""   # V611 (S11): was a walk over every f-curve of every slot with a set rebuilt in the loop
        if not self.added: return
        want = set(self.added); self.cb = self.cb or self._channelbag(self.rig)
        for dp, i in {(d, i_) for d, i_, _f in want}:
            fc = self.cb.fcurves.find(dp, index=i) if self.cb is not None else None
            if fc is None: continue
            for k in fc.keyframe_points:
                if (dp, i, int(round(k.co.x))) in want: k.interpolation = 'CONSTANT'
        self.added = []


# the pre-gesture snapshot of face_grab.snapshot(): path -> key of that dict
SNAP_KEY = {"location": "loc", "rotation_quaternion": "q", "rotation_euler": "e", "rotation_axis_angle": "aa", "scale": "sc"}


def before_from_snap(snap, path, index=-1):
    """value(s) of `path` in a face_grab.snapshot() dict; one element when index >= 0"""
    v = snap.get(SNAP_KEY.get(path));
    if v is None: return None
    return v[index] if index >= 0 else v
