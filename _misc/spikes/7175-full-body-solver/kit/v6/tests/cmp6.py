"""per task comparison of two result sets: python cmp6.py <results dir> <rig> <labA> <labB>"""
import sys, json, glob, os
D, RG, A, B = sys.argv[1:5]
def load(lab):
    fs = glob.glob(os.path.join(D, lab, "r_*_%s.json" % RG)); return json.load(open(fs[0]))
a = load(A); b = load(B)
print("%-44s | pops(in) worst-in | miss(max over drags)" % "task")
for ta, tb in zip(a["tasks"], b["tasks"]):
    pa = sum(x["pops"] for x in ta["drags"]); pb = sum(x["pops"] for x in tb["drags"]); ia = sum(x["pops_in_reach"] for x in ta["drags"]); ib = sum(x["pops_in_reach"] for x in tb["drags"])
    wa = max(x["pop_max_in_reach"] for x in ta["drags"]); wb = max(x["pop_max_in_reach"] for x in tb["drags"]); ma = max(x["miss_release_mm"] for x in ta["drags"]); mb = max(x["miss_release_mm"] for x in tb["drags"])
    flag = "  <<<" if (ib > ia + 1 or wb > wa + 20 or mb > ma + 15) else ""
    print("%-44s | %2d(%2d)->%2d(%2d)  %4.0f->%4.0f | %5.1f->%5.1f%s" % (ta["task"][:38] + " " + ta["route"], pa, ia, pb, ib, wa, wb, ma, mb, flag))
