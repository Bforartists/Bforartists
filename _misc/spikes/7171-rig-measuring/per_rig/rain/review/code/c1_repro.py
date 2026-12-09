"""Claim 1: reproduce A strict, in-qualifying and body rank from saved data, using the shared score.py (read only)."""
import sys, json
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/code")
import score as S
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/review/out/"
lines = []
for tag in ("heldF", "heldV2"):
    o = S.score_rig(tag, "rain", json.load(open(S.R + "guess_rain.json")))
    d = json.load(open(S.R + "%s_rain.json" % tag))
    bl = d["analysis"]["body_ranking"]
    rank = next((i + 1 for i, b in enumerate(bl) if b["ctrl"] == "MSTR-Pelvis"), None)
    lines.append("%s A=%d inQ=%d body=%s truth=%s rank_of_truth=%s of %d (list as saved)" % (tag, o["A"], o["A_in_qualifying"], o["body_measured"], o["body_truth"][0], rank, len(bl)))
    for r in o["rows"]:
        lines.append("   %-8s truth %-22s measured %-22s A=%s inQ=%s rank=%s" % (r["joint"], r["truth_ctrl"], r["measured_ctrl"], r["A"], r["A_in_qualifying"], r.get("truth_ctrl_rank_in_qualifying")))
open(OUT + "c1_repro.txt", "w").write("\n".join(lines)); print("\n".join(lines))
