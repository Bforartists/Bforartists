import json, os, sys
a, b = sys.argv[1], sys.argv[2]
def norm(x, nd=7):
    if isinstance(x, float): return round(x, nd)
    if isinstance(x, list): return [norm(v, nd) for v in x]
    if isinstance(x, dict): return {k: norm(v, nd) for k, v in x.items()}
    return x
for n in sorted(os.listdir(a)):
    if not n.endswith(".json"): continue
    pa, pb = os.path.join(a, n), os.path.join(b, n)
    if not os.path.exists(pb): print("only in rerun", n); continue
    A, B = norm(json.load(open(pa))), norm(json.load(open(pb)))
    print(("SAME " if A == B else "DIFF ") + n)
