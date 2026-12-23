"""plain Python: the study's own finder and attach tests, trial code against the patched code"""
import json, os
Q = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for f in ("c_finder.json", "c_attach.json", "d_hose.json"):
    a, b = (json.load(open(os.path.join(Q, d, "results", f))) for d in ("repro", "repro_patched"))
    n = [0, []]
    def walk(x, y, path):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in x: walk(x[k], y.get(k), path + [str(k)])
        elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            for i, (p, q) in enumerate(zip(x, y)): walk(p, q, path + [str(i)])
        else:
            n[0] += 1
            if x != y and not any("ms" == p[-2:] or p.startswith("t_") for p in path): n[1].append((path, x, y))
    walk(a, b, [])
    print(f, "values", n[0], "different (times left out)", len(n[1])); [print("   ", d) for d in n[1][:12]]
