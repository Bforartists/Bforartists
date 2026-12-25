# What it is: cut and protect tests (issue #7356): webbed fingers, a fused arm, the closed hand; painted custom
#   weights on a tube and a shoulder that must survive a new solve.
# Must never: save .blend files.
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "bench"))
from common import *
import draw, metrics
import vh_marks

PICS = os.path.join(ROOT, "pics")
OUT = {}
ONLY = sys.argv[sys.argv.index("--") + 1:]


def extrude(half_height, x0, x1, length, columns=60, rings=60):
    """Closed solid: cross section |z| <= half_height(x) for x0..x1 (y axis of the section = world Z),
    extruded along world Y from 0 to length. Fingers run along +Y."""
    xs = x0 + (x1 - x0) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, columns + 1)))
    hh = np.maximum(half_height(xs), 0)
    loop = [(x, z) for x, z in zip(xs, hh)] + [(x, -z) for x, z in zip(xs[-2:0:-1], hh[-2:0:-1])]
    n = len(loop)
    verts = [(x, y, z) for y in np.linspace(0, length, rings + 1) for x, z in loop]
    faces = []
    for r in range(rings):
        for s in range(n):
            a, b = r * n + s, r * n + (s + 1) % n
            faces.append([a, a + n, b + n, b])
    for end, flip in ((0, False), (rings * n, True)):
        for i in range(columns):
            top = (end + i, end + i + 1)
            low = (end + (n - i) % n, end + (n - i - 1) % n)
            face = [top[0], top[1], low[1], low[0]]
            face = list(dict.fromkeys(face))
            faces.append(face if flip else face[::-1])
    return verts, [f[::-1] for f in faces]                 # outward normals (checked by signed volume in dbg)


def set_group(ob, name, indices):
    g = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
    g.add([int(i) for i in indices], 1.0, "REPLACE")


def run(obs, arm, **opt):
    for ob in obs:
        for g in list(ob.vertex_groups):
            if not g.name.startswith("weights_"):
                ob.vertex_groups.remove(g)
    s = ring_heat.Session(obs, arm, opt)
    w = s.weights()
    s.write(w)
    return s, w


def test_web():
    rows, imgs = {}, []
    R, d, t = 0.1, 0.13, 0.03                   # finger radius, half distance, web half thickness
    hh = lambda x: np.maximum(np.sqrt(np.maximum(R * R - (np.abs(x) - d) ** 2, 0)), np.where(np.abs(x) < d, t, 0))
    for label, opt, mark in (("no cut", dict(cut=False), False), ("cut line", {}, True),
                             ("today", None, False)):
        reset()
        v, f = extrude(hh, -d - R, d + R, 1.0)
        ob = mesh("web", v, f)
        arm = armature([("a", (-d, 0.05, 0), (-d, 0.95, 0)), ("b", (d, 0.05, 0), (d, 0.95, 0))])
        p = np.array(v)
        line = np.flatnonzero((np.abs(p[:, 0]) < np.abs(p[:, 0]).min() + 1e-6) & (p[:, 2] > 0))
        set_group(ob, vh_marks.CUT, line)
        if opt is None:
            ob.vertex_groups.clear()
            auto_weights([ob], arm)
            w, info = normalised(read_weights([ob], ["a", "b"])), {}
        else:
            s, w = run([ob], arm, ring=False, **opt)
            info = {"cut_links": s.cut_links, "cube_mm": s.h * 1000}
        other = np.where(p[:, 0] < 0, w[:, 1], w[:, 0])
        on = np.abs(np.abs(p[:, 0]) - d) < R        # finger points, not the web itself
        finger = on & (np.abs(p[:, 0]) > d - 0.4 * R)
        rows[label] = dict(info, leak_mean_pct=float(other[finger].mean() * 100), leak_max_pct=float(other[finger].max() * 100),
                           over_10pct=float((other[finger] > 0.1).mean() * 100))
        ob.data.calc_loop_triangles()
        tris = np.array([q.vertices[:] for q in ob.data.loop_triangles])
        img = draw.render(p, tris, draw.heat(w[:, 1]), "top", 380)
        draw.text(img, 4, 4, label)
        imgs.append(img)
    draw.png(os.path.join(PICS, "cut_web.png"), draw.side_by_side(*imgs))
    return rows


def test_fused_arm():
    """A trunk and an arm sharing a wall along their whole length: one skin, nothing for a wall finder to see."""
    rows, imgs = {}, []
    hh = lambda x: np.where(x < 0.0, 0.2 * np.sqrt(np.clip(1 - ((x + 0.3) / 0.3) ** 2, 0.04, 1)),
                            np.sqrt(np.maximum(0.08 ** 2 - (x - 0.06) ** 2, 0)) + 0.0)
    for label, opt in (("no cut", dict(cut=False)), ("cut line", {})):
        reset()
        v, f = extrude(hh, -0.6, 0.14, 1.0)
        ob = mesh("fused", v, f)
        arm = armature([("trunk", (-0.3, 0.05, 0), (-0.3, 0.95, 0)), ("arm", (0.06, 0.05, 0), (0.06, 0.95, 0))])
        p = np.array(v)
        near = np.abs(p[:, 0])
        line = np.flatnonzero((near < near.min() + 0.004) & (p[:, 1] < 0.8 + 1e-6) & (p[:, 2] > 0))   # free at the top: a shoulder
        set_group(ob, vh_marks.CUT, line)
        s, w = run([ob], arm, ring=False, **opt)
        low = p[:, 1] < 0.6
        rows[label] = dict(cut_links=s.cut_links, arm_on_trunk_pct=float(w[low & (p[:, 0] < -0.02), 1].mean() * 100),
                           trunk_on_arm_pct=float(w[low & (p[:, 0] > 0.02), 0].mean() * 100),
                           marked=int(len(line)))
        ob.data.calc_loop_triangles()
        tris = np.array([q.vertices[:] for q in ob.data.loop_triangles])
        img = draw.render(p, tris, draw.heat(w[:, 1]), "top", 380)
        draw.text(img, 4, 4, label)
        imgs.append(img)
    draw.png(os.path.join(PICS, "cut_fused_arm.png"), draw.side_by_side(*imgs))
    return rows


def test_closed_hand():
    """The closed hand of the bench. The mark is made by a stand-in artist: faces of the middle and ring
    finger sides that lie within 4 mm of the neighbouring finger."""
    from benchlib import cases as C, skeleton as SK, metrics as M
    from mathutils import kdtree
    rows = {}
    case = C.load("hand_closed")
    piece, bones, names = case["pieces"][0], case["bones"], case["part_names"]
    co, home = piece.co, piece.home
    digits = [i for i, n in enumerate(names) if n.split(".")[0] in ("index", "middle", "ring", "pinky")]
    print("parts", names)
    from mathutils.bvhtree import BVHTree
    tris = np.array([(f[0], f[i], f[i + 1]) for f in piece.faces for i in range(1, len(f) - 1)])
    normals = np.zeros_like(co)
    fn = np.cross(co[tris[:, 1]] - co[tris[:, 0]], co[tris[:, 2]] - co[tris[:, 0]])
    for k in range(3):
        np.add.at(normals, tris[:, k], fn)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-20)
    near = np.zeros(len(co), bool)
    for a in digits:
        other = tris[np.isin(home[tris], [b for b in digits if b != a]).all(1)]
        tree = BVHTree.FromPolygons(co.tolist(), other.tolist())
        for i in np.flatnonzero(home == a):
            hit = tree.find_nearest(Vector(co[i]))
            near[i] = hit[3] < 0.008 and (np.array(hit[0]) - co[i]) @ normals[i] > -0.001
    bone_names = [b["name"] for b in bones]
    for label in ("no cut", "faces marked", "centre rule", "centre rule, faces marked", "today"):
        reset()
        arm = SK.build_armature(bones)
        ob = mesh("hand", co, piece.faces)
        set_group(ob, vh_marks.CUT, np.flatnonzero(near))
        faces_in = int(sum(near[list(f)].all() for f in piece.faces))
        if label == "today":
            ob.vertex_groups.clear()
            auto_weights([ob], arm)
            w, info = normalised(read_weights([ob], bone_names)), {}
        else:
            s, w = run([ob], arm, cut="marked" in label, solid_rule="centre" if "centre" in label else "touch")
            w = w[:, [s.names.index(n) for n in bone_names]]
            info = {"cut_links": s.cut_links, "points_marked": int(near.sum()), "faces_in_wall": faces_in, "cube_mm": s.h * 1000,
                    "points_from_nearest_cube": int(s.stencil.lost)}
        wrong = M.wrong_part(w.astype(np.float32), bones, names, home, piece.allowed, "hand")[0]
        unrelated = {k: v["mean"] * 100 for k, v in wrong["pairs"].items() if k.startswith("neighbour")}
        col = [i for i, n in enumerate(bone_names) if "f_middle" in n]
        rows[label] = dict(info, neighbour_digit_pct=unrelated.get("neighbour_digit"), wrong_part_pct=wrong["mean"] * 100,
                           without_weight=int((w.sum(1) < 0.5).sum()))
        img = draw.render(co, tris, draw.heat(w[:, col].sum(1)), "front", 560)
        draw.text(img, 4, 4, label)
        rows[label]["_img"] = img
    imgs = [rows[k].pop("_img") for k in rows]
    draw.png(os.path.join(PICS, "cut_closed_hand.png"), draw.side_by_side(*imgs))
    return rows


def border_steps(ob, w, protected):
    """Weight change across edges at the border of the protected area, against edges elsewhere."""
    e = np.array([x.vertices[:] for x in ob.data.edges])
    tv = 0.5 * np.abs(w[e[:, 0]] - w[e[:, 1]]).sum(1)
    border = protected[e[:, 0]] != protected[e[:, 1]]
    return dict(border_edges=int(border.sum()), border_step_mean=float(tv[border].mean()),
                border_step_max=float(tv[border].max()), other_step_mean=float(tv[~border].mean()),
                other_step_p99=float(np.quantile(tv[~border], 0.99)), other_step_max=float(tv[~border].max()))


def test_protect_tube():
    rows, imgs, series = {}, [], []
    for label in ("painted", "solved again", "held half way down", "held right through", "without the hold"):
        reset()
        v, f = tube((-2, 0, 0), (2, 0, 0), 0.25, 24, 80)
        ob = mesh("tube", v, f)
        arm = armature([("a", (-2, 0, 0), (0, 0, 0)), ("b", (0, 0, 0), (2, 0, 0))])
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        arm.data.edit_bones["b"].parent = arm.data.edit_bones["a"]
        arm.data.edit_bones["b"].use_connect = True
        bpy.ops.object.mode_set(mode="OBJECT")
        p = np.array(v)
        # a deliberate custom weight: on one side of the tube, b holds a flat 0.8 around the joint
        area = (np.abs(p[:, 0]) < 0.5) & (p[:, 2] > 0.05)
        custom = np.where(area, 0.8, 0.0)
        for name, val in (("a", 1 - custom), ("b", custom)):
            g = ob.vertex_groups.new(name=name)
            for i in np.flatnonzero(area):
                g.add([int(i)], float(val[i]), "REPLACE")
        set_group(ob, vh_marks.PROTECT, np.flatnonzero(area))
        before = read_weights([ob], ["a", "b"])
        if label == "painted":
            continue
        depth = {"held half way down": 0.5, "held right through": 1.0}.get(label, 0.0)
        s = ring_heat.Session([ob], arm, dict(resolution=128, protect=True, protect_depth=depth))
        if label == "without the hold":             # for comparison: patched on afterwards
            free = ring_heat.Session([ob], arm, dict(resolution=128, protect=False))
            w = free.weights()
            w[area] = before[area]
        else:
            w = s.weights()
            s.write(w)
        after = w if label == "without the hold" else read_weights([ob], ["a", "b"])
        rows[label] = dict(protected_points=int(area.sum()),
                           protected_max_change=float(np.abs(after[area] - before[area]).max()),
                           sum_error_max=float(np.abs(after.sum(1) - 1).max()), **border_steps(ob, after, area))
        top = (np.abs(p[:, 1]) < 1e-6) & (p[:, 2] > 0)
        order = np.argsort(p[top, 0])
        series.append((label, p[top, 0][order], after[top, 1][order], False))
        ob.data.calc_loop_triangles()
        tris = np.array([q.vertices[:] for q in ob.data.loop_triangles])
        keep = tris[(np.abs(p[:, 0])[tris] < 1.3).all(1)]
        used = np.unique(keep)
        remap = np.full(len(p), -1)
        remap[used] = np.arange(len(used))
        img = draw.render(p[used], remap[keep], draw.heat(after[used, 1]), "top", 380)
        draw.text(img, 4, 4, label)
        imgs.append(img)
    draw.png(os.path.join(PICS, "protect_tube.png"), draw.side_by_side(*imgs))
    draw.plot(os.path.join(PICS, "protect_tube_ramp.png"), series, "x along tube, painted side", "weight b",
              title="painted area between -0.5 and 0.5")
    return rows


def test_protect_shoulder():
    """Light biped: the artist gives the top of the left shoulder to the chest, then solves again."""
    from benchlib import cases as C, skeleton as SK
    rows = {}
    case = C.load("body_male_realistic")
    piece, bones = case["pieces"][0], case["bones"]
    names = [b["name"] for b in bones]
    head = np.array(next(b for b in bones if b["name"] == "DEF-upper_arm.L")["head"])
    chest = "DEF-spine.003"
    reset()
    arm = SK.build_armature(bones)
    ob = mesh("body", piece.co, piece.faces)
    p = piece.co
    s = ring_heat.Session([ob], arm, {})
    w = s.weights()
    s.write(w)
    order = [s.names.index(n) for n in names]
    w = w[:, order]
    area = (np.linalg.norm(p - head, axis=1) < 0.11) & (p[:, 2] > head[2])
    painted = w.copy()
    c = names.index(chest)
    painted[area] *= 0.5
    painted[area, c] += 0.5
    for i, n in enumerate(names):
        g = ob.vertex_groups[n]
        for v in np.flatnonzero(area):
            if painted[v, i] > 0:
                g.add([int(v)], float(painted[v, i]), "REPLACE")
            else:
                g.remove([int(v)])
    set_group(ob, vh_marks.PROTECT, np.flatnonzero(area))
    before = read_weights([ob], names)
    for label, depth in (("held in the solve", 0.0), ("held half way down", 0.5), ("patched afterwards", None)):
        s = ring_heat.Session([ob], arm, dict(protect=depth is not None, protect_depth=depth or 0.0))
        w2 = s.weights()[:, order]
        if depth is not None:
            s.write(s.weights())
            after = read_weights([ob], names)
        else:
            after = w2.copy()
            after[area] = before[area]
        rows[label] = dict(protected_points=int(area.sum()), protected_max_change=float(np.abs(after[area] - before[area]).max()),
                           **border_steps(ob, after, area))
    rows["painted change against the first solve"] = float(np.abs(before[area] - w[area]).sum(1).mean() / 2)
    return rows


for name, fn in (("web", test_web), ("fused_arm", test_fused_arm), ("closed_hand", test_closed_hand),
                 ("protect_tube", test_protect_tube), ("protect_shoulder", test_protect_shoulder)):
    if ONLY and name not in ONLY:
        continue
    try:
        OUT[name] = fn()
    except Exception:
        import traceback
        traceback.print_exc()
    print(name, json.dumps(OUT.get(name), default=float))
save_json("marks_%s.json" % ("_".join(ONLY) or "all"), OUT)
