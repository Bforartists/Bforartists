import sys, json, offline as O
order = sys.argv[1]; kw = {}
for a in sys.argv[2:]:
    k, v = a.split("="); kw[k] = bool(int(v))
out = O.run(order, **kw)
for k, tag in O.RIGS:
    j = json.load(open(O.D + "tmpx_%s.json" % k)); ct = {c["name"]: c for c in j["meta"]["controls"]}
    def F(n):
        c = ct.get(n)
        return "-" if not c else "def=%d shp=%d vis=%d hide=%d ncons=%d par=%s" % (c["deform"], c["custom_shape"], c["visible_collections"], c["hide"], c["n_constraints"], c["parent"])
    for r in out[k]["rows"]:
        if r["A"] or r["virtual"]: continue
        fk = j["analysis"]["fk"][r["mapped_bone"]]
        q = {(x["ctrl"]): x for x in fk["qualifying"]}
        t = q.get(r["truth_ctrl"]); m = q.get(r["measured_ctrl"])
        print("%-8s %-8s TRUTH %-20s [%s] nm=%s st=%s carry=%s | PICK %-24s [%s] nm=%s st=%s carry=%s" % (k, r["joint"], r["truth_ctrl"], F(r["truth_ctrl"]), t and t["nmoved"], t and t["state"], t and t["carries"], r["measured_ctrl"], F(r["measured_ctrl"]), m and m["nmoved"], m and m["state"], m and m["carries"]))
