# SPDX-License-Identifier: GPL-2.0-or-later
"""Harder flat test characters, made from nothing by this script. Every case starts from the same friendly character (the joints of the study's plain one) and breaks
one assumption; the *_hard cases break several at once. Ground truth: the PIVOT the artist would turn the piece at, not the middle of an overlap.

make(case) builds the character in the open file and returns the truth: dict(joints={limb: {joint: world xyz}}, normal=plane normal toward the viewer, up=...).
Run as a script it writes blend/<case>.blend and .json for all cases:  run_bfa.sh - hard/make_hard.py [-- case ...]
"""
import sys, os, json, math
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "blend")
COL = dict(torso=(0.23, 0.45, 0.70), head=(0.93, 0.72, 0.56), upper_arm=(0.83, 0.36, 0.30), forearm=(0.93, 0.62, 0.24), hand=(0.93, 0.72, 0.56), thigh=(0.25, 0.55, 0.38),
           shin=(0.45, 0.70, 0.40), foot=(0.35, 0.22, 0.45), arm=(0.83, 0.36, 0.30), sleeve=(0.2, 0.3, 0.6), cuff=(0.9, 0.9, 0.9), bg=(0.75, 0.85, 0.9))
DEPTH = dict(bg=0.5, torso=0.0, head=-0.010, upper_arm=-0.020, forearm=-0.030, hand=-0.040, arm=-0.030, thigh=0.020, shin=0.015, foot=0.010, sleeve=-0.050, cuff=-0.055)
J_ARM = dict(shoulder=(0.21, 1.43), elbow=(0.38, 1.18), wrist=(0.52, 0.94), hand_tip=(0.605, 0.795))
J_LEG = dict(hip=(0.10, 0.92), knee=(0.135, 0.52), ankle=(0.150, 0.11), toe_tip=(0.265, 0.045))

IMAGE = ["base", "square", "irregular", "pivot_shoulder", "pivot_wrist", "pivot_both", "overlap_much", "overlap_barely", "alpha_soft", "alpha_texture", "alpha_wash", "alpha_stray",
         "plane_scaled", "plane_rotated", "plane_empties", "side_view", "side_straight", "tilt_z20", "tilt_x30", "ground_xy", "side_yz", "size_017", "size_005", "size_17", "size_170", "backdrop", "sleeve",
         "rigged", "stout", "image_hard", "image_harder"]
GP = ["gp_base", "gp_closed_nofill", "gp_open_outline", "gp_open_filled", "gp_two_lines", "gp_details", "gp_lines_fills", "gp_cross", "gp_frames", "gp_layer_move", "gp_layer_parented", "gp_weighted", "gp_hard"]
RNG = np.random.default_rng(7)


def V2(p):
    return np.array(p, float)


# ---------------------------------------------------------------------------------------------- piece shapes (2D: x, z), as signed distances and as outlines
class Shape:
    """a tapered limb piece between a and b, radius ra to rb, running ea past a and eb past b. end: round | square; wob: outline waviness; extra: other shapes joined (fingers)"""
    def __init__(s, a, b, ra, rb, ea=None, eb=None, end="round", wob=0.0, extra=(), seed=0):
        s.a, s.b, s.ra, s.rb, s.end, s.wob, s.extra = V2(a), V2(b), ra, rb, end, wob, list(extra)
        s.ea = ra if ea is None else ea
        s.eb = rb if eb is None else eb
        s.ph = np.random.default_rng(seed).uniform(0, 6.28, 6)
        d = s.b - s.a
        s.L = float(np.hypot(*d))
        s.d = d / s.L if s.L > 1e-9 else V2((0, 1))
        s.n = V2((-s.d[1], s.d[0]))

    def sd(s, X, Z):
        t = (X - s.a[0]) * s.d[0] + (Z - s.a[1]) * s.d[1]
        q = (X - s.a[0]) * s.n[0] + (Z - s.a[1]) * s.n[1]
        # the round end of radius r is moved so the piece ends ea / eb past its joints
        a0, b0 = (s.ra - s.ea, s.L - s.rb + s.eb) if s.end == "round" else (-s.ea, s.L + s.eb)
        u = np.clip(t / max(s.L, 1e-9), 0, 1)
        r = s.ra + (s.rb - s.ra) * u
        if s.wob:
            r = r * (1 + s.wob * (np.sin(9 * u + s.ph[0]) * 0.6 + np.sin(23 * u + s.ph[1] + np.sign(q)) * 0.4))
        if s.end == "round":
            out = np.hypot(t - np.clip(t, a0, max(a0, b0)), q) - r
        else:
            jag = s.wob * 0.03 * np.sin(120 * q + s.ph[2])
            out = np.maximum(np.maximum(np.abs(q) - r, a0 - t + jag), t - b0 + jag)
        for e in s.extra:
            out = np.minimum(out, e.sd(X, Z))
        return out

    def box(s, grow=0.0):
        P = [s.a - s.d * max(s.ea, 0), s.b + s.d * max(s.eb, 0)]
        r = max(s.ra, s.rb) * (1 + 1.5 * s.wob) + grow
        lo, hi = np.min(P, axis=0) - r, np.max(P, axis=0) + r
        for e in s.extra:
            l, h = e.box(grow)
            lo, hi = np.minimum(lo, l), np.maximum(hi, h)
        return lo, hi

    def outline(s, step=0.02):
        """closed polygon of the main shape (extras left out), points about `step` apart"""
        a0, b0 = (s.ra - s.ea, s.L - s.rb + s.eb) if s.end == "round" else (-s.ea, s.L + s.eb)
        A, B = s.a + s.d * a0, s.a + s.d * b0
        def arc(c, r, u, sg):
            return [c + r * (math.cos(x) * s.n * sg + math.sin(x) * u) for x in np.linspace(0, math.pi, 9)]
        if s.end == "round":
            poly = arc(B, s.rb, s.d, -1) + arc(A, s.ra, -s.d, 1)
        else:
            poly = [B - s.n * s.rb, B + s.n * s.rb, A + s.n * s.ra, A - s.n * s.ra]
        out = []
        for p, q in zip(poly, poly[1:] + poly[:1]):
            k = max(1, int(np.hypot(*(q - p)) / step))
            out += [p + (q - p) * i / k for i in range(k)]
        return out

    def sides(s):
        """the two long contours only, as open lines from a to b"""
        n = max(2, int(s.L / 0.02))
        return [[s.a + s.d * s.L * i / n + s.n * sg * (s.ra + (s.rb - s.ra) * i / n) for i in range(n + 1)] for sg in (1, -1)]


def hand(wr, tip, r0, r1, ea, fingers, end="round", wob=0.0):
    wr, tip = V2(wr), V2(tip)
    d = tip - wr
    L = float(np.hypot(*d)); d = d / L
    if not fingers:
        return Shape(wr, tip - d * r1, r0, r1, ea=ea, eb=r1, end=end, wob=wob)
    n = V2((-d[1], d[0]))
    palm = wr + d * L * 0.5
    ex = [Shape(palm + n * k * 0.020, palm + n * k * 0.026 + d * (L * 0.5 - 0.011 - abs(k) * 0.008), 0.011, 0.010) for k in (-1.4, -0.5, 0.5, 1.4)]
    ex.append(Shape(wr + d * L * 0.25, wr + d * L * 0.45 + n * 0.075, 0.014, 0.011))
    return Shape(wr, palm, r0, 0.040, ea=ea, eb=0.02, end="round", wob=wob, extra=ex)


def build_shapes(case):
    """{piece: Shape} (world plane coordinates x, z) and the pivots"""
    arm, leg = dict(J_ARM), dict(J_LEG)
    k = dict(end="round", wob=0.0, fingers=False)
    o = {}                                         # overlaps: how far each piece runs past its joints (None = its radius)
    stout = 1.0
    side = case in ("side_view", "side_straight", "image_hard", "image_harder")
    if case in ("square",):
        k["end"] = "square"
    if case in ("irregular", "image_hard", "image_harder"):
        k.update(end="square", wob=0.16, fingers=True)
    if case == "gp_hard":
        k.update(end="square")
    if case == "overlap_much":
        o = dict(ua=(None, 0.14), fa=(0.13, 0.10), ha=0.09, th=(None, 0.17), sh=(0.17, 0.12), fo=0.09)
    if case == "overlap_barely":
        o = dict(ua=(None, 0.008), fa=(0.008, 0.006), ha=0.006, th=(None, 0.010), sh=(0.010, 0.008), fo=0.008)
    if case in ("pivot_wrist", "pivot_both", "image_harder", "gp_hard"):
        o = dict(ua=(None, None), fa=(None, 0.010), ha=0.055)        # the forearm picture stops 1 cm past the wrist, the hand picture has a 5.5 cm stump under it
    if case == "stout":
        stout = 1.75                               # a chibi: thick short limbs on the same joints
    if side:
        # a profile: the near arm hangs over the torso with a small bend, the far arm shows beside it; the legs stride a little
        arm = dict(shoulder=(0.00, 1.38), elbow=(-0.03, 1.10), wrist=(0.05, 0.84), hand_tip=(0.085, 0.68))
        if case == "side_straight":
            arm = dict(shoulder=(0.00, 1.38), elbow=(0.0, 1.10), wrist=(0.0, 0.84), hand_tip=(0.0, 0.68))
        leg = dict(hip=(0.01, 0.92), knee=(0.05, 0.52), ankle=(0.00, 0.11), toe_tip=(0.13, 0.045))
    J = {}
    for sd, sg in (("L", 1), ("R", -1)):
        if side and sd == "R":                     # the far limbs: swung to the other side
            J["arm.R"] = dict(shoulder=(0.02, 1.38), elbow=(0.09, 1.11), wrist=(0.23, 0.89), hand_tip=(0.31, 0.75))
            J["leg.R"] = dict(hip=(-0.01, 0.92), knee=(-0.09, 0.53), ankle=(-0.21, 0.15), toe_tip=(-0.09, 0.06))
        else:
            J["arm." + sd] = {a: (sg * p[0], p[1]) for a, p in arm.items()}
            J["leg." + sd] = {a: (sg * p[0], p[1]) for a, p in leg.items()}
    S = {}
    S["torso"] = Shape((0, 0.94), (0, 1.40), 0.140 * (0.85 if side else 1), 0.185 * (0.72 if side else 1), end="round")
    S["head"] = Shape((0, 1.66), (0, 1.70), 0.13, 0.13)
    g = lambda key, i: (o.get(key) or (None, None))[i]
    for i, sd in enumerate("LR"):
        a, l = J["arm." + sd], J["leg." + sd]
        w = dict(end=k["end"], wob=k["wob"])
        ua_a, ea = V2(a["shoulder"]), g("ua", 0)
        if case in ("pivot_shoulder", "pivot_both", "image_harder"):
            # the pivot lies inside the torso, the arm picture starts at the deltoid: 5.5 cm further out along the arm (its round end centre is there, not at the pivot)
            d = V2(a["elbow"]) - ua_a
            ua_a = ua_a + d / np.hypot(*d) * 0.055
        S["upper_arm." + sd] = Shape(ua_a, a["elbow"], 0.058 * stout, 0.046 * stout, ea, g("ua", 1), seed=10 + i, **w)
        S["forearm." + sd] = Shape(a["elbow"], a["wrist"], 0.046 * stout, 0.033 * stout, g("fa", 0), g("fa", 1), seed=20 + i, **w)
        S["hand." + sd] = hand(a["wrist"], a["hand_tip"], 0.034 * stout, 0.047, o.get("ha"), k["fingers"], w["end"] if not k["fingers"] else "round", w["wob"])
        S["thigh." + sd] = Shape(l["hip"], l["knee"], 0.082 * min(stout, 1.25), 0.056 * stout, g("th", 0), g("th", 1), seed=30 + i, **w)
        S["shin." + sd] = Shape(l["knee"], l["ankle"], 0.056 * stout, 0.040 * stout, g("sh", 0), g("sh", 1), seed=40 + i, **w)
        f = V2(l["toe_tip"]) - V2(l["ankle"]); f = f / np.hypot(*f)
        S["foot." + sd] = Shape(l["ankle"], V2(l["toe_tip"]) - f * 0.036, 0.043 * stout, 0.036, o.get("fo"), 0.036, seed=50 + i, **w)
        if case in ("sleeve", "image_harder"):     # a short sleeve over the upper arm and a cuff over the wrist: two more pictures on the same limb
            m = V2(a["shoulder"]) * 0.45 + V2(a["elbow"]) * 0.55
            S["sleeve." + sd] = Shape(a["shoulder"], m, 0.070, 0.068, end="square")
            u = V2(a["wrist"]) - V2(a["elbow"]); u = u / np.hypot(*u)
            S["cuff." + sd] = Shape(V2(a["wrist"]) - u * 0.05, V2(a["wrist"]) - u * 0.005, 0.044, 0.044, 0.0, 0.0, end="square")
    return S, J


def depth_of(name, case):
    kind, _, sd = name.partition(".")
    d = DEPTH[kind]
    if case in ("side_view", "side_straight", "image_hard", "image_harder") and sd == "R":
        d += 0.10 if kind in ("upper_arm", "forearm", "hand", "sleeve", "cuff") else 0.03          # the far side is behind the body
    if case in ("side_view", "side_straight", "image_hard", "image_harder") and sd == "L" and kind in ("thigh", "shin", "foot"):
        d -= 0.025                                                    # the near leg lies in front of the body, behind the near arm
    return d


# ---------------------------------------------------------------------------------------------- pictures
def smooth_noise(h, w, cell, rng):
    gh, gw = h // cell + 3, w // cell + 3
    g = rng.random((gh, gw))
    y, x = np.arange(h) / cell, np.arange(w) / cell
    i, j = y.astype(int), x.astype(int)
    fy, fx = (y - i)[:, None], (x - j)[None, :]
    return (g[i][:, j] * (1 - fy) * (1 - fx) + g[i + 1][:, j] * fy * (1 - fx) + g[i][:, j + 1] * (1 - fy) * fx + g[i + 1][:, j + 1] * fy * fx)


def picture(name, shape, case, ang, ppm, seed):
    """the picture in a frame turned by `ang` (0 = upright); -> image, centre (x, z), width, height in metres"""
    c, s = math.cos(ang), math.sin(ang)
    lo, hi = shape.box(0.02)
    corners = np.array([(x, z) for x in (lo[0], hi[0]) for z in (lo[1], hi[1])])
    if ang:                                          # tight box in the turned frame, from the shape's own cells
        X, Z = np.meshgrid(np.linspace(lo[0], hi[0], 160), np.linspace(lo[1], hi[1], 160))
        m = shape.sd(X, Z) < 0.02
        corners = np.stack([X[m], Z[m]], 1)
    U, W = corners[:, 0] * c + corners[:, 1] * s, -corners[:, 0] * s + corners[:, 1] * c
    pad = 0.05 if case in ("alpha_stray", "image_hard", "image_harder") else 0.006
    u0, u1, w0, w1 = U.min() - pad, U.max() + pad, W.min() - pad, W.max() + pad
    if case in ("alpha_soft",):
        u0, u1, w0, w1 = u0 - 0.03, u1 + 0.03, w0 - 0.03, w1 + 0.03
    nw, nh = max(8, int((u1 - u0) * ppm)), max(8, int((w1 - w0) * ppm))
    A, B = np.meshgrid(u0 + (np.arange(nw) + 0.5) * (u1 - u0) / nw, w0 + (np.arange(nh) + 0.5) * (w1 - w0) / nh)
    X, Z = A * c - B * s, A * s + B * c
    sd = shape.sd(X, Z)
    rng = np.random.default_rng(seed)
    a = np.clip(0.5 - sd * ppm, 0, 1)
    kind = name.split(".")[0]
    if kind != "bg":
        if case in ("alpha_soft", "image_harder"):   # feathered: 3 cm from solid to nothing, the drawn line in the middle (2 cm in the combined case)
            a = np.clip(0.5 - sd / (0.03 if case == "alpha_soft" else 0.02), 0, 1)
        if case in ("alpha_texture", "image_hard"):  # a dry brush: alpha from noise, holes and thin places
            n = 0.6 * smooth_noise(nh, nw, 14, rng) + 0.4 * smooth_noise(nh, nw, 4, rng)
            a = a * np.clip(0.15 + 1.5 * n, 0, 1)
        if case == "alpha_wash":                     # a translucent wash: 45 % alpha everywhere
            a = a * 0.45
        if case in ("alpha_stray", "image_hard", "image_harder"):       # a 25 % halo plus 40 stray specks of 2 to 4 px, some of them nearly solid, anywhere in the picture
            a = np.maximum(a, 0.25 * np.clip((0.03 - sd) / 0.03, 0, 1))
            for _ in range(40):
                y, x, r = rng.integers(0, nh), rng.integers(0, nw), int(rng.integers(1, 3))
                a[max(0, y - r):y + r, max(0, x - r):x + r] = np.maximum(a[max(0, y - r):y + r, max(0, x - r):x + r], rng.uniform(0.2, 0.95))
    ink = np.clip((sd + 0.006) * ppm + 0.5, 0, 1)[..., None]
    rgb = V2(COL[kind])[None, None, :] * (1 - ink) + np.array((0.1, 0.07, 0.07)) * ink
    px = np.zeros((nh, nw, 4), np.float32)
    px[..., :3], px[..., 3] = rgb, a
    img = bpy.data.images.new(name, nw, nh, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    uc, wc = (u0 + u1) / 2, (w0 + w1) / 2
    return img, (uc * c - wc * s, uc * s + wc * c), u1 - u0, w1 - w0


def picture_material(name, img):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    tex, emit, tr, mix, out = (nt.nodes.new(t) for t in ("ShaderNodeTexImage", "ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeOutputMaterial"))
    tex.image = img
    nt.links.new(tex.outputs["Color"], emit.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(emit.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = 'BLENDED'
    return m


def picture_plane(name, shape, case, coll, G, ppm, seed):
    unit = case in ("plane_scaled", "plane_rotated", "plane_empties", "image_hard", "image_harder")
    ang = 0.0
    if case in ("plane_rotated", "plane_empties", "image_hard", "image_harder") and name.split(".")[0] not in ("torso", "head", "bg"):
        ang = math.atan2(shape.d[1], shape.d[0]) + math.pi / 2             # drawn upright in its own picture, the plane is turned into place
    img, (cx, cz), w, h = picture(name, shape, case, ang, ppm, seed)
    d = depth_of(name, case)
    me = bpy.data.meshes.new(name)
    hw, hh = (0.5, 0.5) if unit else (w / 2, h / 2)
    me.from_pydata([(-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.materials.append(picture_material(name, img))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    M = Matrix.Translation((cx, d, cz)) @ Matrix.Rotation(-ang, 4, 'Y')
    if unit:
        M = M @ Matrix.Diagonal((w, 1, h, 1))
    ob.matrix_world = G @ M
    return ob


# ---------------------------------------------------------------------------------------------- Grease Pencil
def gp_mat(gp, name, colour, fill, line):
    m = bpy.data.materials.new(name)
    bpy.data.materials.create_gpencil_data(m)
    m.grease_pencil.show_fill, m.grease_pencil.show_stroke = fill, line
    m.grease_pencil.fill_color = (*[c ** 2.2 for c in colour], 1)
    m.grease_pencil.color = (0.01, 0.01, 0.01, 1)
    gp.materials.append(m)
    return len(gp.materials) - 1, fill, line, colour


FILL_ID = [0]


def add_stroke(dr, pts, y, mat, cyclic, back=None, radius=0.004):
    # in this version a stroke is filled by its own fill_id, no longer by the material's Fill switch: without it nothing is filled on screen. mat: (slot, filled, line, colour)
    mat, filled, line, colour = mat
    n = len(dr.strokes)
    dr.add_strokes([len(pts)])
    st = dr.strokes[n]
    st.cyclic, st.material_index = cyclic, mat
    for p, q in zip(st.points, pts):
        v = Vector((q[0], y, q[1]))
        p.position = back @ v if back is not None else v
        p.radius, p.opacity = radius, 1.0
    if filled:
        FILL_ID[0] += 1
        st.fill_id = FILL_ID[0]
        st.fill_opacity = 1.0
        if not line:
            st.hide_stroke = True


ORDER = ["thigh.R", "thigh.L", "shin.R", "shin.L", "foot.R", "foot.L", "torso", "head", "upper_arm.R", "upper_arm.L", "forearm.R", "forearm.L", "hand.R", "hand.L"]


def make_gp(case, coll, S, J, G):
    gp = bpy.data.grease_pencils.new("Character GP")
    gp.stroke_depth_order = '2D'
    ob = bpy.data.objects.new("Character GP", gp)
    coll.objects.link(ob)
    ob.matrix_world = G
    both = {k: gp_mat(gp, "both_" + k, c, True, True) for k, c in COL.items()}
    line = gp_mat(gp, "line", (0, 0, 0), False, True)
    fill = {k: gp_mat(gp, "fill_" + k, c, True, False) for k, c in COL.items()}
    layers = {}

    def layer(n):
        if n not in layers:
            layers[n] = gp.layers.new(n)
            layers[n].frames.new(1)
        return layers[n]
    backs = {}
    if case in ("gp_layer_move", "gp_hard"):          # the layer itself is moved and turned; the points are stored so the drawing looks the same
        for n in ("upper_arm.L", "forearm.L", "hand.L"):
            l = layer(n)
        for n, t, r in (("upper_arm.L", (0.3, 0, 0.1), 0.2), ("forearm.L", (-0.2, 0, 0.25), -0.35), ("hand.L", (0.1, 0, -0.3), 0.5)):
            layers[n].translation = t
            layers[n].rotation = (0, r, 0)
            bpy.context.view_layer.update()
            backs[n] = layers[n].matrix_local.inverted()
    if case == "gp_layer_parented":                   # the three arm layers hang from an empty that was moved after (the drawing goes with it)
        pass
    for n in ORDER:
        s, kind = S[n], n.split(".")[0]
        y = depth_of(n, case)
        poly = s.outline()
        limb = kind not in ("torso", "head")
        b = backs.get(n)
        if case in ("gp_base", "gp_layer_move", "gp_layer_parented", "gp_weighted", "gp_frames") or not limb and case not in ("gp_lines_fills", "gp_hard"):
            add_stroke(layer(n).frames[0].drawing, poly, y, both[kind], True, b)
        elif case == "gp_closed_nofill":
            add_stroke(layer(n).frames[0].drawing, poly, y, line, True, b)
        elif case == "gp_open_outline":               # drawn with one pull of the pen that does not quite close (about 1 cm open)
            add_stroke(layer(n).frames[0].drawing, poly[:-1], y, line, False, b)
        elif case == "gp_open_filled":                # the same open pull of the pen, filled: on screen a solid shape
            add_stroke(layer(n).frames[0].drawing, poly[:-1], y, both[kind], False, b)
        elif case == "gp_two_lines":                  # open contours: the two sides of each piece, no ends
            for q in s.sides():
                add_stroke(layer(n).frames[0].drawing, q, y, line, False, b)
        elif case in ("gp_details", "gp_hard"):       # a fill, its ink line as a separate open stroke, two fold lines
            dr = layer(n).frames[0].drawing
            add_stroke(dr, poly, y, fill[kind], True, b)
            add_stroke(dr, poly[:-1], y, line, False, b)
            for f in (0.35, 0.6):
                c = s.a + s.d * s.L * f
                add_stroke(dr, [c + s.n * s.ra * x + s.d * 0.01 * math.sin(3 * x) for x in np.linspace(-0.7, 0.3, 8)], y, line, False, b, 0.002)
        elif case == "gp_lines_fills":                # the usual two layers: Fills with every colour shape, Lines with every contour
            pass
        elif case == "gp_cross":                      # strokes that do not follow the layers: see below
            if kind not in ("upper_arm", "forearm", "hand"):
                add_stroke(layer(n).frames[0].drawing, poly, y, both[kind], True, b)
    if case == "gp_lines_fills":
        for n in ORDER:
            add_stroke(layer("Fills").frames[0].drawing, S[n].outline(), depth_of(n, case), fill[n.split(".")[0]], True)
        for n in ORDER:
            add_stroke(layer("Lines").frames[0].drawing, S[n].outline()[:-1], depth_of(n, case), line, False)
    if case == "gp_cross":
        # layer "Sleeve": one closed shape from the shoulder past the elbow to the middle of the forearm; layer "Skin": the forearm from its middle and the hand in one stroke
        for sd in "LR":
            a = {k: V2(v) for k, v in J["arm." + sd].items()}
            for ln, pts, r in (("Sleeve." + sd, [a["shoulder"], a["elbow"], (a["elbow"] + a["wrist"]) / 2], (0.058, 0.048, 0.046)),
                               ("Skin." + sd, [(a["elbow"] + a["wrist"]) / 2, a["wrist"], a["hand_tip"] - (a["hand_tip"] - a["wrist"]) * 0.28], (0.038, 0.033, 0.045))):
                add_stroke(layer(ln).frames[0].drawing, chain_outline(pts, r), -0.03 if ln[1] == "l" else -0.035, both["upper_arm" if ln[1] == "l" else "hand"], True)
    if case in ("gp_frames", "gp_hard"):              # a second drawing at frame 10: the left arm raised 40 degrees at the shoulder
        c = V2(J["arm.L"]["shoulder"])
        a = math.radians(40)
        R = np.array(((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))))
        for n in ("upper_arm.L", "forearm.L", "hand.L"):
            fr = layers[n].frames.new(10)
            kind = n.split(".")[0]
            polyr = [c + R @ (p - c) for p in S[n].outline()]
            if case == "gp_hard":                     # the second drawing was drawn anew: ink first, then the fill
                add_stroke(fr.drawing, polyr[:-1], depth_of(n, case), line, False, backs.get(n))
                add_stroke(fr.drawing, polyr, depth_of(n, case), fill[kind], True, backs.get(n))
            else:
                add_stroke(fr.drawing, polyr, depth_of(n, case), both[kind], True)
        J["arm.L"] = {k: tuple(c + R @ (V2(v) - c)) for k, v in J["arm.L"].items()}
        bpy.context.scene.frame_set(10)
    if case == "gp_layer_parented":
        e = bpy.data.objects.new("Arm pivot", None)
        coll.objects.link(e)
        e.location = (0.21, 0, 1.43)
        bpy.context.view_layer.update()
        for n in ("upper_arm.L", "forearm.L", "hand.L"):
            layers[n].parent = e
        bpy.context.view_layer.update()
        c, ang = V2((0.21, 1.43)), 25.0
        e.rotation_euler = (0, math.radians(-ang), 0)
        bpy.context.view_layer.update()
        a = math.radians(ang)
        R = np.array(((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))))
        J["arm.L"] = {k: tuple(c + R @ (V2(v) - c)) for k, v in J["arm.L"].items()}
    return ob


def chain_outline(pts, r):
    """closed outline of a bent chain (offset lines and round ends)"""
    pts = [V2(p) for p in pts]
    d = [(b - a) / np.hypot(*(b - a)) for a, b in zip(pts, pts[1:])]
    L, Rr = [], []
    for i, p in enumerate(pts):
        t = d[max(i - 1, 0)] + d[min(i, len(d) - 1)]
        t = t / np.hypot(*t)
        n = V2((-t[1], t[0]))
        L.append(p + n * r[i]); Rr.append(p - n * r[i])
    cap = lambda c, rr, u, sg: [c + rr * (math.cos(x) * V2((-u[1], u[0])) * sg + math.sin(x) * u) for x in np.linspace(0, math.pi, 9)[1:-1]]
    poly = Rr + cap(pts[-1], r[-1], d[-1], -1) + L[::-1] + cap(pts[0], r[0], -d[0], -1)
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        k = max(1, int(np.hypot(*(q - p)) / 0.02))
        out += [p + (q - p) * i / k for i in range(k)]
    return out


# ---------------------------------------------------------------------------------------------- the whole character
def old_rig(coll, S, J, objs=None, gp=None):
    """a simple rig the artist already has: one bone per limb piece, the pieces parented to the bones (or the Grease Pencil weighted to them)"""
    arm = bpy.data.armatures.new("Old rig")
    rig = bpy.data.objects.new("Old rig", arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for limb, names in (("arm", ("upper_arm", "forearm", "hand")), ("leg", ("thigh", "shin", "foot"))):
        for sd in "LR":
            pts = list(J["%s.%s" % (limb, sd)].values())
            last = None
            for n, a, b in zip(names, pts, pts[1:]):
                e = arm.edit_bones.new("old_%s.%s" % (n, sd))
                e.head, e.tail = (a[0], 0, a[1]), (b[0], 0, b[1])
                e.parent = last
                last = e
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    for n, ob in (objs or {}).items():
        b = "old_" + n
        if b in rig.data.bones:
            mw = ob.matrix_world.copy()
            ob.parent, ob.parent_type, ob.parent_bone = rig, 'BONE', b
            bpy.context.view_layer.update()
            ob.matrix_world = mw
    if gp is not None:
        for l in gp.data.layers:
            if "old_" + l.name in rig.data.bones:
                gp.vertex_groups.new(name="old_" + l.name)
                dr = l.frames[0].drawing
                k = sum(len(s.points) for s in dr.strokes)
                dr.set_vertex_weights("old_" + l.name, list(range(k)), [1.0] * k)
        md = gp.modifiers.new("Armature", 'GREASE_PENCIL_ARMATURE')
        md.object = rig
    return rig


def make(case):
    S, J = build_shapes(case)
    coll = bpy.data.collections.new("Character")
    bpy.context.scene.collection.children.link(coll)
    G = Matrix.Identity(4)
    if case == "tilt_z20":
        G = Matrix.Rotation(math.radians(20), 4, 'Z')
    elif case == "tilt_x30":
        G = Matrix.Rotation(math.radians(-30), 4, 'X')
    elif case == "ground_xy":
        G = Matrix.Rotation(math.radians(-90), 4, 'X')
    elif case == "side_yz":
        G = Matrix.Rotation(math.radians(90), 4, 'Z')
    elif case.startswith("size_"):
        G = Matrix.Scale({"size_017": 0.1, "size_005": 0.03, "size_17": 10.0, "size_170": 100.0}[case], 4)
    objs = {}
    if case.startswith("gp"):
        ob = make_gp(case, coll, S, J, G)
        if case == "gp_weighted":
            old_rig(coll, S, J, gp=ob)
    else:
        if case == "backdrop":
            S["bg"] = Shape((-1.6, 0.9), (1.6, 0.9), 1.1, 1.1, 0, 0, end="square")
        for i, (n, s) in enumerate(S.items()):
            objs[n] = picture_plane(n, s, case, coll, G, 60.0 if n == "bg" else 500.0, 100 + i)
        if case in ("plane_empties", "image_hard", "image_harder"):       # a control empty per limb, scaled 0.4 and turned, the character under one more
            top = bpy.data.objects.new("Character ctrl", None)
            coll.objects.link(top)
            top.matrix_world = Matrix.Translation((0.3, 0, 0.2)) @ Matrix.Rotation(0.4, 4, 'Y') @ Matrix.Scale(0.4, 4)
            for limb, names in (("arm.L", ("upper_arm.L", "forearm.L", "hand.L")), ("arm.R", ("upper_arm.R", "forearm.R", "hand.R"))):
                e = bpy.data.objects.new("ctrl " + limb, None)
                coll.objects.link(e)
                e.parent = top
                bpy.context.view_layer.update()
                e.matrix_world = Matrix.Translation((0.1, 0, 1.2)) @ Matrix.Rotation(-0.7, 4, 'Y') @ Matrix.Scale(0.7, 4)
                bpy.context.view_layer.update()
                for n in names:
                    mw = objs[n].matrix_world.copy()
                    objs[n].parent = e
                    objs[n].matrix_world = mw
            for n, o in objs.items():
                if o.parent is None and n != "bg":
                    mw = o.matrix_world.copy()
                    o.parent = top
                    o.matrix_world = mw
        if case == "rigged":
            old_rig(coll, S, J, objs=objs)
    bpy.context.view_layer.update()
    dm = {"arm": -0.03, "leg": 0.015}
    T = {l: {j: list(G @ Vector((p[0], dm[l[:3]], p[1]))) for j, p in d.items()} for l, d in J.items()}
    n = (G.to_3x3() @ Vector((0, -1, 0))).normalized()
    up = (G.to_3x3() @ Vector((0, 0, 1))).normalized()
    return dict(case=case, joints=T, normal=list(n), up=list(up), size=G.median_scale)


def new_file():
    bpy.ops.wm.read_factory_settings(use_empty=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    for c in (a or IMAGE + GP):
        new_file()
        T = make(c)
        json.dump(T, open(os.path.join(OUT, c + ".json"), "w"), indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, c + ".blend"), compress=True)
        print("made", c, flush=True)
