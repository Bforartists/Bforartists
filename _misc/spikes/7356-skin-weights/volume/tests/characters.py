# What it is: the real test characters, one case per process: volume method or today's weights (issue #7356).
# Must never: save .blend files or run scripts stored in the test files.
# usage: characters.py <subject> <volume|auto|bones> [key=value options]
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import draw, metrics

ARGV = sys.argv[sys.argv.index("--") + 1:]
SUBJECT, METHOD = ARGV[:2]
OPTS = {}
for kv in (ARGV[2:] if __name__ == "__main__" else []):
    k, v = kv.split("=")
    try:
        OPTS[k] = json.loads(v)
    except ValueError:
        OPTS[k] = v
TAG = OPTS.pop("tag", METHOD)

# joint tests: label -> (bone to bend, degrees, world axis or "x" for the bone's own X)
BENDS = {
    "biped_light": {"elbow": ("DEF-forearm.L", -90, (0, 0, 1)), "knee": ("DEF-shin.L", 90, (1, 0, 0))},
    "biped_heavy": {"elbow": ("DEF-forearm.L", -90, (0, 0, 1)), "knee": ("DEF-shin.L", 90, (1, 0, 0))},
    "quad_dog": {"front_knee": ("DEF-front_shin.L", -60, (1, 0, 0)), "hock": ("DEF-shin.L", 60, (1, 0, 0))},
    "hand_realistic": {"knuckle": ("DEF-f_index.01.L", 70, "x"), "mid_joint": ("DEF-f_index.02.L", 80, "x")},
    "head_stylized": {"neck": ("DEF-spine.006", 30, (1, 0, 0))},
}


def load():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SPLIT, "rigs", "rigify__%s.blend" % SUBJECT),
                             load_ui=False, use_scripts=False)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith("RIG "))
    meshes = sorted((o for o in bpy.data.objects if o.type == "MESH" and o.parent == rig and len(o.vertex_groups)
                     and o.name.startswith("RGF")), key=lambda o: -len(o.data.vertices))
    mw = rig.matrix_world.copy()
    deform = {b.name for b in rig.data.bones if b.use_deform}
    specs = []
    for b in rig.data.bones:
        if b.name not in deform:
            continue
        p, parent = b.parent, None
        while p and parent is None:
            twin = "DEF-" + p.name[4:] if p.name[:4] in ("ORG-", "MCH-") else p.name
            if twin in deform and twin != b.name:
                parent = twin
            p = p.parent
        specs.append((b.name, mw @ b.head_local, mw @ b.tail_local, mw.to_3x3() @ b.z_axis, parent))
    strip(meshes)
    # Stand the character at the origin, applied to the data: the split files park them 8 to 14 m away,
    # where today's automatic weights are wrong without saying so, so a comparison there is not fair.
    from mathutils import Matrix, Vector
    corners = np.array([(m.matrix_world @ v.co)[:] for m in meshes for v in m.data.vertices])
    lo, hi = corners.min(0), corners.max(0)
    shift = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    for m in meshes:
        if m.data.shape_keys:
            m.shape_key_clear()
        m.data.transform(Matrix.Translation(shift) @ m.matrix_world)
        m.matrix_world = Matrix.Identity(4)
    specs = [(n, h + shift, t + shift, z, p) for n, h, t, z, p in specs]
    arm = bpy.data.armatures.new("deform")
    ob = bpy.data.objects.new("deform", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, z, _ in specs:
        e = arm.edit_bones.new(name)
        e.head, e.tail = head, tail
        e.align_roll(z)
    for name, _, _, _, parent in specs:
        if parent:
            arm.edit_bones[name].parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in list(bpy.data.objects):
        if o != ob and o not in meshes:
            bpy.data.objects.remove(o)
    for m in meshes:
        m.hide_set(False)
    bpy.context.view_layer.update()
    return meshes, ob


def geometry(meshes):
    p, t, base = [], [], 0
    for ob in meshes:
        m = np.array(ob.matrix_world)
        co = np.array([v.co[:] for v in ob.data.vertices])
        p.append(co @ m[:3, :3].T + m[:3, 3])
        ob.data.calc_loop_triangles()
        t += [[i + base for i in tri.vertices] for tri in ob.data.loop_triangles]
        base += len(co)
    return np.concatenate(p), np.array(t)


def seg_distance(points, a, b):
    d = b - a
    t = np.clip((points - a) @ d / (d @ d), 0, 1)
    return np.linalg.norm(points - a - t[:, None] * d, axis=1)


def groups(names):
    """Parts that must not share weights: label -> (bone indices of the part, bone indices used to label points)."""
    fingers, legs = {}, {}
    for i, n in enumerate(names):
        m = re.match(r"DEF-(f_index|f_middle|f_ring|f_pinky|thumb)\.(\d\d)\.([LR])", n)
        if m:
            part = fingers.setdefault(m.group(1) + "." + m.group(3), ([], []))
            part[0].append(i)
            if m.group(2) != "01":
                part[1].append(i)
        m = re.match(r"DEF-(front_thigh|front_shin|front_foot|front_toe|thigh|shin|foot|toe|r_toe)\.([LR])", n)
        if m:
            front = "front_" if m.group(1).startswith("front") else ""
            part = legs.setdefault(front + "leg." + m.group(2), ([], []))
            part[0].append(i)
            if "shin" in n or "thigh" in n:
                part[1].append(i)
    return fingers, legs


def leaks(w, points, segments, names):
    fingers, legs = groups(names)
    d = np.stack([seg_distance(points, a, b) for a, b in segments], 1)
    nearest = d.argmin(1)
    out = {}
    for kind, parts in (("finger", fingers), ("leg", legs)):
        vals = []
        for label, (bones, seeds) in parts.items():
            sel = np.isin(nearest, seeds)
            # neighbours: the other fingers of the same hand, or the other leg of the same pair
            if kind == "finger":
                others = [i for o, (bb, _) in parts.items() if o != label and o[-1] == label[-1] for i in bb]
            else:
                other = label[:-1] + ("R" if label[-1] == "L" else "L")
                others = parts.get(other, ([], []))[0]
            if sel.any() and others:
                vals.append(w[np.ix_(sel, others)].sum(1))
        if vals:
            v = np.concatenate(vals)
            out[kind] = {"points": len(v), "mean": float(v.mean()), "max": float(v.max()),
                         "over_10pc": float((v > 0.1).mean())}
    return out


def main():
    meshes, arm = load()
    names = [b.name for b in arm.data.bones]
    points, tris = geometry(meshes)
    if METHOD == "bones":
        print(len(names), names)
        return
    out = {"placed": "at the origin, bounding box centred in X and Y, on Z = 0, applied to the data",
           "subject": SUBJECT, "method": METHOD, "options": OPTS, "points": len(points), "bones": len(names),
           "objects": len(meshes), "memory_before_mb": volume_heat.peak_memory_mb()}
    if METHOD == "volume":
        res = volume_heat.compute_weights(meshes, arm, dict(OPTS, keep=True))
        d = res.pop("_data")
        w = d["weights"]
        res["iterations"] = {"max": res["iterations_max"], "mean": float(np.mean(list(res["iterations"].values())))}
        out.update(res)
        np.savez_compressed(os.path.join(ROOT, "tmp", "w_%s_%s.npz" % (SUBJECT, TAG)), w=w, raw=d["raw"])
    else:
        out["seconds"] = auto_weights(meshes, arm)
        w = read_weights(meshes, names)
        out["points_without_weight"] = int((w.sum(1) < 1e-6).sum())
        out["without_weight_by_object"] = {m.name: int((read_weights([m], names).sum(1) < 1e-6).sum()) for m in meshes}
        w = normalised(w)
        np.savez_compressed(os.path.join(ROOT, "tmp", "w_%s_%s.npz" % (SUBJECT, TAG)), w=w)
    out["peak_memory_mb"] = volume_heat.peak_memory_mb()
    segments = [(np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones]
    out["leak"] = leaks(w, points, segments, names)
    out["influences_mean"] = float((w > 0).sum(1).mean())

    edges = metrics.edges_of(meshes)
    body_tris = tris[(tris < len(meshes[0].data.vertices)).all(1)]
    rest = np.concatenate([metrics.evaluated(m) for m in meshes])
    pics = os.path.join(ROOT, "pics")
    view = "front" if SUBJECT != "quad_dog" else "side"
    draw.png(os.path.join(ROOT, "tmp", "c_%s_%s.png" % (SUBJECT, TAG)),
             draw.render(points, tris, draw.bone_colours(w), view, 520))
    fingers, _ = groups(names)
    if "f_middle.L" in fingers:
        t = w[:, fingers["f_middle.L"][0]].sum(1)
        draw.png(os.path.join(ROOT, "tmp", "f_%s_%s.png" % (SUBJECT, TAG)),
                 draw.render(points, tris, draw.heat(t), "front", 620))
    out["bends"] = {}
    for label, (bone, deg, axis) in BENDS.get(SUBJECT, {}).items():
        if bone not in names:
            out["bends"][label] = "bone missing: " + bone
            continue
        b = arm.data.bones[bone]
        metrics.bend(arm, bone, deg, tuple(b.x_axis) if axis == "x" else axis)
        posed = np.concatenate([metrics.evaluated(m) for m in meshes])
        joint = np.array(b.head_local)
        radius = max(b.length, 0.02) * 0.6
        near = np.linalg.norm(rest - joint, axis=1) < radius
        r = metrics.stretch(rest, posed, edges, near)
        r["volume_kept_whole_mesh"] = metrics.volume(posed, body_tris) / metrics.volume(rest, body_tris)
        r["volume_change_litres"] = (metrics.volume(posed, body_tris) - metrics.volume(rest, body_tris)) * 1000
        out["bends"][label] = r
        side = {"elbow": "top", "knuckle": "side", "mid_joint": "side"}.get(label, "side")
        local = np.linalg.norm(posed - joint, axis=1) < radius * 3.0
        keep = local[tris].any(1)
        used = np.unique(tris[keep])
        remap = np.full(len(posed), -1); remap[used] = np.arange(len(used))
        draw.png(os.path.join(ROOT, "tmp", "b_%s_%s_%s.png" % (SUBJECT, label, TAG)),
                 draw.render(posed[used], remap[tris[keep]], draw.bone_colours(w)[used] * 0 + 200, side, 320))
        metrics.reset_pose(arm)
    save_json("char_%s_%s.json" % (SUBJECT, TAG), out)
    print(json.dumps({k: v for k, v in out.items() if k not in ("bones_partly_outside",)}, default=float))


if __name__ == "__main__":
    main()
