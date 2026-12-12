"""Step 2 check + step 5 baseline: replay recorded instances in plain Python + numpy OUTSIDE Bforartists, from the neutral arrays only.
Run with Bforartists' own python (3.13, numpy 2.3.4): python replay_py.py <file.nsd> <out.json> [passes=3] [timing=1]
Compares with the recorded result (position, rotation) and times PuppetSolver.solve (the call only, same as the C++ time)."""
import sys, os, json, time, math
sys.path.insert(0, os.environ.get("NS_SCRIPTS", os.path.dirname(os.path.abspath(__file__))))
CODE = os.environ["PUPPET_CODE"]
sys.path.insert(0, CODE + "/solver")
sys.dont_write_bytecode = True
import numpy as np
import nsd, nspack
import solve_puppet as SP
from skel_gen import SkelGen
path, outp = sys.argv[1], sys.argv[2]; passes = int(sys.argv[3]) if len(sys.argv) > 3 else 3; timing = (sys.argv[4] != "0") if len(sys.argv) > 4 else True
recs = list(nsd.read_records(path)); hdr = recs[0][1]; K = float(hdr["K"]); nspack.set_globals(SP, hdr)
skel_rec = {int(d["sid"]): d for k, d in recs if k == 1}; skels = {sid: nspack.build_skeleton(SkelGen, d) for sid, d in skel_rec.items()}
calls = [d for k, d in recs if k == 2]
rows = []; times = [[] for _ in calls]
def ang(Wa, Wb):
    R = np.einsum("nji,njk->nik", Wa, Wb); w = np.stack([R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]], -1); tr = R[:, 0, 0] + R[:, 1, 1] + R[:, 2, 2]
    return np.degrees(np.arctan2(0.5 * np.linalg.norm(w, axis=1), 0.5 * (tr - 1)))
built = []
for q, d in enumerate(calls):
    S = skels[int(d["sid"])]
    sol = nspack.build_solver(SP, S, d); args, kw = nspack.build_args(SP, d); built.append((sol, args, kw))
for ps in range(passes if timing else 1):
    for q, d in enumerate(calls):
        sol, args, kw = built[q]
        t0 = time.perf_counter(); out = sol.solve(*args, **kw); dt = time.perf_counter() - t0
        times[q].append(dt * 1e6)
        if ps == 0:
            dp = float(np.abs(out.P - d["o.P"]).max()) / K * 1e3; da = float(ang(out.W, d["o.W"]).max()); drv = float(np.abs(out.rv - d["o.rv"]).max())
            rows.append(dict(idx=q, N=int(d["rv"].shape[0]), iters_rec=int(d["o.iters"]), iters_replay=int(out.iters), pos_mm=dp, rot_deg=da, rv=drv, cost_rec=float(d["o.cost"]), cost_replay=float(out.info["cost"]), rejected_rec=int(d["o.rejected"]), rejected_replay=int(out.info["rejected"]),
                             deadline_cut=bool(d["deadline_given"] and d["o.deadline_hit"]), rec_solve_us=float(d["py_solve_s"]) * 1e6))
for q, r in enumerate(rows): r["py_us_median"] = float(np.median(times[q])); r["py_us_min"] = float(np.min(times[q]))
json.dump(dict(file=path, python=sys.version, numpy=np.__version__, K=K, rows=rows, passes=passes), open(outp, "w"))
pos = np.array([r["pos_mm"] for r in rows]); rot = np.array([r["rot_deg"] for r in rows])
print("calls", len(rows), "max pos diff mm", pos.max(), "max rot diff deg", rot.max(), "iters differ", sum(r["iters_rec"] != r["iters_replay"] for r in rows), "median py us", np.median([r["py_us_median"] for r in rows]))
