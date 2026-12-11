import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_1/review/reg/scripts"))
import cmp
WALL = ("11_flick", "12_far", "14_", "16_", "17_", "7_step", "15_budget", "3b_", "19_")
S, a, b = cmp.cmp(sys.argv[1], sys.argv[2])
for s, d in S.items():
    for k, v, w in d["bs"]: print("BS", k[:150], repr(v)[:60], "->", repr(w)[:60])
    if any(t in s for t in WALL): continue
    for k, v, w, x in sorted(d["num"], key=lambda t: -t[3])[:3]: print("NUM", s.split("/")[1], k.split(":")[1][:90], v, "->", w, "d=%.3g" % x)
