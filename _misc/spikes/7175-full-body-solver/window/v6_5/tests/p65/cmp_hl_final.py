"""Recount of the boolean / string leaves between two tests_headless.py result files (same method as window v6.3 and v6.4).
Usage: python cmp_hl_final.py <old headless_*.json> <new headless_*.json> <label>
Method S: leaves whose value is bool or str (183 on the plain biped, 209 on the Rigify rig).
Method R: bool, str or None (186 / 210); None leaves never differ here, so both methods find the same differences.
The raw result files of the final runs (tests/out/rv64p_final_*, rv65p_final_*) are over 30 KB and are not part of this folder."""
import json, sys

def leaves(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from leaves(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from leaves(v, p + "[%d]" % i)
    else:
        yield p, o

def load(path):
    return dict(leaves(json.load(open(path, encoding="utf-8"))))

def cmp(a, b, label):
    A, B = load(a), load(b)
    for name, keep in (("S bool/str", lambda v: isinstance(v, (bool, str))),
                       ("R bool/str/None", lambda v: v is None or isinstance(v, (bool, str)))):
        ka = {k for k, v in A.items() if keep(v)}; kb = {k for k, v in B.items() if keep(v)}
        both = ka & kb
        diff = sorted(k for k in both if A[k] != B[k])
        print("%-34s %-16s both %d, A only %d, B only %d, differ %d" % (label, name, len(both), len(ka - kb), len(kb - ka), len(diff)))
        if name.startswith("S"):
            for k in diff:
                print("     ", k, A[k], "->", B[k])

if __name__ == "__main__":
    cmp(sys.argv[1], sys.argv[2], sys.argv[3])
