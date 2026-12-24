# Issue #7356 review G: the barely seen layer, the pinning of plan change 2, and the bend formula
# checked against the real Armature modifier.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "methods"))
from rlib import *; import native_repaired as nr
out = {}
def put(k, v): out[k] = v; print("@@", k, v, flush=True)
V, P, B = arm_shape(); n = len(V); ob, ao = build(V, P, B); W0 = native(ob, ao)
c = np.repeat(V.reshape(-1, 16, 3).mean(1), 16, 0)
for lab, stretch, caps in (("sleeve longer than the arm, closed", 1.05, True), ("sleeve longer, open", 1.05, False), ("sleeve 90%, open", .9, False), ("sleeve 60%, open", .6, False)):
    S = c + (V - c) * 1.3; S[:, 0] = (S[:, 0] - .35) * stretch + .35
    SV = np.vstack([V, S]); SP = P + [[i + n for i in p] for p in (P if caps else P[:-2])]
    ob, ao = build(S, P if caps else P[:-2], B); Wsep = native(ob, ao)  # the sleeve as its own object
    ob, ao = build(SV, SP, B); Wn = native(ob, ao); A = arrays(ob, ao); H = heat(*A, solve=False)[1]["H"]
    r = dict(sleeve_points_heated=int((H[n:] > 0).sum()), of=n, today=cmp(Wn[n:], Wsep), today_empty=int((Wn[n:].sum(1) <= 0).sum()))
    for o in ("on_failure", "always"):
        ob, ao = build(SV, SP, B); q = nr.compute_weights(ob, ao, {"pieces": o}); W = weights(ob, ao)
        r[o] = dict(cmp(W[n:], Wsep), msg=q["message"], bend_max_pct=round(100 * bend_diff(ob, W, np.vstack([W0, Wsep]), ao, ["fore", "hand"])[0] / .7, 2))
    put(lab, r)
# change 2: pin a group without heat
V2 = np.vstack([V, [[2, 0, 0], [2.01, 0, 0], [2, .01, 0]]]); P2 = P + [[n, n + 1, n + 2]]
ob, ao = build(V2, P2, B); A = arrays(ob, ao); W, i = heat(*A); H = i["H"]; M = i["M"].copy(); S = i["S"]
Wn = native(ob, ao)
r = dict(today_empty=int((Wn.sum(1) <= 0).sum()), stray_heat=H[n:].tolist())
for k in (n, n + 1, n + 2):
    if H[k] == 0: M[k, k] += 1
num = S.sum(1); X = np.linalg.solve(M, np.where(S, (H / np.maximum(num, 1))[:, None], 0)); X = np.where(X < .025, 0, np.where(X < .05, (X - .025) / .025 * .05, X))
r["arm with the stray group pinned"] = cmp(X[:n], W0); r["stray weight"] = float(X[n:].max()); put("change 2", r)
# real modifier against the formula
ob, ao = build(V, P, B); native(ob, ao); pb = ao.pose.bones["fore"]; pb.rotation_mode = "XYZ"; pb.rotation_euler = (math.pi / 2, 0, 0); bpy.context.view_layer.update()
e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); real = np.array([v.co[:] for v in e.data.vertices])
b = ao.data.bones["fore"]; R_ = np.array(Matrix.Rotation(math.pi / 2, 3, Vector(b.matrix_local.to_3x3().col[0]))); h = np.array(b.head_local); X = V - h
put("formula against modifier, metres", float(np.abs(V + (X @ R_.T - X) * bend_share(W0, ao, "fore")[:, None] - real).max()))
save("g_more.json", out)
