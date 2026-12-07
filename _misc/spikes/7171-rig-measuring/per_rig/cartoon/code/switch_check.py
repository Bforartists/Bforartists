import sys,json,types,numpy as np
sys.path.insert(0,"D:/bfa_spikes_work/7171-measure/per_rig/cartoon/code")
for n in ("bpy","mathutils"):
    m=types.ModuleType(n); sys.modules[n]=m
sys.modules["mathutils"].Matrix=sys.modules["mathutils"].Quaternion=sys.modules["mathutils"].Euler=sys.modules["mathutils"].Vector=object
import measure_x as MX
R="D:/bfa_spikes_work/7171-measure/per_rig/cartoon/results/"
J=json.load(open(R+"reFx_cartoon.json")); arr=dict(np.load(R+"reFx_cartoon_resp.npz")); m=J["meta"]
a=MX.analyse(m,arr,geo_ik=True,list_cap=5)
ikall={i["ctrl"] for i in a["ik_candidates"] if i["kind"]=="ik_end"}
live={}
for x in m["responses"]:
    if x["kind"]!="rot": continue
    live.setdefault(x["state"],{}); live[x["state"]][x["ctrl"]]=live[x["state"]].get(x["ctrl"],False) or x["moved"]
ctl={c["name"]:c for c in m["controls"]}
l0=live[0]; out=[]
for sw in m["switches"]:
    if sw.get("state_id") is None: continue
    st=sw["state_id"]; lk=live.get(st,{})
    # state 2+k only measured the controls that change between state 0 and state 1 (live_changers); compare within those
    nl=sorted(c for c in lk if lk[c] and not l0.get(c,False)); nd=sorted(c for c in lk if (not lk[c]) and l0.get(c,False))
    row=dict(prop=sw["name"],owner=sw["owner"][1],default=sw["value"],alt=sw["alt"],infl_default=sw["infl_default"],infl_alt=sw["infl_alt"],n_newly_live=len(nl),newly_live=nl[:10],n_newly_dead=len(nd),newly_dead=nd[:10],
             ik_dead=[c for c in nd if c in ikall],ik_live=[c for c in nl if c in ikall])
    out.append(row)
    print("%-14s %-12s default %.2f alt %.2f | influences default %s alt %s | live %d dead %d | IK dead %s IK live %s"%(row["owner"],row["prop"],row["default"],row["alt"],[round(x,2) for x in row["infl_default"]],[round(x,2) for x in row["infl_alt"]],row["n_newly_live"],row["n_newly_dead"],row["ik_dead"],row["ik_live"]))
    if sw["name"]=="ikfk_switch": print("      newly live:",nl[:12],"\n      newly dead:",nd[:12])
json.dump(out,open(R+"switch_check.json","w"),indent=1)
# state 1 (all flipped) liveness for truth FK controls
import truth as TR
t,_=TR.load("cartoon")
print("state0 live / state1 live of truth controls:")
for j,v in t.items():
    c=v["ctrl"]
    if c: print("  %-8s %-14s s0 %s s1 %s"%(j,c,l0.get(c),live[1].get(c)))
