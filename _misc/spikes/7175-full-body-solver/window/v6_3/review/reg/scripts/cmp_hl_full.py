"""cmp_hl_full.py <dirA> <dirB> [tol]  every leaf of every json: bool/str/None exact, numbers abs+rel tolerance (default 1e-6). Prints counts and every difference."""
import json, sys, os
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
A, B = sys.argv[1], sys.argv[2]; tol = float(sys.argv[3]) if len(sys.argv) > 3 else 1e-6
nb = nn = 0; db = []; dn = []; miss = []
for f in sorted(os.listdir(A)):
    if not f.endswith(".json"): continue
    if not os.path.exists(os.path.join(B, f)): miss.append(f); continue
    X = dict(flat(json.load(open(os.path.join(A, f))))); Y = dict(flat(json.load(open(os.path.join(B, f)))))
    for k in sorted(set(X) | set(Y)):
        x, y = X.get(k, "<absent>"), Y.get(k, "<absent>")
        isn = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        if isn(x) and isn(y):
            nn += 1
            if abs(x - y) > tol * (1 + max(abs(x), abs(y))): dn.append((f, k, x, y))
        else:
            nb += 1
            if x != y: db.append((f, k, x, y))
print("files only in A (not in B):", miss)
print("bool/str/other leaves", nb, "different", len(db)); print("numeric leaves", nn, "different (tol %g)" % tol, len(dn))
for d in db: print("  BS", d)
for d in dn[:60]: print("  NUM", d)
if len(dn) > 60: print("  ... %d more numeric" % (len(dn) - 60))
