"""V54 test bodies (shared by tests_headless.py, probe_undo_v54.py and probe_v54.py): they use the globals of those scripts (C, R, S, J, KIND, PW, np, bpy, do_drag, reset, ...)."""
OFFS = [("up", 0.30), ("fwd", 0.2)]
SIX = ["hips", "head", "hand_L", "hand_R", "foot_L", "foot_R"]

def rigP(): R.rebind(); return R.joint_world()[0]

def pin_vs_rig(tag=""):
    """pin captured by C.toggle PIN_LOC for each of six joints now (from memory or read_pose) vs rig joint, in mm (scene units)"""
    P = rigP(); out = {}; saved = dict(C.pins); C.pins = {}
    for n in SIX: C.toggle(J[n], "PIN_LOC")           # exactly what the P key does
    for n in SIX:
        j = S.idx[J[n]]; out[n] = float(np.linalg.norm(R.to_world(C.pins[J[n]]["loc"]) - R.to_world(P[j])) * 1e3)   # captured pin vs the rig joint (= the marker)
    C.pins = saved
    return dict(mm=out, worst=max(out.values()))


PUSH_PIN = os.environ.get("PUSH_PIN", "1") == "1"   # does placing a pin make its own undo step (v5.4: yes; v5.3: no)
HAS_V54 = hasattr(C, "save_pins")

def push(msg): bpy.ops.ed.undo_push(message=msg)

def undo_n(n=1, redo=False):
    for _ in range(n):
        (bpy.ops.ed.redo if redo else bpy.ops.ed.undo)()
    R.rebind(); PW._after_undo()

def pins_snapshot():
    return {jn: dict(loc=None if st["loc"] is None else np.array(st["loc"], float), rot=None if st["rot"] is None else np.array(st["rot"], float), stop=bool(st["stop"]), lrot=bool(st["lrot"])) for jn, st in C.pins.items()}

def pins_diff(a, b):
    """max distance (mm, scene units) of pin positions between two pin snapshots; 'set differs' if the joints/flags differ"""
    if set(a) != set(b): return dict(mm=None, set_differs=sorted(set(a) ^ set(b)))
    worst = 0.0
    for jn in a:
        x, y = a[jn], b[jn]
        if (x["loc"] is None) != (y["loc"] is None) or (x["rot"] is None) != (y["rot"] is None) or x["stop"] != y["stop"] or x["lrot"] != y["lrot"]: return dict(mm=None, set_differs=[jn + " flags"])
        if x["loc"] is not None: worst = max(worst, float(np.linalg.norm(R.to_world(x["loc"]) - R.to_world(y["loc"])) * 1e3))
        if x["rot"] is not None: worst = max(worst, float(np.abs(x["rot"] - y["rot"]).max()))
    return dict(mm=worst, set_differs=[])

def pin(jn, what="PIN_LOC"):
    C.toggle(J[jn], what)
    if HAS_V54: C.save_pins()
    if PUSH_PIN: push("pin " + jn)

def start():
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all(); C.mem = None
    if HAS_V54: C.save_pins()
    push("start")

def drag_push(jn, offs, n=20):
    d = do_drag(J[jn], offs, n=n)
    if HAS_V54: C.save_pins()
    push("drag " + jn); return d

def jp(jn): R.rebind(); return R.to_world(R.joint_world()[0])[S.idx[J[jn]]].copy()
def allp(): R.rebind(); return R.to_world(R.joint_world()[0]).copy()

def scenario(name, pins, first_drag, watch, then_drag, with_second=False):
    """pins: [(joint, what)] placed first; first_drag: (joint, offsets) = the drag that will be undone; Ctrl+Z; then_drag: another drag; watch: the joint whose position is measured"""
    start()
    for jn, w in pins: pin(jn, w)
    a0 = allp(); p0 = pins_snapshot(); joint0 = jp(watch)
    drag_push(*first_drag); a1 = allp(); p1 = pins_snapshot(); moved = float(np.linalg.norm(jp(watch) - joint0) * 1e3)
    undo_n(1); a2 = allp(); p2 = pins_snapshot()
    r = dict(watch=watch, pins=pins, first_drag=first_drag[0], watch_moved_by_first_drag_mm=moved,
             pose_after_undo_vs_before_drag_mm=float(np.linalg.norm(a2 - a0, axis=1).max() * 1e3), pins_after_undo_vs_before_drag=pins_diff(p2, p0), pins_after_drag_vs_before_drag=pins_diff(p1, p0))
    drag_push(*then_drag); a3 = allp()
    r["watch_after_next_drag_vs_before_first_drag_mm"] = float(np.linalg.norm(jp(watch) - joint0) * 1e3)
    r["watch_after_next_drag_vs_after_first_drag_mm"] = float(np.linalg.norm(jp(watch) - jp_after(a1, watch)) * 1e3)
    # redo: Ctrl+Shift+Z goes back to the state after the (second) drag? no: redo history was cut by the new drag. Test redo separately below.
    return r

def jp_after(a, jn): return R.to_world(a)[S.idx[J[jn]]] if False else a[S.idx[J[jn]]]

def redo_case():
    start(); pin("foot_L"); a0 = allp(); p0 = pins_snapshot()
    drag_push("foot_L", [("up", 0.12), ("fwd", 0.15)]); a1 = allp(); p1 = pins_snapshot()
    undo_n(1); a2 = allp(); p2 = pins_snapshot(); undo_n(1, redo=True); a3 = allp(); p3 = pins_snapshot()
    undo_n(1)
    return dict(undo_pose_mm=float(np.linalg.norm(a2 - a0, axis=1).max() * 1e3), undo_pins=pins_diff(p2, p0), redo_pose_mm=float(np.linalg.norm(a3 - a1, axis=1).max() * 1e3), redo_pins=pins_diff(p3, p1))

def pin_step_case():
    """undo of the pin placement itself: pin foot_L, then Ctrl+Z once: pin gone (v5.4) / the previous start state"""
    start(); pin("foot_L"); n1 = len(C.pins); undo_n(1); return dict(pins_before_undo=n1, pins_after_undo=len(C.pins))


def run_undo():
    out = {}
    FOOT = "foot_L"
    out["A foot pinned, the foot itself dragged (its pin is captured again at the release), undo, then drag the right hand"] = scenario("A", [(FOOT, "PIN_LOC")], (FOOT, [("up", 0.15), ("fwd", 0.20)]), FOOT, ("hand_R", [("up", 0.25), ("fwd", 0.1)]))
    out["B both feet pinned, hips dragged, undo, then drag the right hand"] = scenario("B", [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC")], ("hips", [("down", 0.12), ("right", 0.15)]), "foot_L", ("hand_R", [("up", 0.25), ("fwd", 0.1)]))
    out["C both feet pinned, right foot dragged, undo, then drag the hips"] = scenario("C", [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC")], ("foot_R", [("up", 0.10), ("fwd", 0.15)]), "foot_R", ("hips", [("down", 0.08), ("left", 0.1)]))
    out["redo"] = redo_case(); out["pin_placement_step"] = pin_step_case()
    out["_push_pin_step"] = PUSH_PIN; out["_has_v54"] = HAS_V54
    return out

OFFCASES = [("hips down 350 (crouch)", "hips", [("down", 0.35), ("fwd", 0.05)]), ("hand_L to right knee, feet pinned", "hand_L", [("fwd", 0.12), ("down", 0.55), ("left", -0.10)]), ("hand_R up/fwd", "hand_R", [("up", 0.3), ("fwd", 0.3)]),
            ("hips right 150 down 100", "hips", [("down", 0.1), ("right", 0.15)]), ("foot_L up fwd", "foot_L", [("up", 0.25), ("fwd", 0.2)]), ("foot_R up 400", "foot_R", [("up", 0.40), ("fwd", 0.1)]),
            ("head down fwd", "head", [("down", 0.12), ("fwd", 0.12)])]

def held_after_drag():
    """pins on all six joints, placed now (remembered pose dropped); the drawn marker (Core.joint_positions, what the overlay uses), the captured pin and the evaluated rig joint are compared; then the chest is dragged 100 mm
    and the six joints are measured again: how far each one slipped from its pin and how far it moved on screen"""
    saved = dict(C.pins); C.pins = {}
    for n in SIX: C.toggle(J[n], "PIN_LOC")
    C.dirty = True; Pm = np.array(C.joint_positions()); P0 = allp(); cap = {n: R.to_world(C.pins[J[n]]["loc"]) for n in SIX}
    marker_vs_pin = {n: float(np.linalg.norm(Pm[S.idx[J[n]]] - cap[n]) * 1e3) for n in SIX}
    marker_vs_rig = {n: float(np.linalg.norm(Pm[S.idx[J[n]]] - P0[S.idx[J[n]]]) * 1e3) for n in SIX}
    do_drag(J["chest"], [("fwd", 0.10), ("up", 0.03)], n=14); P1 = allp()
    slip = {n: float(np.linalg.norm(P1[S.idx[J[n]]] - cap[n]) * 1e3) for n in SIX}; moved = {n: float(np.linalg.norm(P1[S.idx[J[n]]] - P0[S.idx[J[n]]]) * 1e3) for n in SIX}
    C.pins = saved; C.mem = None
    return dict(marker_vs_pin_mm=marker_vs_pin, marker_vs_rig_mm=marker_vs_rig, slip_from_pin_after_chest_drag_mm=slip, moved_on_screen_by_chest_drag_mm=moved,
                worst_marker_vs_pin=max(marker_vs_pin.values()), worst_slip=max(slip.values()), worst_moved=max(moved.values()))


def run_offsets():
    """the pin a user would place now (C.toggle PIN_LOC) vs the joint as the rig shows it (= where the marker is drawn), on six joints, after each drag, with the remembered pose dropped (as after an undo or a hand edit)"""
    out = {}
    for name, jn, offs in OFFCASES:
        reset()
        if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
        if name.startswith("hand_L to") or name.startswith("hips") or name.startswith("head"): C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC")
        do_drag(J[jn], offs, n=24); C.mem = None
        out[name] = pin_vs_rig(); out[name].update(held_after_drag())
    reset(); return out
