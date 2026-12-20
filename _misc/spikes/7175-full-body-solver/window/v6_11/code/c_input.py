"""c_input.py - v6.11 slice C (input behaviour): the Smooth pose brush, Reset of the whole character and Backspace on a bendy bone.
Why a new file: the three behaviours are larger than a hunk; face_bridge.py / face_grab.py only call into here (a few lines each), so the merge with the other slices stays small.

Invariants
  * Everything here writes ONLY pose bone channels of the rig (location, rotation, scale, bbone curves). Nothing else, no object data, no custom properties (IK/FK switches stay).
  * A Smooth stroke is ONE undo step; Esc / right click restores every channel it touched exactly.
  * Rest values: location 0, rotation identity, scale 1, bbone curves 0, on unlocked channels only (a rig that locks a channel keeps it).
  * Pins stay pins. A joint that carries a pin (location or rotation) is not smoothed (its target stays held); after the stroke the remaining pins are planted again on the joint
    as the rig shows it (the same rule as Reset and Backspace on a joint), so the next drag does not pull back.
"""
import bpy, math, time
import numpy as np
from mathutils import Quaternion
import face_grab as fg, hand_bend as hb

BB = hb.BB
RATE_PX = 1.0 / 220.0     # V611 (C3): 220 px of mouse travel relax a control under the brush centre by 63 % (the rate is per travelled pixel, so a still mouse changes nothing)
FACE_R = 0.30             # V611 (C3): brush radius on a face / finger area, as a share of the head height
BODY_R = 0.10             # V611 (C3): brush radius on the body, as a share of the character's bounding box diagonal (a limb is about 0.05 thick, the rest is the falloff to the neighbours)
STEP_PX = 4.0            # V611 (R-S11): a Smooth step runs after this many pixels of travel
P_EVERY = 6              # V611 (R-S11): skin read / highlight rebuild every this many steps
MIN_W = 0.12              # V611 (C3): a face control weighs in from this influence on (a tiny share would only make the stroke noisy)


def relax_pb(pb, a, curves=True, transform=True):
    """V611 (C3): move the channels of one pose bone the share `a` (0..1) of the way to rest. Locked channels stay. Returns True when something moved."""
    if a <= 1e-6: return False
    moved = False
    if transform:
        for i in range(3):
            if not pb.lock_location[i] and abs(pb.location[i]) > 1e-9: pb.location[i] = pb.location[i] * (1.0 - a); moved = True
            if not pb.lock_scale[i] and abs(pb.scale[i] - 1.0) > 1e-9: pb.scale[i] = pb.scale[i] + (1.0 - pb.scale[i]) * a; moved = True
        if pb.rotation_mode == 'QUATERNION':
            q = pb.rotation_quaternion.copy()
            if abs(q.angle) > 1e-7:
                if not any(pb.lock_rotation): q = q.slerp(Quaternion((1, 0, 0, 0)), a)
                else:
                    e = q.to_euler()
                    for i in range(3):
                        if not pb.lock_rotation[i]: e[i] *= (1.0 - a)
                    q = e.to_quaternion()
                pb.rotation_quaternion = q; moved = True
        elif pb.rotation_mode != 'AXIS_ANGLE':
            for i in range(3):
                if not pb.lock_rotation[i] and abs(pb.rotation_euler[i]) > 1e-9: pb.rotation_euler[i] = pb.rotation_euler[i] * (1.0 - a); moved = True
    if curves and pb.bone.bbone_segments > 1:
        for p in BB:
            v = getattr(pb, p)
            if abs(v) > 1e-9: setattr(pb, p, v * (1.0 - a)); moved = True
    return moved


def offset(pb):
    """V611 (C3): how far a control is from rest: metres + radians + scale + curves, summed (tests use it to prove a monotone decrease)."""
    q = pb.rotation_quaternion.angle if pb.rotation_mode == 'QUATERNION' else sum(abs(x) for x in pb.rotation_euler)
    return float(sum(abs(x) for x in pb.location) + q + sum(abs(x - 1) for x in pb.scale) + (sum(abs(getattr(pb, p)) for p in BB) if pb.bone.bbone_segments > 1 else 0.0))


def _seg_dist(p, h, t):
    d = t - h; L = float(d @ d)
    u = 0.0 if L < 1e-12 else min(1.0, max(0.0, float((p - h) @ d) / L))
    return float(np.linalg.norm(p - (h + d * u)))


def _keyed(context, rig, names, saved=None):
    """V611 (C3): Auto key on = the touched controls are keyed like after a drag (changed or not, one key per channel group).
    V611 (K1): `saved` = {control: (face_grab snapshot, [bbone values])} from before the stroke (Smooth): a channel without any key also gets its pre-stroke value on the first frame (v611_keys.py)."""
    if not context.scene.tool_settings.use_keyframe_insert_auto: return
    import v611_keys as VK; kb = VK.KeyBatch(rig)
    for n in names:
        pb = rig.pose.bones[n]; paths = ["location", "rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler", "scale"] + (list(BB) if pb.bone.bbone_segments > 1 else [])
        sv = (saved or {}).get(n)
        for p in paths:
            try: kb.key(pb, p, context.scene.frame_current, (VK.before_from_snap(sv[0], p) if p in VK.SNAP_KEY else sv[1][BB.index(p)]) if sv else None, group=pb.name)
            except Exception: pass
    kb.done()


# ---------------------------------------------------------------------------------------------------------------- Smooth brush
class Stroke:
    """V611 (C3): one Smooth stroke. Every control under the brush relaxes towards rest at a rate proportional to the mouse travel, strongest at the centre."""
    def __init__(self, op, context, event, core):
        self.op = op; self.core = core; self.S = op.S; self.rig = bpy.data.objects[op.S["rig"]]; self.m0 = (event.mouse_region_x, event.mouse_region_y); self.last = self.m0
        self.saved = {}; self.touched = set(); self.travel = 0.0; self.moves = 0; self.r_world = None; self.v = None   # V611 (M5): brush radius (world) and the skin point it sits on, read by look.draw_extras for the ring
        fk = core.R.map.get("fk", {}); B = self.rig.pose.bones
        self.joints = [(jn, info["control"]) for jn, info in fk.items() if info.get("control") in B]
        vg = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups}
        self.bendy = [b.name for b in B if b.bone.bbone_segments > 1 and b.name in vg]
        self.blocked = self._blocked(core, fk); self.acc = 0.0; self.segs = {}; self.p_before = self._pin_points(core)   # V611 (R-S10, R-S11)
    def _blocked(self, core, fk):
        """V611 (R-S10): joints Smooth must not relax: a joint with a pin (location or rotation) AND every joint on the way from it to the root (relaxing a parent moves the pinned child), a joint with a lock (its own channels stay). Names of CONTROLS (the face branch skips the controls of such joints)."""
        S = core.R.S; out = set()
        for jn, st in core.pins.items():
            if jn not in S.idx: continue
            if st["loc"] is not None or st["rot"] is not None:
                j = S.idx[jn]
                while j >= 0: out.add(S.names[j]); j = int(S.parent[j])
            elif st["stop"] or st["lrot"]: out.add(jn)
        return {fk[jn].get("control") for jn in out if jn in fk and fk[jn].get("control")}
    def _pin_points(self, core):
        S = core.R.S; core.R.rebind(); P, D = core.R.joint_world(); return {jn: P[S.idx[jn]].copy() for jn, st in core.pins.items() if st["loc"] is not None and jn in S.idx}
    def radius_px(self, region, rv3d):
        """V611 (M5): the brush radius in pixels at the current skin point (world radius carried to the screen by the view's right axis); None before the first move."""
        if self.v is None or self.r_world is None: return None
        from bpy_extras import view3d_utils; from mathutils import Vector
        p = Vector(self.op.P[self.v]); right = rv3d.view_matrix.inverted().to_3x3() @ Vector((1, 0, 0)); a = view3d_utils.location_3d_to_region_2d(region, rv3d, p); b = view3d_utils.location_3d_to_region_2d(region, rv3d, p + right * self.r_world)
        return float((a - b).length) if a is not None and b is not None else None
    def _save(self, name):
        if name not in self.saved:
            pb = self.rig.pose.bones[name]; self.saved[name] = (fg.snapshot(pb), [getattr(pb, p) for p in BB])
    def _world_seg(self, name):
        sg = self.segs.get(name)   # V611 (R-S11): the segments are cached until something was relaxed (then the cache is emptied), not recomputed with two matrix products per bone and mouse move
        if sg is None:
            pb = self.rig.pose.bones[name]; M = np.array(self.rig.matrix_world); sg = self.segs[name] = (M[:3, :3] @ np.array(pb.head) + M[:3, 3], M[:3, :3] @ np.array(pb.tail) + M[:3, 3])
        return sg
    def weights(self, v):
        """V611 (C3): ({face control name: weight}, {body control: weight}, {bendy bone: weight}) at the skin point v. Face and fingers where a face control reaches (as the grab itself decides), else the body."""
        op = self.op; sc = op.sc; P = op.P; p = P[v]; wm = bpy.context.window_manager
        if not wm.facegrab_body and fg.candidates_at(sc, v):
            r = FACE_R * self.S["head_h"]; self.r_world = r; dist = np.linalg.norm(P - p, axis=1); idx = np.nonzero(dist < r)[0]; f = (1.0 - dist[idx] / r) ** 2
            w = (sc.W[:, idx] * f).max(axis=1)
            return {sc.names[i]: float(w[i]) for i in np.nonzero(w >= MIN_W)[0] if sc.names[i] not in self.blocked}, {}, {}   # V611 (R-S10)
        r = BODY_R * float(np.linalg.norm(P.max(axis=0) - P.min(axis=0))); self.r_world = r; body = {}; bend = {}
        for jn, ctl in self.joints:
            st = self.core.pins.get(jn)
            if (st and (st["loc"] is not None or st["rot"] is not None)) or ctl in self.blocked: continue   # a pinned joint keeps its target; V611 (R-S10): so do the joints above it and the locked ones
            h, t = self._world_seg(ctl); d = _seg_dist(p, h, t)
            if d < r: body[ctl] = (1.0 - d / r) ** 2
        for n in self.bendy:
            h, t = self._world_seg(n); d = _seg_dist(p, h, t)
            if d < r: bend[n] = (1.0 - d / r) ** 2
        return {}, body, bend
    def step(self, context, event):
        op = self.op; m = (event.mouse_region_x, event.mouse_region_y); d = math.hypot(m[0] - self.last[0], m[1] - self.last[1])
        if d < 0.5: return
        self.last = m; self.travel += d; self.acc += d
        if self.acc < STEP_PX: return   # V611 (R-S11): one pick and one relax per STEP_PX of travel, not per mouse event (the rate is per travelled pixel, so the result is the same)
        d = self.acc; self.acc = 0.0
        if self.S.get("stale"): bpy.context.view_layer.update(); op.P = op.world.read(); self.S["stale"] = False
        v = op.pick_vertex(context, m)
        if v is None: return
        self.v = v   # V611 (M5)
        k = 1.0 - math.exp(-d * RATE_PX); face, body, bend = self.weights(v); moved = False; B = self.rig.pose.bones
        for n, w in face.items(): self._save(n); moved |= relax_pb(B[n], min(1.0, k * w)); self.touched.add(n)
        for n, w in body.items(): self._save(n); moved |= relax_pb(B[n], min(1.0, k * w), curves=False); self.touched.add(n)
        for n, w in bend.items(): self._save(n); moved |= relax_pb(B[n], min(1.0, k * w), transform=False); self.touched.add(n)
        self.moves += 1; self.S["smooth_n"] = len(self.touched); self.S["smooth_dbg"] = (int(v), len(face), len(body), len(bend), self.r_world)   # V611 (P9): what the last step found (tests print it when a check fails)
        if moved:
            self.segs.clear()
            if self.moves % P_EVERY == 0: bpy.context.view_layer.update(); op.P = op.world.read()   # V611 (R-S11): the skin positions are read again only every P_EVERY relaxations (the ray cast always sees the live mesh); the end of the stroke reads them for good
        if self.moves % P_EVERY == 1: op.hover(context, event)   # V611 (R-S11): the highlight (a batch over every vertex) follows the brush every P_EVERY steps, not every move
        op.ov.label_xy = m; context.area.tag_redraw()
    def _pins_moved(self, core):
        bpy.context.view_layer.update(); now = self._pin_points(core)
        return any(float(np.linalg.norm(now[jn] - p)) > 1e-3 for jn, p in self.p_before.items() if jn in now)
    def end(self, context, commit):
        op = self.op; S = self.S; core = self.core; S["smooth"] = None
        if commit and self.touched and self._pins_moved(core):   # V611 (R-S10): safety net: when a pin moved more than 1 mm anyway the stroke is undone, pins are exact
            commit = False; core.say("smoothing would move a pin: stroke undone (unpin to smooth there)")
        if commit and self.touched:
            _keyed(context, self.rig, self.touched, self.saved); bpy.context.view_layer.update(); core.mem = None; core.dirty = True; core.recapture_pins()
            bpy.ops.ed.undo_push(message="Puppet: smooth"); core.say("smoothed %d controls" % len(self.touched))
        elif not commit:
            for n, (s, bb) in self.saved.items():
                pb = self.rig.pose.bones[n]; fg.restore(pb, s)
                for p, y in zip(BB, bb): setattr(pb, p, y)
            bpy.context.view_layer.update(); core.mem = None; core.dirty = True
        op.P = op.world.read(); S["stale"] = True; op.ov.msg = op.HINT; op.refresh_overlay(S.get("choice")); context.area.tag_redraw()


def smooth_start(op, context, event, core):
    """V611 (C3): Shift held before the left press (or the Smooth mode button) starts a stroke."""
    op.S["smooth"] = Stroke(op, context, event, core); op.ov.msg = "smoothing  (drag over the part, Esc = cancel)"; context.area.tag_redraw(); return {'RUNNING_MODAL'}


def smooth_event(op, context, event):
    """V611 (C3): while a stroke runs it owns the mouse, wherever the pointer goes."""
    st = op.S["smooth"]
    if event.type == 'MOUSEMOVE': st.step(context, event); return {'RUNNING_MODAL'}
    if event.type == 'LEFTMOUSE' and event.value == 'RELEASE': st.end(context, True); return {'RUNNING_MODAL'}
    if event.type == 'WINDOW_DEACTIVATE' or (event.type == 'LEFTMOUSE' and event.value in {'PRESS', 'CLICK', 'DOUBLE_CLICK'}): st.end(context, True); return {'RUNNING_MODAL'}   # V611 (R-S16): the stroke ends on the window losing focus or a new press (the release got lost); a release can never be missed to the view orbit, because the orbit is not allowed to start (middle mouse is taken below)
    if (event.type == 'ESC' or event.type == 'RIGHTMOUSE') and event.value == 'PRESS': st.end(context, False); return {'RUNNING_MODAL'}
    if event.type == 'TIMER' or event.type.startswith("WHEEL"): return {'PASS_THROUGH'}   # V611 (R-S16): middle mouse and the numpad no longer pass during a stroke (an orbit started mid-stroke could swallow the release)
    return {'RUNNING_MODAL'}


# ---------------------------------------------------------------------------------------------------------------- Reset
def reset_all(context, S, core):
    """V611 (C2): the header Reset: the WHOLE character to rest in one undo step (every pose bone: location, rotation, scale, bbone curves; switches and pins stay).
    The header cannot know a hovered bone, so it is the big hammer; Backspace is the one under the mouse."""
    rig = bpy.data.objects[S["rig"]]; names = []
    for pb in rig.pose.bones:
        if relax_pb(pb, 1.0): names.append(pb.name)
    _keyed(context, rig, names); bpy.context.view_layer.update(); core.mem = None; core.dirty = True; core.recapture_pins()
    bpy.ops.ed.undo_push(message="Puppet: reset the whole character"); core.say("whole character back to rest (%d controls)" % len(names)); return len(names)


def reset_bbone_at(op, context, event, core):
    """V611 (F1): kept only as a name: Backspace over a bent bendy chain is handled by hand_bend.reset_bend_at (bend2: chains, tweak / handle controls, ONE undo step). The old body straightened one bone's curves and left the chain's other bones and tweak controls bent."""
    import hand_bend; return hand_bend.reset_bend_at(op, context, event, core)
