# K1: k_table.py <off> <new>  markdown table per rig and pull: OFF / new for onset steps (after the first), same-step starts, head / hand / foot per-step maxima, first 8 steps after the limit, pops, miss, slip
import sys, json, numpy as np
sys.path.insert(0, "scripts"); import sum2, k_score
off, new = sys.argv[1:3]
for rg in ("plain", "rigify"):
    B = sum2.load(off, rg); C = sum2.load(new, rg)
    print("\n**%s rig** (each cell: OFF -> ON)\n" % rg)
    print("| pull | groups starting in the same step | order ok (review / strict) | head max step | hand max step | foot max step | first 8 steps after limit (max) | pops | miss at end | pin slip |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for n in B:
        if n not in C: continue
        b = sum2.metrics(B[n]); x = sum2.metrics(C[n]); eb = k_score.extra(B[n]); ex = k_score.extra(C[n])
        sb = k_score.strict(B[n], b); sx = k_score.strict(C[n], x)
        print("| %s | %d -> %d | %s/%s -> %s/%s | %.0f -> %.0f | %.0f -> %.0f | %.0f -> %.0f | %.0f -> %.0f | %d -> %d | %.0f -> %.0f | %.2f -> %.2f |" % (n, b["same"], x["same"], "y" if b["ordered"] else "n", "y" if sb else "n", "y" if x["ordered"] else "n", "y" if sx else "n", b["head"], x["head"], b["hand"], x["hand"], b["foot"], x["foot"], eb["early"], ex["early"], b["pops"], x["pops"], b["miss_end"], x["miss_end"], b["slip"], x["slip"]))
