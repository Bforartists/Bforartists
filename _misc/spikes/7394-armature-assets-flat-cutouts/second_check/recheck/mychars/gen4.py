# SPDX-License-Identifier: GPL-2.0-or-later
"""Four characters of this check, drawn after reading the hold-out ones and unlike them. The file writer of the hold-out generator is used, the drawings are new.
k01 knight: angular plates, one arm raised beside the helmet, the other holding a shield.  k02 dog: four legs, facing right, head low.  k03 child: big head, tiny body, arms straight out,
a dress over the thighs, one mesh object per piece.  k04 monster: upright, torso 1.7 times as wide as high.      run.sh - mychars/gen4.py"""
import sys, os
sys.dont_write_bytecode = True
ME = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(ME, "..", "..", "..", "fix", "holdout", "gen10.py"))
OUTDIR = os.path.join(ME, "blend")
src = open(SRC, encoding="utf-8").read().split("\nfor case in CASES:")[0]
src = src.replace('os.path.join(HERE, "blend"), os.path.join(HERE, "sheets")', '%r, %r' % (OUTDIR, OUTDIR))
exec(src)


def plate(a, b, ra, rb, end=0.03):
    d = unit(b - a); p = np.array((-d[1], d[0]))
    return np.array([a - d * end + p * ra, b + d * end + p * rb, b + d * end - p * rb, a - d * end - p * ra])


def limb3(c, key, names, joints, r, depth, cols, jn, ends):
    c.J[key] = dict(zip(jn, joints))
    for k, n in enumerate(names):
        c.add(n, plate(joints[k], joints[k + 1], r[k], r[k + 1] if k < 2 else r[2] * 1.1, ends[k]), depth - 0.004 * k, cols[k], key)


AN, LN = ("shoulder", "elbow", "wrist", "hand_tip"), ("hip", "knee", "ankle", "toe_tip")
STEEL, GOLD, RED, FUR, FUR2, SK = (0.6, 0.63, 0.68), (0.8, 0.65, 0.2), (0.7, 0.15, 0.15), (0.7, 0.45, 0.2), (0.45, 0.28, 0.12), (0.85, 0.65, 0.5)


def make(name):
    c = Char(name)
    o = dict(mode="image", soft=0, ppm=300.0, offset=False, G=Matrix.Identity(4), parent=False)
    if name == "k01_knight":
        c.add("torso", np.array([(-0.17, 0.90), (0.17, 0.90), (0.23, 1.42), (0.10, 1.48), (-0.10, 1.48), (-0.23, 1.42)]), 0.0, STEEL, torso=True)
        c.add("gorget", np.array([(-0.08, 1.45), (0.08, 1.45), (0.07, 1.54), (-0.07, 1.54)]), -0.004, GOLD, head=True)
        c.add("helmet", np.array([(-0.12, 1.52), (0.12, 1.52), (0.14, 1.70), (0.0, 1.82), (-0.14, 1.70)]), -0.01, STEEL, head=True)
        c.add("visor", np.array([(-0.10, 1.62), (0.10, 1.62), (0.10, 1.67), (-0.10, 1.67)]), -0.02, (0.1, 0.1, 0.1), head=True)
        c.add("plume", np.array([(0.0, 1.80), (0.10, 1.98), (-0.20, 2.0), (-0.24, 1.84), (-0.08, 1.88)]), 0.004, RED, head=True)
        sh = V(-0.24, 1.38); el = V(-0.50, 1.44); wr = V(-0.40, 1.70); tip = V(-0.36, 1.84)          # raised beside the helmet
        limb3(c, "arm.R", ("R_upper", "R_lower", "R_gaunt"), (sh, el, wr, tip), (0.06, 0.05, 0.042), -0.03, (STEEL, STEEL, GOLD), AN, (0.02, 0.03, 0.0))
        sh = V(0.24, 1.38); el = V(0.34, 1.12); wr = V(0.44, 0.88); tip = V(0.48, 0.76)
        limb3(c, "arm.L", ("L_upper", "L_lower", "L_gaunt"), (sh, el, wr, tip), (0.06, 0.05, 0.042), -0.03, (STEEL, STEEL, GOLD), AN, (0.02, 0.03, 0.0))
        c.add("shield", np.array([(0.42, 0.98), (0.72, 0.98), (0.70, 0.70), (0.57, 0.52), (0.44, 0.70)]), -0.06, RED)
        for sd, s in (("L", 1), ("R", -1)):
            hip, kn, an = V(s * 0.10, 0.90), V(s * 0.15, 0.50), V(s * 0.16, 0.12)
            limb3(c, "leg." + sd, (sd + "_cuisse", sd + "_greave", sd + "_sabaton"), (hip, kn, an, V(s * 0.31, 0.06)), (0.085, 0.065, 0.045), 0.02, (STEEL, STEEL, GOLD), LN, (0.03, 0.03, 0.03))
    elif name == "k02_dog":
        o.update(soft=2)
        c.add("torso", np.array([(-0.42, 0.62), (-0.36, 0.44), (0.1, 0.40), (0.40, 0.38), (0.50, 0.55), (0.44, 0.72), (0.0, 0.70), (-0.34, 0.72)]), 0.0, FUR, torso=True)
        c.add("neck", plate(V(0.42, 0.62), V(0.60, 0.74), 0.09, 0.07), -0.004, FUR, head=True)
        c.add("head", oval(V(0.68, 0.78), 0.12, 0.10), -0.01, FUR, head=True)
        c.add("snout", np.array([(0.74, 0.82), (0.93, 0.77), (0.93, 0.71), (0.74, 0.70)]), -0.014, FUR2, head=True)
        c.add("earflap", np.array([(0.60, 0.86), (0.68, 0.86), (0.64, 0.66), (0.57, 0.68)]), -0.02, FUR2, head=True)
        c.add("tail", plate(V(-0.40, 0.66), V(-0.66, 0.90), 0.035, 0.018), 0.01, FUR2)
        for key, hip, kn, an, toe, d in (("leg.FN", (0.34, 0.50), (0.30, 0.28), (0.33, 0.08), (0.42, 0.04), -0.04), ("leg.FF", (0.42, 0.50), (0.46, 0.29), (0.52, 0.10), (0.61, 0.07), 0.05),
                                         ("leg.HN", (-0.30, 0.54), (-0.22, 0.30), (-0.33, 0.09), (-0.24, 0.04), -0.04), ("leg.HF", (-0.24, 0.54), (-0.10, 0.31), (-0.17, 0.09), (-0.08, 0.04), 0.05)):
            k = key[-2:]
            limb3(c, key, (k + "_top", k + "_low", k + "_paw"), [V(*x) for x in (hip, kn, an, toe)], (0.07, 0.04, 0.03), d, ((FUR if d < 0 else FUR2),) * 2 + (FUR2,), LN, (0.02, 0.02, 0.02))
    elif name == "k03_child":
        o.update(mode="mesh", G=Matrix.Translation((-3.0, 2.0, 0.0)) @ Matrix.Scale(0.5, 4))
        c.add("torso", np.array([(-0.15, 0.62), (0.15, 0.62), (0.17, 0.98), (0.08, 1.04), (-0.08, 1.04), (-0.17, 0.98)]), 0.0, RED, torso=True)
        c.add("dress", np.array([(-0.15, 0.72), (0.15, 0.72), (0.26, 0.36), (-0.26, 0.36)]), -0.03, RED)
        c.add("head", oval(V(0, 1.36), 0.36, 0.35), -0.01, SK, head=True)
        for sd, s in (("L", 1), ("R", -1)):
            c.add(sd + "_eye", oval(V(s * 0.14, 1.32), 0.05, 0.08), -0.02, (0.1, 0.1, 0.1), head=True)
            c.add(sd + "_bunch", oval(V(s * 0.42, 1.52), 0.12, 0.13), 0.006, GOLD, head=True)
        for sd, s in (("L", 1), ("R", -1)):
            J = (V(s * 0.16, 0.94), V(s * 0.33, 0.93), V(s * 0.49, 0.94), V(s * 0.59, 0.94))
            c.J["arm." + sd] = dict(zip(AN, J))
            c.add(sd + "_puff", oval(J[0] + V(s * 0.03, 0), 0.075, 0.07), -0.045, RED, "arm." + sd)
            c.add(sd + "_a1", seg(J[0], J[1], 0.045, 0.040, 0.01, 0.01), -0.035, SK, "arm." + sd)
            c.add(sd + "_a2", seg(J[1], J[2], 0.040, 0.034, 0.01, 0.0), -0.038, SK, "arm." + sd)
            c.add(sd + "_h", oval((J[2] + J[3]) / 2, 0.062, 0.05), -0.041, SK, "arm." + sd)
            J = (V(s * 0.08, 0.60), V(s * 0.09, 0.34), V(s * 0.09, 0.10), V(s * 0.19, 0.05))
            limb3(c, "leg." + sd, (sd + "_l1", sd + "_l2", sd + "_shoe"), J, (0.055, 0.05, 0.045), 0.02, (SK, SK, FUR2), LN, (0.03, 0.03, 0.03))
    elif name == "k04_monster":          # upright, broad
        c.add("torso", oval(V(0, 1.0), 0.51, 0.30), 0.0, (0.35, 0.6, 0.3), torso=True)
        c.add("head", oval(V(0, 1.40), 0.16, 0.14), -0.01, (0.4, 0.65, 0.35), head=True)
        c.add("horn", np.array([(-0.05, 1.50), (0.05, 1.50), (0.0, 1.66)]), -0.005, GOLD, head=True)
        for sd, s in (("L", 1), ("R", -1)):
            limb3(c, "arm." + sd, (sd + "_a1", sd + "_a2", sd + "_h"), (V(s * 0.50, 1.10), V(s * 0.68, 0.82), V(s * 0.70, 0.50), V(s * 0.72, 0.34)), (0.075, 0.06, 0.05), -0.03, ((0.4, 0.65, 0.35),) * 2 + (GOLD,), AN, (0.02, 0.03, 0.0))
            limb3(c, "leg." + sd, (sd + "_l1", sd + "_l2", sd + "_f"), (V(s * 0.22, 0.76), V(s * 0.25, 0.42), V(s * 0.25, 0.12), V(s * 0.40, 0.06)), (0.09, 0.07, 0.055), 0.02, ((0.4, 0.65, 0.35),) * 2 + (GOLD,), LN, (0.03, 0.03, 0.03))
    return c, o


_old = write
def write(name):
    """separate mesh objects: the image writer of the original with a polygon instead of a picture"""
    c, o = make(name)
    if o["mode"] == "mesh":
        global picture
        keep = picture
        def picture(n, poly, depth, col, o, coll, rng):
            org = poly.mean(0)
            ob = mesh_piece(n, [(n, poly - org, 0.0, col)], o, coll)
            ob.location = (org[0], depth, org[1])
            return ob
        _old(name)
        picture = keep
    else:
        _old(name)


for case in ("k01_knight", "k02_dog", "k03_child", "k04_monster"):
    write(case)
