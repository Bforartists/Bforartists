import json, numpy as np, sys
SH="D:/bfa_spikes_work/7171-measure/results/"
d=json.load(open(SH+"heldF_mrb.json")); arr=dict(np.load(SH+"heldF_mrb_resp.npz"))
m=d["meta"]; R=m["responses"]; names=[x["name"] for x in m["deform"]]
print(list(d.keys())); print("eps_r",m["eps_r"],"eps_t",m["eps_t"],"height",m["height"],"noise",m["noise_rot"],m["noise_pos"])
rot=arr["rot"]; dp=arr["dpos"]
for i,r in enumerate(R):
    ang=np.linalg.norm(rot[i],axis=1)
    mv=[(names[b],round(float(ang[b]),5)) for b in np.where(ang>m["eps_r"])[0]]
    print(i,r["ctrl"],r["kind"],r["axis"],r["sign"],r["state"],"nall",r["n_all_moved"],"nmv",len(mv), mv[:8] if len(mv)<12 else [x for x in mv if x[0].startswith('L_') and ('thigh' in x[0] or 'shin' in x[0] or 'foot' in x[0] or 'toe' in x[0])])
