"""V66 item 3: slip of a held BASE (root) joint when the animator's own keys pull it away inside its hold: Live vs bake, per frame. -- <out> <tag> [tolerance]"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p66"))
import numpy as np, bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; TAG = A[1] if len(A) > 1 else "m3"
G = O.setup(OUT); C = G["C"]; E = G["E"]; LIVE = G["LIVE"]; O.build(); F = list(range(1, 71)); RES = {}
# the animator moves the base (and keys it) on a frame inside the base anchor, as in the report ("keyed some anchors... slippy")
res_drag = O.drag(O.BASE, np.array([-0.15, 0.0, 0.0]), 40)
O.sync(); RES["contacts"] = O.contacts_text()
P = {f: O.pose_at(f) for f in F}; sl = O.slips(P)
RES["live"] = [(s["jn"], s["a"], s["e"], s["slip_max_mm"]) for s in sl]; RES["live_by_frame_base"] = [s["by_frame"] for s in sl if s["jn"] == O.BASE][0]
Pb, b = O.bake_series(F)
if Pb is not None: sb = O.slips(Pb); RES["bake"] = [(s["jn"], s["a"], s["e"], s["slip_max_mm"]) for s in sb]; RES["bake_by_frame_base"] = [s["by_frame"] for s in sb if s["jn"] == O.BASE][0]; RES["bake_vs_live_mm"] = round(max(float(np.linalg.norm(Pb[f] - P[f], axis=1).max() * 1e3) for f in F), 3)
RES["order_diff_mm"] = O.order_diff(P, F); RES["hold_tol_mm"] = E.hold_tol
print("M3", json.dumps({k: v for k, v in RES.items() if "by_frame" not in k}), flush=True); print("M3LIVE", RES["live_by_frame_base"]); print("M3BAKE", RES.get("bake_by_frame_base"))
h60.G["OUT"] = OUT; h60.dump("%s.json" % TAG, RES)
