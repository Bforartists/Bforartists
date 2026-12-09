"""Linear model of the Rigify spine from the live Jacobian (spine_<rig>.json, 0.01 rad steps).
Joint 'local' rotation = rotation of a DEF-spine bone minus that of its parent DEF-spine bone (small angles, armature frame); hips joint = world rotation of DEF-spine.
Question: which per-joint spine poses can the visible controls (torso, hips, chest, neck, head) reach exactly? Least squares over all 7 spine joints x 3 axes (21 dof),
target = a unit local rotation on one joint/axis, all other joints 0."""
import json, numpy as np
R = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/review/results/"
SP = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005", "DEF-spine.006"]
JN = ["hips", "spine1", "spine2", "spine3", "neck(.004)", "neck2(.005)", "head"]
out = {}
for k in ("bm_jack", "bm_jill"):
    J = json.load(open(R + "spine_%s.json" % k))["jac"]; out[k] = {}
    def col(c):
        w = np.array(J[c]); loc = w.copy(); loc[1:] = w[1:] - w[:-1]; return loc.reshape(-1)
    print("=====", k)
    # per control: local joint rotation per rad (dominant axis magnitude) -> which joints it bends
    for c in sorted(J):
        if not any(c.startswith(x) for x in ("torso", "hips", "chest", "neck", "head", "tweak_spine.001", "tweak_spine.002")): continue
        l = col(c).reshape(7, 3); mags = np.linalg.norm(l, axis=1)
        print("  %-18s local bend per rad on %s" % (c, " ".join("%s=%.2f" % (JN[i], mags[i]) for i in range(7) if mags[i] > 0.02)))
    for name, ctrls in (("visible: torso hips chest neck head", ("torso", "hips", "chest", "neck", "head")), ("visible + spine tweaks", ("torso", "hips", "chest", "neck", "head", "tweak_spine", "tweak_spine.001", "tweak_spine.002", "tweak_spine.003", "tweak_spine.004", "tweak_spine.005"))):
        cols = [c for c in J if c.split(":")[0] in ctrls]
        A = np.array([col(c) for c in cols]).T
        sv = np.linalg.svd(A, compute_uv=False); rank = int((sv > 1e-2 * sv[0]).sum())
        res = {}
        for j in range(1, 4):
            for ax in range(3):
                t = np.zeros(21); t[3 * j + ax] = 1.0
                x, *_ = np.linalg.lstsq(A, t, rcond=1e-2)
                res["%s_ax%d" % (JN[j], ax)] = round(float(np.linalg.norm(A @ x - t)), 3)
        print("  [%s] %d channels, numerical rank %d of 21; residual for unit local target (0 = reachable, 1 = not at all): %s" % (name, len(cols), rank, res))
        out[k][name] = dict(rank=rank, residual=res, sv=[round(float(s), 4) for s in sv])
json.dump(out, open(R + "spine_lsq.json", "w"), indent=1)
