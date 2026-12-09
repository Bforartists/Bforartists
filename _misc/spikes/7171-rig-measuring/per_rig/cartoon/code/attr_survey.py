import json, sys
sys.path.insert(0,"D:/bfa_spikes_work/7171-measure/per_rig/cartoon/code")
import truth as TR
S="D:/bfa_spikes_work/7171-measure/results/"
TAG=dict(sky="devF",rigify="devF",mixamo="devF",cartoon="heldF",bm_jack="heldF",bm_jill="heldF",mrb="heldF",doll="heldF",rain="heldF")
for k in TAG:
    J=json.load(open(S+"%s_%s.json"%(TAG[k],k))); ctl={c["name"]:c for c in J["meta"]["controls"]}
    t,_=TR.load(k)
    tcs=[v["ctrl"] for v in t.values() if v["ctrl"]]
    n=len(tcs); 
    def cnt(f): return sum(1 for c in tcs if c in ctl and f(ctl[c]))
    print("%-8s truth ctrls %d (in cand %d) shape=%d hide=%d vis_coll=%d deform=%d ncons>0=%d | all cands %d: shape=%d hide=%d visible=%d deform=%d" % (k,n,cnt(lambda c:True),cnt(lambda c:c["custom_shape"]),cnt(lambda c:c["hide"]),cnt(lambda c:c["visible_collections"]),cnt(lambda c:c["deform"]),cnt(lambda c:c["n_constraints"]>0),len(ctl),sum(c["custom_shape"] for c in ctl.values()),sum(c["hide"] for c in ctl.values()),sum(c["visible_collections"] and not c["hide"] for c in ctl.values()),sum(c["deform"] for c in ctl.values())))
