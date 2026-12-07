import sys, json, numpy as np; sys.path.insert(0,'.')
import lab, measure_v3 as M3, cmp_desc
tag=sys.argv[1]
d0,arr0=lab.get("heldF","rain"); a0=M3.analyse(d0["meta"],arr0,list_cap=10**6)
d1=json.load(open(lab.OUT+"%s_rain.json"%tag)); arr1=dict(np.load(lab.OUT+"%s_rain_resp.npz"%tag))
a1=M3.analyse(d1["meta"],arr1,list_cap=10**6)
m=d1["meta"]; print("new run cost:",m["cost"],"pass0 %.0f s pass1 %.0f s"%(m["pass0_seconds"],m.get("pass1_seconds",0)),"state1_candidates",m.get("state1_candidates"),"records",len(m["responses"]),"unchanged",m["unchanged"],m["hash_parts_changed"])
print("old run cost:",d0["meta"]["cost"],"records",len(d0["meta"]["responses"]))
r=cmp_desc.diff(a0,a1)
for k,v in r.items(): print(k, v if not isinstance(v,list) else (len(v),v[:12]))
# scoring on the new run
import rank
