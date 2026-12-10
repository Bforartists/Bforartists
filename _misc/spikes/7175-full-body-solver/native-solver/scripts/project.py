"""Step 6: projection of a frame of live contact holds (and of an interactive drag step) with a native inner solve. Inputs: the measured split (out/prof_*_r{1,2}) and the measured per-call speed-up (out/bench).
Everything marked MEASURED comes from those files; everything marked ESTIMATE is an assumption written next to it."""
import json, csv, os, numpy as np
W = os.environ["NS_WORK"] + "/out"
CALL_US = float(os.environ.get("NATIVE_CALL_US", "50"))   # ESTIMATE: Python -> native call cost per inner solve call (argument arrays in, result arrays out)
RW_MS = float(os.environ.get("NATIVE_RW_MS", "0.10"))    # ESTIMATE: read the rig + write the controls natively, per solve (30 joints: matrices of the bones, a few dozen control values)
md = []; res = {}
for kind_key, label in (("hold_frames", "contact-hold frame (a frame inside a contact, Live on)"), ("drag_steps", "interactive drag step")):
    md.append(f"\n### Projection: {label}\n")
    md.append("| rig | today (Python) ms | native inner solve only ms | + staged logic native ms | + read/write native, other Python stays ms | lower bound: only Blender's evaluation + native solve ms | fps today | fps native inner | fps + staged | fps + read/write | fps lower bound |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for rig in ("tentacle", "plain", "rigify"):
        rows = []
        for r in (1, 2):
            R = json.load(open(f"{W}/prof_{rig}_r{r}/profile_{rig}.json")); rows += R[kind_key]
        if kind_key == "hold_frames": rows = [h for h in rows if h["solved"] > 0]
        m = lambda k: float(np.mean([x[k] for x in rows]))
        tot, sol, stg, rd, wr, ev = m("total_ms"), m("solver_inner_ms"), m("staged_ms"), m("read_ms"), m("write_ms"), m("eval_ms"); base = m("base_ms") if kind_key == "hold_frames" else 0.0
        calls = m("inner_calls"); other = tot - sol - stg - rd - wr - ev - base
        kind = "hold" if kind_key == "hold_frames" else "drag"
        T = json.load(open(f"{W}/bench_summary.json"))["timing"][f"{rig}_{kind}"]
        # mean based speed-up of the inner solve (sum over the recorded calls)
        pys = []; cps = []
        for r in (1, 2, 3):
            pj = f"{W}/bench/{rig}_{kind}_r{r}_py.json"; cc = f"{W}/bench/{rig}_{kind}_r{r}_cpp.csv"
            if os.path.exists(pj) and os.path.exists(cc):
                pys.append(np.mean([x["py_us_median"] for x in json.load(open(pj))["rows"]])); cps.append(np.mean([float(x["cpp_us_median"]) for x in csv.DictReader(open(cc))]))
        sp = float(np.median([a / b for a, b in zip(pys, cps)]))
        # inside Blender the same calls cost this much more or less than in the outside replay (the profile ran inside Blender)
        sol_native = sol / sp + calls * CALL_US * 1e-3
        A = tot; Bn = tot - sol + sol_native; C = Bn - stg + 0.0; D1 = C - rd - wr + RW_MS; D2 = ev + base + sol / sp + RW_MS
        res[f"{rig}_{kind}"] = dict(mean_total=A, solver=sol, staged=stg, read=rd, write=wr, eval=ev, baseline=base, other=other, inner_calls=calls, speedup_mean=sp, native_inner=sol_native, A=A, B=Bn, C=C, D1=D1, D2=D2)
        f = lambda v: 1000.0 / v
        md.append(f"| {rig} | {A:.1f} | {Bn:.1f} | {C:.1f} | {D1:.1f} | {D2:.2f} | {f(A):.0f} | {f(Bn):.0f} | {f(C):.0f} | {f(D1):.0f} | {f(D2):.0f} |")
    md.append("\nParts of today's mean, ms (MEASURED, inside Bforartists, repeats 1 and 2 pooled): solver / staged logic / read / write / Blender update / frame baseline / other Python / inner calls per frame")
    for rig in ("tentacle", "plain", "rigify"):
        x = res[f"{rig}_{'hold' if kind_key=='hold_frames' else 'drag'}"]
        md.append(f"* {rig}: {x['solver']:.2f} / {x['staged']:.2f} / {x['read']:.2f} / {x['write']:.2f} / {x['eval']:.2f} / {x['baseline']:.2f} / {x['other']:.2f} / {x['inner_calls']:.1f}; solve speed-up used (mean of inner calls, C++ double): {x['speedup_mean']:.1f}x")
open(f"{W}/projection.md", "w").write("\n".join(md)); json.dump(res, open(f"{W}/projection.json", "w"), indent=1); print("\n".join(md))
