import json, sys
R = "D:/bfa_spikes_work/7171-measure/results/"
tag, key = sys.argv[1], sys.argv[2]
r = json.load(open(R + "%s_%s.json" % (tag, key))); a = r["analysis"]
for b in sys.argv[3:]:
    f = a["fk"].get(b)
    print("==", b)
    if not f: print("   not tracked"); continue
    print("   best", f["best"] and (f["best"]["ctrl"], f["best"]["state"]), "n_qual", f["n_qualifying"], "ties", f["ties"])
    for q in f.get("qualifying", []): print("   Q", q["ctrl"], "st", q["state"], "nmoved", q["nmoved"], "carries", q["carries"], "piv_mm %.1f" % (1000*q["pivot"]), "ratio %.2f" % q["ratio"], "shape", q["shape"])
    for q in f["coupled"]: print("   C", q["ctrl"], q["state"], "ratio %.2f" % q["ratio"], "piv %.1f" % (1000*q["pivot"]), "nmoved", q["nmoved"])
