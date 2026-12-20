"""V57 (v5.7, mesh sections + pin ranges; every change is marked `# V57 (A1..B3): why`; the new code is in puppet_v57.py): (A1) the section of the joint under the mouse is tinted on the mesh, held sections keep a faint red / blue tint; (A2) a press on the skin drags the section by the point that was touched (swing + twist), Ctrl = twist only, R / sidebar switch = trackball; (A4) sidebar switches; (B1) pins and locks get frame ranges when Auto key is on, mirrored into keyed custom properties; (B2) Bake pins to rig / Remove baked keys.
R55 (v5.6, after the review of v5.5; every change is marked `# R55 (item N): why`): (1) pins and locks only hold while the tool is used: a press that follows ANY change made outside the tool's own drags plants every pin again on its joint (no away pins, no pull back, no limb signatures); (2) locked / rotation-pinned joints tint the bone segment that starts at the joint; (3) the overlay error is printed once and shown in red; (4) sidebar Notes box last and collapsed when long; (6) save_post keeps the file path.
R54 (v5.5, after the review of v5.4; every change is marked `# R54 (review of v5.4, finding N): why`): (1) the press pose is read clamped as in v5.3 and every pin carries the press offset into the solver (findings 1, 2); (2) one pin-versus-joint rule: a pin follows only when its own limb was posed, otherwise it holds and is drawn where it holds, an away pin is pulled back at most RAMP_MM per mouse move (finding 3); (3) persistent handlers, load_post, register twice, unregister removes the timer (finding 4); (4) hidden objects carry an ID property and are given back after undo / save / load (finding 5); (5) notes in the sidebar, shorter labels, stale overlay lines cleared after undo (findings 8, 9).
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
import look  # V611 (B): rounded panels, mode glyphs, the shared skin shader
import puppet_v57 as V57  # V57: mesh sections, surface drag, pin ranges, bake
import puppet_v60 as V60  # V60 (item 1): contacts, ONE-WAY: the keys of a property on the joint's bone; the write-down happens only after the animator's own puppet action; no handler, no timer, no refresh of the animation
import puppet_v60_ik as IKM  # V60 (item 3): the IK methods (rig IK, holder, long chain)

TITLE = "Puppet Pose research prototype (v6.11, one tool: body, face, hands, bendy bones)"  # V66 (item 5) # V65 (note 9): the version shown on the view is v6.5 now;  RV64 (finding 6): the status line and the overlay title still said v6.2 in the v6.4 window, so the animator could not tell which build was open;  V62: version text (was V61w)  # W5, M52, M53, V54, R54  # V611 (M): version string
PINS_KEY = "_puppet_pins_v57"; PINS_KEY_OLD = "_puppet_pins_v56"  # V57 (B1): the pin property now also carries the frame ranges; a file of v5.6 is read from the old key  # R54 (review of v5.4, finding 6): leading underscore, so the pin text no longer shows in Object Properties > Custom Properties. V54: name of the ID property on the armature object that holds the pins and locks (so that Blender's undo snapshots them with the pose)
BONES_TICK_S = 0.2  # V54: how often the timer looks at the active tool
NOTES_OPEN_MAX = 8  # R55 (item 3): notes longer than this many sidebar lines start folded
TOL_MM = 0.05; TOL_ROT = 1e-4  # R55 (item 1): the rig counts as "changed outside the tool" when a joint is more than 0.05 mm (or a joint orientation matrix entry more than 1e-4, 0.006 deg) away from what the tool last wrote. The asked 0.01 mm gave false alarms of 0.018 mm / 1.9e-5 after Ctrl+Z of the tool's own drag (2 of 187 random undo checks on the plain rig); a hand edit is orders of magnitude larger
HID_KEY = "_puppet_hid"  # R54 (finding 5): ID property on an object the tool hid, so it can be given back after undo / save / file load (object hide flags are part of undo and of the saved file)
# W5: the keys (single plain keys, none of them is bound in Pose Mode of the Bforartists keymap: probed with the keymap, see TRY_ME.md)
# M51: LOCK joint wants K, but K is bound in Pose Mode of the Bforartists keymap (Pose: anim.keyframe_insert_menu, probed in a window, results\keys_probe.json). Plain letters that are not bound in
# Pose / Object Mode / 3D View / Window: C J M N O U V X Y (P and L only exist in Armature edit mode). U is used for LOCK joint.
KEYS = dict(PIN_LOC='P', PIN_ROT='O', LOCK_STOP='L', LOCK_ROT='J', LOCK_JOINT='U', CLEAR_JOINT='X', CLEAR_ALL='C')  # W5, M51
LABEL = dict(PIN_LOC="PIN location", PIN_ROT="PIN rotation", LOCK_STOP="LOCK stop", LOCK_ROT="LOCK rotation", LOCK_JOINT="LOCK joint", CLEAR_JOINT="clear joint", CLEAR_ALL="clear all")  # W5, M51
HINT = "Drag: pull  -  Ctrl-drag: rotate  -  Alt-drag: twist  -  Double-click: pin  -  Right-click: pie menu"  # V61w (item 2): the right-click opens the pie menu; V60 (item 11d): mouse first; the letter keys (P O L J U X C) are listed in the sidebar only  # W5, M51
HINT_MENU = "Drag: pull  -  Ctrl-drag: rotate  -  Alt-drag: twist  -  Double-click: pin  -  Right-click: context menu"  # V64 (item 1): the hint line when the Right-click setting is Context Menu (the v6.3 text above, HINT, stays for Pie Menu)
RMB_DEFAULT = "PIE" if os.environ.get("PUPPET_RMB", "menu").strip().lower() == "pie" else "MENU"  # V64 (item 1): start value of the Right-click setting; env PUPPET_RMB=menu|pie is for the tests (the animator uses the sidebar setting). Default Context Menu


def rmb_mode(context=None):  # V64 (item 1)
    """'MENU' or 'PIE': what a right-click on a joint or on the skin does. The two keymap items below are gated by this (their polls), so with PIE the v6.3 path runs unchanged and with MENU no right-button PRESS is taken at all (a right press-and-drag then reaches Bforartists' own orbit)"""
    try: return (context or bpy.context).window_manager.puppet_w5.right_click
    except Exception: return RMB_DEFAULT


def hint_text(context=None):   # V64 (item 1); V611 (H1, H2): built from the gesture table, only the gestures that are live on the active keymap
    import v611_gestures as G_; return G_.hint_text(menu=rmb_mode(context) != "PIE")


def surf_hint():   # V611 (H2): SURF_HINT without the gestures the keymap takes for navigation
    # V611 (N2): built from the gesture table (the old str.replace on fixed English fragments broke silently when SURF_HINT was reworded, and its two branches were identical: it never removed anything)
    import v611_gestures as G_; g_ = ", ".join(t for gid, t in (("rotate", "Ctrl: rotate the section"), ("twist", "Alt: twist only")) if G_.is_live(gid)) + ("; R = Ctrl" if G_.is_live("rotate") else "")
    return "Puppet skin drag: PULL by the touched point" + (" (%s)" % g_ if g_ else "") + "   release = done (one undo step)   Esc / RMB = cancel"


def _rmb_changed(self, context):  # RV64 (finding 4): the status line is written once per hover start (C.status_set), so after switching Right-click it kept the old hint; clearing the flag lets the next mouse move write the new one
    CORE.status_set = False
    if context.area is not None: context.area.tag_redraw()


SURF_HINT = "Puppet skin drag: PULL by the touched point (Ctrl: rotate the section, Alt: twist only; R = Ctrl)   release = done (one undo step)   Esc / RMB = cancel"  # V57 (A3)
DRAG_HINT = "Puppet drag: release = done (one undo step)   Esc / RMB = cancel   P O L J U X C over a joint also work while you hold"  # M51


def soft_limits_on():  # RV66 (finding A1/A2): the level solve is switched on in the solver this window uses (launcher: normal start = on, -NoSoftLimits = off); off = the slider and the wheel do nothing, so they say so
    sp_ = sys.modules.get("solve_puppet")
    return bool(sp_ is not None and getattr(sp_, "PRIORITY", False))


def soft_limit_function():  # V66 (item 5)
    """the solver's own setter of the soft limit strength, or None when this solver has none or the level solve is off (-NoSoftLimits).
    RV66 (finding A1): ONLY the top-level module `solve_priority` is used: it is the one solve_puppet imports (`import solve_priority as K1P`, code/solver on sys.path via puppet.py).
    v6.6 fell back to `from solver import solve_priority`, which loads a SECOND copy (sys.modules "solver.solve_priority") whenever the solver had not imported its own yet (always at the start:
    the solver imports it lazily at the first limb drag); the strength then went into that copy and reached the solver only through the environment at its first import"""
    if not soft_limits_on(): return None   # RV66 (finding A2): -NoSoftLimits: the strength would change nothing (v6.6: slider live, wheel moved a number that did nothing)
    try:
        import solve_priority as SP_   # RV66 (finding A1): the same module object the solver uses (same name in sys.modules), loaded here first if the solver has not yet
        return getattr(SP_, "set_soft_limit_strength", None)
    except Exception: return None


def soft_limit_apply(x):  # V66 (item 5)
    """hand the strength (0..1) to the solver when it can take it, and export it as PUPPET_SOFT_LIMITS for child processes and the tests; the live solve's cache is keyed with it"""
    x = float(min(max(x, 0.0), 1.0)); os.environ["PUPPET_SOFT_LIMITS"] = "%.3f" % x   # V611 (I1c): the strength the solver gets is the slider itself; the Elastic slider only sets the trunk share in the solver (the old (1 - elastic) factor is gone)
    try:
        import puppet_v61_live as LIVE_
        LIVE_.S["soft"] = round(x, 3); LIVE_.mark_dirty()
    except Exception: pass
    f = soft_limit_function()
    if f is None: return False
    try: f(x); return True
    except Exception as e: print("puppet soft limits:", repr(e)); return False


def _soft_changed(self, context):  # V66 (item 5)
    soft_limit_apply(self.soft_limits)


# V611 (N1): the mouse wheel no longer sets the soft limit strength (G2): the constants WHEEL_SOFT_* and soft_limit_text() that served it were removed
# V611 (N1): the mouse wheel no longer sets the soft limit strength (G2): the constants WHEEL_SOFT_* and soft_limit_text() that served it were removed


def soft_limit_why_off():  # RV66 (finding A2): the reason in plain words when the slider cannot act
    return "off: started with -NoSoftLimits" if not soft_limits_on() else "needs the soft limits solver"


RED = (0.93, 0.18, 0.12, 1.0); BLUE = (0.16, 0.38, 0.95, 1.0); ORANGE = (1.0, 0.55, 0.0, 1.0); YELLOW = (1.0, 0.9, 0.2, 1.0)  # W5
# V63 (item 4c): ONE table for the colours of the pin and lock markers. "live" = only in the session (timeless), the native colour; "recorded" = keyed (a contact: it is in the animation), clearly shifted. A later native version maps these names to theme colours
# RV63 (finding 30): the colours the animator asked for: location pin orange -> red when recorded, rotation pin blue -> purple, the locks a third family, green -> dark green (cyan / teal would sit on the theme's pose bone colours 50c8ff / 8cffff, ORANGE vs the drag line was the old clash). CIEDE2000 live vs recorded: 26 to 34; closest marker pair 26.6 (tests: review/item34/out/colour)
# V65 (notes 2, 6, 7): TWO families, still ONE table. Pins (location dot AND rotation ring) share one pair: orange live -> ochre red recorded (earthy, less saturated than v6.3's 0.90,0.10,0.12). Locks (stop square AND rotation outline) share one pair: the v5 "stable" blue live -> a slightly purpler blue recorded (hue 223 -> 267 deg, still clearly blue). The SHAPE alone tells location from rotation and pin from lock. CIEDE2000 live vs recorded: pins 28, locks 16 (tests\p65\colour65.py)
_PIN_PAIR = (ORANGE, (0.76, 0.23, 0.10, 1.0)); _LOCK_PAIR = ((0.16, 0.38, 0.95, 1.0), (0.33, 0.17, 0.70, 1.0))  # V65 (notes 2, 6, 7): hue 223 -> 258 deg (a first try at hue 267 read as purple); RV65 (finding 4): recorded 0.38,0.20,0.80 -> 0.33,0.17,0.70: same hue, darker like the recorded pin. CIEDE2000 from the live blue 15.0 -> 17.8, deuteranopia 7.6 -> 12.1, protanopia 11.4 -> 16.1 (review/out/colour)
MARK_COLORS = dict(
    pin_loc_live=_PIN_PAIR[0], pin_loc_recorded=_PIN_PAIR[1], pin_rot_live=_PIN_PAIR[0], pin_rot_recorded=_PIN_PAIR[1],           # V65 (note 2): the rotation ring is no longer blue / purple: same pair as the location dot
    lock_stop_live=_LOCK_PAIR[0], lock_stop_recorded=_LOCK_PAIR[1], lock_rot_live=_LOCK_PAIR[0], lock_rot_recorded=_LOCK_PAIR[1])  # V65 (note 6): blue, not green
# V65 (note 4): hover and drag are THEME colours, read live at draw time. Hover (pre-highlight) = the theme's "selected", drag = the theme's "active". One function, so a native version maps it to the same theme entries. Chosen pair: View 3D object_selected / object_active (the user asked for "the active colour we use on active object selections"); bone_pose / bone_pose_active (light blue, cyan) were rejected: they sit on the lock blue (CIEDE2000 33 / 50 against live lock blue)
THEME_PAIR = ("object_selected", "object_active"); THEME_FALLBACK = ((0.945, 0.345, 0.0), (1.0, 0.667, 0.251))  # V65 (note 4): default theme values, used only when the theme cannot be read (headless stand-in)
V57.PIN_TINT = MARK_COLORS["pin_loc_live"][:3]; V57.LOCK_TINT = MARK_COLORS["lock_stop_live"][:3]  # RV63 (finding 31): the tint of the skin sections follows the same colours; V65: the hover and drag tints are set at every draw from the theme (theme_hover_drag), no constant here any more
V57.HOVER_ALPHA = 0.55   # V65 (note 8): peak alpha of the section hover tint 0.75 -> 0.55 (lower peak contrast: "too flashy")
HOVER_DISC_A = 0.16; HOVER_RING_A = 0.30; HOVER_DOT_GROW = 0.7   # V65 (note 8): peak of the joint hover: halo alpha 0.22 -> 0.16, thin ring 0.45 -> 0.30, the dot grows by 0.7 (was 1.2 radius units) instead of jumping
HOVER_DISC_A = 0.28   # RV65 (finding 4): the joint core no longer turns orange (a filled orange dot = a pin), so the soft halo carries the theme colour alone: 0.16 read as brown; still below v6.4's peak contrast (review/out/g_*: hover)
FADE_STEPS = 16   # V65 (note 3 / 8): section alphas are quantised to 1/16 for the cached colour arrays (were 1/8: visible steps in a 150 ms fade)
_OP = [1.0]   # V65 (note 9): the "Gizmo opacity" of the current draw; every _fill / _lines / _sdf / _text multiplies its alpha by it (set at the start of each draw handler)


def theme_hover_drag(context=None):  # V65 (note 4)
    """(hover rgb, drag rgb) = the user's theme View 3D colours "selected" / "active", read at every draw so a theme change shows at once. THEME_PAIR names them; a native version would use UI_GetThemeColor3fv(TH_SELECT) / TH_ACTIVE"""
    try:
        v3 = (context or bpy.context).preferences.themes[0].view_3d
        return tuple(float(c) for c in getattr(v3, THEME_PAIR[0])[:3]), tuple(float(c) for c in getattr(v3, THEME_PAIR[1])[:3])
    except Exception: return THEME_FALLBACK


def _ease(a): return a * a * (3.0 - 2.0 * a)   # V65 (note 8): ONE ease for the section tint and the joint hover (the v6.3 joint fade used it, the section fade was linear)


def gizmos_visible(wmp): return bool(wmp.show_overlay) and wmp.gizmo_opacity > 0.0   # V65 (note 9): master checkbox, and opacity 0 counts as hidden (no draw, no redraw requests)
KEY_TO_WHAT = {KEYS[k]: k for k in KEYS}  # M51: key letter -> action, for the keys while the button is held
QUIET_S = 0.030  # M52: a timer tick (every 8 ms) settles only when this long (s) has passed since the START of the last step() / settle() / polish() call: settle() then runs about every 30 to 38 ms
CARRY_CHOICES = [("rigid", "Rigid", "Hips or chest dragged: a free arm turns and moves with the chest, as if it were fixed to it (a straight arm that pointed sideways can end up pointing up). The default"),
                 ("hang", "Hang", "Hips or chest dragged: a free arm hangs from its shoulder. The shoulder goes along with the chest, the rest of the arm keeps its direction in the room"),
                 ("room", "Room", "Hips or chest dragged: a free arm stays where it is in the room (it does not follow the body); the head still follows the chest")]  # M53: carry_mode of the kit solver, with plain-word tooltips
DOT_PX = 18.0  # V57 (A2): with "Drag by surface" on, only a press this near a joint dot (screen pixels at UI scale 1) is a joint drag; anywhere else on the skin it drags the section by the touched point
HELPER_W = float(os.environ.get("PUPPET_HELPER_W", "0.0005"))  # RV63 (finding 11): weight of the HELPER targets of a Ctrl / Alt skin drag (the lever child's position pin and the moving rotation target of J) relative to a real pin (1.0). At 1.0 (v6.3) a turn about the view axis that a hinge joint or a locked parent cannot make dragged a pinned hips 80 mm; the animator's pins and locks must win. 0 or 1 = off / v6.3 behaviour
FLIP_GUARD = [os.environ.get("PUPPET_FLIP_GUARD", "1") != "0"]; GUARD_MIN_MM = 60.0; GUARD_K = 20.0; GUARD_LIMIT_MM = 40.0   # V61w (item 4a): the flip guard of the kit review (rate limit), switch for the tests  # RV61 (finding 9): K 12 -> 20: at 12 the guard also fired on a plain fast sideways chest drag (the arms of a 50 deg twist travel 12.2 x the mouse step: grab point 44 mm behind the mouse instead of 1 mm, 4 of 24 ordinary drags plain, 2 of 24 Rigify); at 20 it never fires on those and still stops every back-pull jump over 100 mm (27 of 27, worst 95 / 99.5 mm)
PICK_PX = 90.0; HOVER_PX = 45.0; KEY_PX = 70.0  # W5: how near (screen pixels) the cursor must be: to start a drag, to hover, to place a switch with a key


def short(n): return n.split(":")[-1]  # W5


def contact_numbers(c):  # V63 (item 4a)
    """the label of a contact in the view: only its frames, 12-30, or 12- when it has no end. The label being there is what says the contact is recorded (keyed)"""
    return ("%d-%d" % (c["a"], c["e"])) if c["b"] is not None else ("%d-" % c["a"])


def eye_of(rv3d):  # V63 (item 1)
    """the camera position of a 3D view in scene units (None for an orthographic view): the rotate drags measure the mouse angle about the pivot as the viewer sees it"""
    try: return np.array(rv3d.view_matrix.inverted().translation) if rv3d.is_perspective else None
    except Exception: return None


class W5Session(pp.DragSession):  # W5
    """DragSession whose pins hold the positions (and orientations) captured when the pin was placed, not the pose at press.
    M51: v5.1 itself holds a pin where the joint is at press (specs at press) or where it is NOW (set_pin in the middle of a drag). The window keeps the captured place instead (pins survive drags and undo), so
    after the kit has built its pins the captured positions replace them; a pin switched on during the drag registers the place where it is now in w5_pos / w5_rot."""
    w5_pos = {}; w5_rot = {}  # W5

    w57_vec = None  # V57 (A2): surface drag: how far the mouse moved the held point (puppet units); the kit's "touch writes nothing" rule measures the dragged JOINT's travel, which is zero for a pure twist

    def release(self, max_ms=None):  # V57 (A2)
        if self.w57_vec is not None and self.n_moves > 0: self.last_target = self.pose0.P[self.dj] + self.w57_vec  # V57 (A2): a pure twist keeps the child joint where it is: without this the release would count it as a press that did not move and restore every written control
        return super().release(max_ms=max_ms)

    def _rebuild(self):  # W5
        super()._rebuild()  # W5
        for k, pn in enumerate(self.pins):  # W5
            if len(pn) == 2 and pn[0] in self.w5_pos: self.pins[k] = (pn[0], np.array(self.w5_pos[pn[0]], float))  # W5
        for j, Wm in self.w5_rot.items(): self.ref.W[j] = np.array(Wm, float)  # W5: the held orientation is the captured one


def _kind(st):  # M51: the session's pin kind of a state dict (None: no pin)
    if st is None: return None
    return "both" if (st["loc"] is not None and st["rot"] is not None) else ("loc" if st["loc"] is not None else ("rot" if st["rot"] is not None else None))


class Drag:  # W5
    """one drag, logic only. move() always solves for the target it is given (scene units; the caller hands over the newest mouse position)"""
    def __init__(self, core, jd, pose, items, controls, key, from_mem, surf=None):  # W5; V57 (A2): surf = dict(J=joint index, hit=touched point in rig world units, view=view direction): the drag is a surface drag of the section of J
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
        self.surf = None; grab = None; self.sg = False; self.toff = np.zeros(3); self.surf_pin = None; self.stopgap_seen = False
        if surf is not None:  # V57 (A2): the grab is built from the press pose
            self.surf = V57.SurfaceGrab(R, pose, surf["J"], np.asarray(surf["hit"], float) + R.to_world(self.offP[surf["J"]]), surf["view"], surf["plan"], eye=(None if surf.get("eye") is None else np.asarray(surf["eye"], float) + R.to_world(self.offP[surf["J"]])))  # V63 (item 1): the camera position in the solver frame (same offset as the held point), for the rotation about the pivot as seen on the screen
            if self.surf.kind == "rot":
                mode0 = surf.get("mode", "auto")
                if mode0 == "auto":  # V58 (item 1): swing + twist goes through the kit's grab point: no rotation pin on J, no lever pin; the kit drags the touched point of J's bone (v6 grab point API). The old stop-gap (rotation target + lever pin) stays for Ctrl twist and R trackball
                    grab = R.grab_from_world(pose, surf["J"], self.surf.P0)  # V58 (item 1): P0 is in the solver frame (rig hit + press offset), pose is the solver pose at press
                else:
                    self.sg = True; self.stopgap_seen = True; specs, pos = self._stopgap_specs(specs, pos, pose, surf["J"])  # V58 (item 1): the stop-gap configuration (it was the only one in v5.7)
        # R55 (item 1): no ramp any more: pins are planted on the joints by Core.check_pins at the press, so every pin sits where its joint is
        import v611a_mirror as MIR_; self.mirror = MIR_.mirror_pre(core, jd, self.surf, specs, pos, pose)   # V611 (A5): Mirror: the partner joint gets a moving pin (made before the session so the press sees it)
        sess = W5Session(R, core.solver, core.mode, pinned=[], memory=None, budget_ms=core.budget_ms); sess.w5_pos = pos; sess.w5_rot = rot  # M52: budget from the sidebar
        sess.press(pose, jd, key=key, pin_specs=specs, locks=locks, authored=False, grab=grab)  # W5; V58 (item 1): grab= (kit v6)
        if self.sg: sess._dirty = True  # V57 (A2): the rotation target is not part of the kit's pin signature: switch the "target is where the joint is, so the press pose is the answer" shortcut off
        self.surf_res = None; self.surf_mode = None; self.surf_angles = []  # V57 (A2)
        self.sess = sess; self.specs = specs; self.locks = locks
        MIR_.mirror_post(self)  # V611 (A5): the partner's map pins are dropped, the moving pin leads
        self.digest0 = R.digest()
        self.snap = R.snapshot(self.controls)                        # W5: before the switches are flipped, so Esc restores them too
        self.flipped = R.set_mode(core.mode) if core.mode != "keep" else []
        if self.flipped: R.update()
        self.times = []; self.rounds = []; self.n_moves = 0; self.toggles = []; self.target_draw = None
        self.polish_times = []; self.calls = []; self.ev_idx = 0; self.last_mouse = 0.0  # M53: polish() calls, a log of every solving call (kind, start, end, pending after, number of the mouse event whose target it solved: for the lag measurements)
        self.sub_counts = []; self.settle_times = []; self.settle_rounds = []; self.settle_log = []; self.last_substeps = 0  # M52: sub-steps per step() call; time of every settle() call; trace of the settle ticks (for the tests)

    def move(self, target_world):  # W5, M51, M52
        """M52: one call per coalesced mouse move, target in scene units: DragSession.step = solve for the budget + write + update until the rig matches the solver. The pose is a solved sub-step on the way
        to the target; sess.pending says that more is to come (the window timer calls settle())"""
        s0 = self.sess.n_substeps; tw = np.asarray(target_world, float)
        if self.mirror: import v611a_mirror as MIR_; MIR_.mirror_move(self, tw)   # V611 (A5): the partner's pin follows the mirrored target in the same solve
        t0 = time.perf_counter()
        prev_ = self.sess.pose.copy() if FLIP_GUARD[0] else None   # V61w (item 4a)
        self.pose = self.sess.step(tw)  # M53: kit v5.3 step() works with every solver (the old one: unbudgeted, never pending), the M52 workaround for the old solver is gone
        if prev_ is not None: self.pose = self._flip_guard(prev_, tw)   # V61w (item 4a)
        ms = (time.perf_counter() - t0) * 1e3
        self.last_substeps = max(self.sess.n_substeps - s0, 1); self.sub_counts.append(self.last_substeps)
        self.calls.append(("step", t0, t0 + ms * 1e-3, bool(self.sess.pending), self.ev_idx, tw.copy(), self.joint_pos_world()))  # M53
        self.times.append(ms); self.rounds.append(self.sess.rounds[-1] if self.sess.rounds else 1); self.n_moves += 1; self.core.last_step_ms = ms; self.core.last_rounds = self.rounds[-1]; self.core.dirty = True; return ms

    def _flip_guard(self, prev, tw):  # V61w (item 4a)
        """the chest pulled straight back through the spine axis (hips pinned) makes the kit's solution jump (744-1494 mm in one sample, review of v6.0 finding 8 / kit review): a mouse step that moves any joint by more than max(60 mm, 12 x the mouse step) is shown
        as a move of 40 mm at most (the previous shown pose blended toward the new one: the jump becomes a fast turn over a few samples, never a pop). From review\\kit\\scripts\\flip.py (guard "rate"); the guard is a rate limit on what is SHOWN: the solver state is the new one"""
        sess = self.sess; R = self.core.R; new = sess.pose; MM_ = R.K * 1e-3
        dm = float(np.linalg.norm(new.P - prev.P, axis=1).max()) / MM_
        last = getattr(self, "_guard_last_t", None); tw = np.asarray(tw, float)
        if last is None: last = np.asarray(R.to_world(sess._pt(prev)), float)   # the first move: the step is measured from the point that was pressed
        self._guard_last_t = tw.copy(); ts = float(np.linalg.norm(tw - last)) * 1000.0   # the mouse step in mm (scene units are metres)
        if ts < 1e-6: return new   # the same target again (a tick that goes on toward it): nothing new was asked, the solver walks on
        if dm <= max(GUARD_MIN_MM, GUARD_K * ts): return new
        p = pp.blend_pose(R.S, prev, new, GUARD_LIMIT_MM / dm); p.iters = 0; sess.pose = p; self.guard_hits = getattr(self, "guard_hits", 0) + 1
        try: sess.write_step()
        except Exception as e: print("puppet flip guard write:", repr(e))
        return p

    def _helper_weights(self, on):  # RV63 (finding 11): the stop-gap's two helper targets get HELPER_W of a real pin's weight (solver module dicts, by joint index); cleared when the drag ends (Core.end_drag) or the mode is not the stop-gap
        SPm = pp.SP; SPm.PIN_SCALE.clear(); SPm.ROT_SCALE.clear()  # RV63 (finding 11)
        S_ = self.core.R.S; others = any((st["loc"] is not None or st["rot"] is not None) for jn_, st in self.core.pins.items() if S_.idx[jn_] != (self.surf.J if self.surf is not None else -1))  # RV63 (finding 11): only when the animator has a position or rotation pin on another joint (nothing to slip otherwise: the full weight turns the section as far as the body can)
        if on and others and V57.SCREEN_ROT[0] and 0.0 < HELPER_W < 1.0 and self.surf is not None and self.surf.kind == "rot":  # RV63 (finding 11)
            SPm.ROT_SCALE[int(self.surf.J)] = HELPER_W  # RV63 (finding 11)
            if self.surf_pin is not None: SPm.PIN_SCALE[int(self.surf_pin)] = HELPER_W  # RV63 (finding 11)

    def _stopgap_specs(self, specs, pos, pose, J):  # V58 (item 1): the v5.7 stop-gap configuration of a skin drag (a moving rotation target on J and a moving position pin on the lever child), for Ctrl twist and R trackball
        S = self.core.R.S; core = self.core; Jn = S.names[J]
        specs = [sp for sp in specs if sp["joint"] != Jn] + [dict(joint=Jn, kind="rot", along=None, id=None)]   # the dragged joint J is released from its own location pin (the old rule), its orientation is the moving target
        Cj = self.surf.Cj; self.surf_pin = None
        if Cj is not None and Cj != J and S.names[Cj] not in core.pins:  # the lever child follows the rotation by a moving pin, unless the animator pinned / locked it himself
            specs.append(dict(joint=S.names[Cj], kind="loc", along=None, id=None)); pos[Cj] = pose.P[Cj].copy(); self.surf_pin = Cj
        return specs, pos

    def _switch_sg(self, want_sg, T):  # V58 (item 1): the mode of a skin drag changed in the middle of the drag between the kit's grab point (auto) and the stop-gap (Ctrl twist, R trackball): the session is re-configured in place and the held point stays where it is (no jump). T = mouse point now (solver frame)
        sess = self.sess; R = self.core.R; S = R.S; g = self.surf; J = g.J; Jn = S.names[J]; pose = sess.pose
        sess.ref = pp.Reference.from_pose(pose); sess.ref_pose = pose.copy(); sess._warm = dict(sess._warm)  # V58 (item 1): the two configurations have different optima for the same targets (a point target lets the roll about the held point relax toward the press pose: 30-155 mm). The pose at the switch becomes the reference of the springs, so the switch itself moves nothing; the drag goes on from here
        if want_sg:  # grab -> stop-gap: the held point is where the grab point is now; the stop-gap measures the mouse from there
            Pnow = np.array(sess.dragged_world(), float); W_now = pose.W[J].copy()
            g2 = V57.SurfaceGrab(R, pose, J, Pnow, g.view, dict(kind="rot", dj=J, lever=g.lever), eye=g.eye)  # V63 (item 1): eye
            g2.dead = g.dead  # RV63 (finding 13): the pixel dead zone of the press carries over
            g2.Toff = np.asarray(T, float) - Pnow; self.surf = g = g2
            sess.grab = None; sess.pins = [q for q in sess.pins]
            pos = sess.w5_pos
            if g.Cj is not None and g.Cj != J and S.names[g.Cj] not in self.core.pins: pos[g.Cj] = pose.P[g.Cj].copy(); self.surf_pin = g.Cj
            else: self.surf_pin = None
            sess.set_pin(Jn, "rot")
            if self.surf_pin is not None: sess.set_pin(S.names[self.surf_pin], "loc")
            ew = dict(sess.extra_w); pr = dict(ew.get("pin_rot_w", {})); pr[J] = W_now; ew["pin_rot_w"] = pr; sess.extra_w = ew
            self.sg = True; self.stopgap_seen = True
        else:  # stop-gap -> grab: the held point is where the stop-gap's turn put it (the actual orientation of J now); the grab offset is that point in J's bone frame
            res = self.surf_res; Wnow = pose.W[J]; Jpos = R.to_world(pose.P[J])
            Pheld = Jpos + Wnow @ g.W0.T @ g.a0 if False else Jpos + (Wnow @ g.W0.T) @ g.a0
            sess.pin_list = [p for p in sess.pin_list if not (p["joint"] == Jn and p["kind"] == "rot") and not (self.surf_pin is not None and p["joint"] == S.names[self.surf_pin] and p["kind"] == "loc")]  # the two stop-gap pins go at once (clear_pin would fade them out over time)
            if self.surf_pin is not None: sess.w5_pos.pop(self.surf_pin, None)
            sess._rebuild(); sess._check_dirty()
            ew = dict(sess.extra_w); pr = dict(ew.get("pin_rot_w", {})); pr.pop(J, None)
            if pr: ew["pin_rot_w"] = pr
            else: ew.pop("pin_rot_w", None)
            sess.extra_w = ew
            sess.grab = np.asarray(R.grab_from_world(pose, J, Pheld), float).copy()
            g.Toff = np.asarray(T, float) - Pheld; self.surf_pin = None; self.sg = False
        sess._dirty = True; sess._complete = False; sess._tight = False; sess._last_t = None; sess._done = False
        sess._t_prev = np.array(sess._pt(sess.pose), float); sess._goal = None

    def surface_move(self, T, mode):  # V57 (A2)
        """one mouse move of a surface drag. T = the mouse ray's point on the drag plane (scene units, solver frame). V58 (item 1): swing + twist (auto) sends the plane point straight to the kit's grab point; Ctrl twist and R trackball
        still come out of V57.surface_drag_target() (the stop-gap). Changing between them mid-drag re-configures the session without a jump (_switch_sg)"""
        g = self.surf; sess = self.sess; R = self.core.R
        if g.kind != "rot":  # a plain joint drag of the child (or of J itself): the old path
            res = V57.surface_drag_target(g, T, mode); self.surf_mode = mode; self.surf_res = res; self.surf_angles.append(res["angle_deg"]); self.target_draw = np.asarray(res["target"], float); return res, self.move(res["target"])
        want_sg = mode in ("twist", "trackball")
        if want_sg != self.sg and self.surf_res is not None: self._switch_sg(want_sg, T); g = self.surf
        elif want_sg and mode != self.surf_mode and self.surf_mode is not None and self.surf_res is not None:  # V57 (A2): twist <-> trackball inside the stop-gap: the held point stays where the last target put it (no jump)
            g.rebase(self.surf_res["rot"][1], self.surf_res["Rm"], T)  # RV57 (finding A2): the mouse point at the switch
        self._helper_weights(want_sg)  # RV63 (finding 11)
        if not want_sg:  # V58 (item 1): the kit's grab point: the mouse point is the target of the touched point (minus the offset of an earlier switch)
            tgt = np.asarray(T, float) - g.Toff
            res = dict(dj=g.dj, target=tgt, rot=None, angle_deg=self._grab_angle(), mode="auto", Rm=np.eye(3)); self.surf_mode = mode; self.surf_res = res; self.surf_angles.append(res["angle_deg"])
            sess.w57_vec = None; self.target_draw = tgt; return res, self.move(tgt)
        res = V57.surface_drag_target(g, T, mode); self.surf_mode = mode; self.surf_res = res; self.surf_angles.append(res["angle_deg"])
        if res.get("pin") is not None and getattr(self, "surf_pin", None) is not None:  # V57 (A2): the lever child's moving pin (solver frame: scene units + the press offset of the joint, then puppet units)
            Cj, Cp = res["pin"]; newp = R.to_puppet(Cp)
            sess.pins = [((q[0], newp) + tuple(q[2:])) if q[0] == Cj else q for q in sess.pins]
        if res["rot"] is not None:
            J, Wt = res["rot"]; ew = dict(sess.extra_w); pr = dict(ew.get("pin_rot_w", {})); pr[J] = Wt; ew["pin_rot_w"] = pr; sess.extra_w = ew   # V57 (A2): the moving rotation target of J
            sess._complete = False; sess._tight = False; sess._last_t = None; sess._done = False                                           # V57 (A2): the kit's "same target, nothing to do" test only looks at the dragged joint's target
        sess.w57_vec = R.to_puppet(np.asarray(T, float) - g.P0)
        self.target_draw = np.asarray(res["target"], float); return res, self.move(res["target"])

    def _grab_angle(self):  # V58 (item 1): how far the section of the grab drag has turned since the press (degrees), for the overlay line
        try:
            S = self.core.R.S; J = self.surf.J; M = self.sess.pose.W[J] @ self.pose0.W[J].T
            return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(M) - 1) / 2))))
        except Exception: return 0.0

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
        if autokey:  # RV60 (finding 1)
            import puppet_v60_layer as LAY_  # RV60 (finding 1)
            with LAY_.raw_keying(core): keyed = R.key_controls(self.controls, frame, key_type=V60.KEY_TYPE_POSE, switch_props='changed', changed_switches=self.flipped)  # RV60 (finding 1): the pose made is keyed as it is (Blender would key "pose minus the layer")
            core.seen_snap = (int(frame), R.snapshot(self.controls)) if keyed else None  # RV60 (finding 1): the pose the animator sees at the release: the write-down keeps it on this frame  # V60 (item 5): the keys the animator makes by posing in the puppet are EXTREME (the tool's own keys are GENERATED, Blender's own KEYFRAME)
        if autokey and keyed:
            self.keyed_names = V60.select_keyed(core, self.controls, self.snap); V60.set_pose_key_types(core, set(self.controls), frame)  # V60 (item 5): an existing Generated key on this frame keeps its type when keyed again: set it  # V59 (item 7): the pose bones the tool keyed are selected, so a Dope Sheet with Only Show Selected shows them (setting, on by default; the tool picks by screen distance, not by selection)
        core.mem = (self.pose.copy(), self.sess.key_end)
        Prig, Drig = R.joint_world()  # V54: the rig as evaluated now (what the marker shows), not the solver's forward-kinematics pose (on Rigify they differ by 5 to 170 mm after a read from the rig)
        for jn, st in core.pins.items():                             # W5: the dragged joint's pins are captured again where it ended (M51: also those switched on during the drag)
            j = R.S.idx[jn]
            if j != self.jd and not (self.surf is not None and self.surf.kind == "rot" and j == self.surf.J and st["rot"] is not None): continue  # V57 (A2): a surface drag also turns the section's joint J: its rotation pin is captured again where it ended
            if st["loc"] is not None and j == self.jd: st["loc"] = Prig[j].copy()  # V54: was self.pose.P[j]
            if st["rot"] is not None: st["rot"] = Drig[j].copy()  # V54: was self.pose.W[j]
        for jn_ in ([R.S.names[self.jd]] + ([R.S.names[self.surf.J]] if self.surf is not None else [])):
            if jn_ in core.tracks: V57.replant_range(core, jn_, frame)  # V57 (B1): a pin of a range that was dragged is planted where the drag ended: the range keeps that place
        core.wp = (Prig.copy(), Drig.copy())  # R55 (item 1): what the tool just wrote; the next check compares the rig with it (a difference = something was changed outside the tool's own drags)
        if self.n_moves > 0 and core.holds:  # V58 (item 12c): a drag of the tool inside the frames of a hold makes that hold out of date (never re-made silently)
            f_ = bpy.context.scene.frame_current; blend_ = int(bpy.context.window_manager.puppet_w5.hold_blend)
            for jn_, h_ in core.holds.items():
                if any(r_["a"] - blend_ <= f_ <= V57.eff_b(core, r_) + blend_ for r_ in core.tracks.get(jn_, [])): h_["dirty"] = True
        core.save_pins()  # V54: the pins as they are after this drag travel with this undo step
        d1 = R.digest(); diff = R.diff_digest(self.digest0, d1, self.controls)
        # RV55 (review of v5.5, finding 5): the kit compares the rig with the solver's pose absolutely, so after a press with a read offset (a pose past the map's limits, a stretched limb) every move was listed as
        # "could not follow" although the relative write followed. The red line keeps only joints whose change since press differs from the solver's change (rig now vs solver pose minus the press offset)
        rel = np.linalg.norm(Prig - (self.pose.P - self.offP), axis=1) / R.K * 1e3
        unf = [dict(joint=u["joint"], mm=round(float(rel[R.S.idx[u["joint"]]]), 2)) for u in fr.get("unfollowed", []) if u["joint"] in R.S.idx and rel[R.S.idx[u["joint"]]] > pp.UNFOLLOW_MM]
        self.result = dict(fit_ms=(t1 - t0) * 1e3, keyed_channels=keyed, updates=fr["updates"], settled=fr["settled"], n_moves=self.n_moves, changes_besides_controls=diff["other"],
                           controls_written=len(self.controls), overridden=fr.get("overridden", []), flipped=self.flipped, unfollowed=unf, unfollowed_kit=fr.get("unfollowed", []), substeps=fr.get("substeps"), release=fr.get("release"))  # M52, M53 (release: stopped_early, solve_ms, cap_ms, substeps); RV55 (finding 5): unfollowed relative to press, the kit's list kept as unfollowed_kit
        core.last_result = self.result; core.last_release = fr.get("release"); core.release_t = time.perf_counter(); core.dirty = True
        if unf: core.mem = None; core.resync = True   # V611 (A1): the rig did not follow the solver: the remembered solver pose is not the rig's pose any more. Forgetting it makes the next press read the pose from the rig (and rebuild the solver), so one failed drag cannot spoil the next ones (it stayed broken until Reset pose)
        if autokey and keyed:  # V60 (item 1, 4): the ONE place where the write-down happens after a drag: the animator's own puppet action. It (re)builds the contacts that contain or border this frame, selects what Dope Sheet readability needs
            try: core.contact_report = V60.after_action(core, frame, "drag", controls=getattr(self, "keyed_names", self.controls))
            except Exception as e:
                import traceback; traceback.print_exc(); core.say("contact write-down failed: %r" % (e,))
        return self.result

    def cancel(self):  # W5
        R = self.core.R; R.restore(self.snap); R.clear_base(); R.pending_key_filter = None; self.core.dirty = True
        # RV56 (review of v5.6, finding 1): a pin switched on during the cancelled drag was captured from the rig in the middle of the drag. The rig is back at the press pose now, and the check sees no change
        # (rig == what the tool wrote), so that pin stayed up to 65 mm from its joint and the next press pulled the joint there in one frame. Plant such pins on their joints of the restored rig
        if self.toggles:
            R.rebind(); R.vl.update(); P, D = R.joint_world()
            for what, jn, _ in self.toggles:
                st = self.core.pins.get(jn); j = R.S.idx.get(jn)
                if st is None or j is None: continue
                if what == "PIN_LOC" and st["loc"] is not None: st["loc"] = P[j].copy()
                if what == "PIN_ROT" and st["rot"] is not None: st["rot"] = D[j].copy()
        self.core.save_pins()  # V54 (a pin switched during the cancelled drag stays; keep the stored copy equal)


class Core:  # W5
    @property
    def wp(self): return self._wp  # V58 (item 4)

    @wp.setter
    def wp(self, v): self._wp = v; self.wp_frame = bpy.context.scene.frame_current  # V58 (item 4): what the tool last wrote, and at which frame (a frame change is not an outside edit)

    def __init__(self):  # W5
        self.ready = False; self.R = None; self.solver = None; self.solver_name = "PUPPET"; self.mode = "keep"
        self.pins = {}; self.hover = None; self.active = None; self.mem = None; self.dirty = True; self.P = None
        self.drag = None; self.wp = None; self.check_due = False; self.notes_open = None; self.last_step_ms = None; self.last_rounds = None; self.last_result = None; self.msg = ""; self.msg_t = 0.0; self.init_snap = None
        self.events = 0; self.solved = 0; self.status_set = False; self.last_drag = None
        self.budget_ms = pp.BUDGET_MS; self.default_budget_ms = pp.BUDGET_MS; self.carry_mode = "rigid"; self.release_cap_ms = pp.RELEASE_CAP_MS; self.last_release = None; self.release_t = -1e9; self.last_settle_ms = None; self.settling = False; self.bones_saved = {}; self.bones_hidden = False; self.tool_was_active = False; self.leave_P = None; self.objs_hidden = []; self.label = ""; self.notes = ""; self.filepath = None; self.frame_flag = False; self.check_due = False; self._lc = {}; self.pins_default = False  # R54 (filepath: the file the tool was set up in; frame_flag: a frame change happened since the pins were last checked; _lc: limb control lists); V54 (bones_*, objs_hidden: what the tool hid while it is the active tool; label / notes: shown in the overlay title area); M52: sidebar tuning (budget of one step / settle call in ms; arms and head ride with the chest), "settling" flag for the overlay

    # ---- setup -------------------------------------------------------------------------------------------------------------------------------------
    def setup(self, map_path, tmp_dir, mode="keep", solver="PUPPET"):  # W5
        self.R = pp.Rig(map_path, tmp_dir); self.mode = mode; self.pins = {}; self.mem = None; self.hover = None; self.active = None; self.drag = None
        self.pie_joint = None  # V61w (item 2): the joint the open pie menu acts on (stored at the right-click)
        self.filepath = bpy.data.filepath; self.check_due = False; self.notes_open = None  # R54 (finding 4); R55 (item 1): no frame flag / limb cache any more
        self.R.rebind(); self.wp = tuple(a.copy() for a in self.R.joint_world())  # R55 (item 1): the rig as the tool last wrote it (nothing yet: the rig as it is now)
        self.budget_ms = pp.BUDGET_MS_RIGGED if len(getattr(self.R, "_cbones", ()) or ()) > 0 else pp.BUDGET_MS  # M52: the kit's default for this rig (35 ms with constraint driven controls, else 25 ms)
        self.default_budget_ms = self.budget_ms; self.carry_mode = "rigid"; self.release_cap_ms = pp.RELEASE_CAP_MS; self.last_release = None  # M53
        self.tracks = {}; self.holds = {}; self.undo_flag = False; self.edit_note = ""; self.offers = {}; self.wp_frame = bpy.context.scene.frame_current; self.last_bake = None; self.hold_report = [];  # V58 (items 3, 4): holds (per joint: method, signature of the ranges), the sidebar line about a plant that followed an edit, the classified offers, the frame of the last write
        _orig_fc = self.R._fcurves; self.R._fcurves = lambda: [fc for fc in _orig_fc() if not (fc.data_path.startswith('["' + V57.PROP_PREFIX) or ('constraints["' + V57.HOLD_CON) in fc.data_path or '["contact' in fc.data_path)]  # V59 (item 2): the contact keys are not rig controls either  # V57 (B1): the kit counts / lists the rig's curves for its own keying rules; the pin-range properties are not rig controls and must not change them
        self.skin = V57.SkinMap(self.R); self.hover_sec = None; self.hover_fade = {}; self.sec_draw = V57.SectionDraw(); self.sec_err = None; self.fade = V57.TintFade(); self.jfade = V57.TintFade(); self.fade_timer = False  # V58 (item 11); V65 (note 8): jfade = the joint hover, the same class, ease and settings as the section fade (hover_fade is not used any more)  # V57 (A1): mesh sections (weights per joint, BVH, the GPU batches)
        self.tracks = {}; self.contacts = V60.Engine(self); self.contact_pinned = set(); self.contact_msgs = []  # V59 (items 2, 3): the keys are the truth; no stored ranges and no stored plant (core.tracks stays an empty dict: the v5.8 hold code is not in the default flow)
        try: self.holds = (json.loads(bpy.data.objects[self.R.map["armature"]].get(PINS_KEY) or "{}") or {}).get("holds", {}) or {}
        except Exception as e: self.holds = {}; print("puppet holds at start:", repr(e))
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
        R = self.R; S = R.S; self.last_result = None  # V611 (A1): the red 'could not follow' line belongs to the drag before; a pin switch starts a new situation (it stayed on screen after unpinning)
        if self.drag is None: self.check_pins("toggle")  # R55 (item 1): a switch after a change made outside the tool first plants every pin on its joint (a pin placed now would sit next to stale ones)
        if what == "CLEAR_ALL": n = len(self.pins); self.pins = {}; self.tracks = {}; V57.write_keys(self); self.save_pins(); return "cleared everything (%d joints)" % n  # V54 (save_pins)
        if jn is None or jn not in S.idx: return "no joint"
        j = S.idx[jn]
        if what == "CLEAR_JOINT":
            had = self.pins.pop(jn, None); had = had or (jn in self.tracks); self.tracks.pop(jn, None); V57.write_keys(self); self.save_pins(); return "%s: cleared" % short(jn) if had else "%s: nothing to clear" % short(jn)  # V54 (save_pins)
        if S.is_end[j] and what != "PIN_LOC": return "%s is an end point: only PIN location" % short(jn)
        if what in ("PIN_LOC", "PIN_ROT") and self.drag is None:   # RV63 (finding 21): P / O inside a contact do the same as the pie, with Auto key on or off (off: they did nothing and said "use Auto key"; on, the first frame said only "PIN location off"): after the first frame = End contact here, on the first frame = remove it
            kind_c = "loc" if what == "PIN_LOC" else "rot"; f_c, cs_c = self._contacts_here(jn); cs_c = [c_ for c_ in cs_c if c_["kind"] == kind_c]  # RV63 (finding 21)
            if cs_c: return self.end_contact(jn, kind_c) if cs_c[0]["a"] < f_c else self.remove_contact(jn, kind_c, started=True)  # RV63 (finding 21)
        if bpy.context.scene.tool_settings.use_keyframe_insert_auto and what in V60.WHAT_KIND and self.drag is None:   # V60 (items 6, 7): Auto key on: P / O / L / J / U key the property at this frame; the state is what the keys say after the press (a pose that follows cannot turn it on again)
            f_ = bpy.context.scene.frame_current
            if what in ('PIN_LOC', 'PIN_ROT'):
                try: V60.key_seen_pose(self, jn, f_)   # V60b (decision): what you see is what is keyed: the pose seen on the frame of the switch becomes a key pose (EXTREME) on the joint's chain
                except Exception as e: print('puppet key_seen_pose:', repr(e))
            txt_, kinds_, now_ = V60.keyed_toggle(self, jn, what, f_)
            try: V60.apply_frame(self, f_)
            except Exception as e: print("puppet apply_frame:", repr(e))
            self.save_pins()
            if what in ("PIN_LOC", "PIN_ROT"):   # the contact changed by this action is (re)built: the puppet action writes down
                try: self.contact_report = V60.after_action(self, f_, "toggle")
                except Exception as e:
                    import traceback; traceback.print_exc(); self.say("contact write-down failed: %r" % (e,))
            note_ = ""
            if what in ("PIN_LOC", "PIN_ROT") and any(now_):   # V61w (item 4b): a contact that is on and has no end holds to the last key of the rig: the key poses after this frame are overridden by the hold. Say it
                try: note_ = V60.override_note(self, jn, what, f_)
                except Exception as e: print("puppet override note:", repr(e))
            return "%s: %s %s%s" % (short(jn), LABEL[what], "ON" if any(now_) else "off", note_)
        st = self.pins.setdefault(jn, dict(loc=None, rot=None, stop=False, lrot=False))
        rigP = rigD = None
        if what in ("PIN_LOC", "PIN_ROT") and ((what == "PIN_LOC" and st["loc"] is None) or (what == "PIN_ROT" and st["rot"] is None)):
            R.rebind(); rigP, rigD = R.joint_world()  # V54: a pin holds the place where the rig shows the joint now (evaluated rig), not pose.P of the solver / read_pose (forward kinematics of clamped angles: up to 170 mm off on Rigify after an undo or a hand edit). `pose` is no longer used
        if what == "PIN_LOC": st["loc"] = None if st["loc"] is not None else rigP[j].copy(); on = st["loc"] is not None  # V54: was pose.P[j]
        elif what == "PIN_ROT": st["rot"] = None if st["rot"] is not None else rigD[j].copy(); on = st["rot"] is not None  # V54: was pose.W[j]
        if what in ("PIN_LOC", "PIN_ROT"): pass  # R55 (item 1): the pin was captured from the rig as it is now; nothing else to remember
        elif what == "LOCK_STOP": st["stop"] = not st["stop"]; on = st["stop"]
        elif what == "LOCK_ROT": st["lrot"] = not st["lrot"]; on = st["lrot"]
        elif what == "LOCK_JOINT":                                                      # M51: stop + rotation together (DragSession.toggle_lock): both off if both are on, else both on
            on = not (st["stop"] and st["lrot"]); st["stop"] = on; st["lrot"] = on
        else: return "unknown action"
        if st["loc"] is None and st["rot"] is None and not st["stop"] and not st["lrot"]: self.pins.pop(jn, None)
        if bpy.context.scene.tool_settings.use_keyframe_insert_auto and what in ("PIN_LOC", "PIN_ROT"):  # V59 (item 2): Auto key on: P / O keys a CONTACT (0/1 keys of a property on the joint's bone) on this frame; the pin of the frame comes from the keys. Auto key off: timeless pins as before. Locks stay timeless
            t_ = V60.on_toggle(self, jn, what, bpy.context.scene.frame_current, on)
            if t_: self.say(t_)
        self.save_pins()  # V54
        return "%s: %s %s" % (short(jn), LABEL[what], "ON" if on else "off")

    # ---- V61w (item 2): what the pie menu does ------------------------------------------------------------------------------------------------------
    def pie_do(self, jn, what):
        """one pie entry on the joint stored when the pie opened. Pins, locks and clears go through toggle() as the letter keys do; the two contact entries write contact keys directly (never a timeless pin, whatever Auto key says)"""
        if what == "END_CONTACT": return self.end_contact(jn)
        if what == "REMOVE_CONTACT": return self.remove_contact(jn)
        if what in ("KEY_CONTACT_LOC", "KEY_CONTACT_ROT"): return self.key_contact(jn, "loc" if what == "KEY_CONTACT_LOC" else "rot")  # V63 (item 3)
        if what == "REMOVE_JOINT_CONTACTS": return self.remove_joint_contacts(jn)  # V63 (item 3)
        if what == "REMOVE_ALL_CONTACTS": return self.remove_all_contacts()  # V63 (item 3)
        return self.toggle(jn, what)

    def _contacts_here(self, jn):
        f = bpy.context.scene.frame_current
        return f, [c for c in self.contacts.holding() if c["jn"] == jn and c["a"] <= f and (c["b"] is None or f <= c["e"])]

    def end_contact(self, jn, kind=None):  # V61w (item 2); RV63 (finding 20); V66 (item 2)
        """V66 (item 2): the contact(s) of the joint that hold this frame (of one kind, or both) end BEFORE this frame: the off key goes ON this frame f, so f is the first FREE frame, the hold ends at f - 1 and the label reads a-(f-1) (RV63 had put the off key on f + 1, frame f stayed held: moving the tentacle on f fought the hold and
        jumped on f + 1, report A/B of the animator). The pose seen on f when pressing is keyed on f (the held pose: f starts where the hold ended), so the release between f - 1 and f is a cut (constant, like the keys) with no jump. A contact that starts on this frame has nothing to end: use Remove. Works with Auto key off too (it writes contact keys, not a pin)"""
        f, cs = self._contacts_here(jn); cs = [c for c in cs if c["a"] < f and (kind is None or c["kind"] == kind)]
        if not cs:   # V66 (item 2): says why: an off key on this very frame is the plain case
            ended = [c for c in self.contacts.read() if c["jn"] == jn and c["kind"] in ("loc", "rot") and (kind is None or c["kind"] == kind) and c["b"] == f]
            if ended: return "%s: frame %d is already free (the contact is held %s)" % (short(jn), f, contact_numbers(ended[0]))
            return "%s: no contact to end on frame %d" % (short(jn), f)
        try: V60.key_seen_pose(self, jn, f)
        except Exception as e: print('puppet key_seen_pose:', repr(e))
        for c in cs: V60.keyed_toggle(self, jn, "PIN_LOC" if c["kind"] == "loc" else "PIN_ROT", f)   # V66 (item 2): the off key on f (was f + 1)
        try: V60.apply_frame(self, f)
        except Exception as e: print("puppet apply_frame:", repr(e))
        self.save_pins(); self.contact_report = V60.after_action(self, f, "toggle")
        now = [contact_numbers(c) for c in self.contacts.read() if c["jn"] == jn and c["kind"] in {t["kind"] for t in cs} and c["a"] == cs[0]["a"]]
        note = ""
        try:   # V66 (item 2): the release is a cut, then your own keys lead. When the next pose key of the rig is close and far from the place, say what the joint will travel (the animator cannot see it in the hold)
            later = sorted({int(round(k.co.x)) for fc, _ in V57.all_fcurves(self.R.ob) if V60.RE_CH.match(fc.data_path) for k in fc.keyframe_points if k.co.x > f + 0.5})
            if later and later[0] - f <= 3 and cs[0]["kind"] == "loc":
                d_, _w = self.contacts.distance_to_plant(cs[0], [later[0]])
                if d_ > 100.0: note = "   Note: your next pose key (frame %d) is %.0f mm from the place: it travels that in %d frame%s" % (later[0], d_, later[0] - f, "" if later[0] - f == 1 else "s")
        except Exception as e: print("puppet end note:", repr(e))
        return "%s: %s contact now held %s, frame %d is free%s" % (short(jn), "location" if cs[0]["kind"] == "loc" else "rotation", now[0] if now else "?", f, note)   # V66 (item 2): plain words: the range and the first free frame

    def key_contact(self, jn, kind):  # V63 (item 3)
        """Key contact here: the contact of this kind (location or rotation) is keyed ON at this frame, whatever Auto key says (it writes contact keys, never a timeless pin). The pose seen on this frame becomes the held pose, as with P / O and Auto key on"""
        f = bpy.context.scene.frame_current; what = "PIN_LOC" if kind == "loc" else "PIN_ROT"
        if any(c["kind"] == kind for c in self._contacts_here(jn)[1]): return "%s: a %s contact already holds frame %d" % (short(jn), "location" if kind == "loc" else "rotation", f)
        try: V60.key_seen_pose(self, jn, f)
        except Exception as e: print('puppet key_seen_pose:', repr(e))
        V60.keyed_toggle(self, jn, what, f)
        try: V60.apply_frame(self, f)
        except Exception as e: print("puppet apply_frame:", repr(e))
        self.save_pins(); self.contact_report = V60.after_action(self, f, "toggle")
        mine = [c for c in self.contacts.read() if c["jn"] == jn and c["kind"] == kind and c["a"] <= f and (c["b"] is None or f <= c["e"])]
        return "%s: %s contact keyed ON at frame %d%s" % (short(jn), "location" if kind == "loc" else "rotation", f, (" (now " + contact_numbers(mine[0]) + ")") if mine else "")

    def remove_joint_contacts(self, jn):  # V63 (item 3)
        """every contact of this joint, on any frame: their keys go. One undo step (the pie operator)"""
        cs = [c for c in self.contacts.read() if c["jn"] == jn and c["kind"] in ("loc", "rot")]
        if not cs: return "%s: no contact to remove" % short(jn)
        txt = ", ".join("%s %s" % ("location" if c["kind"] == "loc" else "rotation", contact_numbers(c)) for c in cs)
        for c in cs: V60.delete_contact(self, c)
        try: V60.apply_frame(self, bpy.context.scene.frame_current)
        except Exception as e: print("puppet apply_frame:", repr(e))
        self.save_pins(); return "%s: removed %d contact%s (%s)" % (short(jn), len(cs), "" if len(cs) == 1 else "s", txt)

    def remove_all_contacts(self):  # V63 (item 3)
        """every contact of the rig. One undo step (Ctrl+Z brings them all back); the status line says how many and which frames"""
        cs = [c for c in self.contacts.read() if c["kind"] in ("loc", "rot")]
        if not cs: return "no contact in the rig"
        txt = ", ".join("%s %s" % (short(c["jn"]), contact_numbers(c)) for c in cs[:6]) + (", ..." if len(cs) > 6 else "")
        for c in cs: V60.delete_contact(self, c)
        try: V60.apply_frame(self, bpy.context.scene.frame_current)
        except Exception as e: print("puppet apply_frame:", repr(e))
        self.save_pins(); return "removed all %d contacts of the rig (%s). Ctrl+Z puts them back" % (len(cs), txt)

    def remove_contact(self, jn, kind=None, started=False):  # V61w (item 2); RV63 (finding 22)
        """the contact(s) of the joint that hold this frame (of one kind, or both) are removed (their keys go). RV63 (finding 21, 22): the status line says which contact went, and "it started here" when P / O on its first frame did it"""
        f, cs = self._contacts_here(jn); cs = [c for c in cs if kind is None or c["kind"] == kind]  # RV63 (finding 22)
        if not cs: return "%s: no contact on frame %d" % (short(jn), f)
        txt = ", ".join("%s %s" % ("location" if c["kind"] == "loc" else "rotation", contact_numbers(c)) for c in cs)  # RV63 (finding 22)
        for c in cs: V60.delete_contact(self, c)
        try: V60.apply_frame(self, f)
        except Exception as e: print("puppet apply_frame:", repr(e))
        self.save_pins(); return "%s: removed %s (%s)%s" % (short(jn), "the contact" if len(cs) == 1 else "%d contacts" % len(cs), txt, " - it started on this frame" if started else "")  # RV63 (finding 22)

    def refresh_offers(self):  # V58 (item 3)
        """classify (V57.classify) every joint with ranges whose cached answer is missing or was made for other ranges"""
        for jn in list(self.tracks):
            sig = V57.range_sig(self, jn); o = self.offers.get(jn)
            if o is None or o["sig"] != sig: self.offers[jn] = dict(sig=sig, info=V57.classify(self, jn)); self.dirty = True
        for jn in [j for j in self.offers if j not in self.tracks]: self.offers.pop(jn)

    def after_ranges(self, jn):  # V58 (item 3)
        """a range of jn changed (Auto key switch): when the limb is in IK over the whole range the rig's own IK holds it, silently (it only keys the IK control: nothing is added to the rig). Everything else is OFFERED in the sidebar, never added"""
        if jn not in self.tracks or any(r["b"] is None for r in self.tracks[jn]): return  # an open range (no end yet) is not held: the animator has not said where the foot lifts
        h = self.holds.get(jn)
        if h is not None and h["method"] != "IK": return  # a holder or a bake only goes stale (the sidebar offers Refresh)
        if h is None:
            self.refresh_offers(); o = self.offers.get(jn)
            if not (o and o["info"]["kind"] == "ik"): return
            self.holds[jn] = dict(method="IK", sig=None, blend=0)
        rep = V57.apply_all(self, int(bpy.context.window_manager.puppet_w5.hold_blend), 1); self.hold_report = [m for _, m in rep["per"].values()]; self.say(self.hold_report[-1] if self.hold_report else "")

    def recapture_pins(self, pose=None):  # W5, V54 (from the evaluated rig; `pose` is ignored)
        """R55 (item 1): plant every pin on its joint as the rig is evaluated now, and remember that as what the tool wrote (also used by Reset pose)"""
        R = self.R; S = R.S; R.rebind(); P, D = R.joint_world()
        for jn, st in self.pins.items():
            j = S.idx[jn]
            if st["loc"] is not None: st["loc"] = P[j].copy()  # V54: was pose.P[j]
            if st["rot"] is not None: st["rot"] = D[j].copy()  # V54: was pose.W[j]
        self.wp = (P.copy(), D.copy()); self.save_pins()

    # ---- V54: pins travel with undo --------------------------------------------------------------------------------------------------------------------
    def save_pins(self):  # V54
        """write the pins and locks (and each pin's captured place) as JSON into an ID property of the armature object: Blender's undo system snapshots it with the pose"""
        if not self.ready or self.R is None: return
        try:
            ob = bpy.data.objects[self.R.map["armature"]]
            pins = {jn: dict(loc=None if st["loc"] is None else [float(x) for x in st["loc"]], rot=None if st["rot"] is None else np.asarray(st["rot"], float).tolist(),
                             stop=bool(st["stop"]), lrot=bool(st["lrot"])) for jn, st in self.pins.items()}
            wp = None if self.wp is None else dict(P=np.round(self.wp[0], 9).tolist(), D=np.round(self.wp[1], 9).tolist())  # R55 (item 1): what the tool last wrote travels with the pins, so after an undo / redo / file load the pins and "what the rig should look like" belong to the same undo step
            ob[PINS_KEY] = json.dumps(dict(pins=pins, wp=wp, holds=self.holds, wpf=int(self.wp_frame)))  # V58 (items 3, 4): holds and the frame the tool last wrote at travel with the pins  # V57 (B1): the frame ranges travel with the pins (undo, file)
        except Exception as e: print("puppet save_pins:", repr(e))

    def load_pins(self):  # V54
        """read the pins back from the armature object (after an undo / redo): the state the undo step was made in. No property: no pins"""
        try:
            ob = bpy.data.objects[self.R.map["armature"]]; txt = ob.get(PINS_KEY) or ob.get(PINS_KEY_OLD); d = json.loads(txt) if txt else {}  # V57: a file saved by v5.6 has its pins under the old key
        except Exception as e: print("puppet load_pins:", repr(e)); return
        self.tracks = {}; self.contacts._cl_key = None  # V59 (item 3): contacts come from the keys, not from the pin text
        self.holds = (d.get("holds") or {}) if "pins" in d else {}; wpf_ = int(d.get("wpf", bpy.context.scene.frame_current)) if "pins" in d else bpy.context.scene.frame_current  # V58 (items 3, 4)
        wp = d.get("wp") if "pins" in d else None; d = d.get("pins", {}) if "pins" in d else {}  # R55 (item 1): {"pins": ..., "wp": ...}
        self.wp = None if not wp else (np.array(wp["P"], float), np.array(wp["D"], float)); self.wp_frame = wpf_  # V58 (item 4)
        S = self.R.S; pins = {}
        for jn, v in d.items():
            if jn not in S.idx: continue
            pins[jn] = dict(loc=None if v["loc"] is None else np.array(v["loc"], float), rot=None if v["rot"] is None else np.array(v["rot"], float), stop=bool(v["stop"]), lrot=bool(v["lrot"]))
        self.pins = pins

    def apply_default_pins(self):  # R54 (finding 8)
        """pin (location) every joint of the map's pins.default parts that has no pin yet, from the rig as it is now. Returns the sorted joint names that carry a pin"""
        R = self.R
        for pid in R.map["pins"]["default"]:
            for jn in R.map["pins"]["parts"][pid]:
                if jn in R.S.idx and (self.pins.get(jn) or {}).get("loc") is None: self.toggle(jn, "PIN_LOC")
        return sorted(self.pins)

    def rig_diff(self, P, D):  # R55 (item 1)
        """(largest joint distance in mm, largest orientation matrix entry difference) between the evaluated rig and what the tool last wrote; (inf, inf) when nothing was written yet"""
        wp = self.wp
        if wp is None or wp[0].shape != P.shape or wp[1].shape != D.shape: return float("inf"), float("inf")
        return float(np.linalg.norm(wp[0] - P, axis=1).max()) / self.R.K * 1e3, float(np.abs(wp[1] - D).max())

    def check_pins(self, reason):  # R55 (item 1)
        """ONE rule, run at every press, when the tool is chosen again, after undo / redo, after a frame change and before a pin / lock switch: pins and locks only hold while the Puppet Pose tool is used. If the evaluated rig is not what the tool last wrote
        (a hand edit of any control or of the object, an undo of such an edit, a frame change of an animated rig, a file load) every pin is planted again on its joint's current position / orientation: nothing is held "away", nothing is pulled back.
        An undo / redo of the tool's own drag restores the pins together with the pose (the written state is stored with the pins), so it does not trigger this. Returns dict(replanted, n)"""
        R = self.R; S = R.S; R.rebind(); R.vl.update(); self.check_due = False
        try: V60.apply_frame(self)  # V59 (item 3): the contact keys say when a joint is held; the plant is derived from the user keys on the first frame (no stored place)
        except Exception as e: print("puppet contacts:", repr(e))
        P, D = R.joint_world()
        out = dict(reason=reason, replanted=False, n=0)
        dmm, drot = self.rig_diff(P, D); out.update(diff_mm=dmm, diff_rot=drot)
        if dmm > TOL_MM or drot > TOL_ROT:
            n = 0; fnow = bpy.context.scene.frame_current; edit = (self.wp_frame == fnow) and not self.undo_flag; followed = []  # V58 (item 4): an outside edit = the rig differs from what the tool wrote while the frame is the same (a frame change never moves a plant; neither does an undo, which brings the plant back together with the pose)
            for jn, st in self.pins.items():
                j = S.idx.get(jn)
                if j is None: continue
                if jn in self.contact_pinned: continue  # V59 (item 3): a contact's pin holds the plant derived from the keys, it is never planted on the joint again, and an edit of the pose needs no 'follow' rule: the plant is read from the keys
                if st["loc"] is not None: st["loc"] = P[j].copy(); n += 1
                if st["rot"] is not None: st["rot"] = D[j].copy()
            self.wp = (P.copy(), D.copy()); self.save_pins(); out.update(replanted=True, n=n, followed=followed); self.dirty = True
            if followed:
                self.edit_note = "the plant of %s was moved to follow your edit (Ctrl+Z puts it back)" % ", ".join(followed); self.say(self.edit_note); self.push_undo("Puppet: plant follows your edit")  # V58 (item 4): one sidebar line, one undo step
            if n: self.say("the rig changed outside the tool: %d pin%s planted again where the joint%s %s now" % (n, "s" if n > 1 else "", "s" if n > 1 else "", "are" if n > 1 else "is"))
        elif self.wp_frame != bpy.context.scene.frame_current: self.wp_frame = bpy.context.scene.frame_current   # V58 (item 4): the frame moved and the rig is what the tool wrote (a static pose): remember the new frame
        self.undo_flag = False
        self.last_check = out; return out

    def say(self, text): self.msg = text; self.msg_t = time.perf_counter()  # W5

    def push_undo(self, msg):  # V58 (item 4): an undo step made by the tool itself (a plant that followed an edit); from a timer there may be no window context: then a moment later
        try: bpy.ops.ed.undo_push(message=msg)
        except Exception: _push_later(msg)

    # ---- a drag ------------------------------------------------------------------------------------------------------------------------------------
    def begin_drag(self, jd, surf=None):  # W5; V57 (A2): surf = surface drag spec (see Drag)
        self.check_pins("press")  # R54 (finding 3): never start a drag with an unseen gap between a pin and its joint
        self.holders_muted = IKM.mute_holders(self, True) > 0  # V60 (item 3): the tool's own IK constraints  # V58 (item 12c): the holder constraints are switched off while the tool drags (they would pull against the puppet); end_drag switches them on
        if getattr(self, "resync", False): self.resync = False; self.mem = None; self.set_solver(self.solver_name); self.R.rebind(); self.R.clear_base(); self.R.vl.update()   # V611 (A1): recovery path: the last drag could not be followed, so the solver and the kit's relative-write base start again from the rig
        pose, items, controls, key, from_mem = self.get_pose()
        self.drag = Drag(self, jd, pose, items, controls, key, from_mem, surf); self.solved = 0; self.events = 0; self.last_result = None; return self.drag

    def end_drag(self):  # W5
        self.drag = None; self.dirty = True
        pp.SP.PIN_SCALE.clear(); pp.SP.ROT_SCALE.clear()  # RV63 (finding 11): the helper weights of a Ctrl / Alt drag end with the drag
        if getattr(self, "holders_muted", False):  # V58 (item 12c): the holders work again; what the tool wrote is the rig as it evaluates now (the foot goes back to its plant), so the next check sees no outside edit
            self.holders_muted = False; IKM.mute_holders(self, False); self.R.rebind(); self.R.vl.update(); self.wp = tuple(a.copy() for a in self.R.joint_world()); self.save_pins()

    def pick(self, region, rv3d, mx, my, radius, P=None, skip=None):  # W5, M51 (skip: a joint that is not offered, the dragged one)
        P = self.joint_positions() if P is None else P; best, bd = None, radius; m = Vector((mx, my))
        for j in range(self.R.S.N):
            if j == skip: continue
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(P[j]))
            if p2 is None: continue
            d = (p2 - m).length
            if d < bd: best, bd = j, d
        return best

    def skin_hit(self, region, rv3d, mx, my):  # V57 (A1, A2)
        """the evaluated character mesh under the mouse: dict(joint, hit, w, normal, view, ...) or None. The ray is cast against the mesh as the depsgraph shows it now (deformed by the pose)"""
        o = view3d_utils.region_2d_to_origin_3d(region, rv3d, (mx, my)); v = view3d_utils.region_2d_to_vector_3d(region, rv3d, (mx, my))
        return self.skin_ray(np.array(o), np.array(v))

    def skin_ray(self, o, v):  # V57 (A1, A2): the same with a ray given directly (the headless tests emulate the mouse with it)
        hit = self.skin.pick(o, v)
        if hit is not None: hit["view"] = np.asarray(v, float) / np.linalg.norm(v)
        return hit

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
        C = CORE; Pw = context.window_manager.puppet_w5; sc = max(0.8, context.preferences.system.ui_scale); mx, my = event.mouse_region_x, event.mouse_region_y; region, rv3d = context.region, context.region_data
        j = C.pick(region, rv3d, mx, my, DOT_PX * sc if Pw.surface_drag else HOVER_PX)  # V57 (A2): with "Drag by surface" only the dot itself counts as "on the joint", the rest of the skin is a section
        sec = None
        if j is None and (Pw.highlight_sections or Pw.surface_drag):  # V57 (A1): the skin under the mouse: which joint's section is it
            try:
                hit = C.skin_hit(region, rv3d, mx, my); sec = hit["joint"] if hit is not None else None
            except Exception as e:
                if C.sec_err != repr(e): C.sec_err = repr(e); print("puppet skin pick error:", repr(e))
            if sec is None: j = C.pick(region, rv3d, mx, my, HOVER_PX)  # no skin under the mouse: the old hover radius
        jn = C.R.S.names[j] if j is not None else None
        if jn != C.hover or sec != C.hover_sec:
            C.hover = jn; C.hover_sec = sec
            if gizmos_visible(Pw): _fade_timer_start_later()  # V65 (note 9): master off / opacity 0: no fade timer
            if jn: C.active = jn
            elif sec is not None: C.active = C.R.S.names[sec]  # V57 (A1): the sidebar shows the section's joint
            if gizmos_visible(Pw): context.area.tag_redraw()  # V65 (note 9): master off / opacity 0: no redraw request (the sidebar's "Joint:" line still follows at its own redraw)
            else:
                for r_ in context.area.regions:
                    if r_.type == 'UI': r_.tag_redraw()  # RV65 (finding 9): hidden gizmos: the 3D view stays quiet, but the sidebar's "Joint:" line keeps following the mouse (it froze)
        if not C.status_set:
            context.workspace.status_text_set(TITLE + ":  " + hint_text(context) + ("" if gizmos_visible(Pw) else "   (puppet gizmos hidden: Overlays > Puppet)")); C.status_set = True  # V64 (item 1): hint follows the Right-click setting; RV65 (finding 9): with hidden gizmos the tool still works, so the status bar says why nothing shows
        return {'PASS_THROUGH'}


class PUPPET_OT_drag(bpy.types.Operator):  # W5
    bl_idname = "puppet.drag"; bl_label = "Puppet drag"; bl_description = "Drag the nearest puppet joint in the view plane"; bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    @classmethod
    def poll(cls, context): return usable(context)

    def invoke(self, context, event):
        import v611_gestures as G_; g_ = G_.gesture_of_event(event)   # V611 (H2): a gesture the active keymap uses for navigation (Alt + left button with Emulate 3 Button Mouse or on Industry Compatible, ...) is not taken: the event goes on to the viewport
        if g_ in ("rotate", "twist") and not G_.is_live(g_): return {'PASS_THROUGH'}
        C = CORE; R = C.R; region, rv3d = context.region, context.region_data; Pw = context.window_manager.puppet_w5; sc = max(0.8, context.preferences.system.ui_scale)
        P = C.joint_positions(); mx, my = event.mouse_region_x, event.mouse_region_y
        self.ctrl = bool(event.ctrl); self.alt = bool(event.alt) or getattr(context.window_manager, "facegrab_mode", "") == 'TWIST'; self.r_down = False;  # V58 (item 10): the modifier state comes from the press event itself (held BEFORE the press)
        self.mode_now = None; surf = None
        j = C.pick(region, rv3d, mx, my, DOT_PX * sc if Pw.surface_drag else PICK_PX, P)  # V57 (A2): a press right on a dot is a joint drag
        if j is not None and Pw.surface_drag and (self.ctrl or self.alt):  # V61w (item 4c): Ctrl (rotate) and Alt (twist) also work on a joint dot: the press counts as a touch of the section that starts at that joint (the bone turns about the dot). An end joint or a joint whose section is a plain pull stays a joint drag
            mode0 = "twist" if self.alt else "trackball"; mc_ = V57.main_child(R.S, j); hitp = np.asarray(P[j], float) if mc_ is None else 0.5 * (np.asarray(P[j], float) + np.asarray(P[mc_], float)); plan = V57.plan_surface(R.S, P, j, hitp, mode0, grab_ok=True)  # V61w (item 4c): the touched point is the middle of the bone that starts at the dot (a turn about the pivot itself has no lever)
            if plan["kind"] == "rot": surf = dict(J=j, hit=hitp, view=np.array(rv3d.view_rotation @ Vector((0, 0, -1))), eye=eye_of(rv3d), plan=plan, mode=mode0); j = plan["dj"]  # V61w (item 4c); V63 (item 1): eye
        if j is None and Pw.surface_drag:  # V57 (A2): a press on the skin drags the section of the joint by the touched point
            try: hit = C.skin_hit(region, rv3d, mx, my)
            except Exception as e: hit = None; print("puppet skin pick error:", repr(e))
            if hit is not None and hit["joint"] is not None:
                mode0 = "twist" if self.alt else ("trackball" if (self.ctrl or Pw.rotate_section) else "auto")  # V58 (items 9, 10): no modifier = PULL (kit grab point), Ctrl = rotate the section, Alt = twist; Shift reserved
                plan = V57.plan_surface(R.S, P, hit["joint"], hit["hit"], mode0, grab_ok=True); j = plan["dj"]  # V61w (item 1): the assignment j = plan["dj"] sat inside the comment since v5.8, so j stayed None for every press on the skin and the next line cancelled the drag (v5.7 had it as code)  # V58 (item 1)
                surf = dict(J=hit["joint"], hit=hit["hit"], view=np.array(rv3d.view_rotation @ Vector((0, 0, -1))), eye=eye_of(rv3d), plan=plan, mode=mode0)  # V63 (item 1): eye  # V58 (item 1): mode0 decides the session's configuration (grab point or stop-gap)
            else: j = C.pick(region, rv3d, mx, my, PICK_PX, P)
        if j is None: return {'CANCELLED'}                 # a press far from the character does nothing (and does not select)
        C.active = R.S.names[surf["J"] if surf else j]; C.hover = None if surf else C.active; C.hover_sec = None
        self.d = C.begin_drag(j, surf=surf); d = self.d; self.surface = d.surf is not None
        view_dir = rv3d.view_rotation @ Vector((0, 0, -1))
        pj = R.to_world(d.pose0.P[j]); self.pj = np.array(pj)            # M51: scene units through the kit
        if self.surface: pj = np.array(surf["hit"]); self.pj = pj.copy(); self.off_solver = R.to_world(d.offP[surf["J"]])  # V57 (A2): the drag plane goes through the touched point, the target is in the solver's frame
        self.plane_co = Vector(pj); self.plane_no = view_dir
        t0 = ray_world(region, rv3d, mx, my, self.plane_co, self.plane_no)
        self.offset = (pj - t0) if t0 is not None else np.zeros(3)
        if self.surface and t0 is not None:  # RV63 (finding 13): the dead zone of the Ctrl / Alt rotate is ROT_DEAD_PX screen pixels (x UI scale), measured on the drag plane here; v6.3 had 0.025 character heights, which is 68 px at 4x zoom
            t1 = ray_world(region, rv3d, mx + V57.ROT_DEAD_PX * sc, my, self.plane_co, self.plane_no)  # RV63 (finding 13)
            if t1 is not None and V57.ROT_DEAD_PX > 0: d.surf.dead = float(np.linalg.norm(np.asarray(t1) - np.asarray(t0)))  # RV63 (finding 13)
            self.dead0 = d.surf.dead   # V611 (S6): the plain-mouse dead zone; _vmouse scales it by the Fine factor
        self.rm = (mx, my); self.vm = [float(mx), float(my)]; self.shift = bool(event.shift)   # V611 (G1): raw mouse and the 'virtual' mouse that Fine slows down (see _vmouse); Shift state read from the events (the face layer does not see them during a body drag)
        self.latest = (mx, my); self.pending = False; self.last_end = 0.0; self.last_start = 0.0; self.timer = context.window_manager.event_timer_add(0.008, window=context.window); C.settling = False  # M52: the same timer (8 ms) also drives settle(): a tick settles once QUIET_S has passed since the last call, so settle() runs about every 30 ms while the mouse is still
        context.workspace.status_text_set(DRAG_HINT if not self.surface else surf_hint())  # M51; V57 (A3); V611 (U1): the soft limit strength is no longer on the status line (no slider, no wheel)
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw(); return {'RUNNING_MODAL'}

    def _process(self, context):
        C = CORE; d = self.d; region, rv3d = context.region, context.region_data
        hit = ray_world(region, rv3d, self.latest[0], self.latest[1], self.plane_co, self.plane_no); self.pending = False
        if hit is None: return
        tgt = hit + self.offset if not self.surface else hit; self._last_solved = self.latest      # M51: scene units, no K here
        far = float(np.linalg.norm(tgt - self.pj)); lim = 2.5 * C.R.height_world        # M51: a ray that meets the drag plane at a grazing angle gives a target far away; the kit would follow it in many small steps (measured: 12 s for 18 m)
        if far > lim: tgt = self.pj + (tgt - self.pj) * (lim / far)
        d.target_draw = tgt; d.ev_idx = C.events  # M53: number of the newest mouse event (the one whose target this step solves)
        self.last_start = time.perf_counter()  # M52
        if self.surface:  # V57 (A2, A3): the one function behind the surface drag decides what the kit is told
            mode = "twist" if self.alt else ("trackball" if (self.ctrl or self.r_down or context.window_manager.puppet_w5.rotate_section) else "auto")  # V58 (item 9)
            if mode != self.mode_now: self.mode_now = mode; C.surf_mode = mode
            d.surface_move(tgt + self.off_solver, mode); d.target_draw_rig = tgt
        else: d.move(tgt)
        C.solved += 1; self.last_end = time.perf_counter(); d.last_mouse = self.last_start; C.settling = d.pending; context.area.tag_redraw()  # M52: one step() per coalesced mouse move; pending: the timer finishes the way to the target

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

    def _vmouse(self, event):
        """V611 (G1): Fine on body drags. The solver follows a virtual mouse that moves by 0.25 of the real travel while Fine is on (Shift held, or the header toggle) and by 1.0 otherwise; switching only changes the factor of the travel to come, so there is no jump. Same factor as face drags (face_grab.drag_to: 0.25)."""
        fg_ = sys.modules.get("face_grab"); S_ = fg_.FACEGRAB_OT_run.S if fg_ is not None else {}; wm_ = bpy.context.window_manager
        base = S_.get("held_fine") if S_.get("held_fine") is not None else wm_.facegrab_fine   # held_fine = the toggle's value before Shift lit it (the face layer lights it only outside body drags)
        k = 0.25 if (self.shift or base) else 1.0; raw = (event.mouse_region_x, event.mouse_region_y)
        if self.surface and getattr(self, "dead0", None) is not None: self.d.surf.dead = self.dead0 * k   # V611 (S6): the Ctrl / Alt dead zone is measured on this virtual mouse, so it shrinks with it: the same RAW travel leaves it as without Fine (it was 4 x as long: the first 68 px of a Fine rotate did nothing)
        self.vm[0] += (raw[0] - self.rm[0]) * k; self.vm[1] += (raw[1] - self.rm[1]) * k; self.rm = raw
        return (self.vm[0], self.vm[1])

    def modal(self, context, event):
        C = CORE; d = self.d
        if self.surface and event.type in {'LEFT_CTRL', 'RIGHT_CTRL', 'LEFT_ALT', 'RIGHT_ALT', 'R'} and event.value in {'PRESS', 'RELEASE'}:  # V57 (A3): Ctrl = twist only, R = trackball, both while the button is held; the target is solved again at once
            if event.type == 'R': self.r_down = (event.value == 'PRESS')
            elif event.type in {'LEFT_ALT', 'RIGHT_ALT'}: self.alt = (event.value == 'PRESS')
            else: self.ctrl = (event.value == 'PRESS')
            self.pending = True; context.area.tag_redraw(); return {'RUNNING_MODAL'}
        if event.type == 'MOUSEMOVE':
            if self.surface: self.ctrl = bool(event.ctrl); self.alt = bool(event.alt) or getattr(context.window_manager, "facegrab_mode", "") == 'TWIST'  # V57 (A3); V58 (item 10): read at every mouse move too
            C.events += 1; self.shift = bool(event.shift); self.latest = self._vmouse(event); self.pending = True   # V611 (G1): Fine = a quarter of the travel, as on face drags
            # coalescing: only the newest position is ever solved. A move that arrives right after a solve waits for the timer; moves that piled up meanwhile are dropped
            if time.perf_counter() - self.last_end > 0.004: self._process(context)
            return {'RUNNING_MODAL'}
        if event.type == 'TIMER':
            if self.pending: self._process(context)  # a new mouse position has priority: it becomes the next step() target
            elif time.perf_counter() - self.last_start >= QUIET_S:  # M52, M53: the mouse is still
                if d.pending: self._settle(context)  # M52: the pose is not yet at the target (or a pin is fading out): settle() once
                elif not d.is_tight and time.perf_counter() - d.last_mouse >= QUIET_S: self._polish(context)  # M53: the loose pose is not the final one: tight solve, never while the mouse moves
            return {'RUNNING_MODAL'}
        if event.type in {'LEFT_SHIFT', 'RIGHT_SHIFT'} and event.value in {'PRESS', 'RELEASE'}:   # V611 (G1): Shift pressed or released mid-drag only changes the factor of the NEXT mouse travel (the virtual mouse keeps its place: no jump)
            self.shift = event.value == 'PRESS'; return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self.latest = self._vmouse(event)   # V611 (G1): the release position goes through the same factor
            if self.pending or self.latest != getattr(self, "_last_solved", None): self._process(context)
            d.finish(bool(context.scene.tool_settings.use_keyframe_insert_auto), context.scene.frame_current)
            self._end(context); return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            d.cancel(); self._end(context); return {'CANCELLED'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:   # V611 (G2): the wheel no longer sets the soft limit strength (it was swallowed during a drag). Plain wheel = navigation: passed on, and the target is solved again because the view moved under the still mouse. Ctrl + wheel is the level, which must not change mid-drag: swallowed, does nothing
            if event.ctrl and not event.alt: return {'RUNNING_MODAL'}
            self.pending = True; return {'PASS_THROUGH'}
        if event.type == 'MIDDLEMOUSE': return {'PASS_THROUGH'}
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
            Pw = context.window_manager.puppet_w5; sc = max(0.8, context.preferences.system.ui_scale); mx, my = event.mouse_region_x, event.mouse_region_y
            j = C.pick(context.region, context.region_data, mx, my, DOT_PX * sc if Pw.surface_drag else KEY_PX)
            if j is None and Pw.surface_drag:  # V57 (A1): the keys also work on the section under the mouse (the one that is tinted)
                try:
                    hit = C.skin_hit(context.region, context.region_data, mx, my); j = hit["joint"] if hit is not None else None
                except Exception as e: print("puppet skin pick error:", repr(e))
            if j is None: j = C.pick(context.region, context.region_data, mx, my, KEY_PX)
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


HOLD_METHODS = [("HOLDER", "Add a holder", "Keeps it in place with a few keys. Adds one constraint and one target to the rig"), ("BAKE", "Bake", "Keeps the rig untouched. Writes a key on every frame"), ("IK", "Rig IK", "The rig's own IK control"), ("REFRESH", "Refresh", "Make the hold again with the same method")]  # V58 (item 3)


def _hold_run(context, op, joint, method):  # V58 (item 3)
    C = CORE; P = context.window_manager.puppet_w5; wm = context.window_manager
    if joint not in C.tracks: op.report({'WARNING'}, "this joint has no frame range"); return {'CANCELLED'}
    if method != "REFRESH": C.holds[joint] = dict(method=method, sig=None, blend=0)
    elif joint not in C.holds: return {'CANCELLED'}
    wm.progress_begin(0, 100)
    def prog(i, n):  # the status bar shows the progress of the solve (no Esc: the operator runs in one go)
        try: wm.progress_update(int(100 * i / max(n, 1))); context.workspace.status_text_set("Puppet hold: solving frame %d of %d" % (i + 1, n))
        except Exception: pass
        return True
    try: rep = V57.apply_all(C, int(P.hold_blend), 1, progress=prog)
    finally:
        wm.progress_end()
        try: context.workspace.status_text_set(None)
        except Exception: pass
    C.hold_report = [m for _, m in rep["per"].values()]; C.last_bake = rep["bake"] or rep["endkeys"]; C.offers = {}; C.say("; ".join(C.hold_report)[:200]); op.report({'INFO'}, "; ".join(C.hold_report))
    for w in wm.windows:
        for a in w.screen.areas: a.tag_redraw()
    return {'FINISHED'}


class PUPPET_OT_hold(bpy.types.Operator):  # V58 (item 3)
    bl_idname = "puppet.hold"; bl_label = "Hold a pin over its range"; bl_description = "Hold the pin of one joint over its frame range while the animation plays"; bl_options = {'REGISTER', 'UNDO'}
    joint: bpy.props.StringProperty(default=""); method: bpy.props.EnumProperty(items=HOLD_METHODS, default="HOLDER")

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context): return _hold_run(context, self, self.joint, self.method)


class PUPPET_OT_hold_remove(bpy.types.Operator):  # V58 (item 3)
    bl_idname = "puppet.hold_remove"; bl_label = "Remove the hold"; bl_description = "Take back exactly what the hold added (keys, constraint, target); the rig is as before"; bl_options = {'REGISTER', 'UNDO'}
    joint: bpy.props.StringProperty(default="")

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context):
        C = CORE; P = context.window_manager.puppet_w5
        if self.joint: C.holds.pop(self.joint, None)
        else: C.holds = {}
        rep = V57.apply_all(C, int(P.hold_blend), 1); C.hold_report = [m for _, m in rep["per"].values()]; C.offers = {}; C.check_due = True
        k = rep["removed"].get("kept_edited", 0); msg = "gone back to before the hold" + ("; kept %d keys you added or edited: %s" % (k, ", ".join("%s@%d" % (a_.split('"')[1] + "." + a_.split(".")[-1].split("|")[0], f_) for a_, f_ in rep["removed"]["kept_list"][:4])) if k else "")
        C.edit_note = msg; C.say(msg)
        for w in context.window_manager.windows:
            for a in w.screen.areas: a.tag_redraw()
        return {'FINISHED'}


class PUPPET_OT_contact_delete(bpy.types.Operator):  # V59 (item 7)
    bl_idname = "puppet.contact_delete"; bl_label = "Delete the contact"; bl_description = "Delete this contact's keys. Its in-between keys go at the next refresh; your own keys stay"; bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}
    joint: bpy.props.StringProperty(default=""); kind: bpy.props.StringProperty(default="loc"); start: bpy.props.IntProperty(default=0)

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context):
        C = CORE
        for c in C.contacts.cache_list():
            if c["jn"] == self.joint and c["kind"] == self.kind and c["a"] == self.start: V60.delete_contact(C, c); break  # V60: a puppet action: its keys and what the tool built for it go
        return {'FINISHED'}


class PUPPET_OT_bake(bpy.types.Operator):  # V61w (item 3)
    bl_idname = "puppet.bake"; bl_label = "Bake holds to the rig"; bl_description = "Needed before export, or before opening the file in plain Blender: writes the holds the puppet solves live into an NLA layer on the rig (your own keys are not changed). Runs in small steps with a progress meter; Esc cancels"; bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def invoke(self, context, event):
        import puppet_v61_live as LIVE
        ok, txt = LIVE.bake_start(CORE, "button")
        if not ok: self.report({'WARNING'}, txt); return {'CANCELLED'}
        self.timer = context.window_manager.event_timer_add(0.1, window=context.window); context.window_manager.modal_handler_add(self); return {'RUNNING_MODAL'}

    def modal(self, context, event):
        import puppet_v61_live as LIVE
        if event.type == 'ESC' and event.value == 'PRESS': LIVE.bake_cancel(CORE); return {'RUNNING_MODAL'}
        b = LIVE.S["bake"]
        if event.type == 'TIMER':
            for a in context.screen.areas: a.tag_redraw()
            if not (b and b.get("running")):
                context.window_manager.event_timer_remove(self.timer); done = bool(b and b.get("done")); self.report({'INFO'} if done else {'WARNING'}, LIVE.state_text(CORE)[1] if done else "Bake cancelled"); return {'FINISHED'}
        return {'PASS_THROUGH'}


class PUPPET_OT_bake_remove(bpy.types.Operator):  # V61w (item 3)
    bl_idname = "puppet.bake_remove"; bl_label = "Remove bake"; bl_description = "Take the baked layer off the rig (the action's blend type goes back to what it was). Your keys are not touched; the Live holds keep working"; bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context):
        import puppet_v61_live as LIVE
        self.report({'INFO'}, LIVE.remove_bake(CORE)); return {'FINISHED'}


class PUPPET_OT_contacts_merge(bpy.types.Operator):  # V60b (L4)
    bl_idname = "puppet.contacts_merge"; bl_label = "Merge contacts into my keys"; bl_description = "Bake the held result into your own action with few keys (reduced, tolerance in the sidebar) and remove the layer, e.g. before an export"; bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context):
        import puppet_v60_layer as LAY
        r = LAY.merge(CORE); self.report({'INFO'}, "merged %s contacts, %s keys" % (r.get("merged"), r.get("keys"))); return {'FINISHED'}


class PUPPET_OT_range(bpy.types.Operator):  # V57 (B1)
    bl_idname = "puppet.range"; bl_label = "Pin range"; bl_description = "Change a range of a pin: set its start or end to the current frame, or remove it"; bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}
    joint: bpy.props.StringProperty(default=""); index: bpy.props.IntProperty(default=0); what: bpy.props.EnumProperty(items=[("START", "Start", ""), ("END", "End", ""), ("REMOVE", "Remove", "")], default="START")

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context):
        C = CORE; f = context.scene.frame_current; rs = C.tracks.get(self.joint)
        if not rs or self.index >= len(rs): return {'CANCELLED'}
        r = rs[self.index]
        if self.what == "REMOVE": rs.pop(self.index)
        elif self.what == "START": r["a"] = int(min(f, r["b"] if r["b"] is not None else f))
        else: r["b"] = int(max(f, r["a"]))
        if not rs: C.tracks.pop(self.joint, None)
        V57.write_keys(C); V57.apply_frame(C); C.dirty = True; C.save_pins()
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

    # V611 (U1) not in the UI: kept at its default so the behaviour stays and tests can still set it (the lead dropped it from every surface, 2026-12-19)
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

    # V611 (U1) not in the UI: kept at its default so the behaviour stays and tests can still set it (the lead dropped it from every surface, 2026-12-19)
    budget_ms: bpy.props.FloatProperty(name="Step budget (ms)", description="Solve time of one mouse move, in ms. Kit default 25 ms (35 ms for a rig with constraint driven controls). Less: the pose follows in more small frames; more: bigger jumps per frame",
                                       min=5.0, max=100.0, step=100, precision=0, get=_get_budget, set=_set_budget)  # M52
    # V611 (U1) not in the UI: kept at its default so the behaviour stays and tests can still set it (the lead dropped it from every surface, 2026-12-19)
    carry_mode: bpy.props.EnumProperty(name="Free arm when hips move", items=[(k, lab, tip, i) for i, (k, lab, tip) in enumerate(CARRY_CHOICES)], get=_get_carry, set=_set_carry)  # M53: replaces the M52 checkbox "Arms ride with the chest"
    # V611 (U1) not in the UI: kept at its default so the behaviour stays and tests can still set it (the lead dropped it from every surface, 2026-12-19)
    release_cap_ms: bpy.props.FloatProperty(name="Release cap (ms)", description="Longest time the final tight solve may take when the button is released, in ms (kit default 250 ms). When it is used up the best pose so far is written and the overlay says so",
                                            min=50.0, max=2000.0, step=1000, precision=0, get=_get_cap, set=_set_cap)  # M53
    def _get_notes_open(self): return bool(CORE.notes_open) if CORE.notes_open is not None else len(_wrap(CORE.notes, 38)) <= NOTES_OPEN_MAX  # R55 (item 3): until the animator clicks it, open only for short notes

    def _set_notes_open(self, v): CORE.notes_open = bool(v)  # R55 (item 3)

    notes_open: bpy.props.BoolProperty(name="Show the notes", description="Unfold or fold the notes of the launch file", get=_get_notes_open, set=_set_notes_open)  # R55 (item 3)
    highlight_sections: bpy.props.BoolProperty(name="Highlight sections", description="Tint the mesh section of the joint under the mouse (fading at the borders by skin weight); sections that are held by a pin (orange) or a lock (blue) keep a faint tint", default=True)  # V57 (A4); V65 (note 9): shown in Overlays > Puppet
    surface_drag: bpy.props.BoolProperty(name="Drag by surface", description="A press on the skin drags the section by the point you touched (the bone turns: swing and twist). Off: only the joint dots can be dragged, as before", default=True)  # V57 (A4)
    rotate_section: bpy.props.BoolProperty(name="Rotate section", description="A skin drag turns the section about its joint like a trackball, whatever point was touched (the same as holding Ctrl or R). Hold Alt for a pure twist about the bone", default=False)  # V57 (A3, A4)
    fade_in_ms: bpy.props.IntProperty(name="Fade in (ms)", description="The hover highlight (the joint and its skin section) fades in over this time (0: at once)", default=150, min=0, max=1000)  # V58 (item 11); V65 (note 8): ONE pair for the joint and the section, default 120 -> 150 ms
    fade_out_ms: bpy.props.IntProperty(name="Fade out (ms)", description="The hover highlight (the joint and its skin section) fades out over this time (0: at once)", default=220, min=0, max=1000)  # V58 (item 11); V65 (note 8): default 180 -> 220 ms
    # V611 (U1) not in the UI: kept at its default so the behaviour stays and tests can still set it (the lead dropped it from every surface, 2026-12-19)
    vertex_budget: bpy.props.IntProperty(name="Vertex budget", description="Meshes with more vertices than this get no section tint (it would slow the drag down): only the bone segment of the section is highlighted", default=60000, min=1000, max=2000000, step=1000)  # V58 (item 7)
    tint_strength: bpy.props.FloatProperty(name="Tint strength", description="How strong the section tint is drawn", min=0.0, max=1.0, default=0.6)  # V57 (A4)
    hold_blend: bpy.props.IntProperty(name="Blend in / out (frames)", description="A hold fades in this many frames before its range and out this many frames after it, so the foot does not jump when the range starts or ends (0: no blend)", default=4, min=0, max=12)  # V58 (item 3)
    key_whole_pose: bpy.props.BoolProperty(name="Key the whole pose on P", description="Old behaviour: P / O keys every control of the rig (about 530 channels). Off: only the controls the hold needs", default=False)   # V611 (K2) not in the UI: a switch to compare the old and the new keying
    release_blend: bpy.props.IntProperty(name="Release Blend", description="Frames a held joint takes to go back to the animator's own pose when a contact ends (0 = it jumps on the frame the contact ends)", default=3, min=0, max=24)   # V611 (K3): a hard cut was the old behaviour; drawn in the sidebar contacts box, read by the live solve and the bake
    bake_on_leave: bpy.props.BoolProperty(name="Bake when leaving puppet mode", description="For pipelines that open the file in Blender or export often: when you leave the Puppet Pose tool (another tool, another mode) and the holds are not baked or out of date, they are baked then, with a progress meter. Never while you pose", default=False)  # V61w (item 3)
    select_keyed: bpy.props.BoolProperty(name="Select the bones I keyed", description="After a drag with Auto key on, select the pose bones the tool keyed so that a Dope Sheet with Only Show Selected shows them", default=True)  # V59 (item 7)
    # V611 (U1) not in the UI: kept at its default so the behaviour stays and tests can still set it (the lead dropped it from every surface, 2026-12-19)
    soft_limits: bpy.props.FloatProperty(name="Soft limits", description="How the body gives way when a dragged arm or leg reaches a joint limit: 0 = the whole body follows at once (rubbery), 1 = it gives in order, hips first, then spine, chest, head and arms. While you drag, the mouse the wheel does not change it any more (V611 G2: the wheel is navigation)", default=0.5, min=0.0, max=1.0, step=5, precision=2, subtype='FACTOR', update=_soft_changed)  # V66 (item 5); RV66 (finding A3): the tooltip said "0 = hard stops, 1 = fully soft", the opposite of what the merged solver does at 0
    hold_tol_mm: bpy.props.FloatProperty(name="Hold tolerance (mm)", description="Reduced keys keep a held joint within this distance of its plant on every whole and half frame", default=1.0, min=0.05, max=20.0, update=lambda self, c: setattr(CORE.contacts, "hold_tol", self.hold_tol_mm))  # V60 (item 3, M3)
    contact_method: bpy.props.EnumProperty(name="Contact method (test)", items=[("AUTO", "Automatic", ""), ("KEYS", "In-between keys", ""), ("HOLDER", "IK holder", ""), ("RIG_IK", "Rig IK", "")], default="AUTO", options={'HIDDEN'}, update=lambda self, c: V60.set_force(self.contact_method))  # V59 (item 8): hidden, for the tests: the method is chosen by the tool, never by the animator
    # V611 (U1) not in the UI: kept at its default so the behaviour stays and tests can still set it (the lead dropped it from every surface, 2026-12-19)
    right_click: bpy.props.EnumProperty(name="Right-click", items=[("MENU", "Context Menu", "Right-click (press and release, no drag) on a joint or on the skin opens a drop-down menu at the mouse. A right press-and-drag is left to Bforartists (orbit)"),
                                                                 ("PIE", "Pie Menu", "Right-click on a joint or on the skin opens the pie menu (as in v6.3). Right-drag is taken by the tool's press, so it does not orbit over a joint or the skin")], default=RMB_DEFAULT, update=_rmb_changed)  # RV64 (finding 4): update refreshes the status-line hint;  V64 (item 1): the animator's setting; a native version would put it in Preferences > Keymap (the tool's right-click entry) or in the tool's settings
    show_overlay: bpy.props.BoolProperty(name="Show gizmos", description="Show or hide every puppet gizmo: dots, marks, rings, labels, skin tints and highlights. Off: nothing is drawn and no redraw is requested; the tool still drags and pins (the status bar says the gizmos are hidden)", default=True, update=_rmb_changed)  # V65 (note 9); RV65 (finding 9): update = the status bar hint is rewritten at the next mouse move: the old "Show overlay" is the master checkbox (same property, so the value is kept); shown in Overlays > Puppet
    gizmo_opacity: bpy.props.FloatProperty(name="Gizmo opacity", description="Opacity of every puppet gizmo: marks, labels, tints and highlights (1 = as designed, 0 = invisible)", default=1.0, min=0.0, max=1.0, subtype='FACTOR', update=_rmb_changed)  # V65 (note 9): multiplies the alpha of EVERY mark; RV65 (finding 9): 0 = hidden, the status hint says so
    show_contact_labels: bpy.props.BoolProperty(name="Show contact labels", description="Write the frame numbers (for example 12-30) next to joints that have a contact", default=True)  # V65 (note 9)
    show_skeleton: bpy.props.BoolProperty(name="Show puppet skeleton", default=True)  # V65 (note 9): shown in Overlays > Puppet
    hide_bones: bpy.props.BoolProperty(name="Hide rig bones while the tool is active", description="While the Puppet Pose tool is the active tool, hide the rig's own bones (and the other armatures) in the 3D view so only the puppet skeleton shows. Another tool gives them back, so the normal controls can be selected and posed. Only acts when Show puppet skeleton is on", default=True)  # V54
    pin_loc: bpy.props.BoolProperty(name="PIN location (hold this point in the world)", get=_get("loc"), set=_set("PIN_LOC"))
    pin_rot: bpy.props.BoolProperty(name="PIN rotation (hold this orientation)", get=_get("rot"), set=_set("PIN_ROT"))
    lock_stop: bpy.props.BoolProperty(name="LOCK stop (influence does not pass)", get=_get("stop"), set=_set("LOCK_STOP"))
    lock_rot: bpy.props.BoolProperty(name="LOCK rotation (joint stays rigid)", get=_get("lrot"), set=_set("LOCK_ROT"))
    lock_joint: bpy.props.BoolProperty(name="LOCK joint (stop and rotation together)", get=lambda self: bool((lambda st: st and st["stop"] and st["lrot"])(CORE.state_of(CORE.active))),
                                       set=lambda self, v: _setj(v))  # M51
    del _get_notes_open, _set_notes_open, _get, _set, _upd_solver, _get_budget, _set_budget, _get_carry, _set_carry, _get_cap, _set_cap  # M52, M53


class VIEW3D_PT_puppet_overlay(bpy.types.Panel):  # V65 (note 9)
    """Overlays > Puppet: the display settings of the puppet gizmos. A sub-panel of the Armature Overlays popover (VIEW3D_PT_overlay_bones, the pose-mode popover next to Overlays) registered from the add-on, so space_view3d.py is not edited. Title: plain text, no icon. A native version = RNA properties on View3DOverlay drawn in VIEW3D_PT_overlay_bones.draw"""
    bl_space_type = 'VIEW_3D'; bl_region_type = 'HEADER'; bl_parent_id = "VIEW3D_PT_overlay_bones"; bl_label = "Puppet"; bl_idname = "VIEW3D_PT_puppet_overlay"

    @classmethod
    def poll(cls, context):  # RV65 (finding 8): was Pose Mode of ANY armature with any tool: the section showed where the gizmos never draw. Now only where they draw: the puppet's armature in Pose Mode with the Puppet Pose tool
        ob = getattr(context, "object", None)
        return CORE.ready and context.mode == 'POSE' and ob is not None and ob.name == CORE.R.map["armature"] and tool_active(context)

    def draw(self, context):
        L = self.layout; P = context.window_manager.puppet_w5; ov = context.space_data.overlay if getattr(context.space_data, "overlay", None) else None
        on = (ov.show_overlays if ov is not None else True)   # the overlays master of the popover greys the section as it greys its neighbours
        col = L.column(); col.active = on
        sp_ = col.split(); sp_.row().prop(P, "show_overlay")   # V65 (note 9): checkbox before its label (Bforartists layout), the master
        sp_.row(align=True).label(icon="DISCLOSURE_TRI_DOWN" if P.show_overlay else "DISCLOSURE_TRI_RIGHT")   # RV65 (finding 8): the Bforartists collapse pattern of the same popovers (space_view3d.py "Active Object", X-Ray): the triangle says the children are folded, not gone
        if not P.show_overlay: return   # V65 (note 9): children collapse while the master is off (the disclosure pattern of the other BFA sections)
        for nm in ("gizmo_opacity", "show_skeleton", "highlight_sections", "tint_strength", "fade_in_ms", "fade_out_ms", "show_contact_labels"):
            row = col.row(); row.separator()   # V65 (note 9): the same one-step indent as "Show Bone X-Ray" under "Armature Overlays"
            if nm == "tint_strength": row.active = bool(P.highlight_sections)   # RV65 (finding 8): a child greys under its OFF parent (house rule); the fades also drive the joint hover, so they stay active
            if nm in ("gizmo_opacity", "tint_strength"): row.prop(P, nm, slider=True)
            else: row.prop(P, nm)


class VIEW3D_PT_puppet_w5(bpy.types.Panel):  # W5
    bl_label = "Puppet Pose"; bl_idname = "VIEW3D_PT_puppet_w5"; bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = "Tool"   # V611 (G1): the separate "Puppet" sidebar tab is gone: the panel is a collapsible panel of the existing Tool tab

    @classmethod
    def poll(cls, context): return CORE.ready and tool_active(context)   # V611 (G1): only while the Puppet tool is the active tool (the Tool tab belongs to every tool)

    def draw(self, context):  # V58 (item 8): for animators, in this order: Pins and locks; Held over time; Skin drag and highlight; Solver; Notes (folded)
        C = CORE; L = self.layout; P = context.window_manager.puppet_w5
        L.label(text="Research prototype")  # M51: panel title stays plain text (no icon)
        import v611_gestures as G_; gb_ = L.box(); gb_.label(text="Gestures")   # V611 (H1, H2): the key legend, from the gesture table; a gesture the keymap takes for navigation is greyed and says so
        for t_, live_ in G_.legend(): r_ = gb_.row(); r_.active = live_; r_.label(text=t_ if live_ else t_ + "  (navigation)")
        if not tool_active(context): L.label(text="Pick Puppet Pose in the toolbar")  # R54 (finding 9): shorter, it was cut in the sidebar
        L.label(text="Pins and locks (%d)" % len(C.pins))
        b = L.box(); b.label(text="Joint: " + (short(C.active) if C.active else "none (hover a joint)"))
        col = b.column(align=True); col.enabled = C.active is not None and C.drag is None
        col.prop(P, "pin_loc", text="PIN location"); col.prop(P, "pin_rot", text="PIN rotation"); col.prop(P, "lock_stop", text="LOCK stop"); col.prop(P, "lock_rot", text="LOCK rotation"); col.prop(P, "lock_joint", text="LOCK joint")  # M51
        o = col.operator("puppet.toggle", text="Clear this joint"); o.what = "CLEAR_JOINT"; o.joint = C.active or ""
        o = L.operator("puppet.toggle", text="Clear all"); o.what = "CLEAR_ALL"; o.joint = ""  # V54: the two buttons sit above the pin list (below it they slid off the panel with four or more pins)
        L.operator("puppet.reset_pose")
        for jn, st in list(C.pins.items()):
            tags = [t for t, on in (("PIN loc", st["loc"] is not None), ("PIN rot", st["rot"] is not None), ("LOCK stop", st["stop"]), ("LOCK rot", st["lrot"])) if on]
            if st["stop"] and st["lrot"]: tags = [t for t in tags if not t.startswith("LOCK")] + ["LOCK joint"]  # M51
            c = L.column(align=True); r = c.row(align=True); r.label(text=short(jn)); o = r.operator("puppet.toggle", text="Remove", icon='X'); o.what = "CLEAR_JOINT"; o.joint = jn
            c.label(text="   " + ", ".join(tags))  # R55 (item 1): no AWAY text, a pin is always on its joint
        # V611 (U1): the sidebar panel keeps only what Puppet Options does not show (pins, locks, contacts). Auto key, Skin drag, Right-click, Solver, Soft limits, Free arm, Step budget, Release cap, Vertex budget and Hide rig bones are in Puppet Options or not in the UI at all (properties kept at their defaults)
        self._contacts_box(L, context, P)  # V59 (item 7): the offer box, the hold method, Bake / Go back / Refresh / Change method / Out of date are gone: one list of contacts, one checkbox, one emergency button
        if C.skin.over_budget(): _wrap_labels(L, "This mesh has %dk vertices (budget %dk): only the bone of the section is highlighted, not the skin." % (C.skin.nverts // 1000, int(P.vertex_budget) // 1000), 40)  # V58 (item 7); V611 (U1): the note stays (it explains a missing tint), the Vertex budget slider is gone
        if C.last_step_ms is not None: L.label(text="last step %.0f ms%s" % (C.last_step_ms, ", settling" if C.settling else ""))  # M51, M52
        if C.label or C.notes:  # R54 (finding 8): the launch file's label and ALL of its notes, wrapped to the sidebar width. R55 (item 3): last in the panel, folded when long
            nls = _wrap(C.notes, 38); nb = L.box(); nb.prop(P, "notes_open", text="Notes%s (%d lines)" % (": " + C.label if C.label else "", len(nls)))
            if P.notes_open:
                for nl in nls: nb.label(text=nl)

    def _contacts_box(self, L, context, P):  # V60 (items 2, 5, 9)
        C = CORE; E = C.contacts; tb = L.box(); tb.label(text="Contacts and locks")
        cl = E.cache_list()
        if not cl: _wrap_labels(tb, "Turn Auto key on, go to the frame where a joint touches something and press P over it; press P again at the frame where it lets go. L / J / U lock a joint over time the same way.", 40)
        NAMES = {"loc": "", "rot": " (rot)", "stop": " (lock stop)", "lrot": " (lock rot)"}
        for c in cl:
            col = tb.column(align=True); row = col.row(align=True)
            row.label(text="%s%s  %s" % (V57.pretty(c["jn"]), NAMES[c["kind"]], V60.range_text(c)))
            o = row.operator("puppet.contact_delete", text="", icon='X'); o.joint = c["jn"]; o.kind = c["kind"]; o.start = int(c["a"])
            gr = " ".join(t for t in (E.method_text(c), V60.loose_text(C, c)) if t)
            if gr: r2 = col.row(align=True); r2.enabled = False; r2.label(text="   " + gr)   # V60 (item 3): the method in small grey text, the loose note (item 2)
        if C.contact_msgs:
            for m_ in C.contact_msgs[:4]: _wrap_labels(tb, m_, 40)
        import puppet_v61_live as LIVE
        import puppet_v62_edit as EDIT_  # V62 (item 1)
        for fb_, mm_ in sorted(LIVE.S["breaks"].items())[:4]: _wrap_labels(tb, EDIT_.breaks_text(fb_, mm_).capitalize(), 40)   # V62 (item 1): your own key wins and breaks a contact: said here, in plain words, for every frame seen so far
        sb_ = LIVE.S["bake"]; stt, txt = LIVE.state_text(C)   # V61w (item 3): the state of the holds, always shown; a warning icon when plain Blender would not see the holds
        sx = tb.box(); sc_ = sx.column(align=True); wl = _wrap(txt, 40)
        sc_.label(text=wl[0], icon='ERROR' if stt in ("live", "stale") else ('CHECKMARK' if stt == "baked" else 'INFO'))
        for t_ in wl[1:]: sc_.label(text="    " + t_)
        if sb_ and sb_.get("running"): sc_.progress(factor=sb_["pct"] / 100.0, type='BAR', text="Baking holds to the rig: %d %%  (Esc cancels)" % sb_["pct"])
        else:
            sc_.operator("puppet.bake", text="Bake holds to the rig")
            if LIVE.LAY.layer_parts(C)[0] is not None: sc_.operator("puppet.bake_remove", text="Remove bake")
        tb.prop(P, "release_blend")   # V611 (K3): Release Blend (frames; 0 = a hard cut as before) belongs to the contacts; bake on leave and the hold tolerance are in Puppet Options only (U1: no repeats)
        kb = tb.column(align=True); kb.label(text="Keys over a joint (the mouse works too):"); kb.label(text="  P pin location  O pin rotation  L lock stop"); kb.label(text="  J lock rotation  U lock joint  X clear joint  C clear all")  # V60 (item 11d)
        lg = tb.column(align=True); lg.label(text="In the Dope Sheet:")   # V60 (item 5)
        for t_ in ("large diamond with ring = your puppet pose (Extreme)", "small diamond = automatic (Generated)", "small grey key (Hold) = contact on / off"): lg.label(text="  " + t_)   # V66 (item 4): the contact keys are Hold keys now

    def _hold_box(self, tb, jn, rs):  # V58 (items 3, 12): one row per pin range with its state in words and the buttons that fit the state
        C = CORE; st = V57.hold_state(C, jn); o = C.offers.get(jn); info = o["info"] if o else None; word = info["word"] if info else "limb"; nm = V57.pretty(jn)
        fr = "%d-%d" % (rs[0]["a"], V57.eff_b(C, rs[-1])) if rs else ""; bx = tb.box(); bx.label(text=V57.hold_text(C, jn))
        if st != "none":
            r = bx.row(align=True)
            if st == "stale": o_ = r.operator("puppet.hold", text="Refresh"); o_.joint = jn; o_.method = "REFRESH"
            o_ = r.operator("puppet.hold_remove", text="Go back"); o_.joint = jn
            o_ = r.operator("puppet.hold_remove", text="Change method"); o_.joint = jn
            for ln in V57.what_happened(C, jn): _wrap_labels(bx, ln, 40)
            return
        if info is None: bx.label(text="looking at the rig..."); return
        if info["kind"] == "locks": bx.label(text="Locks only: nothing to hold in time."); return
        if info["kind"] == "fk": _wrap_labels(bx, "This %s is in FK: switch it to IK to hold without extra keys." % word, 40)
        else: _wrap_labels(bx, "This %s is held over frames %s, but the %s has no IK." % (nm, fr, word), 40)
        rec = info.get("recommend", "HOLDER"); order = ["BAKE", "HOLDER"] if rec == "BAKE" else ["HOLDER", "BAKE"]
        for m in order:
            tag = " (recommended)" if m == rec else ""
            if m == "HOLDER":
                c = bx.column(align=True); c.enabled = info["blocked"] is None
                o_ = c.operator("puppet.hold", text="Add a holder" + tag); o_.joint = jn; o_.method = "HOLDER"
                _wrap_labels(c, "Keeps it in place with a few keys. Adds one constraint and one target to the rig.", 40)
                if info["blocked"] is not None: _wrap_labels(bx, "No holder here: " + info["blocked"] + ".", 40)
            else:
                o_ = bx.operator("puppet.hold", text="Bake" + tag); o_.joint = jn; o_.method = "BAKE"
                _wrap_labels(bx, "Keeps the rig untouched. Writes a key on every frame.", 40)
        if rec == "BAKE" and info.get("chain", 0) >= 4: _wrap_labels(bx, "On a long chain (%d bones) Blender's IK chooses its own bend between keys; a bake keeps the shape you posed." % info["chain"], 40)


def _wrap_labels(layout, text, n):  # V58 (item 8): long sidebar lines are wrapped, not cut
    c = layout.column(align=True)
    for ln in _wrap(text, n): c.label(text=ln)


# ======================================================================================================================================================
_sh = {}


def _shader(name):  # W5
    if name not in _sh: _sh[name] = gpu.shader.from_builtin(name)
    return _sh[name]


def _alpha_blend():  # V65 (note 9): every fill and line sets the plain alpha blend first. RV65 (finding 2): blf.draw leaves blend NONE (blf_font.cc:361), not a premultiplied mode, so in v6.4 everything after the first text overwrote instead of blending; the "lighter / darker panels" were the alpha channel of the saved PNGs. In a 3D view the panels look as in v6.4 (out/blend: composite test)
    try: gpu.state.blend_set('ALPHA')
    except Exception: pass


def _a(col):  # V65 (note 9): the Gizmo opacity multiplies the alpha of EVERY primitive (marks, lines, panels, texts), here at the lowest level so no mark can skip it
    return (col[0], col[1], col[2], (col[3] if len(col) > 3 else 1.0) * _OP[0])


def _fill(tris, col):  # W5
    sh = _shader('UNIFORM_COLOR'); b = batch_for_shader(sh, 'TRIS', {"pos": tris}); sh.bind(); sh.uniform_float("color", _a(col)); _alpha_blend(); b.draw(sh)  # V65 (note 9): plain alpha blend (see _alpha_blend)


def _lines(segs, col, width):  # W5
    sh = _shader('POLYLINE_UNIFORM_COLOR'); b = batch_for_shader(sh, 'LINES', {"pos": segs}); sh.bind()
    sh.uniform_float("viewportSize", gpu.state.viewport_get()[2:]); sh.uniform_float("lineWidth", width); sh.uniform_float("color", _a(col)); _alpha_blend(); b.draw(sh)  # V65 (note 9)


# V65 (note 3): discs, rings and squares are drawn by ONE signed-distance shader: a quad per mark, the fragment shader computes the distance to the shape edge in pixels and fades the alpha over 1 px (smoothstep). The v6.4 fans (20 / 28 corners) and line strips were jagged when large and doubled the alpha where line segments overlapped.
_SDF_SRC_V = "void main() { v_p = u_shape.xy + pos * u_ext; gl_Position = u_mvp * vec4(v_p, 0.0, 1.0); }"
_SDF_SRC_F = """void main() {
    vec2 q = v_p - u_shape.xy; float sd;
    if (u_kind < 0.5) sd = length(q) - u_shape.z;                                         // 0 disc: shape.z = radius
    else if (u_kind < 1.5) sd = abs(length(q) - u_shape.z) - 0.5 * u_shape.w;              // 1 ring: radius z, line width w
    else if (u_kind < 2.5) sd = max(abs(q.x), abs(q.y)) - u_shape.z;                       // 2 square: half side z
    else sd = abs(max(abs(q.x), abs(q.y)) - u_shape.z) - 0.5 * u_shape.w;                  // 3 square outline: half side z (line centre), width w
    float cov = smoothstep(0.0, 1.0, 0.5 - sd);                                            // 1 px smooth edge
    vec4 c = vec4(u_color.rgb, u_color.a * cov); vec3 s = max(c.rgb, vec3(0.0));
    if (srgbTarget) c.rgb = mix(s / 12.92, pow((s + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), s));  // RV65 (finding 1): the 3D view's overlay buffer is sRGB (SRGBA_8_8_8_8): the colour must go out linear, as built-in shaders do (gpu_shader_python_colorspace_lib.glsl), or ff8c00 shows as ffc400. Blender sets srgbTarget at bind; false (no-op) on an RGBA8 target
    FragColor = c;
}"""
_sdf = {"sh": None, "batch": None, "ok": None, "n": 0}


def _sdf_draw(kind, x, y, a, b, col):  # V65 (note 3)
    """kind 0 disc(r=a), 1 ring(r=a, width b), 2 square(half=a), 3 square outline(half=a, width b). Falls back to the old fan / line drawing when the shader cannot be built (older builds)"""
    if _sdf["ok"] is None:
        try:
            info = gpu.types.GPUShaderCreateInfo(); iface = gpu.types.GPUStageInterfaceInfo("puppet_sdf_iface"); iface.smooth('VEC2', "v_p")
            info.push_constant('MAT4', "u_mvp"); info.push_constant('VEC4', "u_color"); info.push_constant('VEC4', "u_shape"); info.push_constant('FLOAT', "u_kind"); info.push_constant('FLOAT', "u_ext"); info.push_constant('BOOL', "srgbTarget")  # RV65 (finding 1): the built-in name, filled by Blender at bind (gpu_shader.cc:779); the colorspace library is not included for Python shaders in this build
            info.vertex_in(0, 'VEC2', "pos"); info.vertex_out(iface); info.fragment_out(0, 'VEC4', "FragColor"); info.vertex_source(_SDF_SRC_V); info.fragment_source(_SDF_SRC_F)
            _sdf["sh"] = gpu.shader.create_from_info(info); _sdf["batch"] = batch_for_shader(_sdf["sh"], 'TRI_FAN', {"pos": [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]}); _sdf["ok"] = True
        except Exception as e:
            _sdf["ok"] = False; print("puppet sdf shader not available, using the fan fallback:", repr(e))
    if not _sdf["ok"]: return False
    sh = _sdf["sh"]; ext = (a + (b * 0.5 if kind in (1, 3) else 0.0)) * (1.4143 if kind in (2, 3) else 1.0) + 2.0   # half size of the quad: the shape, half its line width, the corner diagonal, and 2 px for the soft edge
    try: prev_blend = gpu.state.blend_get()
    except Exception: prev_blend = None
    gpu.state.blend_set('ALPHA')  # V65 (note 3): the transparent corners of the quad must blend, not overwrite (white squares in the render). RV65 (finding 2): the state left by blf is NONE (blf_font.cc:361), not premultiplied; the fix is right, the cause in the comment was not
    sh.bind(); sh.uniform_float("u_mvp", gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()); sh.uniform_float("u_color", _a(col)); sh.uniform_float("u_shape", (x, y, a, b)); sh.uniform_float("u_kind", float(kind)); sh.uniform_float("u_ext", ext)
    _sdf["batch"].draw(sh); _sdf["n"] += 1
    if prev_blend is not None: gpu.state.blend_set(prev_blend)
    return True


def disc(x, y, r, col, n=20):  # W5; V65 (note 3): signed-distance disc, the fan is the fallback
    if _sdf_draw(0, x, y, r, 0.0, col): return
    pts = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    _fill([v for i in range(n) for v in ((x, y), pts[i], pts[(i + 1) % n])], col)


def ring(x, y, r, w, col, n=28):  # W5; V65 (note 3)
    if _sdf_draw(1, x, y, r, w, col): return
    pts = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    _lines([v for i in range(n) for v in (pts[i], pts[(i + 1) % n])], col, w)


def square(x, y, h, col):  # W5; V65 (note 3)
    if _sdf_draw(2, x, y, h, 0.0, col): return
    _fill([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y - h), (x + h, y + h), (x - h, y + h)], col)


def square_outline(x, y, h, w, col):  # W5; V65 (note 3)
    if _sdf_draw(3, x, y, h, w, col): return
    c = [(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)]; _lines([v for i in range(4) for v in (c[i], c[(i + 1) % 4])], col, w)


def cross(x, y, h, w, col): _lines([(x - h, y - h), (x + h, y + h), (x - h, y + h), (x + h, y - h)], col, w)  # W5


# V65 (note 1): ONE base size for the four marks (units of s = 1.35 x UI scale x pixel size, i.e. 1 unit = 1.35 px at ui_scale 1). The pin dot (diameter 2 x BASE) and the lock square (side 2 x BASE) are the same size; the outer ring and the outer outline are about 16 % smaller than in v6.4 (ring radius 13 -> 10.9, outline half side 9 -> 7.5) and keep the same line family (casing 3.0, colour 2.0)
MARK_BASE = 4.0; MARK_CASE = 1.0; MARK_RING = 10.9; MARK_OUTLINE = 7.5; MARK_LINE = 2.0; MARK_LINE_CASE = 3.0


def marks(x, y, st, s, pin_xy=None, rec=()):  # V63 (item 4c): rec = the kinds (loc, rot, stop, lrot) that are recorded as keys: drawn in the recorded colour. W5; R54 (finding 3): pin_xy: where the PIN markers (dot, ring) are drawn: the place the pin holds (the lock markers stay on the joint)
    """the four state markers of the pictures (v5\\pictures): PIN location = filled red dot, PIN rotation = red ring, LOCK stop = filled blue square, LOCK rotation = blue square outline.
    A joint can carry several: they are drawn on top of each other from the outside in, so every one stays visible."""
    px, py = pin_xy if pin_xy is not None else (x, y)
    mc = lambda k, n: MARK_COLORS[n + ("_recorded" if k in rec else "_live")]  # V63 (item 4c)
    W_ = (1, 1, 1, 0.9)   # the white casing (contrast on any skin colour), unchanged
    if st["rot"] is not None: ring(px, py, MARK_RING * s, MARK_LINE_CASE * s, W_); ring(px, py, MARK_RING * s, MARK_LINE * s, mc("rot", "pin_rot"))   # V65 (notes 1, 2): ring radius 13 -> 10.9 (-16 %), line 3.0 / 2.0 for both outer marks, the pin colour pair
    if st["lrot"]: square_outline(x, y, MARK_OUTLINE * s, MARK_LINE_CASE * s, W_); square_outline(x, y, MARK_OUTLINE * s, MARK_LINE * s, mc("lrot", "lock_rot"))   # V65 (note 1): outline half side 9 -> 7.5 (-17 %), line 3.4 / 2.2 -> 3.0 / 2.0
    if st["stop"]: square(x, y, (MARK_BASE + MARK_CASE) * s, W_); square(x, y, MARK_BASE * s, mc("stop", "lock_stop"))   # V65 (note 1): the square's half side == the dot's radius (MARK_BASE)
    if st["loc"] is not None: disc(px, py, (MARK_BASE + MARK_CASE) * s, W_); disc(px, py, MARK_BASE * s, mc("loc", "pin_loc"))   # V65 (note 1): dot diameter == square side


def _text(x, y, t, size, col=(1, 1, 1, 1)):  # W5
    blf.size(0, size); blf.color(0, *_a(col)); blf.position(0, x, y, 0); blf.draw(0, t)  # V65 (note 9): labels follow the Gizmo opacity


def _panel(x, y, w, h, a=0.6): look.panel(x, y, w, h, _a((0, 0, 0, a))[3])  # W5; V611 (B8): rounded corners, colour and roundness from the theme (tooltip), the alpha is kept (and still follows the Gizmo opacity)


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


TINT_LOCK = tuple(MARK_COLORS["lock_stop_live"][:3]) + (0.45,); TINT_PIN = tuple(MARK_COLORS["pin_rot_live"][:3]) + (0.6,)  # R55 (item 2); RV63 (finding 30): the bone tints follow the marker colours (LOCK green, PIN rotation blue)


def tinted_segments(S, scr, pins):  # R55 (item 2)
    """[(screen start, screen end, "lock" | "pin")] for the overlay: for every joint with LOCK stop and / or LOCK rotation a segment to each of its child joints in the puppet skeleton (kind "lock"), for every joint with PIN rotation the same (kind "pin").
    A leaf joint has no segment (only its marker). A joint with both gets both (the blue one is drawn wider, the red one on top). Joints that are not on screen give no segment. Pin location alone gives none (dot only)."""
    out = []
    for jn, st in pins.items():
        j = S.idx.get(jn)
        if j is None or scr[j] is None: continue
        kinds = [k for k, on in (("lock", st["stop"] or st["lrot"]), ("pin", st["rot"] is not None)) if on]
        if not kinds: continue
        for c in range(S.N):
            if S.parent[c] == j and scr[c] is not None:
                for k in kinds: out.append((scr[j], scr[c], k))
    return sorted(out, key=lambda t: t[2] != "lock")  # lock (green) first, pin (blue) on top; RV63 (finding 30)


def _draw_overlay():  # W5
    C = CORE; context = bpy.context
    try:
        if not usable(context) or not tool_active(context): return
        wmp = context.window_manager.puppet_w5
        if not gizmos_visible(wmp): return  # V65 (note 9): master checkbox off, or opacity 0: nothing drawn, nothing requested
        region, rv3d = context.region, context.region_data
        if region is None or rv3d is None: return
        _OP[0] = float(wmp.gizmo_opacity); HOV_RGB, DRG_RGB = theme_hover_drag(context)  # V65 (notes 4, 9): the opacity of this draw, the theme colours read now
        s = max(0.8, context.preferences.system.ui_scale); m = s * 1.35; R = C.R; S = R.S; P = C.joint_positions(); d = C.drag  # RV65 (finding 3): system.ui_scale is U.scale_factor, which already contains the DPI and the pixel size (wm_window.cc:764-775); the V65 x pixel_size drew the marks twice too large on HiDPI (pixel size 2) while labels and lines stayed
        ov_ = getattr(getattr(context, "space_data", None), "overlay", None)
        if ov_ is not None and not ov_.show_overlays: return  # RV65 (finding 6): Python draw handlers run even with the view's Overlays off (draw_context.cc:1665), but the Puppet section greys under that switch: the puppet gizmos now hide with Blender's own Overlays, like the rig bones
        scr = []
        for j in range(S.N):
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(P[j])); scr.append(None if p2 is None else (p2.x, p2.y))
        gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('NONE')
        if wmp.show_skeleton:
            segs = [v for j in range(S.N) if S.parent[j] >= 0 and scr[j] and scr[S.parent[j]] for v in (scr[S.parent[j]], scr[j])]
            if segs: _lines(segs, (0.1, 0.1, 0.12, 0.55), 2.0 * s)
        for a_, b_, kind_ in tinted_segments(S, scr, C.pins):  # R55 (item 2): the bone that starts at a LOCKed joint is blue, at a joint with PIN rotation red (thicker than the skeleton line, semi-transparent), so it is clear which bone is held
            _lines([a_, b_], TINT_LOCK if kind_ == "lock" else TINT_PIN, (11.0 if kind_ == "lock" else 6.5) * s)  # RV63 (finding 30)
        hj = S.idx.get(C.hover) if C.hover else None
        if wmp.highlight_sections and C.skin.over_budget():  # V58 (item 7): heavy mesh: the section is shown as its bone segment (yellow hover, orange drag)
            hs = (hj if hj is not None else C.hover_sec) if d is None else None; dj_ = (d.surf.J if d.surf is not None else d.jd) if d is not None else None
            for jj, col_ in ((hs, HOV_RGB + (0.45,)), (dj_, DRG_RGB + (0.7,))):  # V65 (note 4): theme "selected" / "active" (were neutral white, RV63 finding 31)
                cc = V57.main_child(S, jj) if jj is not None else None
                if cc is not None and scr[jj] is not None and scr[cc] is not None: _lines([scr[jj], scr[cc]], col_, 13.0 * s)
        _fades_now(C, wmp, time.perf_counter()); _fade_timer_start()  # V65 (note 8): the joint hover alpha comes from C.jfade (same class, ease and settings as the section fade), advanced here and by the 16 ms timer while it moves; the draw itself never asks for a redraw (a tag_redraw inside a draw handler is cleared by wm_draw.cc:1127 right after the draw)
        jfa = {j_: _ease(a_) for j_, a_ in C.jfade.alpha.items()}; drag_j = (d.surf.J if d.surf is not None else d.jd) if d is not None else None  # V65 (notes 4, 8): eased alphas; the dragged joint is drawn in the theme's active colour
        REC = {}  # V63 (item 4c): the pins and locks that are keys on this frame: (joint, kind)
        CJ = {}; fcur_ = context.scene.frame_current  # RV63 (finding 34)
        for c_ in C.contacts.cache_list():  # V59 (item 7): the contacts come from the keys; RV63 (finding 34)
            CJ.setdefault(c_["jn"], []).append(c_)
            if c_["a"] <= fcur_ and (c_["b"] is None or fcur_ <= c_["e"]): REC.setdefault(c_["jn"], set()).add(c_["kind"])  # RV63 (finding 34): "recorded" = a contact key holds THIS frame, locks (stop, lrot) included (it took every contact of the rig on any frame, and holding() leaves the locks out: a lock keyed with Auto key never turned dark green; a timeless pin on a joint that has a contact elsewhere showed the recorded colour). One read of the keys instead of two
        for j in range(S.N):
            if scr[j] is None: continue
            x, y = scr[j]
            if wmp.show_contact_labels and S.names[j] in CJ and S.names[j] not in C.pins and hj == j:  # V611 (K4): a joint that does not hold on this frame shows its contact range only while it is hovered (it stayed drawn for the rest of the shot after the contact ended); the range of a joint that holds NOW is drawn below, always  # V59 (item 7): a joint with a contact that does not hold this frame: a faint note with its frames; V65 (note 9): "Show contact labels"
                tx = ", ".join(contact_numbers(r_) for r_ in CJ[S.names[j]]); blf.size(0, 11 * s); w_, h_ = blf.dimensions(0, tx); _text(x + 8 * s, y - 16 * s, tx, 11 * s, (0.8, 0.8, 0.8, 0.8))
            ha_ = jfa.get(j, 0.0)   # V65 (note 8): eased alpha of the joint hover (0..1)
            if drag_j == j: ha_ = 1.0; hc_ = DRG_RGB   # V65 (note 4): the joint being dragged: theme "active"
            else: hc_ = HOV_RGB                          # V65 (note 4): the pre-highlight: theme "selected"
            if ha_ > 0.0: disc(x, y, 8.5 * m, hc_ + (HOVER_DISC_A * ha_,)); ring(x, y, 8.5 * m, 1.2 * s, (0.1, 0.1, 0.1, HOVER_RING_A * ha_))   # V63 (item 4b); V65 (notes 4, 8): theme colour, lower peak (0.22 -> 0.16 halo, 0.45 -> 0.30 ring); the thin dark ring stays: it keeps the orange halo readable on light skins. RV65 (finding 4): the theme colour lives in the soft halo only (HOVER_DISC_A 0.28)
            rr_ = 3.4 + HOVER_DOT_GROW * ha_; disc(x, y, rr_ * m, (0.05, 0.05, 0.05, 0.9)); disc(x, y, (2.3 + HOVER_DOT_GROW * ha_) * m, (0.95, 0.95, 0.95, 1.0))   # V63 (item 4b); V65 (note 8): the dot grows by 0.7 units; RV65 (finding 4): its core stays light (v6.4): the filled theme-orange core (ffaa40 drag, f15800 hover) read as a live pin (ff8c00, CIEDE2000 8 / 15); a coloured ring would read as a rotation pin. Soft orange glow = hover / drag
            st = C.pins.get(S.names[j])
            if st:
                pxy = None
                if st["loc"] is not None and (d is None or j != d.jd) and not (d is None and C.check_due and S.names[j] not in C.contact_pinned):  # R56c: a timeless pin waiting for its re-plant is drawn on its joint at once (it trailed while scrubbing); a pin with a range keeps its held place  # R54 (finding 3): the PIN marker sits where the pin HOLDS
                    q = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(R.to_world(st["loc"])))
                    if q is not None:
                        pxy = (q.x, q.y)  # R55 (item 1): no line to the joint any more (a pin is planted on its joint)
                marks(x, y, st, m, pxy, REC.get(S.names[j], ()))  # V63 (item 4c)
                if S.names[j] in CJ:  # V59 (item 7): the marker stays at the plant while you scrub inside the contact; the frame range is written next to it
                    rr = next((c_ for c_ in CJ[S.names[j]] if c_["a"] <= context.scene.frame_current <= c_["e"]), None); tx = contact_numbers(rr) if rr is not None else None  # V63 (item 4a): numbers only
                    if tx and wmp.show_contact_labels: blf.size(0, 11 * s); w_, h_ = blf.dimensions(0, tx); _panel(x + 12 * s, y - 20 * s, w_ + 8 * s, h_ + 6 * s, 0.5); _text(x + 16 * s, y - 17 * s, tx, 11 * s, (1.0, 0.85, 0.8, 1))
        if C.holds and any(h_["method"] == "HOLDER" for h_ in C.holds.values()) and d is None:  # V58 (item 12d): the holders are shown while the tool is active: the target as a small diamond with the range text, a thin dashed line to the held joint, the chain Blender's IK drives tinted lightly
            for hm in V57.holder_marks(C):
                al = 1.0 if hm["active"] else 0.45; HC = (1.0, 0.62, 0.15)
                for h0, h1 in hm["chain"]:
                    p0 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(h0)); p1 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(h1))
                    if p0 is not None and p1 is not None: _lines([(p0.x, p0.y), (p1.x, p1.y)], (HC[0], HC[1], HC[2], 0.28 * al), 9.0 * s)
                tp = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(hm["target"])); jp = scr[hm["joint_idx"]]
                if tp is not None:
                    if jp is not None:
                        dx, dy = jp[0] - tp.x, jp[1] - tp.y; ln_ = math.hypot(dx, dy); nseg = int(ln_ / (8 * s))
                        _lines([v for k_ in range(0, nseg, 2) for v in ((tp.x + dx * k_ / max(nseg, 1), tp.y + dy * k_ / max(nseg, 1)), (tp.x + dx * (k_ + 1) / max(nseg, 1), tp.y + dy * (k_ + 1) / max(nseg, 1)))], (HC[0], HC[1], HC[2], 0.8 * al), 1.5 * s) if nseg >= 2 else None
                    r_ = 7 * s; _fill([(tp.x, tp.y + r_), (tp.x + r_, tp.y), (tp.x, tp.y - r_), (tp.x, tp.y + r_), (tp.x, tp.y - r_), (tp.x - r_, tp.y)], (HC[0], HC[1], HC[2], 0.95 * al))
                    blf.size(0, 11 * s); w_, h_ = blf.dimensions(0, hm["text"]); _text(tp.x + 10 * s, tp.y - 4 * s, hm["text"], 11 * s, (1.0, 0.8, 0.5, al))
        if d is not None:
            tgt = getattr(d, "target_draw", None)  # scene units
            j0 = d.jd
            if d.surf is not None and getattr(d, "target_draw_rig", None) is not None:  # V57 (A2): a skin drag: the line runs from the touched point to the mouse
                t2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(d.target_draw_rig)); p0 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector((np.asarray(d.sess.dragged_world(), float) if d.sess.grab is not None else d.surf.P0) - R.to_world(d.offP[d.surf.J])))  # V58 (item 1): in grab mode the line starts at the touched point as the kit holds it now
            elif scr[j0] and tgt is not None:
                t2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(tgt - R.to_world(d.offP[j0])))  # R54 (finding 2): rig frame
                p0 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(R.to_world(d.pose0.P[j0] - d.offP[j0])))  # R54 (finding 2): rig frame. M51
            else: t2 = p0 = None
            if True:
                if t2 is not None and p0 is not None:
                    try: DRG_B = look.bone_color(sys.modules["face_grab"].FACEGRAB_OT_run.S["rig"], C.R.map["fk"].get(S.names[j0], {}).get("control", "")) or DRG_RGB   # V611 (P8): Bone Colors: the line takes the colour of the dragged joint's control bone
                    except Exception: DRG_B = DRG_RGB
                    _lines([(p0.x, p0.y), (t2.x, t2.y)], (0, 0, 0, 0.8), 5.0 * s); _lines([(p0.x, p0.y), (t2.x, t2.y)], DRG_B + (1.0,), 3.0 * s)   # V611 (P2): no glyph at the pointer end any more (the navigation row bubble is the mode feedback); V65 (note 4): drag line and start dot in the theme "active" colour, the black casing stays (contrast)
                    disc(p0.x, p0.y, 5 * s, (0, 0, 0, 1)); disc(p0.x, p0.y, 3.6 * s, DRG_B + (1.0,))
        if hj is not None and scr[hj]:                                                    # label of the hovered joint
            x, y = scr[hj]; st = C.pins.get(S.names[hj]); tags = [] if not st else [t for t, on in (("PIN loc", st["loc"] is not None), ("PIN rot", st["rot"] is not None), ("LOCK stop", st["stop"]), ("LOCK rot", st["lrot"])) if on]
            if st and st["stop"] and st["lrot"]: tags = [t for t in tags if not t.startswith("LOCK")] + ["LOCK joint"]  # M51
            t = short(S.names[hj]) + ("  [" + ", ".join(tags) + "]" if tags else "")  # R55 (item 1): no away text
            blf.size(0, 13 * s); w, h = blf.dimensions(0, t)  # RV55 (review of v5.5, finding 1): this statement had slipped into the comment of the line above; w was unbound, so the draw stopped with an error at the hover label (no key hints, messages, legend, notes or title whenever a joint is hovered, i.e. during every drag)
            _panel(x + 14 * s, y + 8 * s, w + 10 * s, h + 8 * s, 0.7); _text(x + 19 * s, y + 12 * s, t, 13 * s)
        # text: bottom left, stacked upward, in the rectangle between the toolbar and the sidebar (Blender's own viewport text sits at the top left)
        left = 8 * s; right = region.width - 8 * s; bottom = 8 * s
        for r_ in context.area.regions:
            if r_.type == 'TOOLS' and r_.width > 1: left = r_.width + 8 * s
            if r_.type == 'UI' and r_.width > 1: right = region.width - r_.width - 8 * s
            if r_.alignment == 'BOTTOM' and r_.height > 1 and r_.type in ('ASSET_SHELF', 'ASSET_SHELF_HEADER'): bottom = max(bottom, r_.height + 8 * s)
        blf.size(0, 12 * s); hw, hh = blf.dimensions(0, hint_text(context)); _panel(left - 4 * s, bottom - 2 * s, min(hw + 8 * s, right - left), hh + 8 * s, 0.6); _text(left, bottom + 2 * s, hint_text(context), 12 * s)  # V64 (item 1): hint follows the Right-click setting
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
        lines.append(("auto key: %s    pins/locks: %d    %s" % ("on" if context.scene.tool_settings.use_keyframe_insert_auto else "off", len(C.pins), stp), 12 * s, (1, 1, 1, 1)))   # V611 (U1): the HUD no longer names the solver (the Puppet / Old choice is gone from the UI)
        if d is not None and d.surf is not None and d.surf_res is not None: lines.insert(0, ("skin drag: section of %s   mode: %s   turned %.1f deg   (Ctrl = twist only, R = trackball)" % (short(S.names[d.surf.J]), {"auto": "swing + twist", "twist": "twist only (Ctrl)", "trackball": "trackball (R)", "child": "joint follows the mouse", "joint": "joint follows the mouse"}.get(d.surf_res["mode"], d.surf_res["mode"]), d.surf_res["angle_deg"]), 13 * s, (1.0, 0.7, 0.2, 1)))  # V57 (A3): the mode in the hint line
        if C.sec_err: lines.insert(0, ("section highlight error (see console): " + str(C.sec_err)[:80], 13 * s, (1.0, 0.25, 0.2, 1)))  # V57 (A1)
        lines.append(("bone tint: blue = the bone that starts at a LOCKed joint, orange = the bone that starts at a PIN rotation joint", 12 * s, (0.7, 0.8, 1.0, 1)))  # R55 (item 2): the one legend line for the tints; RV63 (finding 30); V65 (notes 2, 6): the families are orange (pins) and blue (locks)
        if stp2: lines.insert(0, (stp2, 12 * s, (1, 1, 1, 1)))
        if d is not None and C.settling: lines.insert(0, ("settling: the pose is on its way to the mouse (%d sub-steps so far, budget %.0f ms%s)" % (d.sess.n_substeps, d.sess.budget_ms, ", a pin fades out" if d.sess.fading else ""), 13 * s, (1.0, 0.85, 0.2, 1)))  # M52, M53
        lr = C.last_result if d is None else None
        if lr and lr.get("unfollowed"): lines.insert(0, ("the rig could not follow the solver: " + ", ".join("%s %.0f mm" % (short(u["joint"]), u["mm"]) for u in lr["unfollowed"][:6]) + (" ..." if len(lr["unfollowed"]) > 6 else "") + "   (the next press reads the rig again)", 13 * s, (1.0, 0.25, 0.2, 1)))  # M52: red line after the release; V611 (A1): says that the tool recovers by itself
        lrel = C.last_release if d is None else None
        if lrel and lrel.get("stopped_early") and time.perf_counter() - C.release_t < 6.0: lines.insert(0, ("release stopped early (%.0f ms cap): the pose is the best so far" % lrel["cap_ms"], 13 * s, (1.0, 0.25, 0.2, 1)))  # M53: same place and style as the red line for unfollowed
        if C.msg and time.perf_counter() - C.msg_t < 4.0: lines.insert(0, (C.msg, 13 * s, (0.6, 1, 0.6, 1)))
        try:
            import puppet_v61_live as LIVE_; t_, col_ = LIVE_.overlay_line(C); lines.append((t_, 13 * s, col_))   # V61w (item 3): the state of the holds, one short line (Live / Baked / out of date, or the bake's progress)
        except Exception as e_: print("puppet state line:", repr(e_))
        lines.append((TITLE + (" - " + C.label if C.label else ""), 15 * s, (1, 0.85, 0.3, 1)))  # V54 (label)
        nls = _wrap(C.notes, 110)  # V54: the notes of a launch.json, above the title; R54 (finding 8): first 6 lines here, all of them in the sidebar (tab Puppet, box Notes)
        if len(nls) > 6: nls = nls[:6] + ["... %d more lines of notes: sidebar tab Puppet, box Notes" % (len(nls) - 6)]
        for nl in reversed(nls): lines.append((nl, 12 * s, (0.85, 0.85, 0.85, 1)))
        for t, sz, col in lines:
            blf.size(0, sz); w, h = blf.dimensions(0, t); _panel(left - 4 * s, y - 3 * s, min(w + 8 * s, right - left), h + 8 * s, 0.6); _text(left, y + 1 * s, t, sz, col); y += h + 12 * s
    except Exception as e:  # R55 (item 2): v5.5 lost all its overlay text through an error that was swallowed. Now the traceback is printed once to the console and a short red text stays on the view, so a broken overlay cannot go unnoticed
        if getattr(C, "_draw_err", None) != repr(e):
            C._draw_err = repr(e); import traceback; print("puppet overlay error (printed once):"); traceback.print_exc()
        try:
            blf.size(0, 14); blf.color(0, 1.0, 0.2, 0.15, 1.0); blf.position(0, 60, 40, 0); blf.draw(0, "overlay error: " + type(e).__name__ + " (see console)")
        except Exception: pass
    else:
        C._draw_err = None
    finally:
        gpu.state.blend_set('NONE'); gpu.state.depth_test_set('LESS_EQUAL')


def _hover_targets(C):  # V65 (note 8)
    """(joint index under the mouse or None, section joint index or None): the targets of the two fades"""
    S = C.R.S; hj = S.idx.get(C.hover) if C.hover else None
    return hj, (hj if hj is not None else C.hover_sec)


def _fades_now(C, wmp, now):  # V65 (note 8)
    """advance BOTH fades (joint hover C.jfade, section tint C.fade) to `now`, with the ONE pair of settings (Fade in / Fade out). During a drag both are cleared (the dragged part is drawn in the active colour at full strength). A gap longer than 0.1 s since the last update counts as no time, so the first draw after an idle moment starts a fade at 0 instead of jumping (RV63 finding 32)"""
    hj, sj = _hover_targets(C); ti = wmp.fade_in_ms * 1e-3; to = wmp.fade_out_ms * 1e-3
    for F, tg in ((C.jfade, hj), (C.fade, sj if (wmp.highlight_sections and not C.skin.over_budget()) else None)):
        F.t_in = ti; F.t_out = to
        if C.drag is not None: F.alpha = {}; F.t_last = None; F.target = None; continue
        if F.t_last is not None and now - F.t_last > 0.1 and not F.active(): F.t_last = now  # RV65 (finding 5): the "idle gap counts as no time" rule only for a settled fade. While a fade runs, frames slower than 0.1 s froze it (dt = 0 at every tick) and the 16 ms timer redrew for ever
        F.update(tg, now)


def _fade_tick():  # V58 (item 11)
    """short timer, registered only while a fade is moving: redraw the 3D views, stop (return None) when both alphas have settled. V65 (note 8): it drives the joint hover fade too (before, only the section fade had a timer, so the joint hover moved only while the section fade ran or the mouse moved); it stops at once when the gizmos are hidden"""
    C = CORE
    try:
        if not C.ready: C.fade_timer = False; return None
        wmp = bpy.context.window_manager.puppet_w5
        if not gizmos_visible(wmp): C.fade_timer = False; return None  # V65 (note 9): hidden: no redraw requests
        _fades_now(C, wmp, time.perf_counter())
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D': a.tag_redraw()
        if C.fade.active() or C.jfade.active(): return 0.016
    except Exception as e: print("puppet fade tick:", repr(e))
    C.fade_timer = False; return None


def _fade_timer_start_later():  # V58 (item 11): the hover target changed: make sure a timer runs for the fade (the draw callback restarts it too)
    C = CORE
    if not bpy.app.timers.is_registered(_fade_tick): C.fade_timer = True; bpy.app.timers.register(_fade_tick, first_interval=0.016)  # RV65 (finding 7): a file load removes non-persistent timers (BLI_timer.cc:144) but left C.fade_timer True: no fade timer ever again


def _fade_timer_start():  # V58 (item 11)
    C = CORE
    if not bpy.app.timers.is_registered(_fade_tick) and (C.fade.active() or C.jfade.active()):  # V65 (note 8): also for the joint fade; RV65 (finding 7): ask the timer list, not the flag (a file load drops the timer, the flag stayed True)
        C.fade_timer = True; bpy.app.timers.register(_fade_tick, first_interval=0.016)


def _draw_sections():  # V57 (A1)
    """POST_VIEW handler: the tinted sections (3D, depth tested, a small offset along the skin normal). Own error guard: one traceback, the red text of the pixel overlay says so"""
    C = CORE; context = bpy.context
    try:
        if not usable(context) or not tool_active(context): return
        wmp = context.window_manager.puppet_w5
        if not wmp.highlight_sections or not C.ready or not gizmos_visible(wmp): return  # V65 (note 9): master off / opacity 0: no tint
        ov_ = getattr(getattr(context, "space_data", None), "overlay", None)
        if ov_ is not None and not ov_.show_overlays: return  # RV65 (finding 6): the tint hides with the view's Overlays, as the marks do
        _OP[0] = float(wmp.gizmo_opacity); V57.HOVER_TINT, V57.DRAG_TINT = theme_hover_drag(context)  # V65 (notes 4, 9): the theme "selected" / "active" colours of this draw
        C.skin.budget = int(wmp.vertex_budget)
        if C.skin.over_budget(): return  # V58 (item 7): a mesh above the vertex budget gets the bone segment of the section instead of the tint (drawn in _draw_overlay)
        hj = C.R.S.idx.get(C.hover) if C.hover else C.hover_sec
        d = C.drag; dragging = None
        if d is not None: dragging = d.surf.J if d.surf is not None else d.jd
        fd = None
        if d is None and (wmp.fade_in_ms > 0 or wmp.fade_out_ms > 0):  # V58 (item 11)
            _fades_now(C, wmp, time.perf_counter()); _fade_timer_start(); fd = {j_: round(_ease(a_) * FADE_STEPS) / FADE_STEPS for j_, a_ in C.fade.alpha.items() if round(_ease(a_) * FADE_STEPS) > 0}  # V65 (note 8): the eased alpha (the section fade was linear), 1/16 steps (was 1/8)
        elif d is not None: C.fade.alpha = {}; C.fade.t_last = None
        ent = V57.section_entries(C, hj if d is None else None, dragging, wmp.tint_strength * _OP[0], fade=fd)  # V65 (note 9): the opacity multiplies the strength, so it multiplies every tint (the pin / lock tints included)
        if ent: C.sec_draw.draw(C.skin, ent, wmp.tint_strength * _OP[0], V57.section_offset(C.R), gpu, batch_for_shader)
    except Exception as e:
        if C.sec_err != repr(e): C.sec_err = repr(e); import traceback; print("puppet section overlay error (printed once):"); traceback.print_exc()
    else: C.sec_err = None
    finally:
        try: gpu.state.depth_mask_set(True); gpu.state.blend_set('NONE'); gpu.state.depth_test_set('LESS_EQUAL')
        except Exception: pass


# ======================================================================================================================================================
class PuppetTool(bpy.types.WorkSpaceTool):  # W5
    """Workspace tool whose keymap owns the left press and the pin and lock keys while it is active"""
    bl_space_type = 'VIEW_3D'; bl_context_mode = 'POSE'; bl_idname = "puppet.tool"; bl_label = "Puppet Pose"
    bl_description = "Drag a joint of the puppet skeleton (full body IK); P O L J U place pins and locks over a joint"
    bl_icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons_dat", "puppet_pose").replace("\\", "/"); bl_widget = None   # V611 (P5): the icon of the Pose Position / armature overlay button (pose_hlt.svg) as a geometry icon, made by make_tool_icon.py. The shelf builds its path as <icons folder>/<bl_icon>.dat and os.path.join keeps an absolute second part, so the file lives next to the code (the build folder is not written to)
    bl_keymap = (
        ("puppet.toggle", {"type": 'LEFTMOUSE', "value": 'DOUBLE_CLICK'}, {"properties": [("what", 'PIN_LOC'), ("at_cursor", True)]}),  # V60 (item 11a): double-click on a joint or a section = pin location (keymap path; on empty space the operator cancels and the press goes on as a normal press)
        ("puppet.context_open", {"type": 'RIGHTMOUSE', "value": 'CLICK'}, None),  # V64 (item 1): Right-click = context menu: a CLICK (press and release without a drag, like every Bforartists context menu); its poll is false unless the setting is Context Menu
        ("puppet.context_press", {"type": 'RIGHTMOUSE', "value": 'PRESS'}, None),   # V611 (H2): only active (poll) where the keymap has its own plain right press; the right CLICK above then opens the tool's menu
        ("puppet.pie_open", {"type": 'RIGHTMOUSE', "value": 'PRESS'}, None),  # V64 (item 1): its poll is now false unless the setting is Pie Menu (v6.3 behaviour);  V61w (item 2): right-click on a joint or on the skin opens the pie menu (was a list menu, V60 item 11b)
        ("puppet.drag", {"type": 'LEFTMOUSE', "value": 'PRESS'}, None),
        ("puppet.drag", {"type": 'LEFTMOUSE', "value": 'PRESS', "ctrl": True}, None),   # V58 (item 10): Ctrl held before the press starts a rotate-section drag (shadows Blender's Ctrl+LMB, e.g. lasso / extend-select, inside the tool only)
        ("puppet.drag", {"type": 'LEFTMOUSE', "value": 'PRESS', "alt": True}, None),    # V58 (item 10): Alt held before the press starts a twist drag (shadows Alt+LMB, e.g. the emulated-3-button orbit, inside the tool only). Shift is not bound: reserved
        ("puppet.hover", {"type": 'MOUSEMOVE', "value": 'ANY', "any": True}, None),   # V611 (C1): hover tracking with ANY modifier held. A keymap item without "any" only matches while no Ctrl / Alt / Shift is down, so holding Alt froze the body hover on the old joint and the next press acted on it (the "sticky" bone of v6.10)
        ("puppet.toggle", {"type": KEYS["PIN_LOC"], "value": 'PRESS'}, {"properties": [("what", 'PIN_LOC'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["PIN_ROT"], "value": 'PRESS'}, {"properties": [("what", 'PIN_ROT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_STOP"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_STOP'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_ROT"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_ROT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_JOINT"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_JOINT'), ("at_cursor", True)]}),  # M51
        ("puppet.toggle", {"type": KEYS["CLEAR_JOINT"], "value": 'PRESS'}, {"properties": [("what", 'CLEAR_JOINT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["CLEAR_ALL"], "value": 'PRESS'}, {"properties": [("what", 'CLEAR_ALL'), ("at_cursor", False)]}),
    )




# ======================================================================================================================================================
# V61w (item 2): the pie menu (right-click on a joint or on the skin). It replaces the hover badge row of v6.0 (the badges could not be reached with the mouse, v6.0 review finding 11)
# ======================================================================================================================================================
PIE_WHAT = ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT", "CLEAR_JOINT", "CLEAR_ALL", "END_CONTACT", "REMOVE_CONTACT", "KEY_CONTACT_LOC", "KEY_CONTACT_ROT", "REMOVE_JOINT_CONTACTS", "REMOVE_ALL_CONTACTS")  # V63 (item 3): the four new entries
PIE_TEXT = dict(PIN_LOC="Pin Location", PIN_ROT="Pin Rotation", LOCK_STOP="Lock Stop", LOCK_ROT="Lock Rotation", LOCK_JOINT="Lock Joint", CLEAR_JOINT="Clear Joint", CLEAR_ALL="Clear All", END_CONTACT="End Contact", REMOVE_CONTACT="Remove Contact", KEY_CONTACT_LOC="Key Contact Location", KEY_CONTACT_ROT="Key Contact Rotation", REMOVE_JOINT_CONTACTS="Remove Joint Contacts", REMOVE_ALL_CONTACTS="Remove All Contacts")   # V611 (P6): short verb + object names (they were "Pin location", "Lock stop (bend limit)", "Clear this joint", "End contact here", "Key contact here (location)", "Remove all contacts on this joint" ...); the long explanations moved into the tooltips (PIE_TIP)
PIE_TIP = dict(PIN_LOC="Pin the location of this joint: it stays where it is while you pull other parts of the character", PIN_ROT="Pin the rotation of this joint: it keeps its turn while you pull other parts", LOCK_STOP="Lock the stop (bend limit) of this joint: it cannot bend past its limit, whatever you pull", LOCK_ROT="Lock the rotation of this joint: it cannot turn at all", LOCK_JOINT="Lock the joint completely: its bend limit and its rotation", CLEAR_JOINT="Clear every pin and lock of this joint", CLEAR_ALL="Clear every pin and lock of the whole character", END_CONTACT="End the contact (the held pin) that holds this joint before the current frame", REMOVE_CONTACT="Remove the contact that holds this joint on the current frame", KEY_CONTACT_LOC="Key a contact here: the location of this joint is held from this frame on", KEY_CONTACT_ROT="Key a contact here: the rotation of this joint is held from this frame on", REMOVE_JOINT_CONTACTS="Remove all contacts (held pins) on this joint, on every frame", REMOVE_ALL_CONTACTS="Remove all contacts of the whole rig, on every frame")   # V611 (P6)
PIE_ICON = dict(PIN_LOC="PINNED", PIN_ROT="CON_ROTLIKE", LOCK_STOP="CON_ROTLIMIT", LOCK_ROT="LOCKED", LOCK_JOINT="DECORATE_LOCKED", CLEAR_JOINT="X", CLEAR_ALL="TRASH", END_CONTACT="PAUSE", REMOVE_CONTACT="CANCEL", KEY_CONTACT_LOC="KEY_HLT", KEY_CONTACT_ROT="KEY_HLT", REMOVE_JOINT_CONTACTS="X", REMOVE_ALL_CONTACTS="TRASH")  # V63 (item 3)  # V61w (item 2)


def _ic(what):
    """V611 (P7): icon arguments of a pin / lock entry: the composed icon (mode icon + corner mark) when it exists, else the stock icon."""
    v = look.pin_icon(what); return dict(icon_value=v) if v else dict(icon=PIE_ICON[what])


def pie_state(C, jn):
    """V61w (item 2): {what: pressed?} for the joint the pie is about, and the contacts that hold it on the current frame. With Auto key on the state is what the keys say on this frame; otherwise the timeless pins and locks"""
    f = bpy.context.scene.frame_current; E = C.contacts; st = C.pins.get(jn) or dict(loc=None, rot=None, stop=False, lrot=False)
    on = {"PIN_LOC": st["loc"] is not None, "PIN_ROT": st["rot"] is not None, "LOCK_STOP": bool(st["stop"]), "LOCK_ROT": bool(st["lrot"])}
    here = [c for c in E.read() if c["jn"] == jn and c["a"] <= f and (c["b"] is None or f <= c["e"])]
    if bpy.context.scene.tool_settings.use_keyframe_insert_auto or here:
        for what, kind in (("PIN_LOC", "loc"), ("PIN_ROT", "rot"), ("LOCK_STOP", "stop"), ("LOCK_ROT", "lrot")):
            if any(c["kind"] == kind for c in here): on[what] = True
    on["LOCK_JOINT"] = on["LOCK_STOP"] and on["LOCK_ROT"]; on["CLEAR_JOINT"] = False; on["CLEAR_ALL"] = False
    on["END_CONTACT"] = False; on["REMOVE_CONTACT"] = False; on["KEY_CONTACT_LOC"] = False; on["KEY_CONTACT_ROT"] = False; on["REMOVE_JOINT_CONTACTS"] = False; on["REMOVE_ALL_CONTACTS"] = False  # V63 (item 3)
    return on, [c for c in here if c["kind"] in ("loc", "rot")]


class PUPPET_MT_pie(bpy.types.Menu):  # V61w (item 2)
    bl_idname = "PUPPET_MT_pie"; bl_label = "Puppet joint"

    def draw(self, context):
        C = CORE; pie = self.layout.menu_pie(); jn = C.pie_joint
        if jn is None or not C.ready or jn not in C.R.S.idx: pie.label(text="no joint"); return
        on, here = pie_state(C, jn); f = bpy.context.scene.frame_current; end_pt = C.R.S.is_end[C.R.S.idx[jn]]
        def entry(parent, what, off=False):
            if end_pt and what in ("PIN_ROT", "LOCK_JOINT", "LOCK_STOP", "LOCK_ROT"):  # RV61 (finding 10): an end point (tentacle tip, finger and toe ends) takes only Pin location: the four entries did nothing ("only PIN location" in the status line); shown greyed, the slots stay where they are
                parent = parent.column(); parent.enabled = False  # RV61 (finding 10)
            o = parent.operator("puppet.pie_action", text=PIE_TEXT[what], depress=bool(on[what]), **_ic(what)); o.what = what; o.joint = jn; return o
        entry(pie, "PIN_LOC")                                                             # west
        entry(pie, "PIN_ROT")                                                             # east
        box = pie.box(); col = box.column(align=True); entry(col, "CLEAR_JOINT")          # south: clear this joint, and "Clear all" smaller under it (not a slot of its own: less prominent)
        sub = col.column(align=True); sub.scale_y = 0.75; entry(sub, "CLEAR_ALL")
        entry(pie, "LOCK_JOINT")                                                          # north
        entry(pie, "LOCK_STOP")                                                           # north-west
        entry(pie, "LOCK_ROT")                                                            # north-east
        # V63 (item 3): the two south corners hold the contact entries, every one its own line; an entry that cannot do anything here is greyed and says why in its text (not hidden, not dead). Pie slots: W pin location, E pin rotation, S clear, N lock joint, NW lock stop, NE lock rotation, SW the three "make" entries, SE the three "remove" entries
        E_ = C.contacts; allc = [c for c in E_.read() if c["kind"] in ("loc", "rot")]; mine = [c for c in allc if c["jn"] == jn]
        def line(parent, what, why=None, label=None):
            col = parent.column(); col.enabled = why is None
            o = col.operator("puppet.pie_action", text=(label or PIE_TEXT[what]) + ("" if why is None else "  (" + why + ")"), icon=PIE_ICON[what]); o.what = what; o.joint = jn
        sw = pie.box().column(align=True)
        for kind, what in (("loc", "KEY_CONTACT_LOC"), ("rot", "KEY_CONTACT_ROT")):
            held = any(c["kind"] == kind for c in here)
            line(sw, what, "already held on frame %d" % f if held else ("only Pin location on an end point" if (end_pt and kind == "rot") else None))
        starts = [c for c in here if c["a"] < f]; open_ = starts   # V66 (item 2): a contact that holds f can always end before f (one that ended before f does not hold f)
        line(sw, "END_CONTACT", None if open_ else ("no contact holds it on frame %d" % f if not here else "it starts on this frame: remove it"))   # V66 (item 2)
        se = pie.box().column(align=True)
        line(se, "REMOVE_CONTACT", None if here else "no contact on frame %d" % f)
        line(se, "REMOVE_JOINT_CONTACTS", None if mine else "none on this joint")
        line(se, "REMOVE_ALL_CONTACTS", None if allc else "none in the rig", label="Remove All Contacts (%d)" % len(allc))


class PUPPET_OT_pie_action(bpy.types.Operator):  # V61w (item 2)
    bl_idname = "puppet.pie_action"; bl_label = "Puppet joint menu entry"; bl_description = "Act on the joint the right-click menu was opened on"; bl_options = {'INTERNAL', 'UNDO'}  # RV64 (finding 3): label and tooltip said "pie" although the default right-click is now the context menu; the label is also the undo step name (Edit > Undo History). idname unchanged: the pie and the menu share this operator
    what: bpy.props.EnumProperty(items=[(k, PIE_TEXT[k], "") for k in PIE_WHAT], default="PIN_LOC")
    joint: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    @classmethod
    def description(cls, context, properties): return PIE_TIP.get(properties.what, cls.bl_description)   # V611 (P6): the menu names are short, the tooltip says what the entry does

    def execute(self, context):
        C = CORE; jn = self.joint or C.pie_joint   # the joint stored when the pie opened (the right-click), never the hover of the moment the entry is clicked
        if jn is None and self.what in ("CLEAR_ALL", "REMOVE_ALL_CONTACTS"): C.say(C.pie_do("", self.what)); (context.area.tag_redraw() if context.area else None); return {'FINISHED'}   # V611 (G3): the two entries of the empty-space menu need no joint; V611 (N6): and the view redraws (the marks / status line of Clear All)
        if jn is None: return {'CANCELLED'}
        C.say(C.pie_do(jn, self.what)); C.active = jn
        for w in context.window_manager.windows:
            for a in w.screen.areas: a.tag_redraw()
        return {'FINISHED'}


class PUPPET_OT_pie_open(bpy.types.Operator):  # V61w (item 2)
    bl_idname = "puppet.pie_open"; bl_label = "Puppet pie menu"; bl_description = "Open the pie menu of the joint under the mouse"; bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context): return usable(context) and CORE.drag is None and rmb_mode(context) == "PIE"  # V64 (item 1): the pie only with the setting Pie Menu

    def invoke(self, context, event):
        C = CORE; Pw = context.window_manager.puppet_w5; sc = max(0.8, context.preferences.system.ui_scale); mx, my = event.mouse_region_x, event.mouse_region_y
        j = C.pick(context.region, context.region_data, mx, my, DOT_PX * sc if Pw.surface_drag else KEY_PX)
        if j is None and Pw.surface_drag:
            try:
                hit = C.skin_hit(context.region, context.region_data, mx, my); j = hit["joint"] if hit is not None else None
            except Exception as e: print("puppet skin pick error:", repr(e))
        if j is None: return {'PASS_THROUGH'}      # right-click on empty space keeps Blender's own behaviour
        C.pie_joint = C.R.S.names[j]; C.active = C.pie_joint   # stored now: the entries act on this joint
        C.say("Pie menu: %s" % V57.pretty(C.pie_joint)); bpy.ops.wm.call_menu_pie(name="PUPPET_MT_pie"); return {'FINISHED'}


# ======================================================================================================================================================
# V64 (item 1): the right-click CONTEXT MENU (default). Same entries, same operator (puppet.pie_action, one undo step each), same greying with reasons as the v6.3 pie; the joint is
# stored at the click (C.pie_joint, shared with the pie). The pie code above is untouched: the Right-click setting picks which of the two operators answers the keymap.
# ======================================================================================================================================================
def draw_context_menu(layout, C, jn):  # V64 (item 1)
    """entries of the context menu for joint jn (RV64 finding 2: the title row, the joint name without icon, is drawn by wm.popup_menu, not here); the order is pins and locks, contacts (make / end), remove, clear. Texts and greying are those of PUPPET_MT_pie.draw (kept in step by the p64 test that draws both and compares)"""
    wm_ = bpy.context.window_manager
    if hasattr(wm_, "facegrab_level") and hasattr(wm_, "puppet_elastic"): layout.prop(wm_, "facegrab_level", slider=True); layout.prop(wm_, "puppet_elastic", slider=True); layout.separator()   # V611 (M18): Level and Elastic sit at the top of the right-click menu (the Tool Shelf panel has buttons only)
    if jn is None and C.ready:   # V611 (G3): right-click over empty space: the same menu without a target: Level and Elastic (above) and the two entries that need no joint, so the tool's menu opens here too and not Blender's own
        allc_ = [c for c in C.contacts.read() if c["kind"] in ("loc", "rot")]
        col = layout.column(); o = col.operator("puppet.pie_action", text=PIE_TEXT["CLEAR_ALL"], **_ic("CLEAR_ALL")); o.what = "CLEAR_ALL"; o.joint = ""
        col = layout.column(); col.enabled = bool(allc_); o = col.operator("puppet.pie_action", text="Remove All Contacts (%d)" % len(allc_) + ("" if allc_ else "  (none in the rig)"), icon=PIE_ICON["REMOVE_ALL_CONTACTS"]); o.what = "REMOVE_ALL_CONTACTS"; o.joint = ""; return
    if jn is None or not C.ready or jn not in C.R.S.idx: layout.label(text="no joint"); return
    on, here = pie_state(C, jn); f = bpy.context.scene.frame_current; end_pt = C.R.S.is_end[C.R.S.idx[jn]]
    allc = [c for c in C.contacts.read() if c["kind"] in ("loc", "rot")]; mine = [c for c in allc if c["jn"] == jn]
    # RV64 (finding 2): no label here. wm.popup_menu(title=...) already draws the joint name as the title row plus a separator (create_title_button in interface_region_menu_popup.cc), so a label here showed the name twice
    def entry(what):   # pins and locks: pressed when on; an end point takes only Pin location (the four others are greyed, as in the pie, RV61 finding 10)
        col = layout.column(); col.enabled = not (end_pt and what in ("PIN_ROT", "LOCK_JOINT", "LOCK_STOP", "LOCK_ROT"))
        o = col.operator("puppet.pie_action", text=PIE_TEXT[what], depress=bool(on[what]), **_ic(what)); o.what = what; o.joint = jn
    def line(what, why=None, label=None):   # contact entries: greyed with the reason in brackets, as in the pie
        col = layout.column(); col.enabled = why is None
        o = col.operator("puppet.pie_action", text=(label or PIE_TEXT[what]) + ("" if why is None else "  (" + why + ")"), icon=PIE_ICON[what]); o.what = what; o.joint = jn
    for what in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT"): entry(what)
    layout.separator()
    for kind, what in (("loc", "KEY_CONTACT_LOC"), ("rot", "KEY_CONTACT_ROT")):
        held = any(c["kind"] == kind for c in here)
        line(what, "already held on frame %d" % f if held else ("only Pin location on an end point" if (end_pt and kind == "rot") else None))
    starts = [c for c in here if c["a"] < f]; open_ = starts   # V66 (item 2): as in the pie
    line("END_CONTACT", None if open_ else ("no contact holds it on frame %d" % f if not here else "it starts on this frame: remove it"))   # V66 (item 2)
    layout.separator()
    line("REMOVE_CONTACT", None if here else "no contact on frame %d" % f)
    line("REMOVE_JOINT_CONTACTS", None if mine else "none on this joint")
    line("REMOVE_ALL_CONTACTS", None if allc else "none in the rig", label="Remove All Contacts (%d)" % len(allc))
    layout.separator()
    entry("CLEAR_JOINT"); entry("CLEAR_ALL")


PRESS_TIMEOUT_S = 2.0   # V611 (S2): the right press waits at most this long for its release


class PUPPET_OT_context_press(bpy.types.Operator):  # V611 (H2)
    """On a keymap that has its own plain right-button PRESS item (Blender: context menu / right-click select) that item would run before the tool's right CLICK: the tool takes the press and does nothing with it, the click that follows opens the tool's menu (puppet.context_open)."""
    bl_idname = "puppet.context_press"; bl_label = "Puppet right press"; bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        import v611_gestures as G_; return usable(context) and CORE.drag is None and rmb_mode(context) == "MENU" and G_.rmb_press_clash()

    def invoke(self, context, event):   # no click event follows a consumed press here (measured on the Blender keymap): wait for the release and open the menu ourselves; a drag of more than the threshold is not a click and ends it (the press is consumed: no orbit from this press on such a keymap)
        # V611 (S2): the 6 px are scaled by the UI scale and by Preferences > Input > Drag Threshold; a timer ends the wait when the release never arrives (Alt+Tab with the button down)
        self.x0, self.y0 = event.mouse_x, event.mouse_y
        self.thr = max(6.0, 2.0 * getattr(context.preferences.inputs, "drag_threshold_mouse", 3)) * max(1.0, context.preferences.system.ui_scale)
        self.timer = context.window_manager.event_timer_add(0.1, window=context.window); self.t_end = time.monotonic() + PRESS_TIMEOUT_S
        context.window_manager.modal_handler_add(self); return {'RUNNING_MODAL'}

    def _end(self, context, ret):
        try: context.window_manager.event_timer_remove(self.timer)   # V611 (S2): the timer goes on every way out
        except Exception: pass
        return ret

    def modal(self, context, event):
        # V611 (S2): only the mouse move and the right button are the operator's business, EVERYTHING else (keys, wheel, Ctrl+S, timers, other buttons) goes on to the normal handlers; it was RUNNING_MODAL for all and could leave the viewport dead
        if event.type == 'RIGHTMOUSE' and event.value == 'RELEASE':
            if abs(event.mouse_x - self.x0) + abs(event.mouse_y - self.y0) <= self.thr: bpy.ops.puppet.context_open('INVOKE_DEFAULT')
            return self._end(context, {'FINISHED'})
        if event.type == 'MOUSEMOVE' and abs(event.mouse_x - self.x0) + abs(event.mouse_y - self.y0) > self.thr: return self._end(context, {'FINISHED'})
        if event.type == 'ESC' or event.type == 'WINDOW_DEACTIVATE': return self._end(context, {'CANCELLED', 'PASS_THROUGH'})
        if event.value == 'PRESS' and event.type in {'LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE'}: return self._end(context, {'CANCELLED', 'PASS_THROUGH'})   # another button went down: the release was lost
        if time.monotonic() > self.t_end or CORE.drag is not None: return self._end(context, {'CANCELLED', 'PASS_THROUGH'})   # short timeout: a press this long is no click
        return {'PASS_THROUGH'}   # V611 (S2): PASS_THROUGH alone keeps the modal alive AND lets every other handler see the event; RUNNING_MODAL | PASS_THROUGH is 'modal unhandled, break' in the event loop and the wheel never reached the view (measured)


class PUPPET_OT_context_open(bpy.types.Operator):  # V64 (item 1)
    bl_idname = "puppet.context_open"; bl_label = "Puppet context menu"; bl_description = "Open the context menu of the joint under the mouse (Right-click setting: Context Menu)"; bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context): return usable(context) and CORE.drag is None and rmb_mode(context) == "MENU"   # V64 (item 1): with Pie Menu this item does not exist for the event (the click goes on to Bforartists' own right-click)

    def invoke(self, context, event):
        C = CORE; Pw = context.window_manager.puppet_w5; sc = max(0.8, context.preferences.system.ui_scale); mx, my = event.mouse_region_x, event.mouse_region_y
        j = C.pick(context.region, context.region_data, mx, my, DOT_PX * sc if Pw.surface_drag else KEY_PX)   # same pick as the pie (joint dot first, then the skin)
        if j is None and Pw.surface_drag:
            try:
                hit = C.skin_hit(context.region, context.region_data, mx, my); j = hit["joint"] if hit is not None else None
            except Exception as e: print("puppet skin pick error:", repr(e))
        if j is None:   # V611 (G3): empty space: the tool's own menu (Level, Elastic, Clear All, Remove All Contacts), not Blender's Pose menu; title "Puppet Pose" (no joint)
            C.pie_joint = None; C.say("Menu: no joint")
            context.window_manager.popup_menu(lambda menu, ctx: draw_context_menu(menu.layout, CORE, None), title="Puppet Pose", icon='NONE'); return {'FINISHED'}
        jn = C.R.S.names[j]; C.pie_joint = jn; C.active = jn   # stored now: the entries act on this joint, not on the hover of the moment they are clicked
        C.say("Menu: %s" % V57.pretty(jn))
        context.window_manager.popup_menu(lambda menu, ctx: draw_context_menu(menu.layout, CORE, CORE.pie_joint), title=V57.pretty(jn), icon='NONE')   # title = the joint name, no icon
        return {'FINISHED'}


_classes = (PuppetW5Props, PUPPET_MT_pie, PUPPET_OT_pie_action, PUPPET_OT_pie_open, PUPPET_OT_context_press, PUPPET_OT_context_open, PUPPET_OT_hover, PUPPET_OT_drag, PUPPET_OT_toggle, PUPPET_OT_reset_pose, PUPPET_OT_hold, PUPPET_OT_hold_remove, PUPPET_OT_range, PUPPET_OT_contact_delete, PUPPET_OT_bake, PUPPET_OT_bake_remove, PUPPET_OT_contacts_merge, VIEW3D_PT_puppet_w5, VIEW3D_PT_puppet_overlay)  # V57 (B1, B2); V65 (note 9): the Overlays > Puppet sub-panel (after the sidebar panel, registered/unregistered with it)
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
    C.mem = None; C.dirty = True; C.R.base = None; C.undo_flag = True; C.edit_note = ""  # V58 (item 4): the next check after an undo does not move plants
    if getattr(C, "skin", None) is not None: C.skin.reset_items()  # V57 (A1): the Blender data are new objects after an undo  # V58 (item 7)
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
    if CORE.ready:
        sk = getattr(CORE, "skin", None)
        if sk is not None: sk.invalidate()  # V58 (item 6): a frame change does not fire depsgraph_update_post either: the evaluated mesh of the section tint is stale until it is invalidated here (the tint stayed on the previous frame's pose while scrubbing)
    if CORE.ready: CORE.check_due = True; CORE.dirty = True  # R56b: a frame change does not fire depsgraph_update_post; mark the cached overlay positions stale  # R55 (item 1): the animated rig may have moved: the next tick / press compares it with what the tool wrote


@persistent
def _save_pre(*a):  # R54 (finding 5): the file is written with the rig bones and the meta-rig shown (never saved hidden); the timer hides them again after the save
    C = CORE
    if not C.ready: return
    try: _give_back(overlay=True)
    except Exception as e: print("puppet save_pre:", repr(e))


@persistent
def _save_post(*a):  # R55 (item 6)
    """after a Save As the open file is another one: remember its path, so that File > Revert (load_post compares the path) keeps the tool on instead of switching it off silently"""
    if CORE.ready: CORE.filepath = bpy.data.filepath


@persistent
def _load_post(*a):  # R54 (finding 4)
    """a file was loaded (File > Open, Revert, Recover): bind to the new data. Same file (Revert): the tool goes on, the pins come from the file. Another file, or one without the map's armature: the tool switches itself off (nothing is hidden or unhidden by name)"""
    C = CORE
    if not C.ready: return
    try:
        C.bones_hidden = False; C.bones_saved = {}; C.objs_hidden = []; C.tool_was_active = False; C.leave_P = None; C.mem = None; C.drag = None; C.dirty = True; C.check_due = False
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
def _depsgraph(*a):  # W5  R54: @persistent
    CORE.dirty = True
    sk = getattr(CORE, "skin", None)
    if sk is not None: sk.invalidate()  # V57 (A1): the evaluated mesh (positions, BVH, section arrays) is rebuilt at the next ask, not here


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
        try: V60.reenter(C)  # V60 (item 2): the tool is the one acting again: read the contacts from the (possibly edited) keys, plants = the joint's place on the first frame; nothing is written
        except Exception as e: print("puppet re-entry contacts:", repr(e))
        try: C.check_pins("tool")
        except Exception as e: print("puppet re-entry:", repr(e))
        C.mem = None; C.dirty = True
    elif now and C.check_due and C.drag is None:          # R54 (finding 3): frame changed, or an undo / redo happened. R55 (item 1): one rule for all of them
        try: C.check_pins("frame / undo")
        except Exception as e: print("puppet frame check:", repr(e))
        C.mem = None; C.dirty = True
    # V58 (item 5): "Bake when leaving the tool" is gone: it would have added keys without being asked (holds are offered, never added silently) and it ignored the chosen method; the hold buttons of the sidebar do the job
    if now and C.drag is None and C.tracks and not bpy.context.screen.is_animation_playing:  # V58 (item 3): classify what can hold each ranged joint (outside the draw code: it steps through the frames)
        try: C.refresh_offers()
        except Exception as e: print("puppet offers:", repr(e))
    if C.tool_was_active and not now and C.drag is None:   # V61w (item 3): the tool was left: "Bake when leaving puppet mode" (never while posing)
        try:
            import puppet_v61_live as LIVE_; LIVE_.on_leave_tool(C, bool(P.bake_on_leave))
        except Exception as e: print("puppet bake on leave:", repr(e))
    try:
        import puppet_v61_live as LIVE_; LIVE_.sync(C)   # V61w (item 3): keys changed since the last look: contacts, plants and the bake state are read again and the hold of this frame is shown
    except Exception as e:
        if not getattr(C, "_live_err", None): C._live_err = repr(e); print("puppet live sync error:", repr(e))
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
                (_save_pre, bpy.app.handlers.save_pre), (_save_post, bpy.app.handlers.save_post), (_load_post, bpy.app.handlers.load_post)]  # R54 (findings 3, 4, 5)
_registered = [False]


def register(map_path, tmp_dir, mode="keep", solver="PUPPET", use_tool=True):  # W5
    if _registered[0]: unregister()  # R54 (finding 4): a second register() starts clean instead of failing with "already registered" (the first call's handlers, classes, tool and timer are removed first)
    CORE.setup(map_path, tmp_dir, mode, solver)
    for c in _classes:
        try: bpy.utils.register_class(c)
        except ValueError: bpy.utils.unregister_class(c); bpy.utils.register_class(c)
    bpy.types.WindowManager.puppet_w5 = bpy.props.PointerProperty(type=PuppetW5Props)
    _handle.append(bpy.types.SpaceView3D.draw_handler_add(_draw_overlay, (), 'WINDOW', 'POST_PIXEL'))
    _handle.append(bpy.types.SpaceView3D.draw_handler_add(_draw_sections, (), 'WINDOW', 'POST_VIEW'))  # V57 (A1): the 3D tint of the sections
    for f, lst in _HANDLERS:
        if f not in lst: lst.append(f)
    if bpy.app.timers.is_registered(_watch): bpy.app.timers.unregister(_watch)
    bpy.app.timers.register(_watch, first_interval=0.5, persistent=True)  # V54: was 1.0
    V60.register(CORE)  # V59 (item 6): the handlers and the slow timer of the contacts stay while the add-on is registered, with or without the tool
    try: soft_limit_apply(bpy.context.window_manager.puppet_w5.soft_limits)   # V66 (item 5): the default (0.5) goes to the solver and to PUPPET_SOFT_LIMITS at the start
    except Exception as e: print("puppet soft limits start:", repr(e))
    info = dict(tool=False)
    if use_tool:
        try:
            bpy.utils.register_tool(PuppetTool, after={"builtin.relax"}, separator=False, group=True)   # V611 (P5): a top level button directly after the pose tools group (Breakdowner / Push / Relax), not inside the select group: group=True makes a group of one, which the toolbar shows as a plain button; info["tool"] = True
        except Exception as e: info["tool_error"] = repr(e)
    _registered[0] = True
    return info


def unregister():  # W5
    try: V60.unregister()  # V59 (item 6)
    except Exception: pass
    try: _give_back(overlay=True)  # R54 (finding 5): the rig bones and the other armatures come back
    except Exception: pass
    if bpy.app.timers.is_registered(_fade_tick): bpy.app.timers.unregister(_fade_tick)  # V58 (item 11)
    CORE.fade_timer = False; CORE.hover_fade.clear(); CORE.jfade.alpha = {}; CORE.jfade.t_last = None; CORE.fade.alpha = {}; CORE.fade.t_last = None  # V65 (note 8): both fades are cleared;  RV63 (finding 33): the joint highlight state does not outlive the add-on
    _sdf.update(sh=None, batch=None, ok=None)  # RV65 (finding 10): the SDF shader and its quad are released with the add-on (a new register builds them again)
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
