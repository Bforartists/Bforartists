# What it is: prints the comparison tables of the record from the JSON results (issue #7356). System Python.
# Must never: write anything outside this folder.
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH = os.path.join(ROOT, "..", "bench", "results")
R = os.path.join(ROOT, "results")


def load(*p):
    path = os.path.join(*p)
    return json.load(open(path)) if os.path.exists(path) else None


def row(d):
    if not d or d.get("status") != "measured":
        return None
    return {"nw": d["static"]["points_without_weight"], "wrong": None if d["wrong_part"]["mean"] is None else 100 * d["wrong_part"]["mean"],
            "follow": d["limbs"]["follow_median"], "s99": d["pose_summary"]["stretch_p99"],
            "vol": d["pose_summary"]["segment_volume_change_pct_mean_abs"],
            "sx": d["pose_summary"]["new_self_intersections_total"], "sec": d["seconds"],
            "mem": d.get("method_peak_memory_mb"), "points": d["points"], "bones": d["bones"],
            "problems": d.get("contract_problems")}


def bench():
    names = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, "bench_copy", "results", "volume_heat"))
                   if f.endswith(".json"))
    print("| case | points / bones | no weight | wrong part % | limb follows | stretch p99 | volume change % |"
          " new self hits | seconds | peak MB |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    bad = []
    for n in names:
        a = row(load(BENCH, "native_auto", n + ".json"))
        v = row(load(ROOT, "bench_copy", "results", "volume_heat", n + ".json"))
        c = row(load(ROOT, "bench_copy2", "results", "volume_heat", n + ".json"))

        def cell(key, fmt):
            return " / ".join("-" if m is None or m[key] is None else fmt % m[key] for m in (a, v, c))
        base = v or a
        print("| %s | %d / %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            n, base["points"], base["bones"], cell("nw", "%d"), cell("wrong", "%.2f"), cell("follow", "%.2f"),
            cell("s99", "%.2f"), cell("vol", "%.1f"), cell("sx", "%d"), cell("sec", "%.2f"), cell("mem", "%.0f")))
        for label, m in (("volume", v), ("centre", c)):
            if m is None:
                bad.append("%s %s not measured" % (n, label))
            elif m["problems"]:
                bad.append("%s %s: %s" % (n, label, m["problems"]))
    print("\nproblems:", bad)


def chars():
    for s in ("hand_realistic", "biped_light", "biped_heavy", "quad_dog", "head_stylized"):
        for t in ("auto", "volume", "sharp2", "centre"):
            d = load(R, "char_%s_%s.json" % (s, t))
            if not d:
                continue
            print(s, t, "sec %.3f nw %d" % (d["seconds"], d["points_without_weight"]),
                  {k: "%.2f%% / max %.2f / %.1f%% of points >0.1" % (100 * v["mean"], v["max"], 100 * v["over_10pc"])
                   for k, v in d["leak"].items()})
            for k, v in d["bends"].items():
                print("     %-10s edge med %.3f p95 %.3f max %.2f volume change %+.3f l" % (
                    k, v["worst_edge_median"], v["worst_edge_p95"], v["worst_edge_max"], v["volume_change_litres"]))


def res():
    import numpy as np
    for s, ref, ns in (("hand_realistic", 256, (0, 64, 96, 128, 192, 256)), ("biped_light", 256, (0, 128, 192, 256))):
        r = np.load(os.path.join(ROOT, "tmp", "res_%s_%d.npy" % (s, ref)))
        for n in ns:
            d = load(R, "res_%s_%d.json" % (s, n))
            diff = np.abs(np.load(os.path.join(ROOT, "tmp", "res_%s_%d.npy" % (s, n))) - r)
            print(s, "auto" if not n else n, d["resolution"], "%.2f mm" % (1000 * d["cube_size"]), d["cubes"],
                  "%.2f s" % d["seconds"], "%.0f MB (+%.0f)" % (d["peak_memory_mb"], d["peak_memory_mb"] - d["memory_before_mb"]),
                  "diff vs %d: max %.3f, mean sum %.3f" % (ref, diff.max(), diff.sum(1).mean()))
    for n in ("192", "256", "320", "420", "520", "320_centre", "420_centre"):
        d = load(R, "res_biped_heavy_%s.json" % n)
        st = d["stage_seconds"]
        print("heavy", n, "%.2f mm" % (1000 * d["cube_size"]), d["cubes"], "%.1f s" % d["seconds"],
              "fill %.1f solve %.1f setup %.1f" % (st["fill"], st["solve"], st["setup"]), "%.0f MB" % d["peak_memory_mb"],
              "finger %.2f%%/%.1f%%" % (100 * d["leak"]["finger"]["mean"], 100 * d["leak"]["finger"]["over_10pc"]),
              "leg %.2f%%" % (100 * d["leak"]["leg"]["mean"]), "nearest", d["points_from_nearest_cube"])


def other():
    for s in ("biped_heavy", "biped_light"):
        for r in load(R, "solver_%s.json" % s):
            print(s, "| %s | %.1f | %.1f | %d | %.4f | %.4f |" % (r["case"], r["solve_s"], r["total_s"],
                  r["iterations_max"], r["cube_error_max"], r["sum_error"]))
    for r in load(R, "bones_biped_light.json"):
        print("bones", r["bones"], r["cubes"], r["seconds"], r["stage_seconds"]["solve"], r["peak_memory_mb"])
    for f in sorted(os.listdir(R)):
        if f.startswith("invariance") and "before" not in f:
            print(f)
            for r in load(R, f)[1:]:
                print("   %-34s max %.5f >0.05 %d/%d" % (r["case"], r["max_weight_difference"], r["points_over_0.05"], r["points"]))


for name in sys.argv[1:] or ("bench", "chars", "res", "other"):
    print("#####", name)
    globals()[name]()
