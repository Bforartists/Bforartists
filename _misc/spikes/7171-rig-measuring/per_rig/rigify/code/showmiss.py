import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evalrules as E, mylib as L, score as S, measure_r as MR
order = sys.argv[1]; keys = sys.argv[2].split(","); only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
excl = order.startswith("X:"); order = order[2:] if excl else order
for k in keys:
    meta, arr = E.get(k)
    ana = MR.analyse(meta, arr, order=order, list_cap=40, exclusive=excl)
    json.dump(dict(meta=meta, analysis=ana), open(L.MY + "tmpr_%s.json" % k, "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
    o = S.score_rig("tmpr", k, None)
    print("==", k, o["A"])
    for r in o["rows"]:
        if r["A"] or (only and r["joint"] not in only): continue
        f = ana["fk"].get(r["mapped_bone"]); print("  %s truth_bone %s truth_ctrl %s measured %s" % (r["joint"], r["mapped_bone"], r["truth_ctrl"], r["measured_ctrl"]))
        if f:
            for q in f["qualifying"][:7]: print("      %-22s st%d nm%3d carry %d piv %5.1fmm shape %d" % (q["ctrl"], q["state"], q["nmoved"], q["carries"], 1000 * q["pivot"], q["shape"]))
