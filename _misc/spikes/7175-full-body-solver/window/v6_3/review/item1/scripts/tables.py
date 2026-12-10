import json, sys, os, numpy as np
from collections import Counter
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
def load(V, k, o):
    f = os.path.join(OUT, "%s_%s_%s" % (V, k, o), "ctrl_%s_%s_%s.json" % (k, "old" if V == "A" else "new", o))
    return json.load(open(f)) if os.path.exists(f) else None
def val(r): return r["cw_bone_deg"] if r.get("cw_bone_deg") is not None else r["cw_orient_deg"]
def stats(d):
    rows = d["rows"]; art = [r for r in rows if r.get("mod") in ("ctrl", "alt") and "skip" not in r and (r.get("redirect") or not r.get("surface", True))]
    ok = lambda r: not (r.get("redirect") or not r.get("surface", True))
    ct = [r for r in rows if r.get("mod") == "ctrl" and "cw_orient_deg" in r and ok(r)]
    e = [abs(val(r) - 30.0) for r in ct]
    al = [r for r in rows if r.get("mod") == "alt" and "twist_deg" in r and ok(r)]
    bad = [r for r in al if r.get("near_side_follows_mouse") is False or r.get("clockwise_ok") is False]
    return dict(ctrl=len(ct), flips=sum(1 for r in ct if val(r) < -5.0), w6=sum(1 for x in e if x <= 6.0), med=float(np.median(e)) if e else float("nan"), alt=len(al), altwrong=len(bad), noturn=sum(1 for r in al if abs(r["twist_deg"]) < 2.0 and not r.get("via_lever")), artefacts=len(art), via=sum(1 for r in al if r.get("via_lever")))
for o in ("persp", "ortho"):
    print("==== cameras:", o)
    print("%-9s %-4s | %5s %5s %6s %7s | %5s %6s %6s %5s %5s" % ("rig", "ver", "ctrl", "flips", "w6deg", "med.err", "alt", "wrong", "noturn", "via", "artf"))
    for k in ("plain", "rigify", "tentacle"):
        for V in ("A", "B", "C"):
            d = load(V, k, o)
            if d is None: print("%-9s %-4s | (missing)" % (k, V)); continue
            s = stats(d); print("%-9s %-4s | %5d %5d %6d %7.1f | %5d %6d %6d %5d %5d" % (k, V, s["ctrl"], s["flips"], s["w6"], s["med"], s["alt"], s["altwrong"], s["noturn"], s["via"], s["artefacts"]))
