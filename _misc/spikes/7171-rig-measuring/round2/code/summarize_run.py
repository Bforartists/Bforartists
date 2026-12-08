"""plain python: print what the frozen measurer reported for one result (no truth needed). usage: python code/summarize_run.py <tag> <id>"""
import json, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tag, key = sys.argv[1], sys.argv[2]
r = json.load(open(os.path.join(ROOT, "results", "%s_%s.json" % (tag, key)))); m = r["meta"]; a = r["analysis"]; c = m["cost"]
print("FILE %s | armature %s | pose bones %d, deform flagged %d, tracked %d, candidates %d (all locked: %d) | height %.3f m" % (key, m["rig"], m["n_pose_bones"], m["n_deform_flagged"], m["n_deform_weighted"], m["candidate_stats"]["candidates"], m["candidate_stats"]["all_locked"], m["height"]))
print("COST evaluations %d, collect %.2f s (eval %.2f s, %.2f ms each), switch candidates %d, flips %d, rig unchanged: %s %s" % (c["evaluations"], c["total_seconds"], c["eval_seconds"], c["per_eval_ms"], m.get("switch_candidates_total", 0), m.get("switch_flips", 0), m["unchanged"], m["hash_parts_changed"]))
print("BODY control ranking:", [(b["ctrl"], round(b["frac_union"], 2), b["n_all_moved"]) for b in a["body_ranking"][:4]])
print("IK candidates:", sorted({(i["ctrl"], i["kind"], i["end"], i["state"]) for i in a["ik_candidates"]})[:30])
print("SWITCHES (changes an influence):", [("%s[%s]" % (s["owner"][1] if isinstance(s["owner"], list) else s["owner"], s["name"]), s.get("value"), s.get("state_id")) for s in m["switches"] if s.get("changes_influence")])
print("SWITCHES (found but no influence change):", [("%s[%s]" % (s["owner"][1] if isinstance(s["owner"], list) else s["owner"], s["name"])) for s in m["switches"] if not s.get("changes_influence")])
print("MIRROR pairs:", len(a["mirror"]["pairs"]))
print("FK: deform bone -> best control (state) [n qualifying]")
for b, f in a["fk"].items():
    bb = f["best"]
    print("   %-24s %s" % (b, ("%s (state %d, ratio %.2f, pivot %.0f mm, %s) [%d]" % (bb["ctrl"], bb["state"], bb["ratio"], 1000 * bb["pivot"], "carries" if bb["carries_children"] else "helper", f["n_qualifying"])) if bb else "-- none -- coupled=%s" % [(x["ctrl"], round(x["ratio"], 2)) for x in f["coupled"]]))
