"""chain B': names-free labels (label2, all four fixes) + rule R (order B, body threshold 0.95); and mirror pairs; and final table rule R vs V0 vs V1"""
import json, exp, label2 as L, truth as TR, score_mem as S, run_label
RB = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio"
def body_rule(thr):
    def f(ba, ctx):
        mx = max([e["frac_union"] for e in ba], default=0)
        big = [e for e in ba if e["frac_union"] >= thr * mx and e["frac_union"] > 0]
        big.sort(key=lambda e: (e["n_all_moved"], e["depth"], 0 if e["shape"] else 1))
        rest = sorted([e for e in ba if e not in big], key=lambda e: -e["frac_union"])
        return (big + rest)[:8]
    return f
L.FIX_TOE = L.FIX_HAND = L.FIX_SPINE = L.FIX_PROP = L.FIX_SHORT = True
def chain(rank):
    out = {}
    for k in exp.RIGS:
        res = exp.build_res(k, rank); meta = res["meta"]; fk = res["analysis"]["fk"]
        lab, _ = L.label(meta); truth, _ = TR.load(k); ok = 0; seen = {}
        for j in TR.JOINTS:
            t = truth[j]; tb, how = S.map_truth_bone(meta, t["bone"]); lb = lab.get(j)
            virtual = tb in seen.values(); prev = [jj for jj, x in seen.items() if x == tb]; seen[j] = tb
            if virtual:
                ok += int(lb is not None and lb == lab.get(prev[0])); continue
            bone_ok = lb is not None and tb is not None and (lb == tb or S.geo_equiv(meta, t["bone"], lb))
            f = fk.get(lb); mc = f["best"]["ctrl"] if f and f["best"] else None
            if t["ctrl"] is None: good = bone_ok and (not f or not f["best"] or not f["best"]["carries_children"])
            else: good = bone_ok and mc == t["ctrl"]
            ok += int(good)
        out[k] = ok
    return out
if __name__ == "__main__":
    for nm, o in (("V0 frozen order", exp.V0), ("V1 shape first", exp.V1), ("rule R", RB)):
        c = chain(exp.order_rank(o))
        print("chain B' (labels without names) %-16s" % nm, " ".join("%s %d" % (k, v) for k, v in c.items()), "| sum", sum(c.values()))
    # final table
    res = {nm: exp.run(exp.order_rank(o), body_rule(0.95) if nm == "R" else None) for nm, o in (("V0", exp.V0), ("V1", exp.V1), ("R", RB))}
    json.dump({nm: {k: dict(A=o["A"], Aq=o["A_in_qualifying"], body=o["body_measured"], body_ok=o["body_ok"], miss=[(r["joint"], r["truth_ctrl"], r["measured_ctrl"]) for r in o["rows"] if not r["A"]]) for k, o in rr.items()} for nm, rr in res.items()}, open("D:/bfa_spikes_work/7171-measure/per_rig/doll/results/final_rule_table.json", "w"), indent=1)
    print("%-8s %6s %6s %6s %s" % ("rig", "V0", "V1", "R", "body V0/V1/R (ok?)"))
    for k in exp.RIGS:
        print("%-8s %6d %6d %6d   %s | %s | %s" % (k, res["V0"][k]["A"], res["V1"][k]["A"], res["R"][k]["A"], res["V0"][k]["body_measured"] + ("" if res["V0"][k]["body_ok"] else "!"), res["V1"][k]["body_measured"] + ("" if res["V1"][k]["body_ok"] else "!"), res["R"][k]["body_measured"] + ("" if res["R"][k]["body_ok"] else "!")))
    for nm in ("V0", "V1", "R"):
        print(nm, "sum all9", sum(o["A"] for o in res[nm].values()), "dev3", sum(res[nm][k]["A"] for k in ("sky","rigify","mixamo")), "held6", sum(res[nm][k]["A"] for k in ("cartoon","bm_jack","bm_jill","mrb","doll","rain")), "body ok", sum(o["body_ok"] for o in res[nm].values()))
