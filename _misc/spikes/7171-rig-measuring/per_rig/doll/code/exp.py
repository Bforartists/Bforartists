"""offline ranking experiments on the cached features of all 9 rigs. A rule = function(list of feature dicts for one bone, ctx) -> list sorted best first."""
import sys, json, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_mem as S
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/doll/results/"
RIGS = ["sky", "rigify", "mixamo", "cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain"]
_cache = {}
def load(k):
    if k not in _cache:
        d = json.load(open(OUT + "v3_%s.json" % k)); d["ci"] = {c["name"]: c for c in d["meta"]["controls"]}
        _cache[k] = d
    return _cache[k]

def build_res(k, rank, body_rank=None):
    d = load(k); ana = d["analysis"]; fk = {}
    ctx = dict(ci=d["ci"], meta=d["meta"], H=d["meta"]["height"])
    for b, f in ana["fk"].items():
        L = f["allfeats"]
        if not L: fk[b] = dict(best=None, qualifying=[], coupled=f["coupled"], ties=[], n_qualifying=0); continue
        ctx["bone"] = b
        Q = rank(list(L), ctx)
        def conv(x): return dict(ctrl=x["ctrl"], state=int(x["state"]), nmoved=int(x["nmoved"]), carries_children=bool(x["carries"]), carries=bool(x["carries"]), pivot=x["pivotv"], ratio=x["ratio_raw"], shape=x["shape"] == 0)
        fk[b] = dict(best=conv(Q[0]), qualifying=[conv(x) for x in Q], coupled=f["coupled"], ties=[], n_qualifying=len(Q))
    bl = ana["body_ranking"]
    if body_rank: bl = body_rank(ana["body_all"], ctx)
    res = dict(meta=d["meta"], analysis=dict(fk=fk, body_ranking=bl, mirror=dict(pairs=[])))
    return res

def run(rank, body_rank=None, rigs=RIGS, verbose=False):
    out = {}
    for k in rigs:
        res = build_res(k, rank, body_rank)
        o = S.score_rig("mem", k, None, res=res)
        out[k] = o
    return out

def table(name, out):
    tot = sum(o["A"] for o in out.values())
    print("%-34s" % name, " ".join("%s %d" % (k, o["A"]) for k, o in out.items()), "| sum %d" % tot, "| held6 %d" % sum(out[k]["A"] for k in ("cartoon","bm_jack","bm_jill","mrb","doll","rain") if k in out), "| body ok", sum(o["body_ok"] for o in out.values()))
    return tot

def order_rank(order):
    O = order.split(",")
    def rank(L, ctx):
        return sorted(L, key=lambda f: tuple(f[o] for o in O))
    return rank
V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
V1 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"
if __name__ == "__main__":
    table("V0 frozen", run(order_rank(V0)))
    table("V1 shape first", run(order_rank(V1)))
