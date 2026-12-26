# SPDX-License-Identifier: GPL-2.0-or-later
"""Flat test characters for the flat rigs study, made from nothing by this script (nothing downloaded).

One front-on character (facing -Y, Z up, its left side on +X) is described once as tapered strokes between joints, then written three times:
  image   each piece a quad with a PNG (alpha) that this script draws pixel by pixel, packed into the file
  mesh    each piece a flat mesh cut to the outline (no thickness)
  gp      one Grease Pencil object, one layer per piece (strokes with fills); gp_onearm: the left arm's three pieces on one layer
Awkward cases (the LEFT arm only, the right arm stays normal as a control): bent (forearm bent up 90 degrees or so),
onepiece (shoulder to finger tip as one shape, no break at the elbow), margin (image kind only: a forearm picture with much empty room around it).
Every file has a ground truth <name>.json: the joints are the overlap centres (the round ends of two pieces share a centre), the hand tip and the toe tip are
the outermost points of the piece. Pieces are stacked a little in depth (metres): nearer the viewer is smaller Y.

Run headless: bforartists -b -Y --factory-startup --python tools/make_flat_characters.py
"""
import sys, os, json, math
sys.dont_write_bytecode = True
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(W, "blend")
TEX = os.path.join(W, "blend", "tex")
os.makedirs(TEX, exist_ok=True)
PPM = 600.0                      # pixels per metre of the piece pictures
OUTLINE_M = 0.006                # dark outline of the drawn pieces (metres)
INK = (0.10, 0.07, 0.07)

COL = dict(torso=(0.23, 0.45, 0.70), head=(0.93, 0.72, 0.56), upper_arm=(0.83, 0.36, 0.30), forearm=(0.93, 0.62, 0.24),
           hand=(0.93, 0.72, 0.56), thigh=(0.25, 0.55, 0.38), shin=(0.45, 0.70, 0.40), foot=(0.35, 0.22, 0.45), arm=(0.83, 0.36, 0.30))
DEPTH = dict(torso=0.0, head=-0.010, upper_arm=-0.020, forearm=-0.030, hand=-0.040, arm=-0.030, thigh=0.020, shin=0.015, foot=0.010)
# the order back to front (the drawing order of the GP layers; the flat pieces use DEPTH)
ORDER = ["thigh.R", "thigh.L", "shin.R", "shin.L", "foot.R", "foot.L", "torso", "head", "upper_arm.R", "upper_arm.L", "forearm.R", "forearm.L", "hand.R", "hand.L"]


def P(x, z):
    return (float(x), float(z))


def mirror(pts):
    return [(-x, z) for x, z in pts]


def skeleton(case):
    """joints of the character: {chain: {joint: (x, z)}} for the left side; the right side is the mirror (except the awkward left arm)"""
    arm = dict(shoulder=P(0.21, 1.43), elbow=P(0.38, 1.18), wrist=P(0.52, 0.94), hand_tip=P(0.605, 0.795))
    if case == "bent":
        e = Vector(arm["elbow"])
        d = Vector((0.80, 0.60)).normalized()
        w = e + d * 0.278
        arm = dict(shoulder=arm["shoulder"], elbow=arm["elbow"], wrist=tuple(w), hand_tip=tuple(w + d * 0.165))
    if case == "onepiece":
        # its own proportions (a longer upper arm, a shorter forearm than the kit's parts have) and a slight 10 degree bend, no break at the elbow
        s = Vector((0.21, 1.43))
        d1 = Vector((0.57, -0.82)).normalized()
        e = s + d1 * 0.34
        a = math.radians(-10)
        d2 = Vector((d1.x * math.cos(a) - d1.y * math.sin(a), d1.x * math.sin(a) + d1.y * math.cos(a)))
        d2 = Vector((d2.x, d2.y))
        w = e + d2 * 0.24
        arm = dict(shoulder=tuple(s), elbow=tuple(e), wrist=tuple(w), hand_tip=tuple(w + d2 * 0.14))
    if case == "across":
        # hard case: the arm hangs straight down IN FRONT of the body (the usual side-on drawing), its hand over the thigh
        arm = dict(shoulder=P(0.14, 1.40), elbow=P(0.135, 1.11), wrist=P(0.12, 0.85), hand_tip=P(0.11, 0.70))
    leg = dict(hip=P(0.10, 0.92), knee=P(0.135, 0.52), ankle=P(0.150, 0.11), toe_tip=P(0.265, 0.045))
    return dict(arm_L=arm, arm_R={k: (-v[0], v[1]) for k, v in (skeleton("plain")["arm_L"] if case != "plain" else arm).items()}, leg_L=leg,
                leg_R={k: (-v[0], v[1]) for k, v in leg.items()})


def extend_tip(a, tip, r):
    """the centre of the end circle so the outermost point of a piece is `tip`"""
    d = Vector((tip[0] - a[0], tip[1] - a[1])).normalized()
    return (tip[0] - d.x * r, tip[1] - d.y * r)


def pieces(case):
    """{piece name: dict(path=[(x,z)...], radius=[...], colour, depth)} plus the ground truth joints"""
    S = skeleton(case)
    out = {}

    def add(name, path, radius, kind):
        out[name] = dict(path=[tuple(p) for p in path], radius=list(radius), kind=kind, colour=COL[kind], depth=DEPTH[kind])

    add("torso", [(0.0, 0.94), (0.0, 1.40)], [0.140, 0.185], "torso")
    add("head", [(0.0, 1.68), (0.0, 1.681)], [0.135, 0.135], "head")
    for side in "LR":
        a = S["arm_%s" % side]
        l = S["leg_%s" % side]
        sh, el, wr, tip = a["shoulder"], a["elbow"], a["wrist"], a["hand_tip"]
        if case == "onepiece" and side == "L":
            mid_f = tuple(Vector(el).lerp(Vector(wr), 0.55))
            add("arm.L", [sh, el, mid_f, wr, extend_tip(wr, tip, 0.048)], [0.058, 0.046, 0.041, 0.032, 0.048], "arm")
        else:
            add("upper_arm." + side, [sh, el], [0.058, 0.046], "upper_arm")
            if case == "gap" and side == "L":          # hard case: the forearm drawing stops short of the upper arm: 3 cm of nothing at the elbow
                d_ = (Vector(wr) - Vector(el)).normalized()
                add("forearm." + side, [tuple(Vector(el) + d_ * (0.046 + 0.046 + 0.03)), wr], [0.046, 0.033], "forearm")
            else:
                add("forearm." + side, [el, wr], [0.046, 0.033], "forearm")
            add("hand." + side, [wr, extend_tip(wr, tip, 0.047)], [0.034, 0.047], "hand")
        add("thigh." + side, [l["hip"], l["knee"]], [0.082, 0.056], "thigh")
        add("shin." + side, [l["knee"], l["ankle"]], [0.056, 0.040], "shin")
        add("foot." + side, [l["ankle"], extend_tip(l["ankle"], l["toe_tip"], 0.036)], [0.043, 0.036], "foot")
    truth = {}
    for side in "LR":
        truth["arm." + side] = {k: list(v) for k, v in S["arm_%s" % side].items()}
        truth["leg." + side] = {k: list(v) for k, v in S["leg_%s" % side].items()}
    return out, truth


# ------------------------------------------------------------------------------------------------ geometry of a tapered stroke
def signed_distance(X, Z, path, radius):
    """signed distance (metres, negative inside) of the grid points to the union of the tapered capsules of a path"""
    best = np.full(X.shape, 1e9)
    for (a, b), (ra, rb) in zip(zip(path, path[1:]), zip(radius, radius[1:])):
        ax, az = a
        dx, dz = b[0] - ax, b[1] - az
        L2 = max(dx * dx + dz * dz, 1e-12)
        t = np.clip(((X - ax) * dx + (Z - az) * dz) / L2, 0.0, 1.0)
        d = np.hypot(X - (ax + t * dx), Z - (az + t * dz)) - (ra + (rb - ra) * t)
        best = np.minimum(best, d)
    return best


def outline(path, radius, cap=9):
    """the outline polygon (counter-clockwise in x,z) of a tapered polyline: offset on both sides (miter) with half circle ends"""
    pts = [Vector(p) for p in path]
    dirs = [(pts[i + 1] - pts[i]).normalized() if (pts[i + 1] - pts[i]).length > 1e-9 else Vector((0, 1)) for i in range(len(pts) - 1)]
    left, right = [], []
    for i, p in enumerate(pts):
        d0 = dirs[max(i - 1, 0)]
        d1 = dirs[min(i, len(dirs) - 1)]
        d = (d0 + d1).normalized()
        n = Vector((-d.y, d.x))
        k = 1.0 / max(d.dot(d1), 0.5)
        left.append(p + n * radius[i] * k)
        right.append(p - n * radius[i] * k)

    def arc(c, r, a0, a1):
        return [c + Vector((math.cos(a0 + (a1 - a0) * j / cap), math.sin(a0 + (a1 - a0) * j / cap))) * r for j in range(1, cap)]
    a_end = math.atan2(dirs[-1].y, dirs[-1].x)
    a_start = math.atan2(dirs[0].y, dirs[0].x)
    poly = list(right) + arc(pts[-1], radius[-1], a_end - math.pi / 2, a_end + math.pi / 2) + list(reversed(left)) + arc(pts[0], radius[0], a_start + math.pi / 2, a_start + 3 * math.pi / 2)
    return [(float(v.x), float(v.y)) for v in poly]


# ------------------------------------------------------------------------------------------------ image cutout
def picture(name, piece, margin_px=6, extra=None):
    """draws the piece into an RGBA pixel array; returns (image, (x0, z0, x1, z1) of the quad in metres)"""
    path, radius = piece["path"], piece["radius"]
    lo_x = min(p[0] - r for p, r in zip(path, radius))
    hi_x = max(p[0] + r for p, r in zip(path, radius))
    lo_z = min(p[1] - r for p, r in zip(path, radius))
    hi_z = max(p[1] + r for p, r in zip(path, radius))
    m = margin_px / PPM
    lo_x, hi_x, lo_z, hi_z = lo_x - m, hi_x + m, lo_z - m, hi_z + m
    if extra:                                 # much empty room on the named sides (metres)
        lo_x, hi_x, lo_z, hi_z = lo_x - extra[0], hi_x + extra[1], lo_z - extra[2], hi_z + extra[3]
    w = int(math.ceil((hi_x - lo_x) * PPM))
    h = int(math.ceil((hi_z - lo_z) * PPM))
    hi_x, hi_z = lo_x + w / PPM, lo_z + h / PPM
    xs = lo_x + (np.arange(w) + 0.5) / PPM
    zs = lo_z + (np.arange(h) + 0.5) / PPM          # row 0 is the bottom row in Blender images
    X, Z = np.meshgrid(xs, zs)
    sd = signed_distance(X, Z, path, radius)
    alpha = np.clip(0.5 - sd * PPM, 0.0, 1.0)
    ink = np.clip((sd + OUTLINE_M) * PPM + 0.5, 0.0, 1.0)[..., None]
    rgb = np.array(piece["colour"])[None, None, :] * (1 - ink) + np.array(INK)[None, None, :] * ink
    rgba = np.zeros((h, w, 4), np.float32)
    rgba[..., :3] = rgb
    rgba[..., 3] = alpha
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = os.path.join(TEX, name + ".png")
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img, (lo_x, lo_z, hi_x, hi_z)


def image_material(name, img):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    emit = nt.nodes.new("ShaderNodeEmission")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tex.outputs["Color"], emit.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    mat.surface_render_method = 'BLENDED'
    nt.nodes.active = tex
    return mat


def flat_material(name, colour):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*[c ** 2.2 for c in colour], 1.0)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mat.diffuse_color = (*[c ** 2.2 for c in colour], 1.0)
    return mat


def link(ob, coll):
    if ob.type == 'MESH':          # like an imported picture plane: the object's origin is the middle of the piece, not the world origin
        co = [v.co.copy() for v in ob.data.vertices]
        lo = Vector([min(c[i] for c in co) for i in range(3)])
        hi = Vector([max(c[i] for c in co) for i in range(3)])
        c = (lo + hi) / 2
        for v in ob.data.vertices:
            v.co -= c
        ob.location = c
    coll.objects.link(ob)
    return ob


def make_image_piece(name, piece, coll, extra=None):
    img, (x0, z0, x1, z1) = picture(name, piece, extra=extra)
    d = piece["depth"]
    me = bpy.data.meshes.new(name)
    verts = [(x0, d, z0), (x1, d, z0), (x1, d, z1), (x0, d, z1)]
    me.from_pydata(verts, [], [(0, 1, 2, 3)])           # normal toward -Y, the viewer
    uv = me.uv_layers.new(name="UVMap")
    for li, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[li].uv = c
    me.materials.append(image_material(name, img))
    return link(bpy.data.objects.new(name, me), coll)


def make_mesh_piece(name, piece, coll):
    d = piece["depth"]
    poly = outline(piece["path"], piece["radius"])
    tris = tessellate_polygon([[Vector((x, z, 0)) for x, z in poly]])
    verts = [(x, d, z) for x, z in poly]
    faces = []
    for t in tris:
        a, b, c = (Vector(verts[i]) for i in t)
        faces.append(tuple(t) if (b - a).cross(c - a).y < 0 else tuple(reversed(t)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(flat_material(name, piece["colour"]))
    return link(bpy.data.objects.new(name, me), coll)


def make_mesh_strip(name, piece, coll, step=0.012, across=4):
    """a one-piece limb that can bend: cross sections along the path (for the one-piece arm)"""
    pts = [Vector(p) for p in piece["path"]]
    rad = piece["radius"]
    seg = []
    for i in range(len(pts) - 1):
        n = max(1, int(round((pts[i + 1] - pts[i]).length / step)))
        for k in range(n):
            t = k / n
            seg.append((pts[i].lerp(pts[i + 1], t), rad[i] + (rad[i + 1] - rad[i]) * t))
    seg.append((pts[-1], rad[-1]))
    d0 = (pts[1] - pts[0]).normalized()
    d1 = (pts[-1] - pts[-2]).normalized()
    seg = [(pts[0] - d0 * rad[0] * f, rad[0] * math.sqrt(max(0.0, 1 - f * f))) for f in (0.97, 0.75, 0.4)] + seg + \
          [(pts[-1] + d1 * rad[-1] * f, rad[-1] * math.sqrt(max(0.0, 1 - f * f))) for f in (0.4, 0.75, 0.97)]
    verts, faces = [], []
    d = piece["depth"]
    for i, (c, r) in enumerate(seg):
        a = seg[max(i - 1, 0)][0]
        b = seg[min(i + 1, len(seg) - 1)][0]
        t = (b - a).normalized()
        n = Vector((-t.y, t.x))
        for k in range(across + 1):
            q = c + n * r * (2 * k / across - 1)
            verts.append((q.x, d, q.y))
    w = across + 1
    for i in range(len(seg) - 1):
        for k in range(across):
            f = (i * w + k, i * w + k + 1, (i + 1) * w + k + 1, (i + 1) * w + k)
            a, b, c = (Vector(verts[j]) for j in f[:3])
            faces.append(f if (b - a).cross(c - a).y < 0 else tuple(reversed(f)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(flat_material(name, piece["colour"]))
    return link(bpy.data.objects.new(name, me), coll)


# ------------------------------------------------------------------------------------------------ Grease Pencil
def gp_material(name, colour):
    m = bpy.data.materials.new(name)
    bpy.data.materials.create_gpencil_data(m)
    g = m.grease_pencil
    g.show_fill = True
    g.show_stroke = True
    g.fill_color = (*[c ** 2.2 for c in colour], 1.0)
    g.color = (*[c ** 2.2 for c in INK], 1.0)
    return m


def make_gp(all_pieces, coll, name, layer_of):
    """layer_of: piece name -> layer name. Layers are made back to front, strokes of a layer in the same order."""
    gp = bpy.data.grease_pencils.new(name)
    gp.stroke_depth_order = '2D'
    mats = {}
    layers = {}
    seq = [n for n in ORDER if n in all_pieces] + [n for n in all_pieces if n not in ORDER]
    if "arm.L" in all_pieces:
        seq = [n for n in seq if n != "arm.L"] + ["arm.L"]
    for pn in seq:
        piece = all_pieces[pn]
        ln = layer_of.get(pn, pn)
        if ln not in layers:
            layers[ln] = gp.layers.new(ln)
            layers[ln].frames.new(1)
        drawing = layers[ln].frames[0].drawing
        kind = piece["kind"]
        if kind not in mats:
            mats[kind] = len(gp.materials)
            gp.materials.append(gp_material("gp_" + kind, piece["colour"]))
        poly = outline(piece["path"], piece["radius"], cap=7)
        dense = []
        for (ax, az), (bx, bz) in zip(poly, poly[1:] + poly[:1]):          # points every 2 cm: enough for weights and bending
            n = max(1, int(math.ceil(math.hypot(bx - ax, bz - az) / 0.02)))
            dense += [(ax + (bx - ax) * k / n, az + (bz - az) * k / n) for k in range(n)]
        before = len(drawing.strokes)
        drawing.add_strokes([len(dense)])
        st = drawing.strokes[before]
        st.cyclic = True
        st.material_index = mats[kind]
        for p, (x, z) in zip(st.points, dense):
            p.position = (x, piece["depth"], z)
            p.radius = 0.004
            p.opacity = 1.0
    ob = bpy.data.objects.new(name, gp)
    return link(ob, coll)


# ------------------------------------------------------------------------------------------------ files
def new_file():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    coll = bpy.data.collections.new("Character")
    scene.collection.children.link(coll)
    return coll


def world_truth(truth, depth_of):
    return {limb: {j: [p[0], depth_of.get(limb, 0.0), p[1]] for j, p in d.items()} for limb, d in truth.items()}


def save(name, truth, extra):
    path = os.path.join(OUT, name + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    depth = {"arm.L": -0.03, "arm.R": -0.03, "leg.L": 0.015, "leg.R": 0.015}
    json.dump(dict(joints=world_truth(truth, depth), **extra), open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    print("made", name)


def build(kind, case):
    coll = new_file()
    ps, truth = pieces(case)
    extra = {}
    if kind == "image":
        for n, p in ps.items():
            # margin: the left forearm's picture has 25 cm empty on the outer side and below, 15 cm elsewhere
            make_image_piece(n, p, coll, extra=(0.15, 0.25, 0.25, 0.15) if (case == "margin" and n == "forearm.L") else None)
    elif kind == "mesh":
        for n, p in ps.items():
            (make_mesh_strip if n == "arm.L" else make_mesh_piece)(n, p, coll)
    else:
        layer_of = {}
        if case == "onearm":
            layer_of = {"upper_arm.L": "arm.L", "forearm.L": "arm.L", "hand.L": "arm.L"}
        make_gp(ps, coll, "Character GP", layer_of)
    name = "flat_%s%s" % (kind, "" if case == "plain" else "_" + case)
    bpy.context.view_layer.update()
    extra["kind"], extra["case"] = kind, case
    extra["pieces"] = {n: dict(path=p["path"], radius=p["radius"], depth=p["depth"]) for n, p in ps.items()}
    save(name, truth, extra)


for kind in ("image", "mesh", "gp"):
    build(kind, "plain")
    build(kind, "bent")
    if kind == "image":
        build(kind, "onepiece")
        build(kind, "margin")
        build(kind, "across")
        build(kind, "gap")
    elif kind == "mesh":
        build(kind, "onepiece")
    else:
        build(kind, "onearm")
        build(kind, "onepiece")
