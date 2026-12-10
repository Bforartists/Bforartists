import json,sys,numpy as np
d=json.load(open(sys.argv[1]))
rows=[];tot={}
print("| task | rt | pops all (in/out/lag) | worst pop mm (in reach) | elbow pops | slip max mm | lim deg | miss rel mm | free moved mm (worst) | route A-B | lag p95/max ms | behind live p95/max mm | step ms med/p95/max | work/event p95/max | >33ms % | twitch mm | rel jump | rounds mean/max | gap max mm | unfollowed | pin off press mm | vs exact p95/max |")
print("|"+"---|"*22)
byt={}
for t in d["tasks"]: byt.setdefault(t["task"],{})[t["route"]]=t["drags"]
for task,tr in byt.items():
    drs=[x for r in tr.values() for x in r]
    g=lambda k:[x[k] for x in drs]
    route=None
    if "A" in tr and "B" in tr: route=max(float(np.linalg.norm(np.array(a["P1"])-np.array(b["P1"]),axis=1).max()) for a,b in zip(tr["A"],tr["B"]))
    fw=max(drs,key=lambda x:x["free_moved_mm"])
    vx=[x["shown_vs_exact"] for x in drs if x.get("shown_vs_exact")]
    unf=sum(x["unf_n"] for x in drs); unfw=max([u["mm"] for x in drs for u in x["unf_worst"]],default=0)
    print("| %s | %s | %d (%d/%d/%d) | %.0f (%.0f) | %d | %.2f | %.2f | %.1f | %.0f (%s) | %s | %.0f/%.0f | %.0f/%.0f | %.1f/%.1f/%.1f | %.1f/%.1f | %.1f | %.0f | %.1f | %.2f/%d | %.2f | %d (%.1f mm) | %.1f | %.1f/%.1f |"%(
     task[:3],"AB",sum(g("pops")),sum(g("pops_in_reach")),sum(g("pops_out")),sum(g("pops_lag")),max(g("pop_max_mm")),max(g("pop_max_in_reach")),sum(g("pops_elbow")),max(g("slip_max_mm")),max(g("lim_max_deg")),max(g("miss_release_mm")),
     fw["free_moved_mm"],fw["free_worst"],("%.1f"%route if route is not None else "-"),max(x["lag_ms"]["p95"] for x in drs),max(x["lag_ms"]["max"] for x in drs),max(x["behind_live_mm"]["p95"] for x in drs),max(x["behind_live_mm"]["max"] for x in drs),
     np.median([x["step_ms"]["median"] for x in drs]),max(x["step_ms"]["p95"] for x in drs),max(x["step_ms"]["max"] for x in drs),max(x["work_per_event_ms"]["p95"] for x in drs),max(x["work_per_event_ms"]["max"] for x in drs),100*np.mean([x["over33_frac"] for x in drs]),
     max(g("twitch_max_mm")),max(g("release_jump_mm")),np.mean([x["rounds"]["mean"] for x in drs]),max(x["rounds"]["max"] for x in drs),max(x["gap_mm"]["max"] for x in drs),unf,unfw,max(g("pin_off_press_mm")),
     max([v["p95"] for v in vx],default=0),max([v["max"] for v in vx],default=0)))
    for x in drs: tot.setdefault("all",[]).append(x)
a=tot["all"]
print("ALL pops",sum(x["pops"] for x in a),"in reach",sum(x["pops_in_reach"] for x in a),"worst in reach",max(x["pop_max_in_reach"] for x in a),"elbow",sum(x["pops_elbow"] for x in a),"worst call step ms",max(x["step_ms"]["max"] for x in a),"lag max",max(x["lag_ms"]["max"] for x in a),"over33 mean %.1f"%(100*np.mean([x["over33_frac"] for x in a])), "rounds mean %.2f"%np.mean([x["rounds"]["mean"] for x in a]), "rounds max", max(x["rounds"]["max"] for x in a), "unfollowed events", sum(x["unf_n"] for x in a))
