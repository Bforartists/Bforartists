"""Claim 9: compare the dependency-pruned live run (out/prune_rain*) with the saved published run (results/heldF_rain*), same analysis code."""
import sys, json, numpy as np; sys.dont_write_bytecode = True
sys.path.insert(0, "."); import rv
import measure_v3_copy as M3, cmp_desc_copy as CD
d0, arr0 = rv.load("heldF", "rain"); a0 = M3.analyse(d0["meta"], arr0, list_cap=10 ** 6)
d1 = json.load(open(rv.OUT + "prune_rain.json")); arr1 = dict(np.load(rv.OUT + "prune_rain_resp.npz")); a1 = M3.analyse(d1["meta"], arr1, list_cap=10 ** 6)
m = d1["meta"]; L = ["pruned run: cost %s closure %s state1_candidates %s records %d unchanged %s %s" % (m["cost"], m.get("closure_size"), m.get("state1_candidates"), len(m["responses"]), m["unchanged"], m["hash_parts_changed"]),
     "pass0 %.0f s, pass1 %.0f s" % (m["pass0_seconds"], m.get("pass1_seconds", 0)), "saved run cost %s" % d0["meta"]["cost"]]
r = CD.diff(a0, a1)
for k, v in r.items(): L.append("%s: %s" % (k, v if not isinstance(v, list) else (len(v), v[:12])))
open(rv.OUT + "c9_compare.txt", "w").write("\n".join(L)); print("\n".join(L))
