"""List the rows of one run with miss or pinned move above a threshold (plain python). usage: worst.py <rows.json> <mm> [group]"""
import json, sys
rows = json.load(open(sys.argv[1]))["rows"]; th = float(sys.argv[2]); g = sys.argv[3] if len(sys.argv) > 3 else None
for r in rows:
    if "error" in r or (g and r["group"] != g): continue
    if r["miss_mm"] > th or r["pins_mm"] > th or (r.get("vs_hand_mesh") or 0) > th:
        print("%-46s %-5s %-4s f%-2d miss %7.2f (kit %7.2f, read off %6.2f) pins %6.2f clamp %5.1f %-8s fit %s %s" % (r["start"][:46], r["role"], r["size"], r["frame"], r["miss_mm"], r["miss_kit_mm"], r["read_off_mm"], r["pins_mm"], r["clamp_deg"], r["clamp_joint"],
              "%.2f" % r["fit_err_mm"] if r.get("fit_err_mm") is not None else "-", ("hand-key %.1f legs %.1f" % (r["vs_hand_mesh"], r["vs_hand_legs"])) if r.get("vs_hand_mesh") is not None else ""))
