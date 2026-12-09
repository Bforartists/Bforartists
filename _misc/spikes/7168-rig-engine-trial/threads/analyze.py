import json, glob, statistics as st, re, os
W = "<work>/threads/res/"
T = ["1", "2", "4", "8", "0"]
data = {}  # (t,label,metric) -> list of block-medians (per round) and all block values
for t in T:
    for f in sorted(glob.glob(W + "r*_t%s.json" % t)):
        d = json.load(open(f))
        for lab, row in d["rows"].items():
            for m in ("frame_step", "update"):
                data.setdefault((t, lab, m), []).append(row[m]["median_us"])
labels = sorted({k[1] for k in data}, key=lambda s: (s.split("_")[0], int(re.search(r"N(\d+)", s).group(1)) if "N" in s else 0, int(re.search(r"k(\d+)", s).group(1)) if "_k" in s else 0))
out = {}
lines = []
for m in ("frame_step", "update"):
    lines.append("\n### %s (us, median of 3 rounds [min-max])" % m)
    lines.append("| arrangement | " + " | ".join("t=" + ("default" if t == "0" else t) for t in T) + " |")
    lines.append("|---|" + "---|" * len(T))
    for lab in labels:
        cells = []
        for t in T:
            v = data[(t, lab, m)]
            cells.append("%.1f [%.1f-%.1f]" % (st.median(v), min(v), max(v)))
        lines.append("| %s | %s |" % (lab, " | ".join(cells)))
# headline ratios
lines.append("\n### deepest / shallowest (median of rounds)")
groups = {}
for lab in labels:
    g = lab.rsplit("_k", 1)[0] if "_k" in lab else None
    if g:
        groups.setdefault(g, []).append(lab)
for m in ("frame_step", "update"):
    lines.append("\n%s" % m)
    lines.append("| set | " + " | ".join("t=" + ("default" if t == "0" else t) for t in T) + " |")
    lines.append("|---|" + "---|" * len(T))
    for g, labs in groups.items():
        deep = labs[0]; shal = labs[-1]
        lines.append("| %s (k1 / k%s) | %s |" % (g, shal.rsplit("_k", 1)[1], " | ".join(
            "%.3f" % (st.median(data[(t, deep, m)]) / st.median(data[(t, shal, m)])) for t in T)))
    lines.append("| limbs serial / indep | %s |" % " | ".join(
        "%.3f" % (st.median(data[(t, "limbs_serial", m)]) / st.median(data[(t, "limbs_indep", m)])) for t in T))
lines.append("\n### default threads / 1 thread")
lines.append("| arrangement | frame_step | update |")
lines.append("|---|---|---|")
for lab in labels:
    lines.append("| %s | %.3f | %.3f |" % (lab, *(st.median(data[("0", lab, m)]) / st.median(data[("1", lab, m)]) for m in ("frame_step", "update"))))
# per-level slope: (k1 - kmax)/ (L-1) at default threads
lines.append("\n### extra cost per level, us (time(k1) - time(kmax)) / (N-1), per thread count, update then frame_step")
for m in ("update", "frame_step"):
    for g, labs in groups.items():
        N = int(re.search(r"N(\d+)", g).group(1)) if "N" in g else 0
        if not N: continue
        lines.append("%s %s: " % (m, g) + ", ".join("t%s=%.3f" % (t, (st.median(data[(t, labs[0], m)]) - st.median(data[(t, labs[-1], m)])) / (N - 1)) for t in T))
open("<work>/threads/tables.md", "w").write("\n".join(lines))
print("\n".join(lines))
