"""Independent recompute of the depth/threads tables from res/r*_t*.json.
python recompute.py  (prints everything; no timing is run)."""
import json, glob, re, statistics as st, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "res")
TAB = os.path.join(HERE, "..", "tables.md")
T = ["1", "2", "4", "8", "0"]
TN = {"1": "1", "2": "2", "4": "4", "8": "8", "0": "def"}
M = ("frame_step", "update")

runs = {}  # (t, round) -> rows
for f in glob.glob(os.path.join(RES, "r*_t*.json")):
    m = re.search(r"r(\d)_t(\d)\.json$", f)
    d = json.load(open(f))
    assert int(m.group(1)) == d["round"]
    runs[(m.group(2), d["round"])] = d
print("files", len(runs), "cpu_count", {d["cpu_count"] for d in runs.values()})

# 0. internal consistency of each row
bad = 0
for (t, r), d in runs.items():
    for lab, row in d["rows"].items():
        for m in M:
            b = row[m]
            v = b["blocks_us"]
            if abs(st.median(v) - b["median_us"]) > 1e-9 or abs(min(v) - b["min_us"]) > 1e-9 or abs(max(v) - b["max_us"]) > 1e-9:
                bad += 1
print("rows whose median/min/max disagree with their blocks:", bad)
labels = sorted(runs[("1", 0)]["rows"].keys())
for d in runs.values():
    assert sorted(d["rows"].keys()) == labels
spreads = [row[m]["spread_pct"] for d in runs.values() for row in d["rows"].values() for m in M]
print("within-run block spread pct: median %.1f, 90th %.1f, max %.1f" % (st.median(spreads), sorted(spreads)[int(.9 * len(spreads))], max(spreads)))


def vals(t, lab, m):
    return [runs[(t, r)]["rows"][lab][m]["median_us"] for r in range(3)]


def med(t, lab, m):
    return st.median(vals(t, lab, m))


# 1. compare with tables.md
txt = open(TAB).read()
sec = {}
cur = None
for line in txt.splitlines():
    if line.startswith("### frame_step"):
        cur = "frame_step"
    elif line.startswith("### update"):
        cur = "update"
    elif line.startswith("###"):
        cur = None
    elif cur and line.startswith("| ") and not line.startswith("| arrangement"):
        cells = [c.strip() for c in line.strip("|").split("|")]
        sec[(cur, cells[0])] = cells[1:]
mism = []
for (m, lab), cells in sec.items():
    for t, c in zip(T, cells):
        mm = re.match(r"([\d.]+) \[([\d.]+)-([\d.]+)\]", c)
        v = vals(t, lab, m)
        mine = (round(st.median(v), 1), round(min(v), 1), round(max(v), 1))
        theirs = tuple(float(x) for x in mm.groups())
        if any(abs(a - b) > 0.051 for a, b in zip(mine, theirs)):
            mism.append((m, lab, t, mine, theirs))
print("main table cells compared:", len(sec) * 5, "mismatches:", mism)

# ratio tables
def labs_of(g):
    return sorted([l for l in labels if l.startswith(g + "_k")], key=lambda s: int(s.rsplit("_k", 1)[1]))

groups = ["cns_N64", "cns_N256", "drv_N64", "drv_N256"]
mine_ratio = {}
for m in M:
    for g in groups:
        ls = labs_of(g)
        mine_ratio[(m, g)] = ["%.3f" % (med(t, ls[0], m) / med(t, ls[-1], m)) for t in T]
    mine_ratio[(m, "limbs")] = ["%.3f" % (med(t, "limbs_serial", m) / med(t, "limbs_indep", m)) for t in T]
# parse the ratio block
rm = []
part = txt.split("### deepest / shallowest")[1].split("### default threads")[0]
cur = None
for line in part.splitlines():
    if line.strip() in M:
        cur = line.strip()
    elif line.startswith("| ") and "set" not in line:
        cells = [c.strip() for c in line.strip("|").split("|")]
        key = "limbs" if cells[0].startswith("limbs") else cells[0].split(" ")[0]
        if cells[1:] != mine_ratio[(cur, key)]:
            rm.append((cur, key, cells[1:], mine_ratio[(cur, key)]))
print("ratio mismatches:", rm)
part = txt.split("### default threads / 1 thread")[1].split("### extra cost")[0]
dm = []
for line in part.splitlines():
    if line.startswith("| ") and "arrangement" not in line:
        cells = [c.strip() for c in line.strip("|").split("|")]
        lab = cells[0]
        mine = ["%.3f" % (med("0", lab, m) / med("1", lab, m)) for m in M]
        if mine != cells[1:]:
            dm.append((lab, cells[1:], mine))
print("default/1 mismatches:", dm)
part = txt.split("### extra cost per level")[1]
sm = []
for line in part.splitlines():
    mm = re.match(r"(update|frame_step) (\w+): (.*)", line)
    if not mm:
        continue
    m, g = mm.group(1), mm.group(2)
    N = int(g.split("_N")[1])
    ls = labs_of(g)
    mine = ", ".join("t%s=%.3f" % (t, (med(t, ls[0], m) - med(t, ls[-1], m)) / (N - 1)) for t in T)
    if mine != mm.group(3):
        sm.append((m, g, mm.group(3), mine))
print("per-level mismatches:", sm)

# 2. limbs
print("\nIK limbs (median of rounds; per-round paired difference serial - indep; per link = /7)")
for m in M:
    for t in T:
        d = [runs[(t, r)]["rows"]["limbs_serial"][m]["median_us"] - runs[(t, r)]["rows"]["limbs_indep"][m]["median_us"] for r in range(3)]
        print("  %-10s t=%-3s indep %6.1f serial %6.1f diff %6.1f [%6.1f..%6.1f] per link %5.1f" % (
            m, TN[t], med(t, "limbs_indep", m), med(t, "limbs_serial", m), st.median(d), min(d), max(d), st.median(d) / 7))

# 3. depth curve, paired within round
print("\nDepth curve: extra us over depth 1 (k = N), median of 3 per-round paired differences [min..max], and per extra level")
for m in M:
    for g in groups:
        N = int(g.split("_N")[1])
        print(" %s %s" % (m, g))
        for t in T:
            cells = []
            for L in (2, 4, 8, 16, 32, 64, 128, 256):
                if L > N:
                    continue
                k = N // L
                d = [runs[(t, r)]["rows"]["%s_k%d" % (g, k)][m]["median_us"] - runs[(t, r)]["rows"]["%s_k%d" % (g, N)][m]["median_us"] for r in range(3)]
                cells.append("L%d %+6.1f[%+.0f..%+.0f]/%.2f" % (L, st.median(d), min(d), max(d), st.median(d) / (L - 1)))
            print("   t=%-3s base %6.1f  " % (TN[t], med(t, "%s_k%d" % (g, N), m)) + "  ".join(cells))

# 4. thread effect: default / 1 and best thread count
print("\nBest thread count per arrangement (median of rounds) and default vs 1")
for m in M:
    print(" ", m)
    for lab in labels:
        ts = {t: med(t, lab, m) for t in T}
        best = min(ts, key=ts.get)
        print("   %-14s t1 %7.1f best t=%-3s %7.1f  def/1 %.2f  def/best %.2f  t8/1 %.2f" % (lab, ts["1"], TN[best], ts[best], ts["0"] / ts["1"], ts["0"] / ts[best], ts["8"] / ts["1"]))

# 5. per-round default vs 1 (is it every round?)
print("\nRounds where default thread time > one thread time")
for m in M:
    cnt = 0; tot = 0
    for lab in labels:
        for r in range(3):
            tot += 1
            cnt += runs[("0", r)]["rows"][lab][m]["median_us"] > runs[("1", r)]["rows"][lab][m]["median_us"]
    print("  ", m, cnt, "of", tot)

# 6. order effect: position in run vs time, t=1, set A
print("\nOrder check (t=1, same label in different run positions): max/min over rounds")
for m in M:
    worst = max(((max(vals(t, l, m)) / min(vals(t, l, m)), t, l) for t in T for l in labels))
    print("  ", m, "largest round-to-round ratio %.3f at t=%s %s" % worst)
