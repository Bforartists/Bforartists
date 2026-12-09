"""Step-size and one-sided/two-sided evidence. Uses the Measurer of a measure module on every candidate channel with several step sizes and both signs.
usage: -- <rigkey> <module> <out.json>"""
import bpy, sys, os, json, time, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload, numpy as np
a = rigload.args(); key, modname, out = a[0], a[1], a[2]
M = importlib.import_module(modname)
rigload.open_rig(key); rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
m = M.Measurer(rig); m.setup(); cands, cs = m.candidates(); m.hide_on()
R0, H0 = m.baseline(); height, _, _ = m.height(H0)
m.eps_r = max(2e-5, 20 * m.noise_rot); m.eps_t = max(1e-6 * height, 20 * m.noise_pos)
ROTS = [0.002, 0.01, 0.05, 0.2, 0.5]; LOCS = [0.001, 0.005, 0.01, 0.05, 0.2]
res = dict(rig=key, noise_rot=m.noise_rot, noise_pos=m.noise_pos, height=height, n_cands=len(cands), rows=[])
ref = {}
t0 = time.perf_counter(); n0 = m.n_evals
data = {}
for c in cands:
    for kind, steps in (("rot", ROTS), ("loc", LOCS)):
        for i in range(3):
            if not c[kind][i]: continue
            for st in steps:
                step = st if kind == "rot" else st * height / m.Wscale
                for sg in (+1, -1):
                    rv, dp = m.nudge(c["name"], kind, i, R0, H0, step, sg)
                    data[(c["name"], kind, i, st, sg)] = (rv * sg / (st if kind == "rot" else st * height), dp * sg / (st if kind == "rot" else st * height))   # per-unit response, sign-corrected
m.hide_off(); bpy.context.view_layer.update()
res["evals"] = m.n_evals - n0; res["seconds"] = time.perf_counter() - t0
# analysis: per step, versus reference step
def moved(rv, dp): return (np.linalg.norm(rv, axis=1) * 1.0 > 0) , None
summ = {}
for kind, steps, refst in (("rot", ROTS, 0.05), ("loc", LOCS, 0.01)):
    keys = sorted({(k[0], k[2]) for k in data if k[1] == kind})
    for st in steps:
        jac = []; lin = []; clamp_plus = 0; clamp_minus = 0; asym = []; both_zero = 0; n = 0
        thr_r = 5e-5 / (st if kind == "rot" else st * height)    # response threshold per unit
        for (cn, i) in keys:
            rp, dpp = data[(cn, kind, i, st, +1)]; rm, dpm = data[(cn, kind, i, st, -1)]
            ref_p, ref_dp = data[(cn, kind, i, refst, +1)]
            def mv(rv, dp, step): 
                return (np.linalg.norm(rv, axis=1) * (st if kind == "rot" else st * height) > m.eps_r) | (np.linalg.norm(dp, axis=1) * (st if kind == "rot" else st * height) > m.eps_t)
            sp = mv(rp, dpp, st); sm = mv(rm, dpm, st)
            mr = mv(ref_p, ref_dp, refst)
            n += 1
            if not sp.any() and not sm.any(): both_zero += 1
            if sp.any() and not sm.any(): clamp_minus += 1
            if sm.any() and not sp.any(): clamp_plus += 1
            u = (sp | mr).sum()
            if u: jac.append((sp & mr).sum() / u)
            both = sp & mr
            if both.any():
                a1 = np.concatenate([rp[both].ravel(), dpp[both].ravel()]); b1 = np.concatenate([ref_p[both].ravel(), ref_dp[both].ravel()])
                lin.append(np.abs(a1 - b1).max() / (np.abs(b1).max() + 1e-12))
            if sp.any() and sm.any():
                a1 = np.concatenate([rp.ravel(), dpp.ravel()]); b1 = np.concatenate([rm.ravel(), dpm.ravel()])
                asym.append(np.abs(a1 - b1).max() / (np.abs(a1).max() + np.abs(b1).max() + 1e-12) * 2)
        summ["%s_%g" % (kind, st)] = dict(n_channels=n, moved_set_jaccard_vs_ref_mean=float(np.mean(jac)) if jac else None, jaccard_lt_1_count=int(sum(1 for j in jac if j < 0.999)),
            linearity_maxdev_median=float(np.median(lin)) if lin else None, linearity_maxdev_p95=float(np.percentile(lin, 95)) if lin else None,
            only_minus_moves=clamp_minus, only_plus_moves=clamp_plus, neither=both_zero, plus_minus_asym_median=float(np.median(asym)) if asym else None, plus_minus_asym_p95=float(np.percentile(asym, 95)) if asym else None, plus_minus_asym_gt_5pct=int(sum(1 for x in asym if x > 0.05)))
res["summary"] = summ
json.dump(res, open(out, "w"), indent=1)
print("STEPSTUDY", key, res["evals"], "evals", "%.1fs" % res["seconds"])
for k, v in summ.items(): print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()})
