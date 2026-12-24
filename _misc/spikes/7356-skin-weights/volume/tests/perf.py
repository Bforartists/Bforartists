# What it is: cost and resolution study, and ways to make many bones affordable (issue #7356).
# Must never: save .blend files. Timings are only meaningful when nothing else is running.
# usage: perf.py res <subject> <resolution|0=auto> | perf.py solver <subject> | perf.py bones <subject>
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[sys.argv.index("--") + 1:]
from common import *
import characters

MODE, SUBJECT = ARGS[:2]
characters.SUBJECT = SUBJECT


def keep(res):
    k = ("seconds", "cube_size", "resolution", "resolution_info", "grid", "grid_cells", "cubes", "cubes_surface",
         "unknowns", "iterations_max", "stage_seconds", "peak_memory_mb", "points_without_weight",
         "cube_sum_error_max", "region_fraction", "bones", "points_from_nearest_cube", "cubes_unheated")
    out = {n: res[n] for n in k}
    out["bones_clamped"] = len(res["bones_clamped"])
    return out


meshes, arm = characters.load()
if MODE == "res":
    n = int(ARGS[2])
    extra = json.loads(ARGS[3]) if len(ARGS) > 3 else {}
    tag = ARGS[4] if len(ARGS) > 4 else ""
    before = volume_heat.peak_memory_mb()
    res = volume_heat.compute_weights(meshes, arm, {"resolution": n or None, "keep": True, "max_cubes": 3000000, "write": False, **extra})
    d = res.pop("_data")
    np.save(os.path.join(ROOT, "tmp", "res_%s_%d%s.npy" % (SUBJECT, n, tag)), d["weights"])
    out = dict(keep(res), memory_before_mb=before)
    out["leak"] = characters.leaks(d["weights"], d["points"], [(np.array(b.head_local), np.array(b.tail_local))
                                   for b in arm.data.bones], [b.name for b in arm.data.bones])
    save_json("res_%s_%d%s.json" % (SUBJECT, n, tag), out)
    print(json.dumps(out))

if MODE == "solver":
    base = {"keep": "field", "write": False}
    ref = volume_heat.compute_weights(meshes, arm, dict(base, tol=1e-6))
    rw, rf = ref["_data"]["weights"], ref["_data"]["field"]
    rows = []
    cases = [("default (multigrid, batch 16, tol 1e-4)", {}), ("batch 1", {"batch": 1}), ("batch 4", {"batch": 4}),
             ("batch 32", {"batch": 32}), ("batch all", {"batch": 1000}), ("threads 4", {"threads": 4}),
             ("threads 8", {"threads": 8}), ("threads 8 batch 4", {"threads": 8, "batch": 4}),
             ("tol 1e-3", {"tol": 1e-3}), ("tol 1e-2", {"tol": 1e-2}), ("coarse start", {"coarse_start": True}),
             ("jacobi", {"precond": "jacobi"}), ("jacobi coarse start", {"precond": "jacobi", "coarse_start": True}),
             ("region 1e-2", {"region": 1e-2}), ("region 1e-3", {"region": 1e-3})]
    if len(ARGS) > 2:                              # only the named group, next to the default
        cases = [c for c in cases if c[0].startswith("default") or c[0].startswith(ARGS[2])]
    for label, o in cases:
        res = volume_heat.compute_weights(meshes, arm, dict(base, **o))
        d = res["_data"]
        rows.append({"case": label, "solve_s": res["stage_seconds"]["solve"], "setup_s": res["stage_seconds"]["setup"],
                     "total_s": res["seconds"], "iterations_max": res["iterations_max"],
                     "region_fraction": res["region_fraction"], "cube_error_max": float(np.abs(d["field"] - rf).max()),
                     "weight_error_max": float(np.abs(d["weights"] - rw).max()),
                     "weight_error_mean": float(np.abs(d["weights"] - rw).sum(1).mean()),
                     "sum_error": res["cube_sum_error_max"], "cubes": res["cubes"], "bones": res["bones"]})
        print(rows[-1], flush=True)
        del d, res
        save_json("solver_%s%s.json" % (SUBJECT, "_" + ARGS[2] if len(ARGS) > 2 else ""), rows)

if MODE == "bones":
    # Same body, more bones: every bone cut into 1, 2 and 4 pieces.
    rows = []
    specs = [(b.name, np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones]
    for pieces in (1, 2, 4):
        cut = [("%s_%d" % (n, i), h + (t - h) * i / pieces, h + (t - h) * (i + 1) / pieces)
               for n, h, t in specs for i in range(pieces)]
        rig = armature([(n, tuple(h), tuple(t)) for n, h, t in cut], "cut%d" % pieces)
        res = volume_heat.compute_weights(meshes, rig, {"write": False})
        rows.append(keep(res))
        print(rows[-1], flush=True)
        save_json("bones_%s.json" % SUBJECT, rows)
