"""plain python: time estimate for the frozen measurer on all 79 rig files, from pose-bone counts in manifest.json.
Model (fitted on 11 measured rigs, see PREP_REPORT): time = candidates x evals_per_candidate x ms_per_eval
   candidates      = ratio x bones   (Rigify measured 0.31 to 0.35; the first test's production rig and cartoon rig about 1.0)
   evals_per_cand  = 28 (range 18 to 37 over 11 measured rigs; 5 to 6 on rigs with no IK/FK state)
   ms_per_eval     = 0.0047 x bones  (0.0035 to 0.0065 over the 11 rigs, the first test's 2216-bone production rig 0.0057)
so time ~ ratio x 28 x 0.0047e-3 x bones^2 seconds."""
import json
rows = json.load(open("rows.json"))
def t(b, ratio, epc): return ratio * epc * 0.0047e-3 * b * b
out = {}
for case, ratio, epc in (("low (ratio .34, 18 evals per candidate)", .34, 18), ("mid (ratio .34, 28)", .34, 28), ("high (ratio 1.0, 28)", 1.0, 28)):
    per = {}
    for fid, eng, name, b, d, nm in rows: per.setdefault(eng, []).append((fid, t(b, ratio, epc)))
    out[case] = {e: dict(total_s=round(sum(x for _, x in L), 1), max_file=max(L, key=lambda z: z[1])[0], max_file_s=round(max(x for _, x in L), 1), n=len(L)) for e, L in per.items()}
    out[case]["ALL"] = dict(total_s=round(sum(x["total_s"] for x in out[case].values()), 1))
    out[case]["ALL_plus_startup_79x2s"] = dict(total_s=round(out[case]["ALL"]["total_s"] + 79 * 2, 1))
json.dump(out, open("cost_estimate.json", "w"), indent=1)
for k, v in out.items():
    print(k); [print("   ", e, x) for e, x in v.items()]
# check of the model against the 3 timed files (collect seconds)
for fid, meas in (("rigify__leg_single", .16), ("rigify__biped_light", 3.1), ("rigify__quad_dog", 3.95)):
    b = [r[3] for r in rows if r[0] == fid][0]; print("check", fid, "bones", b, "model mid %.2f s, low %.2f, measured %.2f s" % (t(b, .34, 28), t(b, .34, 18), meas))
