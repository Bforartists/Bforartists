# SPDX-License-Identifier: GPL-2.0-or-later
"""reads tmp/m5bind_<case>_auto.npy and _proxy.npy (posed vertex positions of the two binds) and the result jsons; prints and writes the comparison. Plain Python."""
import numpy as np, json, os, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = {}
for case in sys.argv[1:]:
    a = np.load(os.path.join(W, "tmp", "m5bind_%s_auto.npy" % case)); b = np.load(os.path.join(W, "tmp", "m5bind_%s_proxy.npy" % case))
    ra = json.load(open(os.path.join(W, "results", "m5_bind_%s_auto.json" % case))); rb = json.load(open(os.path.join(W, "results", "m5_bind_%s_proxy.json" % case)))
    d = np.linalg.norm(a - b, axis=1)
    moved = np.linalg.norm(a - a.mean(axis=0), axis=1)          # not used; the pose moves the arm only
    out[case] = dict(vertices=len(a), max_diff_mm=round(float(d.max()) * 1000, 2), p99_diff_mm=round(float(np.percentile(d, 99)) * 1000, 2), mean_diff_mm=round(float(d.mean()) * 1000, 3),
                     vertices_over_5mm=int((d > 0.005).sum()), auto_bind_ms=round(ra["bind"].get("ms", 0), 1), proxy_bind_ms=round(rb["bind"].get("ms", 0), 1),
                     auto_release_ms=ra["release_ms"], proxy_release_ms=rb["release_ms"], auto_weighted=ra["weighted_vertices"], proxy_weighted=rb["weighted_vertices"])
    print("CMP", case, json.dumps(out[case]))
json.dump(out, open(os.path.join(W, "results", "m5_bind_compare.json"), "w"), indent=1)
