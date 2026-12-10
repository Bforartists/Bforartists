"""Review: table of the regress runs, v3 / v4 / v4.1 per map, and the list of rows where 4.1 is worse than v3 by more than 0.5 mm (miss or pinned move).
python cmp_reg.py <out dir> [prefix=reg]"""
import json, sys, os
O = sys.argv[1]; pre = sys.argv[2] if len(sys.argv) > 2 else "reg"
vers = ["v3", "v4", "v4_1"] + [v for v in sys.argv[3:]]
maps = ["T", "LIKO", "LIKOR"]
D = {}
for v in vers:
    for m in maps:
        p = os.path.join(O, "%s_%s_%s.json" % (pre, v, m))
        if os.path.exists(p): D[(v, m)] = {(r["start"], r["role"], r["size"]): r for r in json.load(open(p))["rows"]}
worse = []; summary = {}
for m in maps:
    print("\n=== map", m, " columns: miss mm v3 | v4 | v4.1   pinned mm v3 | v4.1   mesh mm v3 | v4.1   hidden basis turn of an overridden written control (deg, 4.1)")
    keys = list(D[("v3", m)].keys())
    for k in keys:
        a = D[("v3", m)][k]; b = D.get(("v4", m), {}).get(k, {}); c = D[("v4_1", m)][k]
        if "error" in a or "error" in c: print(k, "ERROR"); continue
        ov = max([x["basis_turn_deg"] for x in c["overridden_written"].values()] or [0.0])
        print("%-24s %-5s %-6s | %8.2f %8.2f %8.2f | %7.2f %7.2f | %8.2f %8.2f | %6.1f" % (k[0], k[1], k[2], a["miss_mm"], b.get("miss_mm", float("nan")), c["miss_mm"],
              a["pinned_moved_mm"], c["pinned_moved_mm"], a["mesh_max_mm"], c["mesh_max_mm"], ov))
        for q in ("miss_mm", "pinned_moved_mm"):
            if c[q] > a[q] + 0.5: worse.append(dict(map=m, start=k[0], role=k[1], size=k[2], what=q, v3=round(a[q], 2), v4_1=round(c[q], 2)))
    # summary per spine state group
    for grp in ("ik_", "both_ik", "mid", "fk_", "both_fk", "turn", "loc_", "mixed", "many"):
        ks = [k for k in keys if k[0].startswith(grp)]
        if not ks: continue
        s = {}
        for v in vers:
            if (v, m) not in D: continue
            s[v] = dict(miss_max=round(max(D[(v, m)][k]["miss_mm"] for k in ks), 2), pinned_max=round(max(D[(v, m)][k]["pinned_moved_mm"] for k in ks), 2),
                        hand_tiny_miss_max=round(max([D[(v, m)][k]["miss_mm"] for k in ks if k[2] in ("2mm", "1mm", "0.1mm")] or [0]), 2))
        summary["%s|%s" % (m, grp)] = s
print("\n=== 4.1 worse than v3 by more than 0.5 mm:", len(worse))
for w in worse: print(w)
print("\n=== summary by start group (max over starts and roles)")
for k, v in summary.items(): print(k, v)
json.dump(dict(worse=worse, summary=summary), open(os.path.join(O, "cmp_%s.json" % pre), "w"), indent=1)
