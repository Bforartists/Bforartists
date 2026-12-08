"""Extra checks on top of recompute.py: unit costs from the within-rig pairs, per-bone ranking, stability of the
per-bone model when one engine is left out. python pairs_fit.py (imports recompute.py, which prints its own report first)"""
import sys, io, contextlib
import numpy as np
sys.path.insert(0, "<work>/timing/check")
with contextlib.redirect_stdout(io.StringIO()):
    import recompute as R

md = R.md
F, M = R.F, R.M
# pairs that change the rig, not the add-on state; own_biped_drv -> prod is a different build, kept apart
P = [p for p in R.PAIRS if p[0] != "rigcreator_biped_addon_off" and p[1] != "own_prod_curl"]
for k in ("full", "frame"):
    X, y = [], []
    for a, b in P:
        X.append([F[b][c] - F[a][c] for c in ("bones", "cns", "drv", "hops")])
        y.append(md([M[b]["ik"][k][i] - M[a]["ik"][k][i] for i in range(5)]) * 1000)
    X, y = np.array(X, float), np.array(y)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    s2 = (res ** 2).sum() / (len(y) - 4)
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    print("PAIRS", k, "us per bone, cns, drv, hop:", np.round(beta, 2), "+-", np.round(se, 2), "residuals", np.round(res, 1))
    # without hops
    b3, *_ = np.linalg.lstsq(X[:, :3], y, rcond=None)
    r3 = y - X[:, :3] @ b3
    print("PAIRS no-hop model", k, np.round(b3, 2), "residuals", np.round(r3, 1), "rms %.1f vs %.1f" % (np.sqrt((r3 ** 2).mean()), np.sqrt((res ** 2).mean())))

# chain per-bone cost for comparison
print("plain chain us/bone frame %.2f update %.2f" % (R.chain_fit_f[0] * 1000, R.chain_fit_u[0] * 1000))

# per-bone ranking
for k in ("frame", "full"):
    rows = sorted(((md(M[r]["ik"][k]) / F[r]["bones"] * 1000, r) for r in R.ORDER), key=lambda x: x[0])
    print("per bone", k, [(r, round(v, 2)) for v, r in rows])

# per-bone model stability: us per bone ~ drv/bone + cns/bone + hops, update, leave one engine out
for name in ["without 962-bone template (23)"] + ["without " + e for e in ("rigify", "arp", "cloudrig", "mixamo", "own")] + ["legs only (12)", "bipeds only (12)"]:
    ids = [r for r in R.SUBSETS[name] if r != "rigcreator_biped_addon_off"]
    beta, se, r2 = R.fit_pb(ids, "full")
    print("per-bone model", name, "drv/bone %.2f+-%.2f cns/bone %.2f+-%.2f hops %.3f+-%.3f R2 %.2f" % (beta[1], se[1], beta[2], se[2], beta[3], se[3], r2))

# dilution: share of bones a rig keeps that nothing depends on (Auto-Rig Pro reference bones, from the findings)
for r, inert in (("arp_leg", 21), ("arp_light_leg", 7), ("arp_biped", 65), ("arp_light_biped", 27)):
    print("inert share", r, round(inert / F[r]["bones"] * 100), "%", "x plain upd", round(md(M[r]["ik"]["rr"]), 2), "frame", round(md(M[r]["ik"]["rf"]), 2))
