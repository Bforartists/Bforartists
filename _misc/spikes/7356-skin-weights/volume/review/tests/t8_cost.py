# What it is: cost model check, one thread, several sizes and bone counts (#7356 review). Must never: save .blend files.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
for s,rs in (("biped_light",(128,248)),("biped_heavy",(200,320))):
    characters.SUBJECT=s; meshes,arm=characters.load()
    for res in rs:
        T=[]
        for k in range(2):
            r,d=solve(meshes,arm,resolution=res); T.append(r)
        r=min(T,key=lambda q:q["seconds"]); C_,B,t=r["cubes"],r["bones"],r["stage_seconds"]
        n=0; lv=d["levels"][0]; x=np.random.rand(lv.n,16).astype(np.float32); a=time.perf_counter(); [lv.apply(x) for _ in range(3)]; ap=(time.perf_counter()-a)/3; a=time.perf_counter(); vh_solve.vcycle(d["levels"],0,x); vc=time.perf_counter()-a
        print("%s res %d cubes %d bones %d box/solid %.1f: total %.1f s (other run %.1f), solve %.0f%% fill %.0f%% rest %.0f%% | solve %.2f us x cubes x bones, fill %.1f us x cubes | iterations %d | one apply %.1f ns, one V-cycle %.0f ns per cube and bone"%(s,res,C_,B,r["grid_cells"]/C_,r["seconds"],max(q["seconds"] for q in T),100*t["solve"]/r["seconds"],100*t["fill"]/r["seconds"],100*(1-(t["solve"]+t["fill"])/r["seconds"]),t["solve"]/C_/B*1e6,t["fill"]/C_*1e6,r["iterations_max"],ap/lv.n/16*1e9,vc/lv.n/16*1e9),flush=True)
