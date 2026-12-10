import json, sys, math, collections
def J(f):
    m=json.load(open(f)); j=m['joints']; return m,(dict(j) if isinstance(j,list) else j)
def lim(v):
    b=v.get("box_rad"); 
    if not b: return None
    return [round(math.degrees(x)) for x in b[1]]
def table(f):
    m,A=J(f); cl=(m.get("_auto2") or {}).get("classes",{})
    byc=collections.OrderedDict()
    for k,v in A.items():
        c=cl.get(k, v.get("kind")); byc.setdefault((c,v.get("kind"),str(lim(v)), str(v.get("hinge",{}).get("bend_deg") if v.get("hinge") else "")),[]).append(k)
    return m,A,byc
for f in sys.argv[1:]:
    m,A,byc=table(f); print("#####",f.split("/")[-1],len(A))
    for (c,kd,l,h),ks in byc.items(): print("  class",c,"kind",kd,"+-deg",l,"hinge",h,"n",len(ks),ks[:4])
