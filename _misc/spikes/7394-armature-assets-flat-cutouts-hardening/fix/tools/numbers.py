"""The numbers table of the fix round: rows of every set for base (first hands-on), r2 (start of this fix) and fix (final). Count by joints AND pieces.
right / right after at most 2 corrections / asked / refused / silently wrong (not asked, not refused, not right)."""
import json, os
W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(p):
    return json.load(open(os.path.join(W, p)))


def row(rows, good, good2):
    g = [good(r) for r in rows]
    return (len(rows), sum(g), sum(good2(r) for r in rows), sum(r["result"] == "ask" for r in rows), sum(r["result"] in ("refused", "exception", "3d") for r in rows),
            sum(r["result"] == "ok" and not x for r, x in zip(rows, g)))


def pieces_ok(r, suffix=""):
    return not r.get("extra" + suffix) and not r.get("missing" + suffix)


for v in ("base", "r2", "fix"):
    for h, label in (("tune", "real, worked on"), ("holdout", "real, unseen at the freeze (now seen)")):
        R = load("results/real_%s_%s.json" % (h, v))
        for kinds, k in ((("arm", "leg", "spine"), "all"), (("arm", "leg"), "arm+leg"), (("spine",), "spine")):
            print(v, "|", label, k, "|", row([r for r in R if r["kind"] in kinds], lambda r: bool(r["good"]), lambda r: bool(r["good2"])))
    R = load("hold_script/results/%s.json" % v)
    for kinds, k in ((("arm", "leg", "spine"), "all"), (("arm", "leg"), "arm+leg"), (("spine",), "spine")):
        q = [r for r in R if r["kind"] in kinds]
        print(v, "|", "script ten, joints+pieces", k, "|", row(q, lambda r: bool(r["good"]) and pieces_ok(r), lambda r: bool(r["good2"]) and (r["kind"] == "spine" or pieces_ok(r, "2"))))
        print(v, "|", "script ten, joints only", k, "|", row(q, lambda r: bool(r["good"]), lambda r: bool(r["good2"])))
    R = load("check21/results_%s/drop_part.json" % v)
    R = [r for r in R if not r["case"].startswith("h_")]
    print(v, "| 21 (the 16 of 1168), joints+pieces |", row(R, lambda r: bool(r.get("good")) and pieces_ok(r), lambda r: bool(r.get("good2"))))
    print(v, "| 21 (the 16 of 1168), joints only |", row(R, lambda r: bool(r.get("good")), lambda r: bool(r.get("good2"))))
