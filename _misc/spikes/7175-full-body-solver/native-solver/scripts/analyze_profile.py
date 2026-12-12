import json, sys, numpy as np
CATS = ["solver_inner", "staged", "read", "write", "eval"]
def stats(rows, key):
    v = np.array([r[key] for r in rows]); return v
def table(rows, name, base=False):
    tot = stats(rows, "total_ms"); out = [f"### {name}  (n={len(rows)})", "| part | median ms | p95 ms | mean ms | share of mean |", "|---|---|---|---|---|"]
    mean_tot = tot.mean(); parts = {}
    for c in CATS: parts[c] = stats(rows, c + "_ms")
    if base: parts["blender_frame_eval_baseline"] = stats(rows, "base_ms")
    acc = sum(parts.values()); parts["python_other"] = tot - acc
    names = {"solver_inner": "solver maths (PuppetSolver.solve, in-memory skeleton)", "staged": "staged solver bookkeeping (PuppetStaged.solve minus inner)", "read": "read the rig", "write": "write controls (Rig.write)", "eval": "Blender depsgraph update (vl.update)",
             "blender_frame_eval_baseline": "Blender frame_set evaluation without Live (baseline)", "python_other": "other Python (session, handler, contact logic, drag bookkeeping)"}
    for c, v in parts.items(): out.append(f"| {names[c]} | {np.median(v):.3f} | {np.percentile(v,95):.3f} | {v.mean():.3f} | {100*v.mean()/mean_tot:.1f} % |")
    out.append(f"| **total** | {np.median(tot):.3f} | {np.percentile(tot,95):.3f} | {mean_tot:.3f} | 100 % |")
    return "\n".join(out)
for f in sys.argv[1:]:
    R = json.load(open(f)); print(f"## {R['kind']}  N={R['N']} joints, ndof={R['ndof']}, {R['threads']}")
    print(table(R["drag_steps"], "interactive drag step (Drag.move)"))
    ds = R["drag_steps"]; print("inner solve calls per step: mean %.2f, substeps mean %.2f, write rounds mean %.2f" % (np.mean([r["inner_calls"] for r in ds]), np.mean([r["substeps"] for r in ds]), np.mean([r["rounds"] for r in ds])))
    hs = [h for h in R["hold_frames"] if h["solved"] > 0]
    print(table(hs, "contact-hold frame (frame_set, Live on, frames that solve)", base=True))
    print("inner solve calls per solved frame: mean %.1f; frames solved %d of %d" % (np.mean([r["inner_calls"] for r in hs]), len(hs), len(R["hold_frames"])))
