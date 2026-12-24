import json, sys
for s in ("simple", "hard", "new"):
    for d in sys.argv[1:]:
        r = json.load(open("%s/f_%s.json" % (d, s)))
        rows = r if isinstance(r, list) else r.get("rows", r)
        out = []
        for k in ("arm", "leg"):
            q = [x for x in rows if x.get("limb", "").startswith(k) and x.get("result") != "refused"]
            out.append("%s %d/%d after %d" % (k, sum(bool(x.get("good0")) for x in q), len(q), sum(bool(x.get("good2")) for x in q)))
        print(s, d, out, "refused", sum(x.get("result") == "refused" for x in rows), "| keys", sorted(rows[0])[:20] if s == "simple" and d == sys.argv[1] else "")
