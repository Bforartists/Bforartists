"""Score a Mixamo-like character result (plain python). usage: python score_gen.py <tag> [...]   reads results/<tag>_mixamo.json (+ guess_<tag>_mixamo.json)
Truth = the first agent's Mixamo truth (every joint's FK control is the joint's own bone), with the names rebuilt by the suffix (prefix 'mixamorig:', 'mixamorig1:' or none)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as TR, score as S, label as L
R = S.R
SUF = dict(hips="Hips", spine1="Spine", spine2="Spine1", spine3="Spine2", neck="Neck", head="Head")
for s, t in (("L", "Left"), ("R", "Right")):
    for j, p in (("clav", "Shoulder"), ("uarm", "Arm"), ("farm", "ForeArm"), ("hand", "Hand"), ("thigh", "UpLeg"), ("shin", "Leg"), ("foot", "Foot"), ("toe", "ToeBase")): SUF[j + "_" + s] = t + p
def make_truth(meta):
    names = [b["name"] for b in meta["all_bones"]]
    out = {}
    for j in TR.JOINTS:
        m = [n for n in names if n.split(":")[-1] == SUF[j]]
        out[j] = dict(bone=m[0] if m else None, ctrl=m[0] if m else None)
    return out
def score(tag, verbose=True):
    res = json.load(open(R + "%s_mixamo.json" % tag)); truth = make_truth(res["meta"])
    body = (truth["hips"]["bone"], "hips bone")
    TR.load = lambda key: (truth, body)
    gp = R + "guess_%s_mixamo.json" % tag; g = json.load(open(gp)) if os.path.exists(gp) else None
    o = S.score_rig(tag, "mixamo", g)
    lab, notes = L.label(res["meta"]); C = 0; cw = []
    for j in TR.JOINTS:
        tb, _ = S.map_truth_bone(res["meta"], truth[j]["bone"]); pb = lab.get(j)
        ok = pb is not None and tb is not None and (pb == tb or S.geo_equiv(res["meta"], truth[j]["bone"], pb)); C += bool(ok)
        if not ok: cw.append((j, tb, pb))
    o["C"] = C; o["C_wrong"] = cw
    meta = res["meta"]
    row = dict(tag=tag, A=o["A"], Aq=o["A_in_qualifying"], B=o["B"], body=o["body_measured"], body_ok=o["body_ok"], mirror="%s/%s" % (o["mirror_measured_pairs_recognised"], o["mirror_denominator"]), C=C,
               unchanged=meta["unchanged"], hash_parts=meta["hash_parts_changed"], snap_equal=meta["open_info"].get("snap_equal"), evals=meta["cost"]["evaluations"], sec=round(meta["cost"]["total_seconds"], 2),
               deform=meta["n_deform_weighted"], cands=meta["candidate_stats"].get("candidates"), scale=round(meta["rig_scale"], 6))
    json.dump(o, open(R + "score_%s_mixamo.json" % tag, "w"), indent=1, default=str)
    return row, o
if __name__ == "__main__":
    for t in sys.argv[1:]:
        row, o = score(t); print(row)
        for r in o["rows"]:
            if not r["A"] or (r.get("B") is False): print("   miss", r["joint"], r["truth_ctrl"], "measured", r["measured_ctrl"], "A", r["A"], "B", r.get("B"), "guess", r.get("guess_bone"), "wrongC" if r["joint"] in [w[0] for w in o["C_wrong"]] else "")
        if o["C_wrong"]: print("   C wrong", o["C_wrong"])
