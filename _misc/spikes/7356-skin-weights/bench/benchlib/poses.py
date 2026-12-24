"""The fixed pose list per skeleton type, and posing with plain numpy (issue #7356, test bench).

A pose is data: a list of operations (bone names, direction, degrees). A bend turns the bone so
that it heads towards a world direction (+X left, -Y forward, +Z up); the same operation
therefore means the same movement on every character. Operations on missing bones are skipped.
"""
import math
import numpy as np

FWD, BACK, UP, DOWN, LEFT, RIGHT = (0, -1, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0)
DIGITS = ("index", "middle", "ring", "pinky", "thumb")
TOES = ("big", "index", "middle", "ring", "pinky")


def bend(bone, to, deg):
    return ("bend", [bone], to, deg)


def bend_each(bones, to, deg):
    return ("bend", bones, to, deg)


def twist(bones, axis, deg):
    return ("turn", bones, axis, deg)


def curl(bones, deg):
    """Towards the bone's own Z axis, which the test rigs point at the palm or sole."""
    return ("curl", bones, None, deg)


def palm(bones, deg):
    """Towards the palm of that hand (the Z axis of its middle palm bone), so it means the same
    on a hand in a T pose, an A pose or hanging down."""
    return ("palm", bones, None, deg)


def thumb(deg, side="L"):
    """Across the palm: towards the palm and the little finger together."""
    return ("thumb", digit("thumb", side), None, deg)


def fingers(deg, side="L"):
    """Four fingers by deg at each joint; the thumb, which has much less range, by 0.4 of that."""
    return [palm([n for d in DIGITS[:-1] for n in digit(d, side)], deg), thumb(0.4 * deg, side)]


def digit(d, side="L"):
    stem = "DEF-f_%s" % d if d != "thumb" else "DEF-thumb"
    return ["%s.%02d.%s" % (stem, i, side) for i in (1, 2, 3)]


def all_digits(side="L"):
    return [n for d in DIGITS for n in digit(d, side)]


def toe(t):
    return ["DEF-toe_%s.%02d.L" % (t, i) for i in (1, 2)]


SPINE = ["DEF-spine.001", "DEF-spine.002", "DEF-spine.003"]
NECK = ["DEF-spine.004", "DEF-spine.005"]


def _both(name, to, deg):
    return [bend(name + ".L", to, deg), bend(name + ".R", to, deg)]


def biped():
    out = {"rest": []}
    single = {"elbow": ("DEF-forearm.L", FWD), "knee": ("DEF-shin.L", BACK), "arm_up": ("DEF-upper_arm.L", UP),
              "arm_forward": ("DEF-upper_arm.L", FWD), "hip": ("DEF-thigh.L", FWD), "leg_out": ("DEF-thigh.L", LEFT)}
    for d in (45, 90):
        for name, (bone, to) in single.items():
            out["%s%d" % (name, d)] = [bend(bone, to, d)]
        out["arm_down%d" % d] = [("lower", ["DEF-upper_arm.L"], DOWN, d)]
        out["wrist%d" % d] = [palm(["DEF-hand.L"], d)]
        out["fingers%d" % d] = fingers(d)
        out["spine_twist%d" % d] = [twist(SPINE, UP, d / 3)]
        out["spine_bend%d" % d] = [("turn_to", SPINE, FWD, d / 3)]
        out["neck%d" % d] = [("turn_to", NECK, FWD, d / 2)]
    out["stress_crouch"] = [("turn_to", SPINE, FWD, 12)] + _both("DEF-thigh", FWD, 90) + \
        _both("DEF-shin", BACK, 90) + _both("DEF-upper_arm", FWD, 60) + _both("DEF-forearm", FWD, 60)
    out["stress_kick"] = [twist(SPINE, UP, 15), bend("DEF-thigh.L", FWD, 90), bend("DEF-shin.L", BACK, 45),
                          ("lower", ["DEF-upper_arm.L"], DOWN, 75), bend("DEF-forearm.L", FWD, 90),
                          bend("DEF-upper_arm.R", UP, 90), bend("DEF-forearm.R", FWD, 45),
                          ("turn_to", NECK, FWD, 15)] + fingers(45)
    out["stress_arms_down"] = [("lower", ["DEF-upper_arm.L", "DEF-upper_arm.R"], DOWN, 80)] + \
        _both("DEF-forearm", FWD, 100) + _both("DEF-thigh", FWD, 20) + fingers(70) + fingers(70, "R") + \
        [twist(SPINE, UP, -10)]
    return out


def hand():
    out = {"rest": []}
    for d in (45, 90):
        out["fingers%d" % d] = fingers(d)
        out["wrist%d" % d] = [palm(["DEF-hand.L"], d)]
    for d in DIGITS[:-1]:
        out["only_" + d] = [palm(digit(d), 60)]
    out["only_thumb"] = [thumb(30)]
    out["stress_alternate"] = [palm(digit("index") + digit("ring"), 75)]
    out["stress_alternate2"] = [palm(digit("middle") + digit("pinky"), 75)]
    out["stress_fist"] = fingers(85) + [palm(["DEF-hand.L"], 30)]
    return out


def foot():
    out = {"rest": []}
    toes = [n for t in TOES for n in toe(t)]
    for d in (45, 90):
        out["toes_curl%d" % d] = [bend_each(toes, DOWN, d / 2)]
        out["ankle_down%d" % d] = [bend("DEF-foot.L", DOWN, d)]
    for t in TOES:
        out["only_toe_" + t] = [bend_each(toe(t), DOWN, 40)]
    out["toes_up"] = [bend_each(toes, DOWN, -30)]
    out["stress"] = [bend_each(toe("big") + toe("middle") + toe("pinky"), DOWN, 45), bend("DEF-foot.L", DOWN, 30)]
    return out


def quad():
    out = {"rest": []}
    single = {"front_knee": ("DEF-front_shin.L", BACK), "rear_knee": ("DEF-shin.L", FWD),
              "hock": ("DEF-foot.L", BACK), "front_hip": ("DEF-front_thigh.L", FWD), "rear_hip": ("DEF-thigh.L", FWD),
              "front_paw": ("DEF-front_foot.L", BACK)}
    neck = ["DEF-spine.009", "DEF-spine.010"]
    tail = ["DEF-spine.003", "DEF-spine.002", "DEF-spine.001"]
    mid = ["DEF-spine.005", "DEF-spine.006", "DEF-spine.007"]
    for d in (45, 90):
        for name, (bone, to) in single.items():
            out["%s%d" % (name, d)] = [bend(bone, to, d)]
        out["neck_down%d" % d] = [("turn_to", neck, DOWN, d / 2)]
        out["tail_up%d" % d] = [("turn_to", tail, UP, d / 3)]
        out["spine_side%d" % d] = [twist(mid, UP, d / 3)]
    out["stress_sit"] = _both("DEF-thigh", FWD, 75) + _both("DEF-shin", BACK, 90) + _both("DEF-foot", FWD, 60) + \
        [("turn_to", neck, UP, 15), ("turn_to", tail, DOWN, 20)]
    out["stress_run"] = [bend("DEF-front_thigh.L", FWD, 60), bend("DEF-front_shin.L", BACK, 90),
                         bend("DEF-front_thigh.R", BACK, 40), bend("DEF-thigh.L", BACK, 45),
                         bend("DEF-thigh.R", FWD, 60), bend("DEF-shin.R", BACK, 60), twist(mid, UP, 8),
                         ("turn_to", neck, DOWN, 20)]
    return out


def wing():
    out = {"rest": []}
    neck = ["DEF-spine.009", "DEF-spine.010"]
    tail = ["DEF-spine.003", "DEF-spine.002", "DEF-spine.001"]
    for d in (45, 90):
        out["wing_up%d" % d] = [bend("DEF-wing.01.L", UP, d)]
        out["wing_down%d" % d] = [bend("DEF-wing.01.L", DOWN, d)]
        out["wing_elbow%d" % d] = [bend("DEF-wing.02.L", BACK, d)]
        out["wing_wrist%d" % d] = [bend("DEF-wing.03.L", BACK, d)]
        out["knee%d" % d] = [bend("DEF-shin.L", FWD, d)]
        out["hip%d" % d] = [bend("DEF-thigh.L", FWD, d)]
        out["neck_down%d" % d] = [("turn_to", neck, DOWN, d / 2)]
        out["tail_up%d" % d] = [("turn_to", tail, UP, d / 3)]
    out["stress_flap"] = _both("DEF-wing.01", UP, 60) + _both("DEF-wing.02", DOWN, 30) + \
        [("turn_to", neck, DOWN, 20), ("turn_to", tail, UP, 10)]
    out["stress_fold"] = _both("DEF-wing.01", BACK, 70) + [bend("DEF-wing.02.L", FWD, 110), bend("DEF-wing.02.R", FWD, 110),
                                                         bend("DEF-thigh.L", FWD, 40), bend("DEF-shin.L", BACK, 60)]
    return out


def head():
    out = {"rest": []}
    neck = ["DEF-spine.004", "DEF-spine.005"]
    jaw = ["DEF-jaw", "DEF-jaw.L.001", "DEF-jaw.R.001", "DEF-chin", "DEF-chin.001", "DEF-chin.L", "DEF-chin.R",
           "DEF-lip.B.L", "DEF-lip.B.R", "DEF-lip.B.L.001", "DEF-lip.B.R.001", "DEF-tongue"]
    lids = ["DEF-lid.T.%s%s" % (s, k) for s in "LR" for k in ("", ".001", ".002", ".003")]
    for d in (45, 90):
        out["neck_forward%d" % d] = [("turn_to", neck, FWD, d / 2)]
        out["neck_side%d" % d] = [("turn_to", neck, LEFT, d / 2)]
        out["head_turn%d" % d] = [twist(neck + ["DEF-spine.006"], UP, d / 3)]
    for d in (10, 20):
        # The face bones are siblings: the jaw turns as one group about the joint below the ears.
        out["jaw_open%d" % d] = [("group", jaw, "DEF-jaw.L", d)]
    out["lids"] = [("shift", lids, DOWN, 0.008)]
    out["stress"] = [twist(neck, UP, 25), ("turn_to", ["DEF-spine.006"], FWD, 20), ("group", jaw, "DEF-jaw.L", 15),
                     ("shift", lids, DOWN, 0.006)]
    return out


def poses_for(kind):
    return {"biped": biped, "hand": hand, "foot": foot, "quad": quad, "wing": wing, "head": head}[kind]()


def rotation(axis, deg, pivot):
    a = np.array(axis, float)
    n = np.linalg.norm(a)
    m = np.eye(4)
    if n < 1e-9:
        return m
    x, y, z = a / n
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    r = np.eye(3) + s * k + (1 - c) * (k @ k)
    m[:3, :3] = r
    m[:3, 3] = np.array(pivot) - r @ np.array(pivot)
    return m


def usable(poses, bones):
    """Leave out poses that would move nothing on this skeleton (no fingers, say)."""
    have = {b["name"] for b in bones}
    return {n: ops for n, ops in poses.items() if n == "rest" or any(have & set(op[1]) for op in ops)}


def _turned_back(bones, r):
    out = [dict(b) for b in bones]
    for b in out:
        for key in ("head", "tail", "z_axis"):
            b[key] = list(np.array(b[key]) @ r)
    return out


def transforms(bones, ops, scale=1.0, frame=None):
    """World deform matrix of every bone (bones are in parent-first order).

    Same rule as Blender's pose: a bone's own rotation happens at its rest head and is then
    carried along by its parent.
    """
    if frame is not None:
        # A turned character: pose directions are world directions, so pose it standing straight and turn the
        # result. Only for the fixed pose lists; a caller that takes its axes from the bones passes no frame.
        r = np.array(frame)
        m = np.eye(4)
        m[:3, :3] = r
        return m @ transforms(_turned_back(bones, r), ops, scale) @ m.T
    index = {b["name"]: i for i, b in enumerate(bones)}
    local = [np.eye(4) for _ in bones]
    for op in ops:
        what, names, to, deg = op
        for name in names:
            i = index.get(name)
            if i is None:
                continue
            b = bones[i]
            head = np.array(b["head"])
            along = np.array(b["tail"]) - head
            if what in ("bend", "turn_to"):
                m = rotation(np.cross(along, to), deg, head)
            elif what == "turn":
                m = rotation(to, deg, head)
            elif what == "lower":
                # Towards the direction, but never past it (an A pose starts half way down).
                # A hanging arm stays a little away from the side.
                to = np.array((0.2 if head[0] > 0 else -0.2, 0.0, -1.0))
                to /= np.linalg.norm(to)
                cos = float(np.dot(along, to) / np.linalg.norm(along))
                m = rotation(np.cross(along, to), min(deg, math.degrees(math.acos(max(-1.0, min(1.0, cos))))), head)
            elif what == "palm":
                ref = index.get("DEF-palm.02" + name[-2:])
                m = rotation(np.cross(along, bones[ref]["z_axis"] if ref is not None else DOWN), deg, head)
            elif what == "thumb":
                side = name[-2:]
                p2, p1, p4 = (index.get("DEF-palm.%s%s" % (k, side)) for k in ("02", "01", "04"))
                if p2 is None:
                    continue
                across = np.subtract(bones[p4]["head"], bones[p1]["head"])
                target = np.array(bones[p2]["z_axis"]) + across / np.linalg.norm(across)
                m = rotation(np.cross(along, target), deg, head)
            elif what == "curl":
                m = rotation(np.cross(along, b["z_axis"]), deg, head)
            elif what == "group":
                pivot = np.array(bones[index[to]]["head"]).copy()
                pivot[0] = 0.0
                # The jaw points forwards: turning about +X drops the chin.
                m = rotation((1, 0, 0), deg, pivot)
            elif what == "shift":
                m = np.eye(4)
                m[:3, 3] = np.array(to, float) * deg * scale
            local[i] = m @ local[i]
    world = []
    for i, b in enumerate(bones):
        parent = world[index[b["parent"]]] if b["parent"] else np.eye(4)
        world.append(parent @ local[i])
    return np.array(world)


def skin(co, weights, mats):
    """Linear blend as the Armature modifier does it: weighted mean of the bone movements;
    a point with no weight stays where it was."""
    vi, bi, w = weights
    total = np.bincount(vi, w, len(co))
    moved = np.einsum("nij,nj->ni", mats[bi, :3, :3], co[vi]) + mats[bi, :3, 3]
    delta = (moved - co[vi]) * w[:, None]
    out = co.copy()
    ok = total > 1e-4
    for k in range(3):
        d = np.bincount(vi, delta[:, k], len(co))
        out[ok, k] += d[ok] / total[ok]
    return out
