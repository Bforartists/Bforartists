# RK1: rk_table.py <off> <builder> <review>  markdown table per rig and pull, each cell OFF / builder / review: same-step starts, head and hand per 10 mm of mouse (largest; first 20 mouse events after the limit),
# pops (largest pop mm), miss at the end, pin slip, limit excess of the pose read back after the release
import sys; sys.path.insert(0, "scripts"); import sum2, permm
L = sys.argv[1:4]
for rg in ("plain", "rigify"):
    D = [sum2.load(l, rg) for l in L]
    print("\n**%s rig** (each cell: OFF / builder K1 / review RK1)\n" % rg)
    print("| pull | groups starting together | head per 10 mm (max; first 20 after limit) | hand per 10 mm (max; first 20) | pops (largest mm) | miss at end mm | pin slip mm | read-back limit excess deg |")
    print("|---|---|---|---|---|---|---|---|")
    for n in D[0]:
        m = [sum2.metrics(d[n]) for d in D]; p = [permm.norm(d[n]) for d in D]
        f = lambda xs, fmt: " / ".join(fmt % x for x in xs)
        print("| %s | %s | %s; %s | %s; %s | %s | %s | %s | %s |" % (n, f([x["same"] for x in m], "%d"), f([x["head"] for x in p], "%.0f"), f([x["head20"] for x in p], "%.0f"), f([x["hand"] for x in p], "%.0f"), f([x["hand20"] for x in p], "%.0f"),
              " / ".join("%d (%.0f)" % (d[n]["pops"], d[n].get("pop_max_mm", 0)) for d in D), f([d[n]["miss_end"] for d in D], "%.0f"), f([d[n]["slip_max"] for d in D], "%.2f"), f([d[n].get("limx_read", 0.0) for d in D], "%.1f")))
