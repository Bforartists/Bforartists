import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/scenes"))
import h60, json, numpy as np, bpy, time
import tentacle_wall as TW
A_ = sys.argv[sys.argv.index("--") + 1:]; OUT = A_[0]; M = A_[1] if len(A_) > 1 else None
G = h60.init("tube", OUT); E = G["E"]; C = G["C"]
t = time.time(); reps = TW.build(G, method=M)
print("build s", round(time.time() - t, 1)); print("counts", h60.counts()); cl = E.read(); print("contacts", [(c["jn"], c["a"], c["b"], c["e"], E.methods.get(c.key())) for c in cl])
for f, r in reps:
    if r: print(f, {k: v for k, v in r.items() if k in ("ms", "scope")}, {m: {kk: vv for kk, vv in d.items() if kk in ("keys", "dense_keys_whole", "n_frames", "iterations", "final_score", "hold_max_mm", "layer_keys", "worst_samples", "protected", "visible_vs_solve_max_mm", "end_keys", "failed")} for m, d in r["methods"].items()})
c = cl[0]; pl = E.plant_of(c)["loc"]
d = [h60.mm(h60.at(f) or G["R"].to_world(G["R"].joint_world()[0][h60.jidx("t12.tip")]), G["R"].to_world(pl)) for f in range(c["a"], c["e"] + 1)]
print("hold mm max", max(d), "mean", np.mean(d)); print("BYFRAME", [(c["a"]+i, round(x,2)) for i,x in enumerate(d) if x>0.3])
