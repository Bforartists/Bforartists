"""Step 4 + 5 tables from out/bench: verification (C++ vs recorded Python result) and timing (Python+numpy vs C++ double vs C++ float), spread over repeats."""
import json, csv, sys, os, numpy as np
B = os.environ["NS_WORK"] + "/out/bench"
RIGS = ["plain", "rigify", "tentacle"]; KINDS = ["drag", "hold", "holdfine", "extra"]; REPS = [1, 2, 3]
def load_csv(p):
    rows = list(csv.DictReader(open(p)))
    return rows
def arr(rows, k): return np.array([float(r[k]) for r in rows])
out = dict(verify={}, timing={}); md = []
md.append("### Verification: C++ (double) against the recorded Python result, every instance\n")
md.append("| rig | kind | instances | max position diff mm | 99th pct mm | max rotation diff deg | instances over 0.01 mm / 0.01 deg | iteration count differs | of which pose differs more than 0.01 mm |\n|---|---|---|---|---|---|---|---|---|")
for k in RIGS:
    for w in KINDS:
        p = f"{B}/{k}_{w}_r1_cpp.csv"
        if not os.path.exists(p): continue
        rows = load_csv(p); pos = arr(rows, "max_pos_mm"); rot = arr(rows, "max_rot_deg"); itd = np.array([r["iters_py"] != r["iters_cpp"] for r in rows])
        over = int(((pos > 0.01) | (rot > 0.01)).sum()); badit = int((itd & ((pos > 0.01) | (rot > 0.01))).sum())
        out["verify"][f"{k}_{w}"] = dict(n=len(rows), max_pos_mm=float(pos.max()), p99_pos_mm=float(np.percentile(pos, 99)), max_rot_deg=float(rot.max()), over=over, iters_differ=int(itd.sum()), iters_differ_and_over=badit)
        md.append(f"| {k} | {w} | {len(rows)} | {pos.max():.2e} | {np.percentile(pos,99):.2e} | {rot.max():.2e} | {over} | {int(itd.sum())} | {badit} |")
md.append("\n### Python replay (outside Bforartists, from the neutral arrays only) against the result recorded inside Bforartists\n")
md.append("| rig | kind | instances | max position diff mm | max rotation diff deg | iteration count differs |\n|---|---|---|---|---|---|")
for k in RIGS:
    for w in KINDS:
        p = f"{B}/{k}_{w}_r1_py.json"
        if not os.path.exists(p): continue
        J = json.load(open(p)); R = J["rows"]
        md.append(f"| {k} | {w} | {len(R)} | {max(r['pos_mm'] for r in R):.2e} | {max(r['rot_deg'] for r in R):.2e} | {sum(r['iters_rec']!=r['iters_replay'] for r in R)} |")
md.append("\n### Timing per inner solve call (PuppetSolver.solve), microseconds, single thread. Median and 95th percentile over the calls; spread = min..max over repeats\n")
md.append("| rig | kind | calls | Python+numpy median | Python p95 | C++ double median | C++ double p95 | C++ float median | speed-up (median, double) | speed-up range | speed-up p95/p95 | speed-up float |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
for k in RIGS:
    for w in KINDS:
        per = []
        for r in REPS:
            pp_, pc_, pf_ = f"{B}/{k}_{w}_r{r}_py.json", f"{B}/{k}_{w}_r{r}_cpp.csv", f"{B}/{k}_{w}_r{r}_cppf.csv"
            if not (os.path.exists(pp_) and os.path.exists(pc_) and os.path.exists(pf_)): continue
            py = np.array([x["py_us_median"] for x in json.load(open(pp_))["rows"]]); c = arr(load_csv(pc_), "cpp_us_median"); f = arr(load_csv(pf_), "cpp_us_median")
            per.append(dict(py_med=np.median(py), py_p95=np.percentile(py, 95), c_med=np.median(c), c_p95=np.percentile(c, 95), f_med=np.median(f), f_p95=np.percentile(f, 95), n=len(py)))
        if not per: continue
        g = lambda key: [x[key] for x in per]
        sp = [x["py_med"] / x["c_med"] for x in per]; sp95 = [x["py_p95"] / x["c_p95"] for x in per]; spf = [x["f_med"] and x["py_med"] / x["f_med"] for x in per]
        out["timing"][f"{k}_{w}"] = dict(repeats=len(per), n=per[0]["n"], **{key: g(key) for key in per[0] if key != "n"}, speedup_median=sp, speedup_p95=sp95, speedup_float=spf)
        rng = lambda v: f"{np.median(v):.0f} ({min(v):.0f}..{max(v):.0f})"
        md.append(f"| {k} | {w} | {per[0]['n']} | {rng(g('py_med'))} | {rng(g('py_p95'))} | {rng(g('c_med'))} | {rng(g('c_p95'))} | {rng(g('f_med'))} | **{np.median(sp):.1f}x** | {min(sp):.1f}..{max(sp):.1f} | {np.median(sp95):.1f}x | {np.median(spf):.1f}x |")
# matched subset: same iteration count and rejections in C++ and Python
md.append("\n### Same work only: calls where C++ and Python did the same number of iterations and rejected steps (repeat 1)\n")
md.append("| rig | kind | matched calls | Python median us | C++ median us | speed-up |\n|---|---|---|---|---|---|")
for k in RIGS:
    for w in KINDS:
        pp_, pc_ = f"{B}/{k}_{w}_r1_py.json", f"{B}/{k}_{w}_r1_cpp.csv"
        if not (os.path.exists(pp_) and os.path.exists(pc_)): continue
        py = json.load(open(pp_))["rows"]; cr = load_csv(pc_)
        m = [i for i, r in enumerate(cr) if r["iters_py"] == r["iters_cpp"] and r["rej_py"] == r["rej_cpp"]]
        a = np.median([py[i]["py_us_median"] for i in m]); b = np.median([float(cr[i]["cpp_us_median"]) for i in m])
        out["timing"][f"{k}_{w}"]["matched"] = dict(n=len(m), py=float(a), cpp=float(b), speedup=float(a / b))
        md.append(f"| {k} | {w} | {len(m)} of {len(cr)} | {a:.0f} | {b:.0f} | {a/b:.1f}x |")

md.append("\n### Same Python solve call, inside Bforartists (when recorded) against outside (replay, Bforartists' own Python): mean microseconds per call\n")
md.append("| rig | kind | inside Bforartists (recording run) | outside (replay, repeat 1) | ratio |\n|---|---|---|---|---|")
for k in RIGS:
    for w in KINDS:
        p = f"{B}/{k}_{w}_r1_py.json"
        if not os.path.exists(p): continue
        R = json.load(open(p))["rows"]; a = np.mean([x["rec_solve_us"] for x in R]); b = np.mean([x["py_us_median"] for x in R]); md.append(f"| {k} | {w} | {a:.0f} | {b:.0f} | {a/b:.2f} |")
md.append("\n### C++ with float: difference to the recorded Python (double) result, repeat 1\n")
md.append("| rig | kind | max position diff mm | median position diff mm | max rotation diff deg | iteration count differs |\n|---|---|---|---|---|---|")
for k in RIGS:
    for w in KINDS:
        p = f"{B}/{k}_{w}_r1_cppf.csv"
        if not os.path.exists(p): continue
        rows = load_csv(p); pos = arr(rows, "max_pos_mm"); rot = arr(rows, "max_rot_deg"); md.append(f"| {k} | {w} | {pos.max():.3g} | {np.median(pos):.3g} | {rot.max():.3g} | {sum(r['iters_py']!=r['iters_cpp'] for r in rows)} of {len(rows)} |")
open(os.environ["NS_WORK"] + "/out/bench_summary.md", "w").write("\n".join(md)); json.dump(out, open(os.environ["NS_WORK"] + "/out/bench_summary.json", "w"), indent=1)
print("\n".join(md))
