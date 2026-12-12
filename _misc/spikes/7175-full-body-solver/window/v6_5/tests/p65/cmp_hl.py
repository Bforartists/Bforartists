import json, sys
def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b: out.append((path + "/" + str(k), "missing", a.get(k, "<none>"), b.get(k, "<none>")))
            else: walk(a[k], b[k], path + "/" + str(k), out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b): out.append((path, "len", len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)): walk(x, y, path + "[%d]" % i, out)
    elif isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or isinstance(b, str):
        if a != b: out.append((path, "bool/str", a, b))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) > 1e-9 * max(1, abs(a)): out.append((path, "num", a, b))
    elif a != b: out.append((path, "other", a, b))
for kind in ("plain", "rigify"):
    A = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/out/rv64p_final_%s/headless_%s.json") % (kind, kind))); B = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/out/rv65p_final_%s/headless_%s.json") % (kind, kind)))
    out = []; walk(A, B, "", out); bs = [o for o in out if o[1] in ("bool/str", "missing", "len", "other")]; nm = [o for o in out if o[1] == "num"]
    print("==", kind, "total diffs", len(out), "bool/str/structure", len(bs), "numeric", len(nm))
    for o in bs: print("  BS", o)
    for o in nm[:12]: print("  NUM", o)
