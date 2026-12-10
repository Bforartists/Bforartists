import json, glob, sys
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/out/")
def L(od, test):
    out = []
    for f in glob.glob(W + od + "/rv51_*.json"):
        d = json.load(open(f)); out += d.get(test, []) if isinstance(d.get(test), list) else ([d[test]] if test in d else [])
    return out
def path(od):
    rows = L(od, "path")
    for r in sorted(rows, key=lambda r: r["case"]):
        rt = r["routes"]; worst = max(((k, v["before_release_joints_mm"]) for k, v in rt.items()), key=lambda x: x[1])
        print("  %-30s worst route before release: %-20s %7.2f mm joints; after release mesh %6.2f mm; miss straight %.1f" % (r["case"], worst[0], worst[1], max(v["after_release_mesh_mm"] for v in rt.values()), rt["straight"]["miss_mm"]))
def valley(od):
    for r in sorted(L(od, "valley"), key=lambda r: r["case"]):
        print("  %-42s still: change/move max %.2f mm spread %.2f | creep 2nd diff p95 %.2f max %.2f | creep ratio max %.1f | pops after %d" % (r["case"], r["hold_change_per_move_mm"]["max"], r["hold_spread_mm"], r["creep_second_diff_mm"]["p95"], r["creep_second_diff_mm"]["max"], r["creep_ratio"]["max"], len(r["pops_after"])))
def reach(od):
    for r in L(od, "reach"):
        sw = r["sweep"]; fm = {x["delta_mm"]: x["miss_after_release_mm"] for x in r["fresh"]}
        print("  %-18s sweep: max miss %.1f backwards %d pops %d worst %.1f mm/%.1f deg | fresh miss +0/10/30/60/100: %s" % (r["pins"], sw["max_miss_mm"], sw["backwards_moves"], len(sw["pops"]), max([p["jump_mm"] for p in sw["pops"]] or [0]), max([p["deg"] for p in sw["pops"]] or [0]), [fm.get(k) for k in (0.0, 10.0, 30.0, 60.0, 100.0)]))
def stress(od):
    for r in L(od, "stress"): print("  %-32s one move %6.1f ms | 40 moves med %.1f max %.1f | one vs 40 moves: joints %.2f mm mesh %.2f mm after release %.2f | miss %.1f/%.1f" % (r["case"], r["one_move_ms"], r["forty_ms"]["median"], r["forty_ms"]["max"], r["before_release_joints_mm"], r["before_release_mesh_mm"], r["after_release_mesh_mm"], r["miss_one"], r["miss_forty"]))
def change(od):
    for r in L(od, "change"): print("  %-30s pops %d ratio max %.2f first moves %s release jump %.3f miss %.2f" % (r["drag"], r["n_pops"], r["ratio"]["max"], r["first_moves_jump_mm"], r["release_jump_joints_mm"], r["miss"]))
def s8(od):
    for r in L(od, "s8n6"): print("  ", {k: v for k, v in r.items() if k in ("scenario", "solver", "step", "scale", "miss_mm", "n_pops", "max_ratio", "slip")})
if __name__ == "__main__":
    od = sys.argv[1]
    for t in sys.argv[2:]:
        print("==", od, t); globals()[t](od)
