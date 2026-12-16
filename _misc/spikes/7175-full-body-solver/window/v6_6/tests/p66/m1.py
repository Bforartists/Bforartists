"""V66 item 1: measure the octopus animation: jumps, slip live vs bake, order independence, key values. -- <out> [tag]"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p66"))
import numpy as np, bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; TAG = A[1] if len(A) > 1 else "m1"
G = O.setup(OUT); C = G["C"]; E = G["E"]; res = {}
log = O.build(); res["contacts"] = O.contacts_text(); print("CONTACTS", res["contacts"]); res["counts"] = h60.counts()
F = list(range(1, 71)); cd0 = h60.curve_dump()
P = O.series(F); res["jumps_live"] = O.jump_report(P, F); print("JUMPS", res["jumps_live"])
sl = O.slips(P); res["slip_live"] = sl; print("SLIP_LIVE", [(s["jn"], s["a"], s["e"], s["slip_max_mm"]) for s in sl]); print("SLIP_BYFRAME", [(s["jn"], s["by_frame"]) for s in sl])
res["order_diff_mm"] = O.order_diff(P, F); print("ORDER", res["order_diff_mm"])
res["keys_changed_by_scrubbing"] = h60.curve_diff(cd0, h60.curve_dump()); print("KEYS_CHANGED", res["keys_changed_by_scrubbing"])
Pb, b = O.bake_series(F)
if Pb is not None:
    res["slip_bake"] = [(s["jn"], s["a"], s["e"], s["slip_max_mm"]) for s in O.slips(Pb)]; res["jumps_bake"] = O.jump_report(Pb, F)
    res["bake_vs_live_mm"] = round(max(float(np.linalg.norm(Pb[f] - P[f], axis=1).max() * 1e3) for f in F), 3); print("SLIP_BAKE", res["slip_bake"], "bake_vs_live", res["bake_vs_live_mm"])
    res["bake_vs_live_by_frame"] = {f: round(float(np.linalg.norm(Pb[f] - P[f], axis=1).max() * 1e3), 2) for f in F}
else: res["bake_error"] = str(b); print("BAKE FAILED", b)
res["hold_tol_mm"] = E.hold_tol; res["live_calls"] = {k: G["LIVE"].S[k] for k in ("calls", "solved", "hits") if k in G["LIVE"].S}
h60.G["OUT"] = OUT; h60.dump("%s.json" % TAG, res)
