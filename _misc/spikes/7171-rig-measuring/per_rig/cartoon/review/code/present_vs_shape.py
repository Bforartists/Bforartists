"""Reviewer: is 'presented' different from 'has a custom shape' anywhere it matters? Output results/present_vs_shape.txt"""
import rk
out = []
for k in rk.RIGS:
    f = rk.load(k); C = f["meta"]["controls"]; ci = f["ci"]
    qc = {s["ctrl"] for j, m in f["jm"].items() if m["bone"] and not m["virtual"] for s in (f["allq"].get(m["bone"]) or [])}
    diff = [c for c in qc if rk.present_of(ci[c]) != bool(ci[c]["custom_shape"])]
    out.append("%-8s all candidates %4d presented %4d shaped %4d | scored-list candidates %3d presented %3d shaped %3d differ %3d" % (k, len(C), sum(rk.present_of(c) for c in C), sum(bool(c["custom_shape"]) for c in C), len(qc), sum(rk.present_of(ci[c]) for c in qc), sum(bool(ci[c]["custom_shape"]) for c in qc), len(diff)))
print("\n".join(out)); open(rk.OUT + "present_vs_shape.txt", "w").write("\n".join(out) + "\n")
