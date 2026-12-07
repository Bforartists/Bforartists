import json, sys
sys.path.insert(0,'.')
import truth as TR
R="D:/bfa_spikes_work/7171-measure/results/"
res=json.load(open(R+"heldFcap_rain.json")); meta=res["meta"]; ana=res["analysis"]
ctl={c["name"]:c for c in meta["controls"]}
allb={b["name"]:b for b in meta["all_bones"]}
t,body=TR.load("rain")
print(meta["n_pose_bones"], meta["n_deform_weighted"], meta["candidate_stats"], meta["cost"], meta["pass0_seconds"], meta.get("pass1_seconds"))
print({k:v for k,v in meta.items() if k in("n_meshes","weight_source","open_info","rig")})
import score as S
for j in TR.JOINTS:
    tb,how=S.map_truth_bone(meta,t[j]["bone"])
    f=ana["fk"].get(tb)
    print("==",j,t[j],"->",tb,"nq",f and f["n_qualifying"])
    if not f: continue
    for q in f["qualifying"][:14]:
        c=ctl.get(q["ctrl"],{})
        mark="  <-- TRUTH" if q["ctrl"]==t[j]["ctrl"] else ""
        print("   %-22s st%d nm%-3d carry=%d piv=%.3f r=%.2f shape=%d hide=%d vis=%d lockrot=%s par=%s%s"%(q["ctrl"],q["state"],q["nmoved"],q["carries"],q["pivot"],q["ratio"],q["shape"],c.get("hide",-1),c.get("visible_collections",-1),c.get("lock_rot"),c.get("parent"),mark))
    tc=t[j]["ctrl"]
    if tc and tc not in [q["ctrl"] for q in f["qualifying"]]:
        c=ctl.get(tc,{}); print("   TRUTH ctrl not in list; ctl info:",{k:c.get(k) for k in("rot","loc","lock_rot","hide","visible_collections","custom_shape","parent","n_constraints")}, "coupled",f["coupled"][:3])
