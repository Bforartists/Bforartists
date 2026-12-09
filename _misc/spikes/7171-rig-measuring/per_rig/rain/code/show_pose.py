import json, sys
r=json.load(open("../out/"+sys.argv[1]))
keys=sys.argv[2].split(",") if len(sys.argv)>2 else None
for x in r:
    w=x["watch"]; m=x["mesh"]
    s=" ".join("%s:%.2f/%.2f"%(k.replace("DEF-",""),v[0],v[1]) for k,v in w.items() if v[0]>2e-3 or v[1]>0.05)
    ms=" ".join("%s %.2f"%(k.replace("GEO-rain_",""),v["frac_moved"]) for k,v in m.items() if v["frac_moved"]>0.005)
    print("%-12s %-20s %s%d ndef=%d nall=%d%s | %s | mesh %s"%(x["state"][:11],x["bone"],x["kind"][0],x["axis"],x["n_def_moved"],x["n_all_moved"],(" rigid=%d"%x["n_rigid"]) if "n_rigid" in x else "",s,ms))
