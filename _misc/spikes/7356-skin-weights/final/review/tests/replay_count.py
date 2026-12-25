# What it is: the decision rule on the replayed (smoothed) weights (#7356 review). Must never: write anything.
import os, sys, glob, json, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import recount as Q
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(m):
    d = os.path.join(REV, "replayed", m) if "_s" in m or "ruled" in m else os.path.join(Q.R, m)
    return {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(os.path.join(d, "*.json"))}
dead = {"biped_light_tiny", "body_male_tiny", "biped_light_far100"}
who = lambda c: next(n for k, n in (("biped_light","light"),("biped_heavy","heavy"),("heavy","heavy"),("body_male","male"),("male","male"),("body_female","female"),("female","female"),("hand","hand"),("foot","foot"),("quad","dog"),("dog","dog"),("wing","wing"),("head","head")) if c.startswith(k))
D = {m: load(m) for m in ("ruled_far","ruled_hard","ruled_soft","native_auto","repaired_centre","vw_s0","vw_s2","vw_s4","today_s2","today_s4","repaired_s2","repaired_s4")}
for a, b in (("ruled_far","repaired_centre"),("ruled_far","native_auto"),("ruled_far","vw_s0"),("ruled_hard","repaired_centre"),("ruled_soft","repaired_centre"),("ruled_hard","native_auto"),("ruled_soft","native_auto"),("vw_s0","native_auto"),("vw_s2","native_auto"),("vw_s4","native_auto"),("today_s2","native_auto"),("today_s4","native_auto"),("vw_s2","today_s2"),("vw_s4","today_s4"),("vw_s0","repaired_centre"),("vw_s2","repaired_centre"),("vw_s4","repaired_centre"),("repaired_s2","repaired_centre"),("vw_s2","repaired_s2"),("vw_s4","repaired_s4")):
    A, B = D[a], D[b]; use = [c for c in A if c in B and "dense" not in c and not (("native" in b or "today" in b) and c in dead)]; bad = {c: [] for c in use}; row = []
    for name, f, sign, step, must in Q.M:
        w = e = g = 0
        for c in use:
            if c == "wing_bird" and name in ("repaint", "wrong segment"): continue
            x, y = f(A[c]), f(B[c])
            if x is None or y is None: continue
            d = (x-y)*sign; w += d > step; g += d < -step; e += abs(d) <= step
            if must and d > step: bad[c].append(name)
        row.append("%s %d/%d/%d" % (name, w, e, g))
    per = {}
    for c in use: per.setdefault(who(c), [0, 0]); per[who(c)][1] += 1; per[who(c)][0] += not bad[c]
    print("%s against %s: kept %d of %d %s\n    %s" % (a, b, sum(not v for v in bad.values()), len(use), {k: "%d/%d" % tuple(v) for k, v in per.items()}, "; ".join(row)))
for name, i in (("worst edge", 9), ("repaint", 5), ("borders", 6), ("weakest joint", 7), ("volume", 10), ("neighbour", 3), ("unrelated", 2)):
    print("==", name, "median per character")
    for m in D:
        per = {}
        for c, d in D[m].items():
            if "dense" in c or c in dead: continue
            v = Q.M[i][1](d)
            if v is not None: per.setdefault(who(c), []).append(v)
        print("  %-16s" % m, {k: round(st.median(v), 4) for k, v in sorted(per.items())})
