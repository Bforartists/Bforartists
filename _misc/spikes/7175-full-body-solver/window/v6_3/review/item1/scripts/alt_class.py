import json, sys
from collections import Counter
def classify(r):
    if not r.get("surface", True): return "artefact: press missed the skin (joint drag of %s)" % r.get("surfJ")
    if r.get("redirect"): return "artefact: press is a dot of another joint (%s)" % r.get("surfJ")
    if r.get("via_lever"): return "measurement artefact: J itself holds, the section above turns about its axis (judged on that): this one is still wrong"
    tw = r["twist_deg"]; pr = r.get("twist_probe_deg")
    if abs(tw) < 2.0:
        if r.get("hinge"): return "hinge cannot twist"
        if pr is not None and abs(pr) < 2.0: return "at a limit / twist blocked (3x travel also 0)"
        return "small demand (3x travel turns %s)" % pr
    # nonzero twist with the wrong sign
    return "REAL wrong direction (twist %.1f)" % tw
for f in sys.argv[1:]:
    d = json.load(open(f)); al = [r for r in d["rows"] if r.get("mod") == "alt" and "twist_deg" in r]
    bad = [r for r in al if r.get("near_side_follows_mouse") is False or r.get("clockwise_ok") is False]
    print(f, "alt cases", len(al), "wrong", len(bad)); c = Counter(classify(r) for r in bad)
    for k, v in c.most_common(): print("   ", v, k)
    for r in bad:
        print("      ", r["cam"], r["bone"], r["how"], r["sgn"], "tw", r["twist_deg"], "probe", r.get("twist_probe_deg"), "hinge", r.get("hinge"), "cosv", r["cos_view"], "redir", r.get("surfJ") if r.get("redirect") else "-", "lo", r.get("lo"), "hi", r.get("hi"), "->", classify(r)[:20])
