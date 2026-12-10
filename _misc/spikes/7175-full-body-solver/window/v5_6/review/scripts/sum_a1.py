"""print the key numbers of a1_*.json"""
import json, sys, glob, os
for f in sorted(glob.glob(os.path.join(sys.argv[1], "a1_*.json"))):
    d = json.load(open(f))["cases"]; print("=====", os.path.basename(f))
    a = d["A own drags: false re-plants"]; print("A", {k: v for k, v in a.items() if k != "rows"}); print("  rounds", [r["rounds"] for r in a["rows"]], "after mm", [r["after"]["diff_mm"] for r in a["rows"]])
    for k, v in d["B small hand edits"].items(): print("B", k, v if isinstance(v, str) else (v["edit_moved_joints_mm"], v["diff"], v["check"].get("replanted"), v["first_frame_pinned_mm"], v["worst_frame_pinned_mm"]))
    for k, v in d["C locks after a hand edit of the locked elbow (30 deg)"].items(): print("C", k, {x: y for x, y in v.items() if x != "check"}, v["check"].get("replanted"))
    print("D", d["D rotation pin after a hand rotation 30 deg"])
    for k, v in d["E whole-character moves 300 mm"].items(): print("E", k, v["check"].get("replanted"), v["check"].get("diff_mm"), "gaps", v["pin_gaps_after_check"], "first", v["first_frame"], "w1", v["worst_frame_d1"], "w2", v["worst_frame_d2"], "end", v["end_vs_edit_mm"], "hips", v["hips_moved_mm"])
    fk = [k for k in d if k.startswith("F ")][0]; print("F", json.dumps(d[fk]))
    print("G", json.dumps(d["G file save / revert"])[:1500])
    for k, v in d["H pin switched during a drag"].items(): print("H", k, json.dumps(v))
