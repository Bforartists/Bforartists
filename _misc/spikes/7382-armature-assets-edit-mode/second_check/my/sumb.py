import json,sys
for f in sys.argv[1:]:
    for n,r in json.load(open(f)).items():
        d=r.get("drop",{})
        print(n,"| right %s/%s bend+ %s fix %s unreach %s saved %s err %s"%(r.get("proposals_right"),r.get("joints"),r.get("bend_clicks"),r.get("fix_clicks"),r.get("unreachable"),r.get("saved"),r.get("saved_joint_err_mm")))
        print("    drop",{k:v for k,v in d.items() if k not in("ik","reason","fits")}); print("    ik",d.get("ik")); 
        if r.get("error"): print("    ERR",r["error"][-500:])
