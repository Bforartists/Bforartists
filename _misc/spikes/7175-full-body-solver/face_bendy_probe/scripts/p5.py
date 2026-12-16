import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fb, json, numpy as np, time, bpy
import check_map
arm = fb.arm_obj(); t0 = time.time(); m = fb.make_map(subject="rigify_auto"); print("automap s", round(time.time() - t0, 2))
J = m["joints"]; print("N joints", len(J), "tips", sum(1 for e in J.values() if e.get("kind") == "tip"))
from collections import Counter
print("kinds", Counter(e.get("kind") for e in J.values())); print("limbs", list(m["limbs"].keys()), "roles", m.get("roles"), "frame", m["frame"], "size", m["size"])
print("fk n", len(m["fk"]), "translate", m.get("translate"))
print("root(s)", [n for n, e in J.items() if e.get("parent") is None])
for g in m["_guesses"]: print("GUESS", g["item"], "|", str(g["what"])[:300])
kids = {}
for n, e in J.items(): kids.setdefault(e.get("parent"), []).append(n)
def show(n, d=0, maxd=3):
    if d > maxd: return
    print("  " * d + n, "(%d kids)" % len(kids.get(n, []))); 
    for k in kids.get(n, [])[:6]: show(k, d + 1, maxd)
for r in kids[None]: show(r)
R = fb.start(m, "p5"); print("SKEL", R.S.N, "K", R.K, "has_cons bones", len(R._cbones), "written", len(m["fk"]))
ov = check_map.override_scan(R); print("override_scan (written controls a constraint replaces):", len(ov), ov[:5])
print("DEF-jaw joint?", "DEF-jaw" in J, [n for n in J if "jaw" in n or "tongue" in n or "ear" in n][:30])
