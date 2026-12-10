import json, glob, numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results/")
out = {}
for kind in ("plain", "rigify"):
    res = {}
    for su in ("S", "N"): res.update(json.load(open(W + "s2_%s/main/s2_%s_%s.json" % (kind, kind, su)))["results"])
    o = out[kind] = {}
    for sol in ("old", "puppet"):
        r = [x for x in res["N10"] if x["solver"] == sol][0]
        o["N10_hips_down_300_" + sol] = dict(hips=r["hips_mm"], right_hand_tip=r["other_hand_mm"], head=r["head_mm"], foot_L=r["foot_L_mm"], foot_R=r["foot_R_mm"], miss=r["miss_rig_mm"])
        r = [x for x in res["S6"] if x["solver"] == sol][0]
        o["S6_T1_" + sol] = dict(chest=r["chest_mm"], hips=r["hips_mm"], head=r["head_mm"], foot_L=r["foot_L_mm"], foot_R=r["foot_R_mm"], miss=r["miss_rig_mm"], body=r["body_move_mm"])
        r = [x for x in res["S6"] if x["solver"] == sol][1]
        o["S6_T2_" + sol] = dict(chest=r["chest_mm"], hips=r["hips_mm"], head=r["head_mm"], foot_L=r["foot_L_mm"], foot_R=r["foot_R_mm"], miss=r["miss_rig_mm"], body=r["body_move_mm"])
        r = [x for x in res["N5"] if x["solver"] == sol][0]
        o["N5_kick_" + sol] = dict(hips=r["hips_mm"], chest=r["chest_mm"], head=r["head_mm"], foot_R=r["foot_R_mm"], foot_L=r["foot_L_mm"], miss=r["miss_rig_mm"])
    # spring sensitivity
    sp = {}
    for tg in ("sp03", "main", "sp3"):
        for su in ("S", "N"):
            fs = glob.glob(W + "s2_%s/%s/s2_%s_%s.json" % (kind, tg, kind, su))
            if not fs: continue
            rr = json.load(open(fs[0]))["results"]
            for sn in ("S5", "S6", "N10", "S1", "S3"):
                if sn in rr: 
                    rows = [x for x in rr[sn] if x["solver"] == "puppet"]
                    sp.setdefault(sn, {})[tg] = dict(miss_worst=max(x["miss_rig_mm"] for x in rows), n_over10=sum(1 for x in rows if x["miss_rig_mm"] > 10), free_worst=max(x["free_move_max_mm"] for x in rows), head_worst=max(x["head_mm"] for x in rows))
    o["spring_sensitivity"] = sp
out["api"] = {k: json.load(open(W + "s2_%s/t1/s2_%s_api.json" % (k, k)))["results"]["api"] for k in ("plain", "rigify") if glob.glob(W + "s2_%s/t1/s2_%s_api.json" % (k, k))}
json.dump(out, open(W + "SUMMARY_STAGE2_EXTRA.json", "w"), indent=1)
print(json.dumps(out, indent=0)[:6000])
