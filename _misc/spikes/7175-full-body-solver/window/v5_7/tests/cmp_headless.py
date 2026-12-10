"""compare two headless_<kind>.json (v5.5 vs v5.6): every numeric leaf, reports leaves that changed by more than 5% + 0.05 (absolute) and counts."""
import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
rows = []; same = 0; n = 0
def walk(x, y, path):
    global same, n
    if isinstance(x, dict) and isinstance(y, dict):
        for k in x:
            if k in y: walk(x[k], y[k], path + "/" + str(k))
    elif isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
        n += 1
        if abs(x - y) > 0.05 + 0.05 * max(abs(x), abs(y)):
            if not any(t in path for t in ("_ms", "median", "p95", "worst_ms", "step_ms", "time", "settle_ticks", "calls")): rows.append((path, x, y))
        else: same += 1
    elif isinstance(x, bool) and isinstance(y, bool) and x != y: rows.append((path, x, y))
walk(a, b, "")
print("numeric leaves", n, "equal within tolerance", same, "differ (timing leaves excluded)", len(rows))
for r in rows: print(r)
