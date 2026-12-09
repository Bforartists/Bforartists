import exp
B = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio"
def body_rule(thr, tie="fewest"):
    def f(ba, ctx):
        mx = max([e["frac_union"] for e in ba], default=0)
        big = [e for e in ba if e["frac_union"] >= thr * mx and e["frac_union"] > 0]
        big.sort(key=lambda e: (e["n_all_moved"], e["depth"], 0 if e["shape"] else 1))
        rest = sorted([e for e in ba if e not in big], key=lambda e: -e["frac_union"])
        return (big + rest)[:8]
    return f
for thr in (0.9, 0.93, 0.95, 0.97, 0.98, 0.99, 1.0):
    out = exp.run(exp.order_rank(B), body_rule(thr))
    print(thr, {k: (o["body_measured"], o["body_ok"]) for k, o in out.items() if not o["body_ok"]}, "ok:", sum(o["body_ok"] for o in out.values()))
