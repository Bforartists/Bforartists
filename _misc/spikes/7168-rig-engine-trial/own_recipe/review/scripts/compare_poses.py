"""Compare two pose_probe outputs (same mesh vertex order). Plain Python.
  python compare_poses.py <a.json> <b.json> <vg_a.json> <out.json>
"""
import json, sys, math, statistics
A = json.load(open(sys.argv[1]))
B = json.load(open(sys.argv[2]))
VG = json.load(open(sys.argv[3]))["dominant_group"]
out = {"a": sys.argv[1], "b": sys.argv[2], "poses": {}, "sweeps": {}}


def d(p, q):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(p, q)))


def stepinfo(row):
    st = row["bone_steps"]
    js = [s[0] for s in st]
    med = statistics.median(js)
    i = max(range(len(js)), key=lambda k: js[k])
    return {"max_step_mm": js[i], "at_step": i + 1, "bone": st[i][1], "median_step_mm": med,
            "max_over_median": round(js[i] / med, 2) if med > 0.01 else None}


for name in A["poses"]:
    a, b = A["poses"][name], B["poses"][name]
    dv = [d(p, q) * 1000 for p, q in zip(a["verts"], b["verts"])]
    i = max(range(len(dv)), key=lambda k: dv[k])
    by = {}
    for k, x in enumerate(dv):
        g = VG[k] or "-"
        by[g] = max(by.get(g, 0), x)
    top = sorted(by.items(), key=lambda kv: -kv[1])[:4]
    out["poses"][name] = {
        "vertex_diff_max_mm": round(dv[i], 1), "where": VG[i], "vertex": i,
        "vertex_diff_median_mm": round(statistics.median(dv), 1),
        "top_regions": [[g, round(x, 1)] for g, x in top],
        "a": {k: a[k] for k in ("floor_min_z_mm", "min_edge_ratio", "volume_change_pct")} | {"edge_where": VG[a["min_edge_ratio_edge"][0]] if a["min_edge_ratio_edge"] else None, "steps": stepinfo(a), "limbs": a["limbs"]},
        "b": {k: b[k] for k in ("floor_min_z_mm", "min_edge_ratio", "volume_change_pct")} | {"edge_where": VG[b["min_edge_ratio_edge"][0]] if b["min_edge_ratio_edge"] else None, "steps": stepinfo(b), "limbs": b["limbs"]},
    }
for name in A.get("sweeps", {}):
    rows = []
    for ra, rb in zip(A["sweeps"][name]["rows"], B["sweeps"][name]["rows"]):
        rows.append([ra["deg"], ra.get("max_vertex_step_mm"), rb.get("max_vertex_step_mm"),
                     ra.get("ring_step_deg"), rb.get("ring_step_deg")])
    out["sweeps"][name] = {"cols": "deg, a max vertex step mm, b max vertex step mm, a ring steps, b ring steps",
                           "rows": rows, "ring_vertices_a": A["sweeps"][name]["ring_vertices"]}
json.dump(out, open(sys.argv[4], "w"), indent=1)
for n, r in out["poses"].items():
    print("%-28s diff max %6.1f mm (%s) med %5.1f | A floor %7s edge %5s(%s) vol %6s step %5.1f/%5.1f @%s %s | B floor %7s edge %5s(%s) vol %6s step %5.1f/%5.1f @%s %s" % (
        n, r["vertex_diff_max_mm"], r["where"], r["vertex_diff_median_mm"],
        r["a"]["floor_min_z_mm"], r["a"]["min_edge_ratio"], r["a"]["edge_where"], r["a"]["volume_change_pct"],
        r["a"]["steps"]["max_step_mm"], r["a"]["steps"]["median_step_mm"], r["a"]["steps"]["at_step"], r["a"]["steps"]["bone"],
        r["b"]["floor_min_z_mm"], r["b"]["min_edge_ratio"], r["b"]["edge_where"], r["b"]["volume_change_pct"],
        r["b"]["steps"]["max_step_mm"], r["b"]["steps"]["median_step_mm"], r["b"]["steps"]["at_step"], r["b"]["steps"]["bone"]))
for n, s in out["sweeps"].items():
    print("SWEEP", n, "ring vertices", s["ring_vertices_a"])
    for row in s["rows"]:
        print("   ", row)
