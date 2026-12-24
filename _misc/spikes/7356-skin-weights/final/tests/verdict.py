# What it is: the bench's decision rule applied literally, case by case, and one value per character (issue #7356).
#   Uses the bench's own measure list, tolerances and failure rules (imported, not changed). Any Python 3 with numpy.
# Must never: write outside final/.
import os, sys, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "bench"))
import numpy as np
import make_tables as T
import sanity as S
import run_cases

RESULTS = os.path.join(ROOT, "bench_results")
MUST = [m for m in S.MEASURES if m[1] == "USE"] + [m for m in S.MEASURES if m[0].startswith(("points to repaint", "all or nothing"))]


def character(case):
    for start, name in (("biped_light", "light biped"), ("biped_heavy", "heavy biped"), ("heavy_", "heavy biped"),
                        ("body_male", "male body"), ("male_", "male body"), ("body_female", "female body"),
                        ("female_", "female body"), ("hand", "hand"), ("foot", "foot"), ("quad", "dog"), ("dog", "dog"),
                        ("wing", "wing"), ("head", "head")):
        if case.startswith(start):
            return name
    raise ValueError(case)


def compare(method, ref):
    cases = run_cases.all_cases()
    print("\n=== %s against %s" % (method, ref))
    both = [c for c in cases if T.load(RESULTS, method, c) and T.load(RESULTS, ref, c)]
    failed_m = [c for c in both if T.failed(T.load(RESULTS, method, c))]
    failed_r = [c for c in both if T.failed(T.load(RESULTS, ref, c))]
    use = [c for c in both if c not in failed_m and c not in failed_r]
    print("cases %d; method failed %s; reference failed %s; compared %d" % (len(both), failed_m, failed_r, len(use)))
    passes = {c: True for c in use}
    table = {}
    for name, mark, key, small, step in S.MEASURES:
        rows = []
        for c in use:
            if key.startswith("review.") and T.invalid(c, key[7:]):
                continue
            x, y = S.value(T.load(RESULTS, method, c), key), S.value(T.load(RESULTS, ref, c), key)
            if x is None or y is None:
                continue
            d = (x - y) if small else (y - x)
            rows.append((c, x, y, d))
            if (name, mark, key, small, step) in MUST and d > step:
                passes[c] = False
        w, b = sum(r[3] > step for r in rows), sum(r[3] < -step for r in rows)
        who = {}
        for c, x, y, d in rows:
            who.setdefault(character(c), []).append((x, y))
        per = {k: (float(np.median([a for a, _ in v])), float(np.median([b_ for _, b_ in v]))) for k, v in who.items()}
        sign = [(x - y if small else y - x) for x, y in per.values()]
        print("%-36s %s cases w/e/b %2d/%2d/%2d | characters w/e/b %d/%d/%d" % (
            name, mark, w, len(rows) - w - b, b, sum(s > step for s in sign),
            sum(abs(s) <= step for s in sign), sum(s < -step for s in sign)))
        print("      " + "; ".join("%s %.4g|%.4g" % (k, a, b_) for k, (a, b_) in per.items()))
        table[name] = per
    won = [c for c, ok in passes.items() if ok]
    print("rule kept (no loss on any USE measure, repaint or borders): %d of %d cases" % (len(won), len(use)))
    by = {}
    for c, ok in passes.items():
        n = by.setdefault(character(c), [0, 0])
        n[0] += ok
        n[1] += 1
    print("per character kept/compared:", by)


methods = sys.argv[1].split(",")
for m in methods:
    for ref in sys.argv[2].split(","):
        compare(m, ref)
