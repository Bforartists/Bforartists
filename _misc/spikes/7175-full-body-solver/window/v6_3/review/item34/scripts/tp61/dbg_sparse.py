import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
OUT = sys.argv[sys.argv.index("--") + 1]
G = scn61.open_scene("sparse_plain", OUT); C, R, S, E = G["C"], G["R"], G["S"], G["E"]
import puppet_v61_live as LIVE
c0 = E.holding()[0]; j = rv.jidx(c0["jn"])
LIVE.S["on"] = False; rv.at(5); pl = rv.Pw()[j].copy(); LIVE.S["on"] = True; LIVE.mark_dirty()
rv.log("STATE", LIVE.S["state"], "anim", len(LIVE.S["anim"]), "controls", len(LIVE.S["controls"]), "hold", [(k["jn"], k["a"], k["e"]) for k in LIVE.S["hold"]])
for f in (10, 10, 12, 7, 10):
    rv.at(f); rv.log("F", f, "err", round(rv.mm(rv.Pw()[j], pl), 2), "lw", len(LIVE.S["lw"]), "solved", LIVE.S["solved"], LIVE.S["last_error"])
c = LIVE.core(); rv.log("miss?", )
import puppet_v60_build as B
rv.at(10); LIVE.S["busy"] += 1
LIVE.clean(C); ctx = B.make_ctx(C, 10, LIVE.S["hold"], [], LIVE.S["locks"]); r = B.solve_at(ctx, 10.0, here=True)
rv.log("SOLVE", None if r is None else (round(r["miss"], 3), {k: np.round(v["loc"], 3).tolist() if v["loc"] is not None else None for k, v in r["pins"].items()}))
P, D = R.joint_world(); rv.log("pre-restore joint err", round(rv.mm(R.to_world(P[j]), pl), 2))
R.restore(r["snap"]); P, D = R.joint_world(); rv.log("post-restore joint err", round(rv.mm(R.to_world(P[j]), pl), 2), "plant", np.round(pl, 4).tolist(), "E.plants", {k: np.round(v["loc"], 4).tolist() for k, v in E.plants.items()})
