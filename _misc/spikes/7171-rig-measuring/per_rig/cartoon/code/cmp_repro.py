import json, numpy as np
S="D:/bfa_spikes_work/7171-measure/results/"; M="D:/bfa_spikes_work/7171-measure/per_rig/cartoon/results/"
for a,b in (("heldF_cartoon","reFx_cartoon"),("heldV2_cartoon","reV2x_cartoon")):
    A=json.load(open(S+a+".json")); B=json.load(open(M+b+".json"))
    fa=A["analysis"]["fk"]; fb=B["analysis"]["fk"]
    diff=[k for k in fa if (fa[k]["best"] or {}).get("ctrl")!=(fb[k]["best"] or {}).get("ctrl") or fa[k]["n_qualifying"]!=fb[k]["n_qualifying"]]
    ra=np.load(S+a+"_resp.npz"); rb=np.load(M+b+"_resp.npz")
    print(a, "bones differing best/nqual:",diff, "rot max abs diff", float(np.abs(ra["rot"]-rb["rot"]).max()) if ra["rot"].shape==rb["rot"].shape else ("shape",ra["rot"].shape,rb["rot"].shape))
    print(" body", A["analysis"]["body_ranking"][0]["ctrl"], B["analysis"]["body_ranking"][0]["ctrl"], "n_deform", A["meta"]["n_deform_weighted"], B["meta"]["n_deform_weighted"], "passthrough", B["meta"]["n_deform_passthrough"], "extra", B["meta"]["n_extra_tracked"])
    print(" mirror pairs", len(A["analysis"]["mirror"]["pairs"]), len(B["analysis"]["mirror"]["pairs"]), "switches", len(B["meta"]["switches"]), "ik", len(B["analysis"]["ik_candidates"]))
