"""Why are L_handIK / R_handIK not found as IK ends in the switch-extension run (xfF_mrb)? Replays the frozen IK test step by step."""
import json, numpy as np
P="D:/bfa_spikes_work/7171-measure/per_rig/mrb/results/xfF_mrb"
d=json.load(open(P+".json")); a=dict(np.load(P+"_resp.npz")); m=d["meta"]; R=m["responses"]
names=[x["name"] for x in m["deform"]]; dpar=[x["parent"] for x in m["deform"]]; eps_r=m["eps_r"]; eps_t=m["eps_t"]
print("switch flips", m.get("switch_flips"), [ (s.get("name"), s.get("alt"), s.get("changes_influence"), s.get("state_id")) for s in m["switches"]])
for ctrl in ("L_handIK","R_handIK","L_footCont"):
    for i,r in enumerate(R):
        if r["ctrl"]!=ctrl or r["kind"]!="loc": continue
        rot=a["rot"][i].astype(float); dp=a["dpos"][i].astype(float)
        ang=np.linalg.norm(rot,axis=1); disp=np.linalg.norm(dp,axis=1); delta=r["step"]*m["rig_scale"]; ratio=disp/delta
        mv=np.where((ang>eps_r)|(disp>eps_t))[0]
        print("\n%s loc axis %d state %d sign %d world_axis %s nmoved %d" % (ctrl, r["axis"], r["state"], r["sign"], np.round(r["world_axis"],2), len(mv)))
        for e in mv:
            chain=[]; p=dpar[e]
            while p>=0 and ang[p]>eps_r*5 and len(chain)<6: chain.append(p); p=dpar[p]
            if not chain or ratio[e] < 0.3: continue
            root=chain[-1]
            rv=rot[chain]; pa=np.linalg.svd(rv,full_matrices=False)[2][0]; proj=rv@pa
            big=np.abs(proj)>0.2*np.abs(proj).max()
            print("   end %-12s ratio %.2f chain %s root_ratio %.2f proj %s opposite=%s" % (names[e], ratio[e], [names[c] for c in chain], ratio[root], np.round(proj,4), bool(proj[big].max()>0>proj[big].min())))
