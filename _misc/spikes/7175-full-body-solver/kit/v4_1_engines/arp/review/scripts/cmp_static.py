"""side-by-side table of the static drag groups (system python, reads out/*.json). usage: python cmp_static.py <group> [<group>...]"""
import json, sys, os
import numpy as np
OUT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1_engines/arp/review/out")
summary = []
for g in sys.argv[1:]:
    V = {}
    for v in ("v3", "v41", "v41a", "v41n"):
        f = os.path.join(OUT, "drag_%s_%s_%s.json" % (g, v, g))
        if os.path.exists(f): V[v] = {(r.get("start"), r.get("drag"), r.get("size_mm")): r for r in json.load(open(f))["rows"]}
    print("==", g)
    for k in V["v41"]:
        a = V["v3"].get(k, {}); b = V["v41"][k]; c = V.get("v41a", {}).get(k, {}); nl = V.get("v41n", {}).get(k, {})
        if "error" in b or "error" in a: print(k, "ERROR"); continue
        def f(r, n, d=2):
            x = r.get(n); return ("%.*f" % (d, x)) if isinstance(x, (int, float)) else "-"
        def lc(r): return "%.2f" % max((r.get("written_loc_change_mm") or {}).values() or [0])
        def pl(r): return "%.1f" % max((r.get("poles_world_move_mm") or {"x": 0}).values())
        def it(r): return "%.1f" % max((r.get("ik_targets_world_move_mm") or {"x": 0}).values())
        dj = "-"
        if a.get("final_P") is not None and b.get("final_P") is not None:
            dj = "%.3f" % (np.linalg.norm(np.array(a["final_P"]) - np.array(b["final_P"]), axis=1).max() * 1e3)
        dja = "-"
        if c.get("final_P") is not None and b.get("final_P") is not None:
            dja = "%.3f" % (np.linalg.norm(np.array(c["final_P"]) - np.array(b["final_P"]), axis=1).max() * 1e3)
        print("%-24s %-5s %4s | miss %7s %7s %7s | pin %6s %6s %6s | mesh %7s %7s | loc %6s %6s | body %6s %6s | pole %6s %6s | ikt %6s %6s | unw %d %d | nolim miss %s pin %s | clamp %5s | dJ(v3-41) %s dJ(41a-41) %s" % (
            k[0], k[1], "" if k[2] is None else k[2], f(a, "miss_mm"), f(b, "miss_mm"), f(c, "miss_mm"), f(a, "pinned_moved_mm"), f(b, "pinned_moved_mm"), f(c, "pinned_moved_mm"),
            f(a, "mesh_mm", 3), f(b, "mesh_mm", 3), lc(a), lc(b), f(a, "body_turn_change_deg"), f(b, "body_turn_change_deg"), pl(a), pl(b), it(a), it(b),
            len(a.get("unwritten_changed", [])), len(b.get("unwritten_changed", [])), f(nl, "miss_mm"), f(nl, "pinned_moved_mm"), f(b, "clamp_deg", 1), dj, dja))
        summary.append(dict(group=g, start=k[0], drag=k[1], size=k[2], v3=a, v41=b))
