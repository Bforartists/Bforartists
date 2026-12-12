# Added when publishing (window v6.4): compares the last tests_headless.py run on the patched code (out/rv64p_final_*)
# with the final run of window v6.3 (out/rv63p_final_*). Run from the tests folder of the work folder: python cmp_hl_final.py
# Counts the leaves that are a boolean or a string in both runs and differ. The raw run files are over 30 KB and are not published.
import json, os
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
for rg in ("plain", "rigify"):
    f = "headless_%s.json" % rg
    A = dict(flat(json.load(open("out/rv63p_final_%s/%s" % (rg, f))))); B = dict(flat(json.load(open("out/rv64p_final_%s/%s" % (rg, f)))))
    ks = sorted(k for k in set(A) & set(B) if isinstance(A[k], (bool, str)) and isinstance(B[k], (bool, str)))
    d = [k for k in ks if A[k] != B[k]]
    print("%s: %d boolean/string results in both runs, %d differ; %d leaves exist on one side only" % (rg, len(ks), len(d), len(set(A) ^ set(B))))
    for k in d: print("   %s   v6.3 patched final run: %s   v6.4 patched final run: %s" % (k, A[k], B[k]))
