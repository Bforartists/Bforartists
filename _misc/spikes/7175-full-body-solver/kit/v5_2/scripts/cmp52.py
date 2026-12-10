import sys, glob, json
def load(od):
    rows = {}
    for f in glob.glob(od + "/rv51_*.json"):
        for r in json.load(open(f)).get("feel", []): rows[(r["case"], r["path"])] = r
    return rows
A = load(sys.argv[1]); B = load(sys.argv[2]); pth = sys.argv[3] if len(sys.argv) > 3 else "erratic"
print("%-34s %6s %6s | worst jump mm (turn deg) A -> B | revisit worst A -> B | ms med/p95 A -> B" % ("case", "popsA", "popsB"))
for k in sorted(A):
    if k[1] != pth or k not in B: continue
    a, b = A[k], B[k]
    wa = max(a["pops"], key=lambda p: p["jump_mm"], default=None); wb = max(b["pops"], key=lambda p: p["jump_mm"], default=None)
    print("%-34s %6d %6d | %6.1f (%4.1f) -> %6.1f (%4.1f) | %5.1f -> %5.1f | %4.1f/%5.1f -> %4.1f/%5.1f" % (k[0], a["n_pops"], b["n_pops"], wa["jump_mm"] if wa else 0, wa["deg"] if wa else 0, wb["jump_mm"] if wb else 0, wb["deg"] if wb else 0,
          max([x["rig_mm"] for x in a["return_err"]] or [0]), max([x["rig_mm"] for x in b["return_err"]] or [0]), a["step_ms"]["median"], a["step_ms"]["p95"], b["step_ms"]["median"], b["step_ms"]["p95"]))
