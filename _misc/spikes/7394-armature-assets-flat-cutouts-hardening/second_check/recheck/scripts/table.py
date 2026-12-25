"""The four sets for every add-on, own count: right at once / right after 2 / asked / refused / silently wrong; and whether the drops equal the round's own result files."""
import json, os
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(H))
P = lambda r, s="": not r.get("extra" + s) and not r.get("missing" + s)
def row(R, g, g2): return "%d: %s" % (len(R), "/".join(str(x) for x in (sum(map(g, R)), sum(map(g2, R)), sum(r["result"] == "ask" for r in R), sum(r["result"] in ("refused", "exception", "3d") for r in R), sum(r["result"] == "ok" and not g(r) for r in R))))
G = {"tune": (lambda r: bool(r["good"]), lambda r: bool(r["good2"])), "ten": (lambda r: bool(r["good"]) and P(r), lambda r: bool(r["good2"]) and (r["kind"] == "spine" or P(r, "2"))), "c21": (lambda r: bool(r.get("good")) and P(r), lambda r: bool(r.get("good2")))}
G["holdout"] = G["tune"]
for v, theirs in (("base", "base"), ("r2", "r2"), ("final", "fix"), ("patched", "fix")):
    for s in ("tune", "holdout", "ten", "c21"):
        f = {"ten": "ten.json", "c21": "drop_part.json"}.get(s, "real_%s_%s.json" % (s, v)); p = os.path.join(H, "out", v, f)
        if not os.path.exists(p): print(v, s, "not run"); continue
        t = {"ten": "hold_script/results/%s.json" % theirs, "c21": "check21/results_%s/drop_part.json" % theirs}.get(s, "results/real_%s_%s.json" % (s, theirs))
        a = json.load(open(p)); b = json.load(open(os.path.join(W, t)))
        if s == "c21": a, b = ([r for r in x if not r["case"].startswith("h_")] for x in (a, b))
        skip = ("asked", "label", "errs", "trace"); c = lambda r: {k: q for k, q in r.items() if k not in skip}
        print("%-8s %-8s %-32s drops different from their file: %d" % (v, s, row(a, *G[s]), sum(c(x) != c(y) for x, y in zip(a, b)) + abs(len(a) - len(b))), flush=True)
h = [r for r in json.load(open(os.path.join(H, "out", "final", "real_holdout_final.json"))) if r["kind"] != "spine"]; o = [r for r in json.load(open(os.path.join(H, "out", "r2", "real_holdout_r2.json"))) if r["kind"] != "spine"]
n = [(a, b) for a, b in zip(h, o) if a["result"] == "ask" and b["result"] == "ok"]
print("holdout: silent before, asked now:", len(n), "| right before:", sum(bool(b["good"]) for a, b in n), "| answering the question(s) alone makes right:", sum(bool(a["good2"]) and set(a["used"]) == {"place"} for a, b in n), "| right after 2 corrections now / before:", sum(bool(a["good2"]) for a, b in n), sum(bool(b["good2"]) for a, b in n), "| asked joints per drop:", sum(len(a["asked"]) for a, b in n) / len(n))
