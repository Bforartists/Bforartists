# SPDX-License-Identifier: GPL-2.0-or-later
"""sweep rows against the reviewed patched results, key by key"""
import json, sys
load = lambda f: [json.loads(l) for l in open(f)]
key = lambda r: (r['id'], r['scen'], r.get('target'), r.get('place'), r.get('view'))
A, B = {}, {}
for d, f in ((A, sys.argv[1]), (B, sys.argv[2])):
    for r in load(f):
        k = key(r); assert k not in d, k
        d[k] = r
T = ('find_ms', 'build_ms', 'bind_ms', 'seconds')
diff = [(k, {i: (A[k].get(i), B[k].get(i)) for i in set(A[k]) | set(B[k]) if i not in T and A[k].get(i) != B[k].get(i)}) for k in A if k in B]
diff = [x for x in diff if x[1]]
print('reviewed', len(A), 'now', len(B), 'common', len(set(A) & set(B)), 'only one side', len(set(A) ^ set(B)), 'errors', sum(bool(r.get('error')) for r in B.values()), 'characters', len({k[0] for k in B}))
print('rows that differ', len(diff)); [print(k, str(v)[:300]) for k, v in diff[:15]]
