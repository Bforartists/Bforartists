"""v5.7 review, Feature A items 2 + 3 (reviewer's own): surface drags with the window clock and hand-like mouse paths, through an emulated camera (a_common.Cam).
bforartists -b <copy> --python a_drag.py -- <code> <plain|rigify> <out> <tag> [only=prefix,...] [yaw=28]"""
import sys, os, json, math, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[0], A_[1], A_[2], A_[3]; OPT = dict(a.split("=", 1) for a in A_[4:] if "=" in a)
G = A.init(KIND, CODE, OUT); C, R, S, J, PW, V57, r5 = G["C"], G["R"], G["S"], G["J"], G["PW"], G["V57"], G["r5"]
YAW = float(OPT.get("yaw", 28)); ONLY = OPT.get("only")
res = dict(kind=KIND, code=CODE, yaw=YAW, cases={})
def want(n): return ONLY is None or any(n.startswith(x) for x in ONLY.split(","))
def case(n, d): res["cases"][n] = d; print(TAG, n, json.dumps(A.clean(d), default=str)[:1500], flush=True)
def ix(k): return S.idx[J[k]]
up = A.unit(R.up); fwd = A.unit(R.fwd); lat = np.cross(up, fwd)     # lat = character's left


def fresh(pins=(), rots=(), locks=()):
    r5.reset("fk"); C.pins = {}; C.tracks = {}; C.mem = None; bpy.context.scene.tool_settings.use_keyframe_insert_auto = False
    for k in pins: C.toggle(J[k], "PIN_LOC")
    for k in rots: C.toggle(J[k], "PIN_ROT")
    for k, what in locks: C.toggle(J[k], what)
    bpy.ops.ed.undo_push(message="fresh")


def drag_case(name, sec, disp, pins=(), rots=(), locks=(), mode0="auto", mode_at=None, seed=1, t_along=0.45, noise=(0.8, 2.0), overshoot=True, cam=None, **kw):
    fresh(pins, rots, locks); cam = cam or A.Cam(yaw=YAW); rng = np.random.default_rng(seed)
    pix, hit = A.section_pixel(cam, ix(sec), t_along=t_along)
    if pix is None: case(name, dict(error="no skin pixel for section %s" % J[sec])); return None
    end = cam.px(hit["hit"] + disp)[0]; ev = A.px_path(np.array(pix), end, rng, noise_px=noise, overshoot=overshoot)
    o = A.wdrag(cam, pix, ev, surface=True, mode0=mode0, mode_at=mode_at, **kw); o["press_px"] = pix; o["mouse_px"] = float(np.linalg.norm(end - np.array(pix)))
    return o


def rel(P, D, k, ref): return D[ix(ref)].T @ (P[ix(k)] - P[ix(ref)])
def mm(a, b): return round(float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3), 2)
def twists(o, keys): return {k: round(A.twist_deg(ix(k), o["_D0"], o["_D1"]), 1) for k in keys if k in J}


# ---- 2: chest pulled sideways (hips pinned / feet pinned P+O as animators do / hips + feet)
if want("2"):
    for lab, pins, rots in (("hips pinned", ["hips"], []), ("feet pinned P+O", ["foot_L", "foot_R", "toe_L", "toe_R"], ["foot_L", "foot_R"]), ("feet pinned P only", ["foot_L", "foot_R"], [])):
        for seed in (1, 2):
            o = drag_case("2 chest 150 mm sideways, %s, seed %d" % (lab, seed), "chest", lat * 0.15, pins, rots, seed=seed)
            if o is None or "error" in o:
                if o: case("2 chest %s s%d" % (lab, seed), o)
                continue
            P0, D0, P1, D1 = o["_P0"], o["_D0"], o["_P1"], o["_D1"]
            o.update(twist=twists(o, ("spine", "spine1", "chest")), chest_rot_deg=round(A.rot_deg(D0[ix("chest")], D1[ix("chest")]), 1),
                     hands_vs_chest_mm={h: mm(rel(P1, D1, h, "chest"), rel(P0, D0, h, "chest")) for h in ("hand_L", "hand_R", "head")},
                     hips_moved_mm=mm(P1[ix("hips")], P0[ix("hips")]))
            case("2 chest 150 mm sideways, %s, seed %d" % (lab, seed), o)
    # upper arm, thigh, head, forearm (auto mode), feet pinned
    for name, sec, disp, pins in (("2 upper arm R pulled down 150 mm", "uarm_R", -up * 0.15, ["foot_L", "foot_R"]), ("2 thigh L pulled forward 150 mm", "thigh_L", fwd * 0.15, ["foot_R", "hips"]),
                                  ("2 head pulled sideways 100 mm", "head", lat * 0.10, ["foot_L", "foot_R"]), ("2 forearm L pulled up 100 mm", "elbow_L", up * 0.10, ["foot_L", "foot_R"])):
        o = drag_case(name, sec, disp, pins)
        if o is None or "error" in o:
            if o: case(name, o)
            continue
        o.update(section_rot_deg=round(A.rot_deg(o["_D0"][ix(sec)], o["_D1"][ix(sec)]), 1), section_twist_deg=round(A.twist_deg(ix(sec), o["_D0"], o["_D1"]), 1)); case(name, o)

# ---- 2s: small drags (5 mm on the skin): small motion, no jump at the first move
if want("2s"):
    for sec, pins in (("chest", ["hips"]), ("chest", ["foot_L", "foot_R"]), ("uarm_R", ["foot_L", "foot_R"]), ("thigh_L", ["foot_R", "hips"]), ("head", ["hips"]), ("elbow_L", ["hips"]), ("hips", ["foot_L", "foot_R"]), ("hand_R", ["hips"])):
        for k, dv in enumerate((lat * 0.005, up * 0.005, fwd * 0.005)):
            o = drag_case("2s %s 5 mm dir%d pins %s" % (sec, k, "+".join(pins)), sec, dv, pins, noise=(0.1, 0.3), overshoot=False, seed=10 + k)
            if o is None or "error" in o:
                if o: case("2s %s dir%d" % (sec, k), o)
                continue
            o.update(section_rot_deg=round(A.rot_deg(o["_D0"][ix(sec)], o["_D1"][ix(sec)]), 2)); case("2s %s 5 mm dir%d pins %s" % (sec, k, "+".join(pins)), o)

# ---- 2d: do no harm: press without move, 1 px tremor that returns, Esc, undo; pins and locks elsewhere hold
if want("2d"):
    sc = bpy.context.scene
    for lab, ev in (("press without move", [("pause", 300)]), ("1 px tremor, back to the start", "tremor")):
        fresh(["hips"]); sc.tool_settings.use_keyframe_insert_auto = True; cam = A.Cam(yaw=YAW); pix, hit = A.section_pixel(cam, ix("chest"))
        if ev == "tremor": x, y = pix; ev = [("mv", (x + 1, y)), ("mv", (x + 1, y + 1)), ("mv", (x, y + 1)), ("mv", (x, y)), ("pause", 200)]
        ch0 = A.channels(); k0 = R.count_keys(); o = A.wdrag(cam, pix, ev, surface=True, autokey=True)
        case("2d " + lab + " (Auto key on)", dict(channels_changed_max=float(np.abs(A.channels() - ch0).max()), keys_added=R.count_keys() - k0, joints_moved_mm=o["max_moved_mm"], result=o["result"]))
        sc.tool_settings.use_keyframe_insert_auto = False
    for mode in ("auto", "twist", "trackball"):
        fresh(["hips", "hand_L"], locks=[("elbow_R", "LOCK_JOINT")]); ch0 = A.channels(); pins0 = r5.pins_snapshot()
        o = drag_case("x", "chest", lat * 0.12, ["hips", "hand_L"], locks=[("elbow_R", "LOCK_JOINT")], mode0=mode, cancel=True)
        case("2d Esc after a %s drag" % mode, dict(channels_diff_max=float(np.abs(A.channels() - ch0).max()), joints_moved_mm=float(np.linalg.norm(A.rigP() - o["_P0"], axis=1).max() * 1e3), pins=r5.pins_diff(pins0, r5.pins_snapshot())))
    for mode in ("auto", "twist"):
        fresh(["hips"]); bpy.ops.ed.undo_push(message="before"); ch0 = A.channels(); pins0 = r5.pins_snapshot(); P0 = A.rigP()
        o = drag_case("x", "chest", lat * 0.12, ["hips"], mode0=mode); bpy.ops.ed.undo_push(message="skin drag"); ch1 = A.channels(); P1 = A.rigP(); pins1 = r5.pins_snapshot()
        bpy.ops.ed.undo(); R.rebind(); d_undo = float(np.abs(A.channels() - ch0).max()); pu = r5.pins_diff(pins0, r5.pins_snapshot()); Pu = A.rigP()
        bpy.ops.ed.redo(); R.rebind(); d_redo = float(np.abs(A.channels() - ch1).max()); Pr = A.rigP(); pr = r5.pins_diff(pins1, r5.pins_snapshot())
        case("2d undo / redo of a %s skin drag" % mode, dict(changed_by_drag=float(np.abs(ch1 - ch0).max()), channels_after_undo=d_undo, pose_after_undo_mm=float(np.linalg.norm(Pu - P0, axis=1).max() * 1e3), pins_after_undo=pu,
                                                           channels_after_redo=d_redo, pose_after_redo_mm=float(np.linalg.norm(Pr - P1, axis=1).max() * 1e3), pins_after_redo=pr))
    # pins and locks elsewhere: feet P+O, right hand pinned, left elbow LOCK joint, LOCK rot on the neck; chest dragged sideways
    lk = [("elbow_L", "LOCK_JOINT"), ("neck", "LOCK_ROT")]
    o = drag_case("2d chest drag with feet P+O, hand_R pinned, elbow_L LOCK joint, neck LOCK rot", "chest", lat * 0.15, ["foot_L", "foot_R", "hand_R"], ["foot_L", "foot_R"], lk)
    if o and "error" not in o:
        P0, D0, P1, D1 = o["_P0"], o["_D0"], o["_P1"], o["_D1"]
        def local(D, k): p = S.parent[ix(k)]; return D[p].T @ D[ix(k)]
        o.update(elbow_L_local_rot_change_deg=round(A.rot_deg(local(D0, "elbow_L"), local(D1, "elbow_L")), 2), neck_local_rot_change_deg=round(A.rot_deg(local(D0, "neck"), local(D1, "neck")), 2),
                 foot_rot_change_deg={k: round(A.rot_deg(D0[ix(k)], D1[ix(k)]), 2) for k in ("foot_L", "foot_R")}, chest_rot_deg=round(A.rot_deg(D0[ix("chest")], D1[ix("chest")]), 1))
        case("2d chest drag with feet P+O, hand_R pinned, elbow_L LOCK joint, neck LOCK rot", o)

# ---- 2a: the builder's two alternatives for the chest (rotation target on J = what v5.7 does, against a plain drag of the lever child along the rotated path)
if want("2a"):
    for lab, pins in (("hips pinned", ["hips"]), ("feet pinned", ["foot_L", "foot_R"])):
        o = drag_case("2a v5.7 rotation target, %s" % lab, "chest", lat * 0.15, pins, overshoot=False, noise=(0.2, 0.4))
        if o is None or "error" in o: continue
        P0, D0, P1, D1 = o["_P0"], o["_D0"], o["_P1"], o["_D1"]
        a_twist = twists(o, ("spine", "spine1", "chest")); a_hands = {h: mm(rel(P1, D1, h, "chest"), rel(P0, D0, h, "chest")) for h in ("hand_L", "hand_R")}
        # alternative: drag the lever child itself to where the rotation would put it (Rm of the v5.7 drag's last target)
        fresh(pins); Jc = ix("chest"); lev = V57.lever_child(S, Jc); Pw = A.rigP(); Dw = R.joint_world()[1].copy()
        Rm = D1[Jc] @ D0[Jc].T; d = C.begin_drag(lev); p0 = R.to_world(d.pose0.P[lev]); pj = R.to_world(d.pose0.P[Jc]); n = 16; fr = [Pw]
        for k in range(1, n + 1):
            t = k / n; t = t * t * (3 - 2 * t); ang = A.G["V57"]._axis_of(Rm); Rk = V57._rot_axis_angle(ang[0], ang[1] * t)
            d.move(pj + Rk @ (p0 - pj)); fr.append(A.rigP())
        r5.rest(d); d.finish(False, 1); C.end_drag(); P2, D2 = A.rigPD()
        oo = dict(o0=dict(P0=Pw, D0=Dw)); tw = {k: round(A.twist_deg(ix(k), Dw, D2), 1) for k in ("spine", "spine1", "chest")}
        hands = {h: round(float(np.linalg.norm((D2[ix("chest")].T @ (P2[ix(h)] - P2[ix("chest")])) - (Dw[ix("chest")].T @ (Pw[ix(h)] - Pw[ix("chest")]))) * 1e3), 1) for h in ("hand_L", "hand_R")}
        case("2a chest alternatives, %s" % lab, dict(v57_rotation_target=dict(twist=a_twist, hands_vs_chest_mm=a_hands, pinned_moved=o["pin_moved_vs_press_mm"], pops=o["pops"]),
             lever_child_drag=dict(lever=S.names[lev], twist=tw, hands_vs_chest_mm=hands, pinned_moved={k: mm(P2[ix(k)], Pw[ix(k)]) for k in pins}, chest_rot_deg=round(A.rot_deg(Dw[Jc], D2[Jc]), 1))))

# ---- 3: Ctrl twist (reached against asked), trackball, mode switch mid-drag, pinned / locked section, root, leaf
if want("3t"):
    def tw_case(name, sec, deg, pins):
        fresh(pins); cam = A.Cam(yaw=YAW); pix, hit = A.section_pixel(cam, ix(sec), t_along=0.5)
        if pix is None: case(name, dict(error="no skin pixel")); return
        P0, D0 = A.rigPD(); j = ix(sec); ax = A.unit(D0[j] @ S.Q[j][:, 1]); a = hit["hit"] - P0[j]; ap = a - (a @ ax) * ax; rho = max(np.linalg.norm(ap), V57.TWIST_RHO_MIN * R.height_world)
        t = A.unit(np.cross(ax, ap)); p = t - (t @ cam.view) * cam.view; p = A.unit(p); dv = p * (math.radians(deg) * rho / (p @ t))
        end = cam.px(hit["hit"] + dv)[0]; ev = A.px_path(np.array(pix), end, np.random.default_rng(3), overshoot=False)
        o = A.wdrag(cam, pix, ev, surface=True, mode0="twist")
        o.update(asked_deg=deg, target_angle_deg=o["angle_last"], reached_twist_deg=round(A.twist_deg(j, o["_D0"], o["_D1"]), 1), total_rot_deg=round(A.rot_deg(o["_D0"][j], o["_D1"][j]), 1),
                 child_moved_mm=mm(o["_P1"][V57.main_child(S, j)], o["_P0"][V57.main_child(S, j)]) if V57.main_child(S, j) is not None else None)
        case(name, o)
    for deg in (40, -40, 80): tw_case("3t chest Ctrl twist %+d, feet pinned" % deg, "chest", deg, ["foot_L", "foot_R"])
    for deg in (60, -60): tw_case("3t forearm L Ctrl twist %+d, hips pinned" % deg, "elbow_L", deg, ["hips"])
    for deg in (40,): tw_case("3t head Ctrl twist %+d, feet pinned" % deg, "head", deg, ["foot_L", "foot_R"])
    for deg in (30,): tw_case("3t thigh L Ctrl twist %+d, hips pinned" % deg, "thigh_L", deg, ["hips", "foot_R"])
    for deg in (30,): tw_case("3t hips Ctrl twist %+d, feet pinned" % deg, "hips", deg, ["foot_L", "foot_R"])

if want("3s"):   # mode switch mid-drag: the switch happens right after a mouse event (the window re-solves the same point at the next tick)
    for m0, m1 in (("auto", "twist"), ("auto", "trackball"), ("twist", "auto"), ("trackball", "auto"), ("twist", "trackball")):
        for still in (False, True):
            fresh(["foot_L", "foot_R"]); cam = A.Cam(yaw=YAW); pix, hit = A.section_pixel(cam, ix("chest")); rng = np.random.default_rng(5)
            mid = cam.px(hit["hit"] + lat * 0.10)[0]; end = cam.px(hit["hit"] + lat * 0.16 + up * 0.03)[0]
            ev1 = A.px_path(np.array(pix), mid, rng, overshoot=False, hold_ms=300 if still else 0)
            if not still: ev1 = [e for e in ev1 if e[0] == "mv"]
            ev2 = A.px_path(mid, end, rng, overshoot=False)
            k_sw = len(ev1) - 1 if not still else max(k for k, e in enumerate(ev1) if e[0] == "mv")
            o = A.wdrag(cam, pix, ev1 + ev2, surface=True, mode0=m0, mode_at={k_sw: m1})
            case("3s switch %s -> %s %s" % (m0, m1, "with the mouse still" if still else "while moving"), o)

if want("3p"):   # pinned / locked section, root, leaf
    for name, sec, disp, pins, rots, locks in (
            ("3p chest section with its own PIN loc (P on the chest joint)", "chest", lat * 0.12, ["chest", "foot_L", "foot_R"], [], []),
            ("3p chest section with its own PIN rot (O on the chest joint)", "chest", lat * 0.12, ["foot_L", "foot_R"], ["chest"], []),
            ("3p chest section with LOCK rot on the chest joint", "chest", lat * 0.12, ["foot_L", "foot_R"], [], [("chest", "LOCK_ROT")]),
            ("3p chest section with LOCK joint on the chest joint", "chest", lat * 0.12, ["foot_L", "foot_R"], [], [("chest", "LOCK_JOINT")]),
            ("3p upper arm R with LOCK stop on the shoulder", "uarm_R", -up * 0.12, ["foot_L", "foot_R"], [], [("uarm_R", "LOCK_STOP")]),
            ("3p hips (root) section pulled sideways, feet pinned", "hips", lat * 0.12, ["foot_L", "foot_R"], ["foot_L", "foot_R"], []),
            ("3p hips (root) section pulled sideways, nothing pinned", "hips", lat * 0.12, [], [], []),
            ("3p hand R section (leaf-ish) pulled up", "hand_R", up * 0.08, ["hips"], [], []),
            ("3p foot L section pulled up", "foot_L", up * 0.08, ["hips", "foot_R"], [], []),
            ("3p head section pulled forward", "head", fwd * 0.08, ["hips"], [], [])):
        for mode in ("auto", "twist"):
            o = drag_case(name + " [%s]" % mode, sec, disp, pins, rots, locks, mode0=mode)
            if o is None or "error" in o:
                if o: case(name + " [%s]" % mode, o)
                continue
            jj = ix(sec); o.update(section_rot_deg=round(A.rot_deg(o["_D0"][jj], o["_D1"][jj]), 2), section_twist_deg=round(A.twist_deg(jj, o["_D0"], o["_D1"]), 2), section_joint_moved_mm=mm(o["_P1"][jj], o["_P0"][jj]),
                                   pin_after={k: (C.pins.get(J[k]) or {}).get("rot") is not None for k in rots})
            case(name + " [%s]" % mode, o)

A.dumpj("a_drag_%s_%s.json" % (KIND, TAG), dict(res, cases={k: A.clean(v) for k, v in res["cases"].items()}))
print("DONE", TAG)
