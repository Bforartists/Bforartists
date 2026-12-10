import json,glob,collections,sys
cfgs=["v53_final","v6_final","v6_auto","patch_auto","v6_auto_rep"]
res={}
for c in cfgs:
    d=json.load(open(glob.glob("out/dog/%s/r_*.json"%c)[0])); res[c]=d
    P=PI=0; wmax=0; slip=0; miss=0; unf=0; pertask=collections.OrderedDict(); worst_t=None; nd=0; lim=0
    for r in d["tasks"]:
        t=r["task"].split()[0]+r["route"]
        for dr in r["drags"]:
            nd+=1; P+=dr["pops"]; PI+=dr["pops_in_reach"]; slip=max(slip,dr["slip_max_mm"]); miss+=dr["miss_release_mm"]; u=dr.get("unfollowed"); unf+=len(u) if isinstance(u,list) else (u or 0)
            lim=max(lim,dr["lim_max_deg"])
            if dr["pop_max_in_reach"]>wmax: wmax=dr["pop_max_in_reach"]; worst_t=(t,dr["drag"],[p["joint"] for p in dr["pop_list"] if p["where"]=="in reach"][:1])
            if dr["pops"]: pertask.setdefault(t,[]).append((dr["drag"],dr["pops_in_reach"],dr["pops"],dr["pop_max_in_reach"]))
    print("%-12s drags %d pops in reach %d / all %d  worst in-reach %.1f mm %s  slip max %.2f  sum miss %.0f mm  unfollowed %d  lim max %.1f deg"%(c,nd,PI,P,wmax,worst_t,slip,miss,unf,lim))
    res[c]=pertask
for c in cfgs:
    print("---",c)
    print("  "+"; ".join("%s: %s"%(t," ".join("d%d:%d/%d(%.0f)"%x for x in v)) for t,v in res[c].items()))
