"""v611_gestures.py - V611 (H1, H2): the ONE table of the Puppet Pose mouse gestures, and the check of which of them are live on the active keymap.

TABLE is the mapping (the C++ port and other keymaps read this, nothing else lists it):
    left drag               move            Ctrl + left drag      rotate          Alt + left drag      twist
    Ctrl + right drag       scale           Alt + right drag      bend (bendy bones)
    Shift held BEFORE the press + left drag  smooth     (Shift pressed during a drag = Fine, on every gesture)
    plain right click       the tool's context menu (over a joint, a skin point or empty space), plain wheel = navigation, Ctrl + wheel = level.
Rule (H2): NAVIGATION WINS. A gesture is "lost" when the active keyconfig, or Preferences > Input > Emulate 3 Button Mouse, uses the same button + modifiers for viewport
navigation (orbit / pan / zoom / dolly). A lost gesture is never taken by the tool (its keymap item and the modal layer pass the event on), it is left out of the hint text, and its mode stays reachable
through the header buttons. Found from the keymap ITEMS of the USER keyconfig (Preferences edits and add-on items included) and the preference, at tool start (lost(refresh=True)) and again while the tool runs (poll()), never from the keyconfig's name."""
import time
import bpy

# id, mode, button, ctrl, alt, shift, text for the hint line, what the header tooltip says
TABLE = (
    dict(id="move",   mode="MOVE",   button="LEFT",  ctrl=False, alt=False, shift=False, text="Drag: move",                 tip="drag"),
    dict(id="rotate", mode="ROTATE", button="LEFT",  ctrl=True,  alt=False, shift=False, text="Ctrl-drag: rotate",          tip="Ctrl + left mouse button"),
    dict(id="twist",  mode="TWIST",  button="LEFT",  ctrl=False, alt=True,  shift=False, text="Alt-drag: twist",            tip="Alt + left mouse button"),
    dict(id="scale",  mode="SCALE",  button="RIGHT", ctrl=True,  alt=False, shift=False, text="Ctrl + right drag: scale",   tip="Ctrl + right mouse button"),
    dict(id="bend",   mode="BEND",   button="RIGHT", ctrl=False, alt=True,  shift=False, text="Alt + right drag: bend",     tip="Alt + right mouse button"),
    dict(id="smooth", mode="SMOOTH", button="LEFT",  ctrl=False, alt=False, shift=True,  text="Shift-drag: smooth",         tip="Shift held before you press"),
)
BY_ID = {g["id"]: g for g in TABLE}
BY_MODE = {g["mode"]: g for g in TABLE}
NAV_OPS = {"view3d.rotate", "view3d.move", "view3d.zoom", "view3d.dolly", "view3d.view_roll", "view3d.view_orbit", "view3d.view_pan", "view3d.zoom_border", "view3d.navigate"}
_cache = {}


def _fingerprint():
    # V611 (S1): the preference part only (cheap, per event). It no longer holds the keyconfig's NAME: the keymap ITEMS are read by scan() at the tool start and by poll() while the tool runs
    pr = bpy.context.preferences.inputs
    return (bool(pr.use_mouse_emulate_3_button), getattr(pr, "mouse_emulate_3_button_modifier", ""))


def _mod_ok(val, want):
    """V611 (S1): a keymap item modifier is an int: -1 = ANY (matches both held and not held), 0 = not held, 1 = held. bool(-1) is True, which read an 'Ctrl any, Alt' orbit as Ctrl + Alt"""
    return val == -1 or bool(val) == want


def _kmi_matches(kmi, g):
    """V611 (S1): does this keymap item fire on the gesture's button + modifiers? hyper and oskey must be free (or ANY); an item that needs another KEY held (key_modifier) never fires on a plain drag"""
    if getattr(kmi, "key_modifier", "NONE") not in ("NONE", ""): return False
    return (_mod_ok(kmi.ctrl, g["ctrl"]) and _mod_ok(kmi.alt, g["alt"]) and _mod_ok(kmi.shift, g["shift"])
            and _mod_ok(kmi.oskey, False) and _mod_ok(getattr(kmi, "hyper", 0), False))


def _keymaps(names):
    """V611 (S1): [(keymap name, keymap)] as the user really has them: keyconfigs.user holds the preset PLUS the Preferences edits and the add-on items (an item the user switched off is inactive there). Only a keymap the
    user config lacks falls back to the add-on and then the active (preset) config. Before this the preset (keyconfigs.active) was read: a rebound orbit was never seen"""
    kcs = bpy.context.window_manager.keyconfigs; out = []
    for kmn in names:
        for kc in (kcs.user, kcs.addon, kcs.active):
            km = kc.keymaps.get(kmn) if kc else None
            if km is not None: out.append((kmn, km)); break
    return out


def scan():
    """{gesture id: reason} for every gesture whose button + modifiers the viewport navigation uses on the user's keymap / preference"""
    out = {}
    pr = bpy.context.preferences.inputs
    items = []
    for kmn, km in _keymaps(("3D View", "3D View Generic", "Window", "Screen")):
        for kmi in km.keymap_items:
            if kmi.active and kmi.idname in NAV_OPS and kmi.type in {"LEFTMOUSE", "RIGHTMOUSE"} and kmi.value in {"PRESS", "CLICK_DRAG", "ANY", "CLICK"}: items.append((kmn, kmi))
    for g in TABLE:
        if g["id"] == "move": continue   # a plain left drag is the tool's by definition (the tool owns the plain left button)
        btn = g["button"] + "MOUSE"
        for kmn, kmi in items:
            if kmi.type != btn: continue
            if _kmi_matches(kmi, g):   # V611 (S1): was bool(ctrl) == ... or bool(kmi.any): ANY (-1) and hyper / key_modifier were misread
                out[g["id"]] = "%s: %s on %s%s%s" % (kmn, kmi.idname, "Ctrl+" if kmi.ctrl else "", "Alt+" if kmi.alt else "", btn); break
    if pr.use_mouse_emulate_3_button and getattr(pr, "mouse_emulate_3_button_modifier", "ALT") == "ALT" and "twist" not in out:
        out["twist"] = "Preferences > Input > Emulate 3 Button Mouse: Alt + left button = orbit"
    return out


PLAIN = dict(ctrl=False, alt=False, shift=False)


def _clash_scan():
    hit = False
    for kmn, km in _keymaps(("3D View", "3D View Generic", "Pose", "Object Mode", "Window", "Screen")):
        for kmi in km.keymap_items:
            if kmi.active and kmi.type == "RIGHTMOUSE" and kmi.value == "PRESS" and _kmi_matches(kmi, PLAIN): hit = True   # V611 (S1): ANY (-1) counts as firing on a plain press
    return hit


def poll(force=False):
    """V611 (S1): re-read the keymap while the tool runs (the face bridge's watch timer calls this every tick; the scan runs at most once a second). True when the answer changed"""
    now = time.monotonic()
    if not force and now - _cache.get("t", 0.0) < 1.0: return False
    _cache["t"] = now
    old = (_cache.get("lost"), _cache.get("rclash")); _cache["lost"] = scan(); _cache["rclash"] = _clash_scan(); _cache["key"] = _fingerprint()
    return old != (_cache["lost"], _cache["rclash"])


def lost(refresh=False):
    key = _fingerprint()
    if refresh or _cache.get("key") != key or "lost" not in _cache: poll(force=True)   # V611 (S1): a preference change (Emulate 3 Button) or a start re-reads the keymap; the keymap items are re-read by poll() in the watch
    return _cache["lost"]


def rmb_press_clash():
    """True when the user's keymap has a plain right-button PRESS item in the 3D view / mode keymaps (Blender's own context menu or right-click select): that item would run before the tool's
    right CLICK, so on such a keymap the tool also takes the press (puppet.context_press) and opens its menu on the release"""
    if "rclash" not in _cache: poll(force=True)   # V611 (S1): same cache as lost(): read at the start and by poll(), no longer keyed on the keyconfig's name
    return _cache["rclash"]


def is_live(gid): return gid not in lost()


def gesture_of_event(event):
    """the gesture id a press event belongs to, or None (right button needs exactly Ctrl or Alt; the left one Ctrl / Alt / Shift)"""
    b = "LEFT" if event.type == 'LEFTMOUSE' else "RIGHT" if event.type == 'RIGHTMOUSE' else None
    if event.oskey or getattr(event, "hyper", False): return None   # V611 (N8): Cmd / Hyper + drag is never one of the gestures (it counted as a plain move on macOS)
    for g in TABLE:
        if g["button"] == b and g["ctrl"] == bool(event.ctrl) and g["alt"] == bool(event.alt) and g["shift"] == bool(event.shift): return g["id"]
    return None


def hint_text(menu=True):
    """the hint line (bottom of the 3D view): only the gestures that are live"""
    parts = [g["text"] for g in TABLE if g["id"] not in lost() and g["id"] != "smooth"]
    return "  -  ".join(parts + (["Shift-drag: smooth"] if is_live("smooth") else []) + ["Double-click: pin", "Right-click: " + ("context menu" if menu else "pie menu")])


def tip(mode, base):
    """enum tooltip of a mode: its gesture from the table"""
    g = BY_MODE.get(mode)
    return base if g is None or g["id"] in ("move",) else "%s (%s)" % (base, g["tip"])


def legend():
    """[(gesture text, live)] for the sidebar legend"""
    return [(g["text"], g["id"] not in lost()) for g in TABLE]
