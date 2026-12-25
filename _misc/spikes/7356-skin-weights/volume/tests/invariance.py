# What it is: does Volume Weights give the same weights when the character is moved or scaled? (issue #7356)
# Must never: save .blend files.
# usage: invariance.py <subject> [volume|auto]
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[sys.argv.index("--") + 1:]
from common import *
import characters
from mathutils import Matrix, Vector

SUBJECT, METHOD = ARGS[0], (ARGS[1] if len(ARGS) > 1 else "volume")
characters.SUBJECT = SUBJECT


def case(move=(0, 0, 0), scale=1.0, how="data"):
    meshes, arm = characters.load()                # fresh, standing at the origin
    names = [b.name for b in arm.data.bones]
    m = Matrix.Translation(Vector(move)) @ Matrix.Scale(scale, 4)
    if how == "data":
        for ob in meshes:
            ob.data.transform(m)
        arm.data.transform(m)
    else:                                          # as an artist does: move the objects, do not apply
        for ob in meshes + [arm]:
            ob.matrix_world = m @ ob.matrix_world
    bpy.context.view_layer.update()
    if METHOD == "volume":
        res = volume_heat.compute_weights(meshes, arm, {"keep": True, "write": False})
        return res["_data"]["weights"], res["cube_size"] / scale, res["cubes"]
    auto_weights(meshes, arm)
    return normalised(read_weights(meshes, names)), 0, 0


ref, h, n = case()
rows = [{"case": "origin", "cube_size": h, "cubes": n}]
cases = [("moved %g m along %s" % (d, "xyz"[i]), dict(move=tuple(d if j == i else 0 for j in range(3))))
         for d in (8, 100) for i in range(3)]
cases += [("moved 8 m on all three", dict(move=(8, 8, 8))), ("moved 100 m on all three", dict(move=(100, 100, 100))),
          ("objects moved 100 m, not applied", dict(move=(100, 100, 100), how="object")),
          ("scaled 0.01", dict(scale=0.01)), ("scaled 100", dict(scale=100.0))]
for label, kw in cases:
    w, h2, n2 = case(**kw)
    d = np.abs(w - ref)
    rows.append({"case": label, "max_weight_difference": float(d.max()), "points_over_0.05": int((d.max(1) > 0.05).sum()),
                 "points_over_0.001": int((d.max(1) > 0.001).sum()), "points": len(w), "cubes": n2, "cube_size": h2})
    print(rows[-1], flush=True)
save_json("invariance_%s_%s.json" % (SUBJECT, METHOD), rows)
