"""V52: summarise feel / long runs: python sum52.py <outdir> [<outdir> ...]  (reads raw_*.npz and rv51_*_feel*.json)"""
import sys, glob, json, numpy as np
def pc(v, q): return float(np.percentile(v, q)) if len(v) else 0.0
for od in sys.argv[1:]:
    rows = []
    for f in glob.glob(od + "/rv51_*.json"):
        d = json.load(open(f)); rows += d.get("feel", [])
    raw = {}
    for f in glob.glob(od + "/raw_*.npz"):
        z = np.load(f)
        for k in z.files:
            key, fld = k.split("##"); raw.setdefault(key, {})[fld] = z[k]
    print("==", od, "runs", len(rows), "raw", len(raw))
    by = {}
    for r in rows: by.setdefault(r["path"], []).append(r)
    for pth, rs in sorted(by.items()):
        npop = sum(r["n_pops"] for r in rs); runs = sum(1 for r in rs if r["n_pops"])
        worst = max(rs, key=lambda r: max([p["jump_mm"] for p in r["pops"]] or [0]))
        wp = max([p["jump_mm"] for p in worst["pops"]] or [0])
        wd = max([p["deg"] for r in rs for p in r["pops"]] or [0])
        rev = [x["rig_mm"] for r in rs for x in r["return_err"]]
        print("  %-8s runs %2d  runs with pop %2d  pops %4d  worst pop jump %.1f mm (%s) deg %.1f | revisits %d >2mm of %d, worst %.1f | step ms med %.1f p95 %.1f max %.0f | gap max %.2f slip max %.2f" % (
            pth, len(rs), runs, npop, wp, worst["case"][:22], wd, sum(1 for x in rev if x > 2), len(rev), max(rev or [0]),
            np.median([r["step_ms"]["median"] for r in rs]), np.median([r["step_ms"]["p95"] for r in rs]), max(r["step_ms"]["max"] for r in rs),
            max(r["rig_vs_solver_mm"]["max"] for r in rs), max(r["slip_mm"]["max"] for r in rs)))
    # strict rule on raw arrays: jump > max(5 x mouse, 3 mm) or turn > 4 deg, mouse <= 50 mm
    if raw:
        tot = {}; 
        for k, a in raw.items():
            if k.startswith("long"): continue
            pth = k.split("|")[-1]; m = a["mouse"]; j = a["jump"]; dg = a["deg"]; sel = m <= 50
            bad = sel & ((j > np.maximum(5 * m, 3.0)) | (dg > 4.0))
            t = tot.setdefault(pth, [0, 0, 0, []]); t[0] += int(bad.sum()); t[1] += int(sel.sum()); t[2] += int(bad.any()); t[3].append(np.where(sel & (m > 0.05), j / np.maximum(m, 1e-9), 0).max())
        for pth, t in sorted(tot.items()): print("  strict rule %-8s bad moves %4d of %6d, runs with one %2d, worst jump/mouse %.1f" % (pth, t[0], t[1], t[2], max(t[3])))
