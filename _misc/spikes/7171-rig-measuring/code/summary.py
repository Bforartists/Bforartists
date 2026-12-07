"""print compact facts per rig from result JSONs: counts, cost, switches, IK, couplings"""
import json, sys
R = "D:/bfa_spikes_work/7171-measure/results/"
tag = sys.argv[1]
for k in sys.argv[2:]:
    r = json.load(open(R + "%s_%s.json" % (tag, k))); m = r["meta"]; a = r["analysis"]
    cs = m["candidate_stats"]; c = m["cost"]
    print("== %s bones=%d deform_flagged=%d tracked=%d (passthrough %d, extra %d) candidates=%d (all-locked %d) height=%.2f evals=%d eval_s=%.1f total_s=%.1f per_eval_ms=%.2f unchanged=%s" % (
        k, m["n_pose_bones"], m["n_deform_flagged"], m["n_deform_weighted"], m.get("n_deform_passthrough", 0), m.get("n_extra_tracked", 0), cs["candidates"], cs["all_locked"], m["height"], c["evaluations"], c["eval_seconds"], c["total_seconds"], c["per_eval_ms"], m["unchanged"]))
    sw = m["switches"]; flips = [s for s in sw if s.get("changes_influence")]
    print("   switch sources read by drivers: %d, flipping changes an influence: %d; transform-type: %d; errors %d" % (len(sw), len(flips), sum(1 for s in sw if s["kind"] != "prop"), sum(1 for s in sw if "error" in s)))
    for s in flips[:30]:
        print("     %s.%s default=%s alt=%s drives %d constraints; live-changers in own state" % (s["owner"][1] if s["owner_kind"] == "bone" else "obj", s["name"], s["value"], s["alt"], len(s["influences"])))
    ik = {}
    for i in a["ik_candidates"]: ik.setdefault((i["ctrl"], i["kind"]), set()).add(i["end"])
    print("   IK-like controls (end/pole): %d : %s" % (len(ik), sorted("%s/%s" % k for k in ik)[:14]))
    cp = [(b, f["coupled"][0]["ctrl"], round(f["coupled"][0]["ratio"], 2)) for b, f in a["fk"].items() if not f["best"] and f["coupled"]]
    print("   bones with no 1:1 rotator but a coupled one (ratio outside 0.8-1.25): %d %s" % (len(cp), cp[:6]))
    print("   body ranking:", [(b["ctrl"], round(b["frac_union"], 2), b["n_all_moved"]) for b in a["body_ranking"][:3]], " mirror pairs: %d (deform bones with mirror: %d/%d)" % (len(a["mirror"]["pairs"]), a["mirror"]["n_deform_mirrored"], a["mirror"]["n_deform"]))
