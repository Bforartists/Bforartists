# What it is: the ring on real test characters (issue #7356): today against the core and the ring at several
#   radii (volume kept, stretched edges, leaks), and the time of a ring drag. One character per process.
# Must never: save .blend files or run scripts stored in the test files.
# usage: real.py <case>
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "bench"))
from common import *
import draw
from benchlib import cases as C, skeleton as SK, poses as PS, metrics as M

CASE = sys.argv[sys.argv.index("--") + 1]
NODRAG = "nodrag" in sys.argv
PICS = os.path.join(ROOT, "pics")
POSES = {"biped": ["elbow90", "knee90", "fingers90"], "hand": ["fingers45", "fingers90", "only_index", "only_middle"]}
DRAG = {"biped": ["DEF-forearm.L", "DEF-shin.L", "DEF-f_index.02.L"],
        "hand": ["DEF-f_index.02.L", "DEF-f_index.01.L"]}
FACTORS = (0.25, 0.5, 2.0, 4.0)


def build(case):
    reset()
    arm = SK.build_armature(case["bones"])
    meshes = []
    for piece in case["pieces"]:
        me = bpy.data.meshes.new(piece.name)
        me.from_pydata(piece.co.tolist(), [], piece.faces)
        me.update()
        ob = bpy.data.objects.new(piece.name, me)
        bpy.context.scene.collection.objects.link(ob)
        meshes.append(ob)
    return arm, meshes


def main():
    case = C.load(CASE)
    arm, meshes = build(case)
    kind, bones, names = case["kind"], case["bones"], case["part_names"]
    pieces = case["pieces"]
    co = np.vstack([p.co for p in pieces])
    faces, base = [], 0
    for p in pieces:
        faces += [[i + base for i in f] for f in p.faces]
        base += len(p.co)
    home, allowed = np.concatenate([p.home for p in pieces]), np.vstack([p.allowed for p in pieces])
    tris = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)], np.int64)
    edges = C.edges_of(faces)
    height = case["height"]
    bone_names = [b["name"] for b in bones]
    segs = M.segments(co, tris, bones, names, home, kind)
    poses = PS.usable(PS.poses_for(kind), bones)
    chosen = [p for p in POSES.get(kind, []) if p in poses]

    def measure(w):
        vi, bi = np.nonzero(w > 0)
        sparse = (vi, bi, w[vi, bi].astype(np.float64))
        out = {}
        for name in chosen:
            ops = poses[name]
            posed = PS.skin(co, sparse, PS.transforms(bones, ops, 1.0))
            r = M.stretch_ratio(co, posed, edges, height)
            vol = M.volume_change(co, posed, segs, bones, ops)
            moving = r[np.abs(r - 1) > 0.02]
            out[name] = dict(worst_stretch=float(r.max()), stretch_p999=float(np.quantile(r, 0.999)),
                             squash_p001=float(np.quantile(r, 0.001)),
                             volume_mean_abs=float(np.mean([abs(v) for v in vol.values()])) if vol else None,
                             volume_worst=float(max(vol.values(), key=abs)) if vol else None,
                             edges_changed=int(len(moving)))
        wrong = M.wrong_part(w.astype(np.float32), bones, names, home, allowed, kind)[0]
        return dict(poses=out, unrelated={k: v["mean"] * 100 for k, v in wrong["pairs"].items()
                                          if k.startswith(("neighbour", "other_leg"))},
                    wrong_part_pct=wrong["mean"] * 100, without_weight=int((w.sum(1) < 0.5).sum()))

    out = {"case": CASE, "points": len(co), "bones": len(bones)}
    seconds = auto_weights(meshes, arm)
    today = normalised(read_weights(meshes, bone_names))
    out["today"] = dict(measure(today), seconds=seconds)
    # today's run parents the meshes and makes groups: start again from a clean scene
    arm, meshes = build(case)

    t = time.perf_counter()
    s = ring_heat.Session(meshes, arm, {})
    w = s.weights()
    s.write(w)
    # Blender lists the bones of the built armature in its own order; the measures need the case's order.
    perm = [s.names.index(n) for n in bone_names]
    out["session"] = dict(seconds=time.perf_counter() - t, stages=s.times, cubes=s.cubes.n, cube_mm=s.h * 1000,
                          joints=len(s.joints), field_mb=s.field.nbytes / 2**20,
                          wide_rings=int(len(s.released)))
    out["field_sum_error_max"] = float(np.abs(s.field[s.heated].sum(1) - 1).max())
    out["field_range"] = [float(s.field.min()), float(s.field.max())]
    out["core"] = measure(s.weights(s.w0)[:, perm])
    out["ring 1"] = measure(w[:, perm])
    base_radii, base_field = list(s.radii), s.field.copy()
    out["radius_m"] = {j["name"]: round(float(r), 4) for j, r in zip(s.joints, base_radii)
                       if j["name"] in DRAG.get(kind, [])}
    pics = {"1": w[:, perm]}
    for f in FACTORS:
        s.radii = [r * f for r in base_radii]
        t = time.perf_counter()
        s.resolve()
        wf = s.weights()
        out["ring %g" % f] = dict(measure(wf[:, perm]), seconds=time.perf_counter() - t)
        pics["%g" % f] = wf[:, perm]
    s.radii, s.field = list(base_radii), base_field.copy()
    s.resolve()
    base_field = s.field.copy()

    # ---- the drag ----
    out["drag"] = {}
    for bone in [] if NODRAG else DRAG.get(kind, []):
        j = next((i for i, jt in enumerate(s.joints) if jt["name"] == bone), None)
        if j is None:
            continue
        rows = {}
        for f in (0.5, 2.0):
            r = base_radii[j] * f
            # the honest answer: everything solved again
            s.radii, s.field = list(base_radii), base_field.copy()
            s.radii[j] = r
            t = time.perf_counter()
            s.resolve(warm=False)
            cold = time.perf_counter() - t
            truth = s.weights()
            truth_field = s.field.copy()
            s.field = base_field.copy()
            t = time.perf_counter()
            s.resolve()
            warm = time.perf_counter() - t
            warm_w = s.weights()
            s.radii, s.field = list(base_radii), base_field.copy()
            info = s.drag(bone, r)
            quick = s.weights()
            field_diff = np.abs(s.field - truth_field)[s.heated]
            diff = np.abs(quick - truth).sum(1) / 2
            rows[f] = dict(all_bones_cold_s=cold, all_bones_warm_s=warm, local=info,
                           warm_vs_cold_max=float(np.abs(warm_w - truth).max()),
                           local_vs_cold_max=float(diff.max()), field_diff_max=float(field_diff.max()), local_vs_cold_points_over_5pct=int((diff > 0.05).sum()),
                           changed_by_drag_points=int((np.abs(truth - w).sum(1) > 0.1).sum()))
            # the same drag again, everything cached: what a second mouse move costs
            info2 = s.drag(bone, r * 1.05)
            rows[f]["local_next_move"] = info2
        out["drag"][bone] = rows
        s.radii, s.field = list(base_radii), base_field.copy()
    # a coarse preview: the whole thing at twice the cube size (first drag after opening)
    if not NODRAG:
        arm2, meshes2 = build(case)
        t = time.perf_counter()
        c = ring_heat.Session(meshes2, arm2, dict(resolution=int(round(float(np.ptp(co, axis=0).max()) / (2 * s.h)))))
        cw = c.weights()
        diff = np.abs(cw - w).sum(1) / 2
        out["coarse"] = dict(seconds=time.perf_counter() - t, cubes=c.cubes.n, points_over_10pct=int((diff > 0.1).sum()),
        mean_difference=float(diff.mean()))
    save_json("real_%s%s.json" % (CASE, "_radii" if NODRAG else ""), out)
    for k, v in out.items():
        print(k, json.dumps(v, default=float)[:900])

    # ---- pictures: a bent elbow and knee at five ring sizes ----
    if kind == "biped":
        for pose, bone in (("elbow90", "DEF-forearm.L"), ("knee90", "DEF-shin.L")):
            joint = np.array(next(b for b in bones if b["name"] == bone)["head"])
            size = next(jt for jt in s.joints if jt["name"] == bone)["body"]
            keep = tris[(np.linalg.norm(co - joint, axis=1) < 6 * size)[tris].all(1)]
            used = np.unique(keep)
            remap = np.full(len(co), -1)
            remap[used] = np.arange(len(used))
            column = bone_names.index(bone)
            imgs = []
            for label, ww in [("ring %s x" % k, pics[k]) for k in ("0.25", "0.5", "1", "2", "4")] + [("today", today)]:
                vi, bi = np.nonzero(ww > 0)
                posed = PS.skin(co, (vi, bi, ww[vi, bi].astype(float)), PS.transforms(bones, poses[pose], 1.0))
                colour = draw.heat(ww[:, column])
                view = "top" if pose == "elbow90" else "side"
                img = draw.render(posed[used], remap[keep], colour[used], view, 360)
                draw.text(img, 4, 4, label)
                imgs.append(img)
            h = max(i.shape[0] for i in imgs)
            wmax = max(i.shape[1] for i in imgs)
            imgs = [np.pad(i, ((0, h - i.shape[0]), (0, wmax - i.shape[1]), (0, 0)), constant_values=255) for i in imgs]
            rows_img = [draw.side_by_side(*imgs[:3]), draw.side_by_side(*imgs[3:])]
            sheet = np.concatenate([rows_img[0], np.full((16, rows_img[0].shape[1], 3), 255, np.uint8), rows_img[1]])
            draw.png(os.path.join(PICS, "%s_%s_radii.png" % (CASE, pose)), sheet)


main()
