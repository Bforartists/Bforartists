"""The test cases: clean characters and difficult variants made from them by script (issue #7356).

Everything is generated on the fly from the read-only rig files; nothing is saved back.
A case is: a skeleton, one or more mesh pieces, and per point the body part labels.
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, kdtree
from . import skeleton as SK
from . import parts as PT

BASES = ["biped_light", "biped_heavy", "body_male_realistic", "body_female_stylized", "hand_realistic",
         "foot_realistic", "quad_dog", "wing_bird", "head_stylized"]

# name -> (base subject, variant, plain description of how it was made)
CASES = {b: (b, None, "the rig file's mesh, untouched (base level, no subdivision)") for b in BASES}
CASES.update({
    "biped_light_tiny": ("biped_light", ("scale", 0.01), "mesh and bones times 0.01"),
    "biped_light_huge": ("biped_light", ("scale", 100.0), "mesh and bones times 100"),
    "body_male_tiny": ("body_male_realistic", ("scale", 0.01), "mesh and bones times 0.01"),
    "body_male_huge": ("body_male_realistic", ("scale", 100.0), "mesh and bones times 100"),
    "body_male_eyes": ("body_male_realistic", ("eyes",), "body plus its own two eyeballs as separate objects"),
    "body_male_face": ("body_male_realistic", ("face",), "body with the face bones kept (all 160 deform bones)"),
    "biped_light_loose": ("biped_light", ("loose",),
                          "2 eyeballs, 6 teeth, 4 buttons added as closed loose pieces in the same mesh, partly inside"),
    "biped_light_floating": ("biped_light", ("floating",),
                             "2 closed cubes 8 mm behind the skin of the back, in the same mesh: the skin hides every bone from them"),
    "biped_light_holes": ("biped_light", ("holes",),
                          "4 face patches deleted (chest, upper arm, thigh, back)"),
    "body_male_neckcut": ("body_male_realistic", ("neckcut",), "every face above the neck base deleted (no head)"),
    "biped_heavy_dressed": ("biped_heavy", ("dressed",),
                            "body plus the file's hair, shirt, shoes and trousers: open shells, separate objects"),
    "body_male_shell_sep": ("body_male_realistic", ("shell", False),
                            "torso copied, pushed 12 mm out along normals, as a second object"),
    "body_male_shell_joined": ("body_male_realistic", ("shell", True), "the same shell joined into the body mesh"),
    "biped_light_legs_together": ("biped_light", ("legs",),
                                  "legs slid towards each other (mesh and bones) until the inner sides nearly touch"),
    "biped_light_arm_on_torso": ("biped_light", ("arm",),
                                 "arms swung down (mesh and bones) until they nearly touch the sides"),
    "biped_heavy_dense200k": ("biped_heavy", ("dense", 6), "body edges cut 6 times (flat, shape unchanged)"),
    "biped_heavy_dense500k": ("biped_heavy", ("dense", 10), "body edges cut 10 times (flat, shape unchanged)"),
})


# Today's automatic weights depend on where a character stands, so every case stands at the origin
# (bounding box centred in X and Y, lowest point on Z = 0) and distance is a variant of its own.
FAR = {"far8": 8.0, "far100": 100.0}
for _who, _base in (("biped_light", "biped_light"), ("body_male", "body_male_realistic"), ("hand", "hand_realistic")):
    for _tag, _d in FAR.items():
        CASES["%s_%s" % (_who, _tag)] = (_base, ("far", _d), "mesh and bones moved %g m along each axis" % _d)


# Review: the same character moved a few millimetres. A method that depends on where its cubes happen to fall shows here.
for _who, _base in (("hand", "hand_realistic"), ("biped_light", "biped_light")):
    CASES[_who + "_nudged"] = (_base, ("far", (0.0031, 0.0017, 0.0023)), "mesh and bones moved 3.1, 1.7 and 2.3 mm")
# Cubes line up with the axes, and so do the arms of a T pose. Hand poses are relative to the palm, so a turned hand is fair.
CASES["hand_turned"] = ("hand_realistic", ("turn", 20.0), "mesh and bones turned 20 degrees about a slanted axis")
CASES["hand_closed"] = ("hand_realistic", ("closed",), "index, ring and little finger swung sideways (mesh and bones) until they touch")

# bench2: parts that really press on each other over an area, as soft flesh does. The two older "nearly touching"
# cases stay: under 1 % of their surface is close, so they say little about a method that must keep parts apart.
CASES["female_legs_touch"] = ("body_female_stylized", ("legs_touch",),
                              "legs slid into each other (mesh and bones), inner sides pressed flat against each other")
CASES["heavy_arm_touch"] = ("biped_heavy", ("arm_touch",),
                            "arms swung into the sides (mesh and bones), arm points pressed flat onto the body")

# bench2: a short way from the origin, where scenes really put characters. The number is metres per axis.
for _who, _base in (("head", "head_stylized"), ("hand", "hand_realistic")):
    for _tag, _d in (("off0p5", 0.5), ("off2", 2.0), ("off5", 5.0)):
        CASES["%s_%s" % (_who, _tag)] = (_base, ("far", _d), "mesh and bones moved %g m along each axis" % _d)

# bench2: the same biped turned. Poses turn with it, so they stay the same movement of the character.
for _deg in (7, 30):
    for _tag, _axis in (("up", (0.0, 0.0, 1.0)), ("tilt", (1.0, 0.5, 1.0))):
        CASES["female_turn%d_%s" % (_deg, _tag)] = (
            "body_female_stylized", ("turn", float(_deg), _axis),
            "mesh and bones turned %d degrees about a %s axis" % (_deg, "vertical" if _tag == "up" else "tilted"))

# bench2: files as artists have them. Only the Blender scene differs; points, labels and poses are the same.
CASES["male_objscale"] = ("body_male_realistic", ("scene", {"mesh_scale": 0.01, "arm_scale": 0.01}),
                          "object scale 0.01 not applied on mesh and armature (data 100 times larger)")
CASES["heavy_flipped"] = ("biped_heavy", ("scene", {"flip": ["arm.L", "head"]}),
                          "face normals of the left arm and of the head point inwards")
CASES["dog_groups_other"] = ("quad_dog", ("scene", {"groups": "other"}),
                             "two vertex groups that belong to no bone already on the mesh (must survive)")
CASES["female_groups_stale"] = ("body_female_stylized", ("scene", {"groups": "stale"}),
                                "old, wrong weights already in the deform bones' groups (beyond what the contract promises)")


class Piece:
    def __init__(self, name, co, faces, home, allowed):
        self.name, self.co, self.faces = name, co, faces
        self.home, self.allowed = home, allowed


def read_mesh(obj, offset):
    me = obj.data
    mw = obj.matrix_world
    co = np.array([mw @ v.co for v in me.vertices], np.float64) - np.array(offset)
    return co, [list(p.vertices) for p in me.polygons]


def edges_of(faces):
    e = {(min(a, b), max(a, b)) for f in faces for a, b in zip(f, f[1:] + f[:1])}
    return np.array(sorted(e), np.int64).reshape(-1, 2)


def load(name):
    """Returns dict(subject, kind, bones, pieces, part_names, radius, height, note)."""
    subject, variant, note = CASES[name]
    kind = SK.kind_of(subject)
    rig, meshes = SK.open_rig(subject)
    keep_face = subject.startswith("head") or (variant is not None and variant[0] == "face")
    bones, offset = SK.extract(rig, subject, keep_face)
    body = max(meshes, key=lambda o: len(o.data.vertices)) if subject != "biped_heavy" else \
        next(o for o in meshes if o.name == "RGF BIPED Heavy")
    co, faces = read_mesh(body, offset)
    home, names = PT.label(co, edges_of(faces), bones, kind)
    allowed, radius = PT.allowed_parts(co, faces, home, names, bones, kind)
    case = dict(subject=subject, kind=kind, bones=bones, part_names=names, radius=radius,
                pieces=[Piece("body", co, faces, home, allowed)], note=note, scene={},
                height=float(co[:, 2].max() - co[:, 2].min()), extra={})
    far = variant is not None and variant[0] == "far"
    if variant and not far:
        extras = {o.name: read_mesh(o, offset) for o in meshes if o is not body}
        globals()["_v_" + variant[0]](case, extras, *variant[1:])
    _stand_on_origin(case)
    if far:
        _move_all(case, lambda p: p + variant[1])
        case["extra"]["moved_m_per_axis"] = variant[1]
    return case


def _stand_on_origin(case):
    co = np.vstack([p.co for p in case["pieces"]])
    lo, hi = co.min(0), co.max(0)
    shift = -np.array(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
    _move_all(case, lambda p: p + shift)
    case["extra"]["placed_by_mm"] = [round(1000 * float(v), 1) for v in shift]


# ---- helpers for variants ----

def _labels_from_nearest(src, co):
    tree = kdtree.KDTree(len(src.co))
    for i, p in enumerate(src.co):
        tree.insert(p, i)
    tree.balance()
    idx = np.array([tree.find(p)[1] for p in co])
    return src.home[idx], src.allowed[idx]


def _single_part(case, part, n):
    home = np.full(n, case["part_names"].index(part))
    allowed = np.zeros((n, len(case["part_names"])), bool)
    allowed[:, home[0]] = True
    return home, allowed


def _move_all(case, fn):
    """Apply one point function to every mesh point and both ends of every bone."""
    for pc in case["pieces"]:
        pc.co = fn(pc.co)
    for b in case["bones"]:
        ends = fn(np.array([b["head"], b["tail"]]))
        z = fn(np.array([np.add(b["head"], np.multiply(b["z_axis"], 1e-3))]))[0] - ends[0]
        b["head"], b["tail"] = list(ends[0]), list(ends[1])
        if np.linalg.norm(z) > 0:
            b["z_axis"] = list(z / np.linalg.norm(z))


def _v_scale(case, extras, f):
    _move_all(case, lambda p: p * f)
    for b in case["bones"]:
        for k in ("head_radius", "tail_radius", "envelope_distance"):
            b[k] *= f
    case["height"] *= f
    # The joint radii were measured before scaling: without this, "rest stays" skips the wrong points.
    case["radius"] = {k: r * f for k, r in case["radius"].items()}
    case["extra"]["scale"] = f


def _v_face(case, extras):
    pass


def _v_eyes(case, extras):
    for name, (co, faces) in sorted(extras.items()):
        if "eye" in name:
            case["pieces"].append(Piece(name, co, faces, *_single_part(case, "head", len(co))))


def _v_dressed(case, extras):
    body = case["pieces"][0]
    for name, (co, faces) in sorted(extras.items()):
        case["pieces"].append(Piece(name.replace("RGF BIPED Heavy ", ""), co, faces,
                                    *_labels_from_nearest(body, co)))


def _small_piece(kind, size, at):
    bm = bmesh.new()
    mat = Matrix.Translation(Vector(at))
    if kind == "ball":
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size, matrix=mat)
    else:
        bmesh.ops.create_cube(bm, size=size, matrix=mat)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    co = np.array([v.co for v in bm.verts], np.float64)
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return co, faces


def _join(a, co, faces, home, allowed):
    n = len(a.co)
    a.co = np.vstack([a.co, co])
    a.faces = a.faces + [[i + n for i in f] for f in faces]
    a.home = np.concatenate([a.home, home])
    a.allowed = np.vstack([a.allowed, allowed])


def _front_y(co, x, z):
    """Front surface (-Y) of the mesh near the point x, z."""
    d = np.hypot(co[:, 0] - x, co[:, 2] - z)
    return float(co[np.argsort(d)[:12], 1].min())


def _v_loose(case, extras):
    body = case["pieces"][0]
    bone = {b["name"]: b for b in case["bones"]}
    head = bone["DEF-spine.006"]
    hz0, hz1 = head["head"][2], head["tail"][2]
    pieces = []
    eye_z = hz0 + 0.55 * (hz1 - hz0)
    for x in (-0.03, 0.03):
        pieces.append(("ball", 0.016, (x, _front_y(body.co, x, eye_z) + 0.012, eye_z), "head"))
    tooth_z = hz0 + 0.25 * (hz1 - hz0)
    for x in (-0.030, -0.018, -0.006, 0.006, 0.018, 0.030):
        pieces.append(("cube", 0.009, (x, _front_y(body.co, x, tooth_z) + 0.025, tooth_z), "head"))
    chest = bone["DEF-spine.003"]["head"][2]
    for k in range(4):
        z = chest - 0.09 * k + 0.05
        pieces.append(("cube", 0.022, (0.0, _front_y(body.co, 0.0, z) - 0.004, z), "torso"))
    for kind, size, at, part in pieces:
        co, faces = _small_piece(kind, size, at)
        _join(body, co, faces, *_single_part(case, part, len(co)))
    case["extra"]["loose_pieces"] = len(pieces)


def _v_floating(case, extras):
    """Pieces the body's own skin hides from every bone, like the hidden pieces found in #7180."""
    body = case["pieces"][0]
    z = next(b for b in case["bones"] if b["name"] == "DEF-spine.003")["head"][2]
    for dz in (0.03, -0.09):
        d = np.hypot(body.co[:, 0] - 0.03, body.co[:, 2] - z - dz)
        back = float(body.co[np.argsort(d)[:12], 1].max())
        co, faces = _small_piece("cube", 0.022, (0.03, back + 0.019, z + dz))
        _join(body, co, faces, *_single_part(case, "torso", len(co)))
    case["extra"]["loose_pieces"] = 2


def _delete_faces(pc, drop):
    """Remove faces, then points no face uses any more."""
    faces = [f for i, f in enumerate(pc.faces) if i not in drop]
    used = sorted({i for f in faces for i in f})
    remap = {v: k for k, v in enumerate(used)}
    pc.faces = [[remap[i] for i in f] for f in faces]
    pc.co, pc.home, pc.allowed = pc.co[used], pc.home[used], pc.allowed[used]


def _v_holes(case, extras):
    body = case["pieces"][0]
    bone = {b["name"]: b for b in case["bones"]}

    def mid(n, f=0.5):
        return np.array(bone[n]["head"]) * (1 - f) + np.array(bone[n]["tail"]) * f

    spots = [mid("DEF-spine.003") + (0.05, -0.2, 0), mid("DEF-upper_arm.L", 0.9) + (0, -0.1, 0),
             mid("DEF-thigh.L") + (0, -0.15, 0), mid("DEF-spine.001") + (-0.05, 0.2, 0)]
    centres = np.array([body.co[f].mean(0) for f in body.faces])
    drop = set()
    for s in spots:
        first = int(np.linalg.norm(centres - s, axis=1).argmin())
        ring = set(body.faces[first])
        drop |= {i for i, f in enumerate(body.faces) if ring & set(f)}
    _delete_faces(body, drop)
    case["extra"]["faces_deleted"] = len(drop)


def _v_neckcut(case, extras):
    body = case["pieces"][0]
    z = next(b for b in case["bones"] if b["name"] == "DEF-spine.004")["head"][2] + 0.02
    drop = {i for i, f in enumerate(body.faces) if body.co[f, 2].mean() > z and abs(body.co[f, 0].mean()) < 0.15}
    _delete_faces(body, drop)
    case["extra"]["faces_deleted"] = len(drop)


def _normals(co, faces):
    n = np.zeros_like(co)
    for f in faces:
        p = co[f]
        fn = np.cross(p, np.roll(p, -1, axis=0)).sum(0)
        n[f] += fn
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None]


def _v_shell(case, extras, joined):
    body = case["pieces"][0]
    torso = case["part_names"].index("torso")
    keep = [f for f in body.faces if all(body.home[i] == torso for i in f)]
    used = sorted({i for f in keep for i in f})
    remap = {v: k for k, v in enumerate(used)}
    faces = [[remap[i] for i in f] for f in keep]
    co = body.co[used] + 0.012 * _normals(body.co, body.faces)[used]
    home, allowed = body.home[used].copy(), body.allowed[used].copy()
    case["extra"]["shell_points"] = len(used)
    if joined:
        _join(body, co, faces, home, allowed)
    else:
        case["pieces"].append(Piece("shell", co, faces, home, allowed))


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _v_legs(case, extras):
    body = case["pieces"][0]
    bone = {b["name"]: b for b in case["bones"]}
    hip = bone["DEF-thigh.L"]["head"][2]
    knee = bone["DEF-shin.L"]["head"][2]
    co = body.co
    legs = co[:, 2] < knee + 0.5 * (hip - knee)
    gap = float(np.abs(co[legs, 0]).min())
    shift = gap - 0.0008

    def fn(p):
        s = _smooth((hip - p[:, 2]) / (0.45 * (hip - knee)))
        q = p.copy()
        side = np.where(p[:, 0] > 1e-6, 1.0, np.where(p[:, 0] < -1e-6, -1.0, 0.0))
        q[:, 0] -= side * s * shift
        return q

    _move_all(case, fn)
    case["extra"]["inner_gap_left_mm"] = 1000 * (gap - shift) * 2


def _v_arm(case, extras, press=None):
    body = case["pieces"][0]
    bone = {b["name"]: b for b in case["bones"]}
    sh = np.array(bone["DEF-upper_arm.L"]["head"])
    elbow = np.array(bone["DEF-forearm.L"]["head"])
    wrist = np.array(bone["DEF-hand.L"]["head"])
    x0 = sh[0] - 0.015
    original = body.co.copy()
    arm_pt = original[:, 0] > x0 + 0.11
    torso_pt = (np.abs(original[:, 0]) <= x0) & (original[:, 2] > 0.9)

    def make(angle):
        def fn(p):
            q = p.copy()
            for side in (1.0, -1.0):
                x = p[:, 0] * side
                s = _smooth((x - x0) / 0.09) * (p[:, 2] > sh[2] - 0.25)
                a = angle * s
                dx, dz = x - sh[0], p[:, 2] - sh[2]
                m = s > 0
                q[m, 0] = side * (sh[0] + np.cos(a[m]) * dx[m] + np.sin(a[m]) * dz[m])
                q[m, 2] = sh[2] - np.sin(a[m]) * dx[m] + np.cos(a[m]) * dz[m]
            return q
        return fn

    def clearance(angle):
        """Smallest sideways gap between the hanging arm and the torso, over height slices."""
        moved = make(angle)(original)
        best = 9.0
        for z in np.linspace(moved[arm_pt & (original[:, 0] < wrist[0]), 2].min(), sh[2] - 0.16, 8):
            a = arm_pt & (np.abs(moved[:, 2] - z) < 0.04) & (moved[:, 0] > 0)
            t = torso_pt & (np.abs(moved[:, 2] - z) < 0.06) & (moved[:, 0] > 0)
            if a.any() and t.any():
                best = min(best, float(moved[a, 0].min() - moved[t, 0].max()))
        return best

    lo, hi = math.radians(45), math.radians(100)
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if clearance(mid) > (0.002 if press is None else -press) else (lo, mid)
    _move_all(case, make(lo))
    case["extra"].update(arm_angle_deg=math.degrees(lo), clearance_mm=1000 * clearance(lo))


def _v_turn(case, extras, degrees, axis=(0.3, 0.2, 1.0)):
    from . import poses as PS
    r = PS.rotation(axis, degrees, (0, 0, 0))[:3, :3]
    _move_all(case, lambda p: p @ r.T)
    case["extra"]["frame"] = r.tolist()


def _v_scene(case, extras, how):
    case["scene"] = how


def _v_legs_touch(case, extras):
    """The legs of _v_legs pushed on into each other, then every point stopped at the middle plane: a flat contact."""
    body = case["pieces"][0]
    bone = {b["name"]: b for b in case["bones"]}
    hip = bone["DEF-thigh.L"]["head"][2]
    knee = bone["DEF-shin.L"]["head"][2]
    original = body.co.copy()
    legs = original[:, 2] < knee + 0.5 * (hip - knee)
    gap = float(np.abs(original[legs, 0]).min())
    shift = gap + 0.012 * case["height"]          # press depth per side: about 2 cm on an adult

    def fn(p):
        s = _smooth((hip - p[:, 2]) / (0.45 * (hip - knee)))
        q = p.copy()
        side = np.where(p[:, 0] > 1e-6, 1.0, np.where(p[:, 0] < -1e-6, -1.0, 0.0))
        q[:, 0] -= side * s * shift
        return q

    _move_all(case, fn)
    side = np.sign(np.where(np.abs(original[:, 0]) > 4e-4, original[:, 0], 0.0))
    stop = (side != 0) & (original[:, 2] < hip) & (side * body.co[:, 0] < 4e-4)
    body.co[stop, 0] = side[stop] * 4e-4          # 0.8 mm between the two sides
    case["extra"].update(press_mm_per_side=1000 * (shift - gap), points_pressed=int(stop.sum()))


def _v_arm_touch(case, extras):
    """Arms swung past the sides. Upper arm and forearm are pressed flat onto the body; each hand is moved out as a
    whole until it only touches, because pressing a hand flat would squash the fingers into something no artist has."""
    from mathutils.bvhtree import BVHTree
    _v_arm(case, extras, press=0.012 * case["height"])
    body, names = case["pieces"][0], case["part_names"]
    bone = {b["name"]: b for b in case["bones"]}
    top = bone["DEF-upper_arm.L"]["head"][2] - 0.12
    keep = {i for i, n in enumerate(names) if n == "torso" or n.startswith("leg")}
    tree = BVHTree.FromPolygons(body.co.tolist(), [f for f in body.faces if all(body.home[i] in keep for i in f)])

    def depth(point, side):
        """How far a point is past the body's side surface; 0 or less when it is outside."""
        x, y, z = point
        hit = tree.ray_cast((side * 2.0, y, z), (-side, 0.0, 0.0))[0]
        return -1.0 if hit is None else side * hit.x + 4e-4 - side * x

    pressed = 0
    for tag, side in ((".L", 1.0), (".R", -1.0)):
        hand = np.isin(body.home, [i for i, n in enumerate(names) if n.endswith(tag) and n.split(".")[0] in
                                   ("hand", "index", "middle", "ring", "pinky", "thumb")])
        arm = body.home == names.index("arm" + tag)
        push = max([0.0] + [depth(body.co[i], side) for i in np.nonzero(hand)[0]])
        elbow = np.array(bone["DEF-forearm" + tag]["head"])
        along = np.array(bone["DEF-hand" + tag]["head"]) - elbow

        def share(p):
            return _smooth((p - elbow) @ along / (along @ along))

        body.co[hand, 0] += side * push
        body.co[arm, 0] += side * push * share(body.co[arm])
        for name, b in bone.items():
            if not name.endswith(tag):
                continue
            if name.startswith(("DEF-hand", "DEF-palm", "DEF-f_", "DEF-thumb")):
                b["head"][0] += side * push
                b["tail"][0] += side * push
            elif name.startswith("DEF-forearm"):
                for end in ("head", "tail"):
                    b[end][0] += side * push * float(share(np.array(b[end])))
        for i in np.nonzero(arm)[0]:
            if body.co[i, 2] <= top:
                deep = depth(body.co[i], side)
                if deep > 0:
                    body.co[i, 0] += side * deep
                    pressed += 1
        case["extra"]["hand_moved_out_mm" + tag] = 1000 * float(push)
    case["extra"]["points_pressed"] = pressed


def _v_closed(case, extras):
    """Fingers side by side, as in many scanned or sculpted hands: the case the walls of the design are for."""
    from mathutils.bvhtree import BVHTree
    from . import poses as PS
    body, names = case["pieces"][0], case["part_names"]
    bone = {b["name"]: b for b in case["bones"]}
    normal = np.array(bone["DEF-palm.02.L"]["z_axis"])

    def tree(finger):
        k = names.index(finger + ".L")
        return BVHTree.FromPolygons(body.co.tolist(), [f for f in body.faces if all(body.home[i] == k for i in f)])

    for finger, beside in (("index", "middle"), ("ring", "middle"), ("pinky", "ring")):
        part = body.home == names.index(finger + ".L")
        first = bone["DEF-f_%s.01.L" % finger]
        head = np.array(first["head"])
        along = np.subtract(first["tail"], head) / np.linalg.norm(np.subtract(first["tail"], head))
        blend = _smooth(((body.co - head) @ along) / (1.5 * case["radius"][first["name"]]) + 0.5) * part
        rest, wall = body.co.copy(), tree(beside)
        chain = ["DEF-f_%s.%02d.L" % (finger, i) for i in (1, 2, 3)]
        if finger == "pinky":
            # Swung at its own knuckle it needed 40 degrees and looked broken: a real hand closes the palm too.
            head = np.array(bone["DEF-palm.04.L"]["head"])
            palm_end = np.array(bone["DEF-palm.04.L"]["tail"])
            ray = palm_end - head
            own = PT.segment_dist(body.co, head, palm_end)
            other = PT.segment_dist(body.co, np.array(bone["DEF-palm.03.L"]["head"]), np.array(bone["DEF-palm.03.L"]["tail"]))
            side = _smooth((other - own) / (0.6 * np.linalg.norm(ray)) + 0.5) * (body.home == names.index("hand.L"))
            blend = _smooth((body.co - head) @ ray / (ray @ ray)) * np.maximum(side, part.astype(float))
            along = ray / np.linalg.norm(ray)
            want = np.array(bone["DEF-f_%s.03.L" % beside]["tail"]) - np.array(bone["DEF-f_%s.03.L" % finger]["tail"])
            turn = np.sign(np.cross(along, want) @ normal)
            chain = ["DEF-palm.04.L"] + chain
        want = np.array(bone["DEF-f_%s.03.L" % beside]["tail"]) - np.array(bone["DEF-f_%s.03.L" % finger]["tail"])
        turn = np.sign(np.cross(along, want) @ normal)

        def at(degrees):
            out = rest.copy()
            for i in np.nonzero(blend > 0)[0]:
                m = PS.rotation(normal, turn * degrees * blend[i], head)
                out[i] = m[:3, :3] @ rest[i] + m[:3, 3]
            return out

        best = 0.0
        for degrees in np.arange(0.5, 40.0, 0.5):
            body.co = at(degrees)
            if tree(finger).overlap(wall):
                break
            best = degrees
        body.co = at(best)
        m = PS.rotation(normal, turn * best, head)
        for name in chain:
            b = bone[name]
            b["head"], b["tail"] = [list(m[:3, :3] @ np.array(b[k]) + m[:3, 3]) for k in ("head", "tail")]
            b["z_axis"] = list(m[:3, :3] @ np.array(b["z_axis"]))
        case["extra"]["swung_%s_deg" % finger] = float(best)


def _v_dense(case, extras, cuts):
    body = case["pieces"][0]
    me = bpy.data.meshes.new("dense")
    me.from_pydata(body.co.tolist(), [], body.faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64)
    faces = [list(p.vertices) for p in me.polygons]
    home, allowed = _labels_from_nearest(body, co)
    case["pieces"][0] = Piece("body", co, faces, home, allowed)
    bpy.data.meshes.remove(me)
