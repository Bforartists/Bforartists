"""Start poses of this review, made with the rig's own controls (own definitions, not the tester's). Each start is plain data; build(st) makes it from zero,
so a start can be rebuilt exactly (the hand-key reference needs that)."""
from rvc import *

DIRV = dict(up=UP, down=-UP, fwd=FWD, back=-FWD, lat=LAT)
OBL = (0.3, 0.5, 0.81)


def apply_op(op):
    k = op[0]
    if k == "turn": turn(op[1], op[2], op[3])
    elif k == "move": move(op[1], DIRV[op[2]] * op[3] * 1e-3)
    elif k == "scale": scale(op[1], op[2])
    elif k == "mode": PB[op[1]].rotation_mode = op[2]; upd()
    else: raise ValueError(op)


def qkey(c, axis, deg, flags):
    ax = Vector({"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis] if isinstance(axis, str) else axis).normalized()
    h = math.radians(deg) / 2.0                     # built from cos/sin of the half angle: continuous in the angle, 200 deg has w < 0
    q = Quaternion((math.cos(h), *(ax * math.sin(h))))   # (mathutils Quaternion(axis, angle) wraps the angle into -180..180, so it cannot make such keys)
    if "neg" in flags: q = -q
    if "wpos" in flags and q.w < 0: q = -q           # the way a tool that always writes w >= 0 stores it
    if "len" in flags: q = q * flags["len"]
    return q


def build_keys(st):
    keys = st["keys"]; last = st.get("last", 21)
    for spec in keys:                                 # rotation modes first (the data path depends on it)
        if spec[0] == "e": PB[spec[1]].rotation_mode = "XYZ"
        if spec[0] == "aa": PB[spec[1]].rotation_mode = "AXIS_ANGLE"
    upd()
    for f in (1, last):                               # every written control keyed at the first and last frame with the start's static pose
        sc.frame_set(f)
        for c in WRITTEN: key_channels(c, f)
    for spec in keys:
        kind, c = spec[0], spec[1]; p = PB[c]
        if kind in ("q", "e", "aa"):
            axis, fv = spec[2], spec[3]; flags = spec[4] if len(spec) > 4 else {}
            for f, deg in fv:
                if kind == "q": p.rotation_quaternion = qkey(c, axis, deg, flags); dp = "rotation_quaternion"
                elif kind == "aa":
                    ax = Vector({"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis] if isinstance(axis, str) else axis).normalized()
                    p.rotation_axis_angle = (math.radians(deg), *ax); dp = "rotation_axis_angle"
                else:
                    e = [0.0, 0.0, 0.0]; e["XYZ".index(axis)] = math.radians(deg); p.rotation_euler = e; dp = "rotation_euler"
                p.keyframe_insert(data_path=dp, frame=f, group=c)
        elif kind == "loc":                            # ("loc", c, dir, [(f, mm)])
            for f, mm in spec[3]:
                sc.frame_set(f); l0 = tuple(p.location); move(c, DIRV[spec[2]] * mm * 1e-3); p.keyframe_insert("location", frame=f, group=c)
        elif kind == "scl":                            # ("scl", c, [(f, s)])
            for f, s in spec[2]: p.scale = (s, s, s); p.keyframe_insert("scale", frame=f, group=c)
        elif kind == "bkey":                           # ("bkey", c, f): Blender's own key of the interpolated value at f (un-normalised quaternion)
            sc.frame_set(spec[2]); upd(); key_channels(c, spec[2], dps=("rot",))
        else: raise ValueError(spec)
    if st.get("interp"): set_interp(st["interp"])


def build(st):
    zero()
    for op in st.get("ops", []): apply_op(op)
    if st.get("keys"): build_keys(st)
    sc.frame_set(st.get("frame", 1)); upd()


def clamp_loss():
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


# ------------------------------------------------------------------ groups
def g_clean():
    out = [dict(name="rest", group="clean")]
    out.append(dict(name="fk_a", group="clean", ops=[("turn", "fk_arm_R.001", "X", 30), ("turn", "fk_arm_R.002", "X", 40), ("turn", "fk_leg_L.001", "X", 20), ("turn", "fk_leg_L.002", "X", 25),
                                                   ("turn", "rot_spine_UP.001", "X", 10), ("turn", "head", "Y", 20), ("turn", "neck", "X", 10)]))
    out.append(dict(name="fk_b", group="clean", ops=[("turn", "fk_arm_L.001", "Z", -30), ("turn", "fk_arm_L.002", "X", 60), ("turn", "fk_leg_R.001", "X", -15), ("turn", "fk_leg_R.002", "X", 35),
                                                   ("turn", "rot_spine_UP.002", "Y", 15), ("turn", "shoulder_R", "Z", 10), ("turn", "fk_arm_R.003", "X", 25), ("turn", "fk_leg_L.003", "X", -15)]))
    if "rot_spine_DOWN.001" in WRITTEN:
        out.append(dict(name="fk_c_spine1", group="clean", ops=[("turn", "rot_spine_DOWN.001", "X", 12), ("turn", "rot_spine_DOWN.002", "Y", 10), ("turn", "fk_arm_R.001", "Y", 25)]))
    rng = np.random.default_rng(7)
    for k in range(3):
        ops = []
        for c in FKW:
            fr = [i for i in range(3) if not PB[c].lock_rotation[i]]
            for a in fr:
                lim = 25 if c.startswith("fk_") else 10
                v = float(rng.uniform(5, lim)) if c.endswith(".002") and c.startswith("fk_") else float(rng.uniform(-lim, lim))
                ops.append(("turn", c, "XYZ"[a], round(v, 2)))
        out.append(dict(name="fk_rand%d" % k, group="clean", ops=ops))
    return out


def g_loc():
    out = []
    for c in ("shoulder_L", "shoulder_R", "neck", "head"):
        for d, mm in (("up", 30), ("fwd", 30), ("up", 10)):
            out.append(dict(name="loc|%s|%s|%d" % (c, d, mm), group="loc", ops=[("move", c, d, mm)]))
    out.append(dict(name="loc|shoulder_R|up30+arm", group="loc", ops=[("move", "shoulder_R", "up", 30), ("turn", "fk_arm_R.001", "X", 30), ("turn", "fk_arm_R.002", "X", 40)]))
    return out


def g_body():
    out = []
    for ax in "XYZ":
        for deg in (30, 90):
            out.append(dict(name="body|%s|%d" % (ax, deg), group="body", ops=[("turn", TR, ax, deg)]))
    out.append(dict(name="body|Y45+move50", group="body", ops=[("turn", TR, "Y", 45), ("move", TR, "fwd", 50)]))
    out.append(dict(name="body|Y60+X20", group="body", ops=[("turn", TR, "Y", 60), ("turn", TR, "X", 20)]))
    out.append(dict(name="body|Y180", group="body", ops=[("turn", TR, "Y", 180)]))
    out.append(dict(name="body|Y200", group="body", ops=[("turn", TR, "Y", 200)]))
    return out


def g_multi():
    base = [("move", "shoulder_R", "up", 30), ("turn", TR, "Y", 45), ("turn", "head", "Y", 30), ("turn", "fk_arm_L.001", "X", 40), ("turn", "rot_spine_UP.001", "X", 15),
            ("move", "cont_spine.004", "fwd", 20), ("turn", "fk_leg_L.002", "X", 20)]
    out = [dict(name="multi|a", group="multi", ops=base)]
    out.append(dict(name="multi|a+scale", group="multi", ops=base + [("scale", TR, 1.1), ("scale", "fk_arm_R.001", 1.15)]))
    out.append(dict(name="multi|b", group="multi", ops=[("move", "neck", "fwd", 20), ("turn", TR, "X", 25), ("turn", "hips", "Y", 20), ("move", "cont_feet_L.002", "up", 15),
                                                       ("turn", "fk_arm_R.002", "X", 50), ("move", "head", "up", 15), ("turn", "fk_leg_R.001", "X", -20), ("turn", "fk_leg_R.002", "X", 30)]))
    out.append(dict(name="multi|c", group="multi", ops=[("move", "shoulder_L", "fwd", 25), ("move", "shoulder_R", "up", 25), ("turn", TR, "Y", -30), ("turn", TR, "Z", 15), ("move", TR, "down", 60),
                                                       ("turn", "fk_leg_L.002", "X", 40), ("turn", "fk_leg_R.002", "X", 40), ("turn", "fk_leg_L.001", "X", -25), ("turn", "fk_leg_R.001", "X", -25),
                                                       ("move", "cont_hip_L", "fwd", 10), ("turn", "head", "X", -15)]))
    return out


def g_scale():
    out = []
    for c, f in (("fk_leg_L.002", 1.15), ("fk_leg_L.001", 1.15), ("fk_arm_R.001", 1.15), ("shoulder_R", 1.15), (TR, 1.1)):
        out.append(dict(name="scale|%s" % c, group="scale", ops=[("scale", c, f)]))
        for ax in ("Y", "X"):
            out.append(dict(name="scale|%s+body%s30" % (c, ax), group="scale", ops=[("scale", c, f), ("turn", TR, ax, 30)]))
    return out


def g_hips():
    out = []
    for ax in "XYZ":
        for deg in (10, 20):
            out.append(dict(name="hips|%s|%d" % (ax, deg), group="hips", ops=[("turn", "hips", ax, deg)]))
    out.append(dict(name="hips|Y20+bodyY45", group="hips", ops=[("turn", "hips", "Y", 20), ("turn", TR, "Y", 45)]))
    out.append(dict(name="hips|moved30fwd", group="hips", ops=[("move", "hips", "fwd", 30)]))
    return out


TWEAKS = ["Root_move", "Root_move.001", "Root_move.002", "root_rotation", "shoulders", "hips", "root_arm_L", "root_arm_R", "root_leg_L", "root_leg_R",
          "cont_spine.001", "cont_spine.002", "cont_spine.003", "cont_spine.004", "cont_spine.006", "cont_spine.007", "cont_spine.008",
          "cont_hand_L.002", "cont_hand_R.002", "cont_subarm_L.002", "cont_subarm_R.002", "cont_subarm_L.003", "cont_subarm_R.003", "cont_shoulder_L.001", "cont_shoulder_R.001",
          "cont_subleg_L.002", "cont_subleg_L.003", "cont_subleg_R.002", "cont_subleg_R.003", "rot_feet_L", "rot_feet_R", "cont_feet_L.002", "cont_feet_L.003", "cont_feet_R.002", "cont_feet_R.003",
          "cont_hip_L", "cont_hip_R", "cont_arm_UP_L.002", "cont_arm_UP_R.002", "cont_arm_DOWN_L.002", "cont_arm_DOWN_R.002", "cont_leg_UP_L.002", "cont_leg_UP_R.002",
          "cont_leg_DOWN_L.002", "cont_leg_DOWN_R.002", "eyes"]


def g_tweak():
    out = []
    for c in TWEAKS:
        p = PB[c]
        if any(not p.lock_location[i] for i in range(3)):
            for d in ("up", "fwd"): out.append(dict(name="tweak|%s|move_%s" % (c, d), group="tweak", ops=[("move", c, d, 0.03 * HR * 1e3)]))
        fr = [i for i in range(3) if not p.lock_rotation[i]]
        if fr: out.append(dict(name="tweak|%s|turn_%s" % (c, "XYZ"[fr[0]]), group="tweak", ops=[("turn", c, "XYZ"[fr[0]], 20)]))
    return out


def g_keys():
    """keyed starts. Drags at the listed frames. 'q' keys are quaternion, continuous in the angle unless flagged."""
    out = []
    B, L = "BEZIER", "LINEAR"
    for it in (B, L):
        t = it[0]
        out.append(dict(name="k|body Y 0-60|" + t, group="keys", keys=[("q", TR, "Y", [(1, 0), (21, 60)])], interp=it, drag_frames=[11, 6]))
        out.append(dict(name="k|body Y 0-400|" + t, group="keys", keys=[("q", TR, "Y", [(1, 0), (21, 400)])], interp=it, drag_frames=[11, 6]))
        out.append(dict(name="k|body Z 0-400 (roll, as the tester)|" + t, group="keys", keys=[("q", TR, "Z", [(1, 0), (21, 400)])], interp=it, drag_frames=[11, 6]))
        out.append(dict(name="k|body Y 0..400 5 keys|" + t, group="keys", keys=[("q", TR, "Y", [(1, 0), (6, 100), (11, 200), (16, 300), (21, 400)])], interp=it, drag_frames=[11, 13]))
        out.append(dict(name="k|uarm R X 160-240|" + t, group="keys", keys=[("q", "fk_arm_R.001", "X", [(1, 160), (21, 240)])], interp=it, drag_frames=[11]))
        out.append(dict(name="k|uarm L obl 0..480|" + t, group="keys", keys=[("q", "fk_arm_L.001", OBL, [(1, 0), (6, 120), (11, 240), (16, 360), (21, 480)])], interp=it, drag_frames=[11, 13]))
        out.append(dict(name="k|head Y 150-210|" + t, group="keys", keys=[("q", "head", "Y", [(1, 150), (21, 210)])], interp=it, drag_frames=[11]))
        out.append(dict(name="k|body Y 0-60 negated|" + t, group="keys", keys=[("q", TR, "Y", [(1, 0), (21, 60)], {"neg": 1})], interp=it, drag_frames=[11]))
        out.append(dict(name="k|body Y 0-300 + Blender key at 11|" + t, group="keys", keys=[("q", TR, "Y", [(1, 0), (21, 300)]), ("bkey", TR, 11)], interp=it, drag_frames=[11, 6]))
        out.append(dict(name="k|several at once|" + t, group="keys",
                        keys=[("q", TR, "Y", [(1, 0), (21, 90)]), ("q", "fk_arm_R.001", "X", [(1, 0), (21, 200)]), ("q", "head", "Y", [(1, 0), (21, -60)]), ("q", "rot_spine_UP.001", "X", [(1, 0), (21, 20)]),
                              ("loc", "shoulder_R", "up", [(1, 0), (21, 30)])], interp=it, drag_frames=[11, 13]))
    out.append(dict(name="k|body Y 0-60|C", group="keys", keys=[("q", TR, "Y", [(1, 0), (21, 60)])], interp="CONSTANT", drag_frames=[11]))
    out.append(dict(name="k|uarm R X 160-240|C", group="keys", keys=[("q", "fk_arm_R.001", "X", [(1, 160), (21, 240)])], interp="CONSTANT", drag_frames=[11]))
    out.append(dict(name="k|uarm R X 160-240 Euler|B", group="keys", keys=[("e", "fk_arm_R.001", "X", [(1, 160), (21, 240)])], interp=B, drag_frames=[11]))
    out.append(dict(name="k|uarm R X 160-240 axis-angle|B", group="keys", keys=[("aa", "fk_arm_R.001", "X", [(1, 160), (21, 240)])], interp=B, drag_frames=[11]))
    out.append(dict(name="k|body Y 0-400 Euler|B", group="keys", keys=[("e", TR, "Y", [(1, 0), (21, 400)])], interp=B, drag_frames=[11]))
    return out


ALL = dict(clean=g_clean, loc=g_loc, body=g_body, multi=g_multi, scale=g_scale, hips=g_hips, tweak=g_tweak, keys=g_keys)
