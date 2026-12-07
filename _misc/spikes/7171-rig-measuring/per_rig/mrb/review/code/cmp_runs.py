import json, numpy as np
SH="D:/bfa_spikes_work/7171-measure/"
def ld(p):
    d=json.load(open(SH+p+".json")); a=dict(np.load(SH+p+"_resp.npz")); return d,a
runs={"heldF":ld("results/heldF_mrb"),"repF":ld("per_rig/mrb/results/repF_mrb"),"fixF":ld("per_rig/mrb/results/fixF_mrb"),"xfF":ld("per_rig/mrb/results/xfF_mrb")}
base=runs["heldF"]
for k,(d,a) in runs.items():
    m=d["meta"]; print(k, "nresp",len(m["responses"]), "rot shape",a["rot"].shape, "unchanged",m.get("unchanged"), "hash_parts_changed", m.get("hash_parts_changed"), "evals", m["cost"]["evaluations"])
    if a["rot"].shape==base[1]["rot"].shape:
        print("   max|rot-heldF|",float(np.abs(a["rot"]-base[1]["rot"]).max()), "max|dpos-heldF|", float(np.abs(a["dpos"]-base[1]["dpos"]).max()))
# R_thigh X in each run
for k,(d,a) in runs.items():
    m=d["meta"]; names=[x["name"] for x in m["deform"]]
    for i,r in enumerate(m["responses"]):
        if r["ctrl"] in ("R_thigh","L_thighIK") and r["kind"]=="rot" and r["axis"]==0 and r["state"]==0:
            ang=np.linalg.norm(a["rot"][i],axis=1); print(k,i,r["ctrl"],[(names[b],round(float(ang[b]),6)) for b in np.where(ang>2e-5)[0]])
