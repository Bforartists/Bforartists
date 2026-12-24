# SPDX-License-Identifier: GPL-2.0-or-later
"""the second check's own cutout characters. Nothing is shared with the generators of the build round: outlines are polygons with muscle bulges, square, pointed or uneven ends,
mitts with fingers, shoes with heels; the pieces run past a joint by an amount of their own on each side (so the drawn overlap is not centred on the pivot).
Writes my/blend/<case>.blend + .json (truth: the pivots the character was drawn around, the pieces of every limb).   run.sh - my/gen.py [-- case ...]"""
import sys, os, json, math
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "blend")
os.makedirs(OUT, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
v2 = lambda p: np.array(p, float)


# ------------------------------------------------------------------ outlines
def tube(a, b, wa, wb, ea, eb, style="round", bulge=0.0, at=0.35, rough=0.0, rng=None):
    """outline of a limb piece: pivot a to pivot b, half widths wa, wb, drawn ea past a and eb past b"""
    a, b = v2(a), v2(b)
    L = np.hypot(*(b - a))
    d = (b - a) / L
    p = np.array((-d[1], d[0]))
    t0, t1 = -ea, L + eb
    n = 40
    ts = t0 + (t1 - t0) * (1 - np.cos(np.linspace(0, math.pi, n))) / 2
    left, right = [], []
    for t in ts:
        f = min(max(t / L, 0), 1)
        w = wa + (wb - wa) * f + bulge * math.exp(-((f - at) / 0.22) ** 2)
        for tip, cap in ((t - t0, min(wa, (t1 - t0) / 2)), (t1 - t, min(wb, (t1 - t0) / 2))):
            c = cap * (1.0 if style == "round" else 0.18 if style == "square" else 0.5)
            if tip < c:
                k = tip / c
                w *= math.sqrt(max(0.0, 1 - (1 - k) ** 2)) if style != "square" else (0.8 + 0.2 * k)
        wl = w * (1 + (rng.normal(0, rough) if rough else 0))
        wr = w * (1 + (rng.normal(0, rough) if rough else 0))
        left.append(a + d * t + p * wl)
        right.append(a + d * t - p * wr)
    return np.array(left + right[::-1])


def rect(a, b, w, ea, eb):
    a, b = v2(a), v2(b)
    d = (b - a) / np.hypot(*(b - a))
    p = np.array((-d[1], d[0]))
    q0, q1 = a - d * ea, b + d * eb
    return np.array([q0 + p * w, q1 + p * w, q1 - p * w, q0 - p * w])


def disc(c, r, ry=None, n=36):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([c[0] + r * np.cos(t), c[1] + (ry or r) * np.sin(t)], 1)


def mitt(a, b, w, ea, thumb=1):
    """palm with three finger notches and a thumb; pivot a, finger tip b"""
    a, b = v2(a), v2(b)
    L = np.hypot(*(b - a))
    d = (b - a) / L
    p = np.array((-d[1], d[0])) * thumb
    pts = [(-ea, 0.62), (0.15 * L, 0.8), (0.3 * L, 1.0), (0.38 * L, 1.55), (0.55 * L, 1.75), (0.6 * L, 1.4), (0.5 * L, 1.0), (0.93 * L, 0.95), (0.97 * L, 0.6), (0.72 * L, 0.42), (L, 0.36),
           (L, -0.1), (0.74 * L, -0.2), (0.94 * L, -0.4), (0.9 * L, -0.8), (0.55 * L, -0.98), (0.25 * L, -0.95), (0, -0.75), (-ea, -0.62)]
    return np.array([a + d * t + p * s * w for t, s in pts])


def shoe(ank, toe, h, ea):
    """a side-on shoe: pivot at the ankle, heel behind, sole flat between heel and toe"""
    ank, toe = v2(ank), v2(toe)
    s = 1 if toe[0] >= ank[0] else -1
    sole = toe[1] - 0.35 * h
    x = lambda k: ank[0] + s * k
    L = abs(toe[0] - ank[0])
    return np.array([(x(-0.62 * h), ank[1] + ea), (x(0.62 * h), ank[1] + ea), (x(0.7 * h), ank[1] - 0.2 * h), (x(0.75 * L), toe[1] + 0.45 * h), (x(L - 0.1 * h), toe[1] + 0.3 * h), (x(L), toe[1]),
                     (x(L - 0.1 * h), sole), (x(-0.6 * h), sole), (x(-0.9 * h), sole + 0.5 * h)])


# ------------------------------------------------------------------ polygon to picture
def raster(poly, lo, w, h, ppm):
    """coverage 0..1 (h, w), 3 x 3 samples per pixel"""
    k = 3
    m = np.zeros((h * k, w * k), np.float32)
    P = (poly - lo) * ppm * k
    Q = np.roll(P, -1, axis=0)
    for r in range(h * k):
        y = r + 0.5
        c = (P[:, 1] <= y) != (Q[:, 1] <= y)
        if not c.any():
            continue
        xs = np.sort(P[c, 0] + (y - P[c, 1]) / (Q[c, 1] - P[c, 1]) * (Q[c, 0] - P[c, 0]))
        for a, b in zip(xs[::2], xs[1::2]):
            m[r, max(0, int(round(a))):max(0, int(round(b)))] = 1
    return m.reshape(h, k, w, k).mean(axis=(1, 3))


def blur(a, n):
    for _ in range(n):
        q = np.pad(a, 1, mode="edge")
        a = (q[1:-1, 1:-1] * 2 + q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 6
    return a


def material(name, img, how):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    if how == "opaque":
        nt.links.new(em.outputs[0], out.inputs[0])
        return m
    mix, tr = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeBsdfTransparent')
    if how == "math":
        mt = nt.nodes.new('ShaderNodeMath')
        mt.operation = 'MULTIPLY'
        mt.inputs[1].default_value = 1.0
        nt.links.new(tex.outputs["Alpha"], mt.inputs[0])
        nt.links.new(mt.outputs[0], mix.inputs[0])
    else:
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m


def picture(name, poly, y, col, coll, ppm, pad, origin, mode):
    if mode == "noalpha":          # the picture is cropped to the drawing and has no alpha channel: what shows is the whole picture
        pad = 0.0
    lo, hi = poly.min(0) - pad, poly.max(0) + pad
    w, h = max(8, int(math.ceil((hi[0] - lo[0]) * ppm))), max(8, int(math.ceil((hi[1] - lo[1]) * ppm)))
    a = raster(poly, lo, w, h, ppm)
    if mode == "soft":
        a = blur(a, 14)
    inner = blur(raster(poly, lo, w, h, ppm), 4)
    rgb = v2(col)[None, None, :] * np.clip((inner - 0.35) * 2.2, 0.15, 1)[..., None]
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = rgb
    if mode == "noalpha":
        px[..., :3] = rgb * a[..., None] + 1 - a[..., None]
        tmp = bpy.data.images.new("tmp", w, h, alpha=False)
        tmp.pixels.foreach_set(px.ravel())
        f = os.path.join(HERE, "tmp_%s.jpg" % name)
        tmp.file_format = 'JPEG'
        tmp.filepath_raw = f
        tmp.save()
        bpy.data.images.remove(tmp)
        img = bpy.data.images.load(f)
        img.pack()
        os.remove(f)
        img.name = name
    else:
        px[..., 3] = a
        if mode == "premul":
            px[..., :3] *= a[..., None]
        img = bpy.data.images.new(name, w, h, alpha=True)
        if mode == "premul":
            img.alpha_mode = 'PREMUL'
        img.pixels.foreach_set(px.ravel())
        img.pack()
    hi = lo + v2((w, h)) / ppm
    me = bpy.data.meshes.new(name)
    o = v2(origin) if origin is not None else (lo + hi) / 2
    me.from_pydata([(lo[0] - o[0], 0, lo[1] - o[1]), (hi[0] - o[0], 0, lo[1] - o[1]), (hi[0] - o[0], 0, hi[1] - o[1]), (lo[0] - o[0], 0, hi[1] - o[1])], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.materials.append(material(name, img, "opaque" if mode == "noalpha" else "math" if mode == "math" else "mix"))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob, Matrix.Translation((o[0], y, o[1]))


def cutout(name, poly, y, col, coll, origin):
    """one n-gon"""
    o = v2(origin) if origin is not None else poly.mean(0)
    A = 0.5 * float(np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1]))
    P = poly if A > 0 else poly[::-1]
    me = bpy.data.meshes.new(name)
    me.from_pydata([(p[0] - o[0], 0, p[1] - o[1]) for p in P], [], [tuple(range(len(P)))])
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1)
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob, Matrix.Translation((o[0], y, o[1]))


# ------------------------------------------------------------------ characters
COL = dict(torso=(.2, .45, .7), head=(.85, .65, .5), hair=(.3, .15, .1), up=(.75, .3, .25), lo=(.85, .55, .2), hand=(.85, .65, .5), thigh=(.2, .5, .35), shin=(.4, .65, .35), foot=(.3, .15, .35),
           sleeve=(.6, .2, .5), skirt=(.7, .2, .4), disc=(.4, .4, .45), finger=(.8, .6, .45), scarf=(.8, .1, .1))


class Char:
    def __init__(self):
        self.p, self.J, self.own = {}, {}, {}          # name -> (poly, y, colour key, pivot) ; limb -> joints ; limb -> piece names

    def add(self, name, poly, y, col, piv=None, limb=None):
        self.p[name] = (np.array(poly), y, COL[col], piv)
        if limb:
            self.own.setdefault(limb, []).append(name)


def human(c, A, L, wa, wl, ov, style="round", bulge=0.0, rough=0.0, seed=1, two=False, front_foot=False, pre="", depth=None, sides="LR", mode_hand="mitt"):
    """both arms and legs. A, L: {side: joints}; wa, wl: half widths; ov: (past the joint of the upper piece, before the joint of the lower piece) as shares of the half width there"""
    rng = np.random.default_rng(seed)
    dp = depth or (lambda k, s: dict(up=-.02, lo=-.025, hand=-.03, thigh=.012, shin=.008, foot=.004)[k])
    kw = dict(style=style, rough=rough, rng=rng)
    for s in sides:
        j = A[s]
        c.J[pre + "arm." + s] = dict(zip(("shoulder", "elbow", "wrist", "hand_tip"), j))
        lim = pre + "arm." + s
        c.add(pre + "UpArm_" + s, tube(j[0], j[1], wa[0], wa[1], wa[0] * ov[2], wa[1] * ov[0], bulge=bulge, **kw), dp("up", s), "up", j[0], lim)
        if two:          # forearm and hand in one drawing
            d = (v2(j[3]) - j[2])
            poly = np.concatenate([tube(j[1], j[2], wa[1], wa[2], wa[1] * ov[1], 0.0, bulge=bulge * .7, **kw)])
            n = len(poly) // 2
            hand = mitt(j[2], j[3], wa[3], 0.0, 1 if s == "L" else -1)
            hh = hand if s == "L" else hand[::-1]
            poly = np.concatenate([poly[:n - 4], hh[1:-1], poly[n + 4:]])
            c.add(pre + "LoArm_" + s, poly, dp("lo", s), "lo", j[1], lim)
        else:
            c.add(pre + "LoArm_" + s, tube(j[1], j[2], wa[1], wa[2], wa[1] * ov[1], wa[2] * ov[0], bulge=bulge * .7, **kw), dp("lo", s), "lo", j[1], lim)
            c.add(pre + "Hand_" + s, mitt(j[2], j[3], wa[3], wa[2] * ov[1], 1 if s == "L" else -1), dp("hand", s), "hand", j[2], lim)
        j = L[s]
        c.J[pre + "leg." + s] = dict(zip(("hip", "knee", "ankle", "toe_tip"), j))
        lim = pre + "leg." + s
        c.add(pre + "Thigh_" + s, tube(j[0], j[1], wl[0], wl[1], wl[0] * ov[2], wl[1] * ov[0], bulge=bulge, at=.3, **kw), dp("thigh", s), "thigh", j[0], lim)
        c.add(pre + "Shin_" + s, tube(j[1], j[2], wl[1], wl[2], wl[1] * ov[1], wl[2] * ov[0], bulge=bulge * 1.2, at=.28, **kw), dp("shin", s), "shin", j[1], lim)
        if front_foot:
            c.add(pre + "Foot_" + s, tube(j[2], j[3], wl[2] * 1.05, wl[3], wl[2] * ov[1], 0.0, style="round"), dp("foot", s), "foot", j[2], lim)
        else:
            c.add(pre + "Foot_" + s, shoe(j[2], j[3], wl[3], wl[2] * ov[1]), dp("foot", s), "foot", j[2], lim)


def mirror(j):
    return dict(L=[v2(p) for p in j], R=[v2((-p[0], p[1])) for p in j])


def tpoly(w, h0, h1, hipw):
    return np.array([(-hipw, h0 + .03), (-hipw * .85, h0), (hipw * .85, h0), (hipw, h0 + .03), (hipw * .82, (h0 + h1) / 2), (w, h1 - .06), (w * .75, h1), (w * .3, h1 + .02), (-w * .3, h1 + .02), (-w * .75, h1),
                     (-w, h1 - .06), (-hipw * .82, (h0 + h1) / 2)])


def make(case):
    c = Char()
    opt = dict(mode="alpha", ppm=420, pad=.02, origin="centre", G=Matrix.Identity(4), size=1.0, mesh=False)
    if case == "chibi":          # three heads tall, thick short limbs, origins all at the world origin
        human(c, mirror([(.17, .62), (.27, .48), (.35, .35), (.40, .25)]), mirror([(.085, .36), (.095, .22), (.10, .10), (.115, .015)]), (.055, .048, .042, .04), (.075, .062, .055, .052), (.9, .8, .9),
              front_foot=True)
        c.add("Torso", tpoly(.19, .32, .68, .16), 0, "torso")
        c.add("Head", disc((0, .95), .30, .28), -.04, "head")
        opt.update(origin="world")
    elif case == "lanky":          # tall and thin, n-gon mesh cutouts with muscle bulges, meaningless names, pivots at the joints
        human(c, mirror([(.20, 1.62), (.33, 1.26), (.39, .93), (.41, .76)]), mirror([(.10, 1.02), (.13, .56), (.12, .10), (.24, .03)]), (.045, .036, .026, .036), (.066, .045, .032, .06), (.7, 1.1, 1.1), bulge=.012)
        c.add("Torso", tpoly(.22, .95, 1.68, .15), 0, "torso")
        c.add("Head", disc((0, 1.88), .11, .14), -.012, "head")
        c.add("Neck", rect((0, 1.66), (0, 1.76), .045, .03, .03), .005, "head")
        opt.update(mesh=True, origin="pivot", rename="Plane.%03d")
    elif case == "robot":          # square plates that hardly overlap, a round joint plate over every elbow and knee, character on the YZ plane
        human(c, mirror([(.26, 1.35), (.34, 1.05), (.40, .76), (.43, .60)]), mirror([(.12, .86), (.13, .48), (.13, .12), (.27, .05)]), (.05, .045, .042, .045), (.068, .06, .05, .07), (.35, .35, .8), style="square")
        for s in "LR":
            for limb, k, r in (("arm.", "elbow", .05), ("leg.", "knee", .062)):
                c.add(k.title() + "Disc_" + s, disc(c.J[limb + s][k], r), -.035, "disc", c.J[limb + s][k], limb + s)
        c.add("Torso", rect((0, .84), (0, 1.40), .20, 0, 0), 0, "torso")
        c.add("Head", rect((0, 1.46), (0, 1.70), .13, 0, 0), -.01, "head")
        opt.update(mesh=True, G=Matrix.Rotation(math.radians(90), 4, 'Z'))
    elif case == "gown":          # bell sleeves, skirt over the thighs, long hair over the shoulders, premultiplied pictures with wide margins
        human(c, mirror([(.17, 1.38), (.27, 1.12), (.36, .90), (.41, .76)]), mirror([(.09, .90), (.11, .50), (.11, .12), (.12, .015)]), (.05, .042, .032, .042), (.075, .052, .038, .04), (.8, .9, .9),
              front_foot=True, bulge=.006)
        for s, k in (("L", 1), ("R", -1)):
            c.add("Bell_" + s, tube((k * .285, 1.09), (k * .345, .94), .05, .085, .01, .0, style="square"), -.027, "sleeve", None, "arm." + s)
            c.add("Lock_" + s, tube((k * .10, 1.60), (k * .15, 1.22), .05, .025, .02, .0), -.05, "hair")
        c.add("Torso", tpoly(.185, .86, 1.44, .15), 0, "torso")
        c.add("Skirt", np.array([(-.15, .98), (.15, .98), (.27, .52), (-.27, .52)]), -.006, "skirt")
        c.add("Head", disc((0, 1.62), .12, .14), -.04, "head")
        opt.update(mode="premul", pad=.09)
    elif case == "noalpha":          # pictures with no alpha channel, cropped to the drawing: every piece is a rectangle; arms straight down, legs straight
        human(c, mirror([(.25, 1.40), (.25, 1.11), (.25, .84), (.25, .68)]), mirror([(.09, .90), (.09, .50), (.09, .11), (.09, .02)]), (.05, .045, .036, .04), (.075, .055, .045, .05), (.7, .7, .8), front_foot=True, style="square")
        c.add("Torso", rect((0, .87), (0, 1.45), .19, 0, 0), 0, "torso")
        c.add("Head", disc((0, 1.60), .12, .13), -.01, "head")
        opt.update(mode="noalpha")
    elif case == "tiny_far":          # 4 cm tall, 280 m from the origin, turned 35 degrees, scale not applied
        human(c, mirror([(.18, 1.42), (.36, 1.24), (.40, .98), (.38, .82)]), mirror([(.09, .92), (.16, .54), (.15, .13), (.28, .04)]), (.055, .045, .036, .046), (.08, .058, .042, .06), (1.0, .7, 1.0), bulge=.01)
        c.add("Torso", tpoly(.2, .88, 1.48, .15), 0, "torso")
        c.add("Head", disc((0, 1.66), .12, .14), -.01, "head")
        opt.update(G=Matrix.Translation((250, -130, 12)) @ Matrix.Rotation(math.radians(35), 4, 'Z') @ Matrix.Scale(.0235, 4), size=.0235, ppm=260)
    elif case == "huge_floor":          # 60 m tall, lying on the ground seen from above, scale applied
        human(c, mirror([(.19, 1.40), (.40, 1.30), (.58, 1.12), (.68, 1.02)]), mirror([(.09, .90), (.18, .52), (.24, .13), (.36, .05)]), (.055, .046, .034, .044), (.08, .06, .044, .062), (.8, 1.2, .8), rough=.05, seed=9)
        c.add("Torso", tpoly(.2, .86, 1.46, .16), 0, "torso")
        c.add("Head", disc((0, 1.62), .13, .15), -.01, "head")
        opt.update(G=Matrix.Rotation(math.radians(-90), 4, 'X') @ Matrix.Scale(35, 4), size=35.0, mesh=True, apply=True, origin="pivot")
    elif case == "run_left":          # side view running to the left, knees and elbows sharply bent, near and far limbs 2 mm apart in depth
        near = lambda k, s: (-.006 if s == "L" else .006) + dict(up=-.004, lo=-.005, hand=-.006, thigh=-.001, shin=0, foot=.001)[k] * (1 if s == "L" else -.3)
        A = dict(L=[(0, 1.38), (.16, 1.16), (-.02, 1.00), (-.12, .94)], R=[(0, 1.38), (-.17, 1.17), (-.27, 1.40), (-.31, 1.52)])
        B = dict(L=[(0, .90), (-.30, .66), (-.14, .30), (-.26, .20)], R=[(.01, .90), (.17, .54), (.50, .56), (.54, .43)])
        human(c, A, B, (.052, .044, .034, .042), (.078, .056, .042, .058), (.9, .9, .9), bulge=.008, depth=near, front_foot=True)
        c.add("Torso", tube((0, .92), (-.03, 1.38), .13, .14, .1, .1), 0, "torso")
        c.add("Head", disc((-.06, 1.64), .13, .15), -.001, "head")
        c.add("Scarf", tube((.05, 1.47), (.42, 1.52), .04, .02, .02, 0), .003, "scarf")
        opt.update(ppm=500)
    elif case == "tpose":          # arms straight out to the side, legs straight, square overlaps
        human(c, mirror([(.20, 1.40), (.47, 1.40), (.72, 1.40), (.89, 1.40)]), mirror([(.10, .90), (.10, .50), (.10, .11), (.10, .01)]), (.055, .046, .036, .042), (.08, .06, .045, .05), (1.1, .8, .7), front_foot=True, style="point", bulge=.008)
        c.add("Torso", tpoly(.21, .86, 1.47, .165), 0, "torso")
        c.add("Head", disc((0, 1.63), .12, .14), -.01, "head")
        opt.update(origin="pivot", mode="math")
    elif case == "two_piece":          # forearm and hand in one drawing (the common cheap cutout); arms bent
        human(c, mirror([(.18, 1.38), (.30, 1.13), (.42, .92), (.50, .79)]), mirror([(.09, .90), (.12, .50), (.12, .11), (.25, .03)]), (.052, .044, .030, .044), (.078, .056, .042, .06), (.8, .8, .9), two=True, bulge=.006)
        c.add("Torso", tpoly(.19, .86, 1.44, .15), 0, "torso")
        c.add("Head", disc((0, 1.60), .12, .14), -.01, "head")
    elif case == "fingers":          # soft painted edges, four finger pieces on each hand, uneven outline, pictures of three pixel sizes
        human(c, mirror([(.18, 1.40), (.33, 1.17), (.46, .96), (.52, .86)]), mirror([(.09, .90), (.12, .51), (.13, .12), (.26, .04)]), (.054, .046, .036, .042), (.08, .058, .044, .06), (.9, 1.0, .9), rough=.06, seed=4)
        for s, k in (("L", 1), ("R", -1)):
            own = c.own["arm." + s]
            h = "Hand_" + s
            c.p[h] = (tube((k * .46, .96), (k * .51, .875), .036, .042, .034, .01), -.03, COL["hand"], (k * .46, .96))
            for i, dx in enumerate((-.03, -.01, .012, .034)):
                a = v2((k * (.508 + dx * .75), .872 + dx * .5))
                b = a + v2((k * .028, -.062 - .008 * (i in (1, 2))))
                c.add("Finger%d_%s" % (i, s), tube(a, b, .011, .009, .011, .009), -.032 - i * .0005, "finger", a, "arm." + s)
            c.J["arm." + s]["hand_tip"] = v2((k * .552, .795))
        c.add("Torso", tpoly(.2, .86, 1.46, .155), 0, "torso")
        c.add("Head", disc((0, 1.62), .12, .14), -.01, "head")
        opt.update(mode="soft", pad=.05, ppms=(180, 420, 760))
    elif case == "two_close":          # two characters side by side, the hand of one lying on the hand of the other
        for pre, dx, w in (("A_", 0.0, 1.0), ("B_", .92, .92)):
            m = lambda j, dx=dx: {s: [p + v2((dx, 0)) for p in q] for s, q in mirror(j).items()}
            human(c, m([(.18, 1.38), (.30, 1.13), (.40, .90), (.47, .77)]), m([(.09, .90), (.12, .50), (.12, .11), (.25, .03)]), (.052 * w, .044 * w, .034 * w, .042 * w), (.078 * w, .056 * w, .042 * w, .058 * w),
                  (.8, .9, .9), pre=pre, bulge=.006)
            c.add(pre + "Torso", tpoly(.19, .86, 1.44, .15) + v2((dx, 0)), 0, "torso")
            c.add(pre + "Head", disc((dx, 1.60), .12, .14), -.01, "head")
    elif case == "ape":          # arms longer and thicker than the legs, knuckles near the ground, wide belly
        human(c, mirror([(.27, 1.12), (.47, .74), (.46, .33), (.44, .15)]), mirror([(.13, .50), (.19, .29), (.17, .09), (.30, .03)]), (.09, .078, .062, .07), (.082, .064, .05, .056), (.8, .7, .8), bulge=.016)
        c.add("Torso", disc((0, .80), .28, .40), 0, "torso")
        c.add("Head", disc((0, 1.28), .15, .15), -.04, "head")
    elif case == "face":          # an ordinary character whose face, hair and buttons are pieces of their own (eyes, pupils, brows, nose, mouth, ears, fringe, five buttons)
        human(c, mirror([(.18, 1.38), (.30, 1.13), (.40, .90), (.46, .76)]), mirror([(.09, .90), (.12, .50), (.12, .11), (.25, .03)]), (.052, .044, .034, .042), (.078, .056, .042, .058), (.8, .9, .9), bulge=.006)
        c.add("Torso", tpoly(.19, .86, 1.44, .15), 0, "torso")
        c.add("Head", disc((0, 1.62), .13, .15), -.01, "head")
        c.add("Fringe", disc((0, 1.73), .12, .05), -.02, "hair")
        c.add("Nose", disc((0, 1.60), .012, .02), -.02, "hand")
        c.add("Mouth", disc((0, 1.545), .04, .012), -.02, "scarf")
        for s, k in (("L", 1), ("R", -1)):
            c.add("Eye_" + s, disc((k * .045, 1.64), .022, .028), -.02, "sleeve")
            c.add("Pupil_" + s, disc((k * .045, 1.64), .010, .012), -.022, "hair")
            c.add("Brow_" + s, tube((k * .025, 1.685), (k * .07, 1.688), .006, .006, 0, 0), -.02, "hair")
            c.add("Ear_" + s, disc((k * .135, 1.62), .02, .032), -.005, "head")
        for i in range(5):
            c.add("Button%d" % i, disc((0, 1.36 - .1 * i), .012), -.004, "hair")
    elif case == "stick":          # thin legs with big shoes, thin arms with big gloves (mesh, meaningless order)
        human(c, mirror([(.15, 1.20), (.28, 1.00), (.38, .80), (.45, .68)]), mirror([(.08, .72), (.10, .42), (.10, .11), (.27, .04)]), (.030, .026, .022, .058), (.034, .030, .026, .075), (1.0, 1.0, 1.0))
        c.add("Torso", disc((0, .98), .19, .30), 0, "torso")
        c.add("Head", disc((0, 1.48), .21, .22), -.01, "head")
        opt.update(origin="pivot", mesh=True)
    elif case == "pivot_in":          # the shoulder pivot lies 6 cm inside the torso, the arm picture starts at the torso's edge
        human(c, mirror([(.15, 1.36), (.32, 1.10), (.42, .86), (.48, .73)]), mirror([(.09, .90), (.12, .50), (.12, .11), (.25, .03)]), (.052, .044, .034, .042), (.078, .056, .042, .058), (.8, .9, -.35), bulge=.006)
        for s in "LR":
            c.p["Thigh_" + s] = (tube(c.J["leg." + s]["hip"], c.J["leg." + s]["knee"], .078, .056, .07, .045), .012, COL["thigh"], None)
        c.add("Torso", tpoly(.21, .86, 1.44, .15), 0, "torso")
        c.add("Head", disc((0, 1.57), .12, .14), -.01, "head")
    # ---- the second batch: drawn after the patch was finished, never used to tune it
    elif case == "h_granny":          # wide dress to the shins, bun, glasses, big slippers, short sleeves, a shawl over the shoulders
        human(c, mirror([(.19, 1.24), (.30, 1.02), (.33, .78), (.31, .66)]), mirror([(.10, .80), (.11, .45), (.11, .10), (.20, .03)]), (.055, .046, .032, .038), (.07, .05, .036, .07), (.7, 1.0, 1.0), bulge=.004, rough=.03, seed=21)
        for s, k in (("L", 1), ("R", -1)):
            c.add("Short_" + s, tube((k * .19, 1.24), (k * .235, 1.15), .068, .066, .055, .01, style="square"), -.022, "sleeve", None, "arm." + s)
            c.add("Glass_" + s, disc((k * .045, 1.46), .035), -.03, "disc")
        c.add("Torso", tpoly(.21, .74, 1.30, .19), 0, "torso")
        c.add("Dress", np.array([(-.19, .86), (.19, .86), (.25, .30), (-.25, .30)]), -.004, "skirt")
        c.add("Shawl", np.array([(-.2, 1.27), (0, 1.34), (.2, 1.27), (.1, 1.08), (0, 1.02), (-.1, 1.08)]), -.024, "scarf")
        c.add("Head", disc((0, 1.44), .12, .13), -.01, "head"); c.add("Bun", disc((0, 1.61), .07), .004, "hair"); c.add("Mouth", disc((0, 1.38), .025, .008), -.02, "scarf")
    elif case == "h_kid":          # side view to the right, cap, backpack, thin legs, big trainers, near arm swinging back
        near = lambda k, s: (-.02 if s == "L" else .02) + dict(up=-.004, lo=-.005, hand=-.006, thigh=0, shin=.001, foot=-.001)[k]
        human(c, dict(L=[(0, .86), (-.09, .70), (-.05, .53), (-.02, .44)], R=[(.01, .86), (.12, .72), (.22, .62), (.29, .58)]), dict(L=[(0, .56), (.07, .34), (.03, .10), (.17, .035)], R=[(0, .56), (-.06, .34), (-.17, .14), (-.06, .04)]),
              (.036, .030, .024, .036), (.048, .034, .026, .062), (.9, 1.0, .9), depth=near)
        c.add("Torso", tube((0, .58), (0, .86), .085, .09, .07, .07), 0, "torso"); c.add("Pack", tube((-.12, .62), (-.12, .84), .055, .055, .03, .03), .004, "skirt")
        c.add("Head", disc((.02, 1.08), .15, .16), -.002, "head"); c.add("Cap", np.array([(-.14, 1.12), (-.1, 1.24), (.05, 1.27), (.16, 1.18), (.30, 1.15), (.16, 1.12)]), -.004, "scarf"); c.add("Eye", disc((.11, 1.08), .015, .022), -.005, "hair")
        opt.update(size=.7)
    elif case == "h_doll":          # wooden doll: a ball at every joint, elbows, wrists, knees and ankles
        human(c, mirror([(.21, 1.38), (.34, 1.12), (.42, .84), (.46, .68)]), mirror([(.10, .88), (.11, .49), (.11, .10), (.23, .03)]), (.05, .042, .034, .042), (.07, .052, .04, .058), (.5, .5, .9), bulge=.01)
        for s in "LR":
            for limb, k, r in (("arm.", "elbow", .044), ("arm.", "wrist", .034), ("leg.", "knee", .056), ("leg.", "ankle", .042)):
                c.add(k.title() + "Ball_" + s, disc(c.J[limb + s][k], r), -.036 if limb == "arm." else -.002, "disc", None, limb + s)
        c.add("Torso", tpoly(.2, .84, 1.44, .15), 0, "torso"); c.add("Head", disc((0, 1.60), .11, .14), -.01, "head")
    elif case == "h_cheer":          # both arms thrown up beside the head, big hands, legs apart
        human(c, mirror([(.20, 1.36), (.36, 1.56), (.40, 1.84), (.42, 2.00)]), mirror([(.09, .90), (.24, .55), (.34, .18), (.46, .10)]), (.05, .044, .036, .060), (.078, .056, .042, .06), (.8, .8, .8), bulge=.006)
        c.add("Torso", tpoly(.2, .86, 1.44, .15), 0, "torso"); c.add("Head", disc((0, 1.62), .13, .16), -.01, "head")
        for s, k in (("L", 1), ("R", -1)): c.add("Eye_" + s, disc((k * .05, 1.64), .018), -.02, "hair")
    elif case == "h_sailor":          # forearms much thicker than the upper arms, big fists, short legs, square cuffs
        human(c, mirror([(.23, 1.16), (.38, .97), (.46, .68), (.48, .52)]), mirror([(.10, .62), (.12, .37), (.12, .10), (.25, .03)]), (.045, .058, .050, .064), (.072, .056, .05, .066), (.8, .7, .9), bulge=.02)
        for s, k in (("L", 1), ("R", -1)): c.add("Cuff_" + s, rect((k * .447, .74), (k * .458, .69), .072, 0, 0), -.028, "sleeve", None, "arm." + s)
        c.add("Torso", tpoly(.25, .58, 1.22, .15), 0, "torso"); c.add("Head", disc((0, 1.36), .13, .13), -.01, "head"); c.add("Belt", rect((-.15, .64), (.15, .64), .025, 0, 0), -.003, "hair"); c.add("Pipe", tube((.08, 1.32), (.17, 1.34), .01, .02, 0, 0), -.02, "hair")
    else:
        raise KeyError(case)
    return c, opt


HOLD = ["h_granny", "h_kid", "h_doll", "h_cheer", "h_sailor"]
CASES = ["chibi", "lanky", "robot", "gown", "noalpha", "tiny_far", "huge_floor", "run_left", "tpose", "two_piece", "fingers", "two_close", "ape", "face", "stick", "pivot_in"]


def write(case):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c, o = make(case)
    coll = bpy.data.collections.new("Character")
    bpy.context.scene.collection.children.link(coll)
    names = {}
    for i, (n, (poly, y, col, piv)) in enumerate(c.p.items()):
        name = (o["rename"] % (i + 1)) if o.get("rename") else n
        names[n] = name
        org = dict(centre=None, world=(0, 0), pivot=piv if piv is not None else None)[o["origin"]]
        if o["mesh"]:
            ob, M = cutout(name, poly, y, col, coll, org)
        else:
            ob, M = picture(name, poly, y, col, coll, o.get("ppms", (o["ppm"],))[i % len(o.get("ppms", (1,)))], o["pad"], org, o["mode"])
        ob.matrix_world = o["G"] @ M
        if o.get("apply"):
            bpy.context.view_layer.update()
            loc = ob.matrix_world.translation.copy()
            ob.data.transform(Matrix.Translation(-loc) @ ob.matrix_world)
            ob.matrix_world = Matrix.Translation(loc)
    G = o["G"]
    dm = lambda l: -.02 if "arm" in l else .01
    T = dict(case=case, joints={l: {k: list(G @ Vector((p[0], dm(l), p[1]))) for k, p in j.items()} for l, j in c.J.items()}, own={l: [names[n] for n in v] for l, v in c.own.items()},
             names=names, normal=list((G.to_3x3() @ Vector((0, -1, 0))).normalized()), up=list((G.to_3x3() @ Vector((0, 0, 1))).normalized()), size=o["size"])
    json.dump(T, open(os.path.join(OUT, case + ".json"), "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, case + ".blend"), compress=True)
    print("RES wrote", case, len(c.p), "pieces", flush=True)


if __name__ == "__main__":
    for case in (ARGS or CASES):
        write(case)
