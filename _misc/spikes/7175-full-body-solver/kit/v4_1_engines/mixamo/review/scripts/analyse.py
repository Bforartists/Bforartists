"""Compare v3 and v4.1 rows of the own cases (plain Python + numpy, outside Bforartists).
usage: python analyse.py <out dir> <tagA v3> <tagB v41> <group> [--all]"""
import json, sys, os
import numpy as np

O, TA, TB, G = sys.argv[1:5]; ALL = "--all" in sys.argv
a = json.load(open(os.path.join(O, TA, G + ".json")))["rows"]; b = json.load(open(os.path.join(O, TB, G + ".json")))["rows"]
na = np.load(os.path.join(O, TA, G + ".npz")); nb = np.load(os.path.join(O, TB, G + ".npz"))


def g(r, *ks, d=-1):
    for k in ks:
        if not isinstance(r, dict) or k not in r: return d
        r = r[k]
    return r


hdr = "%-78s | %13s | %13s | %11s | %11s | %11s | %11s | %9s | %15s | %13s | %11s | %11s | %13s | %8s" % (
    "case", "miss v3/41", "pinned", "fkloc", "body deg", "hfree deg", "poles", "keys+", "oth mesh", "spin deg", "legs oth", "unwr", "v3-v41 mesh", "clamp")
print(hdr)
worse = []
for i, (ra, rb) in enumerate(zip(a, b)):
    assert ra["case"] == rb["case"]
    if "error" in ra or "error" in rb: print("ERROR", ra["case"], ra.get("error"), rb.get("error")); continue
    dm = float(np.linalg.norm(na["%d|mesh" % i] - nb["%d|mesh" % i], axis=1).max()) if ("%d|mesh" % i) in na else -1
    dmf = -1
    if ("%d|Pf" % i) in na: dmf = float(np.linalg.norm(na["%d|Pf" % i] - nb["%d|Pf" % i], axis=2).max())
    fa, fb = ra.get("frames"), rb.get("frames")
    line = "%-78s | %6.2f %6.2f | %6.2f %6.2f | %5.1f %5.2f | %5.1f %5.2f | %5.1f %5.2f | %5.0f %5.1f | %4s %4s | %7s %7s | %6s %6s | %5s %5s | %5s %5s | %6.2f %6.2f | %5.1f" % (
        ra["case"][:78], ra["miss_mm"], rb["miss_mm"], ra["pinned_mm"], rb["pinned_mm"], g(ra, "at_frame", "fk_loc_change_mm"), g(rb, "at_frame", "fk_loc_change_mm"),
        g(ra, "at_frame", "body_turn_deg"), g(rb, "at_frame", "body_turn_deg"), g(ra, "at_frame", "hfree_turn_deg"), g(rb, "at_frame", "hfree_turn_deg"),
        max(g(ra, "at_frame", "poles_mm").values()), max(g(rb, "at_frame", "poles_mm").values()), ra["keys"]["keys_added"], rb["keys"]["keys_added"],
        "%.1f" % fa["mesh_other_max"] if fa else "-", "%.1f" % fb["mesh_other_max"] if fb else "-", "%.0f" % fa["spin_excess_deg"] if fa else "-", "%.1f" % fb["spin_excess_deg"] if fb else "-",
        "%.1f" % fa["legs_other_max"] if fa else "-", "%.2f" % fb["legs_other_max"] if fb else "-",
        "%.0e" % (fa["unwritten_chan_max_all"] if fa else g(ra, "at_frame", "unwritten_chan_max")), "%.0e" % (fb["unwritten_chan_max_all"] if fb else g(rb, "at_frame", "unwritten_chan_max")),
        dm, dmf, rb["clamp_deg"])
    print(line)
    for k, lab in (("miss_mm", "miss"), ("pinned_mm", "pinned")):
        if rb[k] - ra[k] > 0.5: worse.append((ra["case"], lab, ra[k], rb[k]))
    if fa and fb:
        for k in ("mesh_other_max", "legs_other_max", "feet_other_max"):
            if fb[k] - fa[k] > 0.5: worse.append((ra["case"], k, fa[k], fb[k]))
print("V41 WORSE THAN V3 BY > 0.5 mm:", len(worse))
for w in worse: print("  WORSE", w)
