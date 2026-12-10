"""REVIEW: perturbed instances. C++ (dump.exe on <name>_pert.nsd) against Python (<name>_pert_py.npz), and how much each moved from the unperturbed result.
usage: python compare_pert.py <dir> <out.json> <name...>"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rnsd import read_dump, rot_deg
D, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]; RES = {}
for n in names:
    z = np.load(os.path.join(D, n + "_pert_py.npz")); K = float(z["K"]); dm = [r for r in read_dump(os.path.join(D, n + "_pert.bin"))]
    assert len(dm) == len(z["idx"])
    agree = []; resp_py = []; resp_cpp = []; resp_diff = []; itd = 0
    for q, r in enumerate(dm):
        if r["status"] != 0: continue
        agree.append(max(float(np.linalg.norm(r["P"] - z["P"][q], axis=1).max() / K * 1e3), 0.0))
        rp = np.linalg.norm(z["P"][q] - z["P0"][q], axis=1) / K * 1e3; rc = np.linalg.norm(r["P"] - z["P0"][q], axis=1) / K * 1e3
        resp_py.append(float(rp.max())); resp_cpp.append(float(rc.max())); resp_diff.append(float(abs(rp.max() - rc.max()))); itd += int(r["iters"] != int(z["iters"][q]))
    a = np.array(agree); rp = np.array(resp_py)
    RES[n] = dict(n=len(a), max_cpp_vs_py_mm=float(a.max()), p99_cpp_vs_py_mm=float(np.percentile(a, 99)), response_mm_median=float(np.median(rp)), response_mm_max=float(rp.max()),
                  calls_that_moved_over_0p01mm=int(np.sum(rp > 0.01)), max_abs_response_diff_mm=float(max(resp_diff)), iter_differs=itd, kinds=dict(drag_target=int(np.sum(z["kind"] == 0)), start_rotation=int(np.sum(z["kind"] == 1)), pin_target=int(np.sum(z["kind"] == 2))))
    print(n, RES[n], flush=True)
json.dump(RES, open(out, "w"), indent=1)
