# What it is: single settings on one case per character, twelve measures (#7356 review). Must never: write anything.
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import recount as Q
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = [("today", Q.R + "/native_auto"), ("delivered", Q.R + "/volume_weights")] + [(n, os.path.join(REV, n, "volume_weights")) for n in ("opt_nowalls", "opt_gate1", "opt_core035", "opt_ring15")]
for c in "body_male_realistic,body_female_stylized,hand_realistic,biped_heavy,foot_realistic,biped_light,head_stylized".split(","):
    print("==", c); ref = None
    for n, d in S:
        p = os.path.join(d, c + ".json")
        if not os.path.exists(p): continue
        r = json.load(open(p)); v = [f(r) for _, f, *_ in Q.M]
        if ref is None: ref = v
        lost = [m[0] for m, x, y in zip(Q.M, v, ref) if x is not None and m[4] and (x - y) * m[2] > m[3]]
        print("  %-12s" % n, "  ".join("%s %.4g" % (m[0], x) for m, x in zip(Q.M, v) if x is not None and m[0] not in ("no weight",)), "| loses to today on", lost)
