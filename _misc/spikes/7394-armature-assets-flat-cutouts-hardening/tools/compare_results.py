# SPDX-License-Identifier: GPL-2.0-or-later
"""Compares the headless result files of #7288 (the earlier work folder) with the same tests run on the code of #7324: every json that exists in both, with timing keys and absolute
numbers of milliseconds left out. Prints identical / different / missing and the first difference of each different file. Plain Python."""
import json, os, sys, re
A, B = sys.argv[1], sys.argv[2]
SKIP = re.compile(r"(^|_)(ms|time|elapsed|seconds|cost|program|path|file|date|stamp|bind_ms|ms_.*|.*_ms)$", re.I)


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if not SKIP.search(k) and not k.startswith("ms")}
    if isinstance(x, list):
        return [clean(v) for v in x]
    if isinstance(x, float):
        return round(x, 3)
    return x


def first_diff(a, b, path=""):
    if type(a) != type(b):
        return path, a, b
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return path + "/" + k, a.get(k, "<missing>"), b.get(k, "<missing>")
            d = first_diff(a[k], b[k], path + "/" + k)
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return path + "[len]", len(a), len(b)
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, path + "[%d]" % i)
            if d:
                return d
        return None
    return None if a == b else (path, a, b)


same, diff, miss = [], [], []
for f in sorted(os.listdir(A)):
    if not f.endswith(".json") or f.startswith(("t1_", "t2_", "t3_", "t4_", "t5_", "t6_", "p11")):
        continue
    pb = os.path.join(B, f)
    if not os.path.exists(pb):
        miss.append(f)
        continue
    try:
        a, b = clean(json.load(open(os.path.join(A, f)))), clean(json.load(open(pb)))
    except Exception as ex:
        diff.append((f, "unreadable", str(ex)[:80], ""))
        continue
    d = first_diff(a, b)
    (same if d is None else diff).append(f if d is None else (f,) + tuple(str(x)[:90] for x in d))
print("identical", len(same), "different", len(diff), "only in the earlier folder", len(miss))
for d in diff:
    print("DIFF", " | ".join(d))
for m in miss:
    print("MISSING", m)
