import json,glob,sys
for c in sys.argv[1:]:
    d=json.load(open(glob.glob((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6_1/results/dog/%s/r_*.json")%c)[0]))
    P=PI=0; wmax=0; slip=0; miss=0; unf=0; nd=0; wt=None; per={}
    for r in d["tasks"]:
        t=r["task"].split()[0]+r["route"]
        for dr in r["drags"]:
            nd+=1; P+=dr["pops"]; PI+=dr["pops_in_reach"]; slip=max(slip,dr["slip_max_mm"]); miss+=dr["miss_release_mm"]; u=dr.get("unfollowed"); unf+=len(u) if isinstance(u,list) else (u or 0)
            if dr["pop_max_in_reach"]>wmax: wmax=dr["pop_max_in_reach"]; wt=t
            if dr["pops_in_reach"]: per[t]=per.get(t,0)+dr["pops_in_reach"]
    print("%-10s drags %d in-reach pops %d (all %d) worst in-reach %.1f mm (%s) slip %.2f sum miss %.0f unfollowed %d | %s"%(c,nd,PI,P,wmax,wt,slip,miss,unf,per))
