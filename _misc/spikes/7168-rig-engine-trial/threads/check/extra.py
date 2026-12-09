import json, glob, re, statistics as st, os
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "res")
runs = {}
for f in glob.glob(os.path.join(RES, "r*_t*.json")):
    m = re.search(r"r(\d)_t(\d)\.json$", f); runs[(m.group(2), int(m.group(1)))] = json.load(open(f))
T = ["1", "2", "4", "8", "0"]
labels = sorted(runs[("1", 0)]["rows"])
med = lambda t, l, m: st.median(runs[(t, r)]["rows"][l][m]["median_us"] for r in range(3))
for m in ("frame_step", "update"):
    slow = [l for l in labels if max(T, key=lambda t: med(t, l, m)) == "0"]
    print(m, "default slowest of 5 in", len(slow), "of", len(labels), "; not:", [l for l in labels if l not in slow])
# percent tables at default and t1
for t in ("0", "1"):
  for m in ("frame_step", "update"):
    for g in ("cns_N64", "cns_N256", "drv_N64", "drv_N256"):
        N = int(g.split("N")[1]); base = med(t, "%s_k%d" % (g, N), m)
        row = []
        for L in (2, 4, 8, 16, N // 2, N):
            d = st.median(runs[(t, r)]["rows"]["%s_k%d" % (g, N // L)][m]["median_us"] - runs[(t, r)]["rows"]["%s_k%d" % (g, N)][m]["median_us"] for r in range(3))
            row.append("L%d %+.0f (%+.1f%%)" % (L, d, 100 * d / base))
        print("t=%s %s %s base %.0f: %s" % (t, m, g, base, "; ".join(row)))
