"""V52: distributions from raw_*.npz of a battery directory. usage: tab52.py <outdir> [walk|feel|long]  -> markdown lines"""
import sys, glob, numpy as np
def load(od, kind):
    raw = {}
    for f in glob.glob(od + "/raw_*.npz"):
        z = np.load(f)
        for k in z.files:
            key, fld = k.split("##")
            if kind == "walk" and not key.endswith("|walk"): continue
            if kind == "feel" and (key.endswith("|walk") or key.startswith("long")): continue
            if kind == "long" and not key.startswith("long"): continue
            raw.setdefault(key, {})[fld] = z[k]
    return raw
def pc(v, q): return float(np.percentile(v, q)) if len(v) else float("nan")
def row(name, v): v = np.asarray(v, float); return "| %s | %.3f | %.3f | %.3f | %d |" % (name, pc(v, 50), pc(v, 95), float(v.max()) if len(v) else float("nan"), len(v))
def table(od, kind):
    raw = load(od, kind)
    if not raw: return "(no raw data in %s for %s)" % (od, kind)
    m = np.concatenate([a["mouse"] for a in raw.values()]); j = np.concatenate([a["jump"] for a in raw.values()]); dg = np.concatenate([a["deg"] for a in raw.values()])
    sl = np.concatenate([a["slip"] for a in raw.values()]); gp = np.concatenate([a["gap"] for a in raw.values()]); ms = np.concatenate([a["ms"] for a in raw.values()])
    rv = np.concatenate([a["revisit"] for a in raw.values()]); small = (m <= 50) & (m > 0.05)
    ratio = j[small] / m[small]; excess = np.maximum(j[small] - np.maximum(5 * m[small], 3.0), 0)
    bad = ((m <= 50) & ((j > np.maximum(5 * m, 3.0)) | (dg > 4.0)))
    out = ["| quantity (%s, %d runs, %d moves; mouse step <= 50 mm unless noted) | median | 95th | worst | n |" % (kind, len(raw), len(m)), "|---|---|---|---|---|"]
    out.append(row("non-dragged joint change per mouse step, ratio to the mouse step", ratio))
    out.append(row("non-dragged joint change per move, mm (steps <= 50 mm)", j[(m <= 50)]))
    out.append(row("largest joint turn per move, deg (steps <= 10 mm)", dg[(m <= 10)]))
    out.append(row("revisit error, mm (rig)", rv)); out.append(row("pin slip, mm", sl)); out.append(row("rig vs solver gap, mm", gp)); out.append(row("step time, ms", ms))
    out.append("| moves breaking the rule (jump > max(5 x mouse, 3 mm) or turn > 4 deg) | %d of %d | %.2f %% | | |" % (bad.sum(), (m <= 50).sum(), 100.0 * bad.sum() / max((m <= 50).sum(), 1)))
    out.append("| revisits above 2 mm | %d of %d | | | |" % ((rv > 2).sum(), len(rv)))
    return "\n".join(out)
if __name__ == "__main__":
    for od in sys.argv[1:-1] if len(sys.argv) > 2 else sys.argv[1:]:
        print(od); print(table(od, sys.argv[-1] if len(sys.argv) > 2 else "walk"))
