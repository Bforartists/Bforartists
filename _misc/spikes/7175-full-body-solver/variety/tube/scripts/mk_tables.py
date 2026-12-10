import sys, json; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import sum_tasks as st
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/")
def md(s, tag="base"):
    d, rows = st.table(s, tag); out = []
    out.append("| task (routes A / B) | drags | pops A / B (in reach + out) | worst pop mm / deg | pin slip max mm | miss at release per drag, mm (A) | step ms median / p95 / worst | lag p95 / worst ms | behind mouse p95 mm | rig-solver gap max mm | shown vs exact max mm |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|")
    by = {}
    for r in rows: by.setdefault(r[0], {})[r[1]] = r
    for t, rr in by.items():
        a = rr["A"]; b = rr.get("B", a)
        out.append("| %s | %d | %d (%d+%d) / %d (%d+%d) | %.0f / %.0f | %.2f | %s | %.1f / %.1f / %.1f | %.0f / %.0f | %.0f | %.3f | %.0f |" % (
            t, a[2], a[3], a[4], a[5], b[3], b[4], b[5], max(a[8], b[8]), max(a[9], b[9]), max(a[10], b[10]), " ".join("%.0f" % m for m in a[12]),
            max(a[14], b[14]), max(a[15], b[15]), max(a[16], b[16]), max(a[17], b[17]), max(a[18], b[18]), max(a[19], b[19]), max(a[20], b[20]), max(a[23], b[23])))
    return "\n".join(out)
for s in ("T12", "SN", "C2", "C1", "C3", "C4"):
    open(V + "results/table_tasks_%s.md" % s, "w").write(md(s))
print(md("T12")[:1500])
