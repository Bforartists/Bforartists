"""REVIEW: is the share rule's Jacobian (solve_puppet.py:240-258) consistent with its residual? Finite differences through the solver's own update (_apply) on bent poses, T12 with a share group.
And: what the share rule does to an S-shaped bend (the cost of an S vs an even bend of the same chain), compared with the posture prior's weight."""
import sys, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/scripts"))
import bpy, numpy as np
import tlr as tl
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/")
m = json.load(open(RV + "maps/T12__tentacle.json"))
G = tl.init("T12", map_override=m); S = G["S"]; SOLV = G["SOLV"]
inn = SOLV.inner(S.idx["t12.tip"])
from solve_puppet import Reference, fk_fast
rng = np.random.default_rng(1); out = []
ref = Reference.rest(S)
for amp in (0.0, 0.2, 0.5, 1.0):
    rv = np.zeros((S.N, 3))
    for j in S.dof_joints: rv[j] = rng.normal(size=3) * amp
    root = S.P0[0].copy(); P, W, L = fk_fast(S, root, rv)
    Jb, e = inn._share_rows(W, rv, ref)
    nd = inn.ndof; eps = 1e-6; Jn = np.zeros_like(Jb)
    for c in range(3, nd):
        d = np.zeros(nd); d[c] = eps
        r2, rv2 = inn._apply(root, rv, W, d, clamp=False)[:2]
        P2, W2, L2 = fk_fast(S, r2, rv2); e2 = inn._share_rows(W2, rv2, ref)[1]
        Jn[:, c] = -(e2 - e) / eps
    err = float(np.abs(Jn[:, 3:] - Jb[:, 3:]).max()); scale = float(np.abs(Jn[:, 3:]).max())
    out.append(dict(pose_amp_rad=amp, jac_max_abs_err=round(err, 6), jac_max=round(scale, 4), rel=round(err / max(scale, 1e-12), 4)))
    print("JAC", json.dumps(out[-1]), flush=True)
# the weights: share term vs posture prior of the trunk group at full participation (mu x 30), per rad^2
mu = inn.mu
res = dict(jacobian=out, mu=mu, prior_weight_g3=mu * 30.0, prior_weight_root=mu * 300.0, share_w_map=SOLV.inner(-1).share_w,
           note="share cost = share_w * sum |change - group mean|^2 (solve_puppet.py:260-264); posture prior = mu * k * |change|^2 (:228-237)")
# cost of an S bend vs an even C bend of the same total turning (11 joints, 10 deg each about one axis)
k = 11; even = np.full(k, math.radians(10)); s_ = np.concatenate([np.full(k // 2 + 1, math.radians(10)), np.full(k - k // 2 - 1, -math.radians(10))])
for nm, b in (("even C", even), ("S", s_)):
    res["cost_" + nm] = dict(prior=round(float(mu * 30 * np.sum(b ** 2)), 6), share_w300=round(float(300 * np.sum((b - b.mean()) ** 2)), 4), share_w1=round(float(1 * np.sum((b - b.mean()) ** 2)), 5))
print("SHARE", json.dumps(res), flush=True)
json.dump(res, open(RV + "out/q_share.json", "w"), indent=1)
print("DONE")
