"""Which asking rule asks, and what is wrong in the drops it asks about. Compares the final add-on with copies that have one asking rule off."""
import json, os, collections
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def L(v, s): return json.load(open(os.path.join(H, "out", v, "ten.json" if s == "ten" else "real_%s_%s.json" % (s, v))))
def pieces(r): return not r.get("extra") and not r.get("missing")
def right(r, s): return bool(r["good"]) and (s != "ten" or r["kind"] == "spine" or pieces(r))
for s in ("tune", "holdout", "ten"):
    fix = [r for r in L("final", s) if r["kind"] != "spine"]
    for v in ("nobend", "notoe", "nohidden"):
        o = [r for r in L(v, s) if r["kind"] != "spine"]
        d = [(a, b) for a, b in zip(fix, o) if a["result"] == "ask" and b["result"] == "ok"]
        c = collections.Counter(right(b, s) for a, b in d)
        print(s, v, "asked only by this rule:", len(d), "| of them right without it:", c[True], "wrong:", c[False], "|", dict(collections.Counter(b["case"] for a, b in d)))
        if s != "ten":
            inn = collections.Counter(); 
            for a, b in d:
                bad = set(b["bad"]); k = "asked joint itself off" if bad & set(a["asked"]) else "only other joints or pieces off" if (bad or not pieces(b)) else "nothing off"
                inn[k] += 1
            print("    ", dict(inn), "| right after 2 corrections with / without the rule:", sum(bool(a["good2"]) for a, b in d), sum(bool(b["good2"]) for a, b in d))
