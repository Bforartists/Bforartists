"""Reviewer's own recomputation of rule RA (IK strength) from saved response data. Written from the rule's description, not by importing measure_bm.
For every translation response: walk up from each moved deform bone while the parent rotates (> 5 eps_r), at most 6 bones (same chain rule as frozen);
an IK-end candidate = end moves >= 0.5 of the nudge, chain root head < 0.2, >= 2 chain bones, chain bones turn in opposite senses about the chain's principal axis
(only bones with |proj| > 0.2 max count). Then
  S_inv  = sum |proj| / (nudge / chain length)                         (investigator's strength)
  S_rel  = sum over chain joints of |proj_child - proj_parent| / (nudge / chain length)  (relative bend, a rigid swing scores 0)
Usage: python ik_strength.py <out json> <tag:rig[:resultsdir]> ...   Prints every IK-end detection with both strengths, sorted."""
import sys, json, numpy as np
SH = "D:/bfa_spikes_work/7171-measure/results/"

def detections(d, a):
    m = d["meta"]; D = m["deform"]; names = [x["name"] for x in D]; dparent = [x["parent"] for x in D]
    eps_r, eps_t = m["eps_r"], m["eps_t"]; out = []
    for ri, r in enumerate(m["responses"]):
        if r["kind"] != "loc": continue
        rot = a["rot"][ri].astype(float); dp = a["dpos"][ri].astype(float); ang = np.linalg.norm(rot, axis=1); disp = np.linalg.norm(dp, axis=1)
        moved = (ang > eps_r) | (disp > eps_t)
        if not moved.any(): continue
        nud = r["step"] * m["rig_scale"]; ratio = disp / nud
        best = None
        for e in np.where(moved)[0]:
            chain = []; p = dparent[e]
            while p >= 0 and ang[p] > eps_r * 5 and len(chain) < 6: chain.append(p); p = dparent[p]
            if len(chain) < 2 or not (ratio[e] >= 0.5 and ratio[chain[-1]] < 0.2): continue
            rv = rot[chain]; pa = np.linalg.svd(rv, full_matrices=False)[2][0]; proj = rv @ pa
            big = np.abs(proj) > 0.2 * np.abs(proj).max()
            if not (proj[big].max() > 0 > proj[big].min()): continue
            ln = sum(np.linalg.norm(np.array(D[c]["tail"]) - np.array(D[c]["head"])) for c in chain)
            s_inv = float(np.abs(proj).sum() / (nud / ln))
            pc = proj[::-1]                                   # root .. last chain bone
            s_rel = float((np.abs(pc[0]) + np.abs(np.diff(pc)).sum()) / (nud / ln))   # root bone turn + every joint bend inside the chain
            c = dict(ctrl=r["ctrl"], state=r["state"], axis=r["axis"], end=names[e], nchain=len(chain), s_inv=round(s_inv, 3), s_rel=round(s_rel, 3), end_ratio=round(float(ratio[e]), 3), nud=nud)
            out.append(c)          # every passing end (a control counts as IK end if ANY end passes, as in the frozen code + gate)
    return out

if __name__ == "__main__":
    outp = sys.argv[1]; res = {}
    for spec in sys.argv[2:]:
        parts = spec.split(":"); tag, k = parts[0], parts[1]; R = parts[2] + ":" + parts[3] if len(parts) > 3 else SH
        d = json.load(open(R + "%s_%s.json" % (tag, k))); a = {kk: np.asarray(v) for kk, v in np.load(R + "%s_%s_resp.npz" % (tag, k)).items()}
        det = detections(d, a)
        # one row per control: the strongest detection (a control is an IK end if any channel/state passes)
        per = {}
        for x in det:
            if x["ctrl"] not in per or x["s_inv"] > per[x["ctrl"]]["s_inv"]: per[x["ctrl"]] = x
        res[spec] = per
        print("==", spec, " ".join("%s(st%d,ax%d) inv=%.2f rel=%.2f" % (c, x["state"], x["axis"], x["s_inv"], x["s_rel"]) for c, x in sorted(per.items(), key=lambda t: t[1]["s_inv"])))
    json.dump(res, open(outp, "w"), indent=1)
