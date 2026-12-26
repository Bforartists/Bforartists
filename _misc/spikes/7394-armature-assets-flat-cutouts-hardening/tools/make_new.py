# SPDX-License-Identifier: GPL-2.0-or-later
"""The new flat test characters of #7394, made from nothing by this script (tools/make_hard.py supplies the shapes and the pictures).
Writes blend/new/<case>.blend and .json (truth: the pivot of every joint), and blend/new/cases.json.
    run_bfa.sh - tools/make_new.py [-- case ...]"""
import sys, os, json, math
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon
import make_hard as H
from make_hard import Shape, V2

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(W, "blend", "new")
H.COL.update(glove=(0.95, 0.95, 0.85), shoe=(0.25, 0.15, 0.12), body=(0.6, 0.45, 0.3))
CASES = ["front_clothes", "side_walk", "three_quarter", "one_mesh", "one_picture", "quadruped", "watercolour", "tilted_parented"]
DEPTHS = {}                                     # per case: piece -> depth (toward the viewer is negative)
H.depth_of = lambda name, case: DEPTHS[name]
BASE = dict(torso=0.0, head=-0.010, upper_arm=-0.020, forearm=-0.030, hand=-0.040, thigh=0.020, shin=0.015, foot=0.010, sleeve=-0.050, cuff=-0.055, glove=-0.060, shoe=-0.012, body=0.0)


def unit(a, b):
    d = V2(b) - V2(a)
    return d / np.hypot(*d)


def limbs(S, sd, a, l, wa=1.0, wl=1.0, fill=None):
    S["upper_arm." + sd] = Shape(a["shoulder"], a["elbow"], 0.058 * wa, 0.046 * wa)
    S["forearm." + sd] = Shape(a["elbow"], a["wrist"], 0.046 * wa, 0.033 * wa)
    S["hand." + sd] = H.hand(a["wrist"], a["hand_tip"], 0.034 * wa, 0.047 * wa, None, False)
    leg3(S, sd, l, wl)


def leg3(S, sd, l, w=1.0, r=(0.082, 0.056, 0.040, 0.043, 0.036)):
    S["thigh." + sd] = Shape(l["hip"], l["knee"], r[0] * w, r[1] * w)
    S["shin." + sd] = Shape(l["knee"], l["ankle"], r[1] * w, r[2] * w)
    f = unit(l["ankle"], l["toe_tip"])
    S["foot." + sd] = Shape(l["ankle"], V2(l["toe_tip"]) - f * r[4] * w, r[3] * w, r[4] * w, None, r[4] * w)


def mirrored(d, sg):
    return {k: (sg * p[0], p[1]) for k, p in d.items()}


def build_case(case):
    """-> (shapes, joints {limb: {joint: (x, z)}}, depths)"""
    S, J, D = {}, {}, {}
    torso = lambda k=1.0: Shape((0, 0.94), (0, 1.40), 0.140 * k, 0.185 * k)
    head = lambda: Shape((0, 1.66), (0, 1.70), 0.13, 0.13)
    if case in ("front_clothes", "one_mesh", "one_picture", "watercolour", "tilted_parented"):
        S["torso"], S["head"] = torso(), head()
        for sd, sg in (("L", 1), ("R", -1)):
            a, l = mirrored(H.J_ARM, sg), mirrored(H.J_LEG, sg)
            J["arm." + sd], J["leg." + sd] = a, l
            limbs(S, sd, a, l)
            if case == "front_clothes":
                m = V2(a["shoulder"]) * 0.45 + V2(a["elbow"]) * 0.55
                S["sleeve." + sd] = Shape(a["shoulder"], m, 0.070, 0.068, end="square")
                u = unit(a["elbow"], a["wrist"])
                S["cuff." + sd] = Shape(V2(a["wrist"]) - u * 0.05, V2(a["wrist"]) - u * 0.005, 0.044, 0.044, 0.0, 0.0, end="square")
                t = unit(a["wrist"], a["hand_tip"])
                S["glove." + sd] = Shape(V2(a["wrist"]) + t * 0.02, V2(a["hand_tip"]) - t * 0.052, 0.040, 0.052, 0.02, 0.052)
                f = unit(l["ankle"], l["toe_tip"])
                S["shoe." + sd] = Shape(V2(l["ankle"]) - (0, 0.005), V2(l["toe_tip"]) - f * 0.040, 0.050, 0.042, 0.035, 0.040)
    elif case == "side_walk":                    # a stride seen from the side: near limbs over the body, far limbs behind it
        S["torso"], S["head"] = torso(0.8), head()
        J["arm.L"] = dict(shoulder=(0.0, 1.38), elbow=(0.06, 1.11), wrist=(0.17, 0.87), hand_tip=(0.22, 0.72))
        J["arm.R"] = dict(shoulder=(0.01, 1.38), elbow=(-0.10, 1.12), wrist=(-0.17, 0.87), hand_tip=(-0.20, 0.71))
        J["leg.L"] = dict(hip=(0.0, 0.92), knee=(-0.07, 0.52), ankle=(-0.20, 0.14), toe_tip=(-0.08, 0.05))
        J["leg.R"] = dict(hip=(0.01, 0.92), knee=(0.13, 0.54), ankle=(0.19, 0.14), toe_tip=(0.32, 0.09))
        for sd in "LR":
            limbs(S, sd, J["arm." + sd], J["leg." + sd], 0.95, 0.95)
    elif case == "three_quarter":                # the far side narrower, closer to the middle and partly behind the body
        S["torso"], S["head"] = torso(0.92), head()
        J["arm.L"] = dict(shoulder=(0.17, 1.42), elbow=(0.31, 1.17), wrist=(0.44, 0.94), hand_tip=(0.51, 0.80))
        J["arm.R"] = dict(shoulder=(-0.13, 1.42), elbow=(-0.22, 1.17), wrist=(-0.27, 0.93), hand_tip=(-0.29, 0.78))
        J["leg.L"] = dict(hip=(0.08, 0.92), knee=(0.13, 0.52), ankle=(0.14, 0.11), toe_tip=(0.27, 0.05))
        J["leg.R"] = dict(hip=(-0.06, 0.93), knee=(-0.07, 0.54), ankle=(-0.09, 0.15), toe_tip=(0.02, 0.09))
        limbs(S, "L", J["arm.L"], J["leg.L"])
        limbs(S, "R", J["arm.R"], J["leg.R"], 0.82, 0.82)
    elif case == "quadruped":                    # seen from the side, head to the right
        S["body"] = Shape((-0.42, 0.78), (0.36, 0.82), 0.19, 0.21)
        S["head"] = Shape((0.60, 1.12), (0.70, 1.08), 0.12, 0.08)
        for sd, x, dx in (("FL", 0.34, 0.0), ("FR", 0.34, 0.14), ("HL", -0.40, 0.0), ("HR", -0.40, 0.15)):
            if sd[0] == "F":
                l = dict(hip=(x + dx * 0.2, 0.72), knee=(x + dx * 0.7 - 0.01, 0.42), ankle=(x + dx, 0.12), toe_tip=(x + dx + 0.11, 0.045))
            else:
                l = dict(hip=(x + dx * 0.2, 0.74), knee=(x + dx * 0.7 + 0.10, 0.47), ankle=(x + dx - 0.07, 0.17), toe_tip=(x + dx + 0.04, 0.045))
            J["leg." + sd] = l
            leg3(S, sd, l, 1.0, (0.075, 0.045, 0.033, 0.036, 0.033))
    for n in S:
        kind, _, sd = n.partition(".")
        D[n] = BASE[kind]
        if case in ("side_walk", "three_quarter") and sd == "R":
            D[n] += 0.10 if kind in ("upper_arm", "forearm", "hand") else 0.03
        if case == "side_walk" and sd == "L" and kind in ("thigh", "shin", "foot"):
            D[n] -= 0.025
        if case == "quadruped" and sd:
            near = sd[1] == "L"
            D[n] = (-0.03 if near else 0.05) - (0.002 if kind == "shin" else 0.004 if kind == "foot" else 0.0)
    return S, J, D


def flat_mesh_object(name, S, coll, G):
    verts, faces, mats, mi = [], [], [], []
    for k, (n, s) in enumerate(S.items()):
        poly = s.outline()
        y = DEPTHS[n]
        base = len(verts)
        for t in tessellate_polygon([[Vector((x, z, 0)) for x, z in poly]]):
            a, b, c = (Vector((poly[i][0], y, poly[i][1])) for i in t)
            f = tuple(base + i for i in t)
            faces.append(f if (b - a).cross(c - a).y < 0 else tuple(reversed(f)))
            mi.append(k)
        verts += [(x, y, z) for x, z in poly]
        m = bpy.data.materials.new(n)
        m.diffuse_color = (*[c ** 2.2 for c in H.COL[n.split(".")[0]]], 1)
        mats.append(m)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", mi)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.matrix_world = G
    return ob


def one_picture(S, coll, G, ppm=400.0):
    lo = np.min([s.box(0.02)[0] for s in S.values()], axis=0)
    hi = np.max([s.box(0.02)[1] for s in S.values()], axis=0)
    w, h = int((hi[0] - lo[0]) * ppm), int((hi[1] - lo[1]) * ppm)
    X, Z = np.meshgrid(lo[0] + (np.arange(w) + 0.5) / ppm, lo[1] + (np.arange(h) + 0.5) / ppm)
    px = np.zeros((h, w, 4), np.float32)
    for n in sorted(S, key=lambda n: -DEPTHS[n]):
        sd = S[n].sd(X, Z)
        a = np.clip(0.5 - sd * ppm, 0, 1)[..., None]
        ink = np.clip((sd + 0.006) * ppm + 0.5, 0, 1)[..., None]
        rgb = V2(H.COL[n.split(".")[0]])[None, None, :] * (1 - ink) + np.array((0.1, 0.07, 0.07)) * ink
        px[..., :3] = px[..., :3] * (1 - a) + rgb * a
        px[..., 3:] = np.maximum(px[..., 3:], a)
    img = bpy.data.images.new("whole", w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    hw, hh = w / ppm / 2, h / ppm / 2
    me = bpy.data.meshes.new("whole")
    me.from_pydata([(-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.materials.append(H.picture_material("whole", img))
    ob = bpy.data.objects.new("whole", me)
    coll.objects.link(ob)
    ob.matrix_world = G @ Matrix.Translation((lo[0] + hw, 0, lo[1] + hh))


def make(case):
    S, J, D = build_case(case)
    DEPTHS.clear()
    DEPTHS.update(D)
    coll = bpy.data.collections.new("Character")
    bpy.context.scene.collection.children.link(coll)
    G = Matrix.Identity(4)
    if case == "tilted_parented":
        G = Matrix.Translation((0.4, 0.3, 0.2)) @ Matrix.Rotation(math.radians(25), 4, 'Z') @ Matrix.Rotation(math.radians(-15), 4, 'X') @ Matrix.Diagonal((1.3, 1.0, 0.8, 1.0))
    if case == "one_mesh":
        flat_mesh_object("Body", S, coll, G)
    elif case == "one_picture":
        one_picture(S, coll, G)
    else:
        pcase = "base"
        objs = {}
        for i, (n, s) in enumerate(S.items()):
            if case == "watercolour":            # soft edges (3 cm feather) and a faint wash of paint around some pieces
                objs[n] = watercolour_plane(n, s, coll, G, 100 + i)
            else:
                objs[n] = H.picture_plane(n, s, pcase, coll, G, 500.0, 100 + i)
        if case == "tilted_parented":            # the artist's own controls: everything under an empty, each limb under one more
            top = bpy.data.objects.new("Character ctrl", None)
            coll.objects.link(top)
            top.matrix_world = Matrix.Translation((0.2, 0, 0.1)) @ Matrix.Rotation(0.3, 4, 'Y') @ Matrix.Scale(0.5, 4)
            subs = {}
            for limb in ("arm.L", "arm.R", "leg.L", "leg.R"):
                e = bpy.data.objects.new("ctrl " + limb, None)
                coll.objects.link(e)
                bpy.context.view_layer.update()
                e.parent = top
                e.matrix_parent_inverse = top.matrix_world.inverted()
                e.location = (0.1, 0.0, 1.2)
                subs[limb] = e
            bpy.context.view_layer.update()
            for n, o in objs.items():
                kind, _, sd = n.partition(".")
                e = subs.get(("arm." if kind in ("upper_arm", "forearm", "hand") else "leg.") + sd, top)
                mw = o.matrix_world.copy()
                o.parent = e
                o.matrix_parent_inverse = e.matrix_world.inverted()
                bpy.context.view_layer.update()
                o.matrix_world = mw
    bpy.context.view_layer.update()
    dm = {"arm": -0.03, "leg": 0.015}
    T = {l: {j: list(G @ Vector((p[0], dm[l[:3]], p[1]))) for j, p in d.items()} for l, d in J.items()}
    n = (G.to_3x3().inverted().transposed() @ Vector((0, -1, 0))).normalized()
    up = (G.to_3x3() @ Vector((0, 0, 1))).normalized()
    return dict(case=case, joints=T, normal=list(n), up=list(up), size=G.median_scale)


def watercolour_plane(name, shape, coll, G, seed, ppm=500.0):
    pad = 0.06
    lo, hi = shape.box(pad)
    w, h = int((hi[0] - lo[0]) * ppm), int((hi[1] - lo[1]) * ppm)
    X, Z = np.meshgrid(lo[0] + (np.arange(w) + 0.5) / ppm, lo[1] + (np.arange(h) + 0.5) / ppm)
    sd = shape.sd(X, Z)
    rng = np.random.default_rng(seed)
    n = 0.6 * H.smooth_noise(h, w, 24, rng) + 0.4 * H.smooth_noise(h, w, 6, rng)
    a = np.clip(0.5 - (sd + (n - 0.5) * 0.012) / 0.03, 0, 1) * (0.75 + 0.25 * n)
    wash = 0.18 * np.clip((0.045 - sd) / 0.02, 0, 1) * n
    a = np.maximum(a, wash)
    rgb = V2(H.COL[name.split(".")[0]])[None, None, :] * (0.85 + 0.3 * n[..., None])
    px = np.zeros((h, w, 4), np.float32)
    px[..., :3], px[..., 3] = np.clip(rgb, 0, 1), a
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    hw, hh = w / ppm / 2, h / ppm / 2
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.materials.append(H.picture_material(name, img))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.matrix_world = G @ Matrix.Translation((lo[0] + hw, DEPTHS[name], lo[1] + hh))
    return ob


a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
os.makedirs(OUT, exist_ok=True)
for c in (a or CASES):
    H.new_file()
    T = make(c)
    json.dump(T, open(os.path.join(OUT, c + ".json"), "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, c + ".blend"), compress=True)
    print("MADE", c, flush=True)
json.dump(CASES, open(os.path.join(OUT, "cases.json"), "w"))
