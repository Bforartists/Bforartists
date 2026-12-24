import json, os, sys, re
sys.argv = ["x", sys.argv[1], sys.argv[2]]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rerun", "tools", "compare_results.py")).read().split("same, diff, miss")[0]
exec(src)
def strip(x):
    if isinstance(x, dict): return {str(strip(k)): strip(v) for k, v in x.items()}
    if isinstance(x, list): return [strip(v) for v in x]
    if isinstance(x, str) and " " in x: return re.sub(r"[A-Za-z:,.;()']+|\s+", "", x)      # words out, numbers in
    return x
same, diff, miss = [], [], []
for f in sorted(os.listdir(A)):
    if not f.endswith(".json"): continue
    p = os.path.join(B, f)
    if not os.path.exists(p): miss.append(f); continue
    d = first_diff(strip(clean(json.load(open(os.path.join(A, f))))), strip(clean(json.load(open(p)))))
    (same if d is None else diff).append((f, d))
print("same", len(same), "diff", len(diff), "missing", miss)
for f, d in diff: print(f, [str(x)[:140] for x in d])
