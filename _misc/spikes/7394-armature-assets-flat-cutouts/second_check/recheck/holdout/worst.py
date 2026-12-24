import json,sys,collections
for t in ("mine_final","mine_handed"):
    r=json.load(open("results/%s.json"%t)) if False else json.load(open(sys.argv[1]+"/%s.json"%t))
    d=collections.defaultdict(list)
    for x in r:
        if x["kind"]!="spine" and "worst" in x: d[x["case"],x["limb"]].append((x["worst"],tuple(x["used"]),len(x["extra"]),len(x["missing"])))
    for k,v in d.items(): print(t,k,collections.Counter(v).most_common(3))
