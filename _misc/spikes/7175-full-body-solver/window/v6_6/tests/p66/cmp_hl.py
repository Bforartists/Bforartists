"""every boolean / string difference between two headless result json (baseline vs new). wall-clock 'pending' flags are known noise"""
import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
def walk(x, y, path, out):
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y), key=str):
            if k not in x: out.append((path + "/" + str(k), "<missing>", y[k])); continue
            if k not in y: out.append((path + "/" + str(k), x[k], "<missing>")); continue
            walk(x[k], y[k], path + "/" + str(k), out)
    elif isinstance(x, list) and isinstance(y, list):
        if len(x) != len(y): out.append((path + "[len]", len(x), len(y)))
        for i, (p, q) in enumerate(zip(x, y)): walk(p, q, path + "[%d]" % i, out)
    elif isinstance(x, (bool, str)) or isinstance(y, (bool, str)) or x is None or y is None:
        if x != y: out.append((path, x, y))
out = []; walk(a, b, "", out)
for p, x, y in out: print("DIFF", p, "|", str(x)[:90], "->", str(y)[:90])
print("N_DIFF", len(out))
