# Issue #7356: every repair alone and all together, on the reproductions and on real characters.
# Must never: save or modify any test file.
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Matrix
import shapes
import native_repaired as nr
from measure_lib import posed_diff, joint_list

SIZES = [1, 0.001, 0.01, 0.1, 10, 100, 1000]
OFF = dict(scale=False, centre=False, pieces=False, fill=False)
VARIANTS = {"none": OFF, "scale": dict(OFF, scale=True), "centre": dict(OFF, centre=True),
            "pieces": dict(OFF, pieces="on_failure"), "fill": dict(OFF, fill=True), "all": {}}
EXTRA = {"all, every piece alone": dict(pieces="always"), "all, unit size": dict(scale_mode="unit"),
         "all + centre": dict(centre=True)}


def snapshot(objs, arm):
    return (len(bpy.data.objects), len(bpy.data.meshes),
            [(o.name, o.parent, tuple(map(tuple, o.matrix_world)), len(o.data.vertices),
              tuple(o.data.vertices[0].co), o.select_get()) for o in objs],
            tuple(map(tuple, arm.matrix_world)), bpy.context.view_layer.objects.active)


def run(objs, arm, opt):
    """Run the method, read the result, check the caller's scene, undo."""
    names = deform_names(arm)
    before = snapshot(objs, arm)
    res = nr.compute_weights(list(objs), arm, opt)
    res["scene_left_as_found"] = snapshot(objs, arm) == before
    res["modifier_ok"] = all(o.modifiers[-1].type == "ARMATURE" and o.modifiers[-1].object == arm
                             and o.modifiers[-1].use_vertex_groups and not o.modifiers[-1].use_bone_envelopes
                             for o in objs)
    res["groups_ok"] = all(sorted(g.name for g in o.vertex_groups) == sorted(names) for o in objs)
    W = [read_weights(o, names) for o in objs]
    for o in objs:
        o.vertex_groups.clear()
        o.modifiers.clear()
    return np.vstack(W), res


def summary(W, res):
    keys = ["seconds", "scale_factor", "centred", "pieces", "pieces_resolved", "triangles_dropped",
            "unweighted_first", "points_filled", "points_from_nearest_bone", "repairs",
            "scene_left_as_found", "modifier_ok", "groups_ok", "ok"]
    r = {k: res[k] for k in keys}
    r["seconds"] = round(r["seconds"], 3)
    r["unweighted"] = unweighted(W)
    return r


def do_shapes():
    out = {}
    for name in shapes.CASES:
        ref = None
        for s in SIZES:
            for v, opt in VARIANTS.items():
                if s != 1 and v in ("centre", "fill"):
                    continue
                clear()
                m, a = shapes.build(name, s)
                W, res = run([m], a, opt)
                r = summary(W, res)
                if v == "none":
                    native_here = W
                if s == 1 and v == "all":
                    ref = W
                r["diff_to_native"] = diff(W, native_here)
                out.setdefault(name, {}).setdefault(str(s), {})[v] = r
                print("@@S", name, s, v, r["unweighted"], "%.4f" % r["diff_to_native"][0], flush=True)
            out[name][str(s)]["all"]["diff_to_all_size1"] = diff(W, ref)
    save_json("shapes.json", out)


def do_real(subject, join):
    setups = [("size %g" % s, s, (0, 0, 0)) for s in SIZES] + [("moved 10 m up", 1, (0, 0, 10))]
    out, firsts, W1 = {}, {}, None
    for label, s, off in setups:
        for v, opt in list(VARIANTS.items()) + list(EXTRA.items()):
            if v == "all, every piece alone" and label not in ("size 1", "size 0.001"):
                continue
            if v == "all, unit size" and label not in ("size 1", "size 0.1", "size 1000"):
                continue
            objs, arm = load_subject(subject, join)
            move = Matrix.Translation(off) @ Matrix.Scale(s, 4)
            for o in objs + [arm]:
                o.matrix_world = move @ o.matrix_world
            bpy.context.view_layer.update()
            W, res = run(objs, arm, opt)
            r = summary(W, res)
            if v == "none":
                Wn = W
                Wp, _ = native(objs, arm)
                r["same_as_plain_operator"] = bool(np.array_equal(np.vstack(Wp), W))
                if label == "size 1":
                    W1 = W
            pts = np.vstack([[(o.matrix_world @ x.co)[:] for x in o.data.vertices] for o in objs])
            joints = joint_list(subject, arm)
            firsts.setdefault(v, W)
            r["diff_to_same_variant_size1"] = diff(W, firsts[v])
            r["diff_to_native_here"] = diff(W, Wn)
            r["diff_to_native_own_size"] = diff(W, W1)
            r["posed_vs_native_here_pct"] = posed_diff(pts, W, Wn, arm, joints)
            r["posed_vs_native_own_size_pct"] = posed_diff(pts, W, W1, arm, joints)
            r["joints"] = joints
            out.setdefault(label, {})[v] = r
            print("@@C", subject, "join" if join else "sep", label, v, r["unweighted"],
                  "%.4f" % r["diff_to_native_here"][0], "%.4f" % r["diff_to_native_own_size"][0],
                  r["posed_vs_native_own_size_pct"], r["seconds"], r["scale_factor"], flush=True)
    save_json("real_%s%s.json" % (subject, "_joined" if join else ""), out)


what = sys.argv[sys.argv.index("--") + 1:]
if what[0] == "shapes":
    do_shapes()
else:
    do_real(what[1], "--join" in what)
