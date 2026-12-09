import json, os, sys
R = r"D:\bfa_spikes_work\7176-native\results"
def L(n):
    p = os.path.join(R, n)
    return json.load(open(p)) if os.path.exists(p) else None
rows = ["S", "M", "L", "cartoon", "bodymech", "sky", "rain"]
print("## per ghost ms (median of rounds, min in brackets); evaluation + read of the result, 5 ghosts")
cols = ["native_alive", "native_alive_cap0", "native_fresh", "playhead", "hidden", "hidden_simplify0", "native_bones", "native_bones_graph"]
print("char | " + " | ".join(cols))
for k in rows:
    c = L("compare_%s.json" % k)
    if not c: print(k, "missing"); continue
    med = c["per_5_ghosts_ms_median"]; mn = c["per_5_ghosts_ms_min"]
    print(k + " | " + " | ".join("%.2f (%.2f)" % (med[x] / 5, mn[x] / 5) for x in cols))
print("\n## build / first fill / pose edit / mem")
for k in rows:
    b = L("bench_%s.json" % k)
    if not b: print(k, "missing"); continue
    print(k, "build_first %.1f build_med %.1f rebuild_in_place %.1f mem_mib %.1f first_fill_5 %.1f later_fill_5 %.1f pose_edit_fill_5 %.1f fresh_5 %.1f exact %s poseedit_exact %s" % (
        b["build_ms_first"], b["build_ms_median_rest"], b["rebuild_in_place_median_ms"], b["build_mem_mib"], b["first_fill"]["total_ms"][0], b["later_fills_median_ms"], b["fill_after_pose_edit_ms"], b["fresh_total_median_ms"],
        set(b["exact_vs_playhead_max_diff"].values()), set(b["pose_edit_seen_by_cache_max_diff"].values())))
print("\n## handlers / catch-up")
for k in rows:
    c = L("compare_%s.json" % k)
    if not c: continue
    md = lambda x: sorted(x)[len(x)//2]
    print(k, "native", c["handlers_native"], "playhead", c["handlers_playhead"], "hidden", c["handlers_hidden"], "catchup hidden %.2f ms playhead %.2f ms" % (md(c["raw"]["hidden_main_catchup"][1:]), md(c["raw"]["playhead_main_catchup"][1:])))
