"""compare two configurations joint by joint on all nine rigs. usage: python compare.py "<orderA>" "<kwA>" "<orderB>" "<kwB>" [rigs...]"""
import sys, offline as O
def parse(kw):
    d = {}
    for a in kw.split():
        k, v = a.split("="); d[k] = bool(int(v))
    return d
oa, ka, ob, kb = sys.argv[1:5]; rigs = [r for r in O.RIGS if not sys.argv[5:] or r[0] in sys.argv[5:]]
A = O.run(oa, rigs, **parse(ka)); B = O.run(ob, rigs, **parse(kb))
O.line("A", A); O.line("B", B)
for k, _ in rigs:
    for ra, rb in zip(A[k]["rows"], B[k]["rows"]):
        if ra["A"] != rb["A"]:
            print("  %-8s %-9s truth %-22s A:%-22s B:%-22s  %s" % (k, ra["joint"], ra["truth_ctrl"], ra["measured_ctrl"], rb["measured_ctrl"], "GAIN" if rb["A"] else "LOSS"))
    if A[k]["body_measured"] != B[k]["body_measured"]: print("  %-8s body %s -> %s (truth %s)" % (k, A[k]["body_measured"], B[k]["body_measured"], A[k]["body_truth"][0]))
