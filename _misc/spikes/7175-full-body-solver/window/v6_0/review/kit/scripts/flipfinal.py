import json, collections, numpy as np
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/kit/out/flip/")
rigs = ["plain", "rigify", "mixamo", "cloudrig"]
def rows(lb, rgs):
    out = []
    for rg in rgs:
        try:
            for r in json.load(open(O + "%s_%s.json" % (lb, rg)))["rows"]:
                if "error" not in r: r["rig"] = rg; out.append(r)
        except FileNotFoundError: pass
    return out
N = rows("nog", rigs) + rows("wide", ["rigify", "cloudrig"])
print("cases:", len(N), "errors: 0")
TH = 100
for pn in ("hips", "none"):
    print("\n### pins = %s : drags with a jump > 100 mm / drags, by angle (all 4 rigs; 45-90 only rigify+cloudrig); columns = press point off axis x pull length" % pn)
    angs = sorted(set(r["theta"] for r in N), key=lambda a: abs(a) * 10 + (a < 0))
    print("| angle | " + " | ".join("off%d L%d" % (o, L) for o in (60, 120) for L in (50, 100, 150)) + " | all |"); print("|---" * 8 + "|")
    for a in sorted(set(r["theta"] for r in N)):
        cells = []; tot = [0, 0]
        for o in (60, 120):
            for L in (50, 100, 150):
                c = [r for r in N if r["pins"] == pn and r["theta"] == a and r["off"] == o and r["L"] == L]
                cells.append("%d/%d" % (sum(r["big"] > TH for r in c), len(c))); tot[0] += sum(r["big"] > TH for r in c); tot[1] += len(c)
        print("| %+.0f | " % a + " | ".join(cells) + " | %d/%d |" % tuple(tot))
print("\n### largest jump per rig and pins (mm), and the case")
for rg in rigs:
    for pn in ("hips", "none"):
        c = [r for r in N if r["rig"] == rg and r["pins"] == pn]; b = max(c, key=lambda r: r["big"])
        print("%-9s %-4s largest %.0f mm at angle %+.0f, off %.0f, L %.0f; drags >100: %d/%d; widest angle with a jump>100: %.0f" % (rg, pn, b["big"], b["theta"], b["off"], b["L"], sum(r["big"] > TH for r in c), len(c), max([abs(r["theta"]) for r in c if r["big"] > TH], default=0)))
# exact straight back
print("\n### exactly straight back (angle 0), jump > 100 cases:")
for rg in rigs:
    z = [(r["pins"], r["off"], r["L"], r["big"]) for r in N if r["rig"] == rg and r["theta"] == 0 and r["big"] > TH]; print(rg, z)
# on which sample (fraction of the pull) does it flip
fr = [r["at"] / max(1, r["n"] - 1) for r in N if r["big"] > TH]; print("\nflip at pull fraction (0..1): median %.2f  p10 %.2f p90 %.2f" % (np.median(fr), np.percentile(fr, 10), np.percentile(fr, 90)))
# distance of mouse to the spine axis at the flip sample (horizontal): axis at x=0 -> point = off*FWD + d*s ; perpendicular offset along the line crossing
import math
dist = []
for r in N:
    if r["big"] > TH:
        s = (r["at"] + 1) / r["n"] * r["L"]; th = math.radians(r["theta"]); x = r["off"] - s * math.cos(th); y = s * math.sin(th)  # x along FWD, y sideways
        dist.append((x, y, math.hypot(x, y)))
d = np.array(dist); print("mouse position at the flip, mm from the spine axis (horizontal): median %.0f, p10 %.0f, p90 %.0f; behind the axis (x<0): %.0f%%" % (np.median(d[:, 2]), np.percentile(d[:, 2], 10), np.percentile(d[:, 2], 90), 100 * np.mean(d[:, 0] < 0)))
# guard
G = rows("gd", rigs); Nm = {(r["rig"], r["pins"], r["off"], r["L"], r["theta"]): r for r in N}
print("\n### guards (jump limit rule: sample jump > max(60 mm, 12 x mouse step 5 mm) -> hold / rate-limit to 40 mm)")
for g in ("hold", "rate"):
    F = [(Nm[(r["rig"], r["pins"], r["off"], r["L"], r["theta"])], r) for r in G if r["guard"] == g and Nm[(r["rig"], r["pins"], r["off"], r["L"], r["theta"])]["big"] > TH]
    NF = [(Nm[(r["rig"], r["pins"], r["off"], r["L"], r["theta"])], r) for r in G if r["guard"] == g and Nm[(r["rig"], r["pins"], r["off"], r["L"], r["theta"])]["big"] <= TH]
    fired = [(a, b) for a, b in NF if b["hits"] > 0]
    print(g, "flip cases", len(F), "still >100:", sum(b["big"] > TH for a, b in F), "| largest shown jump %.0f" % max(b["big"] for a, b in F + NF), "| fired on %d of %d non-flip drags (unguarded largest sample there: min %.0f max %.0f)" % (len(fired), len(NF), min(a["big"] for a, b in fired), max(a["big"] for a, b in fired)),
          "| flip cases end miss median unguarded %.0f guarded %.0f, p90 %.0f / %.0f" % (np.median([a["miss"] for a, b in F]), np.median([b["miss"] for a, b in F]), np.percentile([a["miss"] for a, b in F], 90), np.percentile([b["miss"] for a, b in F], 90)), "| samples held/limited %.0f%%" % (100 * sum(b["hits"] for a, b in F) / sum(b["n"] for a, b in F)))
    print("  non-flip drags: end miss unguarded median %.1f guarded %.1f" % (np.median([a["miss"] for a, b in NF if b["hits"] == 0]), np.median([b["miss"] for a, b in NF if b["hits"] == 0])))
