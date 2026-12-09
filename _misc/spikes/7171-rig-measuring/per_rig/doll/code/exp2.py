import exp
B = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio"
res = {n: exp.run(exp.order_rank(o)) for n,o in dict(V0=exp.V0, V1=exp.V1, B=B).items()}
for k in exp.RIGS:
    for j in range(22):
        r0, r1, rb = (res[n][k]["rows"][j] for n in ("V0","V1","B"))
        if not (r0["A"] == r1["A"] == rb["A"]):
            print(k, r0["joint"], "truth", r0["truth_ctrl"], "| V0", r0["measured_ctrl"], r0["A"], "| V1", r1["measured_ctrl"], r1["A"], "| B", rb["measured_ctrl"], rb["A"])
print("--- B remaining misses")
for k in exp.RIGS:
    for r in res["B"][k]["rows"]:
        if not r["A"]: print(k, r["joint"], "truth", r["truth_ctrl"], "got", r["measured_ctrl"], "inQ", r["A_in_qualifying"], "rank", r.get("truth_ctrl_rank_in_qualifying"))
