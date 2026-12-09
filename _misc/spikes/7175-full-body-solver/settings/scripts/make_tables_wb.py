import json, os, numpy as np
R = "D:/bfa_spikes_work/7175-settings/results/"
names = {"rigify": "Rigify human", "sky": "sky", "cartoon": "cartoon character", "rain": "Rain v2", "mrb": "MrBHead", "mixamo": "Mixamo X Bot", "bm_meta": "Body Mechanics metarig", "bm_jack": "Body Mechanics Jack", "bm_jill": "Body Mechanics Jill", "doll": "wooden doll"}
def get(tag, rig):
    f = R + ("%s_%s.json" if tag.startswith("ord_") else "wb_%s_%s.json") % (tag, rig)
    if not os.path.exists(f): return None
    d = json.load(open(f)); return {r["drag"]: r for r in d["runs"]}, d
def g(r, *path):
    for p in path:
        if r is None: return None
        r = r.get(p) if isinstance(r, dict) else None
    return r
def fm(v, n=1): return "-" if v is None else ("%.*f" % (n, v))
out = []
# ---- order experiment
out.append("**Write order experiment** (ankle 69 deg, new weights, so the solver is the same in every row). Worst deform-joint error against the solver pose, mm (max over 300 steps), then mean on the mesh (mm), rig updates per step.\n")
out.append("| rig | write rule | D1 joint max | D1 mesh max | D3 joint max | D3 mesh max | D5 joint max | D5 mesh max | updates/step | ms/step (D1) |"); out.append("|---|---|---|---|---|---|---|---|---|---|")
labels = {"spike": "spike (bone-parent order; one rewrite if stale; rig's own residual passes)", "order": "dependency order, same passes as spike", "fixed1": "dependency order, 1 pass", "fixed2": "dependency order, 2 passes", "fixed3": "dependency order, 3 passes", "stable": "dependency order, repeat until frames agree (rule)"}
for rig in ("rigify", "bm_jack", "bm_jill"):
    for wm in ("spike", "order", "fixed1", "fixed2", "fixed3", "stable"):
        x = get("ord_" + wm, rig)
        if not x: continue
        rr = x[0]
        mm = lambda d, k="vs_solver_max": g(rr.get(d), "mesh_mm", k, "max")
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s | %.2f | %s |" % (names[rig], labels[wm], fm(g(rr.get("D1"), "joint_mm", "worst_joint", "max"), 2), fm(mm("D1")), fm(g(rr.get("D3"), "joint_mm", "worst_joint", "max"), 2), fm(mm("D3")), fm(g(rr.get("D5"), "joint_mm", "worst_joint", "max"), 2), fm(mm("D5")), np.mean([rr[d]["passes_per_step"] for d in rr]), fm(g(rr.get("D1"), "ms", "total_median"))))
open(R + "tables_order.md", "w").write("\n".join(out)); print("\n".join(out))

# ---- before / after
def ba_tables(tags, labels, drags=("D1", "D2", "D3", "D3s", "D4", "D5"), rigs=None):
    rigs = rigs or list(names)
    out = []
    def sec(title, f, note=""):
        out.append("\n**%s**%s\n" % (title, note))
        out.append("| rig | " + " | ".join("%s %s" % (d, l) for d in drags for l in labels) + " |"); out.append("|---|" + "---|" * (len(drags) * len(labels)))
        for rig in rigs:
            row = []
            for d in drags:
                for t in tags:
                    x = get(t, rig); rr = x[0].get(d) if x else None
                    row.append(f(rr))
            out.append("| %s | %s |" % (names[rig], " | ".join(row)))
    sec("Mesh error against the solver pose, worst vertex over 300 steps, mm (vertices >= 95 % on one joint where there are any, else all attributed vertices)", lambda r: fm(g(r, "mesh_mm", "rigid95_max", "max") if g(r, "mesh_mm", "rigid95_max") else g(r, "mesh_mm", "vs_solver_max", "max")))
    sec("Mesh error, mean over vertices and steps, mm", lambda r: fm(g(r, "mesh_mm", "vs_solver_mean", "mean"), 2))
    sec("Dragged part on the mesh: mean distance of its vertices from where the target puts them, mm", lambda r: fm(g(r, "mesh_mm", "drag_landing_mean", "mean")))
    sec("Pinned foot on the mesh: largest displacement of foot and toe vertices from rest, mm", lambda r: fm(g(r, "mesh_mm", "foot_slip_max", "max")))
    sec("Pinned hands on the mesh (D5 only): largest displacement of hand vertices, mm", lambda r: fm(g(r, "mesh_mm", "hand_slip_max", "max")) if r and r["drag"] == "D5" else "-")
    sec("Deform joints against the solver pose, worst joint, max over steps, mm", lambda r: fm(g(r, "joint_mm", "worst_joint", "max"), 2))
    sec("Pinned feet on the joints (deform bone heads against the pin), max mm", lambda r: fm(g(r, "joint_mm", "feet_vs_pin", "max"), 2))
    sec("Solver iterations per solve, mean (max)", lambda r: "-" if r is None else "%.1f (%d)" % (r["solver_iters"]["mean"], r["solver_iters"]["max"]))
    sec("Rig updates per step", lambda r: "-" if r is None else "%.1f" % r["passes_per_step"])
    sec("ms per step (solve + write + updates, full rig with its modifiers; min over runs of the per-run median)", lambda r: fm(g(r, "ms", "total_median_min_of_runs")))
    return out
if __name__ == "__main__" and os.environ.get("BA"):
    tags = os.environ["BA"].split(","); labels = os.environ.get("BAL", "before,after").split(",")
    o = ba_tables(tags, labels); open(R + "tables_beforeafter.md", "w").write("\n".join(o)); print("\n".join(o))

# ---- compact before -> after (recommended) / after (ankle 69) per drag
def compact(tags=("F_before", "F_after", "F_wide"), drags=("D1", "D2", "D3", "D3s", "D4", "D5"), rig_override=None):
    out = []
    mets = [("mesh worst vertex mm", lambda r: fm(g(r, "mesh_mm", "rigid95_max", "max") if g(r, "mesh_mm", "rigid95_max") else g(r, "mesh_mm", "vs_solver_max", "max"))),
            ("mesh mean mm", lambda r: fm(g(r, "mesh_mm", "vs_solver_mean", "mean"), 2)),
            ("dragged part on mesh mm", lambda r: fm(g(r, "mesh_mm", "drag_landing_mean", "mean"))),
            ("foot slip on mesh mm", lambda r: fm(g(r, "mesh_mm", "foot_slip_max", "max"))),
            ("hand slip on mesh mm (D5)", lambda r: fm(g(r, "mesh_mm", "hand_slip_max", "max")) if r and r["drag"] == "D5" else "-"),
            ("joints worst mm", lambda r: fm(g(r, "joint_mm", "worst_joint", "max"), 2)),
            ("solver iters mean", lambda r: fm(g(r, "solver_iters", "mean"))),
            ("rig updates/step", lambda r: fm(g(r, "passes_per_step"))),
            ("ms/step", lambda r: fm(g(r, "ms", "total_median_min_of_runs")))]
    rigs = list(names) + ["doll_lib", "doll_main"]
    nm = dict(names); nm["doll_lib"] = "wooden doll (libraries.load route, Lite build)"; nm["doll_main"] = "wooden doll (libraries.load route, main build: the spike's route)"
    for d in drags:
        out.append("\n**%s** (cells: spike settings -> recommended settings / recommended with ankle 69 deg)\n" % d)
        out.append("| rig | " + " | ".join(m[0] for m in mets) + " |"); out.append("|---|" + "---|" * len(mets))
        for rig in rigs:
            xs = [get(t, rig) for t in tags]
            if not any(xs): continue
            cells = []
            for mname, f in mets:
                vals = [f(x[0].get(d)) if x else "-" for x in xs]
                cells.append("%s -> %s / %s" % tuple(vals))
            out.append("| %s | %s |" % (nm[rig], " | ".join(cells)))
    return out
if __name__ == "__main__" and os.environ.get("COMPACT"):
    o = compact(); open(R + "tables_compact.md", "w").write("\n".join(o)); print("\n".join(o))

def metric_tables(tags=("F_before", "F_after", "F_wide"), drags=("D1", "D2", "D3", "D3s", "D4", "D5")):
    out = []
    mets = [("Error ON THE MESH: worst vertex over the 300 steps, mm (vertex positions against the solver pose; vertices >= 95 % on one joint where the rig has them, else all attributed vertices)", lambda r: fm(g(r, "mesh_mm", "rigid95_max", "max") if g(r, "mesh_mm", "rigid95_max") else g(r, "mesh_mm", "vs_solver_max", "max"))),
            ("Error on the mesh: mean over attributed vertices and steps, mm", lambda r: fm(g(r, "mesh_mm", "vs_solver_mean", "mean"), 2)),
            ("Dragged part ON THE MESH: mean distance of its vertices from where the target puts them, mm (this is solver miss plus write-back error)", lambda r: fm(g(r, "mesh_mm", "drag_landing_mean", "mean"))),
            ("Pin slip ON THE MESH, feet: largest displacement of foot and toe vertices from rest, mm", lambda r: fm(g(r, "mesh_mm", "foot_slip_max", "max"))),
            ("Pin slip on the mesh, hands (D5 only), mm", lambda r: fm(g(r, "mesh_mm", "hand_slip_max", "max")) if r and r["drag"] == "D5" else "-"),
            ("Pin slip on the joints, feet (deform bone heads against the pin), max mm", lambda r: fm(g(r, "joint_mm", "feet_vs_pin", "max"), 2)),
            ("Deform joints against the solver pose: worst joint, max mm", lambda r: fm(g(r, "joint_mm", "worst_joint", "max"), 2)),
            ("Solver iterations per solve, mean", lambda r: fm(g(r, "solver_iters", "mean"))),
            ("Rig updates per step (write passes)", lambda r: fm(g(r, "passes_per_step")))]
    rigs = list(names) + ["doll_main"]
    nm = dict(names); nm["doll"] = "wooden doll (Lite build)"; nm["doll_main"] = "wooden doll (main build, spike route)"
    for title, f in mets:
        out.append("\n**%s**\n(cells: spike settings -> recommended / recommended with ankle 69 deg)\n" % title)
        out.append("| rig | " + " | ".join(drags) + " |"); out.append("|---|" + "---|" * len(drags))
        for rig in rigs:
            xs = [get(t, rig) for t in tags]
            if not any(xs): continue
            row = []
            for d in drags:
                vals = [f(x[0].get(d)) if x else "-" for x in xs]
                row.append("%s -> %s / %s" % tuple(vals))
            out.append("| %s | %s |" % (nm[rig], " | ".join(row)))
    # timing
    out.append("\n**ms per step, D1, timing pass only** (no read-back, no probe, modifiers on, one process at a time, other jobs may have run on the machine: min over 5 runs of the per-run median of 300 steps)\n")
    out.append("| rig | spike settings: ms (updates/step) | recommended: ms (updates/step) | solver ms per solve before -> after |"); out.append("|---|---|---|---|")
    for rig in rigs:
        b = get("T_before", rig); a = get("T_after", rig)
        if not b or not a: continue
        b = b[0]["D1"]; a = a[0]["D1"]
        out.append("| %s | %.1f (%.1f) | %.1f (%.1f) | %.2f -> %.2f |" % (nm[rig], b["ms"]["total_median_min_of_runs"], b["passes_per_step"], a["ms"]["total_median_min_of_runs"], a["passes_per_step"], b["ms"]["solve_median"], a["ms"]["solve_median"]))
    return out
if __name__ == "__main__" and os.environ.get("METRICS"):
    o = metric_tables(); open(R + "tables_metrics.md", "w").write("\n".join(o)); print("\n".join(o))
