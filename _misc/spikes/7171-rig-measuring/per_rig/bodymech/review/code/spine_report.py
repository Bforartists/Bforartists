"""print who rotates spine1/2/3 and how (from spine_live json); least-squares test of 'hips+chest' against per-joint spine targets."""
import json, sys, numpy as np
R = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/review/results/"
SP = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005", "DEF-spine.006"]
out = {}
for k in ("bm_jack", "bm_jill"):
    d = json.load(open(R + "spine_%s.json" % k)); print("=====", k, "deform bones", d["ndef"])
    for tb in ("DEF-spine.001", "DEF-spine.002", "DEF-spine.003"):
        print(" ", tb)
        for s in d["single"] + d["combo"]:
            b = s["bones"][tb]
            if b["ratio"] < 0.2: continue
            if abs(s["step"]) not in (0.05, 0.3): continue
            print("    %-16s ax%d step %+.2f ratio %.3f pivot %s nmoved %d" % (s["ctrl"], s["axis"], s["step"], b["ratio"], b["pivot"], s["nmoved"]))
    # least squares: targets = rotate exactly one of spine1/2/3 by 1 rad about each armature axis; controls = hips, chest (+ torso) ; residual
    J = d["jac"]; idx = [SP.index(n) for n in ("DEF-spine.001", "DEF-spine.002", "DEF-spine.003")]
    for ctrls in (("hips", "chest"), ("hips", "chest", "torso"), ("hips", "chest", "tweak_spine.001", "tweak_spine.002", "tweak_spine.003")):
        cols = [c for c in J if c.split(":")[0] in ctrls]
        A = np.array([np.concatenate([np.array(J[c][i]) for i in idx]) for c in cols]).T   # 9 x ncols
        sv = np.linalg.svd(A, compute_uv=False)
        rank = int((sv > 1e-3 * sv[0]).sum())
        res = []
        for j in range(3):
            for ax in range(3):
                t = np.zeros(9); t[3 * j + ax] = 1.0
                x, *_ = np.linalg.lstsq(A, t, rcond=None); r = np.linalg.norm(A @ x - t)
                res.append(round(float(r), 3))
        print("  LSQ controls %s: %d channels, rank %d of 9 spine1-3 rotation dof; residual for a unit target on one joint/axis (spine1 xyz, spine2 xyz, spine3 xyz): %s" % (ctrls, len(cols), rank, res))
        out.setdefault(k, {})[",".join(ctrls)] = dict(rank=rank, residual=res)
json.dump(out, open(R + "spine_lsq.json", "w"), indent=1)
