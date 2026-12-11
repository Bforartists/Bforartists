import json,sys
for f in sys.argv[1:]:
    r=json.load(open(f)); print("==",f)
    for s in r["steps"]:
        k={a:(b if len(b)<4 else str(len(b))+" fr") for a,b in s["kinds"].items() if not a.endswith("HANDLE")}
        hv=[a for a in s["kinds"] if a.endswith("VALUE")]
        print("%-26s %-100s %s %s"%(s["label"],s["msg"][:100],k,"after=%s"%[ "%s%s:%s-%s"%(c[0][:2],c[1][0],c[2],c[3]) for c in s["contacts_after"]]))
