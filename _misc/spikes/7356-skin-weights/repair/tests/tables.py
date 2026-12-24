# Issue #7356: print the tables of RESULT.md from results/*.json. Plain Python, reads only.
import json, os, sys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
load = lambda n: json.load(open(os.path.join(R, n)))

sh = load("shapes.json")
print("## shapes: unweighted share % at size 1 (none/scale/pieces/fill/all) | native fails at sizes | all at all sizes max")
for name, by in sh.items():
    one = by["1"]
    n = one["none"]["unweighted"]
    total = None
    cells = [str(one[v]["unweighted"]) for v in ("none", "scale", "pieces", "fill", "all")]
    fail = {s: by[s]["none"]["unweighted"] for s in by if by[s]["none"]["unweighted"]}
    allmax = max(by[s]["all"]["unweighted"] for s in by)
    var = max(by[s]["all"]["diff_to_all_size1"][0] for s in by)
    print(name, cells, fail, "all:", allmax, "all vs size1 max diff %.4f" % var,
          "scale-only:", {s: by[s]["scale"]["unweighted"] for s in by},
          "pieces-only:", {s: by[s]["pieces"]["unweighted"] for s in by},
          "t", max(by[s]["all"]["seconds"] for s in by))

import glob
for f in sorted(glob.glob(os.path.join(R, "real_*.json"))):
    d = json.load(open(f))
    print("\n##", os.path.basename(f))
    for label, by in d.items():
        for v, r in by.items():
            print("%-14s %-28s unw %5d | vs here %.4f/%.5f posed %s | vs own %.4f posed %s | vs same@1 %.4f | %.3fs k=%g %s" % (
                label, v, r["unweighted"], *r["diff_to_native_here"], r["posed_vs_native_here_pct"],
                r["diff_to_native_own_size"][0], r["posed_vs_native_own_size_pct"],
                r["diff_to_same_variant_size1"][0], r["seconds"], r["scale_factor"],
                "" if r["scene_left_as_found"] and r["modifier_ok"] and r["groups_ok"] else "SCENE-CHECK-FAILED"))
    flags = [r for by in d.values() for r in by.values()]
    print("checks ok:", all(r["scene_left_as_found"] and r["modifier_ok"] and r["groups_ok"] for r in flags),
          "plain==native:", all(by["none"].get("same_as_plain_operator", True) for by in d.values()))
