"""REVIEW: permutation grid and leave-one-rig-out for the ranking order and the body-coverage gate.
Grid G6: all 720 orders of ik,carry,pivot,mixed,shape,dof (+ tail nmoved,nall,depth,state,pivotv,ratio)  = the investigator's space.
Grid G7: all 5040 orders of ik,carry,pivot,mixed,shape,dof,nmoved (+ tail nall,depth,state,pivotv,ratio) = also holds near-frozen orders.
LOO: choose the order (and separately the gate) on 8 rigs by the A-strict sum, score the 9th. Ties on the training sum are reported as
min / mean / max over all tied orders on the held-out rig (no tie-break of my choosing). LOGO: Jack + Jill held out together."""
import sys, os, json, itertools, statistics
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rev_score as RS
RIGS = RS.RIGS
OUT = os.path.join(RS.RES)
F6 = ["ik", "carry", "pivot", "mixed", "shape", "dof"]
F7 = F6 + ["nmoved"]
T6 = ["nmoved", "nall", "depth", "state", "pivotv", "ratio"]
T7 = ["nall", "depth", "state", "pivotv", "ratio"]
V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio".split(",")
V1 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio".split(",")
R = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio".split(",")

def grid(F, T):
    rows = []
    for p in itertools.permutations(F):
        o = list(p) + T
        rows.append((",".join(p), {k: RS.score(k, o) for k in RIGS}))
    return rows

def loo(rows, groups):
    out = []
    for g in groups:
        train = [k for k in RIGS if k not in g]
        tr = [(sum(s[k] for k in train), o, s) for o, s in rows]
        best = max(t[0] for t in tr)
        tied = [t for t in tr if t[0] == best]
        held = [sum(t[2][k] for k in g) for t in tied]
        R_in = any(t[1] == ",".join(R[:len(t[1].split(","))]) for t in tied)
        out.append(dict(held=list(g), train_best=best, n_tied=len(tied), held_min=min(held), held_mean=round(statistics.mean(held), 2), held_max=max(held),
                        R_among_best=R_in, example=tied[0][1],
                        held_V0=sum(RS.score(k, V0) for k in g), held_V1=sum(RS.score(k, V1) for k in g), held_R=sum(RS.score(k, R) for k in g)))
    return out

def gates():
    G = [round(0.80 + 0.01 * i, 2) for i in range(21)]
    tab = {g: {k: RS.body_ok(k, g) for k in RIGS} for g in G}
    res = []
    for h in RIGS:
        tr = {g: sum(tab[g][k] for k in RIGS if k != h) for g in G}
        best = max(tr.values()); tied = [g for g in G if tr[g] == best]
        res.append(dict(held=h, train_best=best, gates=tied, held_ok=[tab[g][h] for g in tied], held_ok_frac=round(sum(tab[g][h] for g in tied) / len(tied), 2)))
    return tab, res

if __name__ == "__main__":
    single = [(k,) for k in RIGS]
    logo = [(k,) for k in RIGS if k not in ("bm_jack", "bm_jill")] + [("bm_jack", "bm_jill")]
    rep = {}
    for name, F, T in (("G6", F6, T6), ("G7", F7, T7)):
        rows = grid(F, T)
        tot = sorted(((sum(s.values()), o) for o, s in rows), reverse=True)
        Rs = next(t for t, o in tot if o == ",".join(R[:len(F)]))
        rank = sum(1 for t, o in tot if t > Rs)
        print("== grid", name, "orders", len(rows), "best", tot[0], "median", statistics.median(t for t, o in tot), "R total", Rs, "orders strictly better than R:", rank)
        # structure claim: pivot and mixed before shape
        def pos(o, f): return o.split(",").index(f)
        sp = [(t, o) for t, o in tot if pos(o, "pivot") < pos(o, "shape") and pos(o, "mixed") < pos(o, "shape")]
        sf = [(t, o) for t, o in tot if pos(o, "shape") == 0]
        rest = [(t, o) for t, o in tot if not (pos(o, "pivot") < pos(o, "shape") and pos(o, "mixed") < pos(o, "shape"))]
        print("  pivot&mixed before shape: n %d mean %.1f min %d max %d | shape first: n %d mean %.1f | others: n %d mean %.1f" % (len(sp), statistics.mean(t for t, o in sp), min(t for t, o in sp), max(t for t, o in sp), len(sf), statistics.mean(t for t, o in sf), len(rest), statistics.mean(t for t, o in rest)))
        # what is the doll score in each structure class
        dd = {o: s["doll"] for o, s in rows}
        print("  doll score in pivot&mixed-before-shape class:", sorted(set(dd[o] for t, o in sp)), "| shape-first:", sorted(set(dd[o] for t, o in sf)))
        # rigs that change at all across the grid
        print("  per rig min/max over grid:", {k: (min(s[k] for o, s in rows), max(s[k] for o, s in rows)) for k in RIGS})
        L1 = loo(rows, single); L2 = loo(rows, logo)
        for tag, L in (("LOO", L1), ("LOGO", L2)):
            print("  --", tag)
            for r in L: print("   held %-18s train best %3d tied %4d | held-out min/mean/max %2d/%5.2f/%2d | R among best: %-5s | V0 %2d V1 %2d R %2d | e.g. %s" % ("+".join(r["held"]), r["train_best"], r["n_tied"], r["held_min"], r["held_mean"], r["held_max"], r["R_among_best"], r["held_V0"], r["held_V1"], r["held_R"], r["example"]))
            print("   SUM held-out min/mean/max: %d / %.2f / %d   (V0 %d, V1 %d, R %d)" % (sum(r["held_min"] for r in L), sum(r["held_mean"] for r in L), sum(r["held_max"] for r in L), sum(r["held_V0"] for r in L), sum(r["held_V1"] for r in L), sum(r["held_R"] for r in L)))
        rep[name] = dict(totals=tot[:30], LOO=L1, LOGO=L2, R_total=Rs, better_than_R=rank, per_rig={o: s for o, s in rows} if name == "G6" else None)
    tab, gres = gates()
    print("== body gate table (ok rigs per gate):", {g: sum(v.values()) for g, v in tab.items()})
    print("   failing rigs per gate:", {g: [k for k, v in t.items() if not v] for g, t in tab.items()})
    for r in gres: print("   LOO gate held %-8s train best %d gates %s held ok %s" % (r["held"], r["train_best"], r["gates"], r["held_ok"]))
    rep["gate_table"] = {str(g): v for g, v in tab.items()}; rep["gate_loo"] = gres
    json.dump(rep, open(os.path.join(OUT, "loo.json"), "w"), indent=1)
