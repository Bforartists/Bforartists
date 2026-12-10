"""run generic scenarios S1..S7 for variants. args: --scen S1,S2 --var D,B --lim 1"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/scripts"))
import numpy as np
import pinslib as pl, scen as sc
a = sys.argv[sys.argv.index("--") + 1:]
def opt(n, d): return a[a.index(n) + 1] if n in a else d
scens = opt("--scen", "S1").split(","); vars_ = opt("--var", "D").split(","); lim = opt("--lim", "1") == "1"; tag = opt("--tag", "")
R, m = pl.make_rig(limits=lim)
S = R.S
faces = pl.mesh_faces(); np.save(pl.W + "results/npz/faces.npy", faces)
SC = sc.scenarios(R)
R.map["pins"]["parts"].update(sc.PARTS)
for sn in scens:
    spec = SC[sn]
    for vn in vars_:
        solver = sc.build_variant(R, vn, spec["orient"])
        recs = []; arrs = {k: [] for k in ("P0", "P1", "M0", "M1", "target", "start", "pin_j")}
        for lab, dname, tgt in spec["targets"]:
            pl.reset(R); pose = R.rest_pose(); dj = S.idx[dname]
            rec, _, ar = pl.run_drag(R, solver, pose, dj, tgt, spec["pinned"])
            rec["label"] = lab; recs.append(rec)
            for k in arrs: arrs[k].append(ar[k] if k != "pin_j" else np.pad(ar[k], (0, 12 - len(ar[k])), constant_values=-1))
            print(sn, vn, lab, "miss %.1f pin %.3f head %.0f chest %.0f hips %.0f handL %.0f footL %.0f footR %.0f exc %.2f undo %.2e" % (
                rec["target_miss_mm"], rec["pin_move_max_mm"], *[rec["named_move_mm"][k] for k in ("head", "chest", "hips", "handL", "footL", "footR")], rec["limit_excess_max_deg"], rec["undo_joint_diff_mm"]), flush=True)
        meta = dict(scenario=sn, variant=vn, note=spec["note"], pinned=spec["pinned"], pin_labels={p: [sc.PART_LABEL[p][0], sc.PART_LABEL[p][1]] for p in spec["pinned"]},
                    orient=spec["orient"], targets=[t[0] for t in spec["targets"]], joint_names=S.names, records=recs)
        pl.dump(pl.W + "results/%s_%s%s.json" % (sn, vn, tag), meta)
        np.savez_compressed(pl.W + "results/npz/%s_%s%s.npz" % (sn, vn, tag), **{k: np.array(v) for k, v in arrs.items()})
