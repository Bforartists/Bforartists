"""mirror pairs (truth pairs found / 8) and counts of pole controls, baseline v2 vs mirror_tail / pole_ang=0.01, all nine rigs"""
import json, offline as O
V1 = "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"
for k, tag in O.RIGS:
    row = []
    for kw in (dict(), dict(mirror_tail=True), dict(pole_ang=0.01)):
        o = O.run(V1, rigs=[(k, tag)], **kw)[k]; a = json.load(open(O.D + "tmpx_%s.json" % k))["analysis"]
        poles = sorted({i["ctrl"] for i in a["ik_candidates"] if i["kind"] == "pole"}); ends = sorted({i["ctrl"] for i in a["ik_candidates"] if i["kind"] == "ik_end"})
        row.append("truth-pairs %d/%d measured-pairs %d npairs %d poles %d ik_ends %d" % (o["mirror_truth_pairs_recognised"], o["mirror_denominator"], o["mirror_measured_pairs_recognised"], len(a["mirror"]["pairs"]), len(poles), len(ends)))
    print(k, "| base:", row[0], "| mirror_tail:", row[1], "| pole_ang0.01:", row[2], flush=True)
