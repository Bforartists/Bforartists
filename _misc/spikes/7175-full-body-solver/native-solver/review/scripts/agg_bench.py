"""REVIEW: aggregate one or more timing runs (review/out/bench_<tag>). Per file: Python median of per-call medians, C++ median (replay_rv.exe CSV and dump.exe
binary, both 9 passes), ratio of medians, median of per-call ratios, ratio of means (what a frame pays), and the same on 'real work' calls only
(the solve moved the pose: more than 1 iteration and not a STOP_KEEP still-mouse call).  usage: python agg_bench.py <out.json> <tag...>"""
import sys, os, json, csv, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rnsd import read_dump
RV = os.environ["NS_WORK"] + "/review/out"; out = sys.argv[1]; tags = sys.argv[2:]; RES = {}
for tg in tags:
    D = f"{RV}/bench_{tg}"; files = sorted({f[:-8] for f in os.listdir(D) if f.endswith("_py.json")})
    for b in files:
        py = json.load(open(f"{D}/{b}_py.json"))["rows"]; pyt = np.array([r["py_us_median"] for r in py]); it_py = np.array([r["iters_replay"] for r in py])
        dm = read_dump(f"{D}/{b}_dump.bin"); ok = np.array([r["status"] == 0 for r in dm]); dmt = np.array([r["t_med"] for r in dm]); it_c = np.array([r["iters"] for r in dm])
        cpp = None
        if os.path.exists(f"{D}/{b}_cpp.csv"):
            rows = list(csv.DictReader(open(f"{D}/{b}_cpp.csv"))); cpp = np.array([float(r["cpp_us_median"]) for r in rows])
        real = ok & (it_py > 1) & (it_py == it_c)
        e = dict(calls=len(py), cpp_ok=int(ok.sum()), py_med_us=float(np.median(pyt[ok])), py_p95_us=float(np.percentile(pyt[ok], 95)), py_mean_us=float(np.mean(pyt[ok])),
                 dump_med_us=float(np.median(dmt[ok])), dump_mean_us=float(np.mean(dmt[ok])), dump_p95_us=float(np.percentile(dmt[ok], 95)),
                 replay_med_us=(float(np.median(cpp[ok])) if cpp is not None else None),
                 x_ratio_of_medians=float(np.median(pyt[ok]) / np.median(dmt[ok])), x_median_of_ratios=float(np.median(pyt[ok] / dmt[ok])), x_ratio_of_means=float(np.mean(pyt[ok]) / np.mean(dmt[ok])),
                 real_calls=int(real.sum()), real_py_med_us=float(np.median(pyt[real])) if real.any() else None, real_cpp_med_us=float(np.median(dmt[real])) if real.any() else None,
                 x_real_ratio_of_medians=float(np.median(pyt[real]) / np.median(dmt[real])) if real.any() else None,
                 trivial_calls=int((ok & (it_py <= 1)).sum()), trivial_py_med_us=float(np.median(pyt[ok & (it_py <= 1)])) if (ok & (it_py <= 1)).any() else None,
                 trivial_cpp_med_us=float(np.median(dmt[ok & (it_py <= 1)])) if (ok & (it_py <= 1)).any() else None,
                 py_us_per_iter=float(np.median(pyt[real] / it_py[real])) if real.any() else None, cpp_us_per_iter=float(np.median(dmt[real] / it_c[real])) if real.any() else None)
        for var in ("fast", "avx2"):
            if os.path.exists(f"{D}/{b}_{var}.bin"):
                fm = read_dump(f"{D}/{b}_{var}.bin"); ft = np.array([r["t_med"] for r in fm]); ok2 = ok & np.array([r["status"] == 0 for r in fm])
                e[var + "_med_us"] = float(np.median(ft[ok2])); e[var + "_mean_us"] = float(np.mean(ft[ok2])); e["x_" + var + "_ratio_of_means"] = float(np.mean(pyt[ok2]) / np.mean(ft[ok2]))
        RES.setdefault(b, {})[tg] = e
        print(tg, b, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in e.items()}, flush=True)
json.dump(RES, open(out, "w"), indent=1)
