# #7179: one line per limb from the JSON results (worst of the test poses per direction).
import json, glob, os, sys
here = os.path.dirname(os.path.abspath(__file__))
for f in sorted(glob.glob(os.path.join(here, "results", "guess_*.json"))):
    n = os.path.basename(f)[6:-5]
    if len(sys.argv) > 1 and not any(a in n for a in sys.argv[1:]): continue
    g = json.load(open(f))
    sf = os.path.join(here, "results", "snap_%s.json" % n)
    snap = json.load(open(sf))["limbs"] if os.path.exists(sf) else []
    i = 0
    print("##", n, g["seconds"], "s", g["pose_left_changed_mm"], g["messages"][0])
    for l in g["limbs"]:
        s = ""
        if l["status"] == "guessed" and i < len(snap):
            r = snap[i]; i += 1
            for k in ("fk_to_ik", "ik_to_fk"):
                w = max(r[k].values(), key=lambda v: v["mm"])
                s += " | %s %.2fmm %.2f%% %.1fd" % (k, w["mm"], w["pct"], max(v["deg"] for v in r[k].values()))
            b = r["round_trip_button"]
            s += " | btn %.2f/%.2f" % (b["to_fk"]["mm"], b["back_to_ik"]["mm"])
        print("  ", l["side"], l["kind"][:5], l["status"], l["confidence"], l.get("pole_role"), l.get("fk_value"), s)
