"""R54 (v5.5, after the review of v5.4; every change is marked `# R54 (review of v5.4, finding N): why`): (1) the press pose is read clamped as in v5.3 and every pin carries the press offset into the solver (findings 1, 2); (2) one pin-versus-joint rule: a pin follows only when its own limb was posed, otherwise it holds and is drawn where it holds, an away pin is pulled back at most RAMP_MM per mouse move (finding 3); (3) persistent handlers, load_post, register twice, unregister removes the timer (finding 4); (4) hidden objects carry an ID property and are given back after undo / save / load (finding 5); (5) notes in the sidebar, shorter labels, stale overlay lines cleared after undo (findings 8, 9).
W5 / M51 / M52 / M53 / V54 (window edition on kit v5.3): Puppet Pose research prototype, hand-test version. V54 lines (v5.4, after the first hands-on session): (1) pins, locks and each pin's captured place travel with undo and redo (stored as an ID property of the armature object, re-read after every undo / redo; placing or removing a pin is its own undo step);
(2) the tool hides the rig bones while it is the active tool and gives them back when another tool is chosen (sidebar checkbox "Hide rig bones while the tool is active"); (3) pins are captured from the rig as it is evaluated (what the marker shows), not from the solver's forward-kinematics pose; (4) "Clear all" and "Reset pose to start" sit above the pin list; (5) optional label / notes in the overlay title area (generic launcher). NEW FILE (W5 lines are from the v5 window edition, M51 lines the v5.1 adaptation, M52 lines the v5.2 adaptation, M53 lines the v5.3 adaptation). Uses puppet.py and the solver files of kit v5.3 unchanged.
M53: (1) kit v5.3 step() also works with the old solver (unbudgeted, never pending): the workaround in Drag.move is gone, the "Old" choice goes through the same step() / settle() / polish() path. (2) Timer: while pending -> settle();
when not pending, the mouse has been still for one tick (QUIET_S since the last mouse step) and the pose is not tight -> polish() (the tight solve, so the pose at rest equals what release() writes; never while the mouse moves).
The "settling" overlay is shown only while the pose is really on its way (big flicks, a pin that fades out). (3) Carry: the checkbox "Arms ride with the chest" is replaced by one row of three choices (solver.carry_mode: rigid | hang | room),
make_solver no longer gets carry=. (4) release() has a time cap (kit RELEASE_CAP_MS, 250 ms): when it was used up the overlay says "release stopped early", the result is kept in Core.last_result["release"]; sidebar row "Release cap (ms)".
(5) A pin switched off in the middle of a drag fades out over about 35 solving calls (kit `fading`): pending stays True, the timer keeps calling settle(); Esc / RMB / Ctrl+Z still restore exactly.
M52: the budgeted anytime API of kit v5.2: ONE DragSession.step(target) per coalesced mouse move (it solves for a time budget and writes); while the button is held and the mouse is still a window timer (30 ms) calls
settle() until it returns False and redraws after each call, so a fast flick is followed over the next frames; release() finishes what is pending; Esc / RMB cancels exactly also while pending. Overlay: "settling", sub-steps of the last step,
red line with the joints the rig could not follow (unfollowed) after the release. Sidebar: step budget (ms) and "arms ride with the chest" (carry). The window no longer rebases anything (the kit does not either): pins hold where they were placed.
M51: every mouse move is ONE call DragSession.step(target in scene units); pins and locks switched while the left button is held go through set_pin / clear_pin / set_lock / clear_lock of the session
(they hold the joint where it is now); new switch LOCK joint (stop + rotation together); overlay shows the write rounds; Reset pose is an operator with UNDO.

Layers
  Core            : state (pins and locks per joint, hover, active joint, the solver) and the logic, no UI. begin_drag / move / finish / cancel are used by the modal operator
                    and by the headless tests. Pins are WORLD position (and world orientation) captured when placed and kept until removed (they survive drags and undo).
  W5Session       : DragSession that takes the captured pin positions and orientations instead of the press pose.
  operators       : puppet.drag (modal, coalesced mouse moves, one undo step per drag, Esc / right mouse cancels), puppet.toggle (the four switches, clear joint, clear all),
                    puppet.reset_pose, puppet.hover (keymap of the tool on MOUSEMOVE, passes through)
  tool + sidebar  : workspace tool "Puppet Pose" for Pose Mode with its own keymap, N panel tab "Puppet"
  overlay         : gpu / blf draw handler (dots, the four state markers, drag line, legend, key hints, step time)
V54: pins and locks are part of undo (ID property PINS_KEY on the armature object, written after every change, re-read after every undo / redo); they are saved in the .blend as a side effect.
"""
import os, sys, time, math, json  # V54 (json)
import numpy as np
import bpy, gpu, blf
from bpy.app.handlers import persistent  # R54 (finding 4)
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from mathutils import Vector, geometry

HERE = os.path.dirname(os.path.abspath(__file__))  # W5
if HERE not in sys.path: sys.path.insert(0, HERE)  # W5
import puppet as pp  # W5

TITLE = "Puppet Pose research prototype (v5.5)"  # W5, M52, M53, V54, R54
PINS_KEY = "_puppet_pins_v55"  # R54 (review of v5.4, finding 6): leading underscore, so the pin text no longer shows in Object Properties > Custom Properties. V54: name of the ID property on the armature object that holds the pins and locks (so that Blender's undo snapshots them with the pose)
BONES_TICK_S = 0.2  # V54: how often the timer looks at the active tool
AWAY_MM = 2.0; AWAY_DEG = 3.0  # R54 (finding 3): a pin more than this from its joint (position / orientation) is "away"
SIG_TOL = 1e-5  # R54 (finding 3): a control channel that differs more than this from what was stored with the pin counts as changed by the animator
RAMP_MM = 6.0  # R54 (finding 3): an away pin is pulled back toward its held place by at most this much (mm of the held point) per mouse move: no one-frame yank
RAMP_ROT_MOVES = 16  # R54 (finding 3): the same for the orientation of an away rotation pin: over this many mouse moves
HID_KEY = "_puppet_hid"  # R54 (finding 5): ID property on an object the tool hid, so it can be given back after undo / save / file load (object hide flags are part of undo and of the saved file)
# W5: the keys (single plain keys, none of them is bound in Pose Mode of the Bforartists keymap: probed with the keymap, see TRY_ME.md)
# M51: LOCK joint wants K, but K is bound in Pose Mode of the Bforartists keymap (Pose: anim.keyframe_insert_menu, probed in a window, results\keys_probe.json). Plain letters that are not bound in
# Pose / Object Mode / 3D View / Window: C J M N O U V X Y (P and L only exist in Armature edit mode). U is used for LOCK joint.
KEYS = dict(PIN_LOC='P', PIN_ROT='O', LOCK_STOP='L', LOCK_ROT='J', LOCK_JOINT='U', CLEAR_JOINT='X', CLEAR_ALL='C')  # W5, M51
LABEL = dict(PIN_LOC="PIN location", PIN_ROT="PIN rotation", LOCK_STOP="LOCK stop", LOCK_ROT="LOCK rotation", LOCK_JOINT="LOCK joint", CLEAR_JOINT="clear joint", CLEAR_ALL="clear all")  # W5, M51
HINT = "LMB drag: pull joint   Esc/RMB: cancel   P: PIN loc   O: PIN rot   L: LOCK stop   J: LOCK rot   U: LOCK joint   X: clear joint   C: clear all   Ctrl+Z: undo"  # W5, M51
DRAG_HINT = "Puppet drag: release = done (one undo step)   Esc / RMB = cancel   P O L J U X C over a joint also work while you hold"  # M51
RED = (0.93, 0.18, 0.12, 1.0); BLUE = (0.16, 0.38, 0.95, 1.0); ORANGE = (1.0, 0.55, 0.0, 1.0); YELLOW = (1.0, 0.9, 0.2, 1.0)  # W5
KEY_TO_WHAT = {KEYS[k]: k for k in KEYS}  # M51: key letter -> action, for the keys while the button is held
QUIET_S = 0.030  # M52: a timer tick (every 8 ms) settles only when this long (s) has passed since the START of the last step() / settle() / polish() call: settle() then runs about every 30 to 38 ms
CARRY_CHOICES = [("rigid", "Rigid", "Hips or chest dragged: a free arm turns and moves with the chest, as if it were fixed to it (a straight arm that pointed sideways can end up pointing up). The default"),
                 ("hang", "Hang", "Hips or chest dragged: a free arm hangs from its shoulder. The shoulder goes along with the chest, the rest of the arm keeps its direction in the room"),
                 ("room", "Room", "Hips or chest dragged: a free arm stays where it is in the room (it does not follow the body); the head still follows the chest")]  # M53: carry_mode of the kit solver, with plain-word tooltips
PICK_PX = 90.0; HOVER_PX = 45.0; KEY_PX = 70.0  # W5: how near (screen pixels) the cursor must be: to start a drag, to hover, to place a switch with a key


def short(n): return n.split(":")[-1]  # W5


class W5Session(pp.DragSession):  # W5
    """DragSession whose pins hold the positions (and orientations) captured when the pin was placed, not the pose at press.
    M51: v5.1 itself holds a pin where the joint is at press (specs at press) or where it is NOW (set_pin in the middle of a drag). The window keeps the captured place instead (pins survive drags and undo), so
    after the kit has built its pins the captured positions replace them; a pin switched on during the drag registers the place where it is now in w5_pos / w5_rot."""
    w5_pos = {}; w5_rot = {}  # W5

    def _rebuild(self):  # W5
        super()._rebuild()  # W5
        for k, pn in enumerate(self.pins):  # W5
            if len(pn) == 2 and pn[0] in self.w5_pos: self.pins[k] = (pn[0], np.array(self.w5_pos[pn[0]], float))  # W5
        for j, Wm in self.w5_rot.items(): self.ref.W[j] = np.array(Wm, float)  # W5: the held orientation is the captured one


def _kind(st):  # M51: the session's pin kind of a state dict (None: no pin)
    if st is None: return None
    return "both" if (st["loc"] is not None and st["rot"] is not None) else ("loc" if st["loc"] is not None else ("rot" if st["rot"] is not None else None))


def _rot_deg(A, B):  # R54 (finding 3): angle between two rotation matrices, degrees
    c = (float(np.trace(np.asarray(A, float).T @ np.asarray(B, float))) - 1.0) / 2.0; return math.degrees(math.acos(min(1.0, max(-1.0, c))))


def _orthonormal(M):  # R54 (finding 3): nearest rotation matrix (SVD), for the blend of two orientations
    U, _, Vt = np.linalg.svd(M); Rm = U @ Vt
    if np.linalg.det(Rm) < 0: U[:, -1] *= -1; Rm = U @ Vt
    return Rm


class Drag:  # W5
    """one drag, logic only. move() always solves for the target it is given (scene units; the caller hands over the newest mouse position)"""
    def __init__(self, core, jd, pose, items, controls, key, from_mem):  # W5
        self.core = core; R = core.R; S = R.S; self.jd = jd; self.items = items; self.controls = controls; self.from_mem = from_mem; self.pose0 = pose.copy(); self.pose = pose
        # R54 (review of v5.4, finding 2): pins live in rig space (where the marker is); the solver works in its own model of the body (clamped angles, rest lengths) and the writer is relative (rig change = solver change since press).
        # So a pin is held in the solver's frame at its rig place plus the press offset of its joint (solver pose at press minus rig at press); without it the first frame pulled a pinned joint by the whole offset (up to 150 mm)
        R.rebind(); Prig0, Drig0 = R.joint_world(); self.offP = pose.P - Prig0; self.offR = np.einsum('nij,nkj->nik', pose.W, Drig0)   # offR[j] = W_solver[j] @ D_rig[j].T
        specs = []; locks = []; pos = {}; rot = {}
        for jn, st in core.pins.items():  # W5
            j = S.idx[jn]
            if j != jd:                                                  # a joint that is dragged is released from its own pins for the drag; they are captured again where it ends
                kind = _kind(st)
                if kind: specs.append(dict(joint=jn, kind=kind, along=None, id=None))
                if st["loc"] is not None: pos[j] = self.pin_loc_solver(j, st)  # R54 (finding 2): into the solver's frame (was st["loc"])
                if st["rot"] is not None: rot[j] = self.offR[j] @ st["rot"]  # R54 (finding 2) (was st["rot"])
            if st["stop"] or st["lrot"]: locks.append(dict(joint=jn, stop=bool(st["stop"]), rot=bool(st["lrot"]), id=None))
        # R54 (finding 3): a pin that is away from its joint (held in its stored place after a body move by hand, or after an undo) is not pulled in one frame: the solver gets the joint's own place at press,
        # and the held place moves toward the stored place by RAMP_MM per mouse move (orientation: over RAMP_ROT_MOVES moves). The first frame has no yank
        self.ramp = {}; self.ramp_moves = 0
        for j in list(pos):
            gap = float(np.linalg.norm(pos[j] - pose.P[j])) / R.K * 1e3
            if gap > AWAY_MM: self.ramp[("loc", j)] = (pose.P[j].copy(), pos[j].copy()); pos[j] = pose.P[j].copy()
        for j in list(rot):
            if _rot_deg(rot[j], pose.W[j]) > AWAY_DEG: self.ramp[("rot", j)] = (pose.W[j].copy(), np.array(rot[j], float)); rot[j] = pose.W[j].copy()
        sess = W5Session(R, core.solver, core.mode, pinned=[], memory=None, budget_ms=core.budget_ms); sess.w5_pos = pos; sess.w5_rot = rot  # M52: budget from the sidebar
        sess.press(pose, jd, key=key, pin_specs=specs, locks=locks, authored=False)  # W5
        self.sess = sess; self.specs = specs; self.locks = locks
        self.digest0 = R.digest()
        self.snap = R.snapshot(self.controls)                        # W5: before the switches are flipped, so Esc restores them too
        self.flipped = R.set_mode(core.mode) if core.mode != "keep" else []
        if self.flipped: R.update()
        self.times = []; self.rounds = []; self.n_moves = 0; self.toggles = []; self.target_draw = None
        self.polish_times = []; self.calls = []; self.ev_idx = 0; self.last_mouse = 0.0  # M53: polish() calls, a log of every solving call (kind, start, end, pending after, number of the mouse event whose target it solved: for the lag measurements)
        self.sub_counts = []; self.settle_times = []; self.settle_rounds = []; self.settle_log = []; self.last_substeps = 0  # M52: sub-steps per step() call; time of every settle() call; trace of the settle ticks (for the tests)

    def advance_ramp(self):  # R54 (finding 3)
        """one mouse move: every away pin's held place goes one step toward its stored place (solver frame); the session's pin list and reference orientations are updated in place"""
        if not self.ramp: return
        self.ramp_moves += 1; sess = self.sess; R = self.core.R
        for (kind, j), (a, b) in self.ramp.items():
            if kind == "loc":
                dist = float(np.linalg.norm(b - a)); t = 1.0 if dist < 1e-12 else min(1.0, self.ramp_moves * RAMP_MM * 1e-3 * R.K / dist); pt = a + (b - a) * t
                sess.w5_pos[j] = pt
                for k, pn in enumerate(sess.pins):
                    if len(pn) == 2 and pn[0] == j: sess.pins[k] = (j, pt.copy())
            else:
                t = min(1.0, self.ramp_moves / float(RAMP_ROT_MOVES)); Wm = _orthonormal(a * (1 - t) + b * t)
                sess.w5_rot[j] = Wm; sess.ref.W[j] = Wm

    def move(self, target_world):  # W5, M51, M52
        """M52: one call per coalesced mouse move, target in scene units: DragSession.step = solve for the budget + write + update until the rig matches the solver. The pose is a solved sub-step on the way
        to the target; sess.pending says that more is to come (the window timer calls settle())"""
        s0 = self.sess.n_substeps; tw = np.asarray(target_world, float)
        self.advance_ramp()  # R54 (finding 3)
        t0 = time.perf_counter()
        self.pose = self.sess.step(tw)  # M53: kit v5.3 step() works with every solver (the old one: unbudgeted, never pending), the M52 workaround for the old solver is gone
        ms = (time.perf_counter() - t0) * 1e3
        self.last_substeps = max(self.sess.n_substeps - s0, 1); self.sub_counts.append(self.last_substeps)
        self.calls.append(("step", t0, t0 + ms * 1e-3, bool(self.sess.pending), self.ev_idx, tw.copy(), self.joint_pos_world()))  # M53
        self.times.append(ms); self.rounds.append(self.sess.rounds[-1] if self.sess.rounds else 1); self.n_moves += 1; self.core.last_step_ms = ms; self.core.last_rounds = self.rounds[-1]; self.core.dirty = True; return ms

    @property
    def pending(self): return self.sess.pending  # M52

    def settle(self):  # M52
        """one timer tick: continue toward the newest target for one budget, write, update. Returns True while more is pending. The pose is the solver's pose (valid on the way)."""
        t0 = time.perf_counter(); more = self.sess.settle(); ms = (time.perf_counter() - t0) * 1e3; self.pose = self.sess.pose
        self.settle_times.append(ms); self.settle_rounds.append(self.sess.rounds[-1] if self.sess.rounds else 1); self.core.last_settle_ms = ms; self.core.dirty = True
        self.settle_log.append((ms, bool(more))); self.calls.append(("settle", t0, t0 + ms * 1e-3, bool(more), self.ev_idx, None, self.joint_pos_world()))  # M53
        return more

    def polish(self):  # M53
        """one timer tick when the mouse has been still and nothing is pending: the tight solve of the newest target (the pose release() would write), at most one budget per call. Returns True while the pose is still not tight."""
        t0 = time.perf_counter(); more = self.sess.polish(); ms = (time.perf_counter() - t0) * 1e3; self.pose = self.sess.pose
        self.polish_times.append(ms); self.core.last_settle_ms = ms; self.core.dirty = True; self.calls.append(("polish", t0, t0 + ms * 1e-3, bool(self.sess.pending), self.ev_idx, None, self.joint_pos_world()))
        return more

    @property
    def is_tight(self): return self.sess.is_tight  # M53

    def pin_loc_solver(self, j, st): return st["loc"] + self.offP[j]  # R54 (finding 2): a pin's held place in the solver's frame (R54 B: the held place of a pin that is away is its stored place)

    def joint_world(self): return self.sess.joint_positions_world() - self.core.R.to_world(self.offP)  # R54 (finding 2): drawn where the rig is (solver pose minus the press offset), so the dots do not jump at press. M51: the puppet pose of the drag in scene units

    def joint_pos_world(self): return self.core.R.to_world(self.sess.pose.P[self.jd]).copy()  # M53: where the dragged joint is now (scene units), for the call log

    # ---- M51: switches while the button is held ------------------------------------------------------------------------------------------------------
    def apply(self, jn, what):  # M51
        """switch something on or off in the middle of the drag. The state lives in the core (as between drags); the session gets the change through set_pin / clear_pin / set_lock / clear_lock,
        so the joint holds where it is now and nothing moves. A pin on the dragged joint itself is only captured where the drag ends."""
        core = self.core; S = core.R.S; touched = set(core.pins) if what == "CLEAR_ALL" else {jn}
        txt = core.toggle(jn, what, self.sess._now())
        for t in touched | (set(core.pins) if what == "CLEAR_ALL" else set()):
            if t in S.idx: self.sync(t)
        self.toggles.append((what, jn, self.n_moves)); return txt

    def sync(self, jn):  # M51
        core = self.core; S = core.R.S; j = S.idx[jn]; st = core.pins.get(jn); sess = self.sess
        if j != self.jd:
            want = _kind(st); cur = next((p["kind"] for p in sess.pin_list if p["joint"] == jn and not p.get("along")), None)
            self.ramp.pop(("loc", j), None); self.ramp.pop(("rot", j), None)  # R54 (finding 3): a switch flipped during the drag: the pin holds where the joint is now, no ramp
            if st is not None and st["loc"] is not None: sess.w5_pos[j] = self.pin_loc_solver(j, st)  # R54 (finding 2): into the solver's frame
            else: sess.w5_pos.pop(j, None)
            if st is not None and st["rot"] is not None: sess.w5_rot[j] = self.offR[j] @ st["rot"]  # R54 (finding 2)
            else: sess.w5_rot.pop(j, None)
            if want != cur:
                if want is None: sess.clear_pin(jn)
                else: sess.set_pin(jn, want)
        stop = bool(st and st["stop"]); lrot = bool(st and st["lrot"]); cl = next((l for l in sess.lock_list if l["joint"] == jn), None)
        if (stop or lrot) and (cl is None or bool(cl["stop"]) != stop or bool(cl["rot"]) != lrot): sess.set_lock(jn, stop=stop, rot=lrot)
        elif not (stop or lrot) and cl is not None: sess.clear_lock(jn)

    def finish(self, autokey, frame):  # W5
        core = self.core; R = core.R; t0 = time.perf_counter(); fr = self.sess.release(max_ms=core.release_cap_ms); t1 = time.perf_counter(); keyed = 0
        self.pose = self.sess.pose  # R53 (review of v5.3, finding 2): release() may still solve; remember and capture pins from the pose it wrote, not the pose before
        if autokey: keyed = R.key_controls(self.controls, frame, switch_props='changed', changed_switches=self.flipped)
        core.mem = (self.pose.copy(), self.sess.key_end)
        Prig, Drig = R.joint_world()  # V54: the rig as evaluated now (what the marker shows), not the solver's forward-kinematics pose (on Rigify they differ by 5 to 170 mm after a read from the rig)
        for jn, st in core.pins.items():                             # W5: the dragged joint's pins are captured again where it ended (M51: also those switched on during the drag)
            j = R.S.idx[jn]
            if j != self.jd: continue
            if st["loc"] is not None: st["loc"] = Prig[j].copy()  # V54: was self.pose.P[j]
            if st["rot"] is not None: st["rot"] = Drig[j].copy()  # V54: was self.pose.W[j]
        for jn, st in core.pins.items():  # R54 (finding 3): the controls just written by the solver are not "the animator moved this limb": stamp every pin with the controls as they are now (an away pin stays away and keeps its stored place)
            if st["loc"] is not None or st["rot"] is not None: core.stamp(st, jn)
        core.save_pins()  # V54: the pins as they are after this drag travel with this undo step
        d1 = R.digest(); diff = R.diff_digest(self.digest0, d1, self.controls)
        # RV55 (review of v5.5, finding 5): the kit compares the rig with the solver's pose absolutely, so after a press with a read offset (a pose past the map's limits, a stretched limb) every move was listed as
        # "could not follow" although the relative write followed. The red line keeps only joints whose change since press differs from the solver's change (rig now vs solver pose minus the press offset)
        rel = np.linalg.norm(Prig - (self.pose.P - self.offP), axis=1) / R.K * 1e3
        unf = [dict(joint=u["joint"], mm=round(float(rel[R.S.idx[u["joint"]]]), 2)) for u in fr.get("unfollowed", []) if u["joint"] in R.S.idx and rel[R.S.idx[u["joint"]]] > pp.UNFOLLOW_MM]
        self.result = dict(fit_ms=(t1 - t0) * 1e3, keyed_channels=keyed, updates=fr["updates"], settled=fr["settled"], n_moves=self.n_moves, changes_besides_controls=diff["other"],
                           controls_written=len(self.controls), overridden=fr.get("overridden", []), flipped=self.flipped, unfollowed=unf, unfollowed_kit=fr.get("unfollowed", []), substeps=fr.get("substeps"), release=fr.get("release"))  # M52, M53 (release: stopped_early, solve_ms, cap_ms, substeps); RV55 (finding 5): unfollowed relative to press, the kit's list kept as unfollowed_kit
        core.last_result = self.result; core.last_release = fr.get("release"); core.release_t = time.perf_counter(); core.dirty = True; return self.result

    def cancel(self):  # W5
        R = self.core.R; R.restore(self.snap); R.clear_base(); R.pending_key_filter = None; self.core.dirty = True; self.core.save_pins()  # V54 (a pin switched during the cancelled drag stays; keep the stored copy equal)


class Core:  # W5
    def __init__(self):  # W5
        self.ready = False; self.R = None; self.solver = None; self.solver_name = "PUPPET"; self.mode = "keep"
        self.pins = {}; self.hover = None; self.active = None; self.mem = None; self.dirty = True; self.P = None
        self.drag = None; self.last_step_ms = None; self.last_rounds = None; self.last_result = None; self.msg = ""; self.msg_t = 0.0; self.init_snap = None
        self.events = 0; self.solved = 0; self.status_set = False; self.last_drag = None
        self.budget_ms = pp.BUDGET_MS; self.default_budget_ms = pp.BUDGET_MS; self.carry_mode = "rigid"; self.release_cap_ms = pp.RELEASE_CAP_MS; self.last_release = None; self.release_t = -1e9; self.last_settle_ms = None; self.settling = False; self.bones_saved = {}; self.bones_hidden = False; self.tool_was_active = False; self.leave_P = None; self.objs_hidden = []; self.label = ""; self.notes = ""; self.filepath = None; self.frame_flag = False; self.check_due = False; self._lc = {}; self.pins_default = False  # R54 (filepath: the file the tool was set up in; frame_flag: a frame change happened since the pins were last checked; _lc: limb control lists); V54 (bones_*, objs_hidden: what the tool hid while it is the active tool; label / notes: shown in the overlay title area); M52: sidebar tuning (budget of one step / settle call in ms; arms and head ride with the chest), "settling" flag for the overlay

    # ---- setup -------------------------------------------------------------------------------------------------------------------------------------
    def setup(self, map_path, tmp_dir, mode="keep", solver="PUPPET"):  # W5
        self.R = pp.Rig(map_path, tmp_dir); self.mode = mode; self.pins = {}; self.mem = None; self.hover = None; self.active = None; self.drag = None
        self.filepath = bpy.data.filepath; self.frame_flag = False; self._lc = {}  # R54 (finding 4)
        self.budget_ms = pp.BUDGET_MS_RIGGED if len(getattr(self.R, "_cbones", ()) or ()) > 0 else pp.BUDGET_MS  # M52: the kit's default for this rig (35 ms with constraint driven controls, else 25 ms)
        self.default_budget_ms = self.budget_ms; self.carry_mode = "rigid"; self.release_cap_ms = pp.RELEASE_CAP_MS; self.last_release = None  # M53
        self.set_solver(solver); self.init_snap = self.snap_all(); self.ready = True; self.dirty = True; self.save_pins(); return self  # V54: the (empty) pin set is stored, so the first undo step has it

    def set_solver(self, name):  # W5, M52
        self.solver_name = name
        self.solver = self.R.make_solver("puppet", spring=1.0) if name == "PUPPET" else self.R.make_solver("press_e+")  # M52, M53: no carry= argument any more (kit v5.3)
        if name == "PUPPET": self.solver.carry_mode = self.carry_mode  # M53: rigid | hang | room, a plain attribute of the staged solver

    def set_carry_mode(self, mode):  # M53
        if mode not in ("rigid", "hang", "room"): raise ValueError(mode)
        self.carry_mode = mode
        if self.ready and self.solver_name == "PUPPET": self.solver.carry_mode = mode  # the kit clears its cache; a drag in progress keeps the solver it started with (the sidebar row is disabled meanwhile)

    def snap_all(self):  # W5
        R = self.R; R.rebind(); s = {}
        for p in R.pb: s[p.name] = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale))
        for b, pr in R.switches: s[(b, pr)] = R.pb[b][pr]
        return s

    def restore_all(self, s):  # W5
        R = self.R; R.rebind()
        for k, v in s.items():
            if isinstance(k, tuple): R.pb[k[0]][k[1]] = v
            else:
                p = R.pb[k]; p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle, p.scale = v
        R.ob.update_tag(); R.vl.update()

    # ---- poses -------------------------------------------------------------------------------------------------------------------------------------
    def get_pose(self):  # W5
        """(pose, items, controls, key, from_memory): the remembered pose only when the rig is exactly in the state the last drag left, otherwise read from the rig"""
        R = self.R; R.rebind(); items = R.plan(self.mode); controls = [it[0] for it in items]; key = R.state_key(controls)
        from_mem = bool(self.mem is not None and self.mem[1].shape == key.shape and np.abs(self.mem[1] - key).max() < 1e-9)
        pose = self.mem[0].copy() if from_mem else R.read_pose()[0]  # R54 (review of v5.4, finding 1): clamped again as in v5.3 (clamp=False handed the solver a pose outside its limits: it snapped or froze the drag on Rigify); the pins carry the press offset instead (Drag.__init__). V54 had clamp=False (kit puppet.py:447 clamps the angles of a pose the rig really has; on Rigify that moved a foot by up to 170 mm from where the rig holds it, so pins and the solver start disagreed with the marker)
        return pose, items, controls, key, from_mem

    def joint_positions(self):  # W5, M51
        """joint positions in scene units (Rig.to_world) for the overlay and for hovering (the rig as it is now; the puppet pose while dragging)"""
        R = self.R
        if self.drag is not None: return self.drag.joint_world()
        if self.dirty or self.P is None:
            R.rebind(); self.P = R.to_world(R.joint_world()[0]); self.dirty = False
        return self.P

    # ---- the switches ------------------------------------------------------------------------------------------------------------------------------
    def state_of(self, jn):  # W5
        return self.pins.get(jn) if jn else None

    def toggle(self, jn, what, pose=None):  # W5, M51
        """returns a text for the user. Nothing is written to the rig. Pins hold the pose of `pose` (puppet units) at the moment they are placed."""
        R = self.R; S = R.S
        if what == "CLEAR_ALL": n = len(self.pins); self.pins = {}; self.save_pins(); return "cleared everything (%d joints)" % n  # V54 (save_pins)
        if jn is None or jn not in S.idx: return "no joint"
        j = S.idx[jn]
        if what == "CLEAR_JOINT":
            had = self.pins.pop(jn, None); self.save_pins(); return "%s: cleared" % short(jn) if had else "%s: nothing to clear" % short(jn)  # V54 (save_pins)
        if S.is_end[j] and what != "PIN_LOC": return "%s is an end point: only PIN location" % short(jn)
        st = self.pins.setdefault(jn, dict(loc=None, rot=None, stop=False, lrot=False))
        rigP = rigD = None
        if what in ("PIN_LOC", "PIN_ROT") and ((what == "PIN_LOC" and st["loc"] is None) or (what == "PIN_ROT" and st["rot"] is None)):
            R.rebind(); rigP, rigD = R.joint_world()  # V54: a pin holds the place where the rig shows the joint now (evaluated rig), not pose.P of the solver / read_pose (forward kinematics of clamped angles: up to 170 mm off on Rigify after an undo or a hand edit). `pose` is no longer used
        if what == "PIN_LOC": st["loc"] = None if st["loc"] is not None else rigP[j].copy(); on = st["loc"] is not None  # V54: was pose.P[j]
        elif what == "PIN_ROT": st["rot"] = None if st["rot"] is not None else rigD[j].copy(); on = st["rot"] is not None  # V54: was pose.W[j]
        if what in ("PIN_LOC", "PIN_ROT") and on: self.stamp(st, jn)  # R54 (finding 3): the pin remembers the controls of its limb as they are now
        elif what == "LOCK_STOP": st["stop"] = not st["stop"]; on = st["stop"]
        elif what == "LOCK_ROT": st["lrot"] = not st["lrot"]; on = st["lrot"]
        elif what == "LOCK_JOINT":                                                      # M51: stop + rotation together (DragSession.toggle_lock): both off if both are on, else both on
            on = not (st["stop"] and st["lrot"]); st["stop"] = on; st["lrot"] = on
        else: return "unknown action"
        if st["loc"] is None and st["rot"] is None and not st["stop"] and not st["lrot"]: self.pins.pop(jn, None)
        self.save_pins()  # V54
        return "%s: %s %s" % (short(jn), LABEL[what], "ON" if on else "off")

    def recapture_pins(self, pose=None):  # W5, V54 (from the evaluated rig; `pose` is ignored)
        R = self.R; S = R.S; R.rebind(); P, D = R.joint_world()
        for jn, st in self.pins.items():
            j = S.idx[jn]
            if st["loc"] is not None: st["loc"] = P[j].copy()  # V54: was pose.P[j]
            if st["rot"] is not None: st["rot"] = D[j].copy()  # V54: was pose.W[j]
            if st["loc"] is not None or st["rot"] is not None: self.stamp(st, jn)  # R54 (finding 3)
        self.save_pins()

    # ---- V54: pins travel with undo --------------------------------------------------------------------------------------------------------------------
    def save_pins(self):  # V54
        """write the pins and locks (and each pin's captured place) as JSON into an ID property of the armature object: Blender's undo system snapshots it with the pose"""
        if not self.ready or self.R is None: return
        try:
            ob = bpy.data.objects[self.R.map["armature"]]
            ob[PINS_KEY] = json.dumps({jn: dict(loc=None if st["loc"] is None else [float(x) for x in st["loc"]], rot=None if st["rot"] is None else np.asarray(st["rot"], float).tolist(),
                                                stop=bool(st["stop"]), lrot=bool(st["lrot"]), sig=None if st.get("sig") is None else [float(x) for x in st["sig"]]) for jn, st in self.pins.items()})  # R54 (finding 3): sig
        except Exception as e: print("puppet save_pins:", repr(e))

    def load_pins(self):  # V54
        """read the pins back from the armature object (after an undo / redo): the state the undo step was made in. No property: no pins"""
        try:
            ob = bpy.data.objects[self.R.map["armature"]]; txt = ob.get(PINS_KEY); d = json.loads(txt) if txt else {}
        except Exception as e: print("puppet load_pins:", repr(e)); return
        S = self.R.S; pins = {}
        for jn, v in d.items():
            if jn not in S.idx: continue
            pins[jn] = dict(loc=None if v["loc"] is None else np.array(v["loc"], float), rot=None if v["rot"] is None else np.array(v["rot"], float), stop=bool(v["stop"]), lrot=bool(v["lrot"]), sig=None if v.get("sig") is None else np.array(v["sig"], float))  # R54 (finding 3): sig
        self.pins = pins

    # ---- R54 (finding 3): pin versus joint --------------------------------------------------------------------------------------------------------------
    def limb_controls(self, jn):
        """the controls (and switch properties) of the animator's own limb of joint jn: the joint and the joints above it up to (not including) the nearest branching joint (hips / chest), through the map's FK controls, the IK target / pole / extra controls
        and the limb switch of every limb that holds one of those joints, and the body (translate) control for the trunk (the root and the chain of the translate anchor). Cached per joint"""
        if jn in self._lc: return self._lc[jn]
        R = self.R; S = R.S; m = R.map; j = S.idx[jn]; nch = np.bincount(np.array([p for p in S.parent if p >= 0], int), minlength=S.N)
        chain = [j]; p = S.parent[j]
        while p >= 0 and nch[p] == 1: chain.append(p); p = S.parent[p]
        names = [S.names[k] for k in chain]; ctl = []; sw = []
        for n in names:
            e = m["fk"].get(n)
            if e and e["control"] not in ctl: ctl.append(e["control"])
            for ln, lm in R.limbs.items():
                if n not in lm["joints"]: continue
                ik = lm.get("ik") or {}; cs = [(ik.get("target") or {}).get("control"), (ik.get("pole") or {}).get("control")] + [x.get("control") for x in (ik.get("extra") or {}).values()]
                for c in cs:
                    if c and c not in ctl: ctl.append(c)
                if lm.get("switch"): sw.append((lm["switch"]["bone"], lm["switch"]["prop"]))
                pe = (ik.get("pole") or {}).get("enable")
                if pe: sw.append((pe["bone"], pe["prop"]))
        tr = m.get("translate")
        if tr and (S.parent[j] < 0 or tr["anchor"] in names) and tr["control"] not in ctl: ctl.append(tr["control"])
        if tr and tr["control"] in R.bones:  # RV55 (review of v5.5, finding 2): a bone that carries the body control (Rigify's root, through a parent or an Armature / Child Of constraint) moves the whole character: every pin follows it, as it follows a move of the object (limb_sig)
            todo = [tr["control"]]; seen = set(todo)
            while todo:
                n_ = todo.pop(); up_ = [R.bones[n_].parent.name] if R.bones[n_].parent is not None else []
                for k_ in R.pb[n_].constraints:
                    if k_.mute or k_.type not in ("ARMATURE", "CHILD_OF"): continue
                    up_ += [t.subtarget for t in k_.targets if t.target == R.ob] if k_.type == "ARMATURE" else ([k_.subtarget] if getattr(k_, "target", None) == R.ob else [])
                for u_ in up_:
                    if u_ and u_ in R.bones and u_ not in seen:
                        seen.add(u_); todo.append(u_)
                        if u_ not in ctl: ctl.append(u_)
        out = ([c for c in ctl if c in R.pb], sorted(set(sw))); self._lc[jn] = out; return out

    def limb_sig(self, jn):
        R = self.R; ctl, sw = self.limb_controls(jn)
        return np.concatenate([R.channel_value(c) for c in ctl] + [np.array([float(R.pb[b][pr]) for b, pr in sw if b in R.pb]), np.array(R.ob.matrix_world, float).ravel()])  # RV55 (finding 2): the object's transform is part of every pin's limb (a whole-character move by the object or the root made every pin hold 300 mm away and the next drags pulled the character back)

    def stamp(self, st, jn):
        try: st["sig"] = self.limb_sig(jn)
        except Exception as e: st["sig"] = None; print("puppet stamp:", repr(e))

    def gaps(self, P=None, D=None):
        """{joint: (mm, deg)} for every pin with a held place: how far the rig's joint is from where the pin holds it (rig as evaluated now)"""
        R = self.R; S = R.S
        if P is None: R.rebind(); P, D = R.joint_world()
        out = {}
        for jn, st in self.pins.items():
            j = S.idx.get(jn)
            if j is None: continue
            mm = float(np.linalg.norm(np.asarray(st["loc"]) - P[j])) / R.K * 1e3 if st["loc"] is not None else 0.0
            dg = _rot_deg(st["rot"], D[j]) if st["rot"] is not None else 0.0
            if st["loc"] is not None or st["rot"] is not None: out[jn] = (mm, dg)
        return out

    def apply_default_pins(self):  # R54 (finding 8)
        """pin (location) every joint of the map's pins.default parts that has no pin yet, from the rig as it is now. Returns the sorted joint names that carry a pin"""
        R = self.R
        for pid in R.map["pins"]["default"]:
            for jn in R.map["pins"]["parts"][pid]:
                if jn in R.S.idx and (self.pins.get(jn) or {}).get("loc") is None: self.toggle(jn, "PIN_LOC")
        return sorted(self.pins)

    def away_mm(self, jn):
        """how far (mm) the joint is from the place its location pin holds, from the joint positions the overlay uses (0 when no location pin)"""
        st = self.pins.get(jn); S = self.R.S
        if not st or st["loc"] is None or jn not in S.idx: return 0.0
        return float(np.linalg.norm(self.R.to_world(st["loc"]) - np.asarray(self.joint_positions()[S.idx[jn]]))) * 1e3

    def check_pins(self, reason):
        """ONE pin-versus-joint check (at press, after undo / redo, when the tool is chosen again, after a frame change). A pin that is away from its joint FOLLOWS (is placed again where its joint is) only when the controls of its own limb changed since it
        was stored (the animator moved that limb on purpose); otherwise it HOLDS its stored place (a body move that dragged the foot along does not move the planted pin). After a frame change of an animated rig every away pin is placed again (a pin belongs to
        the frame it was planted on; holding it would drag the animated character back to another frame's place). Returns dict(followed, away); sets a message"""
        R = self.R; S = R.S; R.rebind(); R.vl.update(); P, D = R.joint_world(); frame = self.frame_flag; self.frame_flag = False; self.check_due = False  # vl.update(): after an undo / redo the pose may not be evaluated yet (measured: IK legs read 9 m off right after a redo)
        anim = bool(R.ob.animation_data and R.ob.animation_data.action)
        followed = []; away = []; changed_any = False
        for jn, st in self.pins.items():
            if st["loc"] is None and st["rot"] is None: continue
            j = S.idx.get(jn)
            if j is None: continue
            sig = self.limb_sig(jn); old = st.get("sig")
            changed = old is not None and (len(old) != len(sig) or (len(sig) > 0 and float(np.abs(np.asarray(old, float) - sig).max()) > SIG_TOL))
            mm = float(np.linalg.norm(np.asarray(st["loc"]) - P[j])) / R.K * 1e3 if st["loc"] is not None else 0.0
            dg = _rot_deg(st["rot"], D[j]) if st["rot"] is not None else 0.0
            is_away = mm > AWAY_MM or dg > AWAY_DEG
            if is_away and (changed or (frame and anim)):
                if st["loc"] is not None: st["loc"] = P[j].copy()
                if st["rot"] is not None: st["rot"] = D[j].copy()
                followed.append((short(jn), mm, not changed)); changed_any = True  # third item: placed again by the frame rule, not because its limb was posed
            elif is_away: away.append((short(jn), mm, dg))
            if changed or old is None or (is_away and frame and anim): st["sig"] = sig; changed_any = changed_any or old is None or changed
        if changed_any: self.save_pins()
        if followed or away:
            txt = []
            fr_ = [f for f in followed if f[2]]; lb_ = [f for f in followed if not f[2]]
            if fr_: txt.append("frame changed: %d pin%s planted again where the joint%s: %s" % (len(fr_), "s" if len(fr_) > 1 else "", "s are now" if len(fr_) > 1 else " is now", ", ".join("%s %.0f mm" % f[:2] for f in fr_)))
            if lb_: txt.append("pin%s moved with %s (you posed that limb): %s" % ("s" if len(lb_) > 1 else "", "their limbs" if len(lb_) > 1 else "its limb", ", ".join("%s %.0f mm" % f[:2] for f in lb_)))
            if away: txt.append("%d pin%s held %s from %s joint%s (drag pulls %s back, X drops %s): %s" % (len(away), "s" if len(away) > 1 else "", "away" , "their" if len(away) > 1 else "its", "s" if len(away) > 1 else "", "them" if len(away) > 1 else "it", "them" if len(away) > 1 else "it", ", ".join("%s %.0f mm" % (a[0], a[1]) if a[1] > AWAY_MM else "%s %.0f deg" % (a[0], a[2]) for a in away)))
            self.say("; ".join(txt))
        self.last_check = dict(reason=reason, followed=followed, away=away); return self.last_check

    def say(self, text): self.msg = text; self.msg_t = time.perf_counter()  # W5

    # ---- a drag ------------------------------------------------------------------------------------------------------------------------------------
    def begin_drag(self, jd):  # W5
        self.check_pins("press")  # R54 (finding 3): never start a drag with an unseen gap between a pin and its joint
        pose, items, controls, key, from_mem = self.get_pose()
        self.drag = Drag(self, jd, pose, items, controls, key, from_mem); self.solved = 0; self.events = 0; self.last_result = None; return self.drag

    def end_drag(self): self.drag = None; self.dirty = True  # W5

    def pick(self, region, rv3d, mx, my, radius, P=None, skip=None):  # W5, M51 (skip: a joint that is not offered, the dragged one)
        P = self.joint_positions() if P is None else P; best, bd = None, radius; m = Vector((mx, my))
        for j in range(self.R.S.N):
            if j == skip: continue
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(P[j]))
            if p2 is None: continue
            d = (p2 - m).length
            if d < bd: best, bd = j, d
        return best

    def reset_pose(self):  # W5
        self.restore_all(self.init_snap); self.mem = None; self.dirty = True
        self.recapture_pins()          # the pins that are on follow the character back to where it starts (V54: from the rig)


CORE = Core()  # W5


def ray_world(region, rv3d, mx, my, plane_co, plane_no):  # W5
    o = view3d_utils.region_2d_to_origin_3d(region, rv3d, (mx, my)); v = view3d_utils.region_2d_to_vector_3d(region, rv3d, (mx, my))
    hit = geometry.intersect_line_plane(o, o + v * 1000.0, plane_co, plane_no)
    return None if hit is None else np.array(hit)


def tool_active(context):  # W5
    try:
        t = context.workspace.tools.from_space_view3d_mode(context.mode, create=False)
        return t is not None and t.idname == "puppet.tool"
    except Exception: return True


def usable(context):  # W5
    C = CORE
    if not C.ready or context.area is None or context.area.type != 'VIEW_3D' or context.region_data is None: return False
    ob = context.object
    return ob is not None and ob.name == C.R.map["armature"] and ob.mode == 'POSE'


# ======================================================================================================================================================
class PUPPET_OT_hover(bpy.types.Operator):  # W5
    bl_idname = "puppet.hover"; bl_label = "Puppet hover"; bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context): return usable(context) and CORE.drag is None

    def invoke(self, context, event):
        C = CORE; j = C.pick(context.region, context.region_data, event.mouse_region_x, event.mouse_region_y, HOVER_PX)
        jn = C.R.S.names[j] if j is not None else None
        if jn != C.hover:
            C.hover = jn
            if jn: C.active = jn
            context.area.tag_redraw()
        if not C.status_set:
            context.workspace.status_text_set(TITLE + ":  " + HINT); C.status_set = True
        return {'PASS_THROUGH'}


class PUPPET_OT_drag(bpy.types.Operator):  # W5
    bl_idname = "puppet.drag"; bl_label = "Puppet drag"; bl_description = "Drag the nearest puppet joint in the view plane"; bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    @classmethod
    def poll(cls, context): return usable(context)

    def invoke(self, context, event):
        C = CORE; R = C.R; region, rv3d = context.region, context.region_data
        P = C.joint_positions(); mx, my = event.mouse_region_x, event.mouse_region_y
        j = C.pick(region, rv3d, mx, my, PICK_PX, P)
        if j is None: return {'CANCELLED'}                 # a press far from the character does nothing (and does not select)
        C.active = R.S.names[j]; C.hover = C.active
        self.d = C.begin_drag(j); d = self.d
        view_dir = rv3d.view_rotation @ Vector((0, 0, -1))
        pj = R.to_world(d.pose0.P[j]); self.pj = np.array(pj)            # M51: scene units through the kit
        self.plane_co = Vector(pj); self.plane_no = view_dir
        t0 = ray_world(region, rv3d, mx, my, self.plane_co, self.plane_no)
        self.offset = (pj - t0) if t0 is not None else np.zeros(3)
        self.latest = (mx, my); self.pending = False; self.last_end = 0.0; self.last_start = 0.0; self.timer = context.window_manager.event_timer_add(0.008, window=context.window); C.settling = False  # M52: the same timer (8 ms) also drives settle(): a tick settles once QUIET_S has passed since the last call, so settle() runs about every 30 ms while the mouse is still
        context.workspace.status_text_set(DRAG_HINT)  # M51
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw(); return {'RUNNING_MODAL'}

    def _process(self, context):
        C = CORE; d = self.d; region, rv3d = context.region, context.region_data
        hit = ray_world(region, rv3d, self.latest[0], self.latest[1], self.plane_co, self.plane_no); self.pending = False
        if hit is None: return
        tgt = hit + self.offset; self._last_solved = self.latest      # M51: scene units, no K here
        far = float(np.linalg.norm(tgt - self.pj)); lim = 2.5 * C.R.height_world        # M51: a ray that meets the drag plane at a grazing angle gives a target far away; the kit would follow it in many small steps (measured: 12 s for 18 m)
        if far > lim: tgt = self.pj + (tgt - self.pj) * (lim / far)
        d.target_draw = tgt; d.ev_idx = C.events  # M53: number of the newest mouse event (the one whose target this step solves)
        self.last_start = time.perf_counter()  # M52
        d.move(tgt); C.solved += 1; self.last_end = time.perf_counter(); d.last_mouse = self.last_start; C.settling = d.pending; context.area.tag_redraw()  # M52: one step() per coalesced mouse move; pending: the timer finishes the way to the target

    def _settle(self, context):  # M52
        """timer tick while the mouse is still: settle() once, redraw. A new mouse position never waits for this (it is the next step() target)"""
        C = CORE; d = self.d; self.last_start = time.perf_counter()
        d.settle(); self.last_end = time.perf_counter(); C.settling = d.pending; context.area.tag_redraw()

    def _polish(self, context):  # M53
        """timer tick: the mouse has been still for one tick and nothing is pending, but the pose is only the loose solution: polish() (tight solve) so that the pose at rest equals what release() writes"""
        C = CORE; d = self.d; self.last_start = time.perf_counter()
        d.polish(); self.last_end = time.perf_counter(); C.settling = d.pending; context.area.tag_redraw()

    def _end(self, context):
        C = CORE; C.settling = False  # M52
        try: context.window_manager.event_timer_remove(self.timer)
        except Exception: pass
        C.last_drag = self.d; C.end_drag(); C.status_set = False
        try: context.workspace.status_text_set(None)
        except Exception: pass
        if context.area: context.area.tag_redraw()

    def modal(self, context, event):
        C = CORE; d = self.d
        if event.type == 'MOUSEMOVE':
            C.events += 1; self.latest = (event.mouse_region_x, event.mouse_region_y); self.pending = True
            # coalescing: only the newest position is ever solved. A move that arrives right after a solve waits for the timer; moves that piled up meanwhile are dropped
            if time.perf_counter() - self.last_end > 0.004: self._process(context)
            return {'RUNNING_MODAL'}
        if event.type == 'TIMER':
            if self.pending: self._process(context)  # a new mouse position has priority: it becomes the next step() target
            elif time.perf_counter() - self.last_start >= QUIET_S:  # M52, M53: the mouse is still
                if d.pending: self._settle(context)  # M52: the pose is not yet at the target (or a pin is fading out): settle() once
                elif not d.is_tight and time.perf_counter() - d.last_mouse >= QUIET_S: self._polish(context)  # M53: the loose pose is not the final one: tight solve, never while the mouse moves
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self.latest = (event.mouse_region_x, event.mouse_region_y)
            if self.pending or self.latest != getattr(self, "_last_solved", None): self._process(context)
            d.finish(bool(context.scene.tool_settings.use_keyframe_insert_auto), context.scene.frame_current)
            self._end(context); return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            d.cancel(); self._end(context); return {'CANCELLED'}
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}: return {'PASS_THROUGH'}
        if event.value == 'PRESS' and event.type in KEY_TO_WHAT and not (event.ctrl or event.alt or event.shift or event.oskey):    # M51: switches while the button is held
            what = KEY_TO_WHAT[event.type]; jn = None
            if what != "CLEAR_ALL":
                P = d.joint_world(); mx, my = event.mouse_region_x, event.mouse_region_y
                j = C.pick(context.region, context.region_data, mx, my, KEY_PX, P, skip=d.jd)   # a joint other than the dragged one first
                if j is None: j = C.pick(context.region, context.region_data, mx, my, KEY_PX, P)
                if j is None: C.say("no joint near the cursor"); context.area.tag_redraw(); return {'RUNNING_MODAL'}
                jn = C.R.S.names[j]
            C.say(d.apply(jn, what)); C.active = jn or C.active; context.area.tag_redraw()
        return {'RUNNING_MODAL'}


class PUPPET_OT_toggle(bpy.types.Operator):  # W5
    bl_idname = "puppet.toggle"; bl_label = "Puppet pin / lock"; bl_description = "Toggle a pin or lock on a joint (nothing moves)"; bl_options = {'INTERNAL', 'UNDO'}  # V54: UNDO: placing or removing a pin is its own undo step
    what: bpy.props.EnumProperty(items=[(k, LABEL[k], "") for k in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT", "CLEAR_JOINT", "CLEAR_ALL")], default="PIN_LOC")  # M51 (LOCK_JOINT)
    at_cursor: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})
    joint: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def invoke(self, context, event):
        C = CORE
        if self.at_cursor:
            if not usable(context): return {'PASS_THROUGH'}
            j = C.pick(context.region, context.region_data, event.mouse_region_x, event.mouse_region_y, KEY_PX)
            if j is None:
                C.say("no joint near the cursor"); context.area.tag_redraw(); return {'CANCELLED'}
            self.joint = C.R.S.names[j]
        return self.execute(context)

    def execute(self, context):
        C = CORE; jn = self.joint or C.active
        txt = C.toggle(jn, self.what)
        if self.joint: C.active = self.joint
        C.say(txt)
        for w in context.window_manager.windows:
            for a in w.screen.areas: a.tag_redraw()
        return {'FINISHED'}


class PUPPET_OT_reset_pose(bpy.types.Operator):  # W5
    bl_idname = "puppet.reset_pose"; bl_label = "Reset pose to start"; bl_description = "Put every pose bone back to the pose the window started with (pins that are on follow the character back)"
    bl_options = {'REGISTER', 'UNDO'}          # M51: a real operator with its own undo step (a click on the button or the menu; the v5 edition pushed the step by hand)

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context):
        CORE.reset_pose(); CORE.say("pose reset to start")  # M51: no manual undo push
        for w in context.window_manager.windows:
            for a in w.screen.areas: a.tag_redraw()
        return {'FINISHED'}


# ======================================================================================================================================================
def _push_later(msg):  # V54
    """the sidebar checkboxes are RNA properties of the window manager, which Blender does not undo: push the undo step by hand just after the click (the pin set is already in the ID property)"""
    def f():
        try:
            with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]): bpy.ops.ed.undo_push(message=msg)
        except Exception as e: print("puppet undo_push:", repr(e))
        return None
    bpy.app.timers.register(f, first_interval=0.05)


def _setj(v):  # M51: sidebar checkbox LOCK joint: both on or both off
    st = CORE.state_of(CORE.active)
    if CORE.active is None or CORE.drag is not None: return
    cur = bool(st and st["stop"] and st["lrot"])
    if bool(v) != cur:
        if v and st: st["stop"] = False; st["lrot"] = False                       # so that the toggle switches both on
        CORE.say(CORE.toggle(CORE.active, "LOCK_JOINT")); _push_later("Puppet lock joint")  # V54


class PuppetW5Props(bpy.types.PropertyGroup):  # W5
    def _get(key):  # W5
        def g(self):
            st = CORE.state_of(CORE.active)
            return bool(st and ((st["loc"] is not None) if key == "loc" else (st["rot"] is not None) if key == "rot" else st[key]))
        return g

    def _set(what):  # W5
        def s(self, v):
            if CORE.active is None or CORE.drag is not None: return
            key = dict(PIN_LOC="loc", PIN_ROT="rot", LOCK_STOP="stop", LOCK_ROT="lrot")[what]; st = CORE.state_of(CORE.active)
            cur = bool(st and ((st["loc"] is not None) if key == "loc" else (st["rot"] is not None) if key == "rot" else st[key]))
            if bool(v) != cur: CORE.say(CORE.toggle(CORE.active, what)); _push_later("Puppet " + LABEL[what])  # V54: a sidebar checkbox is not an operator: its undo step is pushed a moment later
        return s

    def _upd_solver(self, context):  # W5
        if CORE.ready: CORE.set_solver(self.solver)

    solver: bpy.props.EnumProperty(name="Solver", items=[("PUPPET", "Puppet", "Limbs first, the trunk only for what the limb cannot reach, free parts held softly"),
                                                        ("OLD", "Old", "The first solver: the whole body helps at once")], default="PUPPET", update=_upd_solver)
    def _get_budget(self): return float(CORE.budget_ms)  # M52

    def _set_budget(self, v): CORE.budget_ms = float(min(max(v, 5.0), 100.0))  # M52: read at the start of the next drag (DragSession.budget_ms is a plain attribute)

    def _get_carry(self): return [c[0] for c in CARRY_CHOICES].index(CORE.carry_mode)  # M53

    def _set_carry(self, v):  # M53: carry_mode is a plain attribute of the staged solver (kit v5.3); takes effect at the next drag, like the budget
        if CORE.drag is not None: return
        CORE.set_carry_mode(CARRY_CHOICES[int(v)][0])

    def _get_cap(self): return float(CORE.release_cap_ms)  # M53

    def _set_cap(self, v): CORE.release_cap_ms = float(min(max(v, 50.0), 2000.0))  # M53: read when the button is released (release(max_ms=))

    budget_ms: bpy.props.FloatProperty(name="Step budget (ms)", description="Solve time of one mouse move, in ms. Kit default 25 ms (35 ms for a rig with constraint driven controls). Less: the pose follows in more small frames; more: bigger jumps per frame",
                                       min=5.0, max=100.0, step=100, precision=0, get=_get_budget, set=_set_budget)  # M52
    carry_mode: bpy.props.EnumProperty(name="Free arm when hips move", items=[(k, lab, tip, i) for i, (k, lab, tip) in enumerate(CARRY_CHOICES)], get=_get_carry, set=_set_carry)  # M53: replaces the M52 checkbox "Arms ride with the chest"
    release_cap_ms: bpy.props.FloatProperty(name="Release cap (ms)", description="Longest time the final tight solve may take when the button is released, in ms (kit default 250 ms). When it is used up the best pose so far is written and the overlay says so",
                                            min=50.0, max=2000.0, step=1000, precision=0, get=_get_cap, set=_set_cap)  # M53
    show_overlay: bpy.props.BoolProperty(name="Show overlay", default=True)
    show_skeleton: bpy.props.BoolProperty(name="Show puppet skeleton", default=True)
    hide_bones: bpy.props.BoolProperty(name="Hide rig bones while the tool is active", description="While the Puppet Pose tool is the active tool, hide the rig's own bones (and the other armatures) in the 3D view so only the puppet skeleton shows. Another tool gives them back, so the normal controls can be selected and posed. Only acts when Show puppet skeleton is on", default=True)  # V54
    pin_loc: bpy.props.BoolProperty(name="PIN location (hold this point in the world)", get=_get("loc"), set=_set("PIN_LOC"))
    pin_rot: bpy.props.BoolProperty(name="PIN rotation (hold this orientation)", get=_get("rot"), set=_set("PIN_ROT"))
    lock_stop: bpy.props.BoolProperty(name="LOCK stop (influence does not pass)", get=_get("stop"), set=_set("LOCK_STOP"))
    lock_rot: bpy.props.BoolProperty(name="LOCK rotation (joint stays rigid)", get=_get("lrot"), set=_set("LOCK_ROT"))
    lock_joint: bpy.props.BoolProperty(name="LOCK joint (stop and rotation together)", get=lambda self: bool((lambda st: st and st["stop"] and st["lrot"])(CORE.state_of(CORE.active))),
                                       set=lambda self, v: _setj(v))  # M51
    del _get, _set, _upd_solver, _get_budget, _set_budget, _get_carry, _set_carry, _get_cap, _set_cap  # M52, M53


class VIEW3D_PT_puppet_w5(bpy.types.Panel):  # W5
    bl_label = "Puppet Pose"; bl_idname = "VIEW3D_PT_puppet_w5"; bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = "Puppet"

    @classmethod
    def poll(cls, context): return CORE.ready

    def draw(self, context):
        C = CORE; L = self.layout; P = context.window_manager.puppet_w5
        L.label(text="Research prototype")  # M51: panel title stays plain text (no icon)
        if not tool_active(context): L.label(text="Pick Puppet Pose in the toolbar")  # R54 (finding 9): shorter, it was cut in the sidebar
        if C.label or C.notes:  # R54 (finding 8): the launch file's label and ALL of its notes, wrapped to the sidebar width (the overlay shows only the first lines)
            nb = L.box(); nb.label(text="Notes" + (": " + C.label if C.label else ""))
            for nl in _wrap(C.notes, 38): nb.label(text=nl)
        b = L.box(); b.label(text="Joint: " + (short(C.active) if C.active else "none (hover a joint)"))
        col = b.column(align=True); col.enabled = C.active is not None and C.drag is None
        col.prop(P, "pin_loc", text="PIN location"); col.prop(P, "pin_rot", text="PIN rotation"); col.prop(P, "lock_stop", text="LOCK stop"); col.prop(P, "lock_rot", text="LOCK rotation"); col.prop(P, "lock_joint", text="LOCK joint")  # M51
        o = col.operator("puppet.toggle", text="Clear this joint"); o.what = "CLEAR_JOINT"; o.joint = C.active or ""
        L.separator(); L.label(text="Solver"); L.row().prop(P, "solver", expand=True)
        col = L.column(align=True); col.enabled = C.drag is None  # M52: tuning rows (the kit exposes budget_ms, carry_mode and the release cap as plain settings)
        col.use_property_split = False  # M52: no split, labels next to the controls
        c2 = col.column(align=True); c2.enabled = C.solver_name == "PUPPET"; c2.separator(); c2.label(text="Free arm when hips move"); c2.row(align=True).prop(P, "carry_mode", expand=True)  # M53: ONE row of three choices (rigid / hang / room), no icons
        col.prop(P, "budget_ms", text="Step budget (ms)")  # M52
        col.prop(P, "release_cap_ms", text="Release cap (ms)")  # M53
        L.prop(context.scene.tool_settings, "use_keyframe_insert_auto", text="Auto key")
        L.prop(P, "show_overlay"); L.prop(P, "show_skeleton"); L.prop(P, "hide_bones", text="Hide rig bones")  # V54 (hide_bones); R54 (finding 9): shorter label (the tooltip says the rest), it was cut in the sidebar
        L.separator(); L.label(text="Pins and locks (%d)" % len(C.pins))
        o = L.operator("puppet.toggle", text="Clear all"); o.what = "CLEAR_ALL"; o.joint = ""  # V54: the two buttons sit above the pin list (below it they slid off the panel with four or more pins)
        L.operator("puppet.reset_pose")
        for jn, st in list(C.pins.items()):
            tags = [t for t, on in (("PIN loc", st["loc"] is not None), ("PIN rot", st["rot"] is not None), ("LOCK stop", st["stop"]), ("LOCK rot", st["lrot"])) if on]
            if st["stop"] and st["lrot"]: tags = [t for t in tags if not t.startswith("LOCK")] + ["LOCK joint"]  # M51
            c = L.column(align=True); r = c.row(align=True); r.label(text=short(jn)); o = r.operator("puppet.toggle", text="Remove", icon='X'); o.what = "CLEAR_JOINT"; o.joint = jn
            am = C.away_mm(jn)  # R54 (finding 3)
            c.label(text="   " + ", ".join(tags) + (", AWAY %.0f mm" % am if am > AWAY_MM else ""))
        if C.last_step_ms is not None: L.label(text="last step %.0f ms%s" % (C.last_step_ms, ", settling" if C.settling else ""))  # M51, M52


# ======================================================================================================================================================
_sh = {}


def _shader(name):  # W5
    if name not in _sh: _sh[name] = gpu.shader.from_builtin(name)
    return _sh[name]


def _fill(tris, col):  # W5
    sh = _shader('UNIFORM_COLOR'); b = batch_for_shader(sh, 'TRIS', {"pos": tris}); sh.bind(); sh.uniform_float("color", col); b.draw(sh)


def _lines(segs, col, width):  # W5
    sh = _shader('POLYLINE_UNIFORM_COLOR'); b = batch_for_shader(sh, 'LINES', {"pos": segs}); sh.bind()
    sh.uniform_float("viewportSize", gpu.state.viewport_get()[2:]); sh.uniform_float("lineWidth", width); sh.uniform_float("color", col); b.draw(sh)


def disc(x, y, r, col, n=20):  # W5
    pts = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    _fill([v for i in range(n) for v in ((x, y), pts[i], pts[(i + 1) % n])], col)


def ring(x, y, r, w, col, n=28):  # W5
    pts = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    _lines([v for i in range(n) for v in (pts[i], pts[(i + 1) % n])], col, w)


def square(x, y, h, col):  # W5
    _fill([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y - h), (x + h, y + h), (x - h, y + h)], col)


def square_outline(x, y, h, w, col):  # W5
    c = [(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)]; _lines([v for i in range(4) for v in (c[i], c[(i + 1) % 4])], col, w)


def cross(x, y, h, w, col): _lines([(x - h, y - h), (x + h, y + h), (x - h, y + h), (x + h, y - h)], col, w)  # W5


def marks(x, y, st, s, pin_xy=None):  # W5; R54 (finding 3): pin_xy: where the PIN markers (dot, ring) are drawn: the place the pin holds (the lock markers stay on the joint)
    """the four state markers of the pictures (v5\\pictures): PIN location = filled red dot, PIN rotation = red ring, LOCK stop = filled blue square, LOCK rotation = blue square outline.
    A joint can carry several: they are drawn on top of each other from the outside in, so every one stays visible."""
    px, py = pin_xy if pin_xy is not None else (x, y)
    if st["rot"] is not None: ring(px, py, 13 * s, 3.0 * s, (1, 1, 1, 0.9)); ring(px, py, 13 * s, 2.0 * s, RED)
    if st["lrot"]: square_outline(x, y, 9 * s, 3.4 * s, (1, 1, 1, 0.9)); square_outline(x, y, 9 * s, 2.2 * s, BLUE)
    if st["stop"]: square(x, y, 6 * s, (1, 1, 1, 0.9)); square(x, y, 5 * s, BLUE)
    if st["loc"] is not None: disc(px, py, 4.6 * s, (1, 1, 1, 0.9)); disc(px, py, 3.6 * s, RED)


def _text(x, y, t, size, col=(1, 1, 1, 1)):  # W5
    blf.size(0, size); blf.color(0, *col); blf.position(0, x, y, 0); blf.draw(0, t)


def _panel(x, y, w, h, a=0.6): square_pad(x, y, w, h, (0.05, 0.05, 0.06, a))  # W5


def square_pad(x, y, w, h, col): _fill([(x, y), (x + w, y), (x + w, y + h), (x, y), (x + w, y + h), (x, y + h)], col)  # W5


def _wrap(text, n):  # V54
    out = []
    for para in str(text or "").splitlines():
        line = ""
        for w in para.split():
            if line and len(line) + 1 + len(w) > n: out.append(line); line = w
            else: line = (line + " " + w).strip()
        if line: out.append(line)
    return out  # R54 (finding 8): no longer cut at 6 lines (the overlay shows the first lines, the sidebar all of them)


def _draw_overlay():  # W5
    C = CORE; context = bpy.context
    try:
        if not usable(context) or not tool_active(context): return
        wmp = context.window_manager.puppet_w5
        if not wmp.show_overlay: return
        region, rv3d = context.region, context.region_data
        if region is None or rv3d is None: return
        s = max(0.8, context.preferences.system.ui_scale); m = s * 1.35; R = C.R; S = R.S; P = C.joint_positions(); d = C.drag
        scr = []
        for j in range(S.N):
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(P[j])); scr.append(None if p2 is None else (p2.x, p2.y))
        gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('NONE')
        if wmp.show_skeleton:
            segs = [v for j in range(S.N) if S.parent[j] >= 0 and scr[j] and scr[S.parent[j]] for v in (scr[S.parent[j]], scr[j])]
            if segs: _lines(segs, (0.1, 0.1, 0.12, 0.55), 2.0 * s)
        hj = S.idx.get(C.hover) if C.hover else None
        for j in range(S.N):
            if scr[j] is None: continue
            x, y = scr[j]
            if hj == j: disc(x, y, 12 * m, (YELLOW[0], YELLOW[1], YELLOW[2], 0.5)); ring(x, y, 12 * m, 2.0 * s, (0.1, 0.1, 0.1, 0.9))
            disc(x, y, (5.5 if hj == j else 3.4) * m, (0.05, 0.05, 0.05, 0.9)); disc(x, y, (4.0 if hj == j else 2.3) * m, YELLOW if hj == j else (0.95, 0.95, 0.95, 1))
            st = C.pins.get(S.names[j])
            if st:
                pxy = None
                if st["loc"] is not None and (d is None or j != d.jd):  # R54 (finding 3): the PIN marker sits where the pin HOLDS (not on the joint); a pin away from its joint gets a thin line to the joint
                    q = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(R.to_world(st["loc"])))
                    if q is not None:
                        pxy = (q.x, q.y)
                        if math.hypot(q.x - x, q.y - y) > 3 * s and float(np.linalg.norm(R.to_world(st["loc"]) - np.asarray(P[j]))) * 1e3 > AWAY_MM: _lines([(q.x, q.y), (x, y)], (0.93, 0.18, 0.12, 0.85), 1.6 * s)
                marks(x, y, st, m, pxy)
        if d is not None:
            tgt = getattr(d, "target_draw", None)  # scene units
            j0 = d.jd
            if scr[j0] and tgt is not None:
                t2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(tgt - R.to_world(d.offP[j0])))  # R54 (finding 2): rig frame
                p0 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(R.to_world(d.pose0.P[j0] - d.offP[j0])))  # R54 (finding 2): rig frame. M51
                if t2 is not None and p0 is not None:
                    _lines([(p0.x, p0.y), (t2.x, t2.y)], (0, 0, 0, 0.8), 5.0 * s); _lines([(p0.x, p0.y), (t2.x, t2.y)], ORANGE, 3.0 * s); cross(t2.x, t2.y, 9 * s, 5.0 * s, (0, 0, 0, 1)); cross(t2.x, t2.y, 9 * s, 2.6 * s, ORANGE)
                    disc(p0.x, p0.y, 5 * s, (0, 0, 0, 1)); disc(p0.x, p0.y, 3.6 * s, ORANGE)
        if hj is not None and scr[hj]:                                                    # label of the hovered joint
            x, y = scr[hj]; st = C.pins.get(S.names[hj]); tags = [] if not st else [t for t, on in (("PIN loc", st["loc"] is not None), ("PIN rot", st["rot"] is not None), ("LOCK stop", st["stop"]), ("LOCK rot", st["lrot"])) if on]
            if st and st["stop"] and st["lrot"]: tags = [t for t in tags if not t.startswith("LOCK")] + ["LOCK joint"]  # M51
            am = C.away_mm(S.names[hj]); t = short(S.names[hj]) + ("  [" + ", ".join(tags) + (", away %.0f mm" % am if am > AWAY_MM else "") + "]" if tags else "")  # R54 (finding 3)
            blf.size(0, 13 * s); w, h = blf.dimensions(0, t)  # RV55 (review of v5.5, finding 1): this statement had slipped into the comment of the line above; w was unbound, so the draw stopped with an error at the hover label (no key hints, messages, legend, notes or title whenever a joint is hovered, i.e. during every drag)
            _panel(x + 14 * s, y + 8 * s, w + 10 * s, h + 8 * s, 0.7); _text(x + 19 * s, y + 12 * s, t, 13 * s)
        # text: bottom left, stacked upward, in the rectangle between the toolbar and the sidebar (Blender's own viewport text sits at the top left)
        left = 8 * s; right = region.width - 8 * s; bottom = 8 * s
        for r_ in context.area.regions:
            if r_.type == 'TOOLS' and r_.width > 1: left = r_.width + 8 * s
            if r_.type == 'UI' and r_.width > 1: right = region.width - r_.width - 8 * s
            if r_.alignment == 'BOTTOM' and r_.height > 1 and r_.type in ('ASSET_SHELF', 'ASSET_SHELF_HEADER'): bottom = max(bottom, r_.height + 8 * s)
        blf.size(0, 12 * s); hw, hh = blf.dimensions(0, HINT); _panel(left - 4 * s, bottom - 2 * s, min(hw + 8 * s, right - left), hh + 8 * s, 0.6); _text(left, bottom + 2 * s, HINT, 12 * s)
        y = bottom + hh + 14 * s
        items = [("PIN location [%s]" % KEYS["PIN_LOC"], dict(loc=1, rot=None, stop=False, lrot=False)), ("PIN rotation [%s]" % KEYS["PIN_ROT"], dict(loc=None, rot=1, stop=False, lrot=False)),
                 ("LOCK stop [%s]" % KEYS["LOCK_STOP"], dict(loc=None, rot=None, stop=True, lrot=False)), ("LOCK rotation [%s]" % KEYS["LOCK_ROT"], dict(loc=None, rot=None, stop=False, lrot=True)),
                 ("LOCK joint [%s]" % KEYS["LOCK_JOINT"], dict(loc=None, rot=None, stop=True, lrot=True))]  # M51
        blf.size(0, 12 * s); x = left; yy = y + 16 * s
        wtot = sum(blf.dimensions(0, t)[0] + 50 * s for t, _ in items); _panel(left - 4 * s, yy - 16 * s, min(wtot + 8 * s, right - left), 32 * s, 0.6)
        for t, st in items:
            marks(x + 16 * s, yy, st, s * 0.8); _text(x + 34 * s, yy - 5 * s, t, 12 * s); x += blf.dimensions(0, t)[0] + 50 * s
        y = yy + 22 * s
        lines = []
        dd = d if d is not None else C.last_drag                                                   # M51: during a drag, and the numbers of the last drag after it
        stp = "last step %s" % ("-" if C.last_step_ms is None else "%.1f ms (%s write round%s, %s sub-step%s)" % (C.last_step_ms, C.last_rounds, "" if C.last_rounds == 1 else "s", dd.last_substeps if dd is not None else "-", "" if (dd is not None and dd.last_substeps == 1) else "s"))  # M52
        stp2 = ""
        if dd is not None and dd.times: stp2 = "%s: median %.1f / worst %.1f ms   rounds median %.0f / max %d   %d solved of %d mouse moves   settle calls %d   polish calls %d" % ("drag" if d is not None else "last drag", float(np.median(dd.times)), max(dd.times), float(np.median(dd.rounds)), max(dd.rounds), C.solved, C.events, len(dd.settle_times), len(dd.polish_times))  # M51, M52, M53
        lines.append(("solver: %s    auto key: %s    pins/locks: %d    %s" % (C.solver_name.lower(), "on" if context.scene.tool_settings.use_keyframe_insert_auto else "off", len(C.pins), stp), 12 * s, (1, 1, 1, 1)))
        if stp2: lines.insert(0, (stp2, 12 * s, (1, 1, 1, 1)))
        if d is not None and C.settling: lines.insert(0, ("settling: the pose is on its way to the mouse (%d sub-steps so far, budget %.0f ms%s)" % (d.sess.n_substeps, d.sess.budget_ms, ", a pin fades out" if d.sess.fading else ""), 13 * s, (1.0, 0.85, 0.2, 1)))  # M52, M53
        lr = C.last_result if d is None else None
        if lr and lr.get("unfollowed"): lines.insert(0, ("the rig could not follow the solver: " + ", ".join("%s %.0f mm" % (short(u["joint"]), u["mm"]) for u in lr["unfollowed"][:6]) + (" ..." if len(lr["unfollowed"]) > 6 else ""), 13 * s, (1.0, 0.25, 0.2, 1)))  # M52: red line after the release
        lrel = C.last_release if d is None else None
        if lrel and lrel.get("stopped_early") and time.perf_counter() - C.release_t < 6.0: lines.insert(0, ("release stopped early (%.0f ms cap): the pose is the best so far" % lrel["cap_ms"], 13 * s, (1.0, 0.25, 0.2, 1)))  # M53: same place and style as the red line for unfollowed
        if C.msg and time.perf_counter() - C.msg_t < 4.0: lines.insert(0, (C.msg, 13 * s, (0.6, 1, 0.6, 1)))
        lines.append((TITLE + (" - " + C.label if C.label else ""), 15 * s, (1, 0.85, 0.3, 1)))  # V54 (label)
        nls = _wrap(C.notes, 110)  # V54: the notes of a launch.json, above the title; R54 (finding 8): first 6 lines here, all of them in the sidebar (tab Puppet, box Notes)
        if len(nls) > 6: nls = nls[:6] + ["... %d more lines of notes: sidebar tab Puppet, box Notes" % (len(nls) - 6)]
        for nl in reversed(nls): lines.append((nl, 12 * s, (0.85, 0.85, 0.85, 1)))
        for t, sz, col in lines:
            blf.size(0, sz); w, h = blf.dimensions(0, t); _panel(left - 4 * s, y - 3 * s, min(w + 8 * s, right - left), h + 8 * s, 0.6); _text(left, y + 1 * s, t, sz, col); y += h + 12 * s
    except Exception as e:
        if not getattr(C, "_draw_err", None): C._draw_err = repr(e); print("puppet overlay error:", repr(e))
    finally:
        gpu.state.blend_set('NONE'); gpu.state.depth_test_set('LESS_EQUAL')


# ======================================================================================================================================================
class PuppetTool(bpy.types.WorkSpaceTool):  # W5
    """Workspace tool whose keymap owns the left press and the pin and lock keys while it is active"""
    bl_space_type = 'VIEW_3D'; bl_context_mode = 'POSE'; bl_idname = "puppet.tool"; bl_label = "Puppet Pose"
    bl_description = "Drag a joint of the puppet skeleton (full body IK); P O L J U place pins and locks over a joint"
    bl_icon = "ops.pose.push"; bl_widget = None
    bl_keymap = (
        ("puppet.drag", {"type": 'LEFTMOUSE', "value": 'PRESS'}, None),
        ("puppet.hover", {"type": 'MOUSEMOVE', "value": 'ANY'}, None),
        ("puppet.toggle", {"type": KEYS["PIN_LOC"], "value": 'PRESS'}, {"properties": [("what", 'PIN_LOC'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["PIN_ROT"], "value": 'PRESS'}, {"properties": [("what", 'PIN_ROT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_STOP"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_STOP'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_ROT"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_ROT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_JOINT"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_JOINT'), ("at_cursor", True)]}),  # M51
        ("puppet.toggle", {"type": KEYS["CLEAR_JOINT"], "value": 'PRESS'}, {"properties": [("what", 'CLEAR_JOINT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["CLEAR_ALL"], "value": 'PRESS'}, {"properties": [("what", 'CLEAR_ALL'), ("at_cursor", False)]}),
    )


_classes = (PuppetW5Props, PUPPET_OT_hover, PUPPET_OT_drag, PUPPET_OT_toggle, PUPPET_OT_reset_pose, VIEW3D_PT_puppet_w5)
_handle = []
_HANDLERS = []  # R54 (finding 4): (function, handler list) pairs, filled below the function definitions


@persistent
def _after_undo(*a):  # W5
    """after Ctrl+Z / Ctrl+Shift+Z the Blender data are new objects: bind again, forget the remembered pose (the kit then reads the rig), redraw.
    R54 (finding 4): @persistent, so File > Open / Revert no longer removes it. R54 (finding 5): object hide flags are part of undo: a meta-rig the tool had hidden is given back when the tool is not active. R54 (finding 3): the pin check runs here"""
    C = CORE
    if not C.ready: return
    try: C.R.rebind()
    except Exception: pass
    C.mem = None; C.dirty = True; C.R.base = None
    C.load_pins()  # V54: the pins and locks of the state the undo / redo went to
    C.msg = ""  # R54 (finding 9): the line of the undone drag is gone; the pin check below may say something new
    try:
        if not puppet_tool_now(): _give_back_objects()  # R54 (finding 5)
        C.check_due = True  # R54 (finding 3): the pin check runs a moment later (timer tick or the next press): inside this handler the pose is not evaluated yet (measured: IK legs read 9 m off right after a redo)
    except Exception as e: print("puppet after_undo:", repr(e))
    C.last_result = None; C.last_release = None; C.last_step_ms = None; C.last_drag = None  # R54 (finding 9): the overlay no longer shows the numbers of the drag that was undone
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas: a.tag_redraw()


@persistent
def _frame_change(*a):  # R54 (finding 3)
    if CORE.ready: CORE.frame_flag = True


@persistent
def _save_pre(*a):  # R54 (finding 5): the file is written with the rig bones and the meta-rig shown (never saved hidden); the timer hides them again after the save
    C = CORE
    if not C.ready: return
    try: _give_back(overlay=True)
    except Exception as e: print("puppet save_pre:", repr(e))


@persistent
def _load_post(*a):  # R54 (finding 4)
    """a file was loaded (File > Open, Revert, Recover): bind to the new data. Same file (Revert): the tool goes on, the pins come from the file. Another file, or one without the map's armature: the tool switches itself off (nothing is hidden or unhidden by name)"""
    C = CORE
    if not C.ready: return
    try:
        C.bones_hidden = False; C.bones_saved = {}; C.objs_hidden = []; C.tool_was_active = False; C.leave_P = None; C.mem = None; C.drag = None; C.dirty = True; C.frame_flag = False; C.check_due = False
        ob = bpy.data.objects.get(C.R.map["armature"])
        if ob is None or ob.type != 'ARMATURE' or bpy.data.filepath != C.filepath:
            C.ready = False; C.msg = ""; print("puppet: another file was opened: the tool is off in this file (start it again with the launcher)"); return
        for o in bpy.data.objects:                                       # an object the tool hid, saved hidden by an older build or a crash: give it back
            if o.get(HID_KEY):
                try: o.hide_set(False)
                except Exception: pass
                del o[HID_KEY]
        C.R.rebind(); C.load_pins(); C.check_due = True  # the check runs at the next timer tick or press (data just loaded, not evaluated yet)
    except Exception as e: print("puppet load_post:", repr(e))


@persistent
def _depsgraph(*a): CORE.dirty = True  # W5  R54: @persistent


def _spaces():  # V54
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                for sp in a.spaces:
                    if sp.type == 'VIEW_3D': yield sp


def puppet_tool_now():  # V54
    """True when the armature of the map is in Pose Mode and the Puppet Pose tool is the active tool of the 3D view (read from the workspace, not from a context of one area)"""
    C = CORE
    try:
        ob = bpy.context.object
        if not (C.ready and ob is not None and ob.name == C.R.map["armature"] and ob.mode == 'POSE'): return False
        t = bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False)
        return t is not None and t.idname == "puppet.tool"
    except Exception: return False


def _give_back_objects():  # R54 (finding 5)
    """show every object the tool hid (found by the ID property on the object itself, in THIS file only; never by name)"""
    for ob in bpy.data.objects:
        if ob.get(HID_KEY):
            try: ob.hide_set(False)
            except Exception: pass
            try: del ob[HID_KEY]; ob.update_tag()
            except Exception: pass


def _give_back(overlay=True):  # R54 (finding 5)
    """give back what the tool hid: the bones overlay of every 3D view (overlay=True) and the other armatures"""
    C = CORE
    if overlay:
        for sp in _spaces():
            if sp.as_pointer() in C.bones_saved: sp.overlay.show_bones = C.bones_saved[sp.as_pointer()]
    _give_back_objects()
    C.bones_saved = {} if overlay else C.bones_saved; C.objs_hidden = []; C.bones_hidden = False
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas: a.tag_redraw()


def tool_sync():  # V54
    """called by the timer every BONES_TICK_S: while the Puppet Pose tool is active (and "Hide rig bones" and "Show puppet skeleton" are on) the 3D views' bone overlay is off and the other armatures are hidden;
    when another tool is chosen, or the armature leaves Pose Mode, what was remembered is given back. Pins and locks are untouched. Returns True when the rig bones are hidden now.
    R54: back in the tool: ONE pin-versus-joint check (Core.check_pins), no extra undo step. Hidden objects carry an ID property (HID_KEY): after undo, save and file load they are found by it, not by name"""
    C = CORE
    if not C.ready: return False
    try: P = bpy.context.window_manager.puppet_w5
    except Exception: return C.bones_hidden
    now = puppet_tool_now()
    if now and not C.tool_was_active and C.drag is None:   # back in the tool: the pose is re-read from the rig by the next drag (get_pose); pins and locks stay; R54 (finding 3): one pin-versus-joint check (a pin follows its limb when the animator posed that limb, otherwise it holds and is drawn where it holds)
        try: C.check_pins("tool")
        except Exception as e: print("puppet re-entry:", repr(e))
        C.mem = None; C.dirty = True
    elif now and (C.frame_flag or C.check_due) and C.drag is None:          # R54 (finding 3): frame changed, or an undo / redo happened
        try: C.check_pins("frame" if C.frame_flag else "undo")
        except Exception as e: print("puppet frame check:", repr(e))
        C.mem = None; C.dirty = True
    C.tool_was_active = now
    want = now and P.hide_bones and P.show_skeleton and C.drag is None
    if want and not C.bones_hidden:
        C.bones_saved = {}; C.objs_hidden = []
        for sp in _spaces():
            C.bones_saved[sp.as_pointer()] = bool(sp.overlay.show_bones); sp.overlay.show_bones = False
        for ob in bpy.context.view_layer.objects:
            if ob.type == 'ARMATURE' and ob.name != C.R.map["armature"] and not ob.hide_get():
                ob.hide_set(True); ob[HID_KEY] = True; ob.update_tag(); C.objs_hidden.append(ob.name)  # update_tag: a custom property set from Python does not mark the object as changed for the undo system, so the flag would be missing from the undo step
        C.bones_hidden = True
    elif want and C.bones_hidden:                           # R54 (finding 5): an undo may have shown them again: hide what the tool hid
        for n in C.objs_hidden:
            ob = bpy.data.objects.get(n)
            if ob is not None and not ob.hide_get():
                try: ob.hide_set(True); ob[HID_KEY] = True; ob.update_tag()
                except Exception: pass
    elif not want and (C.bones_hidden or any(o.get(HID_KEY) for o in bpy.data.objects)) and C.drag is None:
        _give_back(overlay=True)
    return C.bones_hidden


def _watch():  # W5
    """clears the status bar text when the tool is no longer the active one. V54: also gives the rig bones back / hides them (tool_sync) and runs 5 times a second"""
    C = CORE
    try:
        if C.status_set and C.drag is None and not tool_active(bpy.context):
            bpy.context.workspace.status_text_set(None); C.status_set = False
    except Exception: pass
    try: tool_sync()  # V54
    except Exception as e:
        if not getattr(C, "_sync_err", None): C._sync_err = repr(e); print("puppet tool_sync error:", repr(e))
    return BONES_TICK_S


_HANDLERS[:] = [(_after_undo, bpy.app.handlers.undo_post), (_after_undo, bpy.app.handlers.redo_post), (_depsgraph, bpy.app.handlers.depsgraph_update_post), (_frame_change, bpy.app.handlers.frame_change_post),
                (_save_pre, bpy.app.handlers.save_pre), (_load_post, bpy.app.handlers.load_post)]  # R54 (findings 3, 4, 5)
_registered = [False]


def register(map_path, tmp_dir, mode="keep", solver="PUPPET", use_tool=True):  # W5
    if _registered[0]: unregister()  # R54 (finding 4): a second register() starts clean instead of failing with "already registered" (the first call's handlers, classes, tool and timer are removed first)
    CORE.setup(map_path, tmp_dir, mode, solver)
    for c in _classes:
        try: bpy.utils.register_class(c)
        except ValueError: bpy.utils.unregister_class(c); bpy.utils.register_class(c)
    bpy.types.WindowManager.puppet_w5 = bpy.props.PointerProperty(type=PuppetW5Props)
    _handle.append(bpy.types.SpaceView3D.draw_handler_add(_draw_overlay, (), 'WINDOW', 'POST_PIXEL'))
    for f, lst in _HANDLERS:
        if f not in lst: lst.append(f)
    if bpy.app.timers.is_registered(_watch): bpy.app.timers.unregister(_watch)
    bpy.app.timers.register(_watch, first_interval=0.5, persistent=True)  # V54: was 1.0
    info = dict(tool=False)
    if use_tool:
        try:
            bpy.utils.register_tool(PuppetTool, after={"builtin.select_box"}, separator=False, group=False); info["tool"] = True
        except Exception as e: info["tool_error"] = repr(e)
    _registered[0] = True
    return info


def unregister():  # W5
    try: _give_back(overlay=True)  # R54 (finding 5): the rig bones and the other armatures come back
    except Exception: pass
    if bpy.app.timers.is_registered(_watch): bpy.app.timers.unregister(_watch)  # R54 (finding 4): the timer is removed too (it kept running after unregister())
    for h in _handle:
        try: bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
        except Exception: pass
    _handle.clear()
    for f, lst in _HANDLERS:
        while f in lst: lst.remove(f)
    try: bpy.utils.unregister_tool(PuppetTool)
    except Exception: pass
    for c in reversed(_classes):
        try: bpy.utils.unregister_class(c)
        except Exception: pass
    if hasattr(bpy.types.WindowManager, "puppet_w5"): del bpy.types.WindowManager.puppet_w5
    CORE.ready = False; _registered[0] = False
