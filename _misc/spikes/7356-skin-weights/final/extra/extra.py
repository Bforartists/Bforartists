# What it is: three cases the bench does not have (issue #7356): a thick sleeve joined to the skin only at its
#   upper end, pressed legs with the grid moved, two tubes pushed into each other at body scale.
# Must never: save .blend files or change anything in bench2.
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOP = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "methods"))
sys.path.insert(1, os.path.join(TOP, "repair", "methods"))
sys.path.insert(2, os.path.join(TOP, "bench"))
sys.path.insert(3, os.path.join(ROOT, "tests"))
import volume_weights, controls, native_repaired
import bpy, numpy as np
from mathutils import Matrix, Vector
from benchlib import cases as C, metrics as M
import worker_shim

SHIFTS = [(0, 0, 0), (0.25,) * 3, (0.5,) * 3, (0, 0.5, 0), (0, 0.25, 0.5)]
TURNS = [(7, (0, 0, 1)), (30, (1, 1, 1))]


def say(**k):
    print("R", json.dumps({a: (round(b, 4) if isinstance(b, float) else b) for a, b in k.items()}, default=float),
          flush=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def armature(bones):
    arm = bpy.data.armatures.new("Rig")
    ob = bpy.data.objects.new("Rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, parent in bones:
        e = arm.edit_bones.new(name)
        e.head, e.tail = head, tail
        if parent:
            e.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return ob


def run(how, meshes, arm, options=None):
    """how: today, repaired, ours. Returns (weights made to sum 1, bone names, reply)."""
    names = [b.name for b in arm.data.bones if b.use_deform]
    reply = {}
    if how == "today":
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    elif how == "repaired":
        reply = native_repaired.compute_weights(list(meshes), arm, {"centre": True})
    else:
        reply = volume_weights.compute_weights(list(meshes), arm, options)
    w = controls.read_groups(meshes, names).astype(np.float64)
    total = w.sum(1)
    return w / np.maximum(total, 1e-20)[:, None], names, dict(reply, no_weight=int((total < 1e-4).sum()))


def tube(x0, x1, y, radius, segments=20, rings=50):
    ang = np.arange(segments) * 2 * np.pi / segments
    v = [(x, y + radius * np.cos(t), radius * np.sin(t)) for x in np.linspace(x0, x1, rings + 1) for t in ang]
    f = [[r * segments + s, r * segments + (s + 1) % segments, (r + 1) * segments + (s + 1) % segments,
          (r + 1) * segments + s] for r in range(rings) for s in range(segments)]
    f += [list(range(segments))[::-1], [rings * segments + s for s in range(segments)]]
    return v, f


def outward(v, f):
    p = np.array(v, float)
    vol = sum(p[q[0]] @ np.cross(p[q[i]], p[q[i + 1]]) for q in f for i in range(1, len(q) - 1))
    return (v, [q[::-1] for q in f]) if vol < 0 else (v, f)


def turned(v, turn):
    if not turn:
        return v
    m = np.array(Matrix.Rotation(np.radians(turn[0]), 3, Vector(turn[1]).normalized()))
    return (np.array(v) @ m.T).tolist()


def variants():
    """(label, options of ours, turn)"""
    return [("shift %g %g %g" % s, dict(grid_offset=s), None) for s in SHIFTS] + \
           [("turn %d" % t[0], {}, t) for t in TURNS]


def tubes():
    """Upper arm sized tubes, 0.5 m long, radius 45 mm, pushed d mm into each other. Cube 5.5 mm as on an
    adult body (res), and the method's own choice (auto)."""
    r, length = 0.045, 0.5
    for d in (1, 2, 5):
        y = r - d / 2000
        for size in ("5.5 mm", "auto"):
            for how in ("today", "repaired", "ours"):
                if how != "ours" and size == "auto":
                    continue
                rows = []
                for label, opt, turn in variants():
                    if how != "ours" and label.startswith("shift") and label != "shift 0 0 0":
                        continue
                    reset()
                    a, b = tube(-length / 2, length / 2, -y, r), tube(-length / 2, length / 2, y, r)
                    n = len(a[0])
                    v = a[0] + b[0]
                    f = a[1] + [[i + n for i in q] for q in b[1]]
                    ob = mesh("m", turned(v, turn), f)
                    end = lambda x, yy: turned([(x, yy, 0)], turn)[0]
                    arm = armature([("root", end(-length / 2 - 0.1, 0), end(-length / 2 - 0.02, 0), None),
                                    ("a", end(-length * 0.45, -y), end(length * 0.45, -y), "root"),
                                    ("b", end(-length * 0.45, y), end(length * 0.45, y), "root")])
                    arm.data.bones["root"].use_deform = False
                    if size != "auto":
                        span = np.ptp(np.array(ob.data.vertices and [v_.co[:] for v_ in ob.data.vertices]), axis=0).max()
                        opt = dict(opt, resolution=float(span) / 0.0055)
                    w, names, reply = run(how, [ob], arm, opt)
                    own = np.r_[np.full(n, names.index("a")), np.full(n, names.index("b"))]
                    mine = w[np.arange(2 * n), own]
                    other = w[np.arange(2 * n), np.r_[np.full(n, names.index("b")), np.full(n, names.index("a"))]]
                    rows.append((100 * other.mean(), 100 * (other > 0.1).mean(), 100 * (mine < 0.5).mean(),
                                 reply["no_weight"]))
                    cross = (reply.get("crossing") or {}).get("places")
                g = np.array(rows)
                say(case="tubes pushed in", mm=d, cubes=size, method=how, runs=len(g), leak_mean=g[:, 0].mean(),
                    leak_worst=g[:, 0].max(), points_over_10pct_worst=g[:, 1].max(),
                    lost_own_bone_worst=g[:, 2].max(), no_weight=int(g[:, 3].max()), crossing_places=cross)


def sleeve_mesh(inner, outer, x0, x1, segments=20, rings=40):
    """Closed garment with thickness around the x axis; inner(x), outer(x) are radii."""
    xs = np.linspace(x0, x1, rings + 1)
    ang = np.arange(segments) * 2 * np.pi / segments
    v, f = [], []
    for rad in (outer, inner):
        v += [(x, rad(x) * np.cos(t), rad(x) * np.sin(t)) for x in xs for t in ang]
    m = segments * (rings + 1)
    for k in range(rings):
        for s in range(segments):
            p, q = k * segments + s, k * segments + (s + 1) % segments
            f.append([q, q + segments, p + segments, p])
            f.append([m + p, m + p + segments, m + q + segments, m + q])
    for s in range(segments):
        p, q = s, (s + 1) % segments
        f.append([p, q, m + q, m + p][::-1])
        p, q = p + rings * segments, q + rings * segments
        f.append([p, q, m + q, m + p])
    edges = {}
    for q in f:
        for i, j in zip(q, q[1:] + q[:1]):
            edges[(i, j)] = edges.get((i, j), 0) + 1
    assert all(c == 1 and (j, i) in edges for (i, j), c in edges.items())
    return outward(v, f)


def sleeve():
    """A jacket sleeve 8 mm thick on an arm (radius 40 mm, bones 0.3 m each). It cuts 2 mm into the skin at the
    upper end only; further down there is a gap. Also the same sleeve free all round."""
    r, L, thick = 0.040, 0.30, 0.008
    for gap in (2, 5, 10, 20):
        for kind in ("joined at the upper end", "free all round"):
            g = gap / 1000
            inner = (lambda x: r - 0.002 if x < -0.20 else r + g) if kind[0] == "j" else (lambda x: r + g)
            for how in ("today", "repaired", "ours", "ours, copy"):
                rows = []
                for label, opt, turn in variants():
                    if not how.startswith("ours") and label.startswith("shift") and label != "shift 0 0 0":
                        continue
                    reset()
                    sv, sf = outward(*tube(-L, L, 0, r, 20, 60))
                    cv, cf = sleeve_mesh(inner, lambda x: inner(max(x, -0.1999)) + thick, -0.24, 0.24)
                    skin = mesh("skin", turned(sv, turn), sf)
                    cloth = mesh("cloth", turned(cv, turn), cf)
                    end = lambda x: turned([(x, 0, 0)], turn)[0]
                    arm = armature([("a", end(-L), end(0), None), ("b", end(0), end(L), "a")])
                    o = dict(opt, clothes=["cloth"]) if how == "ours, copy" else opt
                    w, names, reply = run(how.split(",")[0], [skin, cloth], arm, o)
                    n = len(sv)
                    xs, xc = np.array(sv)[:, 0], np.array(cv)[:, 0]
                    b = w[:, names.index("b")]
                    far_s, far_c = b[:n][xs > 0.09].mean(), b[n:][xc > 0.09].mean()
                    far = b[n:][xc > 0.09]
                    rows.append((100 * far_c, 100 * far_s, 100 * (far < 0.5).mean(), reply["no_weight"]))
                h = np.array(rows)
                say(case="thick sleeve, " + kind, gap_mm=gap, method=how, runs=len(h),
                    forearm_on_lower_sleeve_mean=h[:, 0].mean(), forearm_on_lower_sleeve_worst=h[:, 0].min(),
                    forearm_on_skin_there=h[:, 1].mean(), lower_sleeve_points_lost_worst=h[:, 2].max(),
                    no_weight=int(h[:, 3].max()))


def legs():
    """The bench's pressed legs with the grid moved and the character turned."""
    case = C.load("female_legs_touch")
    bones, parts = case["bones"], case["part_names"]
    home = np.concatenate([p.home for p in case["pieces"]])
    allowed = np.vstack([p.allowed for p in case["pieces"]])
    order = [b["name"] for b in bones]
    for how in ("today", "repaired", "ours"):
        for label, opt, turn in variants():
            if how != "ours" and label.startswith("shift") and label != "shift 0 0 0":
                continue
            arm, meshes = worker_shim.scene(case)
            if turn:
                m = Matrix.Rotation(np.radians(turn[0]), 4, Vector(turn[1]).normalized())
                for ob in meshes:
                    ob.data.transform(m)
                    ob.data.update()
                arm.data.transform(m)
                bpy.context.view_layer.update()
            w, names, reply = run(how, meshes, arm, opt)
            w = w[:, [names.index(n) for n in order]].astype(np.float32)
            pairs = M.wrong_part(w, bones, parts, home, allowed, case["kind"])[0]["pairs"]
            leg = [pairs[k] for k in pairs if k.startswith("other_leg")]
            say(case="pressed legs", method=how, run=label, other_leg_pct=100 * max(p["mean"] for p in leg),
                no_weight=reply["no_weight"], crossing_places=(reply.get("crossing") or {}).get("places"))


for what in sys.argv[sys.argv.index("--") + 1:]:
    print("==", what, flush=True)
    globals()[what]()
