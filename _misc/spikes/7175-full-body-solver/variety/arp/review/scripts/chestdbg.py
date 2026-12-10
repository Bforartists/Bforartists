"""REVIEW: does the chest move when the hips are pinned? Solver only (move(), no budget, nothing written). usage: rr.sh <tag> <blend> chestdbg.py -- <map.json> <mode fk|keep>
Per pin set and direction: how far the chest moved toward a 100 mm target, the spine joints' turns, and the same with each staged-solver switch the kit has for the trunk."""
import sys, os, json, math
CODE = os.environ.get("PUPPET_CODE").replace("\\", "/")
for p_ in (CODE + "/solver", CODE): sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]; MP = A[0]; MODE = A[1] if len(A) > 1 else "fk"
R = pp.Rig(MP, os.environ.get("TEMP")); S = R.S; M = R.map
chest = M["roles"]["chest"]; hips = M["roles"]["hips"]; dj = S.idx[chest]
feet = [f for f in M["pins"]["default"]]
R.clear_animation(); R.reset_pose("fk" if MODE == "fk" else None); R.vl.update()
pose0 = R.read_pose()[0]
fwd, up, lat = R.fwd, R.up, R.lat
print("TRUNK", [(n, np.round(S.P0[S.idx[n]], 3).tolist()) for n in S.names if S.idx[n] <= dj or n == chest][:6])
import solve_puppet as SP
print("STAGES", {k: ([S.names[i] for i in v] if isinstance(v, (list, set)) else (S.names[v] if isinstance(v, int) else v)) for k, v in SP.derive_stages(S, R.up).items()})
out = []
for solver_name in ("puppet", "press_e+"):
    slv = R.make_solver(solver_name)
    for plab, specs in [("none", []), ("hips both", [dict(joint=hips, kind="both")]), ("hips loc", [dict(joint=hips, kind="loc")]),
                        ("feet both", [dict(joint=f, kind="both") for f in feet]), ("feet + hips both", [dict(joint=f, kind="both") for f in feet] + [dict(joint=hips, kind="both")])]:
        for dlab, d in [("fwd", fwd), ("side", lat), ("back", -fwd), ("down", -up)]:
            s = pp.DragSession(R, slv, MODE, pinned=[]).press(pose0.copy(), dj, pin_specs=specs, locks=[], authored=False)
            t = pose0.P[dj] + 0.10 * d * R.K
            p = s.move(t); R.clear_base()
            moved = float(np.linalg.norm(p.P[dj] - pose0.P[dj]) * 1e3 / R.K); miss = float(np.linalg.norm(p.P[dj] - t) * 1e3 / R.K)
            turns = {n: round(math.degrees(float(np.linalg.norm(p.rv[S.idx[n]] - pose0.rv[S.idx[n]]))), 2) for n in S.names if S.idx[n] < dj or n == chest if not S.is_end[S.idx[n]]}
            hips_mv = float(np.linalg.norm(p.P[S.idx[hips]] - pose0.P[S.idx[hips]]) * 1e3 / R.K)
            out.append(dict(solver=solver_name, pins=plab, dir=dlab, chest_moved_mm=round(moved, 1), miss_mm=round(miss, 1), hips_moved_mm=round(hips_mv, 2), turns_deg=turns))
            print("CH", json.dumps(out[-1]))
json.dump(out, open(os.path.join(os.environ.get("TEMP"), "..", "..", "results", "chestdbg_%s.json" % os.path.basename(MP).split(".")[0]), "w"), indent=1)
print("DONE")
