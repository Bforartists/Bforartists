"""lock scenarios K1a..K6. args: --scen K1a,K2 --var pin,Lw,Ll,Lk"""
import sys
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/scripts"))
import numpy as np, pinslib as pl, scen as sc
a = sys.argv[sys.argv.index("--") + 1:]
def opt(n, d): return a[a.index(n) + 1] if n in a else d
scens = opt("--scen", "K1a").split(","); vars_ = opt("--var", "pin,Lw,Ll,Lk").split(",")
R, m = pl.make_rig(limits=True); S = R.S
R.map["pins"]["parts"].update(sc.PARTS)
KS = sc.lock_scenarios(R)
for sn in scens:
    ks = KS[sn]; fz = [S.idx[n] for n in ks["lock"]["frozen"]]
    for vn in vars_:
        solver, pinned = sc.build_k_variant(R, vn, ks)
        recs = []; arrs = {k: [] for k in ("P0", "P1", "M0", "M1", "target", "start", "pin_j")}
        for lab, dname, tgt in ks["targets"]:
            pl.reset(R); pose = R.rest_pose(); dj = S.idx[dname]
            rec, _, ar = pl.run_drag(R, solver, pose, dj, tgt, pinned)
            jt = np.array(rec["joint_turn_all_deg"]); wt = np.array(rec["world_turn_all_deg"])
            rec["frozen_local_turn_max_deg"] = float(jt[fz].max()); rec["frozen_world_turn_max_deg"] = float(wt[fz].max())
            rec["frozen_local_turn_named"] = {S.names[j]: float(jt[j]) for j in fz if jt[j] > 0.05}
            rec["frozen_world_turn_named"] = {S.names[j]: float(wt[j]) for j in fz}
            rec["head_world_turn_deg"] = float(wt[S.idx[pl.mx("Head")]]); rec["head_local_turn_deg"] = float(jt[S.idx[pl.mx("Head")]])
            nonf = [j for j in S.dof_joints if j not in fz]
            rec["free_joint_turn_max_deg"] = float(jt[nonf].max()) if nonf else 0.0
            rec["label"] = lab; recs.append(rec)
            for k in arrs: arrs[k].append(ar[k] if k != "pin_j" else np.pad(ar[k], (0, 12 - len(ar[k])), constant_values=-1))
            nm = rec["named_move_mm"]
            print(sn, vn, lab, "miss %.1f | head %.0f hips %.0f chest %.0f handL %.0f footL %.0f footR %.0f | locked local %.2f world %.1f | free max turn %.0f | pin %.2f" % (
                rec["target_miss_mm"], nm["head"], nm["hips"], nm["chest"], nm["handL"], nm["footL"], nm["footR"], rec["frozen_local_turn_max_deg"], rec["frozen_world_turn_max_deg"], rec["free_joint_turn_max_deg"], rec["pin_move_max_mm"]), flush=True)
        pinlab = {p: sc.PART_LABEL[p] for p in pinned}
        meta = dict(scenario=sn, variant=vn, note=ks["note"], pinned=pinned, pin_labels=pinlab, targets=[t[0] for t in ks["targets"]], joint_names=S.names, records=recs,
                    lock=(ks["lock"] if vn != "pin" else None), lock_joint_ids=fz if vn != "pin" else [])
        pl.dump(pl.W + "results/%s_%s.json" % (sn, vn), meta)
        np.savez_compressed(pl.W + "results/npz/%s_%s.npz" % (sn, vn), **{k: np.array(v) for k, v in arrs.items()})
