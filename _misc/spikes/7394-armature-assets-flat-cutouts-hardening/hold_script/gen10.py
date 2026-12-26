# SPDX-License-Identifier: GPL-2.0-or-later
"""Hold-out characters of the fix round: ten cutout characters drawn after the add-on code was frozen. Nothing is imported from the earlier generators.
A limb segment is the outline of two circles of different radius joined by their tangents, drawn past its pivots by an amount of its own; hands, feet, hair, hats and
details are polygons. Image planes carry a packed picture with alpha (Principled BSDF, alpha linked); mesh cutouts are one ngon per piece.
-> holdout/blend/<case>.blend + .json (truth) and holdout/sheets/<case>.png.    run_bfa.sh - fix/holdout/gen10.py"""
import sys, os, json, math
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, SHEETS = os.path.join(HERE, "blend"), os.path.join(HERE, "sheets")
os.makedirs(OUT, exist_ok=True)
os.makedirs(SHEETS, exist_ok=True)
V = lambda x, z: np.array((x, z), float)


def unit(a):
    return a / max(np.linalg.norm(a), 1e-9)


def polar(start, length, deg):
    """a point `length` from start; deg 0 = straight down, positive = towards +x"""
    a = math.radians(deg)
    return start + length * np.array((math.sin(a), -math.cos(a)))


def seg(a, b, ra, rb, pa=0.0, pb=0.0, waist=0.0):
    """two circles (radius ra, rb) joined by tangents, the circle centres pushed past the pivots a, b by pa, pb; waist > 0 thickens the middle"""
    d = unit(b - a)
    c0, c1 = a - d * pa, b + d * pb
    L = np.linalg.norm(c1 - c0)
    base = math.atan2(d[1], d[0])
    t = math.acos(max(-1.0, min(1.0, (ra - rb) / L)))
    pts = []
    for k in range(13):          # round the start, from one tangent point to the other the long way
        an = base + t + (2 * math.pi - 2 * t) * k / 12
        pts.append(c0 + ra * np.array((math.cos(an), math.sin(an))))
    n = np.array((math.cos(base - t), math.sin(base - t)))
    side = []
    for k in (1, 2, 3):
        f = k / 4
        side.append(c0 + (c1 - c0) * f + n * (ra + (rb - ra) * f + waist * math.sin(math.pi * f)))
    pts += side
    for k in range(13):
        an = base - t + 2 * t * k / 12
        pts.append(c1 + rb * np.array((math.cos(an), math.sin(an))))
    m = np.array((math.cos(base + t), math.sin(base + t)))
    for k in (3, 2, 1):
        f = k / 4
        pts.append(c0 + (c1 - c0) * f + m * (ra + (rb - ra) * f + waist * math.sin(math.pi * f)))
    return np.array(pts)


def oval(c, rx, ry, n=28, tilt=0.0):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    p = np.stack([rx * np.cos(t), ry * np.sin(t)], 1)
    a = math.radians(tilt)
    return c + p @ np.array(((math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))))


def local(a, b, pts):
    """polygon given in (along, across) of the segment a -> b, in units of its length"""
    d = b - a
    p = np.array((-d[1], d[0]))
    return np.array([a + d * s + p * t for s, t in pts])


def hand(w, tip, side):
    return local(w, tip, [(-0.14, 0.24), (0.3, 0.36), (0.42, 0.62 * side), (0.62, 0.6 * side), (0.55, 0.3), (0.85, 0.28), (1.0, 0.1), (0.98, -0.18), (0.7, -0.34), (0.2, -0.32), (-0.14, -0.24)])


def boot(ank, toe, h):
    s = 1.0 if toe[0] >= ank[0] else -1.0
    g = toe[1] - 0.45 * h
    return np.array([(ank[0] - s * 0.6 * h, ank[1] + 0.35 * h), (ank[0] + s * 0.55 * h, ank[1] + 0.4 * h), (ank[0] + s * 0.8 * h, ank[1] - 0.15 * h), (toe[0], toe[1] + 0.45 * h),
                     (toe[0] + s * 0.25 * h, toe[1]), (toe[0], g), (ank[0] - s * 0.55 * h, g), (ank[0] - s * 0.8 * h, g + 0.5 * h)])


def shape_poly(pts):
    return np.array(pts, float)


class Char:
    def __init__(self, name):
        self.name, self.P, self.J, self.own, self.head, self.torso = name, [], {}, {}, [], None

    def add(self, n, poly, depth, col, limb=None, head=False, torso=False):
        """depth: smaller is nearer the viewer"""
        self.P.append((n, poly, depth, col))
        if limb:
            self.own.setdefault(limb, []).append(n)
        if head:
            self.head.append(n)
        if torso:
            self.torso = n
        return n


C = dict(skin=(0.83, 0.62, 0.47), shirt=(0.20, 0.42, 0.70), pants=(0.25, 0.45, 0.28), boot=(0.30, 0.18, 0.40), coat=(0.62, 0.22, 0.18), trim=(0.85, 0.75, 0.35),
         dark=(0.12, 0.10, 0.10), hair=(0.45, 0.25, 0.08), wood=(0.70, 0.50, 0.25), ball=(0.50, 0.32, 0.14), white=(0.90, 0.90, 0.88), hat=(0.16, 0.14, 0.30), horse=(0.55, 0.36, 0.20))


def arm(c, key, sh, up, lo, hl, a1, a2, r, depth, cols=(None, None, None), pre="", over=(0.3, 0.3), a3=None, side=1):
    el = polar(sh, up, a1)
    wr = polar(el, lo, a2)
    tip = polar(wr, hl, a2 if a3 is None else a3)
    c.J[key] = dict(shoulder=sh, elbow=el, wrist=wr, hand_tip=tip)
    c.add(pre + "uparm", seg(sh, el, r[0], r[1], over[0] * r[0], over[1] * r[1], r[0] * 0.08), depth, cols[0] or C["shirt"], key)
    c.add(pre + "forearm", seg(el, wr, r[1] * 0.97, r[2], over[1] * r[1], over[0] * r[2] * 0.5), depth - 0.004, cols[1] or C["shirt"], key)
    c.add(pre + "hand", hand(wr, tip, side), depth - 0.008, cols[2] or C["skin"], key)


def leg(c, key, hip, th, sh, a1, a2, toe_dx, toe_dz, r, depth, cols=(None, None, None), pre="", over=(0.3, 0.3)):
    kn = polar(hip, th, a1)
    an = polar(kn, sh, a2)
    toe = an + V(toe_dx, toe_dz)
    c.J[key] = dict(hip=hip, knee=kn, ankle=an, toe_tip=toe)
    c.add(pre + "thigh", seg(hip, kn, r[0], r[1], over[0] * r[0], over[1] * r[1], r[0] * 0.06), depth, cols[0] or C["pants"], key)
    c.add(pre + "shin", seg(kn, an, r[1] * 0.96, r[2], over[1] * r[1], over[0] * r[2] * 0.4), depth - 0.003, cols[1] or C["pants"], key)
    c.add(pre + "foot", boot(an, toe, r[2] * 2.0), depth - 0.006, cols[2] or C["boot"], key)


def torso(c, z0, z1, w0, w1, depth=0.0, col=None, x=0.0):
    c.add("torso", shape_poly([(x - w0, z0 + 0.04), (x - w0 * 0.7, z0), (x + w0 * 0.7, z0), (x + w0, z0 + 0.04), (x + (w0 + w1) * 0.47, (z0 + z1) / 2), (x + w1, z1 - 0.07),
                               (x + w1 * 0.65, z1), (x - w1 * 0.65, z1), (x - w1, z1 - 0.07), (x - (w0 + w1) * 0.47, (z0 + z1) / 2)]), depth, col or C["coat"], torso=True)


def both(fn):
    for sd, s in (("L", 1.0), ("R", -1.0)):
        fn(sd, s)


def make(name):
    c = Char(name)
    o = dict(mode="image", soft=0, ppm=300.0, offset=False, G=Matrix.Identity(4), parent=False)
    if name == "h01_dwarf":          # short and thick, image planes with soft edges, origins anywhere
        o.update(soft=6, offset=True)
        torso(c, 0.42, 0.98, 0.22, 0.24, col=C["trim"])
        c.add("head", oval(V(0, 1.15), 0.19, 0.18), -0.02, C["skin"], head=True)
        c.add("beard", shape_poly([(-0.16, 1.10), (0.16, 1.10), (0.12, 0.94), (0.03, 0.84), (-0.05, 0.86), (-0.13, 0.95)]), -0.03, C["hair"], head=True)
        both(lambda sd, s: arm(c, "arm." + sd, V(s * 0.22, 0.88), 0.21, 0.19, 0.13, s * 48, s * 30, (0.088, 0.074, 0.060), -0.04, pre=sd + "_", side=s))
        both(lambda sd, s: leg(c, "leg." + sd, V(s * 0.12, 0.48), 0.19, 0.18, s * 8, s * -3, s * 0.13, -0.04, (0.105, 0.082, 0.064), 0.02, pre=sd + "_"))
    elif name == "h02_marionette":          # a wooden figure with a round piece over every joint
        o.update(ppm=330.0)
        torso(c, 0.88, 1.40, 0.11, 0.17, col=C["wood"])
        c.add("neck", seg(V(0, 1.38), V(0, 1.47), 0.04, 0.04), 0.005, C["wood"], head=True)
        c.add("head", oval(V(0, 1.58), 0.11, 0.135), -0.01, C["wood"], head=True)
        def a(sd, s):
            arm(c, "arm." + sd, V(s * 0.21, 1.33), 0.29, 0.26, 0.15, s * 34, s * 52, (0.042, 0.036, 0.030), -0.03, (C["wood"],) * 3, pre=sd + "_", over=(0.0, 0.0), side=s)
            J = c.J["arm." + sd]
            for k, nm, r in (("shoulder", "shball", 0.058), ("elbow", "elball", 0.050), ("wrist", "wrball", 0.040)):
                c.add(sd + "_" + nm, oval(J[k], r, r), -0.05, C["ball"], "arm." + sd)
        def l(sd, s):
            leg(c, "leg." + sd, V(s * 0.10, 0.90), 0.40, 0.38, s * 9, s * 4, s * 0.15, -0.04, (0.058, 0.046, 0.036), 0.02, (C["wood"],) * 3, pre=sd + "_", over=(0.0, 0.0))
            J = c.J["leg." + sd]
            for k, nm, r in (("hip", "hipball", 0.070), ("knee", "kneeball", 0.058), ("ankle", "ankball", 0.046)):
                c.add(sd + "_" + nm, oval(J[k], r, r), -0.001, C["ball"], "leg." + sd)
        both(a)
        both(l)
    elif name == "h03_winter":          # layers of clothes: sleeves, cuffs, mittens, trouser legs, boot tops, scarf, hat
        torso(c, 0.80, 1.45, 0.20, 0.22)
        c.add("belt", shape_poly([(-0.21, 0.90), (0.21, 0.90), (0.21, 0.96), (-0.21, 0.96)]), -0.012, C["dark"])
        c.add("scarf", seg(V(-0.11, 1.45), V(0.11, 1.44), 0.045, 0.05), -0.03, C["trim"])
        c.add("head", oval(V(0, 1.62), 0.14, 0.15), -0.02, C["skin"], head=True)
        c.add("hat", shape_poly([(-0.19, 1.70), (0.19, 1.71), (0.12, 1.76), (0.07, 1.93), (-0.08, 1.92), (-0.12, 1.76)]), -0.035, C["hat"], head=True)
        def a(sd, s):
            arm(c, "arm." + sd, V(s * 0.23, 1.36), 0.28, 0.25, 0.14, s * 30, s * 16, (0.062, 0.052, 0.040), -0.04, (C["coat"], C["coat"], C["dark"]), sd + "_", side=s)
            J = c.J["arm." + sd]
            sh, el, wr = J["shoulder"], J["elbow"], J["wrist"]
            c.add(sd + "_sleeve", seg(sh, sh + (el - sh) * 0.62, 0.080, 0.070, 0.01, 0.0), -0.047, C["coat"], "arm." + sd)
            c.add(sd + "_cuff", seg(wr - unit(wr - el) * 0.07, wr - unit(wr - el) * 0.015, 0.052, 0.052), -0.050, C["white"], "arm." + sd)
        def l(sd, s):
            leg(c, "leg." + sd, V(s * 0.12, 0.84), 0.37, 0.36, s * 6, s * 1, s * 0.16, -0.035, (0.090, 0.066, 0.048), 0.02, pre=sd + "_")
            J = c.J["leg." + sd]
            hp, kn, an = J["hip"], J["knee"], J["ankle"]
            c.add(sd + "_trouser", seg(hp, hp + (kn - hp) * 0.7, 0.100, 0.088), 0.015, C["pants"], "leg." + sd)
            c.add(sd + "_boottop", seg(an + (kn - an) * 0.4, an + (kn - an) * 0.04, 0.068, 0.062), 0.008, C["boot"], "leg." + sd)
        both(a)
        both(l)
    elif name == "h04_witch":          # long hair beside the face, a tall hat, a skirt, thin limbs
        o.update(soft=3)
        torso(c, 0.95, 1.46, 0.10, 0.15, col=C["hat"])
        c.add("skirt", shape_poly([(-0.11, 1.06), (0.11, 1.06), (0.27, 0.66), (0.09, 0.60), (-0.10, 0.63), (-0.28, 0.67)]), -0.006, C["hat"])
        c.add("hairback", shape_poly([(-0.19, 1.74), (0.19, 1.74), (0.23, 1.45), (0.17, 1.26), (0.09, 1.34), (-0.09, 1.34), (-0.18, 1.24), (-0.24, 1.46)]), 0.03, C["hair"], head=True)
        c.add("head", oval(V(0, 1.63), 0.12, 0.14), -0.02, C["skin"], head=True)
        c.add("fringe", shape_poly([(-0.13, 1.70), (-0.06, 1.79), (0.08, 1.79), (0.13, 1.69), (0.06, 1.72), (0.02, 1.68), (-0.05, 1.73)]), -0.035, C["hair"], head=True)
        c.add("nose", shape_poly([(0.0, 1.65), (0.035, 1.58), (0.0, 1.59)]), -0.04, C["coat"], head=True)
        for sd, s in (("L", 1), ("R", -1)):
            c.add(sd + "_eye", oval(V(s * 0.048, 1.66), 0.018, 0.012), -0.04, C["dark"], head=True)
        c.add("hat", shape_poly([(-0.25, 1.74), (0.24, 1.75), (0.10, 1.82), (0.13, 2.02), (0.21, 2.08), (0.02, 2.05), (-0.11, 1.82)]), -0.045, C["dark"], head=True)
        both(lambda sd, s: arm(c, "arm." + sd, V(s * 0.17, 1.38), 0.30, 0.28, 0.14, s * 62, s * 40, (0.038, 0.031, 0.024), -0.04, pre=sd + "_", side=s))
        both(lambda sd, s: leg(c, "leg." + sd, V(s * 0.085, 0.92), 0.42, 0.40, s * 5, s * 2, s * 0.17, -0.03, (0.056, 0.042, 0.029), 0.02, (C["skin"], C["skin"], C["boot"]), sd + "_"))
    elif name == "h05_tailcat":          # one mesh, every piece an ngon: a figure with ears and a tail of four parts
        o.update(mode="onemesh")
        torso(c, 0.62, 1.12, 0.14, 0.17, col=C["white"])
        c.add("head", oval(V(0, 1.34), 0.20, 0.18, n=9), -0.02, C["trim"], head=True)
        for sd, s in (("L", 1), ("R", -1)):
            c.add(sd + "_ear", shape_poly([(s * 0.06, 1.47), (s * 0.19, 1.62), (s * 0.18, 1.42)]), -0.01, C["trim"], head=True)
            c.add(sd + "_eye", oval(V(s * 0.07, 1.36), 0.035, 0.045, n=7), -0.03, C["dark"], head=True)
        p = [V(0.05, 0.70), V(0.34, 0.62), V(0.52, 0.78), V(0.55, 1.02), V(0.44, 1.16)]
        for k in range(4):
            c.add("tail%d" % (k + 1), seg(p[k], p[k + 1], 0.045 - 0.005 * k, 0.040 - 0.005 * k, 0.015, 0.015), 0.04 + 0.002 * k, C["hair"])
        both(lambda sd, s: arm(c, "arm." + sd, V(s * 0.17, 1.04), 0.22, 0.20, 0.12, s * 40, s * 22, (0.060, 0.050, 0.040), -0.04, (C["trim"],) * 3, sd + "_", side=s))
        both(lambda sd, s: leg(c, "leg." + sd, V(s * 0.10, 0.66), 0.28, 0.27, s * 10, s * -2, s * 0.14, -0.035, (0.080, 0.060, 0.046), 0.02, (C["trim"],) * 3, sd + "_"))
    elif name == "h06_runner":          # seen from the side, running to the left: near limbs before the body, far limbs behind it
        o.update(ppm=320.0)
        torso(c, 0.90, 1.44, 0.10, 0.12, col=C["shirt"], x=0.0)
        c.add("head", oval(V(-0.05, 1.62), 0.125, 0.14), -0.01, C["skin"], head=True)
        c.add("ponytail", shape_poly([(0.04, 1.70), (0.22, 1.68), (0.30, 1.56), (0.26, 1.46), (0.18, 1.57), (0.05, 1.60)]), 0.004, C["hair"], head=True)
        arm(c, "arm.near", V(0.01, 1.36), 0.28, 0.25, 0.13, 38, -18, (0.052, 0.042, 0.032), -0.05, (C["shirt"], C["skin"], C["skin"]), "near_", a3=-24, side=-1)
        arm(c, "arm.far", V(-0.01, 1.36), 0.28, 0.25, 0.13, -50, -108, (0.050, 0.040, 0.030), 0.06, ((0.14, 0.30, 0.50), (0.66, 0.48, 0.36), (0.66, 0.48, 0.36)), "far_", side=-1)
        leg(c, "leg.near", V(0.0, 0.94), 0.42, 0.40, -36, 4, -0.16, -0.03, (0.082, 0.056, 0.040), -0.03, pre="near_")
        leg(c, "leg.far", V(0.01, 0.94), 0.42, 0.40, 30, 62, -0.12, -0.10, (0.078, 0.052, 0.038), 0.05, ((0.18, 0.33, 0.20), (0.18, 0.33, 0.20), (0.22, 0.13, 0.30)), "far_")
    elif name == "h07_horse":          # four legs, seen from the side, head to the left, a neck and a tail
        o.update(ppm=280.0)
        c.add("torso", seg(V(0.50, 1.02), V(-0.40, 1.00), 0.23, 0.21, 0.0, 0.0, 0.01), 0.0, C["horse"], torso=True)
        c.add("neck", seg(V(-0.45, 1.08), V(-0.78, 1.42), 0.13, 0.08, 0.02, 0.0), -0.006, C["horse"], head=True)
        c.add("head", seg(V(-0.76, 1.45), V(-1.02, 1.24), 0.105, 0.06, 0.03, 0.0), -0.012, C["horse"], head=True)
        c.add("ear", shape_poly([(-0.76, 1.52), (-0.71, 1.70), (-0.68, 1.51)]), -0.008, C["dark"], head=True)
        c.add("mane", shape_poly([(-0.42, 1.22), (-0.70, 1.55), (-0.60, 1.56), (-0.33, 1.26)]), -0.014, C["hair"], head=True)
        c.add("tail", shape_poly([(0.62, 1.14), (0.80, 1.10), (0.92, 0.80), (0.86, 0.52), (0.76, 0.78), (0.66, 1.00)]), 0.01, C["hair"])
        for key, x, near, front in (("leg.FN", -0.38, True, True), ("leg.FF", -0.22, False, True), ("leg.HN", 0.40, True, False), ("leg.HF", 0.56, False, False)):
            d = -0.04 if near else 0.05
            col = (C["horse"],) * 2 if near else ((0.40, 0.26, 0.14),) * 2
            if front:
                leg(c, key, V(x, 0.90), 0.40, 0.38, -3 if near else 6, 2 if near else -4, -0.11, -0.05, (0.085, 0.048, 0.036), d, col + (C["dark"],), key[-2:] + "_")
            else:
                leg(c, key, V(x, 0.94), 0.42, 0.42, 20 if near else 12, -16 if near else -10, -0.11, -0.05, (0.100, 0.050, 0.036), d, col + (C["dark"],), key[-2:] + "_")
    elif name == "h08_sixpiece":          # six pieces: every limb one bent drawing
        o.update(ppm=360.0)
        torso(c, 0.75, 1.32, 0.15, 0.19, col=C["shirt"])
        c.add("head", oval(V(0, 1.52), 0.17, 0.19), -0.01, C["skin"], head=True)
        for sd, s in (("L", 1), ("R", -1)):
            sh = V(s * 0.21, 1.24)
            el = polar(sh, 0.27, s * 58)
            wr = polar(el, 0.25, s * 8)
            tip = polar(wr, 0.12, s * 8)
            c.J["arm." + sd] = dict(shoulder=sh, elbow=el, wrist=wr, hand_tip=tip)
            u, w = unit(el - sh), unit(wr - el)
            pu, pw = np.array((-u[1], u[0])), np.array((-w[1], w[0]))
            mid = unit(pu + pw)
            c.add(sd + "_arm", np.array([sh - u * 0.03 + pu * 0.052, el + mid * 0.050, wr + pw * 0.030, wr + pw * 0.052 + w * 0.05, tip + pw * 0.02, tip - pw * 0.02,
                                         wr - pw * 0.052 + w * 0.05, wr - pw * 0.030, el - mid * 0.050, sh - u * 0.03 - pu * 0.052]), -0.03, C["coat"], "arm." + sd)
            hip = V(s * 0.10, 0.80)
            kn = polar(hip, 0.36, s * 20)
            an = polar(kn, 0.34, s * -8)
            toe = an + V(s * 0.17, -0.02)
            c.J["leg." + sd] = dict(hip=hip, knee=kn, ankle=an, toe_tip=toe)
            u, w = unit(kn - hip), unit(an - kn)
            pu, pw = np.array((-u[1], u[0])), np.array((-w[1], w[0]))
            mid = unit(pu + pw)
            front, back = 1.0 if pw[0] * s > 0 else -1.0, -1.0 if pw[0] * s > 0 else 1.0
            c.add(sd + "_leg", np.array([hip - u * 0.04 + pu * 0.080, kn + mid * 0.058, an + pw * 0.038, toe + V(0, 0.035), toe + V(s * 0.02, -0.02), an + V(-s * 0.05, -0.06),
                                         an - pw * 0.038, kn - mid * 0.058, hip - u * 0.04 - pu * 0.080]) if front > 0 else
                  np.array([hip - u * 0.04 - pu * 0.080, kn - mid * 0.058, an - pw * 0.038, toe + V(0, 0.035), toe + V(s * 0.02, -0.02), an + V(-s * 0.05, -0.06),
                            an + pw * 0.038, kn + mid * 0.058, hip - u * 0.04 + pu * 0.080]), 0.02, C["pants"], "leg." + sd)
    elif name == "h09_tilted":          # turned 25 degrees about the up axis, leaning 12 degrees, scaled, parented to an empty
        o.update(offset=True, parent=True, G=Matrix.Translation((1.5, 0.7, 0.3)) @ Matrix.Rotation(math.radians(25), 4, 'Z') @ Matrix.Rotation(math.radians(12), 4, 'Y') @ Matrix.Scale(1.6, 4))
        torso(c, 0.86, 1.42, 0.13, 0.18, col=C["pants"])
        c.add("head", oval(V(0.01, 1.60), 0.13, 0.155), -0.012, C["skin"], head=True)
        c.add("cap", shape_poly([(-0.13, 1.68), (0.20, 1.70), (0.20, 1.73), (0.11, 1.74), (0.05, 1.80), (-0.08, 1.79)]), -0.02, C["coat"], head=True)
        arm(c, "arm.L", V(0.19, 1.34), 0.29, 0.27, 0.14, 75, 115, (0.055, 0.045, 0.034), -0.035, pre="L_", side=1)
        arm(c, "arm.R", V(-0.19, 1.34), 0.29, 0.27, 0.14, -18, 10, (0.055, 0.045, 0.034), -0.035, pre="R_", side=-1)
        leg(c, "leg.L", V(0.10, 0.90), 0.41, 0.39, 22, 2, 0.16, -0.04, (0.085, 0.060, 0.042), 0.02, pre="L_")
        leg(c, "leg.R", V(-0.10, 0.90), 0.41, 0.39, -7, -12, -0.16, -0.04, (0.085, 0.060, 0.042), 0.02, pre="R_")
    elif name == "h10_busy":          # sixty pieces, 300 m from the origin: a face, buttons, separate fingers, clothes
        o.update(ppm=420.0, G=Matrix.Translation((310.0, -140.0, 27.0)))
        torso(c, 0.82, 1.42, 0.17, 0.21, col=C["coat"])
        c.add("head", oval(V(0, 1.63), 0.16, 0.17), -0.02, C["skin"], head=True)
        for sd, s in (("L", 1), ("R", -1)):
            for n, x, z, rx, rz, col, d in (("white", 0.058, 1.66, 0.032, 0.022, C["white"], -0.03), ("iris", 0.055, 1.66, 0.014, 0.014, C["shirt"], -0.032),
                                             ("brow", 0.060, 1.70, 0.038, 0.009, C["dark"], -0.034), ("ear", 0.165, 1.63, 0.028, 0.045, C["skin"], -0.01),
                                             ("cheek", 0.085, 1.59, 0.025, 0.018, C["coat"], -0.028), ("lock", 0.150, 1.71, 0.035, 0.06, C["hair"], -0.025)):
                c.add(sd + "_" + n, oval(V(s * x, z), rx, rz), d, col, head=True)
        c.add("nose", oval(V(0, 1.61), 0.020, 0.030), -0.04, (0.7, 0.45, 0.35), head=True)
        c.add("mouth", oval(V(0, 1.555), 0.045, 0.012), -0.04, C["dark"], head=True)
        c.add("hair", shape_poly([(-0.17, 1.70), (-0.10, 1.82), (0.06, 1.84), (0.17, 1.71), (0.08, 1.74), (-0.03, 1.73), (-0.09, 1.76)]), -0.036, C["hair"], head=True)
        for k in range(6):
            c.add("button%d" % k, oval(V(0.0, 1.32 - 0.08 * k), 0.018, 0.018), -0.012, C["trim"])
        c.add("pocket_L", shape_poly([(0.05, 0.98), (0.13, 0.98), (0.13, 1.06), (0.05, 1.06)]), -0.011, C["trim"])
        c.add("collar", shape_poly([(-0.10, 1.42), (0.0, 1.36), (0.10, 1.42), (0.05, 1.45), (-0.05, 1.45)]), -0.014, C["white"])
        def a(sd, s):
            sh = V(s * 0.23, 1.34)
            el = polar(sh, 0.28, s * 42)
            wr = polar(el, 0.26, s * 34)
            tip = polar(wr, 0.15, s * 34)
            c.J["arm." + sd] = dict(shoulder=sh, elbow=el, wrist=wr, hand_tip=tip)
            c.add(sd + "_uparm", seg(sh, el, 0.058, 0.047, 0.015, 0.012), -0.04, C["coat"], "arm." + sd)
            c.add(sd + "_forearm", seg(el, wr, 0.046, 0.036, 0.012, 0.0), -0.044, C["coat"], "arm." + sd)
            c.add(sd + "_palm", local(wr, tip, [(-0.1, 0.22), (0.5, 0.34), (0.55, -0.34), (-0.1, -0.22)]), -0.048, C["skin"], "arm." + sd)
            d = unit(tip - wr)
            p = np.array((-d[1], d[0]))
            for k, t in enumerate((0.030, 0.010, -0.010, -0.030)):
                q = wr + d * 0.075 + p * t
                c.add(sd + "_finger%d" % k, seg(q, wr + d * (0.15 - 0.006 * abs(k - 1)) + p * t * 1.25, 0.010, 0.008), -0.046 - 0.0003 * k, C["skin"], "arm." + sd)
            c.add(sd + "_thumb", seg(wr + d * 0.03 + p * s * 0.035, wr + d * 0.075 + p * s * 0.062, 0.012, 0.009), -0.050, C["skin"], "arm." + sd)
            c.add(sd + "_cuff", seg(wr - unit(wr - el) * 0.06, wr - unit(wr - el) * 0.01, 0.045, 0.045), -0.052, C["white"], "arm." + sd)
        both(a)
        both(lambda sd, s: leg(c, "leg." + sd, V(s * 0.11, 0.87), 0.40, 0.38, s * 11, s * 3, s * 0.16, -0.035, (0.085, 0.062, 0.044), 0.02, pre=sd + "_"))
    return c, o


CASES = ["h01_dwarf", "h02_marionette", "h03_winter", "h04_witch", "h05_tailcat", "h06_runner", "h07_horse", "h08_sixpiece", "h09_tilted", "h10_busy"]


def raster(poly, lo, w, h, ppm, k=2):
    m = np.zeros((h * k, w * k), np.float32)
    P = (poly - lo) * ppm * k
    Q = np.roll(P, -1, axis=0)
    for r in range(h * k):
        y = r + 0.5
        cr = (P[:, 1] <= y) != (Q[:, 1] <= y)
        if not cr.any():
            continue
        xs = np.sort(P[cr, 0] + (y - P[cr, 1]) / (Q[cr, 1] - P[cr, 1]) * (Q[cr, 0] - P[cr, 0]))
        for a, b in zip(xs[::2], xs[1::2]):
            m[r, max(0, int(round(a))):max(0, int(round(b)))] = 1
    return m.reshape(h, k, w, k).mean(axis=(1, 3))


def blur(a, n):
    for _ in range(n):
        q = np.pad(a, 1, mode="edge")
        a = (q[1:-1, 1:-1] * 2 + q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 6
    return a


def lin(col):
    return tuple(x ** 2.2 for x in col)


def picture(n, poly, depth, col, o, coll, rng):
    ppm = o["ppm"]
    pad = 0.015 + o["soft"] / ppm
    lo, hi = poly.min(0) - pad, poly.max(0) + pad
    w, h = max(8, int(math.ceil((hi[0] - lo[0]) * ppm))), max(8, int(math.ceil((hi[1] - lo[1]) * ppm)))
    hi = lo + V(w, h) / ppm
    a = raster(poly, lo, w, h, ppm)
    shade = np.clip((blur(a, 5) - 0.35) * 2.0, 0.2, 1.0)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.array(col, np.float32)[None, None, :] * shade[..., None]
    px[..., 3] = blur(a, o["soft"]) if o["soft"] else a
    img = bpy.data.images.new(n, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    org = (lo + hi) / 2
    if o["offset"]:
        org = org + rng.uniform(-0.25, 0.25, 2)
    me = bpy.data.meshes.new(n)
    quad = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    me.from_pydata([(x - org[0], 0.0, z - org[1]) for x, z in quad], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, t in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = t
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    bsdf = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    me.materials.append(m)
    ob = bpy.data.objects.new(n, me)
    coll.objects.link(ob)
    ob.location = (org[0], depth, org[1])
    return ob


def mesh_piece(n, parts, o, coll):
    """parts: [(name, poly, depth, col)] -> one object, one ngon face per part"""
    verts, faces, mats = [], [], []
    for _n, poly, depth, col in parts:
        area = 0.5 * float(np.sum(poly[:, 0] * np.roll(poly[:, 1], -1) - np.roll(poly[:, 0], -1) * poly[:, 1]))
        p = poly if area > 0 else poly[::-1]          # counter clockwise in (x, z): the face looks towards -y
        base = len(verts)
        verts += [(x, depth, z) for x, z in p]
        faces.append(tuple(range(base, base + len(p))))
        m = bpy.data.materials.new(_n)
        m.diffuse_color = (*lin(col), 1.0)
        mats.append(m)
    me = bpy.data.meshes.new(n)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", list(range(len(parts))))
    ob = bpy.data.objects.new(n, me)
    coll.objects.link(ob)
    return ob


def sheet(c):
    allp = np.concatenate([p for _n, p, _d, _c in c.P])
    lo, hi = allp.min(0) - 0.08, allp.max(0) + 0.08
    ppm = 620 / max(hi - lo)
    w, h = [int(math.ceil(x)) for x in (hi - lo) * ppm]
    im = np.full((h, w, 3), 0.35, np.float32)
    for n, poly, depth, col in sorted(c.P, key=lambda p: -p[2]):
        a = raster(poly, lo, w, h, ppm)
        edge = (a > 0.5) & (blur(a, 2) < 0.93)
        im = im * (1 - a[..., None]) + np.array(col, np.float32) * a[..., None]
        im[edge] = 0.05
    for j in c.J.values():
        for p in j.values():
            x, y = [int(v) for v in (p - lo) * ppm]
            im[max(0, y - 2):y + 3, max(0, x - 2):x + 3] = 1.0
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = im
    img = bpy.data.images.new("sheet", w, h)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(SHEETS, c.name + ".png")
    img.file_format = 'PNG'
    img.save()


def write(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c, o = make(name)
    rng = np.random.default_rng(int(name[1:3]) * 977)
    coll = bpy.data.collections.new("Character")
    bpy.context.scene.collection.children.link(coll)
    G = o["G"]
    ids = {}
    if o["mode"] == "onemesh":
        ob = mesh_piece("Cat", c.P, o, coll)
        ob.matrix_world = G
        ids = {n: "Cat#%d" % k for k, (n, _p, _d, _c) in enumerate(c.P)}
    else:
        root = None
        if o["parent"]:
            root = bpy.data.objects.new("Holder", None)
            coll.objects.link(root)
            root.matrix_world = G
        for n, poly, depth, col in c.P:
            ob = picture(n, poly, depth, col, o, coll, rng)
            local_m = Matrix.Translation(ob.location)
            if root is not None:
                ob.parent = root          # the parent inverse stays identity: the piece's own place is in the holder's space
            else:
                ob.matrix_world = G @ local_m
            ids[n] = n
    bpy.context.view_layer.update()
    W = lambda p, d=0.0: list(G @ Vector((p[0], d, p[1])))
    normal = (G.to_3x3() @ Vector((0, -1, 0))).normalized()
    size = G.to_scale()[0]
    torso_poly = next(p for n, p, _d, _c in c.P if n == c.torso)
    T = dict(case=name, normal=list(normal), size=size, joints={k: {j: W(p) for j, p in v.items()} for k, v in c.J.items()},
             own={k: [ids[n] for n in v] for k, v in c.own.items()}, head=[ids[n] for n in c.head], torso=ids[c.torso], pieces=len(c.P),
             torso_poly=[W(p) for p in torso_poly],
             polys={ids[n]: [p.tolist(), d] for n, p, d, _c in c.P}, G=[list(r) for r in G])
    json.dump(T, open(os.path.join(OUT, name + ".json"), "w"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + ".blend"), compress=True)
    sheet(c)
    print("RES", name, "pieces", len(c.P), o["mode"])


for case in CASES:
    write(case)
