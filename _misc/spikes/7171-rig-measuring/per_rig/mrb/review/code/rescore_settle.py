"""Scores of the saved frozen collection vs the 'settle' re-collection (no order dependence) of one rig: A/B for V0 and the MrB rule, mirror pairs v1/v2.
usage: python rescore_settle.py <rig> [<rig> ...]"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import myrank as M, measure_frozen as MF, measure_v2 as V2, truth as TR
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
RULE = ["carry2", "pivot", "mixed", "shape"] + M.TAIL_NEW
for k in sys.argv[1:]:
    tag = "devF" if k in ("sky", "rigify", "mixamo") else "heldF"
    truth, _ = TR.load(k)
    for label, kw in (("saved frozen run", {}), ("settle re-run", dict(resp_override=os.path.join(RES, "order_settle_%s.npz" % k), meta_override=os.path.join(RES, "order_settle_%s_meta.json" % k)))):
        r = M.Rig(tag, k, **kw)
        A0, B0, rows0 = M.score(r, r.features(relband=None), M.TAIL_OLD)
        A1, B1, rows1 = M.score(r, r.features(relband=(0.4, 2.5)), RULE)
        d, a = M.load(tag, k, kw.get("resp_override"), kw.get("meta_override"))
        mir = {}
        for vn, mod in (("v1", MF), ("v2", V2)):
            pairs = {frozenset((p["a"], p["b"])) for p in mod.analyse(d["meta"], {x: a[x] for x in a})["mirror"]["pairs"]}
            ok = [j for j in ("clav", "uarm", "farm", "hand", "thigh", "shin", "foot", "toe") if truth[j + "_L"]["ctrl"] and frozenset((truth[j + "_L"]["ctrl"], truth[j + "_R"]["ctrl"])) in pairs]
            mir[vn] = ok
        print("%-8s %-18s V0 A %2d B %2d | MrB rule A %2d B %2d | mirror truth pairs v1 %d %s | v2 %d" % (k, label, A0, B0, A1, B1, len(mir["v1"]), mir["v1"], len(mir["v2"])))
