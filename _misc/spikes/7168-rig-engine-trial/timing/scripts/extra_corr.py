import json, math, sys
sys.argv=["x"]
exec(open("scripts/analyze.py").read().split("def main():")[0])
R = json.load(open("results.json"))["rows"]
def col(ids, vn, key): return [R[r]["variants"][vn][key]["median"] for r in ids]
def resid(y, x):
    # rank residual of y after linear fit on rank(x)
    ry, rx = ranks(y), ranks(x)
    n=len(ry); mx=sum(rx)/n; my=sum(ry)/n
    b=sum((a-mx)*(c-my) for a,c in zip(rx,ry))/sum((a-mx)**2 for a in rx)
    return [c-(my+b*(a-mx)) for a,c in zip(rx,ry)]
def partial(p, y, z):
    return pearson(resid(p, z), resid(y, z))
out={}
all_ids=[r for r in R if r not in EXCL_CORR]
indep=["rigify_leg","rigify_biped","arp_leg","arp_biped","cloudrig_leg","cloudrig_biped","rigcreator_leg","rigcreator_biped_addon_off","mixamo_leg_cut","mixamo_biped","own_leg_zero","own_biped_zero","own_prod_curl"]
for name, ids in (("all 24 rows", all_ids), ("13 as-built, one row per file", indep)):
    for vn in ("ik","fk"):
        for key,tn in (("frame_step_all_bones_keyed_ms","frame"),("full_reevaluation_ms","full")):
            t=col(ids,vn,key); h=[F[r]["hops"] for r in ids]; b=[F[r]["bones"] for r in ids]
            cd=[F[r]["cns"]+F[r]["drv"] for r in ids]; dr=[F[r]["drv"] for r in ids]
            tpb=[x/y for x,y in zip(t,b)]
            dgi=[i for i,r in enumerate(ids) if F[r]["dg"] is not None]
            dg=[F[ids[i]]["dg"] for i in dgi]
            out[f"{name} | {vn} {tn}"]={
              "n":len(ids),
              "hops vs time per bone": round(spearman(h,tpb),2),
              "depsgraph vs time per bone": round(spearman(dg,[tpb[i] for i in dgi]),2),
              "bones vs time": round(spearman(b,t),2),
              "constraints+drivers vs time": round(spearman(cd,t),2),
              "drivers vs time per bone": round(spearman(dr,tpb),2),
              "hops vs time, bones held fixed (partial)": round(partial(h,t,b),2),
              "drivers vs time, bones held fixed (partial)": round(partial(dr,t,b),2),
              "constraints+drivers vs time, bones held fixed": round(partial(cd,t,b),2)}
json.dump(out,open("extra_correlations.json","w"),indent=1)
for k,v in out.items(): print(k, v)
