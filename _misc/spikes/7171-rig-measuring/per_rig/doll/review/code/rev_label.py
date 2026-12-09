"""REVIEW: name-free labelling claims. Uses label_rev.py (= investigator's label2.py + knobs for the priors and the short-bone fraction).
1. every subset of the five fixes, per rig (does any subset make a rig worse? which fix helps which rig?)
2. sensitivity of the doll-made parts (arm prior, short-bone fraction, leg prior that the report does not mention)
3. whole chain: names-free labels + order, against guess.py bones + the same order (like for like)"""
import sys, os, json, itertools
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rev_score as RS, label_rev as L
import truth as TR, score as S
RIGS = RS.RIGS
SH = "D:/bfa_spikes_work/7171-measure/results/"
FIX = ["FIX_TOE", "FIX_HAND", "FIX_SPINE", "FIX_PROP", "FIX_SHORT"]

def set_fix(on):
    for f in FIX: setattr(L, f, f in on)

def label_score(k):
    d = RS.load(k); meta = d["meta"]; lab, notes = L.label(meta); truth, _ = TR.load(k); ok = 0; bad = []
    for j in TR.JOINTS:
        tb, how = S.map_truth_bone(meta, truth[j]["bone"]); pb = lab.get(j)
        good = pb is not None and tb is not None and (pb == tb or S.geo_equiv(meta, truth[j]["bone"], pb))
        ok += bool(good)
        if not good: bad.append((j, tb, pb))
    return ok, bad, lab

def best_entry(L_, order):
    return min(L_, key=lambda f: tuple(f[o] for o in order)) if L_ else None

def chain_labels(k, order, lab):
    d = RS.load(k); meta = d["meta"]; truth, _ = TR.load(k); ok = 0; seen = {}
    for j in TR.JOINTS:
        t = truth[j]; tb, how = S.map_truth_bone(meta, t["bone"]); lb = lab.get(j)
        virtual = tb in seen.values(); prev = [jj for jj, x in seen.items() if x == tb]; seen[j] = tb
        if virtual: ok += int(lb is not None and lb == lab.get(prev[0])); continue
        bone_ok = lb is not None and tb is not None and (lb == tb or S.geo_equiv(meta, t["bone"], lb))
        e = best_entry(d["feats"].get(lb, []), order)
        if t["ctrl"] is None: good = bone_ok and (e is None or e["carry"] == 1)
        else: good = bone_ok and e is not None and e["ctrl"] == t["ctrl"]
        ok += int(good)
    return ok

def chain_guess(k, order):
    d = RS.load(k); meta = d["meta"]; truth, _ = TR.load(k); g = json.load(open(SH + "guess_%s.json" % k)); ok = 0; seen = {}
    for j in TR.JOINTS:
        t = truth[j]; tb, how = S.map_truth_bone(meta, t["bone"]); virtual = tb in seen.values(); seen[j] = tb
        gs = g["skeleton"].get(j); gb = gs["bone"] if gs else None
        bone_ok = gb is not None and (gb == t["bone"] or gb == tb or (tb is not None and S.geo_equiv_g(meta, t["bone"], gb, g)))
        e = None if (virtual or gb is None) else best_entry(d["feats"].get(gb, []), order)
        mc = e["ctrl"] if e else None
        ok += int(bone_ok and mc == t["ctrl"])
    return ok

if __name__ == "__main__":
    out = {}
    base = None
    print("== 1. all 32 subsets of the fixes (A=toe H=hand S=spine P=length prior X=short-bone rule)")
    for r in range(6):
        for sub in itertools.combinations(FIX, r):
            set_fix(sub); sc = {k: label_score(k)[0] for k in RIGS}
            if not sub: base = sc
            worse = [k for k in RIGS if sc[k] < base[k]]
            tag = "".join(dict(FIX_TOE="A", FIX_HAND="H", FIX_SPINE="S", FIX_PROP="P", FIX_SHORT="X")[f] for f in sub) or "-"
            out[tag] = sc
            print("  %-6s sum %3d  %s  worse than original: %s" % (tag, sum(sc.values()), " ".join("%s %2d" % (k, sc[k]) for k in RIGS), worse))
    set_fix(FIX)
    print("== remaining misses with all fixes:")
    for k in RIGS:
        ok, bad, lab = label_score(k); print("  %-8s %2d  %s" % (k, ok, bad[:6]))
    print("== 2. sensitivity, all fixes on")
    for nm, kw in (("as shipped", {}), ("no leg prior", dict(USE_LEG_PRIOR=False)),
                   ("arm prior textbook 0.15:1:0.85:0.3", dict(ARM_PRIOR=(0.15, 1.0, 0.85, 0.3))),
                   ("arm prior 0.4:1:1:0.5", dict(ARM_PRIOR=(0.4, 1.0, 1.0, 0.5))),
                   ("arm prior equal 1:1:1:1", dict(ARM_PRIOR=(1.0, 1.0, 1.0, 1.0))),
                   ("short frac 0.10", dict(SHORT_FRAC=0.10)), ("short frac 0.15", dict(SHORT_FRAC=0.15)), ("short frac 0.40", dict(SHORT_FRAC=0.40)), ("short frac 0.60", dict(SHORT_FRAC=0.60))):
        saved = dict(ARM_PRIOR=L.ARM_PRIOR, LEG_PRIOR=L.LEG_PRIOR, USE_LEG_PRIOR=L.USE_LEG_PRIOR, SHORT_FRAC=L.SHORT_FRAC)
        for a, v in kw.items(): setattr(L, a, v)
        sc = {k: label_score(k)[0] for k in RIGS}
        print("  %-36s sum %3d  %s" % (nm, sum(sc.values()), " ".join("%s %2d" % (k, sc[k]) for k in RIGS)))
        for a, v in saved.items(): setattr(L, a, v)
    print("== 3. whole chain (bones + control both right)")
    V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio".split(",")
    V1 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio".split(",")
    R = "ik,carry,pivot,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio".split(",")
    for on, o in (("V0", V0), ("V1", V1), ("R", R)):
        set_fix(()); c0 = {k: chain_labels(k, o, label_score(k)[2]) for k in RIGS}
        set_fix(FIX); c1 = {k: chain_labels(k, o, label_score(k)[2]) for k in RIGS}
        cg = {k: chain_guess(k, o) for k in RIGS}
        print("  %-3s labels original sum %3d | labels fixed sum %3d %s | guess.py bones sum %3d %s" % (on, sum(c0.values()), sum(c1.values()), c1, sum(cg.values()), cg))
    json.dump(out, open(os.path.join(RS.RES, "label_subsets.json"), "w"), indent=1)
